<script lang="ts">
  import { goto } from '$app/navigation';
  import { onMount } from 'svelte';
  import { page } from '$app/stores';
  import { authFetch } from '$lib/api';

  let userName = $state('');
  let userEmail = $state('');
  let fullName = $state('');
  let avatarUrl = $state('');
  let createdAt = $state('');
  let isLoading = $state(true);
  let activeTab = $state('profile');
  let saving = $state(false);
  let saveMessage = $state('');

  // Password change
  let oldPassword = $state('');
  let newPassword = $state('');
  let confirmPassword = $state('');
  let passwordError = $state('');
  let passwordSuccess = $state('');

  onMount(async () => {
    const token = localStorage.getItem('access_token');
    if (!token) { goto('/'); return; }

    // Check URL hash for tab navigation
    const hash = window.location.hash.replace('#', '');
    if (hash === 'billing' || hash === 'settings') activeTab = hash;

    try {
      const res = await authFetch('/auth/me');
      if (res.ok) {
        const user = await res.json();
        userName = user.full_name || user.email.split('@')[0];
        userEmail = user.email;
        fullName = user.full_name || '';
        avatarUrl = user.avatar_url || '';
        createdAt = user.created_at;
      } else {
        goto('/');
      }
    } catch {
      goto('/');
    } finally {
      isLoading = false;
    }
  });

  async function saveProfile() {
    saving = true;
    saveMessage = '';
    try {
      const res = await authFetch('/auth/me', {
        method: 'PUT',
        body: JSON.stringify({ full_name: fullName, avatar_url: avatarUrl || null }),
      });
      if (res.ok) {
        const user = await res.json();
        userName = user.full_name || user.email.split('@')[0];
        saveMessage = 'Profile updated successfully';
      } else {
        const data = await res.json().catch(() => ({}));
        saveMessage = data.detail || 'Failed to save';
      }
    } catch {
      saveMessage = 'Network error';
    } finally {
      saving = false;
      setTimeout(() => (saveMessage = ''), 3000);
    }
  }

  async function changePassword() {
    passwordError = '';
    passwordSuccess = '';
    if (newPassword !== confirmPassword) { passwordError = 'Passwords do not match'; return; }
    if (newPassword.length < 8) { passwordError = 'Password must be at least 8 characters'; return; }

    try {
      const res = await authFetch('/auth/change-password', {
        method: 'POST',
        body: JSON.stringify({ old_password: oldPassword, new_password: newPassword }),
      });
      if (res.ok) {
        passwordSuccess = 'Password changed successfully';
        oldPassword = '';
        newPassword = '';
        confirmPassword = '';
      } else {
        const data = await res.json().catch(() => ({}));
        passwordError = data.detail || 'Failed to change password';
      }
    } catch {
      passwordError = 'Network error';
    }
  }

  function logout() {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    goto('/');
  }
</script>

