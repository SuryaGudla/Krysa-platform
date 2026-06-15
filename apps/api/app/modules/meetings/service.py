"""Meeting AI Assistant service."""

import secrets
from datetime import datetime
from typing import List, Optional

from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.modules.meetings.models import MeetingSession, MeetingTranscript, MeetingDocument, UserCredits, MeetingProject
from app.modules.meetings.schemas import SessionCreate, SessionUpdate
from app.modules.memory.embeddings import generate_embedding


class MeetingService:
    """Core meeting session operations."""

    # ─── Sessions ──────────────────────────────────────────────────────────────

    @staticmethod
    async def create_session(db: AsyncSession, data: SessionCreate, owner_id: str) -> MeetingSession:
        session = MeetingSession(
            owner_id=owner_id,
            title=data.title,
            role=data.role,
            company=data.company,
            session_type=data.session_type,
            ai_mode=data.ai_mode,
            provider=data.provider,
            model=data.model,
            document_ids=data.document_ids,
            context_notes=data.context_notes,
            system_instructions=data.system_instructions,
            project_id=data.project_id,
        )
        db.add(session)
        await db.commit()
        await db.refresh(session)

        # Link session to project if specified
        if data.project_id:
            project = await db.get(MeetingProject, data.project_id)
            if project and project.owner_id == owner_id:
                if session.id not in (project.session_ids or []):
                    project.session_ids = (project.session_ids or []) + [session.id]
                    project.session_count = len(project.session_ids)
                    await db.commit()

        return session

    @staticmethod
    async def list_sessions(db: AsyncSession, owner_id: str, status: Optional[str] = None) -> List[MeetingSession]:
        query = select(MeetingSession).where(MeetingSession.owner_id == owner_id)
        if status:
            query = query.where(MeetingSession.status == status)
        query = query.order_by(desc(MeetingSession.updated_at))
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def get_session(db: AsyncSession, session_id: str, owner_id: str) -> Optional[MeetingSession]:
        result = await db.execute(
            select(MeetingSession).where(
                MeetingSession.id == session_id,
                MeetingSession.owner_id == owner_id,
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def update_session(db: AsyncSession, session_id: str, owner_id: str, data: SessionUpdate) -> Optional[MeetingSession]:
        session = await MeetingService.get_session(db, session_id, owner_id)
        if not session:
            return None
        update_data = data.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(session, key, value)
        await db.commit()
        await db.refresh(session)
        return session

    @staticmethod
    async def start_session(db: AsyncSession, session_id: str, owner_id: str) -> Optional[MeetingSession]:
        """Activate a session (start the meeting/call)."""
        session = await MeetingService.get_session(db, session_id, owner_id)
        if not session:
            return None
        if session.status == "active":
            return session

        session.status = "active"
        session.started_at = datetime.utcnow()
        await db.commit()
        await db.refresh(session)
        return session

    @staticmethod
    async def end_session(db: AsyncSession, session_id: str, owner_id: str) -> Optional[MeetingSession]:
        """End an active session."""
        session = await MeetingService.get_session(db, session_id, owner_id)
        if not session or session.status != "active":
            return session

        session.status = "completed"
        session.ended_at = datetime.utcnow()

        if session.started_at:
            duration = (session.ended_at - session.started_at).total_seconds()
            session.duration_seconds = int(duration)

        # Deduct credits
        credits = await CreditsService.get_or_create(db, owner_id)
        if credits.free_sessions_remaining > 0:
            credits.free_sessions_remaining -= 1
            session.credits_used = 0
        else:
            session.credits_used = settings.meeting_credits_per_session
            credits.used_credits += settings.meeting_credits_per_session

        await db.commit()
        await db.refresh(session)
        return session

    @staticmethod
    async def delete_session(db: AsyncSession, session_id: str, owner_id: str) -> bool:
        session = await MeetingService.get_session(db, session_id, owner_id)
        if not session:
            return False
        await db.delete(session)
        await db.commit()
        return True

    # ─── Transcripts ───────────────────────────────────────────────────────────

    @staticmethod
    async def add_transcript(
        db: AsyncSession, session_id: str, speaker: str, content: str, timestamp_ms: int = 0
    ) -> MeetingTranscript:
        entry = MeetingTranscript(
            session_id=session_id,
            speaker=speaker,
            content=content,
            timestamp_ms=timestamp_ms,
        )
        db.add(entry)
        await db.commit()
        await db.refresh(entry)
        return entry

    @staticmethod
    async def get_transcripts(db: AsyncSession, session_id: str) -> List[MeetingTranscript]:
        result = await db.execute(
            select(MeetingTranscript)
            .where(MeetingTranscript.session_id == session_id)
            .order_by(MeetingTranscript.timestamp_ms)
        )
        return list(result.scalars().all())

    # ─── AI Assistance ─────────────────────────────────────────────────────────

    @staticmethod
    async def get_ai_suggestion(
        db: AsyncSession,
        session_id: str,
        owner_id: str,
        content: str,
        mode: str = "suggest",
    ) -> str:
        """Generate AI suggestion based on session + project context."""
        from app.core.llm import get_provider

        session = await MeetingService.get_session(db, session_id, owner_id)
        if not session:
            return ""

        # Build context from project (if linked)
        project_context = ""
        if session.project_id:
            project_context = await ProjectService.get_project_context(db, session.project_id, owner_id)

        # Build context from session documents
        doc_context = ""
        if session.document_ids:
            docs = []
            for doc_id in session.document_ids[:5]:
                doc = await db.get(MeetingDocument, doc_id)
                if doc and doc.content_text:
                    docs.append(f"[{doc.doc_type.upper()}: {doc.filename}]\n{doc.content_text[:2000]}")
            if docs:
                doc_context = "\n\n".join(docs)

        # Build recent transcript context
        transcripts = await MeetingService.get_transcripts(db, session_id)
        recent = transcripts[-10:] if transcripts else []
        transcript_context = "\n".join(
            f"{t.speaker}: {t.content}" for t in recent
        )

        # System prompt based on mode
        if mode == "coach":
            system = (
                f"You are an AI interview coach. The user is in a {session.session_type} "
                f"for the role of {session.role or 'the position'} at {session.company or 'a company'}. "
                f"Provide coaching tips, suggest improvements, and help them perform better. "
                f"Be concise — 2-3 sentences max."
            )
        elif mode == "answer":
            system = (
                f"You are an AI assistant helping in a {session.session_type}. "
                f"The user's role: {session.role}. Company: {session.company}. "
                f"Provide a direct, well-structured answer to the question being asked. "
                f"Use the provided documents for context. Be concise but thorough."
            )
        else:  # suggest
            system = (
                f"You are a real-time AI assistant during a {session.session_type}. "
                f"Role: {session.role}. Company: {session.company}. "
                f"Provide brief, helpful suggestions based on what's being discussed. "
                f"Keep responses to 1-3 sentences. Be actionable."
            )

        if session.system_instructions:
            system += f"\n\nAdditional instructions: {session.system_instructions}"

        messages = [{"role": "system", "content": system}]

        if project_context:
            messages.append({"role": "system", "content": f"Project context (use this to give accurate answers):\n{project_context}"})

        if doc_context:
            messages.append({"role": "system", "content": f"Reference documents:\n{doc_context}"})

        if transcript_context:
            messages.append({"role": "system", "content": f"Recent conversation:\n{transcript_context}"})

        if session.context_notes:
            messages.append({"role": "system", "content": f"Notes: {session.context_notes}"})

        messages.append({"role": "user", "content": content})

        # Get response from LLM
        try:
            provider = get_provider(session.provider or None)
        except ValueError:
            provider = get_provider()

        full_response = ""
        async for chunk in provider.stream(messages, model=session.model or None):
            if chunk.startswith("data: ") and chunk.strip() != "data: [DONE]":
                data_str = chunk[6:].strip()
                try:
                    import json
                    data = json.loads(data_str)
                    if "content" in data:
                        full_response += data["content"]
                except Exception:
                    pass

        return full_response.strip()


class DocumentService:
    """Meeting document management (resumes, CVs, notes)."""

    @staticmethod
    async def upload_document(
        db: AsyncSession, owner_id: str, filename: str, content: bytes, doc_type: str
    ) -> MeetingDocument:
        from app.modules.knowledge.parsers import parse_pdf, parse_docx, parse_txt

        # Extract text based on file type
        ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        if ext == "pdf":
            text, _ = await parse_pdf(content)
        elif ext == "docx":
            text = await parse_docx(content)
        elif ext in ("txt", "md"):
            text = await parse_txt(content)
        else:
            text = content.decode("utf-8", errors="ignore")

        doc = MeetingDocument(
            owner_id=owner_id,
            filename=filename,
            doc_type=doc_type,
            file_size=len(content),
            content_text=text[:50000],  # Limit stored text
        )
        db.add(doc)
        await db.commit()
        await db.refresh(doc)
        return doc

    @staticmethod
    async def list_documents(db: AsyncSession, owner_id: str, doc_type: Optional[str] = None) -> List[MeetingDocument]:
        query = select(MeetingDocument).where(MeetingDocument.owner_id == owner_id)
        if doc_type:
            query = query.where(MeetingDocument.doc_type == doc_type)
        query = query.order_by(desc(MeetingDocument.updated_at))
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def delete_document(db: AsyncSession, doc_id: str, owner_id: str) -> bool:
        result = await db.execute(
            select(MeetingDocument).where(
                MeetingDocument.id == doc_id,
                MeetingDocument.owner_id == owner_id,
            )
        )
        doc = result.scalar_one_or_none()
        if not doc:
            return False
        await db.delete(doc)
        await db.commit()
        return True


class CreditsService:
    """User credits management."""

    @staticmethod
    async def get_or_create(db: AsyncSession, user_id: str) -> UserCredits:
        result = await db.execute(
            select(UserCredits).where(UserCredits.user_id == user_id)
        )
        credits = result.scalar_one_or_none()
        if not credits:
            credits = UserCredits(
                user_id=user_id,
                total_credits=50,
                free_sessions_remaining=settings.meeting_free_sessions,
                referral_code=secrets.token_urlsafe(6).upper(),
            )
            db.add(credits)
            await db.commit()
            await db.refresh(credits)
        return credits

    @staticmethod
    async def add_credits(db: AsyncSession, user_id: str, amount: float) -> UserCredits:
        credits = await CreditsService.get_or_create(db, user_id)
        credits.total_credits += amount
        await db.commit()
        await db.refresh(credits)
        return credits


class ProjectService:
    """Project management — groups sessions and documents together."""

    @staticmethod
    async def create_project(
        db: AsyncSession, owner_id: str, name: str, description: str = "",
        company: str = "", role: str = "", document_ids: Optional[List[str]] = None, notes: str = ""
    ) -> MeetingProject:
        project = MeetingProject(
            owner_id=owner_id,
            name=name,
            description=description,
            company=company,
            role=role,
            document_ids=document_ids or [],
            notes=notes,
        )
        db.add(project)
        await db.commit()
        await db.refresh(project)
        return project

    @staticmethod
    async def list_projects(db: AsyncSession, owner_id: str) -> List[MeetingProject]:
        result = await db.execute(
            select(MeetingProject)
            .where(MeetingProject.owner_id == owner_id)
            .order_by(desc(MeetingProject.updated_at))
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_project(db: AsyncSession, project_id: str, owner_id: str) -> Optional[MeetingProject]:
        result = await db.execute(
            select(MeetingProject).where(
                MeetingProject.id == project_id,
                MeetingProject.owner_id == owner_id,
            )
        )
        return result.scalar_one_or_none()

    @staticmethod
    async def update_project(db: AsyncSession, project_id: str, owner_id: str, **kwargs) -> Optional[MeetingProject]:
        project = await ProjectService.get_project(db, project_id, owner_id)
        if not project:
            return None
        for key, value in kwargs.items():
            if value is not None and hasattr(project, key):
                setattr(project, key, value)
        await db.commit()
        await db.refresh(project)
        return project

    @staticmethod
    async def delete_project(db: AsyncSession, project_id: str, owner_id: str) -> bool:
        project = await ProjectService.get_project(db, project_id, owner_id)
        if not project:
            return False
        await db.delete(project)
        await db.commit()
        return True

    @staticmethod
    async def add_document_to_project(db: AsyncSession, project_id: str, owner_id: str, doc_id: str) -> Optional[MeetingProject]:
        project = await ProjectService.get_project(db, project_id, owner_id)
        if not project:
            return None
        if doc_id not in (project.document_ids or []):
            project.document_ids = (project.document_ids or []) + [doc_id]
            await db.commit()
            await db.refresh(project)
        return project

    @staticmethod
    async def add_session_to_project(db: AsyncSession, project_id: str, owner_id: str, session_id: str) -> Optional[MeetingProject]:
        project = await ProjectService.get_project(db, project_id, owner_id)
        if not project:
            return None
        if session_id not in (project.session_ids or []):
            project.session_ids = (project.session_ids or []) + [session_id]
            project.session_count = len(project.session_ids)
            await db.commit()
            await db.refresh(project)
        return project

    @staticmethod
    async def get_project_context(db: AsyncSession, project_id: str, owner_id: str) -> str:
        """Build full context string from project docs + notes for AI."""
        project = await ProjectService.get_project(db, project_id, owner_id)
        if not project:
            return ""

        parts = []
        if project.notes:
            parts.append(f"[PROJECT NOTES]\n{project.notes}")
        if project.company:
            parts.append(f"[COMPANY] {project.company}")
        if project.role:
            parts.append(f"[ROLE] {project.role}")

        # Load linked documents
        for doc_id in (project.document_ids or [])[:10]:
            doc = await db.get(MeetingDocument, doc_id)
            if doc and doc.content_text:
                parts.append(f"[DOCUMENT: {doc.filename}]\n{doc.content_text[:3000]}")

        return "\n\n".join(parts)
