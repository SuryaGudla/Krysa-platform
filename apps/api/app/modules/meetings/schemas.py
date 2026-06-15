from pydantic import BaseModel, field_validator
from typing import Optional, List, Dict, Any


class SessionCreate(BaseModel):
    title: str
    role: str = ""
    company: str = ""
    session_type: str = "interview"
    ai_mode: str = "assist"
    provider: str = ""
    model: str = ""
    document_ids: List[str] = []
    context_notes: str = ""
    system_instructions: str = ""
    project_id: Optional[str] = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Session title is required")
        return v

    @field_validator("session_type")
    @classmethod
    def validate_type(cls, v: str) -> str:
        valid = {"interview", "meeting", "presentation", "call"}
        if v not in valid:
            raise ValueError(f"Must be one of: {', '.join(valid)}")
        return v

    @field_validator("ai_mode")
    @classmethod
    def validate_mode(cls, v: str) -> str:
        valid = {"assist", "coach", "silent"}
        if v not in valid:
            raise ValueError(f"Must be one of: {', '.join(valid)}")
        return v


class SessionUpdate(BaseModel):
    title: Optional[str] = None
    role: Optional[str] = None
    company: Optional[str] = None
    session_type: Optional[str] = None
    ai_mode: Optional[str] = None
    document_ids: Optional[List[str]] = None
    context_notes: Optional[str] = None
    system_instructions: Optional[str] = None


class SessionResponse(BaseModel):
    id: str
    title: str
    role: str
    company: str
    session_type: str
    status: str
    credits_used: float
    started_at: Optional[str]
    ended_at: Optional[str]
    duration_seconds: int
    ai_mode: str
    provider: str
    model: str
    document_ids: List[str]
    context_notes: str
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class TranscriptEntry(BaseModel):
    id: str
    speaker: str
    content: str
    timestamp_ms: int
    ai_suggestion: Optional[str]
    created_at: str


class TranscriptAdd(BaseModel):
    speaker: str = "user"
    content: str
    timestamp_ms: int = 0

    @field_validator("content")
    @classmethod
    def validate_content(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Content is required")
        return v.strip()


class AIAssistRequest(BaseModel):
    """Request real-time AI assistance during a session."""
    content: str  # Current speech/question being asked
    context: str = ""  # Additional context
    mode: str = "suggest"  # suggest, answer, coach


class AIAssistResponse(BaseModel):
    suggestion: str
    confidence: float
    source: Optional[str] = None  # Document reference if applicable


class DocumentResponse(BaseModel):
    id: str
    filename: str
    doc_type: str
    file_size: int
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True


class CreditsResponse(BaseModel):
    total_credits: float
    used_credits: float
    available_credits: float
    free_sessions_remaining: int
    referral_code: Optional[str]
