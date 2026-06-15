from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.database import create_tables
from app.modules.auth.router import router as auth_router
from app.modules.chat.router import router as chat_router
from app.modules.agents.router import router as agents_router
from app.modules.knowledge.router import router as knowledge_router
from app.modules.voice.router import router as voice_router
from app.modules.memory.router import router as memory_router
from app.modules.meetings.router import router as meetings_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: create tables
    await create_tables()
    yield
    # Shutdown


app = FastAPI(
    title="Krysa AI Platform",
    version="1.0.0",
    description="AI Meeting Assistant & Agent Platform",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Module routers
app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(chat_router, prefix="/api/v1/chat", tags=["chat"])
app.include_router(agents_router, prefix="/api/v1/agents", tags=["agents"])
app.include_router(knowledge_router, prefix="/api/v1/knowledge", tags=["knowledge"])
app.include_router(voice_router, prefix="/api/v1/voice", tags=["voice"])
app.include_router(memory_router, prefix="/api/v1/memory", tags=["memory"])
app.include_router(meetings_router, prefix="/api/v1/meetings", tags=["meetings"])


@app.get("/api/health")
async def health():
    return {"status": "ok", "service": "krysa-platform"}
