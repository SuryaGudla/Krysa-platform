"""Abstract base class for vector database providers."""

from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from dataclasses import dataclass


@dataclass
class VectorSearchResult:
    """Standardized search result across all providers."""
    id: str
    score: float
    payload: Dict[str, Any]


class VectorDBProvider(ABC):
    """Abstract interface for vector database operations."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Provider identifier."""
        ...

    @abstractmethod
    async def create_collection(self, collection_name: str, vector_size: int) -> bool:
        """Create a new vector collection/index. Returns True if successful."""
        ...

    @abstractmethod
    async def delete_collection(self, collection_name: str) -> bool:
        """Delete a collection and all its vectors."""
        ...

    @abstractmethod
    async def list_collections(self) -> List[str]:
        """List all collection names."""
        ...

    @abstractmethod
    async def upsert_vectors(
        self,
        collection_name: str,
        ids: List[str],
        vectors: List[List[float]],
        payloads: List[Dict[str, Any]],
    ) -> bool:
        """Insert or update vectors with metadata payloads."""
        ...

    @abstractmethod
    async def delete_vectors(
        self,
        collection_name: str,
        ids: Optional[List[str]] = None,
        filter_payload: Optional[Dict[str, Any]] = None,
    ) -> bool:
        """Delete vectors by IDs or by payload filter."""
        ...

    @abstractmethod
    async def search(
        self,
        collection_name: str,
        query_vector: List[float],
        limit: int = 5,
        min_score: float = 0.0,
        filter_payload: Optional[Dict[str, Any]] = None,
    ) -> List[VectorSearchResult]:
        """Search for similar vectors. Returns results sorted by score descending."""
        ...

    @abstractmethod
    async def get_collection_info(self, collection_name: str) -> Optional[Dict[str, Any]]:
        """Get collection metadata (vector count, dimensions, etc.)."""
        ...

    @abstractmethod
    def is_configured(self) -> bool:
        """Check if provider has required configuration."""
        ...
