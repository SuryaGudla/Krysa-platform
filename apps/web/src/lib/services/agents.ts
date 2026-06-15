import type { Agent, AgentCreate, AgentUpdate, AvailableTool } from '$lib/types/agent';
import { authFetch } from '$lib/api';

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const data = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail));
  }
  return res.json();
}

export async function listAgents(): Promise<Agent[]> {
  const res = await authFetch(`/agents/`);
  return handleResponse<Agent[]>(res);
}

export async function listTemplates(): Promise<Agent[]> {
  const res = await authFetch(`/agents/templates`);
  return handleResponse<Agent[]>(res);
}

export async function getAgent(id: string): Promise<Agent> {
  const res = await authFetch(`/agents/${id}`);
  return handleResponse<Agent>(res);
}

export async function createAgent(data: AgentCreate): Promise<Agent> {
  const res = await authFetch(`/agents/`, {
    method: 'POST',
    body: JSON.stringify(data),
  });
  return handleResponse<Agent>(res);
}

export async function updateAgent(id: string, data: AgentUpdate): Promise<Agent> {
  const res = await authFetch(`/agents/${id}`, {
    method: 'PUT',
    body: JSON.stringify(data),
  });
  return handleResponse<Agent>(res);
}

export async function deleteAgent(id: string): Promise<void> {
  const res = await authFetch(`/agents/${id}`, { method: 'DELETE' });
  if (!res.ok) {
    const data = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(typeof data.detail === 'string' ? data.detail : 'Failed to delete agent');
  }
}

export async function duplicateAgent(id: string): Promise<Agent> {
  const res = await authFetch(`/agents/${id}/duplicate`, { method: 'POST' });
  return handleResponse<Agent>(res);
}

export async function listAvailableTools(): Promise<AvailableTool[]> {
  const res = await authFetch(`/agents/tools`);
  return handleResponse<AvailableTool[]>(res);
}
