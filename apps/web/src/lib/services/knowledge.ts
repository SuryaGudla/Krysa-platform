import type { KnowledgeCollection, KnowledgeDocument, SearchResult } from '$lib/types/knowledge';
import { authFetch } from '$lib/api';

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const data = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail));
  }
  return res.json();
}

// ─── Collections ──────────────────────────────────────────────────────────────

export async function listCollections(): Promise<KnowledgeCollection[]> {
  const res = await authFetch('/knowledge/collections');
  return handleResponse<KnowledgeCollection[]>(res);
}

export async function createCollection(data: { name: string; description?: string }): Promise<KnowledgeCollection> {
  const res = await authFetch('/knowledge/collections', {
    method: 'POST',
    body: JSON.stringify(data),
  });
  return handleResponse<KnowledgeCollection>(res);
}

export async function deleteCollection(id: string): Promise<void> {
  const res = await authFetch(`/knowledge/collections/${id}`, { method: 'DELETE' });
  if (!res.ok) throw new Error('Failed to delete collection');
}

// ─── Documents ────────────────────────────────────────────────────────────────

export async function listDocuments(collectionId: string): Promise<KnowledgeDocument[]> {
  const res = await authFetch(`/knowledge/collections/${collectionId}/documents`);
  return handleResponse<KnowledgeDocument[]>(res);
}

export async function uploadDocument(collectionId: string, file: File): Promise<KnowledgeDocument> {
  const formData = new FormData();
  formData.append('file', file);

  const token = localStorage.getItem('access_token');
  const headers: Record<string, string> = {};
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(`http://localhost:8001/api/v1/knowledge/collections/${collectionId}/upload`, {
    method: 'POST',
    headers,
    body: formData,
  });
  return handleResponse<KnowledgeDocument>(res);
}

export async function crawlUrl(collectionId: string, url: string, maxPages = 1): Promise<KnowledgeDocument> {
  const res = await authFetch(`/knowledge/collections/${collectionId}/crawl`, {
    method: 'POST',
    body: JSON.stringify({ url, max_pages: maxPages }),
  });
  return handleResponse<KnowledgeDocument>(res);
}

export async function deleteDocument(documentId: string): Promise<void> {
  const res = await authFetch(`/knowledge/documents/${documentId}`, { method: 'DELETE' });
  if (!res.ok) throw new Error('Failed to delete document');
}

// ─── Search ───────────────────────────────────────────────────────────────────

export async function searchCollection(
  collectionId: string,
  query: string,
  options?: { limit?: number; min_score?: number; hybrid?: boolean }
): Promise<{ results: SearchResult[]; total_results: number }> {
  const res = await authFetch(`/knowledge/collections/${collectionId}/search`, {
    method: 'POST',
    body: JSON.stringify({
      query,
      limit: options?.limit ?? 5,
      min_score: options?.min_score ?? 0,
      hybrid: options?.hybrid ?? false,
    }),
  });
  return handleResponse(res);
}
