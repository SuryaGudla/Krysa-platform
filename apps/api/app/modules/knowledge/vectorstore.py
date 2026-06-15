"""
Vector store operations for Knowledge Base.
Uses the pluggable VectorDB provider system (Qdrant, PgVector, Pinecone, Chroma).
"""

import uuid
from typing import List, Optional, Dict, Any

from app.core.vectordb import get_vector_db, VectorSearchResult
from app.modules.memory.embeddings import generate_embedding, generate_embeddings_batch


async def create_collection(collection_name: str, vector_size: int = 768) -> bool:
    """Create a vector collection using the configured provider."""
    db = get_vector_db()
    return await db.create_collection(collection_name, vector_size)


async def delete_collection(collection_name: str) -> bool:
    """Delete a vector collection."""
    db = get_vector_db()
    return await db.delete_collection(collection_name)


async def store_chunks(
    collection_name: str,
    chunks: List[Dict[str, Any]],
    batch_size: int = 50,
) -> List[str]:
    """
    Generate embeddings and store chunks in the vector database.
    Returns list of vector IDs.
    """
    db = get_vector_db()
    vector_ids: List[str] = []

    for i in range(0, len(chunks), batch_size):
        batch = chunks[i : i + batch_size]
        texts = [c["content"] for c in batch]

        # Generate embeddings
        embeddings = await generate_embeddings_batch(texts)
        if not embeddings or not embeddings[0]:
            continue

        # Ensure collection exists with correct dimension
        if i == 0:
            await db.create_collection(collection_name, len(embeddings[0]))

        # Build data for upsert
        ids = []
        payloads = []
        for chunk in batch:
            point_id = str(uuid.uuid4())
            vector_ids.append(point_id)
            ids.append(point_id)
            payloads.append({
                "content": chunk["content"],
                "document_id": chunk["document_id"],
                "chunk_index": chunk["chunk_index"],
                "document_name": chunk.get("document_name", ""),
                "source_type": chunk.get("source_type", ""),
                "source_url": chunk.get("source_url"),
                "page_number": chunk.get("page_number"),
                "section_title": chunk.get("section_title"),
            })

        await db.upsert_vectors(collection_name, ids, embeddings, payloads)

    return vector_ids


async def delete_document_vectors(collection_name: str, document_id: str) -> None:
    """Delete all vectors for a specific document."""
    db = get_vector_db()
    await db.delete_vectors(collection_name, filter_payload={"document_id": document_id})


async def vector_search(
    collection_name: str,
    query: str,
    limit: int = 5,
    min_score: float = 0.0,
    filter_payload: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """Perform semantic vector search."""
    embedding = await generate_embedding(query)
    if not embedding:
        return []

    db = get_vector_db()
    results = await db.search(
        collection_name,
        query_vector=embedding,
        limit=limit,
        min_score=min_score,
        filter_payload=filter_payload,
    )

    return [
        {
            "id": r.id,
            "score": r.score,
            "content": r.payload.get("content", ""),
            "document_id": r.payload.get("document_id", ""),
            "document_name": r.payload.get("document_name", ""),
            "source_type": r.payload.get("source_type", ""),
            "source_url": r.payload.get("source_url"),
            "chunk_index": r.payload.get("chunk_index", 0),
            "page_number": r.payload.get("page_number"),
            "section_title": r.payload.get("section_title"),
        }
        for r in results
    ]


async def keyword_search(
    collection_name: str,
    query: str,
    limit: int = 5,
) -> List[Dict[str, Any]]:
    """
    Keyword-based search. Implementation depends on provider capabilities.
    Falls back to vector search with lower weight for providers without keyword support.
    """
    # For providers that support payload text search (Qdrant, Chroma),
    # we do a simple content-based filter. For others, skip.
    from app.core.config import settings
    
    if settings.vector_db_provider == "qdrant":
        import httpx
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(
                f"{settings.qdrant_url}/collections/{collection_name}/points/scroll",
                json={
                    "filter": {"must": [{"key": "content", "match": {"text": query}}]},
                    "limit": limit,
                    "with_payload": True,
                },
            )
            if response.status_code != 200:
                return []
            data = response.json()
            results = []
            for point in data.get("result", {}).get("points", []):
                payload = point.get("payload", {})
                results.append({
                    "id": str(point["id"]),
                    "score": 0.5,
                    "content": payload.get("content", ""),
                    "document_id": payload.get("document_id", ""),
                    "document_name": payload.get("document_name", ""),
                    "source_type": payload.get("source_type", ""),
                    "source_url": payload.get("source_url"),
                    "chunk_index": payload.get("chunk_index", 0),
                    "page_number": payload.get("page_number"),
                    "section_title": payload.get("section_title"),
                })
            return results
    else:
        # Other providers: skip keyword search component
        return []


async def hybrid_search(
    collection_name: str,
    query: str,
    limit: int = 5,
    min_score: float = 0.0,
    vector_weight: float = 0.7,
    keyword_weight: float = 0.3,
) -> List[Dict[str, Any]]:
    """Hybrid search combining vector similarity and keyword matching."""
    vector_results = await vector_search(collection_name, query, limit=limit * 2, min_score=min_score)
    keyword_results = await keyword_search(collection_name, query, limit=limit * 2)

    # Merge by ID with weighted scores
    merged: Dict[str, Dict[str, Any]] = {}

    for r in vector_results:
        merged[r["id"]] = {**r, "final_score": r["score"] * vector_weight}

    for r in keyword_results:
        if r["id"] in merged:
            merged[r["id"]]["final_score"] += r["score"] * keyword_weight
        else:
            merged[r["id"]] = {**r, "final_score": r["score"] * keyword_weight}

    sorted_results = sorted(merged.values(), key=lambda x: x["final_score"], reverse=True)
    for r in sorted_results:
        r["score"] = r.pop("final_score")

    return sorted_results[:limit]
