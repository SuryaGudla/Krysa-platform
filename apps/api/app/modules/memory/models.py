from sqlalchemy import Column, String, Boolean, DateTime, Text, JSON, Float, Integer, ForeignKey, Enum
from app.core.database import Base
from datetime import datetime
import uuid
import enum


class MemoryType(str, enum.Enum):
    LONG_TERM = "long_term"
    SHORT_TERM = "short_term"
    PREFERENCE = "preference"
    SEMANTIC = "semantic"
    CONVERSATION = "conversation"
    SUMMARY = "summary"


class Memory(Base):
    __tablename__ = "memories"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    
    # Memory classification
    memory_type = Column(String, nullable=False, index=True)  # MemoryType value
    category = Column(String, default="general", index=True)  # e.g., "coding", "work", "personal"
    
    # Content
    content = Column(Text, nullable=False)
    summary = Column(Text, default="")  # Summarized version
    metadata_json = Column(JSON, default=dict)  # Additional structured data
    
    # Vector reference
    vector_id = Column(String, nullable=True)  # ID in Qdrant for semantic search
    
    # Importance & relevance
    importance = Column(Float, default=0.5)  # 0-1 scale
    access_count = Column(Integer, default=0)
    last_accessed = Column(DateTime, nullable=True)
    
    # Conversation context
    conversation_id = Column(String, nullable=True, index=True)
    
    # Lifecycle
    is_active = Column(Boolean, default=True)
    expires_at = Column(DateTime, nullable=True)  # For short-term memories
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class UserPreference(Base):
    __tablename__ = "user_preferences"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)
    
    key = Column(String, nullable=False, index=True)  # e.g., "tone", "language", "code_style"
    value = Column(Text, nullable=False)
    category = Column(String, default="general")  # e.g., "communication", "coding", "workflow"
    confidence = Column(Float, default=0.5)  # How confident we are about this preference
    source = Column(String, default="inferred")  # "explicit", "inferred", "observed"
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
