export interface Agent {
  id: string;
  name: string;
  description: string;
  avatar_url: string;
  persona: string;
  system_prompt: string;
  instructions: string;
  provider: string;
  model: string;
  temperature: number;
  max_tokens: number;
  top_p: number;
  tools: string[];
  capabilities: string[];
  is_template: boolean;
  template_id: string | null;
  owner_id: string;
  is_active: boolean;
  is_public: boolean;
  created_at: string;
  updated_at: string;
}

export interface AgentCreate {
  name: string;
  description?: string;
  avatar_url?: string;
  persona?: string;
  system_prompt?: string;
  instructions?: string;
  provider?: string;
  model?: string;
  temperature?: number;
  max_tokens?: number;
  top_p?: number;
  tools?: string[];
  capabilities?: string[];
  is_template?: boolean;
  template_id?: string;
  is_public?: boolean;
}

export interface AgentUpdate {
  name?: string;
  description?: string;
  avatar_url?: string;
  persona?: string;
  system_prompt?: string;
  instructions?: string;
  provider?: string;
  model?: string;
  temperature?: number;
  max_tokens?: number;
  top_p?: number;
  tools?: string[];
  capabilities?: string[];
  is_template?: boolean;
  is_public?: boolean;
  is_active?: boolean;
}

export interface AvailableTool {
  id: string;
  name: string;
  description: string;
}