<svelte:head>
  <title>Profile - Krysa AI</title>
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
      <a href="/dashboard" class="flex items-center gap-3.5 hover:opacity-80 transition-opacity">
        <div class="w-10 h-10 rounded-xl bg-brand-gradient flex items-center justify-center shadow-glow">
          <span class="text-white font-bold text-base">K</span>
        </div>
        <div>
          <div class="flex items-center gap-1.5">
            <span class="font-bold text-white text-sm tracking-tight">Krysa</span>
            <span class="text-gradient font-bold text-sm">AI</span>
          </div>
          <p class="text-[9px] text-gray-500 tracking-wide">AI Connected to All</p>
        </div>
      </a>
      <a href="/dashboard" class="btn-ghost text-xs">← Back to Dashboard</a>
    </div>
  </header>

  <!-- Main Content -->
  <main class="relative z-10 max-w-4xl mx-auto px-6 py-10">
    {#if isLoading}
      <div class="flex items-center justify-center py-20">
        <div class="w-8 h-8 border-4 border-gray-700 border-t-brand-cyan rounded-full animate-spin"></div>
      </div>
    {:else}
      <!-- Profile Header -->
      <div class="glass-card rounded-2xl p-6 mb-8">
        <div class="flex items-center gap-5">
          <div class="w-16 h-16 rounded-2xl bg-brand-gradient flex items-center justify-center text-2xl font-bold text-white shadow-glow">
            {userName ? userName.charAt(0).toUpperCase() : '?'}
          </div>
          <div class="flex-1">
            <h1 class="text-xl font-bold text-white">{userName}</h1>
            <p class="text-sm text-gray-400">{userEmail}</p>
            {#if createdAt}
              <p class="text-[10px] text-gray-500 mt-1">Member since {new Date(createdAt).toLocaleDateString('en-US', { month: 'long', year: 'numeric' })}</p>
            {/if}
          </div>
        </div>
      </div>

      <!-- Tabs -->
      <div class="flex items-center gap-1 mb-8 p-1 glass-card rounded-xl w-fit">
        <button onclick={() => (activeTab = 'profile')} class="px-4 py-2 rounded-lg text-sm font-medium transition-all {activeTab === 'profile' ? 'bg-brand-cyan/20 text-brand-cyan' : 'text-gray-400 hover:text-white'}">
          Profile
        </button>
        <button onclick={() => (activeTab = 'billing')} class="px-4 py-2 rounded-lg text-sm font-medium transition-all {activeTab === 'billing' ? 'bg-brand-cyan/20 text-brand-cyan' : 'text-gray-400 hover:text-white'}">
          Billing & Plans
        </button>
        <button onclick={() => (activeTab = 'settings')} class="px-4 py-2 rounded-lg text-sm font-medium transition-all {activeTab === 'settings' ? 'bg-brand-cyan/20 text-brand-cyan' : 'text-gray-400 hover:text-white'}">
          Settings
        </button>
      </div>

      <!-- Tab Content -->
      {#if activeTab === 'profile'}
        <div class="glass-card rounded-2xl p-6 space-y-6">
          <h2 class="text-lg font-semibold text-white">Edit Profile</h2>

          <div class="space-y-4">
            <div>
              <label for="fullName" class="block text-xs font-medium text-gray-400 mb-1.5">Full Name</label>
              <input id="fullName" type="text" bind:value={fullName} placeholder="Your full name" class="input-brand" />
            </div>
            <div>
              <label for="email" class="block text-xs font-medium text-gray-400 mb-1.5">Email</label>
              <input id="email" type="email" value={userEmail} disabled class="input-brand opacity-60 cursor-not-allowed" />
              <p class="text-[10px] text-gray-500 mt-1">Email cannot be changed</p>
            </div>
            <div>
              <label for="avatarUrl" class="block text-xs font-medium text-gray-400 mb-1.5">Avatar URL</label>
              <input id="avatarUrl" type="text" bind:value={avatarUrl} placeholder="https://example.com/avatar.jpg" class="input-brand" />
            </div>
          </div>

          {#if saveMessage}
            <p class="text-sm {saveMessage.includes('success') ? 'text-green-400' : 'text-red-400'}">{saveMessage}</p>
          {/if}

          <button onclick={saveProfile} disabled={saving} class="btn-brand disabled:opacity-50">
            {saving ? 'Saving...' : 'Save Changes'}
          </button>
        </div>

        <!-- Change Password -->
        <div class="glass-card rounded-2xl p-6 space-y-6 mt-6">
          <h2 class="text-lg font-semibold text-white">Change Password</h2>

          <div class="space-y-4">
            <div>
              <label for="oldPass" class="block text-xs font-medium text-gray-400 mb-1.5">Current Password</label>
              <input id="oldPass" type="password" bind:value={oldPassword} placeholder="Enter current password" class="input-brand" />
            </div>
            <div>
              <label for="newPass" class="block text-xs font-medium text-gray-400 mb-1.5">New Password</label>
              <input id="newPass" type="password" bind:value={newPassword} placeholder="Enter new password" class="input-brand" />
            </div>
            <div>
              <label for="confirmPass" class="block text-xs font-medium text-gray-400 mb-1.5">Confirm New Password</label>
              <input id="confirmPass" type="password" bind:value={confirmPassword} placeholder="Confirm new password" class="input-brand" />
            </div>
          </div>

          {#if passwordError}
            <p class="text-sm text-red-400">{passwordError}</p>
          {/if}
          {#if passwordSuccess}
            <p class="text-sm text-green-400">{passwordSuccess}</p>
          {/if}

          <button onclick={changePassword} class="btn-brand">Change Password</button>
        </div>

      {:else if activeTab === 'billing'}
        <div class="glass-card rounded-2xl p-6 space-y-6">
          <h2 class="text-lg font-semibold text-white">Billing & Plans</h2>

          <!-- Current Plan -->
          <div class="p-5 rounded-xl border border-brand-cyan/30 bg-brand-cyan/5">
            <div class="flex items-center justify-between mb-3">
              <div>
                <h3 class="text-sm font-semibold text-white">Free Plan</h3>
                <p class="text-xs text-gray-400 mt-0.5">Basic access to all features</p>
              </div>
              <span class="px-3 py-1 text-xs font-medium rounded-full bg-brand-cyan/20 text-brand-cyan border border-brand-cyan/30">Active</span>
            </div>
            <div class="grid grid-cols-3 gap-4 mt-4">
              <div class="text-center">
                <p class="text-lg font-bold text-white">5</p>
                <p class="text-[10px] text-gray-500">Free Sessions</p>
              </div>
              <div class="text-center">
                <p class="text-lg font-bold text-white">100MB</p>
                <p class="text-[10px] text-gray-500">Knowledge Storage</p>
              </div>
              <div class="text-center">
                <p class="text-lg font-bold text-white">3</p>
                <p class="text-[10px] text-gray-500">AI Agents</p>
              </div>
            </div>
          </div>

          <!-- Upgrade Options -->
          <div class="grid grid-cols-2 gap-4">
            <div class="p-5 rounded-xl border border-brand-border hover:border-brand-cyan/30 transition-colors">
              <h3 class="text-sm font-semibold text-white mb-1">Pro</h3>
              <p class="text-2xl font-bold text-white mb-1">$19<span class="text-xs text-gray-400 font-normal">/mo</span></p>
              <ul class="space-y-1.5 mt-3">
                <li class="text-[11px] text-gray-400 flex items-center gap-1.5"><span class="text-green-400">✓</span> Unlimited sessions</li>
                <li class="text-[11px] text-gray-400 flex items-center gap-1.5"><span class="text-green-400">✓</span> 5GB storage</li>
                <li class="text-[11px] text-gray-400 flex items-center gap-1.5"><span class="text-green-400">✓</span> 10 AI Agents</li>
                <li class="text-[11px] text-gray-400 flex items-center gap-1.5"><span class="text-green-400">✓</span> Priority support</li>
              </ul>
              <button class="w-full mt-4 btn-brand text-xs py-2">Upgrade to Pro</button>
            </div>
            <div class="p-5 rounded-xl border border-brand-purple/30 bg-brand-purple/5">
              <h3 class="text-sm font-semibold text-white mb-1">Enterprise</h3>
              <p class="text-2xl font-bold text-white mb-1">Custom</p>
              <ul class="space-y-1.5 mt-3">
                <li class="text-[11px] text-gray-400 flex items-center gap-1.5"><span class="text-green-400">✓</span> Everything in Pro</li>
                <li class="text-[11px] text-gray-400 flex items-center gap-1.5"><span class="text-green-400">✓</span> Unlimited storage</li>
                <li class="text-[11px] text-gray-400 flex items-center gap-1.5"><span class="text-green-400">✓</span> Custom integrations</li>
                <li class="text-[11px] text-gray-400 flex items-center gap-1.5"><span class="text-green-400">✓</span> Dedicated support</li>
              </ul>
              <button class="w-full mt-4 btn-ghost text-xs py-2">Contact Sales</button>
            </div>
          </div>
        </div>

      {:else if activeTab === 'settings'}
        <div class="glass-card rounded-2xl p-6 space-y-6">
          <h2 class="text-lg font-semibold text-white">Settings</h2>

          <!-- Theme -->
          <div class="flex items-center justify-between p-4 rounded-xl border border-brand-border">
            <div>
              <p class="text-sm font-medium text-white">Dark Mode</p>
              <p class="text-[10px] text-gray-500">Application theme preference</p>
            </div>
            <div class="w-10 h-5 rounded-full bg-brand-cyan/30 border border-brand-cyan/50 flex items-center justify-end px-0.5">
              <div class="w-4 h-4 rounded-full bg-brand-cyan"></div>
            </div>
          </div>

          <!-- Notifications -->
          <div class="flex items-center justify-between p-4 rounded-xl border border-brand-border">
            <div>
              <p class="text-sm font-medium text-white">Email Notifications</p>
              <p class="text-[10px] text-gray-500">Receive updates about your account</p>
            </div>
            <div class="w-10 h-5 rounded-full bg-gray-700 border border-brand-border flex items-center px-0.5">
              <div class="w-4 h-4 rounded-full bg-gray-500"></div>
            </div>
          </div>

          <!-- AI Model Preferences -->
          <div class="p-4 rounded-xl border border-brand-border">
            <p class="text-sm font-medium text-white mb-1">Default AI Provider</p>
            <p class="text-[10px] text-gray-500 mb-3">Choose your preferred LLM for chat and meetings</p>
            <select class="input-brand text-sm">
              <option value="ollama">Ollama (Local)</option>
              <option value="openai">OpenAI</option>
              <option value="anthropic">Anthropic Claude</option>
              <option value="gemini">Google Gemini</option>
              <option value="openrouter">OpenRouter</option>
            </select>
          </div>

          <!-- Danger Zone -->
          <div class="p-4 rounded-xl border border-red-500/30 bg-red-500/5">
            <p class="text-sm font-medium text-red-400 mb-1">Danger Zone</p>
            <p class="text-[10px] text-gray-500 mb-3">Irreversible actions</p>
            <div class="flex gap-3">
              <button onclick={logout} class="px-4 py-2 text-xs font-medium text-red-400 border border-red-500/30 rounded-lg hover:bg-red-500/10 transition-colors">Logout</button>
              <button class="px-4 py-2 text-xs font-medium text-red-400 border border-red-500/30 rounded-lg hover:bg-red-500/10 transition-colors opacity-50 cursor-not-allowed" disabled>Delete Account</button>
            </div>
          </div>
        </div>
      {/if}
    {/if}
  </main>
</div>
