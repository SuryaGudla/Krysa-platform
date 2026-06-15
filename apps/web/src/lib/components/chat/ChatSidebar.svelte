<script lang="ts">
  import { chatStore } from '$lib/stores/chat.svelte';
  import { exportAsMarkdown, exportAsJSON, downloadFile } from '$lib/utils/export';
  import type { Conversation } from '$lib/types/chat';

  const { onNewChat }: { onNewChat?: () => void } = $props();

  let showExportMenu = $state<string | null>(null);

  function handleNewChat() {
    chatStore.createConversation();
    onNewChat?.();
  }

  function selectConversation(id: string) {
    chatStore.setActiveConversation(id);
  }

  function handlePin(e: Event, id: string) {
    e.stopPropagation();
    chatStore.togglePin(id);
  }

  function handleDelete(e: Event, id: string) {
    e.stopPropagation();
    chatStore.deleteConversation(id);
  }

  function handleExport(e: Event, conv: Conversation, format: 'md' | 'json') {
    e.stopPropagation();
    showExportMenu = null;
    if (format === 'md') {
      const content = exportAsMarkdown(conv);
      downloadFile(content, `${conv.title}.md`, 'text/markdown');
    } else {
      const content = exportAsJSON(conv);
      downloadFile(content, `${conv.title}.json`, 'application/json');
    }
  }

  function toggleExportMenu(e: Event, id: string) {
    e.stopPropagation();
    showExportMenu = showExportMenu === id ? null : id;
  }
</script>

<aside class="w-72 bg-gray-900 text-white flex flex-col h-full">
  <!-- Header -->
  <div class="p-4 border-b border-gray-700">
    <button
      onclick={handleNewChat}
      class="w-full flex items-center gap-2 px-4 py-2.5 bg-blue-600 hover:bg-blue-700 rounded-lg text-sm font-medium transition-colors"
    >
      <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4" />
      </svg>
      New Chat
    </button>
  </div>

  <!-- Search -->
  <div class="px-4 py-3">
    <input
      type="text"
      placeholder="Search conversations..."
      value={chatStore.searchQuery}
      oninput={(e) => chatStore.setSearchQuery((e.target as HTMLInputElement).value)}
      class="w-full px-3 py-2 bg-gray-800 border border-gray-700 rounded-lg text-sm placeholder-gray-400 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
    />
  </div>

  <!-- Conversations List -->
  <div class="flex-1 overflow-y-auto px-2">
    {#if chatStore.pinnedConversations.length > 0}
      <div class="px-2 py-1.5 text-xs font-semibold text-gray-400 uppercase tracking-wider">
        Pinned
      </div>
      {#each chatStore.pinnedConversations as conv (conv.id)}
        <div
          onclick={() => selectConversation(conv.id)}
          class="w-full text-left px-3 py-2.5 rounded-lg mb-1 flex items-center gap-2 group transition-colors cursor-pointer {chatStore.activeConversationId === conv.id ? 'bg-gray-700' : 'hover:bg-gray-800'}"
          role="button"
          tabindex="0"
          onkeydown={(e) => { if (e.key === 'Enter') selectConversation(conv.id); }}
        >
          <svg class="w-3.5 h-3.5 text-yellow-400 shrink-0" fill="currentColor" viewBox="0 0 24 24">
            <path d="M12 2l2.4 7.4h7.6l-6 4.6 2.3 7-6.3-4.6-6.3 4.6 2.3-7-6-4.6h7.6z" />
          </svg>
          <span class="text-sm truncate flex-1">{conv.title}</span>
          <div class="hidden group-hover:flex items-center gap-1">
            <button onclick={(e) => handlePin(e, conv.id)} class="p-1 hover:text-yellow-400" title="Unpin">
              <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
        </div>
      {/each}
    {/if}

    {#if chatStore.unpinnedConversations.length > 0}
      {#if chatStore.pinnedConversations.length > 0}
        <div class="px-2 py-1.5 text-xs font-semibold text-gray-400 uppercase tracking-wider mt-2">
          Recent
        </div>
      {/if}
      {#each chatStore.unpinnedConversations as conv (conv.id)}
        <div class="relative">
          <div
            onclick={() => selectConversation(conv.id)}
            class="w-full text-left px-3 py-2.5 rounded-lg mb-1 flex items-center gap-2 group transition-colors cursor-pointer {chatStore.activeConversationId === conv.id ? 'bg-gray-700' : 'hover:bg-gray-800'}"
            role="button"
            tabindex="0"
            onkeydown={(e) => { if (e.key === 'Enter') selectConversation(conv.id); }}
          >
            <svg class="w-3.5 h-3.5 text-gray-400 shrink-0" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 10h.01M12 10h.01M16 10h.01M9 16H5a2 2 0 01-2-2V6a2 2 0 012-2h14a2 2 0 012 2v8a2 2 0 01-2 2h-5l-5 5v-5z" />
            </svg>
            <span class="text-sm truncate flex-1">{conv.title}</span>
            <div class="hidden group-hover:flex items-center gap-1">
              <button onclick={(e) => handlePin(e, conv.id)} class="p-1 hover:text-yellow-400" title="Pin">
                <svg class="w-3.5 h-3.5" fill="currentColor" viewBox="0 0 24 24">
                  <path d="M12 2l2.4 7.4h7.6l-6 4.6 2.3 7-6.3-4.6-6.3 4.6 2.3-7-6-4.6h7.6z" />
                </svg>
              </button>
              <button onclick={(e) => toggleExportMenu(e, conv.id)} class="p-1 hover:text-blue-400" title="Export">
                <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 16v1a3 3 0 003 3h10a3 3 0 003-3v-1m-4-4l-4 4m0 0l-4-4m4 4V4" />
                </svg>
              </button>
              <button onclick={(e) => handleDelete(e, conv.id)} class="p-1 hover:text-red-400" title="Delete">
                <svg class="w-3.5 h-3.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 7l-.867 12.142A2 2 0 0116.138 21H7.862a2 2 0 01-1.995-1.858L5 7m5 4v6m4-6v6m1-10V4a1 1 0 00-1-1h-4a1 1 0 00-1 1v3M4 7h16" />
                </svg>
              </button>
            </div>
          </div>

          {#if showExportMenu === conv.id}
            <div class="absolute right-2 top-10 z-10 bg-gray-800 border border-gray-600 rounded-lg shadow-lg py-1 min-w-32">
              <button
                onclick={(e) => handleExport(e, conv, 'md')}
                class="w-full text-left px-4 py-2 text-sm hover:bg-gray-700"
              >
                Export as Markdown
              </button>
              <button
                onclick={(e) => handleExport(e, conv, 'json')}
                class="w-full text-left px-4 py-2 text-sm hover:bg-gray-700"
              >
                Export as JSON
              </button>
            </div>
          {/if}
        </div>
      {/each}
    {/if}

    {#if chatStore.conversations.length === 0}
      <div class="px-4 py-8 text-center text-gray-500 text-sm">
        No conversations yet.<br />Start a new chat!
      </div>
    {/if}
  </div>
</aside>
