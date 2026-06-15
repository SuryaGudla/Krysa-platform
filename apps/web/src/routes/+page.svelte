<script lang="ts">
  import { goto } from '$app/navigation';
  import { onMount } from 'svelte';

  let mounted = $state(false);
  let scrollY = $state(0);
  let showLogin = $state(false);

  // Login form
  let email = $state('');
  let password = $state('');
  let fullName = $state('');
  let error = $state('');
  let isLoading = $state(false);
  let isRegister = $state(false);

  const API = 'http://localhost:8001/api/v1';

  onMount(() => {
    mounted = true;
    // If already logged in, go to dashboard
    if (localStorage.getItem('access_token')) { goto('/dashboard'); }
  });

  async function handleSubmit() {
    error = '';
    if (!email || !password) { error = 'Please fill in all fields'; return; }
    isLoading = true;
    try {
      const endpoint = isRegister ? '/auth/register' : '/auth/login';
      const body = isRegister ? { email, password, full_name: fullName || null } : { email, password };
      const res = await fetch(`${API}${endpoint}`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
      const data = await res.json();
      if (!res.ok) {
        if (typeof data.detail === 'string') error = data.detail;
        else if (Array.isArray(data.detail)) error = data.detail.map((e: any) => e.msg).join(', ');
        else error = 'Something went wrong';
        return;
      }
      if (isRegister) { isRegister = false; await handleSubmit(); return; }
      localStorage.setItem('access_token', data.access_token);
      localStorage.setItem('refresh_token', data.refresh_token);
      goto('/dashboard');
    } catch { error = 'Cannot connect to server.'; }
    finally { isLoading = false; }
  }
</script>

<svelte:window onscroll={() => (scrollY = window.scrollY)} />

<svelte:head>
  <title>Krysa AI — AI Connected to All</title>
  <style>
    @keyframes robotDance {
      0%, 100% { transform: translateY(0) rotate(0deg); }
      25% { transform: translateY(-20px) rotate(3deg); }
      50% { transform: translateY(-10px) rotate(-2deg); }
      75% { transform: translateY(-25px) rotate(2deg); }
    }
    @keyframes floatSlow {
      0%, 100% { transform: translateY(0) translateX(0); }
      33% { transform: translateY(-15px) translateX(5px); }
      66% { transform: translateY(-8px) translateX(-5px); }
    }
    @keyframes orbitSpin {
      from { transform: rotate(0deg) translateX(120px) rotate(0deg); }
      to { transform: rotate(360deg) translateX(120px) rotate(-360deg); }
    }
    @keyframes textReveal {
      from { clip-path: inset(0 100% 0 0); }
      to { clip-path: inset(0 0% 0 0); }
    }
    @keyframes gradientShift {
      0% { background-position: 0% 50%; }
      50% { background-position: 100% 50%; }
      100% { background-position: 0% 50%; }
    }
    .robot-dance { animation: robotDance 3s ease-in-out infinite; }
    .float-slow { animation: floatSlow 8s ease-in-out infinite; }
    .orbit { animation: orbitSpin 20s linear infinite; }
    .text-reveal { animation: textReveal 1s ease forwards; }
    .gradient-bg { 
      background: linear-gradient(270deg, #00d4ff, #3b82f6, #a855f7, #00d4ff);
      background-size: 400% 400%;
      animation: gradientShift 8s ease infinite;
    }
  </style>
</svelte:head>

{#if showLogin}
  <!-- ═══════════════════════════════════════════════════════════════════════════ -->
  <!-- LOGIN MODAL -->
  <!-- ═══════════════════════════════════════════════════════════════════════════ -->
  <div class="fixed inset-0 z-50 flex items-center justify-center p-4">
    <button onclick={() => (showLogin = false)} class="absolute inset-0 bg-black/80 backdrop-blur-md" aria-label="Close"></button>
    <div class="relative w-full max-w-md glass-card rounded-3xl p-8 shadow-glow-lg {mounted ? 'scale-100 opacity-100' : 'scale-95 opacity-0'} transition-all duration-300 overflow-hidden">
      <!-- Top gradient accent -->
      <div class="absolute top-0 left-0 right-0 h-1 bg-brand-gradient"></div>
      <!-- Background orb -->
      <div class="absolute -top-20 -right-20 w-40 h-40 bg-brand-cyan/5 rounded-full blur-[60px]"></div>

      <!-- Close -->
      <button onclick={() => (showLogin = false)} class="absolute top-4 right-4 p-2 text-gray-500 hover:text-white rounded-lg hover:bg-white/5 transition-colors">
        <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" /></svg>
      </button>

      <!-- Header -->
      <div class="flex items-center gap-3 mb-6 relative z-10">
        <div class="w-11 h-11 rounded-xl bg-brand-gradient flex items-center justify-center shadow-glow">
          <span class="text-white font-bold text-lg">K</span>
        </div>
        <div>
          <h2 class="text-lg font-bold text-white">{isRegister ? 'Create Account' : 'Welcome Back'}</h2>
          <p class="text-xs text-gray-500">{isRegister ? 'Start your AI journey' : 'Sign in to continue'}</p>
        </div>
      </div>

      <!-- OAuth Buttons -->
      <div class="relative z-10 space-y-2.5 mb-5">
        <button class="w-full flex items-center gap-3 px-4 py-3 glass-card rounded-xl hover:border-brand-cyan/30 transition-all group">
          <svg class="w-5 h-5" viewBox="0 0 24 24"><path d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z" fill="#4285F4"/><path d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z" fill="#34A853"/><path d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z" fill="#FBBC05"/><path d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z" fill="#EA4335"/></svg>
          <span class="text-sm text-gray-300 group-hover:text-white transition-colors">Continue with Google</span>
        </button>
        <button class="w-full flex items-center gap-3 px-4 py-3 glass-card rounded-xl hover:border-brand-purple/30 transition-all group">
          <svg class="w-5 h-5 text-white" fill="currentColor" viewBox="0 0 24 24"><path d="M12 0c-6.626 0-12 5.373-12 12 0 5.302 3.438 9.8 8.207 11.387.599.111.793-.261.793-.577v-2.234c-3.338.726-4.033-1.416-4.033-1.416-.546-1.387-1.333-1.756-1.333-1.756-1.089-.745.083-.729.083-.729 1.205.084 1.839 1.237 1.839 1.237 1.07 1.834 2.807 1.304 3.492.997.107-.775.418-1.305.762-1.604-2.665-.305-5.467-1.334-5.467-5.931 0-1.311.469-2.381 1.236-3.221-.124-.303-.535-1.524.117-3.176 0 0 1.008-.322 3.301 1.23.957-.266 1.983-.399 3.003-.404 1.02.005 2.047.138 3.006.404 2.291-1.552 3.297-1.23 3.297-1.23.653 1.653.242 2.874.118 3.176.77.84 1.235 1.911 1.235 3.221 0 4.609-2.807 5.624-5.479 5.921.43.372.823 1.102.823 2.222v3.293c0 .319.192.694.801.576 4.765-1.589 8.199-6.086 8.199-11.386 0-6.627-5.373-12-12-12z"/></svg>
          <span class="text-sm text-gray-300 group-hover:text-white transition-colors">Continue with GitHub</span>
        </button>
      </div>

      <!-- Divider -->
      <div class="relative z-10 flex items-center gap-3 mb-5">
        <div class="flex-1 h-px bg-gradient-to-r from-transparent via-brand-border to-transparent"></div>
        <span class="text-[10px] text-gray-600 uppercase tracking-wider">or use email</span>
        <div class="flex-1 h-px bg-gradient-to-r from-transparent via-brand-border to-transparent"></div>
      </div>

      <!-- Email Form -->
      <form onsubmit={(e) => { e.preventDefault(); handleSubmit(); }} class="relative z-10 space-y-3">
        {#if isRegister}
          <div class="relative">
            <input type="text" bind:value={fullName} placeholder="Full Name" class="input-brand pl-10" />
            <svg class="w-4 h-4 absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" /></svg>
          </div>
        {/if}
        <div class="relative">
          <input type="email" bind:value={email} placeholder="Email address" class="input-brand pl-10" />
          <svg class="w-4 h-4 absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" /></svg>
        </div>
        <div class="relative">
          <input type="password" bind:value={password} placeholder="Password" class="input-brand pl-10" />
          <svg class="w-4 h-4 absolute left-3.5 top-1/2 -translate-y-1/2 text-gray-500" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" /></svg>
        </div>

        {#if error}
          <div class="flex items-center gap-2 px-3 py-2.5 rounded-xl bg-red-500/10 border border-red-500/20">
            <svg class="w-4 h-4 text-red-400 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
            <span class="text-xs text-red-400">{error}</span>
          </div>
        {/if}

        <button type="submit" disabled={isLoading} class="w-full btn-brand py-3.5 text-sm disabled:opacity-50 relative overflow-hidden group">
          <span class="relative z-10">
            {#if isLoading}
              <span class="w-5 h-5 border-2 border-white/30 border-t-white rounded-full animate-spin inline-block"></span>
            {:else}
              {isRegister ? 'Create Account' : 'Sign In'} →
            {/if}
          </span>
          <div class="absolute inset-0 bg-white/10 translate-x-[-100%] group-hover:translate-x-[100%] transition-transform duration-700 skew-x-12"></div>
        </button>
      </form>

      <!-- Footer -->
      <div class="relative z-10 mt-5 text-center">
        <p class="text-sm text-gray-500">
          {isRegister ? 'Already have an account?' : "Don't have an account?"}
          <button onclick={() => { isRegister = !isRegister; error = ''; }} class="text-brand-cyan ml-1 hover:text-white transition-colors font-medium">{isRegister ? 'Sign In' : 'Sign Up'}</button>
        </p>
      </div>

      <!-- Trust -->
      <div class="relative z-10 flex items-center justify-center gap-5 mt-5 pt-4 border-t border-brand-border/30">
        <span class="flex items-center gap-1 text-[9px] text-gray-600"><svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 15v2m-6 4h12a2 2 0 002-2v-6a2 2 0 00-2-2H6a2 2 0 00-2 2v6a2 2 0 002 2zm10-10V7a4 4 0 00-8 0v4h8z" /></svg>Encrypted</span>
        <span class="flex items-center gap-1 text-[9px] text-gray-600"><svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z" /></svg>Secure</span>
        <span class="flex items-center gap-1 text-[9px] text-gray-600"><svg class="w-3 h-3" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M13 10V3L4 14h7v7l9-11h-7z" /></svg>Fast</span>
      </div>
    </div>
  </div>
{/if}

<!-- ═══════════════════════════════════════════════════════════════════════════════ -->
<!-- LANDING PAGE -->
<!-- ═══════════════════════════════════════════════════════════════════════════════ -->
<div class="relative overflow-x-hidden">

  <!-- ═══ SECTION 1: HERO ═══ -->
  <section class="min-h-screen relative flex items-center justify-center overflow-hidden">
    <!-- Background effects -->
    <div class="absolute inset-0">
      <div class="absolute inset-0 opacity-[0.03]" style="background-image: radial-gradient(circle, rgba(0,212,255,0.5) 1px, transparent 1px); background-size: 40px 40px;"></div>
      <div class="absolute top-1/4 left-1/2 -translate-x-1/2 w-[800px] h-[800px] rounded-full opacity-10 gradient-bg blur-[100px]"></div>
    </div>

    <!-- 3D Robot Character -->
    <div class="absolute right-[5%] top-[15%] opacity-40 lg:opacity-80 pointer-events-none">
      <div class="robot-dance" style="filter: drop-shadow(0 20px 60px rgba(0,212,255,0.3));">
        <svg width="280" height="340" viewBox="0 0 280 340" fill="none">
          <!-- Shadow -->
          <ellipse cx="140" cy="330" rx="50" ry="8" fill="rgba(0,212,255,0.1)"/>
          
          <!-- Legs with 3D gradient -->
          <rect x="100" y="245" width="24" height="60" rx="12" fill="url(#leg3d)"/>
          <rect x="156" y="245" width="24" height="60" rx="12" fill="url(#leg3d)"/>
          <!-- Feet -->
          <ellipse cx="112" cy="305" rx="18" ry="8" fill="url(#metalGrad)"/>
          <ellipse cx="168" cy="305" rx="18" ry="8" fill="url(#metalGrad)"/>
          
          <!-- Body with 3D metallic look -->
          <rect x="80" y="120" width="120" height="130" rx="30" fill="url(#body3d)"/>
          <rect x="80" y="120" width="120" height="130" rx="30" fill="url(#bodyShine)" opacity="0.4"/>
          <!-- Body highlight edge -->
          <rect x="82" y="122" width="116" height="126" rx="28" fill="none" stroke="rgba(0,212,255,0.2)" stroke-width="1"/>
          
          <!-- Chest arc reactor -->
          <circle cx="140" cy="180" r="20" fill="url(#reactor)"/>
          <circle cx="140" cy="180" r="14" fill="#0b1121" opacity="0.8"/>
          <circle cx="140" cy="180" r="10" fill="url(#reactorGlow)" class="animate-pulse"/>
          <circle cx="140" cy="180" r="6" fill="#00d4ff" opacity="0.9"/>
          <!-- Reactor rings -->
          <circle cx="140" cy="180" r="18" fill="none" stroke="#00d4ff" stroke-width="0.5" opacity="0.4"/>
          <circle cx="140" cy="180" r="24" fill="none" stroke="#a855f7" stroke-width="0.3" opacity="0.3" stroke-dasharray="3 3"/>
          
          <!-- Arms with joints -->
          <rect x="42" y="140" width="38" height="18" rx="9" fill="url(#arm3d)" class="origin-right" style="animation: robotDance 2.5s ease-in-out infinite reverse;"/>
          <circle cx="48" cy="149" r="8" fill="url(#metalGrad)"/>
          <rect x="200" y="140" width="38" height="18" rx="9" fill="url(#arm3d)" style="animation: robotDance 3s ease-in-out infinite;"/>
          <circle cx="232" cy="149" r="8" fill="url(#metalGrad)"/>
          
          <!-- Neck -->
          <rect x="125" y="100" width="30" height="22" rx="8" fill="url(#metalGrad)"/>
          
          <!-- Head with 3D visor -->
          <rect x="95" y="40" width="90" height="65" rx="20" fill="url(#head3d)"/>
          <rect x="97" y="42" width="86" height="61" rx="18" fill="none" stroke="rgba(0,212,255,0.15)" stroke-width="1"/>
          <!-- Visor -->
          <rect x="105" y="58" width="70" height="28" rx="14" fill="url(#visor)"/>
          <rect x="105" y="58" width="70" height="28" rx="14" fill="url(#visorShine)" opacity="0.3"/>
          <!-- Eyes inside visor -->
          <circle cx="125" cy="72" r="7" fill="#00d4ff" opacity="0.9">
            <animate attributeName="opacity" values="0.9;0.4;0.9" dur="3s" repeatCount="indefinite"/>
          </circle>
          <circle cx="155" cy="72" r="7" fill="#a855f7" opacity="0.9">
            <animate attributeName="opacity" values="0.9;0.4;0.9" dur="3s" begin="0.5s" repeatCount="indefinite"/>
          </circle>
          <!-- Eye glow -->
          <circle cx="125" cy="72" r="12" fill="#00d4ff" opacity="0.15" class="animate-pulse"/>
          <circle cx="155" cy="72" r="12" fill="#a855f7" opacity="0.15" class="animate-pulse" style="animation-delay: 0.5s"/>
          
          <!-- Antenna -->
          <line x1="140" y1="40" x2="140" y2="18" stroke="url(#antennaGrad)" stroke-width="3" stroke-linecap="round"/>
          <circle cx="140" cy="14" r="6" fill="url(#reactorGlow)"/>
          <circle cx="140" cy="14" r="10" fill="#00d4ff" opacity="0.2" class="animate-ping" style="animation-duration: 2s;"/>
          
          <!-- Ear pieces -->
          <circle cx="90" cy="70" r="8" fill="url(#metalGrad)"/>
          <circle cx="90" cy="70" r="4" fill="#00d4ff" opacity="0.5"/>
          <circle cx="190" cy="70" r="8" fill="url(#metalGrad)"/>
          <circle cx="190" cy="70" r="4" fill="#a855f7" opacity="0.5"/>
          
          <!-- Spider-web neural lines from body -->
          <line x1="80" y1="160" x2="40" y2="120" stroke="#00d4ff" stroke-width="0.5" opacity="0.3"/>
          <line x1="200" y1="160" x2="240" y2="120" stroke="#a855f7" stroke-width="0.5" opacity="0.3"/>
          <line x1="80" y1="200" x2="30" y2="220" stroke="#3b82f6" stroke-width="0.5" opacity="0.2"/>
          <line x1="200" y1="200" x2="250" y2="220" stroke="#3b82f6" stroke-width="0.5" opacity="0.2"/>
          <circle cx="40" cy="120" r="3" fill="#00d4ff" opacity="0.4"/>
          <circle cx="240" cy="120" r="3" fill="#a855f7" opacity="0.4"/>
          <circle cx="30" cy="220" r="2" fill="#3b82f6" opacity="0.3"/>
          <circle cx="250" cy="220" r="2" fill="#3b82f6" opacity="0.3"/>
          
          <defs>
            <linearGradient id="body3d" x1="80" y1="120" x2="200" y2="250">
              <stop offset="0%" stop-color="#1a2d50"/><stop offset="40%" stop-color="#243b66"/><stop offset="100%" stop-color="#162544"/>
            </linearGradient>
            <linearGradient id="bodyShine" x1="80" y1="120" x2="200" y2="250">
              <stop offset="0%" stop-color="white" stop-opacity="0.1"/><stop offset="50%" stop-color="white" stop-opacity="0"/><stop offset="100%" stop-color="white" stop-opacity="0.05"/>
            </linearGradient>
            <linearGradient id="head3d" x1="95" y1="40" x2="185" y2="105">
              <stop offset="0%" stop-color="#1e3355"/><stop offset="100%" stop-color="#152845"/>
            </linearGradient>
            <linearGradient id="visor" x1="105" y1="58" x2="175" y2="86">
              <stop offset="0%" stop-color="#0a1628"/><stop offset="100%" stop-color="#0f1e35"/>
            </linearGradient>
            <linearGradient id="visorShine" x1="105" y1="58" x2="175" y2="86">
              <stop offset="0%" stop-color="white"/><stop offset="30%" stop-color="transparent"/>
            </linearGradient>
            <linearGradient id="metalGrad" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stop-color="#2a4a7f"/><stop offset="100%" stop-color="#1a3355"/>
            </linearGradient>
            <linearGradient id="leg3d" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stop-color="#1e3a5f"/><stop offset="100%" stop-color="#152d4d"/>
            </linearGradient>
            <linearGradient id="arm3d" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stop-color="#1e3a5f"/><stop offset="100%" stop-color="#193352"/>
            </linearGradient>
            <radialGradient id="reactor">
              <stop offset="0%" stop-color="#00d4ff" stop-opacity="0.4"/><stop offset="100%" stop-color="#00d4ff" stop-opacity="0"/>
            </radialGradient>
            <radialGradient id="reactorGlow">
              <stop offset="0%" stop-color="#00d4ff"/><stop offset="100%" stop-color="#3b82f6"/>
            </radialGradient>
            <linearGradient id="antennaGrad" x1="140" y1="40" x2="140" y2="18">
              <stop offset="0%" stop-color="#2a4a7f"/><stop offset="100%" stop-color="#00d4ff"/>
            </linearGradient>
          </defs>
        </svg>
      </div>
    </div>

    <!-- Left side: Floating 3D hologram/dashboard -->
    <div class="absolute left-[3%] top-[18%] opacity-40 lg:opacity-70 pointer-events-none">
      <div class="float-slow" style="filter: drop-shadow(0 10px 40px rgba(0,212,255,0.2));">
        <!-- Holographic dashboard -->
        <svg width="240" height="280" viewBox="0 0 240 280" fill="none">
          <!-- Main screen -->
          <rect x="20" y="30" width="200" height="140" rx="12" fill="url(#screenBg)" opacity="0.8"/>
          <rect x="20" y="30" width="200" height="140" rx="12" fill="none" stroke="url(#screenBorder)" stroke-width="1" opacity="0.6"/>
          <!-- Screen content - waveform -->
          <path d="M40 100 Q60 70 80 100 Q100 130 120 100 Q140 70 160 100 Q180 130 200 100" stroke="#00d4ff" stroke-width="1.5" fill="none" opacity="0.7">
            <animate attributeName="d" values="M40 100 Q60 70 80 100 Q100 130 120 100 Q140 70 160 100 Q180 130 200 100;M40 100 Q60 120 80 100 Q100 80 120 100 Q140 120 160 100 Q180 80 200 100;M40 100 Q60 70 80 100 Q100 130 120 100 Q140 70 160 100 Q180 130 200 100" dur="3s" repeatCount="indefinite"/>
          </path>
          <!-- Screen dots/data -->
          <circle cx="50" cy="55" r="3" fill="#00d4ff" opacity="0.6"/>
          <circle cx="65" cy="55" r="3" fill="#3b82f6" opacity="0.6"/>
          <circle cx="80" cy="55" r="3" fill="#a855f7" opacity="0.6"/>
          <rect x="100" y="50" width="60" height="6" rx="3" fill="#1a2d50"/>
          <rect x="100" y="50" width="35" height="6" rx="3" fill="url(#barGrad)" opacity="0.7"/>
          <!-- Lines below wave -->
          <rect x="40" y="130" width="80" height="3" rx="1.5" fill="#1a2d50"/><rect x="40" y="130" width="50" height="3" rx="1.5" fill="#00d4ff" opacity="0.3"/>
          <rect x="40" y="140" width="60" height="3" rx="1.5" fill="#1a2d50"/><rect x="40" y="140" width="40" height="3" rx="1.5" fill="#a855f7" opacity="0.3"/>
          <rect x="40" y="150" width="100" height="3" rx="1.5" fill="#1a2d50"/><rect x="40" y="150" width="70" height="3" rx="1.5" fill="#3b82f6" opacity="0.3"/>
          
          <!-- Floating small cards -->
          <rect x="0" y="190" width="100" height="60" rx="10" fill="url(#screenBg)" opacity="0.7"/>
          <rect x="0" y="190" width="100" height="60" rx="10" fill="none" stroke="#00d4ff" stroke-width="0.5" opacity="0.3"/>
          <text x="15" y="215" font-size="7" fill="#00d4ff" opacity="0.8">LIVE</text>
          <circle cx="55" cy="212" r="3" fill="#22c55e" opacity="0.7"><animate attributeName="opacity" values="0.4;1;0.4" dur="1.5s" repeatCount="indefinite"/></circle>
          <rect x="15" y="225" width="70" height="3" rx="1.5" fill="#00d4ff" opacity="0.2"/>
          <rect x="15" y="233" width="50" height="3" rx="1.5" fill="#a855f7" opacity="0.2"/>
          
          <rect x="120" y="195" width="110" height="55" rx="10" fill="url(#screenBg)" opacity="0.6"/>
          <rect x="120" y="195" width="110" height="55" rx="10" fill="none" stroke="#a855f7" stroke-width="0.5" opacity="0.3"/>
          <text x="135" y="218" font-size="7" fill="#a855f7" opacity="0.8">AI ANSWER</text>
          <rect x="135" y="225" width="80" height="3" rx="1.5" fill="white" opacity="0.1"/>
          <rect x="135" y="232" width="60" height="3" rx="1.5" fill="white" opacity="0.07"/>
          <rect x="135" y="239" width="70" height="3" rx="1.5" fill="white" opacity="0.05"/>
          
          <!-- Connection lines -->
          <line x1="20" y1="170" x2="50" y2="190" stroke="#00d4ff" stroke-width="0.5" opacity="0.3" stroke-dasharray="2 2"/>
          <line x1="180" y1="170" x2="175" y2="195" stroke="#a855f7" stroke-width="0.5" opacity="0.3" stroke-dasharray="2 2"/>
          
          <defs>
            <linearGradient id="screenBg" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#0f1e35"/><stop offset="100%" stop-color="#0a1628"/></linearGradient>
            <linearGradient id="screenBorder"><stop offset="0%" stop-color="#00d4ff" stop-opacity="0.3"/><stop offset="50%" stop-color="#3b82f6" stop-opacity="0.2"/><stop offset="100%" stop-color="#a855f7" stop-opacity="0.3"/></linearGradient>
            <linearGradient id="barGrad"><stop offset="0%" stop-color="#00d4ff"/><stop offset="100%" stop-color="#a855f7"/></linearGradient>
          </defs>
        </svg>
      </div>
    </div>

    <!-- Orbiting elements -->
    <div class="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[300px] h-[300px] pointer-events-none opacity-30">
      <div class="orbit" style="animation-duration: 15s;"><div class="w-4 h-4 rounded-full bg-brand-cyan shadow-glow"></div></div>
      <div class="orbit" style="animation-duration: 20s; animation-delay: -5s;"><div class="w-3 h-3 rounded-full bg-brand-purple shadow-glow-purple"></div></div>
      <div class="orbit" style="animation-duration: 25s; animation-delay: -10s;"><div class="w-2 h-2 rounded-full bg-brand-blue"></div></div>
    </div>

    <!-- Content -->
    <div class="relative z-10 text-center px-6 max-w-5xl mx-auto">
      <!-- Badge -->
      <div class="inline-flex items-center gap-2 px-4 py-2 glass-card rounded-full mb-8 {mounted ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-4'} transition-all duration-700" style="transition-delay: 200ms;">
        <span class="w-2 h-2 bg-brand-cyan rounded-full animate-pulse"></span>
        <span class="text-xs text-gray-300">Now in Public Beta</span>
        <span class="text-xs text-brand-cyan">→</span>
      </div>

      <!-- Main heading -->
      <h1 class="text-6xl md:text-8xl font-bold mb-6 leading-tight {mounted ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-6'} transition-all duration-700" style="transition-delay: 400ms;">
        <span class="text-white">The Future of</span><br/>
        <span class="text-gradient">AI Assistance</span>
      </h1>

      <p class="text-xl md:text-2xl text-gray-400 max-w-2xl mx-auto mb-10 {mounted ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-6'} transition-all duration-700" style="transition-delay: 600ms;">
        One platform. Every AI model. Real-time meeting copilot, intelligent agents, and infinite memory.
      </p>

      <!-- CTA Buttons -->
      <div class="flex items-center justify-center gap-4 {mounted ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-6'} transition-all duration-700" style="transition-delay: 800ms;">
        <button onclick={() => (showLogin = true)} class="btn-brand px-8 py-4 text-base rounded-2xl">
          Get Started Free →
        </button>
        <a href="#features" class="btn-ghost px-6 py-4 rounded-2xl flex items-center gap-2">
          <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M14.752 11.168l-3.197-2.132A1 1 0 0010 9.87v4.263a1 1 0 001.555.832l3.197-2.132a1 1 0 000-1.664z" /><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M21 12a9 9 0 11-18 0 9 9 0 0118 0z" /></svg>
          Watch Demo
        </a>
      </div>

      <!-- Scroll indicator -->
      <div class="absolute bottom-8 left-1/2 -translate-x-1/2 animate-bounce">
        <svg class="w-6 h-6 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 14l-7 7m0 0l-7-7m7 7V3" /></svg>
      </div>
    </div>
  </section>

  <!-- ═══ SECTION 2: FEATURES ═══ -->
  <section id="features" class="py-32 px-6 relative">
    <div class="max-w-7xl mx-auto">
      <div class="text-center mb-20">
        <p class="text-brand-cyan text-sm font-medium tracking-wider uppercase mb-3">Capabilities</p>
        <h2 class="text-4xl md:text-5xl font-bold text-white mb-4">Everything AI, <span class="text-gradient">One Platform</span></h2>
        <p class="text-gray-400 text-lg max-w-xl mx-auto">From real-time meeting assistance to intelligent document search — Krysa AI handles it all.</p>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
        <!-- Feature cards -->
        {#each [
          { icon: '🎙️', title: 'Meeting AI Copilot', desc: 'Share your Zoom/Teams/Meet screen. AI listens, transcribes, and generates answers to interview questions in real-time.', gradient: 'from-cyan-500/20 to-blue-600/20' },
          { icon: '💬', title: 'Multi-Model Chat', desc: '7 LLM providers — OpenAI, Claude, Gemini, Ollama, OpenRouter, Azure, Custom. Switch models mid-conversation.', gradient: 'from-blue-500/20 to-indigo-600/20' },
          { icon: '🤖', title: 'Custom AI Agents', desc: 'Build agents with unique personas, system prompts, tools, and instructions. Templates for common use cases.', gradient: 'from-indigo-500/20 to-purple-600/20' },
          { icon: '📞', title: 'Agent Calling', desc: 'Voice-powered AI agents that make & receive calls. Automate outreach, screening, scheduling, and follow-ups with natural conversation.', gradient: 'from-rose-500/20 to-orange-500/20' },
          { icon: '⚡', title: 'FlowForge Automations', desc: 'Visual drag-and-drop workflow builder. Connect AI agents, APIs, triggers, and actions — like n8n but with native AI superpowers built in.', gradient: 'from-amber-500/20 to-yellow-500/20' },
          { icon: '📚', title: 'Knowledge Base & RAG', desc: 'Upload PDFs, DOCX, crawl websites. Hybrid semantic search with citations. RAG-augmented conversations.', gradient: 'from-purple-500/20 to-pink-600/20' },
          { icon: '🧠', title: 'Infinite Memory', desc: 'Long-term recall, conversation summaries, user preferences. AI remembers everything across sessions.', gradient: 'from-emerald-500/20 to-teal-600/20' },
          { icon: '🔌', title: '4 Vector Databases', desc: 'Pluggable architecture — Qdrant, PgVector, Pinecone, Chroma. Switch with one environment variable.', gradient: 'from-orange-500/20 to-red-500/20' },
          { icon: '🌐', title: 'API Mesh', desc: 'Connect any external API as a tool. Your agents can query databases, send emails, trigger webhooks, and orchestrate microservices.', gradient: 'from-sky-500/20 to-cyan-500/20' },
        ] as feature, i}
          <div class="glass-card-hover p-8 rounded-2xl group" style="transition-delay: {i * 50}ms;">
            <div class="w-16 h-16 rounded-2xl bg-gradient-to-br {feature.gradient} border border-white/5 flex items-center justify-center mb-6 group-hover:scale-110 transition-transform duration-300">
              <span class="text-3xl">{feature.icon}</span>
            </div>
            <h3 class="text-xl font-semibold text-white mb-3">{feature.title}</h3>
            <p class="text-sm text-gray-400 leading-relaxed">{feature.desc}</p>
          </div>
        {/each}
      </div>

      <!-- FlowForge highlight section -->
      <div class="mt-20 glass-card rounded-3xl p-10 md:p-14 relative overflow-hidden">
        <div class="absolute top-0 right-0 w-64 h-64 bg-amber-500/5 rounded-full blur-[80px]"></div>
        <div class="absolute bottom-0 left-0 w-48 h-48 bg-brand-cyan/5 rounded-full blur-[60px]"></div>

        <div class="relative z-10 flex flex-col lg:flex-row items-center gap-12">
          <!-- Left: Description -->
          <div class="flex-1">
            <div class="flex items-center gap-2 mb-4">
              <span class="text-2xl">⚡</span>
              <span class="text-xs font-semibold text-amber-400 tracking-wider uppercase">New</span>
            </div>
            <h3 class="text-3xl font-bold text-white mb-4">FlowForge <span class="text-gradient">Automations</span></h3>
            <p class="text-gray-400 mb-6 leading-relaxed">
              Build powerful AI workflows visually. Drag nodes, connect triggers, and let your agents work together autonomously. Like having a team of AI employees that never sleep.
            </p>
            <ul class="space-y-3">
              {#each [
                'Visual node-based workflow builder',
                'AI agent nodes with custom prompts',
                'HTTP webhooks, cron triggers, event listeners',
                'Conditional branching & loops',
                'Connect to 100+ external services',
                'Self-healing error recovery',
              ] as item}
                <li class="flex items-center gap-3 text-sm text-gray-300">
                  <span class="w-1.5 h-1.5 rounded-full bg-brand-cyan shrink-0"></span>
                  {item}
                </li>
              {/each}
            </ul>
          </div>

          <!-- Right: Visual workflow diagram -->
          <div class="flex-1 flex items-center justify-center">
            <div class="relative w-80 h-64">
              <!-- Trigger node -->
              <div class="absolute top-4 left-0 glass-card px-4 py-3 rounded-xl border-amber-500/30 shadow-lg animate-float" style="animation-delay: 0s;">
                <div class="flex items-center gap-2">
                  <div class="w-8 h-8 rounded-lg bg-amber-500/20 flex items-center justify-center"><span class="text-sm">📨</span></div>
                  <div><p class="text-[10px] text-gray-500">Trigger</p><p class="text-xs font-medium text-white">New Email</p></div>
                </div>
              </div>
              <!-- AI node -->
              <div class="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 glass-card px-4 py-3 rounded-xl border-brand-cyan/30 shadow-glow animate-float" style="animation-delay: 1s;">
                <div class="flex items-center gap-2">
                  <div class="w-8 h-8 rounded-lg bg-brand-cyan/20 flex items-center justify-center"><span class="text-sm">🤖</span></div>
                  <div><p class="text-[10px] text-gray-500">AI Agent</p><p class="text-xs font-medium text-white">Analyze & Reply</p></div>
                </div>
              </div>
              <!-- Action node -->
              <div class="absolute bottom-4 right-0 glass-card px-4 py-3 rounded-xl border-green-500/30 shadow-lg animate-float" style="animation-delay: 2s;">
                <div class="flex items-center gap-2">
                  <div class="w-8 h-8 rounded-lg bg-green-500/20 flex items-center justify-center"><span class="text-sm">✅</span></div>
                  <div><p class="text-[10px] text-gray-500">Action</p><p class="text-xs font-medium text-white">Send Response</p></div>
                </div>
              </div>
              <!-- Connection lines -->
              <svg class="absolute inset-0 w-full h-full pointer-events-none" viewBox="0 0 320 256">
                <path d="M100 40 Q160 80 160 128" stroke="url(#flowGrad)" stroke-width="2" fill="none" stroke-dasharray="4 4" opacity="0.6"/>
                <path d="M160 128 Q160 180 220 216" stroke="url(#flowGrad)" stroke-width="2" fill="none" stroke-dasharray="4 4" opacity="0.6"/>
                <defs><linearGradient id="flowGrad" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="#f59e0b"/><stop offset="50%" stop-color="#00d4ff"/><stop offset="100%" stop-color="#22c55e"/></linearGradient></defs>
              </svg>
            </div>
          </div>
        </div>
      </div>

      <!-- Agent Calling highlight section -->
      <div class="mt-8 glass-card rounded-3xl p-10 md:p-14 relative overflow-hidden">
        <div class="absolute top-0 left-0 w-48 h-48 bg-rose-500/5 rounded-full blur-[60px]"></div>
        <div class="absolute bottom-0 right-0 w-64 h-64 bg-brand-purple/5 rounded-full blur-[80px]"></div>

        <div class="relative z-10 flex flex-col lg:flex-row-reverse items-center gap-12">
          <!-- Right: Description -->
          <div class="flex-1">
            <div class="flex items-center gap-2 mb-4">
              <span class="text-2xl">📞</span>
              <span class="text-xs font-semibold text-rose-400 tracking-wider uppercase">Coming Soon</span>
            </div>
            <h3 class="text-3xl font-bold text-white mb-4">Agent <span class="text-gradient">Calling</span></h3>
            <p class="text-gray-400 mb-6 leading-relaxed">
              Your AI agents can now make and receive phone calls with natural human-like voice. Screen candidates, book appointments, handle customer support — all on autopilot.
            </p>
            <ul class="space-y-3">
              {#each [
                'Outbound & inbound voice AI agents',
                'Natural voice synthesis (11 languages)',
                'Real-time speech understanding',
                'Call scripts with dynamic branching',
                'CRM & calendar integration',
                'Call recording & transcript export',
              ] as item}
                <li class="flex items-center gap-3 text-sm text-gray-300">
                  <span class="w-1.5 h-1.5 rounded-full bg-brand-purple shrink-0"></span>
                  {item}
                </li>
              {/each}
            </ul>
          </div>

          <!-- Left: Phone visual -->
          <div class="flex-1 flex items-center justify-center">
            <div class="relative">
              <!-- Phone frame -->
              <div class="w-48 h-80 glass-card rounded-[2rem] border-2 border-brand-border/50 p-3 shadow-glow-purple animate-float">
                <div class="w-full h-full bg-brand-darker rounded-[1.5rem] p-4 flex flex-col items-center justify-center">
                  <!-- Call UI -->
                  <div class="w-16 h-16 rounded-full bg-gradient-to-br from-green-400 to-emerald-600 flex items-center justify-center mb-4 animate-pulse shadow-lg">
                    <svg class="w-7 h-7 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M3 5a2 2 0 012-2h3.28a1 1 0 01.948.684l1.498 4.493a1 1 0 01-.502 1.21l-2.257 1.13a11.042 11.042 0 005.516 5.516l1.13-2.257a1 1 0 011.21-.502l4.493 1.498a1 1 0 01.684.949V19a2 2 0 01-2 2h-1C9.716 21 3 14.284 3 6V5z" /></svg>
                  </div>
                  <p class="text-xs text-white font-medium mb-1">AI Agent Calling</p>
                  <p class="text-[10px] text-green-400">Connected · 02:34</p>
                  <!-- Waveform -->
                  <div class="flex items-center gap-0.5 mt-4">
                    {#each Array(12) as _, i}
                      <div class="w-1 rounded-full bg-brand-cyan/60" style="height: {8 + Math.random() * 16}px; animation: pulse 1.{i}s ease-in-out infinite;"></div>
                    {/each}
                  </div>
                </div>
              </div>
              <!-- Floating rings -->
              <div class="absolute -top-4 -right-4 w-8 h-8 rounded-full border-2 border-green-400/30 animate-ping" style="animation-duration: 2s;"></div>
              <div class="absolute -bottom-2 -left-2 w-6 h-6 rounded-full border-2 border-brand-purple/30 animate-ping" style="animation-duration: 3s;"></div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </section>

  <!-- ═══ SECTION 3: HOW IT WORKS ═══ -->
  <section class="py-32 px-6 relative">
    <div class="absolute inset-0 bg-gradient-to-b from-transparent via-brand-cyan/[0.02] to-transparent"></div>
    <div class="max-w-5xl mx-auto relative z-10">
      <div class="text-center mb-16">
        <p class="text-brand-purple text-sm font-medium tracking-wider uppercase mb-3">How it works</p>
        <h2 class="text-4xl md:text-5xl font-bold text-white">Three Steps to <span class="text-gradient">AI Power</span></h2>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-3 gap-8">
        {#each [
          { step: '01', title: 'Connect', desc: 'Sign up, connect your LLM provider (or use free local Ollama), and you are ready.' },
          { step: '02', title: 'Configure', desc: 'Create agents, upload knowledge docs, set preferences. Krysa AI adapts to your workflow.' },
          { step: '03', title: 'Conquer', desc: 'Ace interviews with Meeting AI, build with custom agents, search knowledge instantly.' },
        ] as item}
          <div class="text-center group">
            <div class="w-20 h-20 mx-auto mb-6 rounded-2xl glass-card flex items-center justify-center group-hover:shadow-glow transition-all duration-300">
              <span class="text-2xl font-bold text-gradient">{item.step}</span>
            </div>
            <h3 class="text-lg font-semibold text-white mb-2">{item.title}</h3>
            <p class="text-sm text-gray-400">{item.desc}</p>
          </div>
        {/each}
      </div>
    </div>
  </section>

  <!-- ═══ SECTION 4: TESTIMONIALS / STATS ═══ -->
  <section class="py-32 px-6 relative">
    <div class="max-w-7xl mx-auto">
      <div class="glass-card rounded-3xl p-12 md:p-16 text-center relative overflow-hidden">
        <!-- Background decoration -->
        <div class="absolute top-0 left-0 w-full h-full opacity-10">
          <div class="absolute top-[-50%] left-[-20%] w-[600px] h-[600px] rounded-full bg-brand-cyan blur-[100px]"></div>
          <div class="absolute bottom-[-50%] right-[-20%] w-[600px] h-[600px] rounded-full bg-brand-purple blur-[100px]"></div>
        </div>

        <div class="relative z-10">
          <h2 class="text-4xl md:text-5xl font-bold text-white mb-4">Built for <span class="text-gradient">Builders</span></h2>
          <p class="text-lg text-gray-400 max-w-xl mx-auto mb-12">Open source. Self-hosted. Your data stays yours. No vendor lock-in.</p>

          <div class="grid grid-cols-2 md:grid-cols-4 gap-8 mb-12">
            {#each [
              { value: '7+', label: 'AI Providers' },
              { value: '100%', label: 'Open Source' },
              { value: '< 1s', label: 'Response Time' },
              { value: '∞', label: 'Customization' },
            ] as stat}
              <div>
                <p class="text-3xl md:text-4xl font-bold text-gradient mb-1">{stat.value}</p>
                <p class="text-sm text-gray-500">{stat.label}</p>
              </div>
            {/each}
          </div>

          <button onclick={() => (showLogin = true)} class="btn-brand px-10 py-4 text-lg rounded-2xl">
            Start Building Now →
          </button>
        </div>
      </div>
    </div>
  </section>

  <!-- ═══ SECTION 5: OUR STORY ═══ -->
  <section class="py-32 px-6 relative">
    <div class="max-w-4xl mx-auto">
      <div class="text-center mb-12">
        <p class="text-brand-cyan text-sm font-medium tracking-wider uppercase mb-3">Our Story</p>
        <h2 class="text-4xl font-bold text-white mb-6">Why We Built <span class="text-gradient">Krysa AI</span></h2>
      </div>

      <div class="glass-card rounded-2xl p-8 md:p-12 space-y-6 text-gray-300 leading-relaxed">
        <p class="text-lg">
          We were tired of juggling 10 different AI tools. One for chat, another for meetings, a third for document search, a fourth for memory. <span class="text-white font-medium">None of them talked to each other.</span>
        </p>
        <p>
          So we built Krysa AI — a single platform where your AI assistant knows everything: your documents, your conversations, your preferences. Where you can ace interviews with real-time AI coaching, search your knowledge base in natural language, and build custom agents that actually understand your workflow.
        </p>
        <p>
          The name <span class="text-brand-cyan font-medium">"Krysa"</span> means <em>connected</em> — because AI should connect to everything in your work life, not live in isolated silos.
        </p>
        <p class="text-white font-medium">
          AI Connected to All. That's our promise.
        </p>
      </div>
    </div>
  </section>

  <!-- ═══ FOOTER ═══ -->
  <footer class="border-t border-brand-border/30 py-12 px-6">
    <div class="max-w-7xl mx-auto flex flex-col md:flex-row items-center justify-between gap-6">
      <div class="flex items-center gap-3">
        <div class="w-8 h-8 rounded-lg bg-brand-gradient flex items-center justify-center">
          <span class="text-white font-bold text-xs">K</span>
        </div>
        <span class="text-sm text-gray-400">Krysa AI · AI Connected to All</span>
      </div>
      <div class="flex items-center gap-6">
        <button onclick={() => (showLogin = true)} class="text-sm text-gray-400 hover:text-brand-cyan transition-colors">Sign In</button>
        <a href="#features" class="text-sm text-gray-400 hover:text-white transition-colors">Features</a>
        <span class="text-sm text-gray-600">© 2024</span>
      </div>
    </div>
  </footer>
</div>
