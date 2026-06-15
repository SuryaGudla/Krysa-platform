"""Memory service — handles all CRUD, semantic search, and summarization."""

import json
import uuid
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any

from sqlalchemy import select, and_, or_, desc, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.modules.memory.models import Memory, UserPreference, MemoryType
from app.modules.memory.embeddings import generate_embedding


class MemoryService:
    """Core memory operations."""

    # ─── CRUD ──────────────────────────────────────────────────────────────────

    @staticmethod
    async def create_memory(
        db: AsyncSession,
        user_id: str,
        content: str,
        memory_type: str = "long_term",
        category: str = "general",
        importance: float = 0.5,
        conversation_id: Optional[str] = None,
        metadata_json: Optional[Dict[str, Any]] = None,
    ) -> Memory:
        """Create a memory entry and optionally store vector embedding."""
        memory = Memory(
            user_id=user_id,
            content=content,
            memory_type=memory_type,
            category=category,
            importance=importance,
            conversation_id=conversation_id,
            metadata_json=metadata_json or {},
        )

        # Set expiry for short-term memories (24 hours default)
        if memory_type == MemoryType.SHORT_TERM:
            memory.expires_at = datetime.utcnow() + timedelta(hours=24)

        # Generate and store vector embedding for semantic search
        if memory_type in (MemoryType.LONG_TERM, MemoryType.SEMANTIC):
            try:
                vector_id = await _store_vector(user_id, memory.id, content)
                memory.vector_id = vector_id
            except Exception:
                pass  # Embedding failures shouldn't block memory creation

        db.add(memory)
        await db.commit()
        await db.refresh(memory)
        return memory

    @staticmethod
    async def get_memory(db: AsyncSession, memory_id: str, user_id: str) -> Optional[Memory]:
        result = await db.execute(
            select(Memory).where(Memory.id == memory_id, Memory.user_id == user_id)
        )
        memory = result.scalar_one_or_none()
        if memory:
            # Track access
            memory.access_count += 1
            memory.last_accessed = datetime.utcnow()
            await db.commit()
        return memory

    @staticmethod
    async def list_memories(
        db: AsyncSession,
        user_id: str,
        memory_type: Optional[str] = None,
        category: Optional[str] = None,
        conversation_id: Optional[str] = None,
        active_only: bool = True,
        limit: int = 50,
        offset: int = 0,
    ) -> List[Memory]:
        query = select(Memory).where(Memory.user_id == user_id)

        if memory_type:
            query = query.where(Memory.memory_type == memory_type)
        if category:
            query = query.where(Memory.category == category)
        if conversation_id:
            query = query.where(Memory.conversation_id == conversation_id)
        if active_only:
            query = query.where(Memory.is_active == True)
            # Exclude expired short-term memories
            query = query.where(
                or_(
                    Memory.expires_at == None,
                    Memory.expires_at > datetime.utcnow(),
                )
            )

        query = query.order_by(desc(Memory.importance), desc(Memory.updated_at))
        query = query.limit(limit).offset(offset)

        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def update_memory(
        db: AsyncSession, memory_id: str, user_id: str, **kwargs
    ) -> Optional[Memory]:
        memory = await db.get(Memory, memory_id)
        if not memory or memory.user_id != user_id:
            return None

        for key, value in kwargs.items():
            if value is not None and hasattr(memory, key):
                setattr(memory, key, value)

        await db.commit()
        await db.refresh(memory)
        return memory

    @staticmethod
    async def delete_memory(db: AsyncSession, memory_id: str, user_id: str) -> bool:
        memory = await db.get(Memory, memory_id)
        if not memory or memory.user_id != user_id:
            return False

        # Remove vector from Qdrant if exists
        if memory.vector_id:
            try:
                await _delete_vector(memory.vector_id)
            except Exception:
                pass

        await db.delete(memory)
        await db.commit()
        return True

    # ─── Semantic Search / Context Retrieval ───────────────────────────────────

    @staticmethod
    async def search_memories(
        db: AsyncSession,
        user_id: str,
        query: str,
        limit: int = 5,
        memory_types: Optional[List[str]] = None,
        min_importance: float = 0.0,
    ) -> List[Memory]:
        """Search memories using vector similarity via Qdrant."""
        try:
            embedding = await generate_embedding(query)
            if not embedding:
                return []

            vector_ids = await _search_vectors(user_id, embedding, limit=limit * 2)
            if not vector_ids:
                return []

            # Fetch matching memories from DB
            q = select(Memory).where(
                Memory.user_id == user_id,
                Memory.vector_id.in_(vector_ids),
                Memory.is_active == True,
                Memory.importance >= min_importance,
            )
            if memory_types:
                q = q.where(Memory.memory_type.in_(memory_types))

            q = q.limit(limit)
            result = await db.execute(q)
            memories = list(result.scalars().all())

            # Update access counts
            for m in memories:
                m.access_count += 1
                m.last_accessed = datetime.utcnow()
            await db.commit()

            return memories
        except Exception:
            # Fallback to keyword search if vector search fails
            return await MemoryService._keyword_search(db, user_id, query, limit, memory_types)

    @staticmethod
    async def _keyword_search(
        db: AsyncSession,
        user_id: str,
        query: str,
        limit: int = 5,
        memory_types: Optional[List[str]] = None,
    ) -> List[Memory]:
        """Fallback keyword search when vector search is unavailable."""
        q = select(Memory).where(
            Memory.user_id == user_id,
            Memory.is_active == True,
            Memory.content.ilike(f"%{query}%"),
        )
        if memory_types:
            q = q.where(Memory.memory_type.in_(memory_types))
        q = q.order_by(desc(Memory.importance)).limit(limit)
        result = await db.execute(q)
        return list(result.scalars().all())

    # ─── Context Retrieval ─────────────────────────────────────────────────────

    @staticmethod
    async def get_context_for_query(
        db: AsyncSession,
        user_id: str,
        query: str,
        limit: int = 5,
        conversation_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Retrieve relevant context for a user query.
        Combines semantic memory search, recent conversation memory, and user preferences.
        """
        # 1. Semantic search across long-term & semantic memories
        relevant_memories = await MemoryService.search_memories(
            db, user_id, query, limit=limit,
            memory_types=[MemoryType.LONG_TERM, MemoryType.SEMANTIC],
        )

        # 2. Recent conversation memory (if conversation_id provided)
        conversation_memories: List[Memory] = []
        if conversation_id:
            conversation_memories = await MemoryService.list_memories(
                db, user_id,
                memory_type=MemoryType.CONVERSATION,
                conversation_id=conversation_id,
                limit=10,
            )

        # 3. User preferences
        preferences = await PreferenceService.list_preferences(db, user_id)

        # 4. Recent summaries
        summaries = await MemoryService.list_memories(
            db, user_id, memory_type=MemoryType.SUMMARY, limit=3
        )

        return {
            "relevant_memories": relevant_memories,
            "conversation_context": conversation_memories,
            "preferences": preferences,
            "summaries": summaries,
        }

    # ─── Conversation Memory ──────────────────────────────────────────────────

    @staticmethod
    async def store_conversation_turn(
        db: AsyncSession,
        user_id: str,
        conversation_id: str,
        role: str,
        content: str,
        importance: float = 0.3,
    ) -> Memory:
        """Store a single conversation turn as memory."""
        return await MemoryService.create_memory(
            db,
            user_id=user_id,
            content=f"[{role}]: {content}",
            memory_type=MemoryType.CONVERSATION,
            category="conversation",
            importance=importance,
            conversation_id=conversation_id,
            metadata_json={"role": role},
        )

    # ─── Memory Summarization ─────────────────────────────────────────────────

    @staticmethod
    async def summarize_conversation(
        db: AsyncSession,
        user_id: str,
        conversation_id: str,
    ) -> Optional[Memory]:
        """Summarize a conversation's messages into a single memory entry."""
        # Get all conversation memories
        memories = await MemoryService.list_memories(
            db, user_id,
            memory_type=MemoryType.CONVERSATION,
            conversation_id=conversation_id,
            limit=100,
        )
        if not memories:
            return None

        # Build conversation text
        conversation_text = "\n".join(m.content for m in memories)

        # Generate summary using LLM
        summary = await _generate_summary(conversation_text)
        if not summary:
            return None

        # Store summary as a new memory
        summary_memory = await MemoryService.create_memory(
            db,
            user_id=user_id,
            content=summary,
            memory_type=MemoryType.SUMMARY,
            category="conversation_summary",
            importance=0.7,
            conversation_id=conversation_id,
            metadata_json={"messages_summarized": len(memories)},
        )

        # Mark original conversation memories as inactive (archived)
        for m in memories:
            m.is_active = False
        await db.commit()

        return summary_memory

    # ─── Cleanup ───────────────────────────────────────────────────────────────

    @staticmethod
    async def cleanup_expired(db: AsyncSession, user_id: str) -> int:
        """Remove expired short-term memories."""
        result = await db.execute(
            select(Memory).where(
                Memory.user_id == user_id,
                Memory.memory_type == MemoryType.SHORT_TERM,
                Memory.expires_at != None,
                Memory.expires_at < datetime.utcnow(),
            )
        )
        expired = list(result.scalars().all())
        for m in expired:
            if m.vector_id:
                try:
                    await _delete_vector(m.vector_id)
                except Exception:
                    pass
            await db.delete(m)
        await db.commit()
        return len(expired)


class PreferenceService:
    """User preference management."""

    @staticmethod
    async def set_preference(
        db: AsyncSession,
        user_id: str,
        key: str,
        value: str,
        category: str = "general",
        source: str = "explicit",
        confidence: float = 0.8,
    ) -> UserPreference:
        """Set or update a user preference."""
        # Check if preference already exists
        result = await db.execute(
            select(UserPreference).where(
                UserPreference.user_id == user_id,
                UserPreference.key == key,
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            existing.value = value
            existing.category = category
            existing.source = source
            existing.confidence = confidence
            await db.commit()
            await db.refresh(existing)
            return existing

        pref = UserPreference(
            user_id=user_id,
            key=key,
            value=value,
            category=category,
            source=source,
            confidence=confidence,
        )
        db.add(pref)
        await db.commit()
        await db.refresh(pref)
        return pref

    @staticmethod
    async def get_preference(db: AsyncSession, user_id: str, key: str) -> Optional[UserPreference]:
        result = await db.execute(
            select(UserPreference).where(
                UserPreference.user_id == user_id,
                UserPreference.key == key,
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def list_preferences(
        db: AsyncSession,
        user_id: str,
        category: Optional[str] = None,
    ) -> List[UserPreference]:
        query = select(UserPreference).where(UserPreference.user_id == user_id)
        if category:
            query = query.where(UserPreference.category == category)
        query = query.order_by(desc(UserPreference.confidence))
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def delete_preference(db: AsyncSession, user_id: str, key: str) -> bool:
        result = await db.execute(
            select(UserPreference).where(
                UserPreference.user_id == user_id,
                UserPreference.key == key,
            )
        )
        pref = result.scalar_one_or_none()
        if not pref:
            return False
        await db.delete(pref)
        await db.commit()
        return True


# ─── Vector Store Helpers (uses pluggable VectorDB provider) ───────────────────


async def _store_vector(user_id: str, memory_id: str, content: str) -> str:
    """Store embedding in the vector database and return the point ID."""
    from app.core.vectordb import get_vector_db

    embedding = await generate_embedding(content)
    if not embedding:
        raise RuntimeError("Failed to generate embedding")

    point_id = str(uuid.uuid4())
    db = get_vector_db()

    # Ensure collection exists
    await db.create_collection(settings.qdrant_collection, len(embedding))

    # Upsert
    await db.upsert_vectors(
        settings.qdrant_collection,
        ids=[point_id],
        vectors=[embedding],
        payloads=[{
            "user_id": user_id,
            "memory_id": memory_id,
            "content_preview": content[:200],
        }],
    )
    return point_id


async def _search_vectors(user_id: str, embedding: List[float], limit: int = 10) -> List[str]:
    """Search for similar vectors, filtered by user_id."""
    from app.core.vectordb import get_vector_db

    db = get_vector_db()
    results = await db.search(
        settings.qdrant_collection,
        query_vector=embedding,
        limit=limit,
        filter_payload={"user_id": user_id},
    )
    return [r.id for r in results]


async def _delete_vector(vector_id: str) -> None:
    """Delete a vector point."""
    from app.core.vectordb import get_vector_db

    db = get_vector_db()
    await db.delete_vectors(settings.qdrant_collection, ids=[vector_id])


# ─── LLM Summary Helper ───────────────────────────────────────────────────────


async def _generate_summary(conversation_text: str) -> Optional[str]:
    """Generate a summary of conversation text using the default LLM."""
    from app.core.llm import get_provider

    try:
        provider = get_provider()
    except ValueError:
        return None

    messages = [
        {
            "role": "system",
            "content": (
                "Summarize the following conversation concisely. "
                "Focus on key decisions, facts learned, and important context. "
                "Keep it under 200 words. Output only the summary."
            ),
        },
        {"role": "user", "content": conversation_text},
    ]

    # Collect full response (non-streaming)
    full_response = ""
    async for chunk in provider.stream(messages):
        if chunk.startswith("data: ") and chunk.strip() != "data: [DONE]":
            data_str = chunk[6:].strip()
            try:
                import json as json_mod
                data = json_mod.loads(data_str)
                if "content" in data:
                    full_response += data["content"]
            except Exception:
                pass

    return full_response.strip() if full_response else None
