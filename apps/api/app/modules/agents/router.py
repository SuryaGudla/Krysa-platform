from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.modules.auth.router import get_current_user
from app.modules.agents.models import Agent
from app.modules.agents.schemas import AgentCreate, AgentUpdate, AgentResponse
from app.modules.agents.service import AgentService

router = APIRouter()


def agent_to_response(agent: Agent) -> AgentResponse:
    """Convert Agent model to response schema."""
    return AgentResponse(
        id=agent.id,
        name=agent.name,
        description=agent.description or "",
        avatar_url=agent.avatar_url or "",
        persona=agent.persona or "",
        system_prompt=agent.system_prompt or "",
        instructions=agent.instructions or "",
        provider=agent.provider or "",
        model=agent.model or "",
        temperature=float(agent.temperature or 0.7),
        max_tokens=int(agent.max_tokens or 4096),
        top_p=float(agent.top_p or 1.0),
        tools=agent.tools or [],
        capabilities=agent.capabilities or [],
        is_template=agent.is_template,
        template_id=agent.template_id,
        owner_id=agent.owner_id,
        is_active=agent.is_active,
        is_public=agent.is_public,
        created_at=agent.created_at.isoformat() if agent.created_at else "",
        updated_at=agent.updated_at.isoformat() if agent.updated_at else "",
    )


@router.get("/", response_model=List[AgentResponse])
async def list_agents(
    templates_only: bool = Query(False, description="List only templates"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """List all agents for the current user."""
    agents = await AgentService.list_agents(
        db, owner_id=current_user.id, templates_only=templates_only
    )
    return [agent_to_response(a) for a in agents]


@router.post("/", response_model=AgentResponse, status_code=201)
async def create_agent(
    data: AgentCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Create a new agent."""
    agent = await AgentService.create_agent(db, data, owner_id=current_user.id)
    return agent_to_response(agent)


@router.get("/templates", response_model=List[AgentResponse])
async def list_templates(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """List available agent templates."""
    agents = await AgentService.list_agents(
        db, owner_id=current_user.id, templates_only=True
    )
    return [agent_to_response(a) for a in agents]


@router.get("/tools")
async def list_available_tools():
    """List all tools that can be assigned to agents."""
    return [
        {"id": "web_search", "name": "Web Search", "description": "Search the internet for information"},
        {"id": "code_execution", "name": "Code Execution", "description": "Execute code snippets"},
        {"id": "file_read", "name": "File Read", "description": "Read files from knowledge base"},
        {"id": "file_write", "name": "File Write", "description": "Generate and save files"},
        {"id": "image_generation", "name": "Image Generation", "description": "Generate images from text"},
        {"id": "data_analysis", "name": "Data Analysis", "description": "Analyze data and generate charts"},
        {"id": "email_send", "name": "Email Send", "description": "Send emails on behalf of user"},
        {"id": "calendar_access", "name": "Calendar Access", "description": "Read and manage calendar events"},
        {"id": "api_call", "name": "API Caller", "description": "Make HTTP API requests"},
        {"id": "database_query", "name": "Database Query", "description": "Query connected databases"},
        {"id": "document_summary", "name": "Document Summary", "description": "Summarize documents"},
        {"id": "translation", "name": "Translation", "description": "Translate text between languages"},
    ]


@router.get("/{agent_id}", response_model=AgentResponse)
async def get_agent(
    agent_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Get a specific agent."""
    agent = await AgentService.get_agent(db, agent_id, owner_id=current_user.id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return agent_to_response(agent)


@router.put("/{agent_id}", response_model=AgentResponse)
async def update_agent(
    agent_id: str,
    data: AgentUpdate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Update an agent."""
    agent = await AgentService.update_agent(db, agent_id, owner_id=current_user.id, data=data)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found or not owned by you")
    return agent_to_response(agent)


@router.delete("/{agent_id}")
async def delete_agent(
    agent_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Delete an agent."""
    success = await AgentService.delete_agent(db, agent_id, owner_id=current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Agent not found or not owned by you")
    return {"deleted": True, "id": agent_id}


@router.post("/{agent_id}/duplicate", response_model=AgentResponse, status_code=201)
async def duplicate_agent(
    agent_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Duplicate an agent or create from template."""
    agent = await AgentService.duplicate_agent(db, agent_id, owner_id=current_user.id)
    if not agent:
        raise HTTPException(status_code=404, detail="Source agent not found")
    return agent_to_response(agent)
