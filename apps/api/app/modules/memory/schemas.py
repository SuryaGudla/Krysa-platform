from pydantic import BaseModel, field_validator
from typing import Optional, List, Dict, Any


class MemoryCreate(BaseModel):
    content: str
    memory_type: str = "long_term"  # long_term, short_term, preference, semantic, conversation, summary
    category: str = "general"
    importance: float = 0.5
    conversation_id: Optional[str] = None
    metadata_json: Dict[str, Any] = {}

    @field_validator("memory_type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        valid = {"long_term", "short_term", "preference", "semantic", "conversation", "summary"}
        if v not in valid:
            raise ValueError(f"Invalid memory type. Must be one of: {', '.join(valid)}")
        return v

    @field_validator("importance")
    @classmethod
    def validate_importance(cls, v: float) -> float:
        return max(0.0, min(1.0, v))


class MemoryUpdate(BaseModel):
    content: Optional[str] = None
    category: Optional[str] = None
    importance: Optional[float] = None
    is_active: Optional[bool] = None
    metadata_json: Optional[Dict[str, Any]] = None


class MemoryResponse(BaseModel):
    id: str
    user_id: str
    memory_type: str
    category: str
    content: str
    summary: str
    importance: float
    access_count: int
    conversation_id: Optional[str]
    is_active: bool
    metadata_json: Dict[str, Any]
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class PreferenceCreate(BaseModel):
    key: str
    value: str
    category: str = "general"
    source: str = "explicit"

    @field_validator("key")
    @classmethod
    def validate_key(cls, v: str) -> str:
        v = v.strip().lower().replace(" ", "_")
        if not v:
            raise ValueError("Preference key is required")
        return v


class PreferenceUpdate(BaseModel):
    value: Optional[str] = None
    category: Optional[str] = None
    confidence: Optional[float] = None


class PreferenceResponse(BaseModel):
    id: str
    user_id: str
    key: str
    value: str
    category: str
    confidence: float
    source: str
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class ContextQuery(BaseModel):
    """Query for retrieving relevant context/memories."""
    query: str
    limit: int = 5
    memory_types: Optional[List[str]] = None
    category: Optional[str] = None
    conversation_id: Optional[str] = None
    min_importance: float = 0.0


class ContextResult(BaseModel):
    memories: List[MemoryResponse]
    preferences: List[PreferenceResponse]
    summary: Optional[str] = None


class SummarizeRequest(BaseModel):
    conversation_id: str
    max_messages: int = 50
