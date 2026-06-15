"""Embedding generation for semantic memory using OpenAI or Ollama."""

import httpx
from typing import List

from app.core.config import settings


async def generate_embedding(text: str) -> List[float]:
    """Generate embedding vector for a piece of text."""
    if settings.embedding_provider == "openai" and settings.openai_api_key:
        return await _openai_embedding(text)
    else:
        return await _ollama_embedding(text)


async def generate_embeddings_batch(texts: List[str]) -> List[List[float]]:
    """Generate embeddings for multiple texts."""
    if settings.embedding_provider == "openai" and settings.openai_api_key:
        return await _openai_embeddings_batch(texts)
    else:
        return [await _ollama_embedding(t) for t in texts]


async def _openai_embedding(text: str) -> List[float]:
    """Generate embedding using OpenAI API."""
    url = f"{settings.openai_base_url}/embeddings"
    headers = {
        "Authorization": f"Bearer {settings.openai_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.embedding_model,
        "input": text,
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        return data["data"][0]["embedding"]


async def _openai_embeddings_batch(texts: List[str]) -> List[List[float]]:
    """Generate embeddings for batch using OpenAI API."""
    url = f"{settings.openai_base_url}/embeddings"
    headers = {
        "Authorization": f"Bearer {settings.openai_api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.embedding_model,
        "input": texts,
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        data = response.json()
        return [item["embedding"] for item in sorted(data["data"], key=lambda x: x["index"])]


async def _ollama_embedding(text: str) -> List[float]:
    """Generate embedding using Ollama API."""
    url = f"{settings.ollama_base_url}/api/embed"
    payload = {
        "model": settings.embedding_model,
        "input": text,
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        try:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            # Ollama returns embeddings in "embeddings" field (list of lists)
            embeddings = data.get("embeddings", [])
            if embeddings:
                return embeddings[0]
            return []
        except httpx.ConnectError:
            raise RuntimeError(
                f"Cannot connect to Ollama at {settings.ollama_base_url}. "
                f"Make sure Ollama is running and the model '{settings.embedding_model}' is pulled."
            )
