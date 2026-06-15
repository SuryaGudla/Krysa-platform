import type { Memory, Preference } from '$lib/types/memory';
import { authFetch } from '$lib/api';

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const data = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail));
  }
  return res.json();
}

// ─── Memories ─────────────────────────────────────────────────────────────────

export async function listMemories(params?: {
  memory_type?: string;
  category?: string;
  limit?: number;
}): Promise<Memory[]> {
  const searchParams = new URLSearchParams();
  if (params?.memory_type) searchParams.set('memory_type', params.memory_type);
  if (params?.category) searchParams.set('category', params.category);
  if (params?.limit) searchParams.set('limit', String(params.limit));
  const qs = searchParams.toString();

  const res = await authFetch(`/memory/${qs ? `?${qs}` : ''}`);
  return handleResponse<Memory[]>(res);
}

export async function createMemory(data: {
  content: string;
  memory_type?: string;
  category?: string;
  importance?: number;
}): Promise<Memory> {
  const res = await authFetch(`/memory/`, {
    method: 'POST',
    body: JSON.stringify(data),
  });
  return handleResponse<Memory>(res);
}

export async function updateMemory(id: string, data: {
  content?: string;
  category?: string;
  importance?: number;
  is_active?: boolean;
}): Promise<Memory> {
  const res = await authFetch(`/memory/${id}`, {
    method: 'PUT',
    body: JSON.stringify(data),
  });
  return handleResponse<Memory>(res);
}

export async function deleteMemory(id: string): Promise<void> {
  const res = await authFetch(`/memory/${id}`, { method: 'DELETE' });
  if (!res.ok) throw new Error('Failed to delete memory');
}

export async function searchMemories(query: string, limit = 5): Promise<Memory[]> {
  const res = await authFetch(`/memory/search`, {
    method: 'POST',
    body: JSON.stringify({ query, limit }),
  });
  return handleResponse<Memory[]>(res);
}

export async function summarizeConversation(conversationId: string): Promise<Memory> {
  const res = await authFetch(`/memory/summarize`, {
    method: 'POST',
    body: JSON.stringify({ conversation_id: conversationId }),
  });
  return handleResponse<Memory>(res);
}

// ─── Preferences ──────────────────────────────────────────────────────────────

export async function listPreferences(category?: string): Promise<Preference[]> {
  const qs = category ? `?category=${category}` : '';
  const res = await authFetch(`/memory/preferences${qs}`);
  return handleResponse<Preference[]>(res);
}

export async function setPreference(data: {
  key: string;
  value: string;
  category?: string;
  source?: string;
}): Promise<Preference> {
  const res = await authFetch(`/memory/preferences`, {
    method: 'POST',
    body: JSON.stringify(data),
  });
  return handleResponse<Preference>(res);
}

export async function deletePreference(key: string): Promise<void> {
  const res = await authFetch(`/memory/preferences/${key}`, { method: 'DELETE' });
  if (!res.ok) throw new Error('Failed to delete preference');
}

export async function cleanupExpired(): Promise<{ cleaned: number }> {
  const res = await authFetch(`/memory/cleanup`, { method: 'POST' });
  return handleResponse<{ cleaned: number }>(res);
}
