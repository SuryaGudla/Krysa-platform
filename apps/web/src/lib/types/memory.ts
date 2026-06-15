export interface Memory {
  id: string;
  user_id: string;
  memory_type: string;
  category: string;
  content: string;
  summary: string;
  importance: number;
  access_count: number;
  conversation_id: string | null;
  is_active: boolean;
  metadata_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
}

export interface Preference {
  id: string;
  user_id: string;
  key: string;
  value: string;
  category: string;
  confidence: number;
  source: string;
  created_at: string;
  updated_at: string;
}

export type MemoryType = 'long_term' | 'short_term' | 'preference' | 'semantic' | 'conversation' | 'summary';
