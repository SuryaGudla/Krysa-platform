import json
from typing import List, Optional
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.core.llm import get_provider, get_available_providers, PROVIDER_MODELS

router = APIRouter()


class ChatMessage(BaseModel):
    role: str
    content: str


class SendMessageRequest(BaseModel):
    content: str
    messages: Optional[List[ChatMessage]] = None
    provider: Optional[str] = None
    model: Optional[str] = None


@router.get("/providers")
async def list_providers():
    """List all available AI providers and their configuration status."""
    return get_available_providers()


@router.get("/providers/{provider_name}/models")
async def list_provider_models(provider_name: str):
    """List available models for a specific provider."""
    models = PROVIDER_MODELS.get(provider_name)
    if models is None:
        raise HTTPException(status_code=404, detail=f"Unknown provider: {provider_name}")
    return {"provider": provider_name, "models": models}


@router.get("/conversations")
async def list_conversations():
    """List all conversations (placeholder - would normally use DB)."""
    return []


@router.post("/conversations")
async def create_conversation():
    """Create a new conversation."""
    return {"id": "new", "title": "New Chat"}


@router.post("/conversations/{conversation_id}/messages")
async def send_message(conversation_id: str, request: Request):
    """Send a message and stream AI response."""
    body = await request.json()
    content = body.get("content", "")
    history = body.get("messages", [])
    provider_name = body.get("provider", None)
    model = body.get("model", None)

    # Resolve provider
    try:
        provider = get_provider(provider_name)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Build message list for the LLM
    messages = [
        {
            "role": "system",
            "content": "You are Krysa AI, a helpful assistant. Respond in markdown when appropriate. Be concise and helpful.",
        }
    ]
    for msg in history:
        messages.append({"role": msg["role"], "content": msg["content"]})
    messages.append({"role": "user", "content": content})

    # Stream response from the selected provider
    generator = provider.stream(messages, model=model)

    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/conversations/{conversation_id}/messages")
async def get_messages(conversation_id: str):
    """Get messages for a conversation (placeholder)."""
    return []
