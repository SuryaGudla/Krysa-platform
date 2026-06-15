import type { MeetingSession, MeetingDocument, TranscriptEntry, Credits, MeetingProject } from '$lib/types/meetings';
import { authFetch } from '$lib/api';

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const data = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail));
  }
  return res.json();
}

// ─── Sessions ─────────────────────────────────────────────────────────────────

export async function listSessions(status?: string): Promise<MeetingSession[]> {
  const qs = status ? `?status=${status}` : '';
  const res = await authFetch(`/meetings/sessions${qs}`);
  return handleResponse<MeetingSession[]>(res);
}

export async function createSession(data: {
  title: string;
  role?: string;
  company?: string;
  session_type?: string;
  ai_mode?: string;
  document_ids?: string[];
  context_notes?: string;
  project_id?: string;
}): Promise<MeetingSession> {
  const res = await authFetch('/meetings/sessions', {
    method: 'POST',
    body: JSON.stringify(data),
  });
  return handleResponse<MeetingSession>(res);
}

export async function getSession(id: string): Promise<MeetingSession> {
  const res = await authFetch(`/meetings/sessions/${id}`);
  return handleResponse<MeetingSession>(res);
}

export async function startSession(id: string): Promise<MeetingSession> {
  const res = await authFetch(`/meetings/sessions/${id}/start`, { method: 'POST' });
  return handleResponse<MeetingSession>(res);
}

export async function endSession(id: string): Promise<MeetingSession> {
  const res = await authFetch(`/meetings/sessions/${id}/end`, { method: 'POST' });
  return handleResponse<MeetingSession>(res);
}

export async function deleteSession(id: string): Promise<void> {
  const res = await authFetch(`/meetings/sessions/${id}`, { method: 'DELETE' });
  if (!res.ok) throw new Error('Failed to delete session');
}

// ─── Transcripts ──────────────────────────────────────────────────────────────

export async function getTranscript(sessionId: string): Promise<TranscriptEntry[]> {
  const res = await authFetch(`/meetings/sessions/${sessionId}/transcript`);
  return handleResponse<TranscriptEntry[]>(res);
}

export async function addTranscript(sessionId: string, data: {
  speaker: string;
  content: string;
  timestamp_ms?: number;
}): Promise<TranscriptEntry> {
  const res = await authFetch(`/meetings/sessions/${sessionId}/transcript`, {
    method: 'POST',
    body: JSON.stringify(data),
  });
  return handleResponse<TranscriptEntry>(res);
}

// ─── AI Assistance ────────────────────────────────────────────────────────────

export async function getAIAssist(sessionId: string, content: string, mode = 'suggest'): Promise<{ suggestion: string }> {
  const res = await authFetch(`/meetings/sessions/${sessionId}/assist`, {
    method: 'POST',
    body: JSON.stringify({ content, mode }),
  });
  return handleResponse(res);
}

/**
 * Stream AI assistance as SSE — tokens arrive as they are generated.
 * Returns the response body as a ReadableStream.
 */
export async function streamAIAssist(
  sessionId: string,
  content: string,
  mode = 'answer',
  signal?: AbortSignal
): Promise<ReadableStream<Uint8Array> | null> {
  const token = localStorage.getItem('access_token');
  const headers: Record<string, string> = { 'Content-Type': 'application/json' };
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(`http://localhost:8001/api/v1/meetings/sessions/${sessionId}/assist-stream`, {
    method: 'POST',
    headers,
    body: JSON.stringify({ content, mode }),
    signal,
  });

  if (!res.ok) {
    const data = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail));
  }

  return res.body;
}

/**
 * Detect if text is a question using backend intelligence.
 */
export async function detectQuestion(text: string): Promise<{ is_question: boolean; confidence: number; category: string }> {
  const res = await authFetch('/meetings/detect-question', {
    method: 'POST',
    body: JSON.stringify({ text }),
  });
  return handleResponse(res);
}

// ─── Documents ────────────────────────────────────────────────────────────────

export interface SessionSummary {
  summary: string;
  topics: string[];
  qa_pairs: Array<{ question: string; answer_given: string; quality: string }>;
  insights: Array<{ type: string; text: string }>;
  next_steps: string[];
  overall_rating: string;
  key_takeaways: string[];
}

export async function getSessionSummary(sessionId: string): Promise<SessionSummary> {
  const res = await authFetch(`/meetings/sessions/${sessionId}/summary`, { method: 'POST' });
  return handleResponse<SessionSummary>(res);
}

// ─── Documents (original) ─────────────────────────────────────────────────────

export async function listMeetingDocs(docType?: string): Promise<MeetingDocument[]> {
  const qs = docType ? `?doc_type=${docType}` : '';
  const res = await authFetch(`/meetings/documents${qs}`);
  return handleResponse<MeetingDocument[]>(res);
}

export async function uploadMeetingDoc(file: File, docType = 'resume'): Promise<MeetingDocument> {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('doc_type', docType);

  const token = localStorage.getItem('access_token');
  const headers: Record<string, string> = {};
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch('http://localhost:8001/api/v1/meetings/documents', {
    method: 'POST',
    headers,
    body: formData,
  });
  return handleResponse<MeetingDocument>(res);
}

export async function deleteMeetingDoc(id: string): Promise<void> {
  const res = await authFetch(`/meetings/documents/${id}`, { method: 'DELETE' });
  if (!res.ok) throw new Error('Failed to delete');
}

// ─── Credits ──────────────────────────────────────────────────────────────────

export async function getCredits(): Promise<Credits> {
  const res = await authFetch('/meetings/credits');
  return handleResponse<Credits>(res);
}

export async function addCredits(amount = 50): Promise<Credits> {
  const res = await authFetch('/meetings/credits/add', { method: 'POST' });
  return handleResponse<Credits>(res);
}

// ─── Projects ─────────────────────────────────────────────────────────────────

export async function listProjects(): Promise<MeetingProject[]> {
  const res = await authFetch('/meetings/projects');
  return handleResponse<MeetingProject[]>(res);
}

export async function createProject(data: { name: string; description?: string; company?: string; role?: string; notes?: string }): Promise<MeetingProject> {
  const formData = new FormData();
  formData.append('name', data.name);
  if (data.description) formData.append('description', data.description);
  if (data.company) formData.append('company', data.company);
  if (data.role) formData.append('role', data.role);
  if (data.notes) formData.append('notes', data.notes);

  const token = localStorage.getItem('access_token');
  const headers: Record<string, string> = {};
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch('http://localhost:8001/api/v1/meetings/projects', {
    method: 'POST', headers, body: formData,
  });
  return handleResponse<MeetingProject>(res);
}

export async function deleteProject(id: string): Promise<void> {
  const res = await authFetch(`/meetings/projects/${id}`, { method: 'DELETE' });
  if (!res.ok) throw new Error('Failed to delete project');
}

export async function uploadProjectDoc(projectId: string, file: File): Promise<MeetingDocument> {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('doc_type', 'project_doc');

  const token = localStorage.getItem('access_token');
  const headers: Record<string, string> = {};
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(`http://localhost:8001/api/v1/meetings/projects/${projectId}/upload`, {
    method: 'POST', headers, body: formData,
  });
  return handleResponse<MeetingDocument>(res);
}
