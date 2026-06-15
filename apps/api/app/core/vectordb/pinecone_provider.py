"""Pinecone vector database provider."""

from typing import List, Optional, Dict, Any
import httpx

from app.core.config import settings
from app.core.vectordb.base import VectorDBProvider, VectorSearchResult


class PineconeProvider(VectorDBProvider):
    """
    Pinecone serverless/pod-based vector database.
    Uses the Pinecone REST API directly (no SDK dependency).
    
    Note: Pinecone uses namespaces within an index rather than separate collections.
    Each "collection" maps to a namespace within the configured index.
    """

    name = "pinecone"

    def is_configured(self) -> bool:
        return bool(settings.pinecone_api_key and settings.pinecone_environment)

    @property
    def _headers(self) -> Dict[str, str]:
        return {
            "Api-Key": settings.pinecone_api_key,
            "Content-Type": "application/json",
        }

    @property
    def _host(self) -> str:
        # Pinecone serverless URL format
        return f"https://{settings.pinecone_index_name}-{settings.pinecone_environment}.svc.pinecone.io"

    async def create_collection(self, collection_name: str, vector_size: int) -> bool:
        # Pinecone uses namespaces, no explicit creation needed
        # The namespace is created on first upsert
        return True

    async def delete_collection(self, collection_name: str) -> bool:
        """Delete all vectors in a namespace."""
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self._host}/vectors/delete",
                json={"deleteAll": True, "namespace": collection_name},
                headers=self._headers,
            )
            return response.status_code == 200

    async def list_collections(self) -> List[str]:
        """List namespaces in the index."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{self._host}/describe_index_stats",
                headers=self._headers,
            )
            if response.status_code != 200:
                return []
            data = response.json()
            namespaces = data.get("namespaces", {})
            return list(namespaces.keys())

    async def upsert_vectors(
        self,
        collection_name: str,
        ids: List[str],
        vectors: List[List[float]],
        payloads: List[Dict[str, Any]],
    ) -> bool:
        # Pinecone batch size limit is 100
        batch_size = 100
        async with httpx.AsyncClient(timeout=60.0) as client:
            for i in range(0, len(ids), batch_size):
                batch_vectors = [
                    {
                        "id": id_,
                        "values": vec,
                        "metadata": payload,
                    }
                    for id_, vec, payload in zip(
                        ids[i:i+batch_size],
                        vectors[i:i+batch_size],
                        payloads[i:i+batch_size],
                    )
                ]
                response = await client.post(
                    f"{self._host}/vectors/upsert",
                    json={"vectors": batch_vectors, "namespace": collection_name},
                    headers=self._headers,
                )
                if response.status_code != 200:
                    return False
        return True

    async def delete_vectors(
        self,
        collection_name: str,
        ids: Optional[List[str]] = None,
        filter_payload: Optional[Dict[str, Any]] = None,
    ) -> bool:
        body: Dict[str, Any] = {"namespace": collection_name}
        if ids:
            body["ids"] = ids
        elif filter_payload:
            body["filter"] = filter_payload
        else:
            return False

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self._host}/vectors/delete",
                json=body,
                headers=self._headers,
            )
            return response.status_code == 200

    async def search(
        self,
        collection_name: str,
        query_vector: List[float],
        limit: int = 5,
        min_score: float = 0.0,
        filter_payload: Optional[Dict[str, Any]] = None,
    ) -> List[VectorSearchResult]:
        body: Dict[str, Any] = {
            "vector": query_vector,
            "topK": limit,
            "namespace": collection_name,
            "includeMetadata": True,
        }
        if filter_payload:
            body["filter"] = filter_payload

        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                f"{self._host}/query",
                json=body,
                headers=self._headers,
            )
            if response.status_code != 200:
                return []

            data = response.json()
            results = []
            for match in data.get("matches", []):
                score = match.get("score", 0)
                if score < min_score:
                    continue
                results.append(VectorSearchResult(
                    id=match["id"],
                    score=score,
                    payload=match.get("metadata", {}),
                ))
            return results

    async def get_collection_info(self, collection_name: str) -> Optional[Dict[str, Any]]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{self._host}/describe_index_stats",
                headers=self._headers,
            )
            if response.status_code != 200:
                return None
            data = response.json()
            ns = data.get("namespaces", {}).get(collection_name, {})
            return {
                "name": collection_name,
                "vectors_count": ns.get("vectorCount", 0),
                "provider": "pinecone",
            }
