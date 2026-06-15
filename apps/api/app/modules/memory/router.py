from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.auth.router import get_current_user
from app.modules.memory.models import Memory, UserPreference
from app.modules.memory.schemas import (
    MemoryCreate, MemoryUpdate, MemoryResponse,
    PreferenceCreate, PreferenceUpdate, PreferenceResponse,
    ContextQuery, ContextResult, SummarizeRequest,
)
from app.modules.memory.service import MemoryService, PreferenceService

router = APIRouter()


def memory_to_response(m: Memory) -> MemoryResponse:
    return MemoryResponse(
        id=m.id,
        user_id=m.user_id,
        memory_type=m.memory_type,
        category=m.category or "general",
        content=m.content,
        summary=m.summary or "",
        importance=m.importance or 0.5,
        access_count=m.access_count or 0,
        conversation_id=m.conversation_id,
        is_active=m.is_active,
        metadata_json=m.metadata_json or {},
        created_at=m.created_at.isoformat() if m.created_at else "",
        updated_at=m.updated_at.isoformat() if m.updated_at else "",
    )


def pref_to_response(p: UserPreference) -> PreferenceResponse:
    return PreferenceResponse(
        id=p.id,
        user_id=p.user_id,
        key=p.key,
        value=p.value,
        category=p.category or "general",
        confidence=p.confidence or 0.5,
        source=p.source or "explicit",
        created_at=p.created_at.isoformat() if p.created_at else "",
        updated_at=p.updated_at.isoformat() if p.updated_at else "",
    )


# ─── Memory CRUD ──────────────────────────────────────────────────────────────

@router.get("/", response_model=List[MemoryResponse])
async def list_memories(
    memory_type: Optional[str] = Query(None, description="Filter by type"),
    category: Optional[str] = Query(None, description="Filter by category"),
    conversation_id: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """List user's memories with optional filters."""
    memories = await MemoryService.list_memories(
        db, user_id=current_user.id,
        memory_type=memory_type,
        category=category,
        conversation_id=conversation_id,
        limit=limit,
        offset=offset,
    )
    return [memory_to_response(m) for m in memories]


@router.post("/", response_model=MemoryResponse, status_code=201)
async def create_memory(
    data: MemoryCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Create a new memory entry."""
    memory = await MemoryService.create_memory(
        db,
        user_id=current_user.id,
        content=data.content,
        memory_type=data.memory_type,
        category=data.category,
        importance=data.importance,
        conversation_id=data.conversation_id,
        metadata_json=data.metadata_json,
    )
    return memory_to_response(memory)


@router.get("/{memory_id}", response_model=MemoryResponse)
async def get_memory(
    memory_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Get a specific memory."""
    memory = await MemoryService.get_memory(db, memory_id, current_user.id)
    if not memory:
        raise HTTPException(status_code=404, detail="Memory not found")
    return memory_to_response(memory)


@router.put("/{memory_id}", response_model=MemoryResponse)
async def update_memory(
    memory_id: str,
    data: MemoryUpdate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Update a memory."""
    update_data = data.model_dump(exclude_unset=True)
    memory = await MemoryService.update_memory(db, memory_id, current_user.id, **update_data)
    if not memory:
        raise HTTPException(status_code=404, detail="Memory not found")
    return memory_to_response(memory)


@router.delete("/{memory_id}")
async def delete_memory(
    memory_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Delete a memory."""
    success = await MemoryService.delete_memory(db, memory_id, current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"deleted": True, "id": memory_id}


# ─── Semantic Search & Context Retrieval ───────────────────────────────────────

@router.post("/search", response_model=List[MemoryResponse])
async def search_memories(
    data: ContextQuery,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Search memories using semantic similarity."""
    memories = await MemoryService.search_memories(
        db,
        user_id=current_user.id,
        query=data.query,
        limit=data.limit,
        memory_types=data.memory_types,
        min_importance=data.min_importance,
    )
    return [memory_to_response(m) for m in memories]


@router.post("/context", response_model=ContextResult)
async def get_context(
    data: ContextQuery,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Retrieve full context for a query (memories + preferences + summaries)."""
    ctx = await MemoryService.get_context_for_query(
        db,
        user_id=current_user.id,
        query=data.query,
        limit=data.limit,
        conversation_id=data.conversation_id,
    )
    return ContextResult(
        memories=[memory_to_response(m) for m in ctx["relevant_memories"]],
        preferences=[pref_to_response(p) for p in ctx["preferences"]],
        summary=ctx["summaries"][0].content if ctx["summaries"] else None,
    )


# ─── Conversation Memory ──────────────────────────────────────────────────────

@router.post("/conversation/{conversation_id}", response_model=MemoryResponse)
async def store_conversation_turn(
    conversation_id: str,
    role: str = Query(..., description="user or assistant"),
    content: str = Query(..., description="Message content"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Store a conversation turn as memory."""
    memory = await MemoryService.store_conversation_turn(
        db,
        user_id=current_user.id,
        conversation_id=conversation_id,
        role=role,
        content=content,
    )
    return memory_to_response(memory)


# ─── Summarization ────────────────────────────────────────────────────────────

@router.post("/summarize", response_model=MemoryResponse)
async def summarize_conversation(
    data: SummarizeRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Summarize a conversation's memory into a single entry."""
    summary = await MemoryService.summarize_conversation(
        db, user_id=current_user.id, conversation_id=data.conversation_id
    )
    if not summary:
        raise HTTPException(status_code=400, detail="No conversation messages to summarize")
    return memory_to_response(summary)


# ─── User Preferences ─────────────────────────────────────────────────────────

@router.get("/preferences", response_model=List[PreferenceResponse])
async def list_preferences(
    category: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """List all user preferences."""
    prefs = await PreferenceService.list_preferences(db, current_user.id, category=category)
    return [pref_to_response(p) for p in prefs]


@router.post("/preferences", response_model=PreferenceResponse, status_code=201)
async def set_preference(
    data: PreferenceCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Set or update a user preference."""
    pref = await PreferenceService.set_preference(
        db,
        user_id=current_user.id,
        key=data.key,
        value=data.value,
        category=data.category,
        source=data.source,
    )
    return pref_to_response(pref)


@router.delete("/preferences/{key}")
async def delete_preference(
    key: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Delete a user preference."""
    success = await PreferenceService.delete_preference(db, current_user.id, key)
    if not success:
        raise HTTPException(status_code=404, detail="Preference not found")
    return {"deleted": True, "key": key}


# ─── Cleanup ──────────────────────────────────────────────────────────────────

@router.post("/cleanup")
async def cleanup_expired(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Remove expired short-term memories."""
    count = await MemoryService.cleanup_expired(db, current_user.id)
    return {"cleaned": count}
