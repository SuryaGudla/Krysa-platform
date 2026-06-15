from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.config import settings
from app.modules.auth.router import get_current_user
from app.modules.meetings.models import MeetingSession, MeetingTranscript, MeetingDocument, MeetingProject
from app.modules.meetings.schemas import (
    SessionCreate, SessionUpdate, SessionResponse,
    TranscriptEntry, TranscriptAdd,
    AIAssistRequest, AIAssistResponse,
    DocumentResponse, CreditsResponse,
)
from app.modules.meetings.service import MeetingService, DocumentService, CreditsService, ProjectService

router = APIRouter()


def session_to_response(s: MeetingSession) -> SessionResponse:
    return SessionResponse(
        id=s.id,
        title=s.title,
        role=s.role or "",
        company=s.company or "",
        session_type=s.session_type or "interview",
        status=s.status,
        credits_used=s.credits_used or 0,
        started_at=s.started_at.isoformat() if s.started_at else None,
        ended_at=s.ended_at.isoformat() if s.ended_at else None,
        duration_seconds=s.duration_seconds or 0,
        ai_mode=s.ai_mode or "assist",
        provider=s.provider or "",
        model=s.model or "",
        document_ids=s.document_ids or [],
        context_notes=s.context_notes or "",
        created_at=s.created_at.isoformat() if s.created_at else "",
        updated_at=s.updated_at.isoformat() if s.updated_at else "",
    )


# ─── Sessions ─────────────────────────────────────────────────────────────────

