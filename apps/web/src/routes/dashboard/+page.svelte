<script lang="ts">
  import { goto } from '$app/navigation';
  import { onMount } from 'svelte';
  import { authFetch } from '$lib/api';

  let userName = $state('');
  let userEmail = $state('');
  let mounted = $state(false);
  let greeting = $state('');
  let greetingEmoji = $state('');
  let currentTime = $state('');
  let showProfileMenu = $state(false);

  onMount(async () => {
    const token = localStorage.getItem('access_token');
    if (!token) { goto('/'); return; }

    // Fetch actual user info
    try {
      const res = await authFetch('/auth/me');
      if (res.ok) {
        const user = await res.json();
        userName = user.full_name || user.email.split('@')[0];
        userEmail = user.email;
      }
    } catch { /* use fallback */ }

    // Time-based greeting
    const hour = new Date().getHours();
    if (hour >= 5 && hour < 12) { greeting = 'Good morning'; greetingEmoji = '☀️'; }
    else if (hour >= 12 && hour < 17) { greeting = 'Good afternoon'; greetingEmoji = '🌤️'; }
    else if (hour >= 17 && hour < 21) { greeting = 'Good evening'; greetingEmoji = '🌅'; }
    else { greeting = 'Good night'; greetingEmoji = '🌙'; }

    // Live clock
    updateTime();
    setInterval(updateTime, 1000);

    mounted = true;
  });

  function updateTime() {
    currentTime = new Date().toLocaleTimeString('en-US', { hour: 'numeric', minute: '2-digit', hour12: true });
  }

  function logout() {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    goto('/');
  }

  const modules = [
    { href: '/chat', icon: '💬', title: 'AI Chat', desc: 'Multi-provider streaming conversations with 7 LLM backends', color: 'from-cyan-400 to-blue-500', glow: 'shadow-glow' },
    { href: '/meetings', icon: '🎙️', title: 'Meeting AI', desc: 'Real-time transcription, auto-answers during interviews & calls', color: 'from-blue-500 to-indigo-600', glow: 'shadow-glow' },
    { href: '/agents', icon: '🤖', title: 'AI Agents', desc: 'Custom personas, system prompts, tools & capabilities', color: 'from-indigo-500 to-purple-600', glow: 'shadow-glow-purple' },
    { href: '/knowledge', icon: '📚', title: 'Knowledge Base', desc: 'Upload PDFs, crawl websites, RAG semantic search', color: 'from-purple-500 to-pink-500', glow: 'shadow-glow-purple' },
    { href: '/memory', icon: '🧠', title: 'Memory', desc: 'Long-term recall, preferences, conversation summaries', color: 'from-emerald-400 to-teal-500', glow: 'shadow-glow' },
  ];
</script>

<svelte:head>
  <title>Dashboard - Krysa AI</title>
</svelte:head>

