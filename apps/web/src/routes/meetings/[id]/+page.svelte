<script lang="ts">
  import { page } from '$app/stores';
  import { onMount, onDestroy } from 'svelte';
  import { goto } from '$app/navigation';
  import type { MeetingSession, TranscriptEntry } from '$lib/types/meetings';
  import { getSession, startSession, endSession, getTranscript, addTranscript, getAIAssist, streamAIAssist, detectQuestion, getSessionSummary } from '$lib/services/meetings';
  import type { SessionSummary } from '$lib/services/meetings';

  let sessionId = $derived($page.params.id as string);
  let session = $state<MeetingSession | null>(null);
  let transcript = $state<TranscriptEntry[]>([]);
  let isLoading = $state(true);
  let error = $state('');

  // Screen & Audio
  let showScreenSharePrompt = $state(false);
  let isScreenSharing = $state(false);
  let screenStream = $state<MediaStream | null>(null);
  let shareError = $state('');
  let isListening = $state(false);
  let recognition: any = null;
  let interimTranscript = $state('');
  let selectedLang = $state('English');

  // Timer
  let elapsedSeconds = $state(0);
  let timerInterval: ReturnType<typeof setInterval> | null = null;

  // AI Answers
  let aiAnswers = $state<Array<{ question: string; answer: string; timestamp: string; streaming?: boolean; category?: string }>>([]);
  let isThinking = $state(false);
  let autoAnswer = $state(true);
  let currentAbortController = $state<AbortController | null>(null);

  // Transcript buffering
  let speechBuffer = $state<Array<{ text: string; speaker: string; time: number }>>([]);
  let bufferTimer: ReturnType<typeof setTimeout> | null = null;
  const SILENCE_THRESHOLD_MS = 1800; // Wait 1.8s of silence before processing
  const AGGREGATION_WINDOW_MS = 3000; // Combine utterances within 3s

  // Pending questions (Manual mode)
  let pendingQuestions = $state<Array<{ question: string; timestamp: string; confidence: number; category: string }>>([]);

  // UI
  let showEndConfirm = $state(false);
  let transcriptEl = $state<HTMLDivElement | null>(null);
  let answersEl = $state<HTMLDivElement | null>(null);
  let manualInput = $state('');
  let rightPanelInput = $state('');
  let videoEl = $state<HTMLVideoElement | null>(null);

  // Metrics
  let metrics = $state({ questionsDetected: 0, answersGenerated: 0, avgLatencyMs: 0, cancelledGenerations: 0 });
  let answerStartTimes = $state<Map<string, number>>(new Map());

  // Post-meeting summary
  let sessionSummary = $state<SessionSummary | null>(null);
  let summaryLoading = $state(false);
  let summaryError = $state('');

  const timerDisplay = $derived(() => {
    const h = Math.floor(elapsedSeconds / 3600);
    const m = Math.floor((elapsedSeconds % 3600) / 60);
    const s = elapsedSeconds % 60;
    if (h > 0) return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
    return `${m}:${String(s).padStart(2, '0')}`;
  });

  const isSessionLive = $derived(session?.status === 'active');

  function currentTime(): string {
    return new Date().toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true });
  }

  onMount(async () => {
    const token = localStorage.getItem('access_token');
    if (!token) { goto('/'); return; }
    try {
      session = await getSession(sessionId);
      transcript = await getTranscript(sessionId);
      if (session.status !== 'completed' && session.status !== 'cancelled') {
        showScreenSharePrompt = true;
      }
      if (session.status === 'active' && session.started_at) {
        elapsedSeconds = session.duration_seconds || 0;
        startTimer();
      }
      // Load summary for completed sessions
      if (session.status === 'completed' && transcript.length > 0) {
        loadSummary();
      }
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to load session';
    } finally {
      isLoading = false;
    }
  });

  onDestroy(() => { stopAll(); });

  async function loadSummary() {
    summaryLoading = true;
    summaryError = '';
    try {
      sessionSummary = await getSessionSummary(sessionId);
    } catch (e) {
      summaryError = e instanceof Error ? e.message : 'Failed to generate summary';
    } finally {
      summaryLoading = false;
    }
  }

  function stopAll() {
    stopTimer();
    stopListening();
    if (screenStream) { screenStream.getTracks().forEach((t) => t.stop()); screenStream = null; }
    isScreenSharing = false;
    if (currentAbortController) { currentAbortController.abort(); currentAbortController = null; }
    if (bufferTimer) { clearTimeout(bufferTimer); bufferTimer = null; }
  }

  function startTimer() {
    if (timerInterval) return;
    timerInterval = setInterval(() => { elapsedSeconds++; }, 1000);
  }
  function stopTimer() {
    if (timerInterval) { clearInterval(timerInterval); timerInterval = null; }
  }

  // ─── Screen Share + Mic ─────────────────────────────────────────────────────
  async function requestScreenShare() {
    shareError = '';
    try {
      const stream = await navigator.mediaDevices.getDisplayMedia({
        video: true,
        audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
      });
      screenStream = stream;
      isScreenSharing = true;
      showScreenSharePrompt = false;

      try {
        const micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        micStream.getAudioTracks().forEach(track => stream.addTrack(track));
      } catch {
        console.warn('Microphone access denied, using screen audio only');
      }

      if (session && session.status === 'draft') { session = await startSession(sessionId); }
      if (!timerInterval) {
        elapsedSeconds = 0;
        startTimer();
      }

      startListening();
      stream.getVideoTracks()[0].addEventListener('ended', () => { isScreenSharing = false; screenStream = null; stopListening(); });
    } catch (e) {
      if (e instanceof Error && e.name === 'NotAllowedError') shareError = 'Screen sharing denied.';
      else shareError = 'Could not access screen. Check "Share audio".';
    }
  }

  function skipScreenShare() {
    showScreenSharePrompt = false;
    if (session && session.status === 'draft') {
      startSession(sessionId).then((s) => { session = s; elapsedSeconds = 0; startTimer(); });
    } else if (!timerInterval && session?.status === 'active') { startTimer(); }
  }

  // ─── Deepgram WebSocket Transcription ───────────────────────────────────────
  let deepgramSocket: WebSocket | null = null;
  let mediaRecorder: MediaRecorder | null = null;
  let deepgramReady = $state(false);
  let wsReconnectAttempts = 0;
  const MAX_RECONNECTS = 5;

  async function startListening() {
    if (!screenStream) return;
    const audioTracks = screenStream.getAudioTracks();
    console.log(`🎙️ Audio tracks found: ${audioTracks.length}`);
    
    if (audioTracks.length === 0) {
      interimTranscript = '⚠️ No tab audio — using microphone for transcription';
      // No tab audio: use browser speech recognition (microphone)
      startBrowserSpeechRecognition();
      isListening = true;
      return;
    }

    // We have audio tracks — use Deepgram
    const audioStream = new MediaStream(audioTracks);
    try {
      const micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const audioContext = new AudioContext();
      const screenSource = audioContext.createMediaStreamSource(audioStream);
      const micSource = audioContext.createMediaStreamSource(micStream);
      const destination = audioContext.createMediaStreamDestination();
      screenSource.connect(destination);
      micSource.connect(destination);
      startDeepgramTranscription(destination.stream);
    } catch {
      console.log('🎙️ No mic access, using screen audio only');
      startDeepgramTranscription(audioStream);
    }
    
    // Also start browser SR as backup (picks up your mic even if Deepgram fails)
    startBrowserSpeechRecognition();
    isListening = true;
  }

  function startDeepgramTranscription(audioStream: MediaStream) {
    const token = localStorage.getItem('access_token');
    const wsUrl = `ws://localhost:8001/api/v1/meetings/transcribe-ws?token=${token || ''}`;
    deepgramSocket = new WebSocket(wsUrl);

    deepgramSocket.onopen = () => {
      deepgramReady = true;
      wsReconnectAttempts = 0;
      console.log('🎙️ Deepgram connected — diarization active');

      try {
        mediaRecorder = new MediaRecorder(audioStream, { mimeType: 'audio/webm;codecs=opus' });
        console.log('🎙️ MediaRecorder created with audio/webm;codecs=opus');
      } catch {
        mediaRecorder = new MediaRecorder(audioStream);
        console.log('🎙️ MediaRecorder created with default mimeType');
      }

      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0 && deepgramSocket?.readyState === WebSocket.OPEN) {
          deepgramSocket.send(event.data);
        }
      };
      mediaRecorder.onerror = (e) => { console.error('🎙️ MediaRecorder error:', e); };
      mediaRecorder.start(250);
      console.log('🎙️ MediaRecorder started (250ms chunks)');
    };

    deepgramSocket.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        if (data.type === 'connected') {
          console.log('🎙️ Backend confirmed:', data.message);
        } else if (data.type === 'transcript') {
          if (data.is_final) {
            const text = data.text.trim();
            if (text) {
              console.log(`🎙️ Final transcript: [${data.speaker}] "${text}"`);
              // Add to speech buffer for aggregation instead of processing immediately
              addToSpeechBuffer(text, data.speaker || 'interviewer');
            }
            interimTranscript = '';
          } else {
            interimTranscript = data.text;
          }
        } else if (data.type === 'utterance_end') {
          // Utterance ended — flush buffer after short delay
          scheduleBufferFlush();
        } else if (data.type === 'error') {
          console.warn('Deepgram error:', data.message);
          interimTranscript = `⚠️ ${data.message}`;
          if (data.reconnect !== false) {
            reconnectDeepgram(audioStream);
          } else {
            stopListening();
            startBrowserSpeechRecognition();
            isListening = true;
          }
        }
      } catch { /* ignore parse errors */ }
    };

    deepgramSocket.onerror = (e) => {
      console.error('🎙️ WebSocket error:', e);
      deepgramReady = false;
      reconnectDeepgram(audioStream);
    };

    deepgramSocket.onclose = () => {
      deepgramReady = false;
      if (isListening && isSessionLive && screenStream) {
        reconnectDeepgram(audioStream);
      }
    };
  }

  function reconnectDeepgram(audioStream: MediaStream) {
    if (wsReconnectAttempts >= MAX_RECONNECTS) {
      console.warn('Max reconnect attempts reached, falling back to browser SR');
      startBrowserSpeechRecognition();
      return;
    }
    wsReconnectAttempts++;
    const delay = Math.min(1000 * Math.pow(2, wsReconnectAttempts - 1), 10000);
    setTimeout(() => { if (isListening && isSessionLive) startDeepgramTranscription(audioStream); }, delay);
  }

  // ─── Speech Buffer (Utterance-per-line like Parakeet) ─────────────────────────
  function addToSpeechBuffer(text: string, speaker: string) {
    console.log(`[KRYSA] 🔤 New utterance: speaker="${speaker}" text="${text}"`);
    // Each final transcript becomes its own line immediately — no combining
    handleRecognizedSpeech(text, speaker);
  }

  function scheduleBufferFlush() {
    // No-op: we process each utterance immediately now
  }

  async function flushSpeechBuffer() {
    // No-op: we process each utterance immediately now
  }

  // ─── Speech Recognition Fallback ───────────────────────────────────────────
  function startBrowserSpeechRecognition() {
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) return;
    recognition = new SR();
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.lang = 'en-US';
    recognition.onresult = (event: any) => {
      let interim = '', final = '';
      for (let i = event.resultIndex; i < event.results.length; i++) {
        if (event.results[i].isFinal) final += event.results[i][0].transcript;
        else interim += event.results[i][0].transcript;
      }
      interimTranscript = interim;
      if (final) addToSpeechBuffer(final.trim(), 'interviewer');
    };
    recognition.onerror = () => {};
    recognition.onend = () => { if (isListening && isSessionLive) try { recognition.start(); } catch {} };
    try { recognition.start(); } catch {}
  }

  function stopListening() {
    isListening = false;
    if (mediaRecorder && mediaRecorder.state !== 'inactive') { try { mediaRecorder.stop(); } catch {} }
    mediaRecorder = null;
    if (deepgramSocket) { try { deepgramSocket.close(); } catch {} deepgramSocket = null; }
    deepgramReady = false;
    if (recognition) try { recognition.stop(); } catch {};
    recognition = null;
    interimTranscript = '';
    // Flush any remaining buffer
    if (bufferTimer) { clearTimeout(bufferTimer); bufferTimer = null; }
    flushSpeechBuffer();
  }

  // ─── Core: Handle Recognized Speech ─────────────────────────────────────────
  async function handleRecognizedSpeech(text: string, speaker: string = 'interviewer') {
    if (!text || !session) return;
    console.log(`[KRYSA] 📝 Speech received: speaker="${speaker}" text="${text}"`);

    // Save to transcript DB
    const entry = await addTranscript(sessionId, { speaker, content: text, timestamp_ms: elapsedSeconds * 1000 });
    transcript = [...transcript, entry];
    scrollTranscript();

    // Only process interviewer speech for question detection
    if (speaker !== 'interviewer') {
      console.log(`[KRYSA] ⏭️ Skipping — speaker is "${speaker}", not "interviewer"`);
      return;
    }
    if (!isSessionLive) {
      console.log(`[KRYSA] ⏭️ Skipping — session not live (status: ${session?.status})`);
      return;
    }

    // Intelligent question detection (confidence-based)
    console.log(`[KRYSA] 🔍 Detecting question for: "${text}"`);
    let detected = false;
    try {
      const detection = await detectQuestion(text);
      console.log(`[KRYSA] 🎯 Backend detection result:`, detection);
      if (detection.is_question && detection.confidence >= 0.75) {
        detected = true;
        metrics.questionsDetected++;
        if (autoAnswer) {
          console.log(`[KRYSA] ⚡ Auto mode — generating answer`);
          generateStreamingAnswer(text, detection.category);
        } else {
          console.log(`[KRYSA] ✋ Manual mode — adding to pending`);
          pendingQuestions = [...pendingQuestions, { question: text, timestamp: currentTime(), confidence: detection.confidence, category: detection.category }];
          scrollAnswers();
        }
      } else {
        console.log(`[KRYSA] ❌ Backend says not a question (confidence: ${detection.confidence})`);
      }
    } catch (e) {
      console.warn(`[KRYSA] ⚠️ Backend detect-question failed, using local fallback:`, e);
      // Fallback to local detection if backend is down
      const localResult = isLikelyQuestionLocal(text);
      console.log(`[KRYSA] 🔍 Local detection result: ${localResult}`);
      if (localResult) {
        detected = true;
        metrics.questionsDetected++;
        if (autoAnswer) {
          console.log(`[KRYSA] ⚡ Auto mode (local) — generating answer`);
          generateStreamingAnswer(text, 'general');
        } else {
          console.log(`[KRYSA] ✋ Manual mode (local) — adding to pending`);
          pendingQuestions = [...pendingQuestions, { question: text, timestamp: currentTime(), confidence: 0.8, category: 'general' }];
          scrollAnswers();
        }
      }
    }

    if (!detected) {
      console.log(`[KRYSA] 💤 Not detected as a question: "${text}"`);
    }
  }

  /** Local fallback question detection */
  function isLikelyQuestionLocal(text: string): boolean {
    const lower = text.toLowerCase().trim();
    if (lower.endsWith('?')) return true;
    const starters = ['what', 'how', 'why', 'when', 'where', 'who', 'which', 'can you', 'could you', 'would you', 'do you', 'did you', 'have you', 'are you', 'is there', 'tell me', 'describe', 'explain', 'walk me through', 'give me an example', 'talk about', 'share', 'elaborate', 'tell us', 'walk us'];
    for (const s of starters) { if (lower.startsWith(s)) return true; }
    const patterns = ['tell us about', 'walk us through', 'how would you', 'what experience', 'what challenges', 'how do you handle', 'give an example', 'what tools', 'what technologies', 'tell me about', 'talk about your'];
    for (const p of patterns) { if (lower.includes(p)) return true; }
    // Only reject very short non-question phrases (1-2 words like "okay" or "sure")
    if (lower.split(' ').length < 3) return false;
    return false;
  }

  // ─── Streaming Answer Generation (with cancellation) ────────────────────────
  async function generateStreamingAnswer(question: string, category: string = 'general') {
    console.log(`[KRYSA] 🚀 generateStreamingAnswer called: "${question}" (category: ${category})`);

    // Cancel any existing generation
    if (currentAbortController) {
      currentAbortController.abort();
      metrics.cancelledGenerations++;
      console.log(`[KRYSA] ⏹️ Cancelled previous generation`);
    }

    const abortController = new AbortController();
    currentAbortController = abortController;

    // Create placeholder answer entry
    const answerIdx = aiAnswers.length;
    aiAnswers = [...aiAnswers, { question, answer: '', timestamp: currentTime(), streaming: true, category }];
    isThinking = true;
    scrollAnswers();

    const startTime = Date.now();
    answerStartTimes.set(question, startTime);

    try {
      console.log(`[KRYSA] 📡 Calling streamAIAssist for session: ${sessionId}`);
      const stream = await streamAIAssist(sessionId, question, 'answer', abortController.signal);
      if (!stream) {
        console.error(`[KRYSA] ❌ streamAIAssist returned null stream`);
        isThinking = false;
        return;
      }
      console.log(`[KRYSA] ✅ Stream received, reading tokens...`);

      const reader = stream.getReader();
      const decoder = new TextDecoder();
      let fullAnswer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        if (abortController.signal.aborted) break;

        const chunk = decoder.decode(value, { stream: true });
        const lines = chunk.split('\n');

        for (const line of lines) {
          if (!line.startsWith('data: ')) continue;
          const dataStr = line.slice(6).trim();
          if (dataStr === '[DONE]') break;
          try {
            const data = JSON.parse(dataStr);
            if (data.content) {
              fullAnswer += data.content;
              aiAnswers = aiAnswers.map((a, i) => i === answerIdx ? { ...a, answer: fullAnswer } : a);
              scrollAnswers();
            }
          } catch { /* skip unparseable */ }
        }
      }

      // Finalize
      const latency = Date.now() - startTime;
      metrics.answersGenerated++;
      metrics.avgLatencyMs = Math.round((metrics.avgLatencyMs * (metrics.answersGenerated - 1) + latency) / metrics.answersGenerated);
      aiAnswers = aiAnswers.map((a, i) => i === answerIdx ? { ...a, answer: fullAnswer, streaming: false } : a);
      console.log(`[KRYSA] ✅ Answer complete (${latency}ms): "${fullAnswer.slice(0, 100)}..."`);

    } catch (e: any) {
      console.error(`[KRYSA] ❌ Stream error:`, e);
      if (e.name === 'AbortError') {
        aiAnswers = aiAnswers.filter((_, i) => i !== answerIdx);
      } else {
        // Error — try non-streaming fallback
        console.log(`[KRYSA] 🔄 Trying non-streaming fallback...`);
        try {
          const result = await getAIAssist(sessionId, question, 'answer');
          console.log(`[KRYSA] ✅ Fallback result:`, result);
          if (result.suggestion) {
            aiAnswers = aiAnswers.map((a, i) => i === answerIdx ? { ...a, answer: result.suggestion, streaming: false } : a);
          } else {
            console.error(`[KRYSA] ❌ Fallback returned empty suggestion`);
          }
        } catch (fallbackErr) {
          console.error(`[KRYSA] ❌ Fallback also failed:`, fallbackErr);
        }
      }
    } finally {
      isThinking = false;
      if (currentAbortController === abortController) currentAbortController = null;
    }
  }

  // ─── Manual Input Handlers ──────────────────────────────────────────────────
  async function handleSendManual() {
    if (!manualInput.trim()) return;
    const text = manualInput.trim();
    manualInput = '';
    if (session && isSessionLive) {
      const entry = await addTranscript(sessionId, { speaker: 'interviewer', content: text, timestamp_ms: elapsedSeconds * 1000 });
      transcript = [...transcript, entry];
      scrollTranscript();
    }
    // Always generate answer for manually typed questions
    await generateStreamingAnswer(text, 'general');
  }

  async function handleSendRightPanel() {
    if (!rightPanelInput.trim()) return;
    const text = rightPanelInput.trim();
    rightPanelInput = '';
    if (session && isSessionLive) {
      const entry = await addTranscript(sessionId, { speaker: 'interviewer', content: text, timestamp_ms: elapsedSeconds * 1000 });
      transcript = [...transcript, entry];
      scrollTranscript();
    }
    await generateStreamingAnswer(text, 'general');
  }

  async function handleAnswerThis(question: string) {
    pendingQuestions = pendingQuestions.filter(q => q.question !== question);
    await generateStreamingAnswer(question, 'general');
  }

  function handleInputKeydown(e: KeyboardEvent) {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSendManual(); }
  }

  function handleRightPanelKeydown(e: KeyboardEvent) {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSendRightPanel(); }
  }

  async function changeTab() {
    // Stop current screen share and request a new one
    if (screenStream) { screenStream.getTracks().forEach((t) => t.stop()); screenStream = null; }
    isScreenSharing = false;
    stopListening();
    await requestScreenShare();
  }

  function clearTranscript() { transcript = []; }
  function scrollTranscript() { setTimeout(() => { if (transcriptEl) transcriptEl.scrollTop = transcriptEl.scrollHeight; }, 50); }
  function scrollAnswers() { setTimeout(() => { if (answersEl) answersEl.scrollTop = answersEl.scrollHeight; }, 50); }

  /** "Answer" button: takes the last interviewer transcript entry and generates an AI answer */
  function handleAnswerButton() {
    // Find the last interviewer message in transcript
    const lastInterviewerMsg = [...transcript].reverse().find(t => t.speaker === 'interviewer');
    if (lastInterviewerMsg) {
      generateStreamingAnswer(lastInterviewerMsg.content, 'general');
    } else if (manualInput.trim()) {
      handleSendManual();
    } else {
      // No transcript yet — prompt user
      alert('No interviewer question detected yet. Type one manually or wait for transcription.');
    }
  }

  /** Take a screenshot of the shared screen and get AI to answer based on it */
  async function takeScreenshot() {
    if (!videoEl || !screenStream) {
      alert('No screen is being shared. Share your screen first.');
      return;
    }
    try {
      const canvas = document.createElement('canvas');
      canvas.width = videoEl.videoWidth;
      canvas.height = videoEl.videoHeight;
      const ctx = canvas.getContext('2d');
      if (!ctx) return;
      ctx.drawImage(videoEl, 0, 0);
      const base64Image = canvas.toDataURL('image/png');

      // Show a thinking state
      const answerIdx = aiAnswers.length;
      aiAnswers = [...aiAnswers, { question: '📸 Screenshot analysis', answer: '', timestamp: currentTime(), streaming: true, category: 'screenshot' }];
      isThinking = true;
      scrollAnswers();

      // Send screenshot to backend for vision analysis
      const token = localStorage.getItem('access_token');
      const headers: Record<string, string> = { 'Content-Type': 'application/json' };
      if (token) headers['Authorization'] = `Bearer ${token}`;

      const res = await fetch(`http://localhost:8001/api/v1/meetings/sessions/${sessionId}/screenshot-assist`, {
        method: 'POST',
        headers,
        body: JSON.stringify({ image: base64Image }),
      });

      if (res.ok && res.body) {
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let fullAnswer = '';

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          const chunk = decoder.decode(value, { stream: true });
          const lines = chunk.split('\n');
          for (const line of lines) {
            if (line.startsWith('data: ')) {
              const dataStr = line.slice(6).trim();
              if (dataStr === '[DONE]') break;
              try {
                const data = JSON.parse(dataStr);
                if (data.content) {
                  fullAnswer += data.content;
                  aiAnswers = aiAnswers.map((a, i) => i === answerIdx ? { ...a, answer: fullAnswer } : a);
                  scrollAnswers();
                }
              } catch { /* skip */ }
            }
          }
        }
        aiAnswers = aiAnswers.map((a, i) => i === answerIdx ? { ...a, answer: fullAnswer || 'No response generated.', streaming: false } : a);
      } else {
        // Fallback: use text-based assist with a description
        const errorText = await res.text().catch(() => '');
        aiAnswers = aiAnswers.map((a, i) => i === answerIdx ? { ...a, answer: `Could not analyze screenshot: ${errorText || res.statusText}`, streaming: false } : a);
      }
    } catch (e) {
      console.error('Screenshot analysis failed:', e);
    } finally {
      isThinking = false;
    }
  }

  async function handleEndSession() {
    if (!session) return;
    stopAll();
    try { session = await endSession(sessionId); showEndConfirm = false; } catch (e) { error = e instanceof Error ? e.message : 'Failed'; }
  }

  $effect(() => { if (videoEl && screenStream) videoEl.srcObject = screenStream; });
