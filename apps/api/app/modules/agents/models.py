from sqlalchemy import Column, String, Boolean, DateTime, Text, JSON, ForeignKey
from sqlalchemy.orm import relationship
from app.core.database import Base
from datetime import datetime
import uuid


class Agent(Base):
    __tablename__ = "agents"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False)
    description = Column(Text, default="")
    avatar_url = Column(String, default="")

    # Persona & instructions
    persona = Column(String, default="")  # Short persona description
    system_prompt = Column(Text, default="")  # Full system prompt
    instructions = Column(Text, default="")  # Additional instructions/guidelines

    # Configuration
    provider = Column(String, default="")  # LLM provider (openai, anthropic, etc.)
    model = Column(String, default="")  # Model name
    temperature = Column(String, default="0.7")
    max_tokens = Column(String, default="4096")
    top_p = Column(String, default="1.0")

    # Tools & capabilities
    tools = Column(JSON, default=list)  # List of assigned tool names
    capabilities = Column(JSON, default=list)  # e.g., ["web_search", "code_execution"]

    # Metadata
    is_template = Column(Boolean, default=False)  # True if this is a reusable template
    template_id = Column(String, ForeignKey("agents.id"), nullable=True)  # Created from template
    owner_id = Column(String, ForeignKey("users.id"), nullable=False)
    is_active = Column(Boolean, default=True)
    is_public = Column(Boolean, default=False)  # Visible to all users

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    owner = relationship("User", foreign_keys=[owner_id])
