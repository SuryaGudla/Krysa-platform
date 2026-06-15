<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import type { MeetingSession, MeetingDocument, Credits, MeetingProject } from '$lib/types/meetings';
  import {
    listSessions, createSession, startSession, endSession, deleteSession,
    listMeetingDocs, uploadMeetingDoc, deleteMeetingDoc, getCredits, addCredits,
    listProjects, createProject, deleteProject, uploadProjectDoc,
  } from '$lib/services/meetings';

  let sessions = $state<MeetingSession[]>([]);
  let projects = $state<MeetingProject[]>([]);
  let documents = $state<MeetingDocument[]>([]);
  let credits = $state<Credits | null>(null);
  let isLoading = $state(true);
  let error = $state('');
  let success = $state('');
  let activeTab = $state<'sessions' | 'projects' | 'documents' | 'tips'>('sessions');
  let mounted = $state(false);

  // Create session
  let showCreateForm = $state(false);
  let createStep = $state<1 | 2 | 3>(1);
  let newTitle = $state('');
  let newRole = $state('');
  let newCompany = $state('');
  let newType = $state('interview');
  let newMode = $state('assist');
  let selectedProjectId = $state('');
  let isCreating = $state(false);
  let createdSessionId = $state('');

  const statusColors: Record<string, string> = {
    draft: 'border-amber-500/30 bg-amber-500/10 text-amber-400',
    active: 'border-green-500/30 bg-green-500/10 text-green-400',
    completed: 'border-brand-cyan/30 bg-brand-cyan/10 text-brand-cyan',
    cancelled: 'border-red-500/30 bg-red-500/10 text-red-400',
  };

  const typeIcons: Record<string, string> = { interview: '🎤', meeting: '📅', presentation: '📊', call: '📞' };

  onMount(async () => {
    const token = localStorage.getItem('access_token');
    if (!token) { goto('/'); return; }
    await loadData();
    mounted = true;
  });

  async function loadData() {
    isLoading = true;
    try {
      const results = await Promise.allSettled([listSessions(), listMeetingDocs(), getCredits(), listProjects()]);
      sessions = results[0].status === 'fulfilled' ? results[0].value : [];
      documents = results[1].status === 'fulfilled' ? results[1].value : [];
      credits = results[2].status === 'fulfilled' ? results[2].value : null;
      projects = results[3].status === 'fulfilled' ? results[3].value : [];
    } catch (e) { error = e instanceof Error ? e.message : 'Failed to load'; }
    finally { isLoading = false; }
  }

  async function handleCreate() {
    if (!newTitle.trim()) return;
    isCreating = true;
    error = '';
    try {
      const payload: any = {
        title: newTitle.trim(), role: newRole, company: newCompany,
        session_type: newType, ai_mode: newMode,
      };
      if (selectedProjectId) payload.project_id = selectedProjectId;

      let session;
      try {
        session = await createSession(payload);
      } catch {
        // If failed with project_id, retry without it (backend may not support it yet)
        delete payload.project_id;
        session = await createSession(payload);
      }
      sessions = [session, ...sessions];
      createdSessionId = session.id;
      createStep = 3;
    } catch (e) {
      error = e instanceof Error ? e.message : 'Failed to create session. Is the backend running?';
    }
    finally { isCreating = false; }
  }

  function openCreateModal() { showCreateForm = true; createStep = 1; }
  function closeCreateModal() { showCreateForm = false; createStep = 1; createdSessionId = ''; newTitle = ''; newRole = ''; newCompany = ''; newType = 'interview'; newMode = 'assist'; selectedProjectId = ''; }
  function proceedToConfirm() { if (!newTitle.trim()) { error = 'Title is required'; return; } createStep = 2; }
  async function openInBrowser() { closeCreateModal(); if (createdSessionId) goto(`/meetings/${createdSessionId}`); }

  async function handleStart(id: string) { goto(`/meetings/${id}`); }
  async function handleEnd(id: string) { try { const u = await endSession(id); sessions = sessions.map((s) => (s.id === id ? u : s)); credits = await getCredits(); } catch (e) { error = e instanceof Error ? e.message : 'Failed'; } }
  async function handleDelete(id: string) { if (!confirm('Delete this session?')) return; try { await deleteSession(id); sessions = sessions.filter((s) => s.id !== id); } catch (e) { error = e instanceof Error ? e.message : 'Failed'; } }
  async function handleUploadDoc(files: FileList | null) { if (!files) return; for (const file of Array.from(files)) { try { const doc = await uploadMeetingDoc(file, 'resume'); documents = [doc, ...documents]; } catch (e) { error = e instanceof Error ? e.message : 'Upload failed'; } } success = 'Document(s) uploaded'; setTimeout(() => (success = ''), 3000); }
  async function handleDeleteDoc(id: string) { try { await deleteMeetingDoc(id); documents = documents.filter((d) => d.id !== id); } catch (e) { error = e instanceof Error ? e.message : 'Failed'; } }
  async function handleAddCredits() { try { credits = await addCredits(50); success = '50 credits added!'; setTimeout(() => (success = ''), 3000); } catch (e) { error = e instanceof Error ? e.message : 'Failed'; } }

  // ─── Projects ───────────────────────────────────────────────────────────────
  let showProjectForm = $state(false);
  let projName = $state('');
  let projDesc = $state('');
  let projCompany = $state('');
  let projRole = $state('');
  let projNotes = $state('');

  async function handleCreateProject() {
    if (!projName.trim()) return;
    try {
      const p = await createProject({ name: projName.trim(), description: projDesc, company: projCompany, role: projRole, notes: projNotes });
      projects = [p, ...projects];
      showProjectForm = false;
      projName = ''; projDesc = ''; projCompany = ''; projRole = ''; projNotes = '';
      success = 'Project created!'; setTimeout(() => (success = ''), 3000);
    } catch (e) { error = e instanceof Error ? e.message : 'Failed'; }
  }

  async function handleDeleteProject(id: string) {
    if (!confirm('Delete this project?')) return;
    try { await deleteProject(id); projects = projects.filter((p) => p.id !== id); } catch (e) { error = e instanceof Error ? e.message : 'Failed'; }
  }

  async function handleProjectUpload(projectId: string, files: FileList | null) {
    if (!files) return;
    for (const file of Array.from(files)) {
      try { await uploadProjectDoc(projectId, file); } catch (e) { error = e instanceof Error ? e.message : 'Upload failed'; }
    }
    success = 'Document(s) added to project!'; setTimeout(() => (success = ''), 3000);
    projects = await listProjects();
  }

  function formatDate(dateStr: string): string {
    if (!dateStr) return '';
    const d = new Date(dateStr);
    const now = new Date();
    const diff = now.getTime() - d.getTime();
    if (diff < 86400000) return 'Today';
    if (diff < 172800000) return 'Yesterday';
    const days = Math.floor(diff / 86400000);
    return days < 30 ? `${days}d ago` : `${Math.floor(days / 30)}mo ago`;
  }

  const interviewTips = [
    { icon: '🎯', title: 'STAR Method', desc: 'Structure answers: Situation, Task, Action, Result. AI will help format your responses.' },
    { icon: '🔍', title: 'Research Mode', desc: 'Upload company docs and job descriptions. AI references them during your interview.' },
    { icon: '⏱️', title: 'Timing Coach', desc: 'Get alerts when your answers run too long. Ideal answer length: 1-2 minutes.' },
    { icon: '💡', title: 'Question Predictor', desc: 'AI predicts likely follow-up questions based on conversation context.' },
    { icon: '📝', title: 'Post-Session Summary', desc: 'Get a full debrief: what went well, areas to improve, key topics covered.' },
    { icon: '🎭', title: 'Mock Interview', desc: 'Practice with AI playing the interviewer. Get scored on confidence, clarity, depth.' },
  ];