</script>

<svelte:head>
  <title>{session?.title || 'Session'} - Krysa AI</title>
</svelte:head>

<div class="h-screen flex flex-col bg-white overflow-hidden">
  {#if isLoading}
    <div class="flex-1 flex items-center justify-center"><div class="w-8 h-8 border-4 border-gray-200 border-t-blue-500 rounded-full animate-spin"></div></div>
  {:else if session}

    <!-- Screen Share Prompt Modal -->
    {#if showScreenSharePrompt}
      <div class="fixed inset-0 z-50 flex items-center justify-center p-4">
        <div class="absolute inset-0 bg-black/70 backdrop-blur-sm"></div>
        <div class="relative bg-white rounded-2xl shadow-2xl w-full max-w-lg p-8">
          <div class="flex items-center justify-between mb-5">
            <h3 class="text-xl font-bold text-gray-900">Start Listening</h3>
            <button onclick={skipScreenShare} class="p-1.5 text-gray-400 hover:text-gray-600 rounded-lg hover:bg-gray-100">
              <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" /></svg>
            </button>
          </div>
          <p class="text-sm text-gray-600 mb-5">Krysa AI captures <strong>both voices</strong> with speaker diarization for real-time answers.</p>
          <div class="space-y-3 mb-6">
            <div class="flex items-center gap-4 px-4 py-3 rounded-xl bg-orange-50 border border-orange-200">
              <span class="text-xl">🖥️</span>
              <div>
                <p class="text-sm font-medium text-gray-900">Screen Audio → Interviewer</p>
                <p class="text-[10px] text-gray-500">Share Zoom/Teams tab with "Share tab audio"</p>
              </div>
            </div>
            <div class="flex items-center gap-4 px-4 py-3 rounded-xl bg-blue-50 border border-blue-200">
              <span class="text-xl">🎤</span>
              <div>
                <p class="text-sm font-medium text-gray-900">Microphone → You (candidate)</p>
                <p class="text-[10px] text-gray-500">Your voice is identified separately</p>
              </div>
            </div>
            <div class="flex items-center gap-4 px-4 py-3 rounded-xl bg-green-50 border border-green-200">
              <span class="text-xl">⚡</span>
              <div>
                <p class="text-sm font-medium text-gray-900">AI answers interviewer questions in real-time</p>
                <p class="text-[10px] text-gray-500">Streaming answers with resume context</p>
              </div>
            </div>
          </div>
          {#if shareError}
            <div class="px-4 py-2.5 rounded-xl bg-red-50 border border-red-200 text-sm text-red-600 mb-4">{shareError}</div>
          {/if}
          <button onclick={requestScreenShare} class="w-full py-3.5 text-sm font-medium bg-blue-600 text-white rounded-xl hover:bg-blue-700 mb-3 flex items-center justify-center gap-2">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" /></svg>
            Share Screen + Start
          </button>
          <button onclick={skipScreenShare} class="w-full py-2.5 text-xs text-gray-500 hover:text-gray-700 rounded-xl">
            Skip — I'll type manually
          </button>
        </div>
      </div>
    {/if}

    <!-- End Confirm -->
    {#if showEndConfirm}
      <div class="fixed inset-0 z-[9999] flex items-center justify-center">
        <button class="absolute inset-0 bg-black/50" onclick={() => (showEndConfirm = false)} aria-label="close"></button>
        <div class="relative bg-white rounded-2xl shadow-2xl w-full max-w-sm mx-4 p-6">
          <h3 class="text-lg font-bold text-gray-900 mb-3">End Session?</h3>
          <p class="text-sm text-gray-600 mb-6">Stops recording and saves transcript.</p>
          <div class="flex gap-3">
            <button onclick={() => (showEndConfirm = false)} class="flex-1 py-2.5 border border-gray-300 rounded-xl text-sm font-medium text-gray-700 hover:bg-gray-50">Cancel</button>
            <button onclick={handleEndSession} class="flex-1 py-2.5 bg-red-600 text-white rounded-xl text-sm font-medium hover:bg-red-700">End</button>
          </div>
        </div>
      </div>
    {/if}

    <!-- MAIN LAYOUT -->
    {#if session.status === 'completed' || session.status === 'cancelled'}
      <!-- ═══ POST-MEETING SUMMARY ═══ -->
      <div class="flex-1 overflow-y-auto">
        <div class="max-w-5xl mx-auto px-6 py-8">
          <!-- Header -->
          <div class="flex items-center gap-3 mb-8">
            <a href="/meetings" class="p-2 hover:bg-gray-100 rounded-lg" aria-label="Back">
              <svg class="w-5 h-5 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" /></svg>
            </a>
            <div class="flex-1">
              <h1 class="text-xl font-bold text-gray-900">{session.title}</h1>
              <p class="text-sm text-gray-500">{session.role}{session.company ? ` · ${session.company}` : ''} · {session.session_type}</p>
            </div>
            <span class="px-3 py-1 text-xs font-medium rounded-full bg-green-100 text-green-700">✓ Completed</span>
          </div>

          <!-- Stats Row -->
          <div class="grid grid-cols-4 gap-4 mb-8">
            <div class="bg-gray-50 rounded-xl p-4 text-center border">
              <p class="text-2xl font-bold text-gray-900">{Math.floor(session.duration_seconds / 60)}</p>
              <p class="text-xs text-gray-500">Minutes</p>
            </div>
            <div class="bg-gray-50 rounded-xl p-4 text-center border">
              <p class="text-2xl font-bold text-gray-900">{transcript.length}</p>
              <p class="text-xs text-gray-500">Exchanges</p>
            </div>
            <div class="bg-gray-50 rounded-xl p-4 text-center border">
              <p class="text-2xl font-bold text-gray-900">{transcript.filter(t => t.speaker === 'interviewer').length}</p>
              <p class="text-xs text-gray-500">Questions Asked</p>
            </div>
            <div class="bg-gray-50 rounded-xl p-4 text-center border">
              <p class="text-2xl font-bold text-gray-900">{sessionSummary?.overall_rating || '—'}</p>
              <p class="text-xs text-gray-500">Rating</p>
            </div>
          </div>

          <!-- AI Summary Section -->
          {#if summaryLoading}
            <div class="bg-blue-50 border border-blue-200 rounded-xl p-6 mb-8 flex items-center gap-3">
              <div class="w-5 h-5 border-2 border-blue-300 border-t-blue-600 rounded-full animate-spin"></div>
              <p class="text-sm text-blue-700">Generating post-meeting analysis...</p>
            </div>
          {:else if summaryError}
            <div class="bg-red-50 border border-red-200 rounded-xl p-6 mb-8">
              <p class="text-sm text-red-600 mb-2">{summaryError}</p>
              <button onclick={loadSummary} class="text-xs text-red-700 underline hover:no-underline">Retry</button>
            </div>
          {:else if sessionSummary}
            <!-- Overview -->
            <div class="bg-gradient-to-r from-blue-50 to-indigo-50 border border-blue-200 rounded-xl p-6 mb-6">
              <h2 class="text-sm font-semibold text-blue-800 mb-2">📋 Meeting Summary</h2>
              <p class="text-sm text-gray-800 leading-relaxed">{sessionSummary.summary}</p>
            </div>

            <!-- Two-column layout -->
            <div class="grid grid-cols-2 gap-6 mb-8">
              <!-- Topics Discussed -->
              <div class="bg-white border rounded-xl p-5">
                <h3 class="text-sm font-semibold text-gray-900 mb-3 flex items-center gap-2">
                  <span class="w-5 h-5 bg-purple-100 rounded flex items-center justify-center text-[10px]">💡</span>
                  Topics Discussed
                </h3>
                {#if sessionSummary.topics.length > 0}
                  <div class="flex flex-wrap gap-2">
                    {#each sessionSummary.topics as topic}
                      <span class="px-2.5 py-1 text-xs bg-purple-50 text-purple-700 rounded-full border border-purple-200">{topic}</span>
                    {/each}
                  </div>
                {:else}
                  <p class="text-xs text-gray-400">No topics identified</p>
                {/if}
              </div>

              <!-- Key Takeaways -->
              <div class="bg-white border rounded-xl p-5">
                <h3 class="text-sm font-semibold text-gray-900 mb-3 flex items-center gap-2">
                  <span class="w-5 h-5 bg-green-100 rounded flex items-center justify-center text-[10px]">🎯</span>
                  Key Takeaways
                </h3>
                {#if sessionSummary.key_takeaways && sessionSummary.key_takeaways.length > 0}
                  <ul class="space-y-1.5">
                    {#each sessionSummary.key_takeaways as takeaway}
                      <li class="text-xs text-gray-700 flex items-start gap-2">
                        <span class="text-green-500 mt-0.5">•</span>
                        {takeaway}
                      </li>
                    {/each}
                  </ul>
                {:else}
                  <p class="text-xs text-gray-400">No takeaways</p>
                {/if}
              </div>
            </div>

            <!-- Q&A Pairs -->
            {#if sessionSummary.qa_pairs && sessionSummary.qa_pairs.length > 0}
              <div class="bg-white border rounded-xl p-5 mb-6">
                <h3 class="text-sm font-semibold text-gray-900 mb-4 flex items-center gap-2">
                  <span class="w-5 h-5 bg-blue-100 rounded flex items-center justify-center text-[10px]">❓</span>
                  Questions &amp; Answers
                </h3>
                <div class="space-y-4">
                  {#each sessionSummary.qa_pairs as qa, i}
                    <div class="border-l-2 pl-4 {qa.quality === 'good' ? 'border-green-400' : qa.quality === 'needs_improvement' ? 'border-orange-400' : 'border-gray-300'}">
                      <p class="text-xs font-medium text-gray-900 mb-1">Q: {qa.question}</p>
                      <p class="text-xs text-gray-600 mb-1">A: {qa.answer_given}</p>
                      <span class="text-[10px] px-1.5 py-0.5 rounded {qa.quality === 'good' ? 'bg-green-50 text-green-700' : qa.quality === 'needs_improvement' ? 'bg-orange-50 text-orange-700' : 'bg-gray-50 text-gray-600'}">{qa.quality}</span>
                    </div>
                  {/each}
                </div>
              </div>
            {/if}

            <!-- Insights -->
            {#if sessionSummary.insights && sessionSummary.insights.length > 0}
              <div class="bg-white border rounded-xl p-5 mb-6">
                <h3 class="text-sm font-semibold text-gray-900 mb-4 flex items-center gap-2">
                  <span class="w-5 h-5 bg-amber-100 rounded flex items-center justify-center text-[10px]">✨</span>
                  Performance Insights
                </h3>
                <div class="space-y-2.5">
                  {#each sessionSummary.insights as insight}
                    <div class="flex items-start gap-2.5">
                      <span class="shrink-0 mt-0.5 w-5 h-5 rounded flex items-center justify-center text-[10px] {insight.type === 'strength' ? 'bg-green-100 text-green-600' : insight.type === 'weakness' ? 'bg-red-100 text-red-600' : insight.type === 'suggestion' ? 'bg-blue-100 text-blue-600' : 'bg-gray-100 text-gray-600'}">
                        {insight.type === 'strength' ? '�' : insight.type === 'weakness' ? '⚠️' : insight.type === 'suggestion' ? '💡' : '👁️'}
                      </span>
                      <div>
                        <span class="text-[10px] font-medium uppercase text-gray-400">{insight.type}</span>
                        <p class="text-xs text-gray-700">{insight.text}</p>
                      </div>
                    </div>
                  {/each}
                </div>
              </div>
            {/if}

            <!-- Next Steps -->
            {#if sessionSummary.next_steps && sessionSummary.next_steps.length > 0}
              <div class="bg-white border rounded-xl p-5 mb-6">
                <h3 class="text-sm font-semibold text-gray-900 mb-3 flex items-center gap-2">
                  <span class="w-5 h-5 bg-indigo-100 rounded flex items-center justify-center text-[10px]">📌</span>
                  Next Steps
                </h3>
                <ul class="space-y-2">
                  {#each sessionSummary.next_steps as step, i}
                    <li class="flex items-start gap-2.5 text-xs text-gray-700">
                      <span class="shrink-0 w-5 h-5 rounded-full bg-indigo-50 border border-indigo-200 flex items-center justify-center text-[9px] font-bold text-indigo-600">{i + 1}</span>
                      {step}
                    </li>
                  {/each}
                </ul>
              </div>
            {/if}
          {/if}

          <!-- Full Transcript (collapsible) -->
          <details class="mb-8">
            <summary class="cursor-pointer flex items-center justify-between p-4 bg-gray-50 border rounded-xl hover:bg-gray-100">
              <span class="text-sm font-semibold text-gray-900 flex items-center gap-2">📝 Full Transcript ({transcript.length} entries)</span>
              <button onclick={(e) => { e.preventDefault(); const t = transcript.map(en => `[${en.speaker}] ${en.content}`).join('\n'); navigator.clipboard.writeText(t); }} class="px-3 py-1 text-xs border rounded-lg text-gray-600 hover:bg-white">📋 Copy</button>
            </summary>
            <div class="mt-2 bg-white rounded-xl border divide-y max-h-[500px] overflow-y-auto">
              {#each transcript as entry (entry.id)}
                <div class="px-5 py-3 flex items-start gap-3">
                  <div class="w-6 h-6 rounded-full shrink-0 flex items-center justify-center text-[9px] font-bold mt-0.5 {entry.speaker === 'candidate' ? 'bg-blue-100 text-blue-700' : 'bg-orange-100 text-orange-700'}">
                    {entry.speaker === 'candidate' ? 'Y' : 'I'}
                  </div>
                  <div class="flex-1">
                    <div class="flex items-center gap-2 mb-0.5">
                      <span class="text-[10px] font-medium {entry.speaker === 'candidate' ? 'text-blue-600' : 'text-orange-600'}">
                        {entry.speaker === 'candidate' ? 'You' : 'Interviewer'}
                      </span>
                      <span class="text-[9px] text-gray-400">{Math.floor(entry.timestamp_ms / 60000)}:{((entry.timestamp_ms / 1000) % 60).toFixed(0).padStart(2, '0')}</span>
                    </div>
                    <p class="text-xs text-gray-800 leading-relaxed">{entry.content}</p>
                  </div>
                </div>
              {/each}
            </div>
          </details>

          <!-- Session Info -->
          <div class="bg-gray-50 rounded-xl border p-5">
            <h3 class="text-xs font-semibold text-gray-500 uppercase mb-3">Session Details</h3>
            <div class="grid grid-cols-2 gap-3 text-xs">
              <div><span class="text-gray-500">Type:</span> <span class="text-gray-800 capitalize">{session.session_type}</span></div>
              <div><span class="text-gray-500">AI Mode:</span> <span class="text-gray-800">{session.ai_mode}</span></div>
              <div><span class="text-gray-500">Started:</span> <span class="text-gray-800">{session.started_at ? new Date(session.started_at).toLocaleString() : 'N/A'}</span></div>
              <div><span class="text-gray-500">Ended:</span> <span class="text-gray-800">{session.ended_at ? new Date(session.ended_at).toLocaleString() : 'N/A'}</span></div>
            </div>
          </div>
        </div>
      </div>

    {:else}
      <!-- ═══ LIVE SESSION UI ═══ -->
      <div class="flex-1 flex overflow-hidden">

      <!-- ═══ LEFT SIDE: Screen + Transcript ═══ -->
      <div class="w-[440px] flex flex-col border-r border-gray-200 shrink-0">
        <!-- Screen Preview -->
        {#if isScreenSharing && screenStream}
          <div class="relative bg-black">
            <div class="absolute top-2 left-2 z-10 flex items-center gap-2">
              <button onclick={() => { if (videoEl) videoEl.requestFullscreen?.(); }} class="px-2 py-1 bg-black/60 text-white text-[10px] rounded hover:bg-black/80">Fullscreen</button>
              <button onclick={changeTab} class="px-2 py-1 bg-black/60 text-white text-[10px] rounded hover:bg-black/80">Change Tab</button>
            </div>
            <!-- svelte-ignore a11y_media_has_caption -->
            <video bind:this={videoEl} autoplay muted playsinline class="w-full h-44 object-contain"></video>
          </div>
        {:else}
          <div class="h-44 bg-gray-900 flex items-center justify-center">
            <p class="text-sm text-gray-500">No screen shared</p>
          </div>
        {/if}

        <!-- Controls bar -->
        <div class="flex items-center justify-between px-4 py-2 border-b border-gray-200 bg-gray-50">
          <div class="flex items-center gap-3">
            <button onclick={stopAll} class="flex items-center gap-1.5 text-xs text-gray-700 hover:text-red-600 font-medium">
              Stop
              {#if isListening}
                <span class="w-2 h-2 bg-red-500 rounded-full animate-pulse"></span>
              {:else}
                <span class="w-2 h-2 bg-gray-400 rounded-full"></span>
              {/if}
            </button>
            <button onclick={clearTranscript} class="flex items-center gap-1 text-xs text-gray-500 hover:text-gray-700">✕ Clear</button>
          </div>
          <div class="flex items-center gap-1.5 text-xs text-gray-500">
            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 12a9 9 0 01-9 9m9-9a9 9 0 00-9-9m9 9H3m9 9a9 9 0 01-9-9m9 9c1.657 0 3-4.03 3-9s-1.343-9-3-9m0 18c-1.657 0-3-4.03-3-9s1.343-9 3-9" /></svg>
            {selectedLang}
          </div>
        </div>

        <!-- Live Transcript -->
        <div bind:this={transcriptEl} class="flex-1 overflow-y-auto px-4 py-3 space-y-2">
          {#if !isListening && !isScreenSharing && transcript.length === 0}
            <div class="text-center py-12 text-gray-400 text-sm">
              Transcript will appear here.
            </div>
          {:else if isListening && transcript.length === 0 && !interimTranscript}
            <div class="text-center py-12">
              <p class="text-gray-400 text-sm">Listening with speaker diarization...</p>
              <p class="text-[10px] text-gray-400 mt-2">Make sure you shared with "Share tab audio" enabled</p>
            </div>
          {/if}

          {#each transcript as entry (entry.id)}
            <div class="text-right">
              <p class="text-sm text-gray-800 leading-relaxed inline-block text-right max-w-[90%]">{entry.content}</p>
              <p class="text-[10px] text-gray-400 mt-0.5">
                {entry.speaker === 'candidate' ? 'You' : 'You'} · {new Date(entry.created_at).toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true })}
              </p>
            </div>
          {/each}

          {#if interimTranscript}
            <div class="text-right">
              <p class="text-sm text-gray-400 italic inline-block">{interimTranscript}</p>
            </div>
          {/if}
        </div>

        <!-- Manual input (left panel) - bottom: REMOVED per user request -->
      </div>

      <!-- ═══ RIGHT SIDE: AI Q&A ═══ -->
      <div class="flex-1 flex flex-col min-w-0">
        <!-- Right Header -->
        <div class="flex items-center justify-between px-5 py-3 border-b border-gray-200">
          <div class="flex items-center gap-2">
            <div class="w-7 h-7 bg-green-500 rounded-lg flex items-center justify-center">
              <span class="text-white text-xs font-bold">K</span>
            </div>
            <span class="font-semibold text-gray-900 text-sm">KrysaAI</span>
          </div>
          <div class="flex items-center gap-3">
            <div class="flex items-center gap-1.5 text-xs text-red-500">
              <svg class="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/></svg>
              {timerDisplay()}
            </div>
            <button onclick={() => (showEndConfirm = true)} class="px-4 py-1.5 bg-red-500 text-white text-xs rounded-full font-medium hover:bg-red-600">End</button>
          </div>
        </div>

        <!-- AI Answers Area -->
        <div bind:this={answersEl} class="flex-1 overflow-y-auto px-5 py-4 space-y-5">
          {#if aiAnswers.length === 0 && pendingQuestions.length === 0 && !isThinking}
            <div class="text-center py-20 text-gray-400">
              <p class="text-sm font-medium">No messages yet.</p>
              <p class="text-xs mt-1">Click "AI Answer" to start!</p>
            </div>
          {/if}

          <!-- Pending questions (Manual mode) -->
          {#each pendingQuestions as item, i (i)}
            <div class="space-y-2 p-3 bg-orange-50 border border-orange-200 rounded-xl">
              <div class="flex items-start gap-2">
                <span class="text-sm">💬</span>
                <div class="flex-1">
                  <div class="flex items-center gap-2">
                    <p class="text-sm text-gray-800 font-medium">{item.question}</p>
                    <span class="text-[9px] px-1.5 py-0.5 rounded bg-orange-100 text-orange-600">{item.category}</span>
                  </div>
                  <p class="text-[10px] text-gray-400 mt-1">{item.timestamp} · confidence: {(item.confidence * 100).toFixed(0)}%</p>
                </div>
              </div>
              <button onclick={() => handleAnswerThis(item.question)} class="ml-6 px-3 py-1.5 text-xs font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700">
                Generate Answer
              </button>
            </div>
          {/each}

          <!-- Streaming/completed answers -->
          {#each aiAnswers as item, i (i)}
            <div class="space-y-2">
              <div class="flex items-start gap-2">
                <span class="text-sm">💬</span>
                <div class="flex-1">
                  <div class="flex items-center gap-2">
                    <p class="text-sm text-gray-600"><strong>Q:</strong> {item.question}</p>
                    {#if item.category}
                      <span class="text-[9px] px-1.5 py-0.5 rounded bg-blue-50 text-blue-600">{item.category}</span>
                    {/if}
                  </div>
                </div>
              </div>
              <div class="flex items-start gap-2">
                <span class="text-sm">⭐</span>
                <div class="flex-1">
                  {#if item.streaming && !item.answer}
                    <div class="flex items-center gap-2 text-sm text-blue-500">
                      <span class="w-2 h-2 bg-blue-500 rounded-full animate-pulse"></span>
                      Generating...
                    </div>
                  {:else}
                    <p class="text-sm text-gray-900 leading-relaxed whitespace-pre-wrap">{item.answer}{#if item.streaming}<span class="inline-block w-1.5 h-4 bg-blue-500 animate-pulse ml-0.5"></span>{/if}</p>
                  {/if}
                  <p class="text-[10px] text-gray-400 mt-1">{item.timestamp}</p>
                </div>
                {#if item.answer && !item.streaming}
                  <button onclick={() => navigator.clipboard.writeText(item.answer)} class="p-1 text-gray-300 hover:text-gray-600 shrink-0" title="Copy">
                    <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" /></svg>
                  </button>
                {/if}
              </div>
              {#if i < aiAnswers.length - 1}<hr class="border-gray-100" />{/if}
            </div>
          {/each}

          {#if isThinking && aiAnswers.length === 0}
            <div class="flex items-center gap-2 text-sm text-blue-500">
              <span class="w-2 h-2 bg-blue-500 rounded-full animate-pulse"></span>
              Generating answer...
            </div>
          {/if}
        </div>

        <!-- Right panel: Manual message input -->
        <div class="border-t border-gray-200 px-5 py-3">
          <div class="flex items-center gap-2">
            <input type="text" bind:value={rightPanelInput} onkeydown={handleRightPanelKeydown} placeholder="Type a manual message..." class="flex-1 px-3 py-2 border border-gray-200 rounded-full text-sm text-gray-900 focus:outline-none focus:ring-2 focus:ring-blue-500" />
            <button onclick={takeScreenshot} class="p-2 text-gray-400 hover:text-gray-600 border border-gray-200 rounded-full" title="Screenshot">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 9a2 2 0 012-2h.93a2 2 0 001.664-.89l.812-1.22A2 2 0 0110.07 4h3.86a2 2 0 011.664.89l.812 1.22A2 2 0 0018.07 7H19a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2V9z" /><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 13a3 3 0 11-6 0 3 3 0 016 0z" /></svg>
            </button>
            <button onclick={handleSendRightPanel} disabled={!rightPanelInput.trim()} class="px-4 py-2 text-sm font-medium text-gray-600 border border-gray-200 rounded-full hover:bg-gray-50 disabled:opacity-40">Send</button>
          </div>
        </div>

        <!-- Bottom Action Buttons: Answer + Screenshot -->
        <div class="border-t border-gray-200 px-5 py-3 flex items-center gap-3">
          <button onclick={handleAnswerButton} class="flex-1 py-3 bg-blue-600 text-white text-sm font-semibold rounded-full hover:bg-blue-700 flex items-center justify-center gap-2">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z" /></svg>
            Answer
          </button>
          <button onclick={takeScreenshot} class="flex items-center gap-2 px-5 py-3 text-sm font-medium text-gray-600 border border-gray-200 rounded-full hover:bg-gray-50">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 9a2 2 0 012-2h.93a2 2 0 001.664-.89l.812-1.22A2 2 0 0110.07 4h3.86a2 2 0 011.664.89l.812 1.22A2 2 0 0018.07 7H19a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2V9z" /><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 13a3 3 0 11-6 0 3 3 0 016 0z" /></svg>
            Screenshot
          </button>
          <button onclick={() => { aiAnswers = []; pendingQuestions = []; }} class="px-4 py-3 text-xs text-gray-400 hover:text-gray-600 border border-gray-200 rounded-full">Clear</button>
        </div>
      </div>
    </div>
    {/if}

  {:else}
    <div class="flex-1 flex items-center justify-center"><p class="text-gray-400">{error || 'Session not found'}</p></div>
  {/if}
</div>
