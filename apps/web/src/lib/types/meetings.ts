export interface MeetingSession {
  id: string;
  title: string;
  role: string;
  company: string;
  session_type: string;
  status: 'draft' | 'active' | 'completed' | 'cancelled';
  credits_used: number;
  started_at: string | null;
  ended_at: string | null;
  duration_seconds: number;
  ai_mode: string;
  provider: string;
  model: string;
  document_ids: string[];
  context_notes: string;
  project_id: string | null;
  created_at: string;
  updated_at: string;
}

export interface MeetingDocument {
  id: string;
  filename: string;
  doc_type: string;
  file_size: number;
  created_at: string;
  updated_at: string;
}

export interface TranscriptEntry {
  id: string;
  speaker: string;
  content: string;
  timestamp_ms: number;
  ai_suggestion: string | null;
  created_at: string;
}

export interface Credits {
  total_credits: number;
  used_credits: number;
  available_credits: number;
  free_sessions_remaining: number;
  referral_code: string | null;
}

export interface MeetingProject {
  id: string;
  name: string;
  description: string;
  company: string;
  role: string;
  document_ids: string[];
  session_ids: string[];
  session_count: number;
  notes: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}