</script>

<svelte:head><title>Meeting AI - Krysa AI</title></svelte:head>

{#if showCreateForm}
  <!-- Create Session Modal -->
  <div class="fixed inset-0 z-50 flex items-center justify-center p-4">
    <button onclick={closeCreateModal} class="absolute inset-0 bg-black/70 backdrop-blur-sm" aria-label="Close"></button>
    <div class="relative w-full max-w-lg glass-card rounded-3xl p-8 shadow-glow-lg">
      {#if createStep === 1}
        <div class="flex items-center justify-between mb-6">
          <h3 class="text-xl font-bold text-white">New Session</h3>
          <button onclick={closeCreateModal} class="p-1.5 text-gray-500 hover:text-white rounded-lg hover:bg-white/5"><svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" /></svg></button>
        </div>
        <div class="space-y-4">
          <div><label for="m-title" class="block text-xs text-gray-400 mb-1.5">Session Title *</label><input id="m-title" type="text" bind:value={newTitle} placeholder="e.g., Senior MLOps Engineer at Google" class="input-brand" /></div>
          <div class="grid grid-cols-2 gap-3">
            <div><label for="m-role" class="block text-xs text-gray-400 mb-1.5">Role</label><input id="m-role" type="text" bind:value={newRole} placeholder="Position title" class="input-brand" /></div>
            <div><label for="m-company" class="block text-xs text-gray-400 mb-1.5">Company</label><input id="m-company" type="text" bind:value={newCompany} placeholder="Company name" class="input-brand" /></div>
          </div>
          <div class="grid grid-cols-2 gap-3">
            <div><label for="m-type" class="block text-xs text-gray-400 mb-1.5">Type</label><select id="m-type" bind:value={newType} class="input-brand"><option value="interview">🎤 Interview</option><option value="meeting">📅 Meeting</option><option value="presentation">📊 Presentation</option><option value="call">📞 Call</option></select></div>
            <div><label for="m-mode" class="block text-xs text-gray-400 mb-1.5">AI Mode</label><select id="m-mode" bind:value={newMode} class="input-brand"><option value="assist">⚡ Auto-Answer</option><option value="coach">🎯 Coach</option><option value="silent">🔇 Record Only</option></select></div>
          </div>
          <div>
            <label for="m-project" class="block text-xs text-gray-400 mb-1.5">Link to Project <span class="text-gray-600">(optional)</span></label>
            <select id="m-project" bind:value={selectedProjectId} class="input-brand">
              <option value="">— No project —</option>
              {#each projects as p}
                <option value={p.id}>📁 {p.name}{p.company ? ` (${p.company})` : ''}</option>
              {/each}
            </select>
            {#if selectedProjectId}
              <p class="text-[10px] text-brand-cyan mt-1.5">✨ AI will use all project docs & notes as context during this session.</p>
            {/if}
          </div>
        </div>
        <div class="flex gap-3 mt-6">
          <button onclick={closeCreateModal} class="flex-1 btn-ghost py-3">Cancel</button>
          <button onclick={proceedToConfirm} disabled={!newTitle.trim()} class="flex-1 btn-brand py-3 disabled:opacity-40">Next →</button>
        </div>
      {:else if createStep === 2}
        <div class="flex items-center justify-between mb-6">
          <h3 class="text-xl font-bold text-white">Ready to Create</h3>
          <button onclick={closeCreateModal} class="p-1.5 text-gray-500 hover:text-white rounded-lg hover:bg-white/5"><svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" /></svg></button>
        </div>
        <div class="space-y-4 text-sm text-gray-400 leading-relaxed">
          <p>Creating a session will <span class="text-white">not</span> use any credits yet.</p>
          <p>Credits are only charged when you <span class="text-brand-cyan">activate</span> the session.</p>
          <p>Session lasts 30 minutes, auto-extends 30 seconds before ending.</p>
          {#if credits && credits.free_sessions_remaining > 0}
            <div class="px-4 py-3 rounded-xl bg-green-500/10 border border-green-500/20 text-green-400 text-sm">✨ You have {credits.free_sessions_remaining} free session{credits.free_sessions_remaining > 1 ? 's' : ''} remaining!</div>
          {/if}
        </div>
        {#if error}
          <div class="mt-4 px-4 py-2.5 rounded-xl bg-red-500/10 border border-red-500/20 text-sm text-red-400">{error}</div>
        {/if}
        <div class="flex gap-3 mt-6">
          <button onclick={() => (createStep = 1)} class="flex-1 btn-ghost py-3">← Back</button>
          <button onclick={handleCreate} disabled={isCreating} class="flex-1 btn-brand py-3 disabled:opacity-40">
            {#if isCreating}<span class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin inline-block"></span>{:else}Create Session{/if}
          </button>
        </div>
      {:else}
        <!-- Step 3: Choose Platform & Audio Setup -->
        <div class="flex items-center justify-between mb-5">
          <h3 class="text-xl font-bold text-white">Choose Platform</h3>
          <button onclick={closeCreateModal} class="p-1.5 text-gray-500 hover:text-white rounded-lg hover:bg-white/5"><svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" /></svg></button>
        </div>
        <p class="text-sm text-gray-400 mb-5">How would you like to connect to your meeting?</p>

        <!-- Desktop App Option -->
        <button class="w-full flex items-center justify-between px-5 py-4 glass-card rounded-xl hover:border-brand-cyan/30 hover:shadow-glow transition-all mb-3 group">
          <div class="flex items-center gap-3">
            <div class="w-10 h-10 rounded-lg bg-gradient-to-br from-blue-500/20 to-indigo-600/20 border border-blue-500/20 flex items-center justify-center group-hover:scale-105 transition-transform">
              <svg class="w-5 h-5 text-blue-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9.75 17L9 20l-1 1h8l-1-1-.75-3M3 13h18M5 17h14a2 2 0 002-2V5a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" /></svg>
            </div>
            <div class="text-left">
              <span class="font-medium text-white text-sm block">Desktop App</span>
              <span class="text-[10px] text-gray-500">Better audio capture, works with any meeting app</span>
            </div>
          </div>
          <span class="px-2.5 py-1 text-[9px] font-semibold rounded-full bg-brand-gradient text-white shadow-glow">Recommended</span>
        </button>

        <!-- Browser Option -->
        <button onclick={openInBrowser} class="w-full flex items-center justify-between px-5 py-4 glass-card rounded-xl hover:border-green-500/30 hover:shadow-glow transition-all mb-5 group">
          <div class="flex items-center gap-3">
            <div class="w-10 h-10 rounded-lg bg-gradient-to-br from-green-500/20 to-emerald-600/20 border border-green-500/20 flex items-center justify-center group-hover:scale-105 transition-transform">
              <svg class="w-5 h-5 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 12a9 9 0 01-9 9m9-9a9 9 0 00-9-9m9 9H3m9 9a9 9 0 01-9-9m9 9c1.657 0 3-4.03 3-9s-1.343-9-3-9m0 18c-1.657 0-3-4.03-3-9s1.343-9 3-9" /></svg>
            </div>
            <div class="text-left">
              <span class="font-medium text-white text-sm block">Open in Browser</span>
              <span class="text-[10px] text-gray-500">Share your meeting tab with audio capture</span>
            </div>
          </div>
          <svg class="w-4 h-4 text-gray-500 group-hover:text-green-400 transition-colors" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" /></svg>
        </button>

        <!-- How it works info -->
        <div class="rounded-xl bg-brand-darker/50 border border-brand-border/30 p-4">
          <p class="text-[10px] font-semibold text-gray-300 uppercase tracking-wider mb-3">How Audio Capture Works</p>
          <div class="space-y-2.5">
            <div class="flex items-start gap-2.5">
              <div class="w-5 h-5 rounded-full bg-orange-500/20 border border-orange-500/20 flex items-center justify-center shrink-0 mt-0.5">
                <span class="text-[8px]">🎤</span>
              </div>
              <div>
                <p class="text-xs text-white">Interviewer's voice</p>
                <p class="text-[10px] text-gray-500">Captured from screen share tab audio (Zoom/Teams/Meet)</p>
              </div>
            </div>
            <div class="flex items-start gap-2.5">
              <div class="w-5 h-5 rounded-full bg-blue-500/20 border border-blue-500/20 flex items-center justify-center shrink-0 mt-0.5">
                <span class="text-[8px]">🎧</span>
              </div>
              <div>
                <p class="text-xs text-white">Your voice</p>
                <p class="text-[10px] text-gray-500">Captured from your microphone (built-in or external)</p>
              </div>
            </div>
            <div class="flex items-start gap-2.5">
              <div class="w-5 h-5 rounded-full bg-brand-cyan/20 border border-brand-cyan/20 flex items-center justify-center shrink-0 mt-0.5">
                <span class="text-[8px]">⚡</span>
              </div>
              <div>
                <p class="text-xs text-white">AI processes both in real-time</p>
                <p class="text-[10px] text-gray-500">Live transcription → auto-generates answers → displays instantly</p>
              </div>
            </div>
          </div>
        </div>
      {/if}
    </div>
  </div>
{/if}

<div class="min-h-screen relative overflow-hidden">
  <!-- Background -->
  <div class="absolute inset-0 z-0">
    <div class="absolute inset-0 opacity-[0.02]" style="background-image: radial-gradient(circle, rgba(0,212,255,0.4) 1px, transparent 1px); background-size: 50px 50px;"></div>
    <div class="absolute top-[-10%] right-[-5%] w-[500px] h-[500px] rounded-full bg-brand-cyan/5 blur-[120px]"></div>
    <div class="absolute bottom-[-10%] left-[-5%] w-[400px] h-[400px] rounded-full bg-brand-purple/5 blur-[100px]"></div>
  </div>

  <!-- Header -->
  <header class="relative z-10 border-b border-brand-border/30 backdrop-blur-md bg-brand-dark/80 sticky top-0">
    <div class="max-w-7xl mx-auto px-6 py-3 flex items-center justify-between">
      <div class="flex items-center gap-3">
        <a href="/dashboard" class="p-1.5 hover:bg-white/5 rounded-lg transition-colors" aria-label="Back">
          <svg class="w-4 h-4 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 19l-7-7 7-7" /></svg>
        </a>
        <div class="flex items-center gap-2">
          <div class="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-500 to-purple-600 flex items-center justify-center shadow-lg">
            <span class="text-sm">🎙️</span>
          </div>
          <div>
            <h1 class="text-sm font-bold text-white">Meeting AI</h1>
            <p class="text-[9px] text-gray-500">Real-time assistant</p>
          </div>
        </div>
      </div>
      <div class="flex items-center gap-3">
        {#if credits}
          <div class="flex items-center gap-2 glass-card px-3 py-1.5 rounded-full">
            <span class="text-xs text-brand-cyan font-medium">{credits.available_credits.toFixed(1)} credits</span>
            {#if credits.free_sessions_remaining > 0}
              <span class="text-[9px] text-gray-500">({credits.free_sessions_remaining} free)</span>
            {/if}
          </div>
          <button onclick={handleAddCredits} class="text-[10px] px-2.5 py-1 rounded-full border border-brand-cyan/30 text-brand-cyan hover:bg-brand-cyan/10 transition-colors">+ Add 50</button>
        {/if}
        <button onclick={openCreateModal} class="btn-brand px-4 py-2 text-xs rounded-xl">
          Start Session
        </button>
      </div>
    </div>
  </header>

  <!-- Main -->
  <main class="relative z-10 max-w-7xl mx-auto px-6 py-8">
    {#if error}<div class="mb-4 px-4 py-3 glass-card rounded-xl border-red-500/30 text-red-400 text-sm">{error}</div>{/if}
    {#if success}<div class="mb-4 px-4 py-3 glass-card rounded-xl border-green-500/30 text-green-400 text-sm">{success}</div>{/if}

    <!-- Tabs -->
    <div class="flex gap-1 glass-card rounded-xl p-1 mb-8 max-w-2xl">
      {#each [['sessions', '🎤 Sessions'], ['projects', '📁 Projects'], ['documents', '📄 CVs & Resumes'], ['tips', '💡 Tips']] as [key, label]}
        <button onclick={() => (activeTab = key as typeof activeTab)} class="flex-1 px-4 py-2.5 text-xs font-medium rounded-lg transition-all {activeTab === key ? 'bg-brand-gradient text-white shadow-glow' : 'text-gray-400 hover:text-white'}">
          {label}
        </button>
      {/each}
    </div>

    {#if isLoading}
      <div class="flex items-center justify-center py-20"><div class="w-8 h-8 border-4 border-gray-700 border-t-brand-cyan rounded-full animate-spin"></div></div>

    {:else if activeTab === 'sessions'}
      {#if sessions.length === 0}
        <!-- Empty state - immersive hero -->
        <div class="glass-card rounded-3xl p-12 relative overflow-hidden {mounted ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-4'} transition-all duration-500">
          <!-- Animated spider-web neural network background -->
          <div class="absolute inset-0 opacity-20 pointer-events-none">
            <svg class="w-full h-full" viewBox="0 0 800 500" fill="none">
              <!-- Neural web lines -->
              <line x1="100" y1="50" x2="300" y2="150" stroke="url(#webGrad1)" stroke-width="0.5" opacity="0.6"><animate attributeName="opacity" values="0.3;0.8;0.3" dur="4s" repeatCount="indefinite"/></line>
              <line x1="300" y1="150" x2="500" y2="80" stroke="url(#webGrad1)" stroke-width="0.5" opacity="0.5"><animate attributeName="opacity" values="0.5;0.2;0.5" dur="3s" repeatCount="indefinite"/></line>
              <line x1="500" y1="80" x2="700" y2="200" stroke="url(#webGrad2)" stroke-width="0.5" opacity="0.4"><animate attributeName="opacity" values="0.4;0.7;0.4" dur="5s" repeatCount="indefinite"/></line>
              <line x1="300" y1="150" x2="400" y2="350" stroke="url(#webGrad2)" stroke-width="0.5" opacity="0.3"><animate attributeName="opacity" values="0.2;0.6;0.2" dur="3.5s" repeatCount="indefinite"/></line>
              <line x1="100" y1="400" x2="300" y2="300" stroke="url(#webGrad1)" stroke-width="0.5" opacity="0.3"/>
              <line x1="600" y1="400" x2="500" y2="250" stroke="url(#webGrad2)" stroke-width="0.5" opacity="0.4"/>
              <line x1="700" y1="200" x2="750" y2="380" stroke="url(#webGrad1)" stroke-width="0.5" opacity="0.3"/>
              <line x1="50" y1="250" x2="200" y2="200" stroke="url(#webGrad2)" stroke-width="0.5" opacity="0.2"/>
              <!-- Nodes -->
              <circle cx="100" cy="50" r="4" fill="#00d4ff" opacity="0.6"><animate attributeName="r" values="3;5;3" dur="2s" repeatCount="indefinite"/></circle>
              <circle cx="300" cy="150" r="5" fill="#3b82f6" opacity="0.7"><animate attributeName="r" values="4;6;4" dur="2.5s" repeatCount="indefinite"/></circle>
              <circle cx="500" cy="80" r="3" fill="#a855f7" opacity="0.5"><animate attributeName="r" values="2;4;2" dur="3s" repeatCount="indefinite"/></circle>
              <circle cx="700" cy="200" r="4" fill="#00d4ff" opacity="0.6"><animate attributeName="r" values="3;5;3" dur="2.2s" repeatCount="indefinite"/></circle>
              <circle cx="400" cy="350" r="3" fill="#a855f7" opacity="0.4"/>
              <circle cx="100" cy="400" r="3" fill="#3b82f6" opacity="0.3"/>
              <circle cx="600" cy="400" r="4" fill="#00d4ff" opacity="0.4"/>
              <defs>
                <linearGradient id="webGrad1"><stop offset="0%" stop-color="#00d4ff"/><stop offset="100%" stop-color="#3b82f6"/></linearGradient>
                <linearGradient id="webGrad2"><stop offset="0%" stop-color="#3b82f6"/><stop offset="100%" stop-color="#a855f7"/></linearGradient>
              </defs>
            </svg>
          </div>
          
          <!-- Floating 3D elements -->
          <div class="absolute top-6 right-8 w-12 h-12 glass-card rounded-xl flex items-center justify-center animate-float shadow-glow opacity-60" style="animation-delay: 0.5s;">
            <span class="text-lg">🎤</span>
          </div>
          <div class="absolute bottom-8 left-8 w-10 h-10 glass-card rounded-lg flex items-center justify-center animate-float shadow-glow-purple opacity-50" style="animation-delay: 1.5s;">
            <span>⚡</span>
          </div>
          <div class="absolute top-1/2 right-12 w-8 h-8 rounded-full bg-brand-cyan/10 border border-brand-cyan/20 animate-float opacity-40" style="animation-delay: 2.5s;"></div>

          <!-- Content -->
          <div class="relative z-10 text-center">
            <!-- 3D floating icon -->
            <div class="relative inline-block mb-8">
              <div class="w-24 h-24 rounded-3xl bg-gradient-to-br from-blue-500 via-indigo-500 to-purple-600 flex items-center justify-center shadow-glow-lg animate-float" style="transform: perspective(500px) rotateY(-5deg) rotateX(5deg);">
                <span class="text-5xl filter drop-shadow-lg">🎙️</span>
              </div>
              <!-- Glow ring -->
              <div class="absolute inset-0 rounded-3xl bg-brand-gradient opacity-20 blur-xl animate-pulse"></div>
              <!-- Orbiting dot -->
              <div class="absolute top-0 left-0 w-full h-full">
                <div class="orbit" style="animation-duration: 8s;"><div class="w-2 h-2 rounded-full bg-brand-cyan shadow-glow"></div></div>
              </div>
            </div>

            <h2 class="text-3xl font-bold text-white mb-3">Your AI Interview <span class="text-gradient">Copilot</span></h2>
            <p class="text-gray-400 max-w-lg mx-auto mb-10 leading-relaxed">
              Share your meeting screen. AI listens to every question and generates perfect answers in real-time. 
              <span class="text-brand-cyan">Like having a genius whispering in your ear.</span>
            </p>

            <!-- Feature highlights with 3D cards -->
            <div class="grid grid-cols-2 md:grid-cols-4 gap-4 mb-10 max-w-2xl mx-auto">
              {#each [
                { icon: '👂', label: 'Listens Live', color: 'from-cyan-500/10 to-blue-500/10 border-cyan-500/20' },
                { icon: '⚡', label: 'Auto-Answers', color: 'from-amber-500/10 to-orange-500/10 border-amber-500/20' },
                { icon: '📝', label: 'Transcribes All', color: 'from-green-500/10 to-emerald-500/10 border-green-500/20' },
                { icon: '🧠', label: 'Learns Context', color: 'from-purple-500/10 to-pink-500/10 border-purple-500/20' },
              ] as f, i}
                <div class="glass-card rounded-xl px-4 py-4 text-center group hover:shadow-glow transition-all duration-300 border bg-gradient-to-br {f.color}" style="transform: perspective(600px) rotateX(2deg); transition-delay: {i * 100}ms;">
                  <span class="text-2xl mb-2 block group-hover:scale-110 transition-transform">{f.icon}</span>
                  <p class="text-[11px] text-gray-300 font-medium">{f.label}</p>
                </div>
              {/each}
            </div>

            <!-- Extra feature pills -->
            <div class="flex flex-wrap items-center justify-center gap-2 mb-10">
              {#each ['📁 Project Context', '🌍 11 Languages', '📊 Post-Session Analytics', '🎯 STAR Method', '🔮 Question Predictor', '🎭 Mock Interviews'] as pill}
                <span class="px-3 py-1.5 rounded-full text-[10px] text-gray-400 border border-brand-border/50 bg-brand-darker/50">{pill}</span>
              {/each}
            </div>

            <button onclick={openCreateModal} class="btn-brand px-10 py-4 text-base rounded-2xl shadow-glow-lg hover:shadow-glow transition-shadow">
              Start Your First Session →
            </button>
          </div>
        </div>
      {:else}
        <!-- Sessions list -->
        <div class="space-y-3">
          {#each sessions as session, i (session.id)}
            <div class="glass-card-hover rounded-xl px-5 py-4 flex items-center justify-between group {mounted ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-4'} transition-all" style="transition-delay: {i * 50}ms;">
              <div class="flex items-center gap-4">
                <div class="w-10 h-10 rounded-xl bg-gradient-to-br from-blue-500/20 to-purple-600/20 border border-white/5 flex items-center justify-center">
                  <span class="text-lg">{typeIcons[session.session_type] || '🎤'}</span>
                </div>
                <div>
                  <div class="flex items-center gap-2">
                    <h3 class="text-sm font-semibold text-white">{session.title}</h3>
                    <span class="px-2 py-0.5 text-[10px] rounded-full border {statusColors[session.status]}">{session.status}</span>
                  </div>
                  <p class="text-xs text-gray-500 mt-0.5">
                    {session.role || session.session_type}{session.company ? ` · ${session.company}` : ''}
                  </p>
                </div>
              </div>
              <div class="flex items-center gap-3">
                {#if session.credits_used > 0}
                  <span class="text-[10px] text-gray-600">{session.credits_used} credit</span>
                {:else if session.status === 'completed'}
                  <span class="text-[10px] text-green-500">FREE</span>
                {/if}
                <span class="text-[10px] text-gray-600">{formatDate(session.created_at)}</span>
                {#if session.status === 'draft'}
                  <button onclick={() => handleStart(session.id)} class="btn-brand px-3 py-1.5 text-[10px] rounded-lg">Start</button>
                {:else if session.status === 'active'}
                  <button onclick={() => handleEnd(session.id)} class="px-3 py-1.5 text-[10px] rounded-lg bg-red-500/10 border border-red-500/30 text-red-400 hover:bg-red-500/20">End</button>
                {:else}
                  <a href="/meetings/{session.id}" class="btn-ghost px-3 py-1.5 text-[10px] rounded-lg">View</a>
                {/if}
                <button onclick={() => handleDelete(session.id)} class="p-1.5 text-gray-600 hover:text-red-400 opacity-0 group-hover:opacity-100 transition-all rounded-lg hover:bg-red-500/10" title="Delete">
                  <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" /></svg>
                </button>
              </div>
            </div>
          {/each}
        </div>
      {/if}

      <!-- Features section below sessions -->
      <div class="mt-12 grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="glass-card rounded-xl p-5">
          <div class="flex items-center gap-2 mb-3">
            <span class="text-lg">🛡️</span>
            <h4 class="text-sm font-semibold text-white">Privacy First</h4>
          </div>
          <p class="text-xs text-gray-400">Audio is processed locally via browser APIs. No recordings stored on servers unless you opt in.</p>
        </div>
        <div class="glass-card rounded-xl p-5">
          <div class="flex items-center gap-2 mb-3">
            <span class="text-lg">🌍</span>
            <h4 class="text-sm font-semibold text-white">11 Languages</h4>
          </div>
          <p class="text-xs text-gray-400">Transcription and answers in English, Spanish, Hindi, French, German, Japanese, Korean, and more.</p>
        </div>
        <div class="glass-card rounded-xl p-5">
          <div class="flex items-center gap-2 mb-3">
            <span class="text-lg">📊</span>
            <h4 class="text-sm font-semibold text-white">Performance Analytics</h4>
          </div>
          <p class="text-xs text-gray-400">Post-session reports with confidence scores, topic coverage, and improvement suggestions.</p>
        </div>
      </div>

    {:else if activeTab === 'documents'}
      <div class="flex items-center justify-between mb-6">
        <div>
          <h2 class="text-lg font-bold text-white">Your Documents</h2>
          <p class="text-xs text-gray-500">Upload resumes, CVs, job descriptions — AI uses them as context during sessions.</p>
        </div>
        <label class="btn-brand px-4 py-2 text-xs rounded-xl cursor-pointer flex items-center gap-2">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" /></svg>
          Upload
          <input type="file" accept=".pdf,.docx,.txt" multiple class="hidden" onchange={(e) => handleUploadDoc((e.target as HTMLInputElement).files)} />
        </label>
      </div>

      {#if documents.length === 0}
        <div class="glass-card rounded-2xl p-12 text-center">
          <span class="text-4xl mb-4 block">📄</span>
          <h3 class="text-lg font-semibold text-white mb-2">No documents yet</h3>
          <p class="text-sm text-gray-400 max-w-sm mx-auto">Upload your resume, cover letters, or job descriptions. AI will reference them during interviews to give context-aware answers.</p>
        </div>
      {:else}
        <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
          {#each documents as doc (doc.id)}
            <div class="glass-card-hover rounded-xl p-4 text-center group relative">
              <div class="w-12 h-12 mx-auto mb-3 rounded-xl bg-gradient-to-br from-green-500/20 to-teal-600/20 border border-green-500/10 flex items-center justify-center">
                <svg class="w-6 h-6 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg>
              </div>
              <p class="text-xs font-medium text-white truncate">{doc.filename}</p>
              <p class="text-[10px] text-gray-500 mt-0.5">{formatDate(doc.created_at)}</p>
              <button onclick={() => handleDeleteDoc(doc.id)} class="absolute top-2 right-2 p-1.5 text-gray-600 hover:text-red-400 opacity-0 group-hover:opacity-100 transition-all rounded-lg hover:bg-red-500/10" title="Delete">
                <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" /></svg>
              </button>
            </div>
          {/each}
        </div>
      {/if}

    {:else if activeTab === 'projects'}
      <!-- Projects Tab -->
      <div class="flex items-center justify-between mb-6">
        <div>
          <h2 class="text-lg font-bold text-white">Projects</h2>
          <p class="text-xs text-gray-500">Group sessions & docs by project. AI uses project context for better answers during meetings.</p>
        </div>
        <button onclick={() => (showProjectForm = !showProjectForm)} class="btn-brand px-4 py-2 text-xs rounded-xl flex items-center gap-2">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" /></svg>
          New Project
        </button>
      </div>

      {#if showProjectForm}
        <div class="glass-card rounded-2xl p-6 mb-6">
          <h3 class="text-sm font-semibold text-white mb-4">Create Project</h3>
          <div class="space-y-3">
            <input type="text" bind:value={projName} placeholder="Project name (e.g., Google SRE Interview Prep)" class="input-brand" />
            <div class="grid grid-cols-2 gap-3">
              <input type="text" bind:value={projCompany} placeholder="Company" class="input-brand" />
              <input type="text" bind:value={projRole} placeholder="Role / Position" class="input-brand" />
            </div>
            <input type="text" bind:value={projDesc} placeholder="Description (optional)" class="input-brand" />
            <textarea bind:value={projNotes} placeholder="Project notes — anything you want the AI to know during sessions..." rows={3} class="input-brand resize-none"></textarea>
          </div>
          <div class="flex gap-2 mt-4">
            <button onclick={handleCreateProject} disabled={!projName.trim()} class="btn-brand px-5 py-2 text-xs disabled:opacity-40">Create</button>
            <button onclick={() => (showProjectForm = false)} class="btn-ghost px-4 py-2 text-xs">Cancel</button>
          </div>
        </div>
      {/if}

      {#if projects.length === 0 && !showProjectForm}
        <div class="glass-card rounded-2xl p-12 text-center">
          <span class="text-4xl mb-4 block">📁</span>
          <h3 class="text-lg font-semibold text-white mb-2">No projects yet</h3>
          <p class="text-sm text-gray-400 max-w-md mx-auto mb-6">Create a project to organize your interview prep. Upload company docs, job descriptions, and notes — AI uses everything during live sessions.</p>
          <button onclick={() => (showProjectForm = true)} class="btn-brand px-6 py-2.5 text-sm rounded-xl">Create First Project</button>
        </div>
      {:else}
        <div class="space-y-4">
          {#each projects as project (project.id)}
            <div class="glass-card-hover rounded-2xl p-6 group">
              <div class="flex items-start justify-between mb-3">
                <div class="flex items-center gap-3">
                  <div class="w-11 h-11 rounded-xl bg-gradient-to-br from-amber-500/20 to-orange-600/20 border border-amber-500/10 flex items-center justify-center">
                    <span class="text-lg">📁</span>
                  </div>
                  <div>
                    <h3 class="text-sm font-bold text-white">{project.name}</h3>
                    <p class="text-[10px] text-gray-500">
                      {project.company || 'No company'}{project.role ? ` · ${project.role}` : ''}
                    </p>
                  </div>
                </div>
                <div class="flex items-center gap-2">
                  <label class="btn-ghost px-3 py-1.5 text-[10px] rounded-lg cursor-pointer flex items-center gap-1">
                    📎 Add Doc
                    <input type="file" accept=".pdf,.docx,.txt" multiple class="hidden" onchange={(e) => handleProjectUpload(project.id, (e.target as HTMLInputElement).files)} />
                  </label>
                  <button onclick={() => handleDeleteProject(project.id)} class="p-1.5 text-gray-600 hover:text-red-400 opacity-0 group-hover:opacity-100 transition-all rounded-lg hover:bg-red-500/10" title="Delete">
                    <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" /></svg>
                  </button>
                </div>
              </div>

              {#if project.description}
                <p class="text-xs text-gray-400 mb-3">{project.description}</p>
              {/if}

              <!-- Stats -->
              <div class="flex items-center gap-4 text-[10px] text-gray-500">
                <span class="flex items-center gap-1">
                  <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" /></svg>
                  {project.document_ids.length} docs
                </span>
                <span class="flex items-center gap-1">
                  <svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z" /></svg>
                  {project.session_count} sessions
                </span>
                <span>{formatDate(project.created_at)}</span>
              </div>

              {#if project.notes}
                <div class="mt-3 px-3 py-2 rounded-lg bg-brand-darker/50 border border-brand-border/30">
                  <p class="text-[10px] text-gray-500 mb-0.5">Notes for AI:</p>
                  <p class="text-xs text-gray-300 line-clamp-2">{project.notes}</p>
                </div>
              {/if}
            </div>
          {/each}
        </div>
      {/if}

    {:else}
      <!-- Interview Tips & Features -->
      <div class="mb-8">
        <h2 class="text-lg font-bold text-white mb-2">Pro Interview Tips</h2>
        <p class="text-xs text-gray-500">Built-in features to help you crush any interview or meeting.</p>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 mb-10">
        {#each interviewTips as tip, i}
          <div class="glass-card-hover rounded-xl p-5" style="transition-delay: {i * 50}ms;">
            <span class="text-2xl mb-3 block">{tip.icon}</span>
            <h4 class="text-sm font-semibold text-white mb-1.5">{tip.title}</h4>
            <p class="text-xs text-gray-400 leading-relaxed">{tip.desc}</p>
          </div>
        {/each}
      </div>

      <!-- How to Ace Interviews section -->
      <div class="glass-card rounded-2xl p-8 relative overflow-hidden">
        <div class="absolute top-0 right-0 w-48 h-48 bg-brand-purple/5 rounded-full blur-[60px]"></div>
        <h3 class="text-lg font-bold text-white mb-6 relative z-10">🚀 How Krysa AI Helps You Ace Interviews</h3>
        <div class="grid grid-cols-1 md:grid-cols-2 gap-6 relative z-10">
          {#each [
            { step: '1', title: 'Before: Prepare', items: ['Upload your resume & job description', 'AI analyzes role requirements', 'Get predicted questions list', 'Practice with mock interviews'] },
            { step: '2', title: 'During: Dominate', items: ['Share meeting screen for live transcription', 'AI generates answers in real-time', 'Confidence scoring on your delivery', 'Follow-up question predictions'] },
            { step: '3', title: 'After: Improve', items: ['Full session transcript export', 'Performance analytics & scoring', 'Areas for improvement highlighted', 'Track progress across sessions'] },
            { step: '4', title: 'Advanced: Automate', items: ['Agent Calling for phone screens', 'FlowForge to automate follow-ups', 'CRM integration for tracking', 'Team collaboration features'] },
          ] as phase}
            <div>
              <div class="flex items-center gap-2 mb-3">
                <span class="w-7 h-7 rounded-lg bg-brand-gradient flex items-center justify-center text-xs font-bold text-white">{phase.step}</span>
                <h4 class="text-sm font-semibold text-white">{phase.title}</h4>
              </div>
              <ul class="space-y-1.5 pl-9">
                {#each phase.items as item}
                  <li class="text-xs text-gray-400 flex items-center gap-2"><span class="w-1 h-1 rounded-full bg-brand-cyan shrink-0"></span>{item}</li>
                {/each}
              </ul>
            </div>
          {/each}
        </div>
      </div>
    {/if}
  </main>
</div>
