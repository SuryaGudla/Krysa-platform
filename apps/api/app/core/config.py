from pydantic_settings import BaseSettings
from typing import List

class Settings(BaseSettings):
    # Use SQLite for local dev, PostgreSQL for production
    database_url: str = "sqlite+aiosqlite:///./krysa_platform.db"
    redis_url: str = "redis://localhost:6379/0"
    secret_key: str = "change-this-to-a-strong-secret-key"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 30
    allowed_origins: List[str] = ["http://localhost:3000", "http://localhost:5173"]
    
    # AI Providers
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"
    
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4-20250514"
    
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.0-flash"
    
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"
    
    openrouter_api_key: str = ""
    openrouter_model: str = "nvidia/nemotron-3-super-120b-a12b:free"
    
    azure_openai_api_key: str = ""
    azure_openai_endpoint: str = ""
    azure_openai_deployment: str = ""
    azure_openai_api_version: str = "2024-02-01"
    
    custom_api_key: str = ""
    custom_api_base_url: str = ""
    custom_api_model: str = ""
    
    # Default provider: openai, anthropic, gemini, ollama, openrouter, azure, custom
    default_provider: str = "openrouter"
    
    # Reranker (OpenRouter)
    reranker_enabled: bool = True
    reranker_model: str = "nvidia/llama-nemotron-rerank-vl-1b-v2:free"
    
    # Memory / Embeddings
    embedding_provider: str = "ollama"  # openai or ollama
    embedding_model: str = "nomic-embed-text"  # or text-embedding-3-small for openai
    qdrant_collection: str = "krysa_memory"
    memory_max_short_term: int = 50  # Max short-term memory entries per user
    memory_summarize_threshold: int = 20  # Auto-summarize after N conversation messages
    
    # Vector Database Provider: qdrant, pgvector, pinecone, chroma
    vector_db_provider: str = "qdrant"
    
    # Qdrant
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""
    
    # PgVector (uses same database_url with pgvector extension)
    pgvector_table_prefix: str = "vec_"
    
    # Pinecone
    pinecone_api_key: str = ""
    pinecone_environment: str = ""
    pinecone_index_name: str = "krysa"
    
    # Chroma
    chroma_host: str = "localhost"
    chroma_port: int = 8000
    chroma_auth_token: str = ""
    
    # OAuth
    google_client_id: str = ""
    google_client_secret: str = ""
    github_client_id: str = ""
    github_client_secret: str = ""
    oauth_redirect_url: str = "http://localhost:5173/auth/callback"
    
    # Storage
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "krysa_minio"
    minio_secret_key: str = "krysa_minio_secret"
    minio_bucket: str = "krysa-uploads"
    
    # Meeting AI Assistant
    meeting_max_duration_minutes: int = 120
    meeting_credits_per_session: float = 1.0
    meeting_free_sessions: int = 3
    deepgram_api_key: str = ""  # For real-time transcription
    assembly_ai_key: str = ""  # Alternative transcription

    class Config:
        env_file = ".env"

settings = Settings()
