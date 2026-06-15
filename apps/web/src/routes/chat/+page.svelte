<script lang="ts">
  import ChatSidebar from '$lib/components/chat/ChatSidebar.svelte';
  import ChatWindow from '$lib/components/chat/ChatWindow.svelte';
  import { chatStore } from '$lib/stores/chat.svelte';
  import { goto } from '$app/navigation';
  import { onMount } from 'svelte';

  let sidebarOpen = $state(true);

  onMount(() => {
    // Check if user is authenticated
    const token = localStorage.getItem('access_token');
    if (!token) {
      goto('/');
      return;
    }
    // Load conversations for the current user
    chatStore.reload();
  });

  function toggleSidebar() {
    sidebarOpen = !sidebarOpen;
  }
</script>

<svelte:head>
  <title>Chat - Krysa AI</title>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/styles/github.min.css" />
</svelte:head>

<div class="h-screen flex overflow-hidden">
  <!-- Mobile sidebar toggle -->
  <button
    onclick={toggleSidebar}
    class="lg:hidden fixed top-4 left-4 z-50 p-2 bg-gray-900 text-white rounded-lg shadow-lg"
    aria-label="Toggle sidebar"
  >
    <svg class="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
      {#if sidebarOpen}
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
      {:else}
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16" />
      {/if}
    </svg>
  </button>

  <!-- Sidebar -->
  <div class="{sidebarOpen ? 'translate-x-0' : '-translate-x-full'} lg:translate-x-0 fixed lg:relative inset-y-0 left-0 z-40 transition-transform duration-300 ease-in-out">
    <ChatSidebar onNewChat={() => { sidebarOpen = false; }} />
  </div>

  <!-- Overlay for mobile -->
  {#if sidebarOpen}
    <button
      onclick={() => (sidebarOpen = false)}
      class="lg:hidden fixed inset-0 z-30 bg-black/50"
      aria-label="Close sidebar"
    ></button>
  {/if}

  <!-- Main chat area -->
  <div class="flex-1 flex flex-col min-w-0">
    <!-- Top bar -->
    <header class="h-14 border-b bg-white flex items-center justify-between px-4 shrink-0">
      <div class="flex items-center gap-3">
        <button
          onclick={toggleSidebar}
          class="hidden lg:block p-1.5 hover:bg-gray-100 rounded-lg transition-colors"
          aria-label="Toggle sidebar"
        >
          <svg class="w-5 h-5 text-gray-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 6h16M4 12h16M4 18h16" />
          </svg>
        </button>
        <h1 class="text-sm font-semibold text-gray-800 truncate">
          {chatStore.activeConversation?.title ?? 'Krysa AI Chat'}
        </h1>
      </div>
      <div class="flex items-center gap-2">
        <a
          href="/dashboard"
          class="p-2 text-gray-500 hover:text-gray-700 hover:bg-gray-100 rounded-lg transition-colors text-sm"
        >
          Dashboard
        </a>
      </div>
    </header>

    <!-- Chat window -->
    <div class="flex-1 min-h-0">
      <ChatWindow />
    </div>
  </div>
</div>
