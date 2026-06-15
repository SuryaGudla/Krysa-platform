import type { Message } from '$lib/types/chat';
import { chatStore } from '$lib/stores/chat.svelte';
import { authFetch } from '$lib/api';

const API_BASE = 'http://localhost:8001/api/v1';

function getToken(): string | null {
  if (typeof window === 'undefined') return null;
  return localStorage.getItem('access_token');
}

function authHeaders(): Record<string, string> {
  const token = getToken();
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;
  return headers;
}

export interface ProviderInfo {
  name: string;
  configured: boolean;
  default_model: string | null;
  models: string[];
}

export async function fetchProviders(): Promise<ProviderInfo[]> {
  try {
    const res = await authFetch('/chat/providers');
    if (!res.ok) return [];
    return await res.json();
  } catch {
    return [];
  }
}

export async function sendMessage(
  conversationId: string,
  content: string,
  provider?: string,
  model?: string
): Promise<void> {
  const userMessage: Message = {
    id: crypto.randomUUID(),
    role: 'user',
    content,
    timestamp: new Date().toISOString(),
  };
  chatStore.addMessage(conversationId, userMessage);

  // Create placeholder for assistant response
  const assistantMessageId = crypto.randomUUID();
  const assistantMessage: Message = {
    id: assistantMessageId,
    role: 'assistant',
    content: '',
    timestamp: new Date().toISOString(),
    isStreaming: true,
  };
  chatStore.addMessage(conversationId, assistantMessage);
  chatStore.setIsStreaming(true);

  try {
    const res = await fetch(`${API_BASE}/chat/conversations/${conversationId}/messages`, {
      method: 'POST',
      headers: authHeaders(),
      body: JSON.stringify({
        content,
        provider: provider || undefined,
        model: model || undefined,
        messages: chatStore.activeConversation?.messages
          .filter((m) => !m.isStreaming)
          .map((m) => ({ role: m.role, content: m.content })) ?? [],
      }),
    });

    if (!res.ok) {
      const errorText = await res.text();
      chatStore.updateStreamingMessage(conversationId, assistantMessageId, `Error: ${errorText || res.statusText}`);
      chatStore.finalizeStreamingMessage(conversationId, assistantMessageId);
      chatStore.setIsStreaming(false);
      return;
    }

    // Handle streaming response
    const reader = res.body?.getReader();
    if (!reader) {
      chatStore.updateStreamingMessage(conversationId, assistantMessageId, 'Error: No response body');
      chatStore.finalizeStreamingMessage(conversationId, assistantMessageId);
      chatStore.setIsStreaming(false);
      return;
    }

    const decoder = new TextDecoder();
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      const chunk = decoder.decode(value, { stream: true });
      // Handle SSE format
      const lines = chunk.split('\n');
      for (const line of lines) {
        if (line.startsWith('data: ')) {
          const data = line.slice(6);
          if (data === '[DONE]') break;
          try {
            const parsed = JSON.parse(data);
            if (parsed.content) {
              chatStore.updateStreamingMessage(conversationId, assistantMessageId, parsed.content);
            }
          } catch {
            // If not JSON, treat as plain text chunk
            chatStore.updateStreamingMessage(conversationId, assistantMessageId, data);
          }
        }
      }
    }
  } catch (err) {
    const errorMsg = err instanceof Error ? err.message : 'Unknown error';
    chatStore.updateStreamingMessage(
      conversationId,
      assistantMessageId,
      `Connection error: ${errorMsg}. Is the backend running?`
    );
  } finally {
    chatStore.finalizeStreamingMessage(conversationId, assistantMessageId);
    chatStore.setIsStreaming(false);
  }

  // Auto-generate title from first message
  if (chatStore.activeConversation?.messages.length === 2) {
    const title = content.slice(0, 50) + (content.length > 50 ? '...' : '');
    chatStore.updateTitle(conversationId, title);
  }
}

export async function regenerateResponse(
  conversationId: string,
  messageId: string,
  provider?: string,
  model?: string
): Promise<void> {
  const conversation = chatStore.activeConversation;
  if (!conversation) return;

  const msgIdx = conversation.messages.findIndex((m) => m.id === messageId);
  if (msgIdx === -1 || conversation.messages[msgIdx].role !== 'assistant') return;

  const userMsg = conversation.messages[msgIdx - 1];
  if (!userMsg || userMsg.role !== 'user') return;

  chatStore.removeMessagesAfter(conversationId, messageId);
  await sendMessage(conversationId, userMsg.content, provider, model);
}

export async function editAndResend(
  conversationId: string,
  messageId: string,
  newContent: string,
  provider?: string,
  model?: string
): Promise<void> {
  chatStore.removeMessagesAfter(conversationId, messageId);
  await sendMessage(conversationId, newContent, provider, model);
}
