from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from fastapi.responses import StreamingResponse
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


# ─── Post-Meeting Summary ─────────────────────────────────────────────────────

@router.post("/sessions/{session_id}/summary")
async def generate_session_summary(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Generate a comprehensive post-meeting summary with discussion topics, Q&A, and insights."""
    session = await MeetingService.get_session(db, session_id, current_user.id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    transcripts = await MeetingService.get_transcripts(db, session_id)
    if not transcripts:
        return {"summary": "", "topics": [], "qa_pairs": [], "insights": []}

    # Build transcript text
    transcript_text = "\n".join(
        f"[{t.speaker}] {t.content}" for t in transcripts
    )

    # Get project/document context
    project_context = ""
    if session.project_id:
        project_context = await ProjectService.get_project_context(db, session.project_id, current_user.id)

    from app.core.llm import get_provider
    import json as _json

    system_prompt = f"""You are an AI meeting analyst. Analyze the following interview/meeting transcript and produce a structured summary.

Meeting details:
- Title: {session.title}
- Role: {session.role or 'Not specified'}
- Company: {session.company or 'Not specified'}
- Type: {session.session_type or 'interview'}
- Duration: {session.duration_seconds or 0} seconds

{f"Project context: {project_context[:2000]}" if project_context else ""}

Return a JSON object with exactly this structure:
{{
  "summary": "2-3 sentence overview of the meeting/interview",
  "topics": ["topic1", "topic2", ...],
  "qa_pairs": [
    {{"question": "...", "answer_given": "...", "quality": "good|average|needs_improvement"}},
    ...
  ],
  "insights": [
    {{"type": "strength|weakness|suggestion|observation", "text": "..."}},
    ...
  ],
  "next_steps": ["action item 1", "action item 2", ...],
  "overall_rating": "excellent|good|average|needs_improvement",
  "key_takeaways": ["takeaway 1", "takeaway 2", ...]
}}

Be concise. Identify the main discussion topics, extract question-answer pairs from the conversation, provide performance insights, and suggest next steps."""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Transcript:\n{transcript_text[:8000]}"},
    ]

    try:
        provider = get_provider(session.provider or None)
    except ValueError:
        provider = get_provider()

    full_response = ""
    async for chunk in provider.stream(messages, model=session.model or None):
        if chunk.startswith("data: ") and chunk.strip() != "data: [DONE]":
            data_str = chunk[6:].strip()
            try:
                data = _json.loads(data_str)
                if "content" in data:
                    full_response += data["content"]
            except Exception:
                pass

    # Try to parse as JSON
    try:
        # Find JSON in the response (might be wrapped in markdown)
        json_start = full_response.find('{')
        json_end = full_response.rfind('}') + 1
        if json_start >= 0 and json_end > json_start:
            result = _json.loads(full_response[json_start:json_end])
            return result
    except Exception:
        pass

    # Fallback: return raw summary
    return {
        "summary": full_response.strip(),
        "topics": [],
        "qa_pairs": [],
        "insights": [],
        "next_steps": [],
        "overall_rating": "unknown",
        "key_takeaways": [],
    }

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
    
    Features:
    - Speaker diarization (distinguishes interviewer vs candidate)
    - Interim results for low-latency display
    - Utterance end detection for buffering
    - Automatic reconnection signaling
    """
    await websocket.accept()

    deepgram_key = settings.deepgram_api_key
    if not deepgram_key:
        await websocket.send_json({"type": "error", "message": "DEEPGRAM_API_KEY not set in .env"})
        await websocket.close()
        return

    # Enhanced Deepgram configuration with diarization
    deepgram_url = (
        "wss://api.deepgram.com/v1/listen"
        "?model=nova-2"
        "&language=en"
        "&smart_format=true"
        "&interim_results=true"
        "&utterance_end_ms=1500"
        "&punctuate=true"
        "&diarize=true"
        "&endpointing=300"
        "&vad_events=true"
    )

    try:
        import websockets
    except ImportError:
        await websocket.send_json({"type": "error", "message": "Install websockets: pip install websockets"})
        await websocket.close()
        return

    reconnect_attempts = 0
    max_reconnects = 3

    try:
        async with websockets.connect(
            deepgram_url,
            extra_headers={"Authorization": f"Token {deepgram_key}"},
        ) as deepgram_ws:

            reconnect_attempts = 0  # Reset on successful connection
            await websocket.send_json({"type": "connected", "message": "Deepgram connected with diarization"})

            async def forward_audio():
                """Forward audio from browser to Deepgram."""
                chunk_count = 0
                try:
                    while True:
                        message = await websocket.receive()
                        if "bytes" in message:
                            audio_bytes = message["bytes"]
                            chunk_count += 1
                            if chunk_count <= 3:
                                print(f"[TRANSCRIBE] Forwarding audio chunk #{chunk_count}, size={len(audio_bytes)} bytes")
                            await deepgram_ws.send(audio_bytes)
                        elif "text" in message:
                            data = message.get("text", "")
                            if data == "close":
                                break
                except (WebSocketDisconnect, Exception) as e:
                    print(f"[TRANSCRIBE] forward_audio ended: {type(e).__name__} (sent {chunk_count} chunks)")
                finally:
                    try:
                        await deepgram_ws.send(b'')
                    except:
                        pass

            async def forward_transcripts():
                """Forward Deepgram transcripts back to browser with diarization."""
                try:
                    async for message in deepgram_ws:
                        result = json.loads(message)
                        msg_type = result.get("type", "")

                        if msg_type == "Results":
                            channel = result.get("channel", {})
                            alternatives = channel.get("alternatives", [])
                            if not alternatives:
                                continue
                            
                            alt = alternatives[0]
                            text = alt.get("transcript", "")
                            is_final = result.get("is_final", False)
                            confidence = alt.get("confidence", 0)

                            if not text.strip():
                                continue

                            print(f"[TRANSCRIBE] Deepgram result: final={is_final} text='{text[:50]}'")

                            # Extract speaker from diarization
                            # Deepgram diarize returns speaker IDs in words
                            words = alt.get("words", [])
                            speaker_id = 0
                            if words:
                                # Use the most common speaker in this segment
                                speakers = [w.get("speaker", 0) for w in words if "speaker" in w]
                                if speakers:
                                    speaker_id = max(set(speakers), key=speakers.count)

                            # Map speaker ID: 0 = interviewer (screen audio is primary), 1 = candidate (mic)
                            speaker = "interviewer" if speaker_id == 0 else "candidate"

                            await websocket.send_json({
                                "type": "transcript",
                                "text": text,
                                "is_final": is_final,
                                "speaker": speaker,
                                "speaker_id": speaker_id,
                                "confidence": confidence,
                            })

                        elif result.get("type") == "UtteranceEnd":
                            await websocket.send_json({"type": "utterance_end"})

                        elif result.get("type") == "SpeechStarted":
                            await websocket.send_json({"type": "speech_started"})

                except (WebSocketDisconnect, Exception):
                    pass

            # Run both tasks concurrently
            await asyncio.gather(forward_audio(), forward_transcripts())

    except Exception as e:
        reconnect_attempts += 1
        try:
            await websocket.send_json({
                "type": "error",
                "message": f"Connection failed: {str(e)}",
                "reconnect": reconnect_attempts < max_reconnects,
            })
        except:
            pass
    finally:
        try:
            await websocket.close()
        except:
            pass


# ─── Streaming AI Assist (SSE) ────────────────────────────────────────────────

from fastapi.responses import StreamingResponse
from starlette.responses import Response

@router.post("/sessions/{session_id}/assist-stream")
async def get_ai_assist_stream(
    session_id: str,
    data: AIAssistRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """
    Stream AI assistance as Server-Sent Events for real-time answer display.
    Tokens are streamed as they are generated.
    """
    session = await MeetingService.get_session(db, session_id, current_user.id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status != "active":
        raise HTTPException(status_code=400, detail="Session is not active")

    async def generate():
        from app.core.llm import get_provider

        # Build context (same as get_ai_suggestion but streamed)
        project_context = ""
        if session.project_id:
            project_context = await ProjectService.get_project_context(db, session.project_id, current_user.id)

        doc_context = ""
        if session.document_ids:
            docs = []
            for doc_id in session.document_ids[:5]:
                doc = await db.get(MeetingDocument, doc_id)
                if doc and doc.content_text:
                    docs.append(f"[{doc.doc_type.upper()}: {doc.filename}]\n{doc.content_text[:3000]}")
            if docs:
                doc_context = "\n\n".join(docs)

        # Get recent transcript (last 5 minutes worth, or last 15 entries)
        transcripts = await MeetingService.get_transcripts(db, session_id)
        recent = transcripts[-15:] if transcripts else []
        transcript_context = "\n".join(
            f"{t.speaker}: {t.content}" for t in recent
        )

        # Interview-mode-specific system prompts
        interview_type = session.session_type or "interview"
        role = session.role or "the position"
        company = session.company or "the company"

        if data.mode == "answer":
            system = _build_answer_prompt(interview_type, role, company)
        elif data.mode == "coach":
            system = (
                f"You are an AI interview coach. The user is in a {interview_type} "
                f"for the role of {role} at {company}. "
                f"Provide coaching tips, suggest improvements. Be concise — 2-3 sentences max."
            )
        else:
            system = (
                f"You are a real-time AI assistant during a {interview_type}. "
                f"Role: {role}. Company: {company}. "
                f"Be brief, helpful, actionable. 1-3 sentences."
            )

        if session.system_instructions:
            system += f"\n\nAdditional instructions: {session.system_instructions}"

        messages = [{"role": "system", "content": system}]
        if project_context:
            messages.append({"role": "system", "content": f"Project context:\n{project_context}"})
        if doc_context:
            messages.append({"role": "system", "content": f"Reference documents:\n{doc_context}"})
        if transcript_context:
            messages.append({"role": "system", "content": f"Recent conversation:\n{transcript_context}"})
        if session.context_notes:
            messages.append({"role": "system", "content": f"Notes: {session.context_notes}"})
        messages.append({"role": "user", "content": data.content})

        try:
            provider = get_provider(session.provider or None)
        except ValueError:
            provider = get_provider()

        async for chunk in provider.stream(messages, model=session.model or None):
            if chunk.startswith("data: ") and chunk.strip() != "data: [DONE]":
                # Forward token directly as SSE
                yield chunk
            elif chunk.strip() == "data: [DONE]":
                yield "data: [DONE]\n\n"
                return

        yield "data: [DONE]\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _build_answer_prompt(interview_type: str, role: str, company: str) -> str:
    """Build specialized system prompts based on interview type."""
    
    base = (
        f"You are an AI assistant helping a candidate in a live {interview_type} "
        f"for the role of {role} at {company}. "
    )
    
    # Role-specific instructions
    role_lower = role.lower()
    
    if any(kw in role_lower for kw in ['devops', 'sre', 'platform', 'infrastructure', 'cloud']):
        base += (
            "You specialize in DevOps, cloud infrastructure, CI/CD, Kubernetes, Terraform, AWS/GCP/Azure. "
            "Give technically deep answers with real tool names and specific practices. "
        )
    elif any(kw in role_lower for kw in ['frontend', 'react', 'vue', 'angular', 'ui', 'ux']):
        base += (
            "You specialize in frontend development, React/Vue/Angular, CSS, accessibility, performance. "
            "Give technically specific answers about rendering, state management, and UX patterns. "
        )
    elif any(kw in role_lower for kw in ['backend', 'java', 'python', 'golang', 'node', 'api']):
        base += (
            "You specialize in backend development, APIs, databases, system design, microservices. "
            "Give technically specific answers about architecture, scalability, and code quality. "
        )
    elif any(kw in role_lower for kw in ['full stack', 'fullstack', 'software engineer', 'software developer']):
        base += (
            "You specialize in full-stack software engineering. "
            "Cover both frontend and backend topics with depth. "
        )
    elif any(kw in role_lower for kw in ['data', 'ml', 'machine learning', 'ai', 'analytics']):
        base += (
            "You specialize in data engineering, machine learning, and analytics. "
            "Give technically precise answers about models, pipelines, and data systems. "
        )
    elif any(kw in role_lower for kw in ['manager', 'lead', 'director', 'vp']):
        base += (
            "You specialize in engineering leadership, team management, project delivery. "
            "Give answers that demonstrate leadership, strategic thinking, and people skills. "
        )
    
    base += (
        "\n\nAnswer guidelines:\n"
        "- Be concise but thorough (3-5 sentences for simple Qs, more for complex)\n"
        "- Use the candidate's resume/documents when relevant\n"
        "- For behavioral questions, use STAR format (Situation, Task, Action, Result)\n"
        "- For technical questions, be specific with tools, versions, metrics\n"
        "- Sound natural — this will be spoken aloud, not read\n"
        "- Avoid generic AI phrasing like 'I believe' or 'It's important to note'\n"
        "- Reference specific projects or experiences from the documents when possible\n"
        "- If the question is about experience you can find in the resume, personalize the answer\n"
    )
    
    return base


# ─── Question Detection Endpoint ──────────────────────────────────────────────

from pydantic import BaseModel as _BaseModel

class _QuestionDetectRequest(_BaseModel):
    text: str

@router.post("/detect-question")
async def detect_question_endpoint(
    data: _QuestionDetectRequest,
    current_user=Depends(get_current_user),
):
    """
    Detect if text is a question and return confidence.
    Used by frontend for intelligent question detection.
    """
    from app.modules.meetings.question_detector import detect_question
    
    text = data.text
    result = detect_question(text)
    
    return {
        "is_question": result.is_question,
        "confidence": result.confidence,
        "category": result.category,
    }



# ─── Screenshot AI Analysis ───────────────────────────────────────────────────

class _ScreenshotAssistRequest(_BaseModel):
    image: str  # base64 data URL (data:image/png;base64,...)


@router.post("/sessions/{session_id}/screenshot-assist")
async def screenshot_assist(
    session_id: str,
    data: _ScreenshotAssistRequest,
    db: AsyncSession = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """
    Analyze a screenshot from the shared screen and provide AI assistance.
    Uses a vision-capable model (OpenAI GPT-4o, Gemini, etc.) to read the screen content.
    Falls back to describing what was detected if no vision model is available.
    """
    session = await MeetingService.get_session(db, session_id, current_user.id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    image_data = data.image
    # Strip the data URL prefix if present
    if image_data.startswith("data:"):
        image_data = image_data.split(",", 1)[1] if "," in image_data else image_data

    role = session.role or "candidate"
    company = session.company or "the company"
    interview_type = session.session_type or "interview"

    # Try OpenAI vision first
    import httpx

    async def generate_vision_response():
        openai_key = settings.openai_api_key
        gemini_key = settings.gemini_api_key

        if openai_key:
            # Use OpenAI GPT-4o vision
            async with httpx.AsyncClient(timeout=60) as client:
                response = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {openai_key}", "Content-Type": "application/json"},
                    json={
                        "model": "gpt-4o-mini",
                        "stream": True,
                        "messages": [
                            {
                                "role": "system",
                                "content": (
                                    f"You are an AI assistant helping a candidate in a live {interview_type} "
                                    f"for the role of {role} at {company}. "
                                    "Analyze the screenshot from their meeting screen. "
                                    "If there's a question visible, provide a clear, concise answer. "
                                    "If it shows code, a diagram, or a problem, explain what you see and help the candidate respond. "
                                    "Be brief and actionable — this is real-time assistance."
                                ),
                            },
                            {
                                "role": "user",
                                "content": [
                                    {"type": "text", "text": "Analyze this screenshot from my meeting and help me respond:"},
                                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image_data}"}},
                                ],
                            },
                        ],
                        "max_tokens": 1000,
                    },
                )

                if response.status_code != 200:
                    error_text = response.text
                    yield f"data: {json.dumps({'content': f'Vision API error: {error_text}'})}\n\n"
                    yield "data: [DONE]\n\n"
                    return

                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        if data_str == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data_str)
                            delta = chunk.get("choices", [{}])[0].get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                yield f"data: {json.dumps({'content': content})}\n\n"
                        except:
                            pass
                yield "data: [DONE]\n\n"

        elif gemini_key:
            # Use Google Gemini vision
            import google.generativeai as genai
            import base64

            genai.configure(api_key=gemini_key)
            model = genai.GenerativeModel("gemini-1.5-flash")

            image_bytes = base64.b64decode(image_data)
            
            response = model.generate_content(
                [
                    f"You are helping a candidate in a live {interview_type} for {role} at {company}. "
                    "Analyze this screenshot and provide a helpful answer. Be brief and actionable.",
                    {"mime_type": "image/png", "data": image_bytes},
                ],
                stream=True,
            )

            for chunk in response:
                if chunk.text:
                    yield f"data: {json.dumps({'content': chunk.text})}\n\n"
            yield "data: [DONE]\n\n"

        else:
            yield f"data: {json.dumps({'content': 'No vision-capable AI model configured. Set OPENAI_API_KEY or GEMINI_API_KEY in .env to enable screenshot analysis.'})}\n\n"
            yield "data: [DONE]\n\n"

    return StreamingResponse(
        generate_vision_response(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
