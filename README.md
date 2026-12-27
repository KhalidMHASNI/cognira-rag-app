<p align="center">
  <img src="docs/assets/cognira-banner.svg" alt="Cognira" width="600"/>
</p>

<h1 align="center">Cognira · بصيرة</h1>

<p align="center">
  <strong>Intelligent RAG Platform — Ask your documents anything</strong><br/>
  <sub>منصة ذكية للبحث والاسترجاع المعزز بالذكاء الاصطناعي</sub>
</p>

<p align="center">
  <a href="#features"><img src="https://img.shields.io/badge/RAG-Hybrid_Search-blue?style=flat-square" alt="Hybrid Search"/></a>
  <a href="#features"><img src="https://img.shields.io/badge/RAG-Reranking-blue?style=flat-square" alt="Reranking"/></a>
  <a href="#features"><img src="https://img.shields.io/badge/RAG-Agentic-blue?style=flat-square" alt="Agentic RAG"/></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green?style=flat-square" alt="License"/></a>
  <a href="#tech-stack"><img src="https://img.shields.io/badge/python-3.12+-yellow?style=flat-square" alt="Python"/></a>
  <a href="#tech-stack"><img src="https://img.shields.io/badge/next.js-15-black?style=flat-square" alt="Next.js"/></a>
</p>

<p align="center">
  Cognira is a production-grade Retrieval-Augmented Generation platform that combines<br/>
  semantic chunking, hybrid search, cross-encoder reranking, and agentic query routing<br/>
  to deliver accurate, cited answers from your document collections.
</p>

---

## Why Cognira?

Most RAG apps do naive fixed-size chunking and single-vector search. That gets you 60% of the way. Cognira implements the techniques that close the remaining 40%:

| Problem | Naive RAG | Cognira |
|---------|-----------|---------|
| Chunk boundaries split sentences | Fixed 512-token windows | **Semantic chunking** — splits on topic shifts |
| Misses keyword-exact matches | Dense vectors only | **Hybrid search** — dense + BM25 sparse vectors |
| Top-K has irrelevant noise | Raw cosine similarity | **Cross-encoder reranking** + MMR diversity |
| Simple queries treated like complex ones | One retrieval path | **Agentic query routing** — classifies and dispatches |
| No idea if the answer is grounded | Generate and hope | **Corrective RAG** — evaluates retrieval, re-retrieves if weak |
| "According to the document..." | No attribution | **Inline citations** with source + page links |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Next.js 15 Frontend                      │
│  ┌──────────┐  ┌──────────────┐  ┌───────────┐  ┌───────────┐  │
│  │   Chat   │  │  Documents   │  │Collections│  │ Analytics │  │
│  └────┬─────┘  └──────┬───────┘  └─────┬─────┘  └─────┬─────┘  │
└───────┼───────────────┼─────────────────┼──────────────┼────────┘
        │               │                 │              │
        ▼               ▼                 ▼              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      FastAPI Backend                             │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐    │
│  │                   RAG Pipeline                           │    │
│  │                                                          │    │
│  │  Query ──► Router ──┬──► Hybrid Search ──► Reranker ──►  │    │
│  │                     │       (Dense+BM25)    (Cross-Enc)  │    │
│  │                     │                                     │    │
│  │                     ├──► HyDE (complex queries)           │    │
│  │                     │                                     │    │
│  │                     └──► Direct (simple lookups)          │    │
│  │                                                          │    │
│  │  Retrieved Chunks ──► Grounding Check ──► Generator ──►  │    │
│  │                        (Corrective RAG)   (Streaming +   │    │
│  │                                            Citations)    │    │
│  └─────────────────────────────────────────────────────────┘    │
│                                                                  │
│  ┌────────────┐  ┌──────────────┐  ┌──────────────────────┐    │
│  │  Ingestion │  │  Embeddings  │  │   LLM Providers      │    │
│  │  Pipeline  │  │  (BGE-M3 /   │  │  (Ollama / OpenAI /  │    │
│  │  (PDF/DOCX │  │   OpenAI)    │  │   Anthropic / Local) │    │
│  │   /MD/CSV) │  └──────────────┘  └──────────────────────┘    │
│  └────────────┘                                                  │
└──────────────────────────┬──────────────────────────────────────┘
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
        ┌──────────┐ ┌──────────┐ ┌─────────┐
        │  Qdrant  │ │ Postgres │ │  Redis  │
        │ (vectors)│ │(metadata)│ │ (cache) │
        └──────────┘ └──────────┘ └─────────┘
