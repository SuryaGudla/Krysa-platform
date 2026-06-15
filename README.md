# Krysa AI Platform

An AI-powered meeting assistant and multi-agent platform with real-time transcription, RAG knowledge base, and intelligent memory.

## Features

| Module | Description |
|--------|-------------|
| **AI Chat** | Multi-provider chat with streaming (OpenAI, Claude, Gemini, Ollama, OpenRouter, Azure, Custom) |
| **Meeting AI** | Real-time meeting assistant — captures screen audio, transcribes, auto-generates answers |
| **AI Agents** | Create custom agents with personas, system prompts, and tool assignments |
| **Knowledge Base** | Upload docs (PDF/DOCX/TXT/CSV), crawl URLs, semantic search with RAG |
| **Memory** | Long-term/short-term memory, user preferences, semantic recall |
| **Vector Database** | Pluggable vector store (Qdrant, PgVector, Pinecone, Chroma) |

## Tech Stack

- **Frontend:** SvelteKit 5, Tailwind CSS, TypeScript
- **Backend:** FastAPI, SQLAlchemy, Pydantic
- **Database:** SQLite (dev) / PostgreSQL (prod)
- **Vector DB:** Qdrant (default), PgVector, Pinecone, Chroma
- **LLM:** Ollama (local), OpenAI, Anthropic, Gemini, OpenRouter, Azure
- **Embeddings:** Ollama (nomic-embed-text) or OpenAI (text-embedding-3-small)

---

## Prerequisites

