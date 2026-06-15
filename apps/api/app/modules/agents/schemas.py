from pydantic import BaseModel, field_validator
from typing import Optional, List


class AgentCreate(BaseModel):
    name: str
    description: str = ""
    avatar_url: str = ""
    persona: str = ""
    system_prompt: str = ""
    instructions: str = ""
    provider: str = ""
    model: str = ""
    temperature: float = 0.7
    max_tokens: int = 4096
    top_p: float = 1.0
    tools: List[str] = []
    capabilities: List[str] = []
    is_template: bool = False
    template_id: Optional[str] = None
    is_public: bool = False

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Agent name is required")
        if len(v) > 100:
            raise ValueError("Agent name must be 100 characters or less")
        return v

    @field_validator("temperature")
    @classmethod
    def validate_temperature(cls, v: float) -> float:
        if v < 0 or v > 2:
            raise ValueError("Temperature must be between 0 and 2")
        return v


class AgentUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    avatar_url: Optional[str] = None
    persona: Optional[str] = None
    system_prompt: Optional[str] = None
    instructions: Optional[str] = None
    provider: Optional[str] = None
    model: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    top_p: Optional[float] = None
    tools: Optional[List[str]] = None
    capabilities: Optional[List[str]] = None
    is_template: Optional[bool] = None
    is_public: Optional[bool] = None
    is_active: Optional[bool] = None


class AgentResponse(BaseModel):
    id: str
    name: str
    description: str
    avatar_url: str
    persona: str
    system_prompt: str
    instructions: str
    provider: str
    model: str
    temperature: float
    max_tokens: int
    top_p: float
    tools: List[str]
    capabilities: List[str]
    is_template: bool
    template_id: Optional[str]
    owner_id: str
    is_active: bool
    is_public: bool
    created_at: str
    updated_at: str

    class Config:
        from_attributes = True