<div class="min-h-screen relative overflow-hidden">
  <!-- Background -->
  <div class="absolute inset-0 z-0">
    <div class="absolute inset-0 opacity-[0.02]" style="background-image: linear-gradient(rgba(0,212,255,0.5) 1px, transparent 1px), linear-gradient(90deg, rgba(0,212,255,0.5) 1px, transparent 1px); background-size: 80px 80px;"></div>
    <div class="absolute top-[-15%] right-[-10%] w-[700px] h-[700px] rounded-full bg-brand-cyan/5 blur-[150px]"></div>
    <div class="absolute bottom-[-10%] left-[-5%] w-[500px] h-[500px] rounded-full bg-brand-purple/5 blur-[120px]"></div>
  </div>

  <!-- Header -->
  <header class="relative z-30 border-b border-brand-border/30 backdrop-blur-md bg-brand-dark/80 sticky top-0">
    <div class="max-w-7xl mx-auto px-6 py-3 flex items-center justify-between">
      <div class="flex items-center gap-3.5">
        <!-- Animated 3D Logo -->
        <div class="relative group">
          <div class="w-10 h-10 rounded-xl bg-brand-gradient flex items-center justify-center shadow-glow group-hover:shadow-glow-lg transition-shadow duration-300" style="transform: perspective(200px) rotateY(-5deg);">
            <span class="text-white font-bold text-base">K</span>
          </div>
          <!-- Ping effect -->
          <div class="absolute inset-0 rounded-xl bg-brand-gradient opacity-0 group-hover:opacity-30 blur-md transition-opacity duration-300"></div>
          <!-- Status dot -->
          <div class="absolute -top-0.5 -right-0.5 w-3 h-3 rounded-full bg-green-400 border-2 border-brand-dark">
            <span class="absolute inset-0 rounded-full bg-green-400 animate-ping opacity-50"></span>
          </div>
        </div>
        <div>
          <div class="flex items-center gap-1.5">
            <span class="font-bold text-white text-sm tracking-tight">Krysa</span>
            <span class="text-gradient font-bold text-sm">AI</span>
            <span class="px-1.5 py-0.5 rounded text-[8px] font-semibold bg-brand-cyan/10 text-brand-cyan border border-brand-cyan/20 ml-1">PRO</span>
          </div>
          <p class="text-[9px] text-gray-500 tracking-wide">AI Connected to All</p>
        </div>
      </div>
      <div class="flex items-center gap-3">
        <!-- Live pulse -->
        <div class="flex items-center gap-2 px-3 py-1.5 glass-card rounded-full">
          <span class="relative flex h-2.5 w-2.5">
            <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-green-400 opacity-50"></span>
            <span class="relative inline-flex rounded-full h-2.5 w-2.5 bg-green-400"></span>
          </span>
          <span class="text-[10px] text-gray-300">Live</span>
        </div>
        <!-- Profile dropdown -->
        <div class="relative">
          <button onclick={() => (showProfileMenu = !showProfileMenu)} class="w-9 h-9 rounded-lg bg-brand-gradient/50 border border-brand-border flex items-center justify-center text-xs font-bold text-white hover:shadow-glow transition-all">
            {userName ? userName.charAt(0).toUpperCase() : '?'}
          </button>

          {#if showProfileMenu}
            <button onclick={() => (showProfileMenu = false)} class="fixed inset-0 z-40" aria-label="Close"></button>
            <div class="absolute right-0 top-12 z-50 w-72 glass-card rounded-2xl p-5 shadow-glow-lg">
              <!-- Profile header -->
              <div class="flex items-center gap-3 mb-4 pb-4 border-b border-brand-border/30">
                <div class="w-11 h-11 rounded-xl bg-brand-gradient flex items-center justify-center text-lg font-bold text-white shadow-glow">
                  {userName ? userName.charAt(0).toUpperCase() : '?'}
                </div>
                <div class="flex-1 min-w-0">
                  <p class="text-sm font-semibold text-white truncate">{userName}</p>
                  <p class="text-[10px] text-gray-500 truncate">{userEmail}</p>
                </div>
              </div>

              <!-- Menu items -->
              <div class="space-y-1 mb-4">
                <a href="/profile" class="flex items-center gap-3 px-3 py-2 rounded-lg text-sm text-gray-300 hover:text-white hover:bg-white/5 transition-colors">
                  <svg class="w-4 h-4 text-gray-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" /></svg>
                  My Profile
                </a>
                <a href="/profile#billing" class="flex items-center gap-3 px-3 py-2 rounded-lg text-sm text-gray-300 hover:text-white hover:bg-white/5 transition-colors">
                  <svg class="w-4 h-4 text-gray-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 10h18M7 15h1m4 0h1m-7 4h12a3 3 0 003-3V8a3 3 0 00-3-3H6a3 3 0 00-3 3v8a3 3 0 003 3z" /></svg>
                  Billing & Plans
                </a>
                <a href="/profile#settings" class="flex items-center gap-3 px-3 py-2 rounded-lg text-sm text-gray-300 hover:text-white hover:bg-white/5 transition-colors">
                  <svg class="w-4 h-4 text-gray-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 002.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 001.066 2.573c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 00-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 00-2.573 1.066c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 00-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 00-1.066-2.573c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 001.066-2.573c-.94-1.543.826-3.31 2.37-2.37.996.608 2.296.07 2.572-1.065z" /><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" /></svg>
                  Settings
                </a>
              </div>

              <!-- Logout -->
              <button onclick={logout} class="w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm text-red-400 hover:bg-red-500/10 transition-colors">
                <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" /></svg>
                Logout
              </button>
            </div>
          {/if}
        </div>
      </div>
    </div>
  </header>

  <!-- Main Content -->
  <main class="relative z-10 max-w-7xl mx-auto px-6 py-12">
    <!-- Hero Section -->
    <div class="mb-14 {mounted ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-6'} transition-all duration-700">
      <!-- Greeting card with 3D depth -->
      <div class="relative glass-card rounded-3xl p-8 md:p-10 overflow-hidden mb-10">
        <!-- Background effects -->
        <div class="absolute top-0 right-0 w-64 h-64 bg-brand-cyan/5 rounded-full blur-[80px]"></div>
        <div class="absolute bottom-0 left-0 w-48 h-48 bg-brand-purple/5 rounded-full blur-[60px]"></div>
        
        <!-- Floating decorative elements -->
        <div class="absolute top-4 right-6 w-10 h-10 glass-card rounded-xl flex items-center justify-center animate-float opacity-60" style="animation-delay: 0.5s;">
          <span class="text-lg">{greetingEmoji}</span>
        </div>
        <div class="absolute bottom-4 right-20 w-8 h-8 rounded-full bg-brand-gradient/10 border border-brand-cyan/20 animate-float opacity-40" style="animation-delay: 2s;"></div>

        <div class="relative z-10 flex items-center justify-between">
          <div>
            <div class="flex items-center gap-3 mb-4">
              <div class="h-px w-8 bg-gradient-to-r from-brand-cyan to-transparent"></div>
              <span class="text-[10px] text-brand-cyan font-semibold tracking-[0.2em] uppercase">Dashboard</span>
              <span class="text-[10px] text-gray-600">·</span>
              <span class="text-[10px] text-gray-500">{currentTime}</span>
            </div>
            
            <h1 class="text-4xl md:text-5xl font-bold text-white mb-2 leading-tight">
              {greeting}, <span class="text-gradient">{userName || '...'}</span>
            </h1>
            <p class="text-gray-400 text-base">What would you like to work on today?</p>
          </div>

          <!-- 3D Avatar/Profile -->
          <div class="hidden md:flex items-center gap-4">
            <div class="relative">
              <div class="w-16 h-16 rounded-2xl bg-brand-gradient flex items-center justify-center shadow-glow text-2xl font-bold text-white" style="transform: perspective(400px) rotateY(-8deg) rotateX(3deg);">
                {userName ? userName.charAt(0).toUpperCase() : 'K'}
              </div>
              <div class="absolute -bottom-1 -right-1 w-5 h-5 rounded-full bg-green-500 border-2 border-brand-dark flex items-center justify-center">
                <span class="w-2 h-2 bg-white rounded-full"></span>
              </div>
            </div>
            <div class="text-right">
              <p class="text-sm font-medium text-white">{userName}</p>
              <p class="text-[10px] text-gray-500">{userEmail}</p>
            </div>
          </div>
        </div>

        <!-- Quick action pills -->
        <div class="relative z-10 flex items-center gap-2 mt-6 flex-wrap">
          <a href="/meetings" class="px-3 py-1.5 rounded-full text-[10px] font-medium border border-brand-cyan/20 bg-brand-cyan/5 text-brand-cyan hover:bg-brand-cyan/10 transition-colors flex items-center gap-1.5">
            <span class="w-1.5 h-1.5 rounded-full bg-brand-cyan"></span> Start Interview Session
          </a>
          <a href="/chat" class="px-3 py-1.5 rounded-full text-[10px] font-medium border border-brand-border/50 text-gray-400 hover:text-white hover:border-brand-border transition-colors">
            💬 Quick Chat
          </a>
          <a href="/knowledge" class="px-3 py-1.5 rounded-full text-[10px] font-medium border border-brand-border/50 text-gray-400 hover:text-white hover:border-brand-border transition-colors">
            📚 Knowledge Base
          </a>
        </div>
      </div>
    </div>

    <!-- Module Cards -->
    <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 mb-12">
      {#each modules as mod, i}
        <a
          href={mod.href}
          class="group relative {mounted ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-8'} transition-all"
          style="transition-delay: {150 + i * 100}ms; transition-duration: 600ms;"
        >
          <!-- Card -->
          <div class="glass-card p-6 rounded-2xl transition-all duration-500 group-hover:border-brand-cyan/30 group-hover:{mod.glow} group-hover:-translate-y-1" style="transform: perspective(800px) rotateX(0deg); transition: transform 0.3s, box-shadow 0.3s, border-color 0.3s;">
            <!-- Gradient accent line -->
            <div class="absolute top-0 left-6 right-6 h-px bg-gradient-to-r {mod.color} opacity-0 group-hover:opacity-100 transition-opacity duration-500"></div>

            <!-- Icon -->
            <div class="w-14 h-14 rounded-2xl bg-gradient-to-br {mod.color} flex items-center justify-center mb-5 shadow-lg group-hover:scale-110 transition-transform duration-300">
              <span class="text-2xl filter drop-shadow-lg">{mod.icon}</span>
            </div>

            <!-- Text -->
            <h3 class="text-lg font-semibold text-white mb-2 group-hover:text-gradient transition-all duration-300">{mod.title}</h3>
            <p class="text-sm text-gray-400 leading-relaxed">{mod.desc}</p>

            <!-- Arrow -->
            <div class="mt-5 flex items-center gap-2 text-xs text-gray-600 group-hover:text-brand-cyan transition-all duration-300">
              <span class="w-6 h-px bg-current"></span>
              <span>Open</span>
              <svg class="w-3 h-3 transform group-hover:translate-x-1 transition-transform duration-300" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 5l7 7-7 7" /></svg>
            </div>
          </div>
        </a>
      {/each}
    </div>

    <!-- Quick Stats -->
    <div class="glass-card rounded-2xl p-6 {mounted ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-6'} transition-all duration-700" style="transition-delay: 800ms;">
      <div class="flex items-center justify-between mb-4">
        <h3 class="text-sm font-semibold text-gray-300">Quick Overview</h3>
        <span class="text-[10px] text-gray-600">Krysa AI Platform v1.0</span>
      </div>
      <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
        <div class="text-center p-4 rounded-xl bg-brand-darker/50 border border-brand-border/30">
          <p class="text-2xl font-bold text-gradient">7</p>
          <p class="text-[10px] text-gray-500 mt-1">LLM Providers</p>
        </div>
        <div class="text-center p-4 rounded-xl bg-brand-darker/50 border border-brand-border/30">
          <p class="text-2xl font-bold text-gradient">4</p>
          <p class="text-[10px] text-gray-500 mt-1">Vector DBs</p>
        </div>
        <div class="text-center p-4 rounded-xl bg-brand-darker/50 border border-brand-border/30">
          <p class="text-2xl font-bold text-gradient">∞</p>
          <p class="text-[10px] text-gray-500 mt-1">Agents</p>
        </div>
        <div class="text-center p-4 rounded-xl bg-brand-darker/50 border border-brand-border/30">
          <p class="text-2xl font-bold text-gradient">RAG</p>
          <p class="text-[10px] text-gray-500 mt-1">Knowledge Search</p>
        </div>
      </div>
    </div>
  </main>
</div>
