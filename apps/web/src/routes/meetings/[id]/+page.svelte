<script lang="ts">
  import { page } from '$app/stores';
  import { onMount, onDestroy } from 'svelte';
  import { goto } from '$app/navigation';
  import type { MeetingSession, TranscriptEntry } from '$lib/types/meetings';
  import { getSession, startSession, endSession, getTranscript, addTranscript, getAIAssist } from '$lib/services/meetings';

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

  // AI
  let aiAnswers = $state<Array<{ question: string; answer: string; timestamp: string }>>([]);
  let isThinking = $state(false);
  let autoAnswer = $state(true);

  // UI
  let showEndConfirm = $state(false);
  let transcriptEl = $state<HTMLDivElement | null>(null);
  let answersEl = $state<HTMLDivElement | null>(null);
  let manualInput = $state('');
  let videoEl = $state<HTMLVideoElement | null>(null);

  const timerDisplay = $derived(() => {
    const m = Math.floor(elapsedSeconds / 60);
    const s = elapsedSeconds % 60;
    return `${m} mins`;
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
        elapsedSeconds = Math.floor((Date.now() - new Date(session.started_at).getTime()) / 1000);
        startTimer();
      }
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to load session';
    } finally {
      isLoading = false;
    }
  });

  onDestroy(() => { stopAll(); });

  function stopAll() {
    stopTimer();
    stopListening();
    if (screenStream) { screenStream.getTracks().forEach((t) => t.stop()); screenStream = null; }
    isScreenSharing = false;
  }

  function startTimer() {
    if (timerInterval) return;
    timerInterval = setInterval(() => { elapsedSeconds++; }, 1000);
  }
  function stopTimer() {
    if (timerInterval) { clearInterval(timerInterval); timerInterval = null; }
  }

  // Screen Share + Mic (captures BOTH voices)
  async function requestScreenShare() {
    shareError = '';
    try {
      // Step 1: Capture screen with audio (interviewer's voice from Zoom/Teams/Meet)
      const stream = await navigator.mediaDevices.getDisplayMedia({
        video: true,
        audio: { echoCancellation: false, noiseSuppression: false, autoGainControl: false },
      });
      screenStream = stream;
      isScreenSharing = true;
      showScreenSharePrompt = false;

      // Step 2: Also capture user's microphone (your voice)
      try {
        const micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
        // Add mic track to the stream so speech recognition hears both
        micStream.getAudioTracks().forEach(track => stream.addTrack(track));
      } catch {
        // Mic denied — still works with screen audio only
        console.warn('Microphone access denied, using screen audio only');
      }

      // Start session
      if (session && session.status === 'draft') { session = await startSession(sessionId); }
      if (!timerInterval) {
        if (session?.started_at) elapsedSeconds = Math.floor((Date.now() - new Date(session.started_at).getTime()) / 1000);
        startTimer();
      }

      // Start speech recognition (hears both screen audio + mic)
      startListening();

      // Handle stop
      stream.getVideoTracks()[0].addEventListener('ended', () => { isScreenSharing = false; screenStream = null; stopListening(); });
    } catch (e) {
      if (e instanceof Error && e.name === 'NotAllowedError') shareError = 'Screen sharing denied. Please allow screen access.';
      else shareError = 'Could not access screen. Make sure to check "Share audio".';
    }
  }

  function skipScreenShare() {
    showScreenSharePrompt = false;
    if (session && session.status === 'draft') {
      startSession(sessionId).then((s) => { session = s; if (s.started_at) elapsedSeconds = Math.floor((Date.now() - new Date(s.started_at).getTime()) / 1000); startTimer(); });
    } else if (!timerInterval && session?.status === 'active') { startTimer(); }
  }

  // ─── Real-Time Transcription via Deepgram WebSocket ─────────────────────────
  // Captures audio directly from the screen share tab (interviewer + you)
  // Sends raw audio bytes to Deepgram → gets transcription back in real-time

  let deepgramSocket: WebSocket | null = null;
  let mediaRecorder: MediaRecorder | null = null;
  let deepgramReady = $state(false);

  async function startListening() {
    if (!screenStream) return;

    // Get audio tracks from screen share (this IS the interviewer's audio!)
    const audioTracks = screenStream.getAudioTracks();
    if (audioTracks.length === 0) {
      // No audio track — user didn't check "Share tab audio"
      interimTranscript = '⚠️ No audio detected. Re-share with "Share tab audio" enabled.';
      return;
    }

    // Create audio-only stream from the screen share
    const audioStream = new MediaStream(audioTracks);

    // Also try to add mic for YOUR voice
    try {
      const micStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      // Merge both audio sources using AudioContext
      const audioContext = new AudioContext();
      const screenSource = audioContext.createMediaStreamSource(audioStream);
      const micSource = audioContext.createMediaStreamSource(micStream);
      const destination = audioContext.createMediaStreamDestination();
      screenSource.connect(destination);
      micSource.connect(destination);

      // Use merged stream (both voices)
      startDeepgramTranscription(destination.stream);
    } catch {
      // Mic denied — use screen audio only (interviewer only)
      startDeepgramTranscription(audioStream);
    }

    isListening = true;
  }

  function startDeepgramTranscription(audioStream: MediaStream) {
    // Connect to our backend WebSocket proxy
    const token = localStorage.getItem('access_token');
    const wsUrl = `ws://localhost:8001/api/v1/meetings/transcribe-ws?token=${token || ''}`;
    deepgramSocket = new WebSocket(wsUrl);

    deepgramSocket.onopen = () => {
      deepgramReady = true;
      console.log('🎙️ Deepgram connected — transcription active');

      // Start recording audio and sending chunks
      try {
        mediaRecorder = new MediaRecorder(audioStream, { mimeType: 'audio/webm;codecs=opus' });
      } catch {
        // Fallback mime type
        mediaRecorder = new MediaRecorder(audioStream);
      }

      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0 && deepgramSocket?.readyState === WebSocket.OPEN) {
          deepgramSocket.send(event.data);
        }
      };

      // Send audio chunks every 250ms for low latency
      mediaRecorder.start(250);
    };

    deepgramSocket.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);

        if (data.type === 'transcript') {
          if (data.is_final) {
            const text = data.text.trim();
            if (text) {
              handleRecognizedSpeech(text, data.speaker || 'interviewer');
            }
            interimTranscript = '';
          } else {
            interimTranscript = data.text;
          }
        } else if (data.type === 'error') {
          console.warn('Deepgram error:', data.message);
          // Fallback to browser Speech Recognition
          stopListening();
          startBrowserSpeechRecognition();
          isListening = true;
        }
      } catch { /* ignore parse errors */ }
    };

    deepgramSocket.onerror = (e) => {
      console.warn('WebSocket error, falling back to browser Speech Recognition');
      deepgramReady = false;
      startBrowserSpeechRecognition();
    };

    deepgramSocket.onclose = () => {
      deepgramReady = false;
      // Only reconnect if still listening and not intentionally stopped
      if (isListening && isSessionLive && screenStream) {
        setTimeout(() => { if (isListening) startDeepgramTranscription(audioStream); }, 3000);
      }
    };
  }

  // Fallback: Browser Speech Recognition (only hears mic)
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
      if (final) handleRecognizedSpeech(final.trim(), 'user');
    };
    recognition.onerror = () => {};
    recognition.onend = () => { if (isListening && isSessionLive) try { recognition.start(); } catch {} };
    try { recognition.start(); } catch {}
  }

  function stopListening() {
    isListening = false;
    // Stop MediaRecorder
    if (mediaRecorder && mediaRecorder.state !== 'inactive') {
      try { mediaRecorder.stop(); } catch {}
    }
    mediaRecorder = null;
    // Close Deepgram WebSocket
    if (deepgramSocket) {
      try { deepgramSocket.close(); } catch {}
      deepgramSocket = null;
    }
    deepgramReady = false;
    // Stop browser speech recognition fallback
    if (recognition) try { recognition.stop(); } catch {}
    recognition = null;
    interimTranscript = '';
  }

  // Detected questions that haven't been answered yet (for Manual mode)
  let pendingQuestions = $state<Array<{ question: string; timestamp: string }>>([]);

  async function handleRecognizedSpeech(text: string, speaker: string = 'interviewer') {
    if (!text || !session) return;
    const entry = await addTranscript(sessionId, { speaker, content: text, timestamp_ms: elapsedSeconds * 1000 });
    transcript = [...transcript, entry];
    scrollTranscript();

    // Detect questions during live transcription
    if (isSessionLive && isLikelyQuestion(text)) {
      if (autoAnswer) {
        // Auto mode: generate answer immediately
        generateAIAnswer(text);
      } else {
        // Manual mode: show question in right panel with "Answer" button
        pendingQuestions = [...pendingQuestions, { question: text, timestamp: currentTime() }];
        scrollAnswers();
      }
    }
  }

  /**
   * Detect if text is likely a question that needs an AI answer.
   * Uses heuristics: question marks, question words, interrogative patterns.
   */
  function isLikelyQuestion(text: string): boolean {
    const lower = text.toLowerCase().trim();
    
    // Obvious: ends with question mark
    if (lower.endsWith('?')) return true;
    
    // Starts with question words
    const questionStarters = [
      'what', 'how', 'why', 'when', 'where', 'who', 'which',
      'can you', 'could you', 'would you', 'do you', 'did you',
      'have you', 'are you', 'is there', 'tell me', 'describe',
      'explain', 'walk me through', 'give me an example',
      'what\'s', 'how\'s', 'what are', 'how do', 'how would',
      'can you tell', 'could you explain', 'what is your',
      'what was', 'what were', 'how did', 'why did',
    ];
    
    for (const starter of questionStarters) {
      if (lower.startsWith(starter)) return true;
    }
    
    // Contains question patterns mid-sentence
    const questionPatterns = [
      'can you describe', 'tell us about', 'walk us through',
      'what do you think', 'how would you', 'what approach',
      'what experience', 'what challenges', 'how do you handle',
      'give an example', 'elaborate on', 'what tools',
      'what technologies', 'what is the difference',
    ];
    
    for (const pattern of questionPatterns) {
      if (lower.includes(pattern)) return true;
    }
    
    // Minimum length check — very short phrases are usually not questions
    if (lower.split(' ').length < 4) return false;
    
    return false;
  }

  // ─── Question Queue (processes one at a time) ────────────────────────────────
  let questionQueue = $state<string[]>([]);
  let isProcessingQueue = $state(false);

  async function generateAIAnswer(question: string) {
    // Add to queue
    questionQueue = [...questionQueue, question];
    // Process if not already processing
    if (!isProcessingQueue) processQueue();
  }

  async function processQueue() {
    if (isProcessingQueue || questionQueue.length === 0) return;
    isProcessingQueue = true;

    while (questionQueue.length > 0) {
      const question = questionQueue[0];
      questionQueue = questionQueue.slice(1);
      isThinking = true;

      try {
        const result = await getAIAssist(sessionId, question, 'answer');
        if (result.suggestion) {
          aiAnswers = [...aiAnswers, { question, answer: result.suggestion, timestamp: currentTime() }];
          scrollAnswers();
        }
      } catch { /* silent fail, move to next */ }
      finally { isThinking = false; }
    }

    isProcessingQueue = false;
  }

  async function handleSendManual() {
    if (!manualInput.trim()) return;
    const text = manualInput.trim();
    manualInput = '';
    // Manual input = what the interviewer said (you type what they asked)
    const entry = await addTranscript(sessionId, { speaker: 'interviewer', content: text, timestamp_ms: elapsedSeconds * 1000 });
    transcript = [...transcript, entry];
    scrollTranscript();
    // Always generate AI answer for manually typed questions (regardless of auto/manual mode)
    await generateAIAnswer(text);
  }

  async function handleAnswerThis(question: string) {
    // Manual "Answer" button — generate AI answer for a specific question
    // Remove from pending questions
    pendingQuestions = pendingQuestions.filter(q => q.question !== question);
    await generateAIAnswer(question);
  }

  function handleInputKeydown(e: KeyboardEvent) { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); handleSendManual(); } }

  function clearTranscript() { transcript = []; }

  function scrollTranscript() { setTimeout(() => { if (transcriptEl) transcriptEl.scrollTop = transcriptEl.scrollHeight; }, 50); }
  function scrollAnswers() { setTimeout(() => { if (answersEl) answersEl.scrollTop = answersEl.scrollHeight; }, 50); }

  async function handleEndSession() { if (!session) return; stopAll(); try { session = await endSession(sessionId); showEndConfirm = false; } catch (e) { error = e instanceof Error ? e.message : 'Failed'; } }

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
        <div class="relative glass-card rounded-3xl shadow-glow-lg w-full max-w-lg p-8">
          <div class="flex items-center justify-between mb-5">
            <h3 class="text-xl font-bold text-white">Start Listening</h3>
            <button onclick={skipScreenShare} class="p-1.5 text-gray-500 hover:text-white rounded-lg hover:bg-white/5"><svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" /></svg></button>
          </div>

          <p class="text-sm text-gray-400 mb-5">Krysa AI will capture <strong class="text-white">both voices</strong> to provide real-time transcription and answers.</p>

          <!-- Two-step capture explanation -->
          <div class="space-y-3 mb-6">
            <div class="flex items-center gap-4 px-4 py-3 rounded-xl bg-orange-500/5 border border-orange-500/20">
              <div class="w-10 h-10 rounded-lg bg-orange-500/10 flex items-center justify-center shrink-0">
                <span class="text-lg">🖥️</span>
              </div>
              <div>
                <p class="text-sm font-medium text-white">Screen Audio → Interviewer's voice</p>
                <p class="text-[10px] text-gray-500">Share your Zoom/Teams/Meet tab with "Share tab audio" checked</p>
              </div>
            </div>
            <div class="flex items-center gap-4 px-4 py-3 rounded-xl bg-blue-500/5 border border-blue-500/20">
              <div class="w-10 h-10 rounded-lg bg-blue-500/10 flex items-center justify-center shrink-0">
                <span class="text-lg">🎤</span>
              </div>
              <div>
                <p class="text-sm font-medium text-white">Microphone → Your voice</p>
                <p class="text-[10px] text-gray-500">Your built-in or external mic captures what you say</p>
              </div>
            </div>
            <div class="flex items-center gap-4 px-4 py-3 rounded-xl bg-brand-cyan/5 border border-brand-cyan/20">
              <div class="w-10 h-10 rounded-lg bg-brand-cyan/10 flex items-center justify-center shrink-0">
                <span class="text-lg">⚡</span>
              </div>
              <div>
                <p class="text-sm font-medium text-white">AI listens to both → generates answers</p>
                <p class="text-[10px] text-gray-500">Real-time transcription + smart responses appear instantly</p>
              </div>
            </div>
          </div>

          {#if shareError}
            <div class="px-4 py-2.5 rounded-xl bg-red-500/10 border border-red-500/20 text-sm text-red-400 mb-4">{shareError}</div>
          {/if}

          <button onclick={requestScreenShare} class="w-full btn-brand py-3.5 text-sm rounded-xl mb-3 flex items-center justify-center gap-2">
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" /></svg>
            Share Screen + Mic & Start Listening
          </button>
          <button onclick={skipScreenShare} class="w-full py-2.5 text-xs text-gray-500 hover:text-white rounded-xl transition-colors">
            Skip — I'll type the conversation manually
          </button>
        </div>
      </div>
    {/if}

    <!-- End Confirm -->
    {#if showEndConfirm}
      <div class="fixed inset-0 z-50 flex items-center justify-center">
        <button class="absolute inset-0 bg-black/50" onclick={() => (showEndConfirm = false)} aria-label="close"></button>
        <div class="relative bg-white rounded-2xl shadow-2xl w-full max-w-sm mx-4 p-6">
          <h3 class="text-lg font-bold mb-3">End Session?</h3>
          <p class="text-sm text-gray-600 mb-6">Stops recording and saves transcript.</p>
          <div class="flex gap-3">
            <button onclick={() => (showEndConfirm = false)} class="flex-1 py-2.5 border rounded-xl text-sm font-medium hover:bg-gray-50">Cancel</button>
            <button onclick={handleEndSession} class="flex-1 py-2.5 bg-red-600 text-white rounded-xl text-sm font-medium hover:bg-red-700">End</button>
          </div>
        </div>
      </div>
    {/if}

    <!-- MAIN LAYOUT -->
    {#if session.status === 'completed' || session.status === 'cancelled'}
      <!-- ═══ COMPLETED SESSION SUMMARY ═══ -->
      <div class="flex-1 overflow-y-auto">
        <div class="max-w-4xl mx-auto px-6 py-8">
          <!-- Header -->
          <div class="flex items-center gap-3 mb-8">
            <a href="/meetings" class="p-2 hover:bg-gray-100 rounded-lg" aria-label="Back">
              <svg class="w-5 h-5 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" /></svg>
            </a>
            <div class="flex-1">
              <h1 class="text-xl font-bold text-gray-900">{session.title}</h1>
              <p class="text-sm text-gray-500">{session.role}{session.company ? ` · ${session.company}` : ''} · {session.status}</p>
            </div>
            <span class="px-3 py-1 text-xs font-medium rounded-full bg-green-100 text-green-700">✓ Completed</span>
          </div>

          <!-- Stats -->
          <div class="grid grid-cols-3 gap-4 mb-8">
            <div class="bg-gray-50 rounded-xl p-4 text-center border">
              <p class="text-2xl font-bold text-gray-900">{Math.floor(session.duration_seconds / 60)}</p>
              <p class="text-xs text-gray-500">Minutes</p>
            </div>
            <div class="bg-gray-50 rounded-xl p-4 text-center border">
              <p class="text-2xl font-bold text-gray-900">{transcript.length}</p>
              <p class="text-xs text-gray-500">Transcript Entries</p>
            </div>
            <div class="bg-gray-50 rounded-xl p-4 text-center border">
              <p class="text-2xl font-bold text-gray-900">{session.credits_used || 'FREE'}</p>
              <p class="text-xs text-gray-500">Credits Used</p>
            </div>
          </div>

          <!-- Full Transcript -->
          <div class="mb-8">
            <div class="flex items-center justify-between mb-4">
              <h2 class="text-lg font-semibold text-gray-900">📝 Full Transcript</h2>
              <button
                onclick={() => {
                  const text = transcript.map(t => `[${t.speaker}] ${t.content}`).join('\n');
                  navigator.clipboard.writeText(text);
                }}
                class="px-3 py-1.5 text-xs border rounded-lg text-gray-600 hover:bg-gray-50"
              >
                📋 Copy All
              </button>
            </div>
            {#if transcript.length === 0}
              <div class="bg-gray-50 rounded-xl p-8 text-center border">
                <p class="text-gray-500">No transcript recorded for this session.</p>
              </div>
            {:else}
              <div class="bg-white rounded-xl border divide-y">
                {#each transcript as entry (entry.id)}
                  <div class="px-5 py-3 flex items-start gap-3">
                    <div class="w-7 h-7 rounded-full shrink-0 flex items-center justify-center text-[10px] font-bold mt-0.5 {entry.speaker === 'user' ? 'bg-blue-100 text-blue-700' : 'bg-orange-100 text-orange-700'}">
                      {entry.speaker === 'user' ? 'Y' : 'T'}
                    </div>
                    <div class="flex-1">
                      <div class="flex items-center gap-2 mb-0.5">
                        <span class="text-xs font-medium {entry.speaker === 'user' ? 'text-blue-600' : 'text-orange-600'}">
                          {entry.speaker === 'user' ? 'You' : 'Interviewer'}
                        </span>
                        <span class="text-[10px] text-gray-400">
                          {Math.floor(entry.timestamp_ms / 60000)}:{((entry.timestamp_ms / 1000) % 60).toFixed(0).padStart(2, '0')}
                        </span>
                      </div>
                      <p class="text-sm text-gray-800 leading-relaxed">{entry.content}</p>
                    </div>
                  </div>
                {/each}
              </div>
            {/if}
          </div>

          <!-- Session Info -->
          <div class="bg-gray-50 rounded-xl border p-5">
            <h3 class="text-sm font-semibold text-gray-700 mb-3">Session Details</h3>
            <div class="grid grid-cols-2 gap-3 text-sm">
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

      <!-- ═══ LEFT SIDE: Screen Preview + Transcript ═══ -->
      <div class="w-[440px] flex flex-col border-r border-gray-200 shrink-0">

        <!-- Screen Preview -->
        {#if isScreenSharing && screenStream}
          <div class="relative bg-black">
            <!-- Toolbar overlay -->
            <div class="absolute top-2 left-2 z-10 flex items-center gap-2">
              <button class="px-2 py-1 bg-black/60 text-white text-[10px] rounded flex items-center gap-1 hover:bg-black/80">
                <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 8V4m0 0h4M4 4l5 5m11-1V4m0 0h-4m4 0l-5 5M4 16v4m0 0h4m-4 0l5-5m11 5l-5-5m5 5v-4m0 4h-4" /></svg>
                Fullscreen
              </button>
              <button class="px-2 py-1 bg-black/60 text-white text-[10px] rounded hover:bg-black/80">Change Tab</button>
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
            <button onclick={clearTranscript} class="flex items-center gap-1 text-xs text-gray-500 hover:text-gray-700">
              ✕ Clear
            </button>
          </div>
          <div class="flex items-center gap-1.5 text-xs text-gray-500">
            <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 12a9 9 0 01-9 9m9-9a9 9 0 00-9-9m9 9H3m9 9a9 9 0 01-9-9m9 9c1.657 0 3-4.03 3-9s-1.343-9-3-9m0 18c-1.657 0-3-4.03-3-9s1.343-9 3-9" /></svg>
            {selectedLang}
          </div>
        </div>

        <!-- Live Transcript -->
        <div bind:this={transcriptEl} class="flex-1 overflow-y-auto px-4 py-3 space-y-4">
          {#if transcript.length === 0 && !interimTranscript}
            <div class="text-center py-12 text-gray-400 text-sm">
              {#if isListening}Listening to meeting audio...{:else}Transcript will appear here.{/if}
            </div>
          {/if}

          {#each transcript as entry (entry.id)}
            <div class="text-right">
              <p class="text-sm text-gray-800 leading-relaxed inline-block text-right max-w-[90%]">{entry.content}</p>
              <p class="text-[10px] text-gray-400 mt-0.5">
                {entry.speaker === 'user' ? 'You' : 'You'} · {currentTime()}
              </p>
            </div>
          {/each}

          {#if interimTranscript}
            <div class="text-right">
              <p class="text-sm text-gray-400 italic inline-block">{interimTranscript}</p>
              <p class="text-[10px] text-gray-400 mt-0.5">
                {#if deepgramReady}🟢 transcribing...{:else}listening...{/if}
              </p>
            </div>
          {/if}
        </div>

        <!-- Manual message input -->
        {#if isSessionLive}
          <div class="border-t border-gray-200 p-3">
            <p class="text-[10px] text-gray-500 mb-2">
              {#if isListening}
                🎧 Mic active — speak or play audio through speakers (not headphones) to transcribe both voices
              {:else}
                Type what the interviewer asked to get AI answers →
              {/if}
            </p>
            <div class="flex items-center gap-2">
              <input
                type="text"
                bind:value={manualInput}
                onkeydown={handleInputKeydown}
                placeholder="Type interviewer's question..."
                class="flex-1 px-3 py-2 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
              />
              <button onclick={handleSendManual} disabled={!manualInput.trim()} class="px-3 py-2 text-xs font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-40 shrink-0">
                Ask AI
              </button>
            </div>
          </div>
        {/if}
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
            <!-- Auto/Manual Toggle - prominent -->
            <button
              onclick={() => (autoAnswer = !autoAnswer)}
              class="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium rounded-full border transition-all {autoAnswer ? 'border-green-400 bg-green-50 text-green-700 shadow-sm' : 'border-orange-300 bg-orange-50 text-orange-700 shadow-sm'}"
              title={autoAnswer ? 'AI auto-answers every question' : 'Click "Answer" manually for each question'}
            >
              {#if autoAnswer}
                <span class="w-2 h-2 bg-green-500 rounded-full animate-pulse"></span>
                ⚡ Auto Answer
              {:else}
                <span class="w-2 h-2 bg-orange-500 rounded-full"></span>
                ✋ Manual
              {/if}
            </button>
            <button onclick={() => (showEndConfirm = true)} class="px-3 py-1.5 bg-red-500 text-white text-xs rounded-lg font-medium hover:bg-red-600">
              End
            </button>
          </div>
        </div>

        <!-- AI Answers Area -->
        <div bind:this={answersEl} class="flex-1 overflow-y-auto px-5 py-4 space-y-5">
          {#if aiAnswers.length === 0 && pendingQuestions.length === 0 && !isThinking}
            <div class="text-center py-20 text-gray-400">
              <p class="text-sm">AI answers will appear here when questions are detected.</p>
            </div>
          {/if}

          <!-- Pending questions (Manual mode) — shown with "Answer" button -->
          {#each pendingQuestions as item, i (i)}
            <div class="space-y-2 p-3 bg-orange-50 border border-orange-200 rounded-xl">
              <div class="flex items-start gap-2">
                <span class="text-sm">💬</span>
                <div class="flex-1">
                  <p class="text-sm text-gray-800"><strong>Detected Question:</strong> {item.question}</p>
                  <p class="text-[10px] text-gray-400 mt-1">{item.timestamp}</p>
                </div>
              </div>
              <button
                onclick={() => handleAnswerThis(item.question)}
                class="ml-6 px-3 py-1.5 text-xs font-medium bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
              >
                Generate Answer
              </button>
            </div>
          {/each}

          {#if isThinking}
            <div class="flex items-center gap-2 text-sm text-blue-500">
              <span class="w-2 h-2 bg-blue-500 rounded-full animate-pulse"></span>
              Generating answer...
            </div>
          {/if}

          {#each aiAnswers as item, i (i)}
            <div class="space-y-2">
              <!-- Question -->
              <div class="flex items-start gap-2">
                <span class="text-sm">💬</span>
                <div>
                  <p class="text-sm text-gray-600"><strong>Question:</strong> {item.question}</p>
                </div>
              </div>
              <!-- Answer -->
              <div class="flex items-start gap-2">
                <span class="text-sm">⭐</span>
                <div class="flex-1">
                  <p class="text-sm text-gray-900 leading-relaxed"><strong>Answer:</strong> {item.answer}</p>
                  <p class="text-[10px] text-gray-400 mt-1">Answer · {item.timestamp}</p>
                </div>
                <button onclick={() => navigator.clipboard.writeText(item.answer)} class="p-1 text-gray-300 hover:text-gray-600 shrink-0" title="Copy">
                  <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" /></svg>
                </button>
              </div>
              {#if i < aiAnswers.length - 1}
                <hr class="border-gray-100" />
              {/if}
            </div>
          {/each}
        </div>

        <!-- Bottom: Clear + manual message -->
        <div class="border-t border-gray-200 px-5 py-3 flex items-center justify-between">
          <button onclick={() => (aiAnswers = [])} class="text-xs text-gray-400 hover:text-gray-600 flex items-center gap-1">
            ✕ Clear Messages
          </button>
          <div class="flex items-center gap-2">
            <input
              type="text"
              bind:value={manualInput}
              onkeydown={handleInputKeydown}
              placeholder="Type a manual message..."
              class="w-64 px-3 py-2 border border-gray-200 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
            />
            <button class="p-2 text-gray-400 hover:text-gray-600">
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.066 2.573c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.573 1.066c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.066-2.573c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" /><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" /></svg>
            </button>
            <button onclick={handleSendManual} disabled={!manualInput.trim()} class="px-3 py-2 text-sm font-medium text-gray-700 hover:text-blue-600 disabled:opacity-40">
              Send
            </button>
          </div>
        </div>
      </div>
    </div>
    {/if}

  {:else}
    <div class="flex-1 flex items-center justify-center"><p class="text-gray-400">{error || 'Session not found'}</p></div>
  {/if}
</div>