- **Python 3.11+**
- **Node.js 18+**
- **Ollama** (for local LLM & embeddings) — [Install Ollama](https://ollama.com)
- **Qdrant** (optional, for vector search) — [Install Qdrant](https://qdrant.tech/documentation/quick-start/)

---

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/KrysaAI/krysa-platform.git
cd krysa-platform
```

### 2. Backend Setup (FastAPI)

```bash
cd apps/api

# Create virtual environment
python -m venv .venv

# Activate it
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy environment file
cp .env.example .env
# Edit .env with your API keys (optional for local Ollama usage)
```

### 3. Frontend Setup (SvelteKit)

```bash
cd apps/web

# Install dependencies
npm install
```

### 4. Pull Ollama Models (Local AI)

```bash
# Chat model
ollama pull qwen2.5:7b

# Embedding model
ollama pull nomic-embed-text
```

### 5. Start Qdrant (Optional — for vector search)

```bash
docker run -p 6333:6333 qdrant/qdrant
```

---

## Running the Application

### Start the Backend

```bash
cd apps/api
# Activate venv first
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

Backend runs at: `http://localhost:8001`
API docs at: `http://localhost:8001/docs`

### Start the Frontend

```bash
cd apps/web
npm run dev
```

Frontend runs at: `http://localhost:5173`

---

## Configuration

All configuration is via environment variables in `apps/api/.env`:

### AI Providers (set at least one)

| Variable | Description |
|----------|-------------|
| `DEFAULT_PROVIDER` | Default LLM: `ollama`, `openai`, `anthropic`, `gemini`, `openrouter`, `azure`, `custom` |
| `OLLAMA_BASE_URL` | Ollama URL (default: `http://localhost:11434`) |
| `OLLAMA_MODEL` | Ollama model (default: `qwen2.5:7b`) |
| `OPENAI_API_KEY` | OpenAI API key |
| `ANTHROPIC_API_KEY` | Anthropic API key |
| `GEMINI_API_KEY` | Google Gemini API key |
| `OPENROUTER_API_KEY` | OpenRouter API key |

### Vector Database

| Variable | Description |
|----------|-------------|
| `VECTOR_DB_PROVIDER` | `qdrant`, `pgvector`, `pinecone`, `chroma` |
| `QDRANT_URL` | Qdrant URL (default: `http://localhost:6333`) |

### Embeddings

| Variable | Description |
|----------|-------------|
| `EMBEDDING_PROVIDER` | `ollama` or `openai` |
| `EMBEDDING_MODEL` | Model name (default: `nomic-embed-text`) |

---

## Usage Guide

### 1. Register & Login

1. Open `http://localhost:5173`
2. Click "Sign Up" and create an account
3. Login to access the dashboard

### 2. AI Chat

1. Go to Dashboard → "AI Chat"
2. Select a model/provider from the dropdown
3. Start chatting — responses stream in real-time
4. Use the sidebar to manage conversations (search, pin, export)

### 3. Meeting AI Assistant

1. Go to Dashboard → "Meeting AI"
2. Click "Start Session" → fill in title, role, company
3. Confirm in "Ready to Create" step
4. Choose "Open in Browser"
5. **Share your meeting screen** (Zoom/Teams/Meet tab) with "Share tab audio" enabled
6. The AI listens to the conversation and:
   - **RIGHT panel:** Shows live transcript of who's speaking
   - **LEFT panel:** Auto-generates answers to interviewer questions
7. Copy AI answers and use them in your meeting
8. Toggle between ⚡ Auto (AI answers automatically) and ✋ Manual (type questions for AI)

### 4. Knowledge Base

1. Go to Dashboard → "Knowledge Base"
2. Create a collection
3. Upload documents (PDF, DOCX, TXT, CSV) or crawl URLs
4. Use semantic search to find relevant information
5. Use the RAG API to augment chat with document context

### 5. AI Agents

1. Go to Dashboard → "AI Agents"
2. Create an agent with a custom persona, system prompt, and tools
3. Use quick-start templates (Code Expert, Content Writer, Data Analyst)
4. Assign tools (web search, code execution, etc.)

### 6. Memory

1. Go to Dashboard → "Memory"
2. Add long-term memories manually or let the AI learn from conversations
3. Set preferences (tone, language, code style)
4. Use semantic search to find stored memories

---

## API Documentation

Once the backend is running, access the interactive API docs:

- **Swagger UI:** http://localhost:8001/docs
- **ReDoc:** http://localhost:8001/redoc

### Key API Endpoints

| Module | Endpoint | Description |
|--------|----------|-------------|
| Auth | `POST /api/v1/auth/register` | Register |
| Auth | `POST /api/v1/auth/login` | Login |
| Chat | `POST /api/v1/chat/conversations/{id}/messages` | Send message (streaming) |
| Chat | `GET /api/v1/chat/providers` | List available LLM providers |
| Agents | `GET /api/v1/agents/` | List agents |
| Agents | `POST /api/v1/agents/` | Create agent |
| Knowledge | `POST /api/v1/knowledge/collections/{id}/upload` | Upload document |
| Knowledge | `POST /api/v1/knowledge/collections/{id}/search` | Semantic search |
| Knowledge | `POST /api/v1/knowledge/rag/context` | RAG context retrieval |
| Memory | `POST /api/v1/memory/search` | Semantic memory search |
| Meetings | `POST /api/v1/meetings/sessions` | Create meeting session |
| Meetings | `POST /api/v1/meetings/sessions/{id}/assist` | Get AI assistance |

---

## Project Structure

```
krysa-platform/
├── apps/
│   ├── api/                    # FastAPI Backend
│   │   ├── app/
│   │   │   ├── core/          # Config, database, security, LLM providers, vector DB
│   │   │   │   ├── config.py
│   │   │   │   ├── database.py
│   │   │   │   ├── security.py
│   │   │   │   ├── llm/       # Multi-provider LLM system
│   │   │   │   └── vectordb/  # Pluggable vector DB (Qdrant, PgVector, Pinecone, Chroma)
│   │   │   ├── modules/
│   │   │   │   ├── auth/      # Authentication & OAuth
│   │   │   │   ├── chat/      # AI Chat with streaming
│   │   │   │   ├── agents/    # Agent management
│   │   │   │   ├── knowledge/ # Knowledge base, RAG, document parsing
│   │   │   │   ├── memory/    # Memory & preferences
│   │   │   │   ├── meetings/  # Meeting AI assistant
│   │   │   │   └── voice/     # Voice (placeholder)
│   │   │   └── main.py
│   │   ├── requirements.txt
│   │   ├── .env.example
│   │   └── Dockerfile
│   └── web/                    # SvelteKit Frontend
│       ├── src/
│       │   ├── lib/
│       │   │   ├── api.ts             # Auth-aware fetch with token refresh
│       │   │   ├── components/chat/   # Chat UI components
│       │   │   ├── services/          # API client services
│       │   │   ├── stores/            # Svelte stores
│       │   │   ├── types/             # TypeScript types
│       │   │   └── utils/             # Markdown, export utilities
│       │   └── routes/
│       │       ├── +page.svelte       # Login/Register
│       │       ├── dashboard/         # Dashboard
│       │       ├── chat/              # AI Chat
│       │       ├── agents/            # Agent Management
│       │       ├── knowledge/         # Knowledge Base
│       │       ├── memory/            # Memory Management
│       │       └── meetings/          # Meeting AI Assistant
│       ├── package.json
│       └── tailwind.config.js
├── .gitignore
└── README.md
```

---

## Development

### Adding a new LLM Provider

1. Create a class in `apps/api/app/core/llm/providers.py` extending `LLMProvider`
2. Implement the `stream()` method
3. Add to `ALL_PROVIDERS` list
4. Add config keys to `Settings` in `config.py`

### Adding a new Vector DB Provider

1. Create a file in `apps/api/app/core/vectordb/`
2. Extend `VectorDBProvider` base class
3. Register in `apps/api/app/core/vectordb/registry.py`

---

## License

MIT