@router.get("/sessions", response_model=List[SessionResponse])
async def list_sessions(
    status: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """List all meeting sessions."""
    sessions = await MeetingService.list_sessions(db, current_user.id, status=status)
    return [session_to_response(s) for s in sessions]


@router.post("/sessions", response_model=SessionResponse, status_code=201)
async def create_session(
    data: SessionCreate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Create a new meeting session."""
    session = await MeetingService.create_session(db, data, current_user.id)
    return session_to_response(session)


@router.get("/sessions/{session_id}", response_model=SessionResponse)
async def get_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Get session details."""
    session = await MeetingService.get_session(db, session_id, current_user.id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session_to_response(session)


@router.put("/sessions/{session_id}", response_model=SessionResponse)
async def update_session(
    session_id: str,
    data: SessionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Update session configuration."""
    session = await MeetingService.update_session(db, session_id, current_user.id, data)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session_to_response(session)


@router.post("/sessions/{session_id}/start", response_model=SessionResponse)
async def start_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Start a session (activate AI assistance)."""
    try:
        session = await MeetingService.start_session(db, session_id, current_user.id)
    except ValueError as e:
        raise HTTPException(status_code=402, detail=str(e))
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session_to_response(session)


@router.post("/sessions/{session_id}/end", response_model=SessionResponse)
async def end_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """End an active session."""
    session = await MeetingService.end_session(db, session_id, current_user.id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session_to_response(session)


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Delete a session."""
    success = await MeetingService.delete_session(db, session_id, current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Session not found")
    return {"deleted": True, "id": session_id}


# ─── Transcripts ───────────────────────────────────────────────────────────────

@router.get("/sessions/{session_id}/transcript", response_model=List[TranscriptEntry])
async def get_transcript(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Get full transcript for a session."""
    # Verify ownership
    session = await MeetingService.get_session(db, session_id, current_user.id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    transcripts = await MeetingService.get_transcripts(db, session_id)
    return [
        TranscriptEntry(
            id=t.id,
            speaker=t.speaker,
            content=t.content,
            timestamp_ms=t.timestamp_ms or 0,
            ai_suggestion=t.ai_suggestion,
            created_at=t.created_at.isoformat() if t.created_at else "",
        )
        for t in transcripts
    ]


@router.post("/sessions/{session_id}/transcript", response_model=TranscriptEntry, status_code=201)
async def add_transcript(
    session_id: str,
    data: TranscriptAdd,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Add a transcript entry (from real-time transcription)."""
    session = await MeetingService.get_session(db, session_id, current_user.id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    entry = await MeetingService.add_transcript(
        db, session_id, data.speaker, data.content, data.timestamp_ms
    )
    return TranscriptEntry(
        id=entry.id,
        speaker=entry.speaker,
        content=entry.content,
        timestamp_ms=entry.timestamp_ms or 0,
        ai_suggestion=entry.ai_suggestion,
        created_at=entry.created_at.isoformat() if entry.created_at else "",
    )


# ─── AI Assistance ────────────────────────────────────────────────────────────

@router.post("/sessions/{session_id}/assist", response_model=AIAssistResponse)
async def get_ai_assist(
    session_id: str,
    data: AIAssistRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Get real-time AI assistance during a session."""
    session = await MeetingService.get_session(db, session_id, current_user.id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status != "active":
        raise HTTPException(status_code=400, detail="Session is not active")

    suggestion = await MeetingService.get_ai_suggestion(
        db, session_id, current_user.id, data.content, mode=data.mode
    )

    return AIAssistResponse(
        suggestion=suggestion,
        confidence=0.8,
        source=None,
    )


# ─── Documents (Resumes, CVs, Notes) ──────────────────────────────────────────

@router.get("/documents", response_model=List[DocumentResponse])
async def list_documents(
    doc_type: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """List user's meeting documents."""
    docs = await DocumentService.list_documents(db, current_user.id, doc_type=doc_type)
    return [
        DocumentResponse(
            id=d.id,
            filename=d.filename,
            doc_type=d.doc_type,
            file_size=d.file_size or 0,
            created_at=d.created_at.isoformat() if d.created_at else "",
            updated_at=d.updated_at.isoformat() if d.updated_at else "",
        )
        for d in docs
    ]


@router.post("/documents", response_model=DocumentResponse, status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    doc_type: str = Form("resume"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Upload a document (resume, CV, notes, job description)."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename required")

    content = await file.read()
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File exceeds 20MB limit")

    doc = await DocumentService.upload_document(
        db, current_user.id, file.filename, content, doc_type
    )
    return DocumentResponse(
        id=doc.id,
        filename=doc.filename,
        doc_type=doc.doc_type,
        file_size=doc.file_size or 0,
        created_at=doc.created_at.isoformat() if doc.created_at else "",
        updated_at=doc.updated_at.isoformat() if doc.updated_at else "",
    )


@router.delete("/documents/{doc_id}")
async def delete_document(
    doc_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Delete a document."""
    success = await DocumentService.delete_document(db, doc_id, current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Document not found")
    return {"deleted": True, "id": doc_id}


# ─── Credits ──────────────────────────────────────────────────────────────────

@router.get("/credits", response_model=CreditsResponse)
async def get_credits(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Get user's credit balance."""
    credits = await CreditsService.get_or_create(db, current_user.id)
    return CreditsResponse(
        total_credits=credits.total_credits,
        used_credits=credits.used_credits,
        available_credits=credits.total_credits - credits.used_credits,
        free_sessions_remaining=credits.free_sessions_remaining,
        referral_code=credits.referral_code,
    )


@router.post("/credits/add", response_model=CreditsResponse)
async def add_credits(
    amount: float = Query(50.0, description="Credits to add"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Add credits to user account."""
    credits = await CreditsService.add_credits(db, current_user.id, amount)
    return CreditsResponse(
        total_credits=credits.total_credits,
        used_credits=credits.used_credits,
        available_credits=credits.total_credits - credits.used_credits,
        free_sessions_remaining=credits.free_sessions_remaining,
        referral_code=credits.referral_code,
    )


# ─── Projects ─────────────────────────────────────────────────────────────────

@router.get("/projects")
async def list_projects(
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """List all projects."""
    projects = await ProjectService.list_projects(db, current_user.id)
    return [
        {
            "id": p.id,
            "name": p.name,
            "description": p.description or "",
            "company": p.company or "",
            "role": p.role or "",
            "document_ids": p.document_ids or [],
            "session_ids": p.session_ids or [],
            "session_count": p.session_count or 0,
            "notes": p.notes or "",
            "is_active": p.is_active,
            "created_at": p.created_at.isoformat() if p.created_at else "",
            "updated_at": p.updated_at.isoformat() if p.updated_at else "",
        }
        for p in projects
    ]


@router.post("/projects", status_code=201)
async def create_project(
    name: str = Form(...),
    description: str = Form(""),
    company: str = Form(""),
    role: str = Form(""),
    notes: str = Form(""),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Create a new project."""
    project = await ProjectService.create_project(
        db, current_user.id, name=name, description=description,
        company=company, role=role, notes=notes,
    )
    return {
        "id": project.id, "name": project.name, "description": project.description,
        "company": project.company, "role": project.role,
        "document_ids": project.document_ids or [], "session_ids": project.session_ids or [],
        "session_count": project.session_count or 0, "notes": project.notes or "",
        "is_active": project.is_active,
        "created_at": project.created_at.isoformat() if project.created_at else "",
        "updated_at": project.updated_at.isoformat() if project.updated_at else "",
    }


@router.post("/projects/{project_id}/documents/{doc_id}")
async def add_doc_to_project(
    project_id: str, doc_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Link a document to a project."""
    project = await ProjectService.add_document_to_project(db, project_id, current_user.id, doc_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"ok": True, "document_ids": project.document_ids}


@router.post("/projects/{project_id}/sessions/{session_id}")
async def add_session_to_project(
    project_id: str, session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Link a session to a project."""
    project = await ProjectService.add_session_to_project(db, project_id, current_user.id, session_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"ok": True, "session_ids": project.session_ids}


@router.delete("/projects/{project_id}")
async def delete_project(
    project_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Delete a project."""
    success = await ProjectService.delete_project(db, project_id, current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"deleted": True, "id": project_id}


@router.post("/projects/{project_id}/upload", status_code=201)
async def upload_project_document(
    project_id: str,
    file: UploadFile = File(...),
    doc_type: str = Form("project_doc"),
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Upload a document directly to a project."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename required")
    content = await file.read()
    if len(content) > 20 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="File exceeds 20MB")

    # Upload doc
    doc = await DocumentService.upload_document(db, current_user.id, file.filename, content, doc_type)
    # Link to project
    await ProjectService.add_document_to_project(db, project_id, current_user.id, doc.id)

    return {
        "id": doc.id, "filename": doc.filename, "doc_type": doc.doc_type,
        "file_size": doc.file_size or 0,
        "created_at": doc.created_at.isoformat() if doc.created_at else "",
    }


# ─── WebSocket: Real-time Transcription via Deepgram ──────────────────────────

from fastapi import WebSocket, WebSocketDisconnect
import asyncio
import json

@router.websocket("/transcribe-ws")
async def transcribe_websocket(websocket: WebSocket):
    """
    WebSocket endpoint that receives audio chunks from the browser
    and forwards them to Deepgram for real-time transcription.
    """
    await websocket.accept()

    deepgram_key = settings.deepgram_api_key
    if not deepgram_key:
        await websocket.send_json({"type": "error", "message": "DEEPGRAM_API_KEY not set in .env"})
        await websocket.close()
        return

    deepgram_url = (
        "wss://api.deepgram.com/v1/listen"
        "?model=nova-2"
        "&language=en"
        "&smart_format=true"
        "&interim_results=true"
        "&utterance_end_ms=1500"
        "&punctuate=true"
    )

    try:
        import websockets
    except ImportError:
        await websocket.send_json({"type": "error", "message": "Install websockets: pip install websockets"})
        await websocket.close()
        return

    try:
        async with websockets.connect(
            deepgram_url,
            additional_headers={"Authorization": f"Token {deepgram_key}"},
        ) as deepgram_ws:

            async def forward_audio():
                """Forward audio from browser to Deepgram."""
                try:
                    while True:
                        message = await websocket.receive()
                        if "bytes" in message:
                            await deepgram_ws.send(message["bytes"])
                        elif "text" in message:
                            # Might receive close or text frames
                            break
                except (WebSocketDisconnect, Exception):
                    pass
                finally:
                    # Signal Deepgram we're done
                    try:
                        await deepgram_ws.send(b'')
                    except:
                        pass

            async def forward_transcripts():
                """Forward Deepgram transcripts back to browser."""
                try:
                    async for message in deepgram_ws:
                        result = json.loads(message)

                        if result.get("type") == "Results":
                            channel = result.get("channel", {})
                            alternatives = channel.get("alternatives", [])
                            if alternatives:
                                text = alternatives[0].get("transcript", "")
                                is_final = result.get("is_final", False)

                                if text.strip():
                                    await websocket.send_json({
                                        "type": "transcript",
                                        "text": text,
                                        "is_final": is_final,
                                        "speaker": "interviewer",
                                        "confidence": alternatives[0].get("confidence", 0),
                                    })

                        elif result.get("type") == "UtteranceEnd":
                            await websocket.send_json({"type": "utterance_end"})

                except (WebSocketDisconnect, Exception):
                    pass

            # Run both tasks concurrently
            await asyncio.gather(forward_audio(), forward_transcripts())

    except Exception as e:
        try:
            await websocket.send_json({"type": "error", "message": f"Connection failed: {str(e)}"})
        except:
            pass
    finally:
        try:
            await websocket.close()
        except:
            pass
