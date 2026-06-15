"""
Reranker service using OpenRouter's rerank API.
Uses nvidia/llama-nemotron-rerank-vl-1b-v2:free for reranking search results.
"""

import httpx
from typing import List, Optional

from app.core.config import settings


async def rerank_results(
    query: str,
    documents: List[dict],
    top_n: Optional[int] = None,
) -> List[dict]:
    """
    Rerank search results using OpenRouter's rerank endpoint.

    Args:
        query: The search query.
        documents: List of dicts with at least a 'content' key.
        top_n: Number of top results to return (defaults to len(documents)).

    Returns:
        Reranked list of documents with 'relevance_score' added.
    """
    if not settings.reranker_enabled:
        return documents

    if not settings.openrouter_api_key:
        # No API key, return original order
        return documents

    if not documents:
        return []

    if top_n is None:
        top_n = len(documents)

    # Build document list for rerank API (text-based)
    rerank_docs = []
    for doc in documents:
        rerank_docs.append({"text": doc.get("content", "")})

    payload = {
        "model": settings.reranker_model,
        "query": query,
        "documents": rerank_docs,
        "top_n": top_n,
    }

    headers = {
        "Authorization": f"Bearer {settings.openrouter_api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://krysa.ai",
        "X-OpenRouter-Title": "Krysa AI Platform",
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                "https://openrouter.ai/api/v1/rerank",
                json=payload,
                headers=headers,
            )

            if response.status_code != 200:
                # Fallback to original order on error
                return documents

            data = response.json()
            results = data.get("results", [])

            # Map reranked results back to original documents
            reranked = []
            for result in results:
                idx = result["index"]
                if idx < len(documents):
                    doc = documents[idx].copy()
                    doc["relevance_score"] = result["relevance_score"]
                    # Optionally override the vector score with rerank score
                    doc["rerank_score"] = result["relevance_score"]
                    reranked.append(doc)

            return reranked

    except Exception:
        # On any failure, return original results unchanged
        return documents
