<script lang="ts">
  import { chatStore } from '$lib/stores/chat.svelte';
  import { sendMessage } from '$lib/services/chat';
  import ModelSelector from './ModelSelector.svelte';

  let input = $state('');
  let textareaEl = $state<HTMLTextAreaElement | null>(null);
  let selectedProvider = $state('');
  let selectedModel = $state('');

  function autoResize() {
    if (!textareaEl) return;
    textareaEl.style.height = 'auto';
    textareaEl.style.height = Math.min(textareaEl.scrollHeight, 200) + 'px';
  }

  async function handleSubmit() {
    const content = input.trim();
    if (!content || chatStore.isStreaming) return;

    let conversationId = chatStore.activeConversationId;
    if (!conversationId) {
      const conv = chatStore.createConversation();
      conversationId = conv.id;
    }

    input = '';
    if (textareaEl) textareaEl.style.height = 'auto';
    await sendMessage(conversationId, content, selectedProvider || undefined, selectedModel || undefined);
  }

  function handleKeydown(e: KeyboardEvent) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  }
</script>

<div class="border-t bg-white px-4 py-4">
  <div class="max-w-3xl mx-auto">
    <!-- Model selector row -->
    <div class="flex items-center gap-2 mb-3">
      <ModelSelector bind:selectedProvider bind:selectedModel />
    </div>

    <!-- Input area -->
    <div class="relative flex items-end gap-2 bg-gray-100 rounded-2xl px-4 py-3 border border-gray-200 focus-within:border-blue-400 focus-within:ring-2 focus-within:ring-blue-100 transition-all">
      <textarea
        bind:this={textareaEl}
        bind:value={input}
        oninput={autoResize}
        onkeydown={handleKeydown}
        placeholder="Type your message..."
        rows={1}
        disabled={chatStore.isStreaming}
        class="flex-1 bg-transparent resize-none text-sm text-gray-800 placeholder-gray-400 focus:outline-none max-h-[200px] leading-relaxed"
        aria-label="Message input"
      ></textarea>
      <button
        onclick={handleSubmit}
        disabled={!input.trim() || chatStore.isStreaming}
        class="shrink-0 p-2 rounded-xl bg-blue-600 text-white hover:bg-blue-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
        aria-label="Send message"
      >
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 19V5m0 0l-7 7m7-7l7 7" />
        </svg>
      </button>
    </div>
    <p class="text-xs text-gray-400 text-center mt-2">
      Krysa AI can make mistakes. Verify important information.
    </p>
  </div>
</div>