```

---

## Features

### Core RAG Pipeline
- **Semantic Chunking** — splits documents at natural topic boundaries using embedding similarity, not fixed token counts
- **Hybrid Retrieval** — combines dense vector search (BGE-M3 / OpenAI) with BM25 sparse vectors via Reciprocal Rank Fusion
- **Cross-Encoder Reranking** — re-scores retrieved chunks with a cross-encoder model for precision
- **Maximum Marginal Relevance** — diversifies results to reduce redundancy
- **Streaming Generation** — token-by-token streaming with inline source citations
- **Corrective RAG** — evaluates retrieval quality and re-retrieves with query rewriting when confidence is low
- **HyDE** — Hypothetical Document Embeddings for complex queries that don't match document vocabulary
- **Agentic Query Routing** — classifies queries and dispatches to the optimal retrieval strategy

### Document Management
- **Multi-format ingestion** — PDF, DOCX, TXT, Markdown, HTML, CSV with layout-aware parsing
- **Collections** — organize documents into searchable workspaces
- **Processing pipeline** — real-time progress tracking, metadata extraction, thumbnail generation
- **Document viewer** — preview documents with chunk boundary highlighting

### Application
- **Modern chat UI** — streaming responses, conversation history, source panels
- **Multi-provider LLM support** — OpenAI, Anthropic Claude, Ollama (local), any OpenAI-compatible API
- **Local model support** — run entirely offline with Ollama + local embeddings (tested on RTX 3060)
- **API access** — RESTful API with key management for programmatic use
- **Analytics dashboard** — query patterns, retrieval quality metrics, usage stats
- **Dark/light mode** — system-aware theme switching
- **Responsive design** — works on desktop and tablet

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Frontend** | Next.js 15 (App Router), TypeScript, Tailwind CSS 4, shadcn/ui |
| **Backend** | Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0 |
| **Vector Store** | Qdrant (hybrid dense + sparse) |
| **Database** | PostgreSQL 16 (metadata, users, conversations) |
| **Cache** | Redis 7 (embedding cache, rate limiting) |
| **Embeddings** | BGE-M3 (local multilingual) / OpenAI text-embedding-3-large |
| **Reranking** | Cross-encoder (ms-marco-MiniLM-L-12-v2) |
| **LLM** | OpenAI GPT-4o, Anthropic Claude, Ollama (Llama 3.3, Mistral, etc.) |
| **Document Parsing** | PyMuPDF, python-docx, Unstructured |
| **Infrastructure** | Docker Compose, GitHub Actions CI |

---

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Python 3.12+ (for local development)
- Node.js 20+ (for frontend development)

### 1. Clone and configure

```bash
git clone https://github.com/KhalidMHASNI/cognira.git
cd cognira
cp .env.example .env
# Edit .env with your API keys (or use Ollama for fully local setup)
```

### 2. Start infrastructure

```bash
docker compose up -d qdrant postgres redis
```

### 3. Start the backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
```

### 4. Start the frontend

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) and start uploading documents.

### Fully Local Setup (No API Keys)

```bash
# Install Ollama: https://ollama.ai
ollama pull llama3.3
ollama pull bge-m3

# Set in .env:
# LLM_PROVIDER=ollama
# EMBEDDING_PROVIDER=local
```

---

## Project Structure

