from sqlalchemy import Column, String, Boolean, DateTime, Text, JSON, Float, Integer, ForeignKey
from app.core.database import Base
from datetime import datetime
import uuid


class MeetingSession(Base):
    __tablename__ = "meeting_sessions"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)

    # Session info
    title = Column(String, nullable=False)
    role = Column(String, default="")  # Job title / role for the session
    company = Column(String, default="")
    session_type = Column(String, default="interview")  # interview, meeting, presentation, call

    # Status
    status = Column(String, default="draft")  # draft, active, completed, cancelled
    credits_used = Column(Float, default=0.0)

    # Timing
    started_at = Column(DateTime, nullable=True)
    ended_at = Column(DateTime, nullable=True)
    duration_seconds = Column(Integer, default=0)

    # AI Config
    ai_mode = Column(String, default="assist")  # assist, coach, silent
    provider = Column(String, default="")  # LLM provider override
    model = Column(String, default="")

    # Context documents (IDs of attached resumes/docs)
    document_ids = Column(JSON, default=list)
    
    # Project link
    project_id = Column(String, ForeignKey("meeting_projects.id"), nullable=True, index=True)
    
    # Notes & instructions for the AI
    context_notes = Column(Text, default="")
    system_instructions = Column(Text, default="")

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class MeetingTranscript(Base):
    __tablename__ = "meeting_transcripts"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id = Column(String, ForeignKey("meeting_sessions.id"), nullable=False, index=True)

    # Content
    speaker = Column(String, default="user")  # user, interviewer, participant, ai
    content = Column(Text, nullable=False)
    timestamp_ms = Column(Integer, default=0)  # Milliseconds from session start

    # AI response (if this triggered one)
    ai_suggestion = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)


class MeetingDocument(Base):
    __tablename__ = "meeting_documents"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)

    # Document info
    filename = Column(String, nullable=False)
    doc_type = Column(String, default="resume")  # resume, cv, notes, job_description, other
    file_size = Column(Integer, default=0)
    
    # Extracted content
    content_text = Column(Text, default="")
    
    # Metadata
    metadata_json = Column(JSON, default=dict)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class UserCredits(Base):
    __tablename__ = "user_credits"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String, ForeignKey("users.id"), nullable=False, unique=True, index=True)
    
    total_credits = Column(Float, default=0.0)
    used_credits = Column(Float, default=0.0)
    free_sessions_remaining = Column(Integer, default=3)
    referral_code = Column(String, unique=True, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class MeetingProject(Base):
    __tablename__ = "meeting_projects"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    owner_id = Column(String, ForeignKey("users.id"), nullable=False, index=True)

    name = Column(String, nullable=False)
    description = Column(Text, default="")
    company = Column(String, default="")
    role = Column(String, default="")
    
    # Linked documents (IDs)
    document_ids = Column(JSON, default=list)
    # Linked session IDs
    session_ids = Column(JSON, default=list)
    
    # Project notes — context the AI will use
    notes = Column(Text, default="")
    
    # Status
    is_active = Column(Boolean, default=True)
    session_count = Column(Integer, default=0)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
