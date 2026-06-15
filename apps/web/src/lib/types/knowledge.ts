export interface KnowledgeCollection {
  id: string;
  name: string;
  description: string;
  document_count: number;
  chunk_count: number;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeDocument {
  id: string;
  collection_id: string;
  filename: string;
  source_type: string;
  source_url: string | null;
  file_size: number;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  error_message: string | null;
  chunk_count: number;
  page_count: number;
  created_at: string;
  updated_at: string;
}

export interface SearchResult {
  chunk_id: string;
  content: string;
  score: number;
  document_id: string;
  document_name: string;
  source_type: string;
  source_url: string | null;
  chunk_index: number;
  page_number: number | null;
  section_title: string | null;
}