```
cognira/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI application
│   │   ├── config.py               # Settings and environment
│   │   ├── api/
│   │   │   └── routes/
│   │   │       ├── chat.py         # Chat / query endpoints
│   │   │       ├── documents.py    # Document upload & management
│   │   │       └── collections.py  # Collection CRUD
│   │   ├── core/
│   │   │   ├── rag/
│   │   │   │   ├── pipeline.py     # Orchestrates the full RAG pipeline
│   │   │   │   ├── chunking.py     # Semantic chunking
│   │   │   │   ├── embeddings.py   # Embedding providers
│   │   │   │   ├── retriever.py    # Hybrid search (dense + sparse)
│   │   │   │   ├── reranker.py     # Cross-encoder reranking
│   │   │   │   ├── router.py       # Agentic query routing
│   │   │   │   └── generator.py    # LLM generation with citations
│   │   │   ├── ingestion/
│   │   │   │   ├── parser.py       # Multi-format document parsing
│   │   │   │   └── processor.py    # Ingestion pipeline orchestrator
│   │   │   └── vectorstore/
│   │   │       └── qdrant.py       # Qdrant client wrapper
│   │   ├── models/
│   │   │   └── schemas.py          # Pydantic models
│   │   └── services/
│   │       ├── document_service.py
│   │       └── chat_service.py
│   ├── tests/
│   ├── alembic/
│   └── pyproject.toml
├── frontend/
│   ├── app/                        # Next.js 15 App Router
│   │   ├── layout.tsx
│   │   ├── page.tsx
│   │   ├── chat/
│   │   ├── documents/
│   │   └── settings/
│   ├── components/
│   │   ├── ui/                     # shadcn/ui components
│   │   ├── chat/
│   │   └── documents/
│   ├── lib/
│   └── package.json
├── docker-compose.yml
├── .env.example
├── .github/workflows/ci.yml
└── README.md
```

---

## Roadmap

### Milestone 1 — Core Platform *(current)*
- [x] Project setup and architecture
- [ ] Semantic chunking engine
- [ ] Hybrid search with Qdrant (dense + BM25)
- [ ] Cross-encoder reranking
- [ ] Streaming chat with citations
- [ ] Document upload (PDF, DOCX, TXT, MD)
- [ ] Basic chat UI with Next.js 15

### Milestone 2 — Advanced Retrieval
- [ ] Agentic query routing
- [ ] HyDE for vocabulary-mismatched queries
- [ ] Corrective RAG (self-reflective retrieval)
- [ ] Parent-child chunk retrieval
- [ ] Multi-document synthesis

### Milestone 3 — Application Features
- [ ] Collection management UI
- [ ] Document viewer with chunk highlighting
- [ ] Conversation history and export
- [ ] Analytics dashboard
- [ ] User authentication

### Milestone 4 — Local & Enterprise
- [ ] Ollama integration for fully local deployment
- [ ] GPU-accelerated embeddings (RTX 3060 tested)
- [ ] API key management
- [ ] Batch document ingestion
- [ ] Evaluation suite (RAGAS metrics)

---

## Configuration

All configuration is via environment variables. See [`.env.example`](.env.example) for the full list.

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_PROVIDER` | `openai` | `openai`, `anthropic`, `ollama` |
| `LLM_MODEL` | `gpt-4o` | Model name for the provider |
| `EMBEDDING_PROVIDER` | `openai` | `openai`, `local` (BGE-M3) |
| `QDRANT_URL` | `http://localhost:6333` | Qdrant connection URL |
| `DATABASE_URL` | `postgresql://...` | PostgreSQL connection string |
| `REDIS_URL` | `redis://localhost:6379` | Redis connection URL |

---

## Contributing

Contributions are welcome! Please read the [Contributing Guide](CONTRIBUTING.md) before submitting a PR.

```bash
# Backend tests
cd backend && pytest

# Frontend lint + type check
cd frontend && npm run lint && npm run typecheck
```

---

## License

MIT License — see [LICENSE](LICENSE) for details.

---

<p align="center">
  Built by <a href="https://github.com/KhalidMHASNI">Khalid MHASNI</a>
</p>
