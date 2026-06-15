"""ChromaDB vector database provider."""

from typing import List, Optional, Dict, Any
import httpx

from app.core.config import settings
from app.core.vectordb.base import VectorDBProvider, VectorSearchResult


class ChromaProvider(VectorDBProvider):
    """
    ChromaDB provider using the HTTP client API.
    Requires a running Chroma server (docker or standalone).
    """

    name = "chroma"

    def is_configured(self) -> bool:
        return bool(settings.chroma_host)

    @property
    def _url(self) -> str:
        return f"http://{settings.chroma_host}:{settings.chroma_port}/api/v1"

    @property
    def _headers(self) -> Dict[str, str]:
        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if settings.chroma_auth_token:
            headers["Authorization"] = f"Bearer {settings.chroma_auth_token}"
        return headers

    async def create_collection(self, collection_name: str, vector_size: int) -> bool:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                f"{self._url}/collections",
                json={
                    "name": collection_name,
                    "metadata": {"hnsw:space": "cosine", "dimension": vector_size},
                },
                headers=self._headers,
            )
            # 200 = created, 409 = already exists
            return response.status_code in (200, 201, 409)

    async def delete_collection(self, collection_name: str) -> bool:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.delete(
                f"{self._url}/collections/{collection_name}",
                headers=self._headers,
            )
            return response.status_code == 200

    async def list_collections(self) -> List[str]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{self._url}/collections", headers=self._headers)
            if response.status_code != 200:
                return []
            data = response.json()
            return [c["name"] for c in data] if isinstance(data, list) else []

    async def _get_collection_id(self, collection_name: str) -> Optional[str]:
        """Get internal Chroma collection ID."""
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{self._url}/collections/{collection_name}",
                headers=self._headers,
            )
            if response.status_code != 200:
                return None
            return response.json().get("id")

    async def upsert_vectors(
        self,
        collection_name: str,
        ids: List[str],
        vectors: List[List[float]],
        payloads: List[Dict[str, Any]],
    ) -> bool:
        col_id = await self._get_collection_id(collection_name)
        if not col_id:
            return False

        # Convert payloads: Chroma stores metadata as flat string values + documents separately
        documents = [p.get("content", "") for p in payloads]
        metadatas = [{k: str(v) for k, v in p.items() if k != "content" and v is not None} for p in payloads]

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self._url}/collections/{col_id}/upsert",
                json={
                    "ids": ids,
                    "embeddings": vectors,
                    "documents": documents,
                    "metadatas": metadatas,
                },
                headers=self._headers,
            )
            return response.status_code == 200

    async def delete_vectors(
        self,
        collection_name: str,
        ids: Optional[List[str]] = None,
        filter_payload: Optional[Dict[str, Any]] = None,
    ) -> bool:
        col_id = await self._get_collection_id(collection_name)
        if not col_id:
            return False

        body: Dict[str, Any] = {}
        if ids:
            body["ids"] = ids
        elif filter_payload:
            body["where"] = {k: {"$eq": str(v)} for k, v in filter_payload.items()}
        else:
            return False

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self._url}/collections/{col_id}/delete",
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
        col_id = await self._get_collection_id(collection_name)
        if not col_id:
            return []

        body: Dict[str, Any] = {
            "query_embeddings": [query_vector],
            "n_results": limit,
            "include": ["metadatas", "documents", "distances"],
        }
        if filter_payload:
            body["where"] = {k: {"$eq": str(v)} for k, v in filter_payload.items()}

        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                f"{self._url}/collections/{col_id}/query",
                json=body,
                headers=self._headers,
            )
            if response.status_code != 200:
                return []

            data = response.json()
            results = []
            
            ids_list = data.get("ids", [[]])[0]
            distances = data.get("distances", [[]])[0]
            metadatas = data.get("metadatas", [[]])[0]
            documents = data.get("documents", [[]])[0]

            for i, (id_, dist) in enumerate(zip(ids_list, distances)):
                # Chroma returns distances (lower = better), convert to similarity score
                score = 1.0 - dist if dist <= 1.0 else 0.0
                if score < min_score:
                    continue
                payload = metadatas[i] if i < len(metadatas) else {}
                if i < len(documents) and documents[i]:
                    payload["content"] = documents[i]
                results.append(VectorSearchResult(
                    id=id_,
                    score=score,
                    payload=payload,
                ))
            return results

    async def get_collection_info(self, collection_name: str) -> Optional[Dict[str, Any]]:
        col_id = await self._get_collection_id(collection_name)
        if not col_id:
            return None

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{self._url}/collections/{col_id}/count",
                headers=self._headers,
            )
            count = response.json() if response.status_code == 200 else 0

        return {
            "name": collection_name,
            "vectors_count": count,
            "provider": "chroma",
        }
