from typing import List, Optional
from sqlalchemy import select, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.agents.models import Agent
from app.modules.agents.schemas import AgentCreate, AgentUpdate


class AgentService:
    @staticmethod
    async def create_agent(db: AsyncSession, data: AgentCreate, owner_id: str) -> Agent:
        agent = Agent(
            name=data.name,
            description=data.description,
            avatar_url=data.avatar_url,
            persona=data.persona,
            system_prompt=data.system_prompt,
            instructions=data.instructions,
            provider=data.provider,
            model=data.model,
            temperature=str(data.temperature),
            max_tokens=str(data.max_tokens),
            top_p=str(data.top_p),
            tools=data.tools,
            capabilities=data.capabilities,
            is_template=data.is_template,
            template_id=data.template_id,
            is_public=data.is_public,
            owner_id=owner_id,
        )
        db.add(agent)
        await db.commit()
        await db.refresh(agent)
        return agent

    @staticmethod
    async def get_agent(db: AsyncSession, agent_id: str, owner_id: str) -> Optional[Agent]:
        result = await db.execute(
            select(Agent).where(
                Agent.id == agent_id,
                or_(Agent.owner_id == owner_id, Agent.is_public == True),
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def list_agents(
        db: AsyncSession, owner_id: str, include_public: bool = True, templates_only: bool = False
    ) -> List[Agent]:
        query = select(Agent).order_by(Agent.updated_at.desc())

        if templates_only:
            query = query.where(Agent.is_template == True)
            if include_public:
                query = query.where(or_(Agent.owner_id == owner_id, Agent.is_public == True))
            else:
                query = query.where(Agent.owner_id == owner_id)
        else:
            query = query.where(Agent.is_template == False)
            if include_public:
                query = query.where(or_(Agent.owner_id == owner_id, Agent.is_public == True))
            else:
                query = query.where(Agent.owner_id == owner_id)

        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def update_agent(
        db: AsyncSession, agent_id: str, owner_id: str, data: AgentUpdate
    ) -> Optional[Agent]:
        agent = await db.get(Agent, agent_id)
        if not agent or agent.owner_id != owner_id:
            return None

        update_data = data.model_dump(exclude_unset=True)
        # Convert numeric fields to strings for DB storage
        if "temperature" in update_data:
            update_data["temperature"] = str(update_data["temperature"])
        if "max_tokens" in update_data:
            update_data["max_tokens"] = str(update_data["max_tokens"])
        if "top_p" in update_data:
            update_data["top_p"] = str(update_data["top_p"])

        for key, value in update_data.items():
            setattr(agent, key, value)

        await db.commit()
        await db.refresh(agent)
        return agent

    @staticmethod
    async def delete_agent(db: AsyncSession, agent_id: str, owner_id: str) -> bool:
        agent = await db.get(Agent, agent_id)
        if not agent or agent.owner_id != owner_id:
            return False
        await db.delete(agent)
        await db.commit()
        return True

    @staticmethod
    async def duplicate_agent(db: AsyncSession, agent_id: str, owner_id: str) -> Optional[Agent]:
        """Duplicate an agent (useful for creating from template)."""
        source = await db.get(Agent, agent_id)
        if not source:
            return None

        agent = Agent(
            name=f"{source.name} (Copy)",
            description=source.description,
            avatar_url=source.avatar_url,
            persona=source.persona,
            system_prompt=source.system_prompt,
            instructions=source.instructions,
            provider=source.provider,
            model=source.model,
            temperature=source.temperature,
            max_tokens=source.max_tokens,
            top_p=source.top_p,
            tools=source.tools,
            capabilities=source.capabilities,
            is_template=False,
            template_id=source.id if source.is_template else source.template_id,
            is_public=False,
            owner_id=owner_id,
        )
        db.add(agent)
        await db.commit()
        await db.refresh(agent)
        return agent
