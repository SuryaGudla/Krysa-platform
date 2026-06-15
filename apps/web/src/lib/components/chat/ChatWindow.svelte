<script lang="ts">
  import { chatStore } from '$lib/stores/chat.svelte';
  import ChatMessage from './ChatMessage.svelte';
  import ChatInput from './ChatInput.svelte';
  import { tick } from 'svelte';

  let messagesContainer = $state<HTMLDivElement | null>(null);

  // Auto-scroll to bottom when new messages arrive
  $effect(() => {
    const messages = chatStore.activeConversation?.messages;
    if (messages && messagesContainer) {
      tick().then(() => {
        if (messagesContainer) {
          messagesContainer.scrollTop = messagesContainer.scrollHeight;
        }
      });
    }
  });
</script>

<div class="flex flex-col h-full bg-white">
  {#if chatStore.activeConversation}
    <!-- Messages -->
    <div bind:this={messagesContainer} class="flex-1 overflow-y-auto">
      {#if chatStore.activeConversation.messages.length === 0}
        <div class="flex items-center justify-center h-full">
          <div class="text-center max-w-md px-4">
            <div class="w-16 h-16 mx-auto mb-6 rounded-2xl bg-gradient-to-br from-purple-500 to-pink-500 flex items-center justify-center text-white text-2xl font-bold shadow-lg">
              K
            </div>
            <h2 class="text-2xl font-bold text-gray-900 mb-2">How can I help you?</h2>
            <p class="text-gray-500 text-sm">Ask me anything about your meetings, notes, or any topic. I'm here to assist.</p>
          </div>
        </div>
      {:else}
        {#each chatStore.activeConversation.messages as message (message.id)}
          <ChatMessage {message} conversationId={chatStore.activeConversation.id} />
        {/each}
      {/if}
    </div>

    <!-- Input -->
    <ChatInput />
  {:else}
    <!-- No conversation selected -->
    <div class="flex items-center justify-center h-full">
      <div class="text-center max-w-md px-4">
        <div class="w-16 h-16 mx-auto mb-6 rounded-2xl bg-gradient-to-br from-purple-500 to-pink-500 flex items-center justify-center text-white text-2xl font-bold shadow-lg">
          K
        </div>
        <h2 class="text-2xl font-bold text-gray-900 mb-2">Welcome to Krysa AI</h2>
        <p class="text-gray-500 text-sm mb-6">Start a new conversation or select one from the sidebar.</p>
        <button
          onclick={() => chatStore.createConversation()}
          class="px-6 py-2.5 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors text-sm font-medium"
        >
          Start New Chat
        </button>
      </div>
    </div>
  {/if}
</div>
