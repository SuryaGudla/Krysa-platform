"""Qdrant vector database provider."""

from typing import List, Optional, Dict, Any
import httpx

from app.core.config import settings
from app.core.vectordb.base import VectorDBProvider, VectorSearchResult


class QdrantProvider(VectorDBProvider):
    name = "qdrant"

    @property
    def _url(self) -> str:
        return settings.qdrant_url

    @property
    def _headers(self) -> Dict[str, str]:
        headers: Dict[str, str] = {"Content-Type": "application/json"}
        if settings.qdrant_api_key:
            headers["api-key"] = settings.qdrant_api_key
        return headers

    def is_configured(self) -> bool:
        return bool(settings.qdrant_url)

    async def create_collection(self, collection_name: str, vector_size: int) -> bool:
        async with httpx.AsyncClient(timeout=10.0) as client:
            check = await client.get(
                f"{self._url}/collections/{collection_name}",
                headers=self._headers,
            )
            if check.status_code == 200:
                return True

            response = await client.put(
                f"{self._url}/collections/{collection_name}",
                json={"vectors": {"size": vector_size, "distance": "Cosine"}},
                headers=self._headers,
            )
            return response.status_code == 200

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
            return [c["name"] for c in data.get("result", {}).get("collections", [])]

    async def upsert_vectors(
        self,
        collection_name: str,
        ids: List[str],
        vectors: List[List[float]],
        payloads: List[Dict[str, Any]],
    ) -> bool:
        points = [
            {"id": id_, "vector": vec, "payload": payload}
            for id_, vec, payload in zip(ids, vectors, payloads)
        ]

        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.put(
                f"{self._url}/collections/{collection_name}/points",
                json={"points": points},
                headers=self._headers,
            )
            return response.status_code == 200

    async def delete_vectors(
        self,
        collection_name: str,
        ids: Optional[List[str]] = None,
        filter_payload: Optional[Dict[str, Any]] = None,
    ) -> bool:
        body: Dict[str, Any] = {}
        if ids:
            body["points"] = ids
        elif filter_payload:
            # Convert simple key-value filter to Qdrant format
            must = [{"key": k, "match": {"value": v}} for k, v in filter_payload.items()]
            body["filter"] = {"must": must}
        else:
            return False

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self._url}/collections/{collection_name}/points/delete",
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
        search_body: Dict[str, Any] = {
            "vector": query_vector,
            "limit": limit,
            "with_payload": True,
        }
        if min_score > 0:
            search_body["score_threshold"] = min_score
        if filter_payload:
            must = [{"key": k, "match": {"value": v}} for k, v in filter_payload.items()]
            search_body["filter"] = {"must": must}

        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                f"{self._url}/collections/{collection_name}/points/search",
                json=search_body,
                headers=self._headers,
            )
            if response.status_code != 200:
                return []

            data = response.json()
            results = []
            for hit in data.get("result", []):
                results.append(VectorSearchResult(
                    id=str(hit["id"]),
                    score=hit["score"],
                    payload=hit.get("payload", {}),
                ))
            return results

    async def get_collection_info(self, collection_name: str) -> Optional[Dict[str, Any]]:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                f"{self._url}/collections/{collection_name}",
                headers=self._headers,
            )
            if response.status_code != 200:
                return None
            data = response.json().get("result", {})
            return {
                "name": collection_name,
                "vectors_count": data.get("vectors_count", 0),
                "points_count": data.get("points_count", 0),
                "status": data.get("status", "unknown"),
            }
