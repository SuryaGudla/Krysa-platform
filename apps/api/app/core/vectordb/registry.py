"""Vector DB provider registry — select and instantiate the configured provider."""

from typing import List, Dict

from app.core.config import settings
from app.core.vectordb.base import VectorDBProvider
from app.core.vectordb.qdrant import QdrantProvider
from app.core.vectordb.pgvector import PgVectorProvider
from app.core.vectordb.pinecone_provider import PineconeProvider
from app.core.vectordb.chroma import ChromaProvider


ALL_PROVIDERS: List[VectorDBProvider] = [
    QdrantProvider(),
    PgVectorProvider(),
    PineconeProvider(),
    ChromaProvider(),
]

_PROVIDER_MAP: Dict[str, VectorDBProvider] = {p.name: p for p in ALL_PROVIDERS}


def get_vector_db(provider_name: str | None = None) -> VectorDBProvider:
    """Get the configured vector database provider."""
    name = provider_name or settings.vector_db_provider
    provider = _PROVIDER_MAP.get(name)
    if not provider:
        raise ValueError(f"Unknown vector DB provider: {name}. Available: {list(_PROVIDER_MAP.keys())}")
    if not provider.is_configured():
        raise ValueError(f"Vector DB provider '{name}' is not configured. Check environment variables.")
    return provider


def get_available_providers() -> List[Dict[str, any]]:
    """List all providers with their configuration status."""
    return [
        {
            "name": p.name,
            "configured": p.is_configured(),
            "active": p.name == settings.vector_db_provider,
        }
        for p in ALL_PROVIDERS
    ]
