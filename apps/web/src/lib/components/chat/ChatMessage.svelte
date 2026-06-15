<script lang="ts">
  import type { Message } from '$lib/types/chat';
  import { renderMarkdown } from '$lib/utils/markdown';
  import { chatStore } from '$lib/stores/chat.svelte';
  import { regenerateResponse, editAndResend } from '$lib/services/chat';

  const { message, conversationId }: { message: Message; conversationId: string } = $props();

  let isEditing = $state(false);
  let editContent = $state('');
  let copied = $state(false);

  function startEdit() {
    editContent = message.content;
    isEditing = true;
  }

  function cancelEdit() {
    isEditing = false;
    editContent = '';
  }

  async function submitEdit() {
    if (!editContent.trim()) return;
    isEditing = false;
    await editAndResend(conversationId, message.id, editContent);
  }

  function handleEditKeydown(e: KeyboardEvent) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      submitEdit();
    }
    if (e.key === 'Escape') {
      cancelEdit();
    }
  }

  async function copyMessage() {
    await navigator.clipboard.writeText(message.content);
    copied = true;
    setTimeout(() => (copied = false), 2000);
  }

  async function handleRegenerate() {
    await regenerateResponse(conversationId, message.id);
  }

  function handleCodeCopy(e: MouseEvent) {
    const target = e.target as HTMLElement;
    if (target.classList.contains('copy-code-btn')) {
      const code = decodeURIComponent(target.dataset.code || '');
      navigator.clipboard.writeText(code);
      target.textContent = 'Copied!';
      setTimeout(() => (target.textContent = 'Copy'), 2000);
    }
  }

  const renderedContent = $derived(renderMarkdown(message.content));
  const isUser = $derived(message.role === 'user');
</script>

<div class="group py-4 px-4 {isUser ? '' : 'bg-gray-50'}" role="article" aria-label="{message.role} message">
  <div class="max-w-3xl mx-auto flex gap-4">
    <!-- Avatar -->
    <div class="shrink-0 mt-1">
      {#if isUser}
        <div class="w-8 h-8 rounded-full bg-blue-600 flex items-center justify-center text-white text-sm font-medium">
          U
        </div>
      {:else}
        <div class="w-8 h-8 rounded-full bg-gradient-to-br from-purple-500 to-pink-500 flex items-center justify-center text-white text-sm font-bold">
          K
        </div>
      {/if}
    </div>

    <!-- Content -->
    <div class="flex-1 min-w-0">
      <div class="flex items-center gap-2 mb-1">
        <span class="text-sm font-semibold text-gray-900">
          {isUser ? 'You' : 'Krysa AI'}
        </span>
        {#if message.edited}
          <span class="text-xs text-gray-400">(edited)</span>
        {/if}
        {#if message.isStreaming}
          <span class="inline-flex items-center gap-1 text-xs text-blue-500">
            <span class="w-1.5 h-1.5 bg-blue-500 rounded-full animate-pulse"></span>
            Thinking...
          </span>
        {/if}
      </div>

      {#if isEditing}
        <div class="mt-2">
          <textarea
            bind:value={editContent}
            onkeydown={handleEditKeydown}
            class="w-full p-3 border border-gray-300 rounded-lg text-sm resize-none focus:outline-none focus:ring-2 focus:ring-blue-500"
            rows={3}
          ></textarea>
          <div class="flex gap-2 mt-2">
            <button
              onclick={submitEdit}
              class="px-3 py-1.5 bg-blue-600 text-white text-sm rounded-lg hover:bg-blue-700 transition-colors"
            >
              Save & Submit
            </button>
            <button
              onclick={cancelEdit}
              class="px-3 py-1.5 bg-gray-200 text-gray-700 text-sm rounded-lg hover:bg-gray-300 transition-colors"
            >
              Cancel
            </button>
          </div>
        </div>
      {:else}
        <!-- eslint-disable-next-line svelte/no-at-html-tags -->
        <div
          class="prose prose-sm max-w-none text-gray-800 leading-relaxed"
          onclick={handleCodeCopy}
          role="presentation"
        >
          {@html renderedContent}
        </div>
      {/if}

      <!-- Actions -->
      {#if !message.isStreaming && !isEditing}
        <div class="flex items-center gap-1 mt-2 opacity-0 group-hover:opacity-100 transition-opacity">
          <button
            onclick={copyMessage}
            class="p-1.5 text-gray-400 hover:text-gray-600 rounded hover:bg-gray-200 transition-colors"
            title="Copy message"
          >
            {#if copied}
              <svg class="w-4 h-4 text-green-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7" />
              </svg>
            {:else}
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M8 16H6a2 2 0 01-2-2V6a2 2 0 012-2h8a2 2 0 012 2v2m-6 12h8a2 2 0 002-2v-8a2 2 0 00-2-2h-8a2 2 0 00-2 2v8a2 2 0 002 2z" />
              </svg>
            {/if}
          </button>

          {#if isUser}
            <button
              onclick={startEdit}
              class="p-1.5 text-gray-400 hover:text-gray-600 rounded hover:bg-gray-200 transition-colors"
              title="Edit message"
            >
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
              </svg>
            </button>
          {:else}
            <button
              onclick={handleRegenerate}
              class="p-1.5 text-gray-400 hover:text-gray-600 rounded hover:bg-gray-200 transition-colors"
              title="Regenerate response"
              disabled={chatStore.isStreaming}
            >
              <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
              </svg>
            </button>
          {/if}
        </div>
      {/if}
    </div>
  </div>
</div>
