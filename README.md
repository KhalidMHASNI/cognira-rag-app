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
| Complex questions need multiple lookups | Single retrieval | **Multi-hop decomposition** — breaks into sub-queries |
| Small chunks lose context | Fixed-size chunks | **Parent-child retrieval** — searches small, returns large |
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
│  │                     ├──► Multi-hop (compound questions)   │    │
│  │                     │                                     │    │
│  │                     └──► Direct (simple lookups)          │    │
│  │                                                          │    │
│  │  Retrieved Chunks ──► Parent Resolution ──► MMR ──►      │    │
│  │                        (expand context)   (diversity)    │    │
│  │                                                          │    │
│  │  ──► Grounding Check ──► Generator (Streaming + Cite) ►  │    │
│  │      (Corrective RAG)                                    │    │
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
- **Semantic Chunking** — splits documents at natural topic boundaries using embedding similarity
- **Hybrid Retrieval** — combines dense vector search with BM25 sparse vectors via Reciprocal Rank Fusion
- **Cross-Encoder Reranking** — re-scores retrieved chunks with `ms-marco-MiniLM-L-12-v2`
- **Maximum Marginal Relevance** — diversifies results to reduce redundancy
- **Parent-Child Chunk Retrieval** — searches on small chunks, returns parent context to the generator
- **Multi-Hop Decomposition** — breaks complex questions into sub-queries and merges results
- **Streaming Generation** — token-by-token streaming with inline source citations
- **Corrective RAG** — evaluates retrieval quality and re-retrieves with query rewriting when confidence is low
- **HyDE** — Hypothetical Document Embeddings for vocabulary-mismatched queries
- **Agentic Query Routing** — classifies queries (simple / complex / multi-hop) and dispatches to the optimal strategy

### Document Management
- **Multi-format ingestion** — PDF, DOCX, TXT, Markdown, HTML, CSV with layout-aware parsing
- **Batch ingestion** — CLI (`python -m app.cli ingest ./docs/`) and multi-file API endpoint
- **Collections** — organize documents into searchable workspaces
- **Background processing** — async ingestion with status tracking

### Application
- **Modern chat UI** — streaming responses, conversation history, source panels
- **Conversation persistence** — browse, load, and continue past conversations
- **Multi-provider LLM support** — OpenAI, Anthropic Claude, Ollama (local)
- **Local model support** — run entirely offline with Ollama + local embeddings
- **API key management** — create/revoke API keys for programmatic access
- **Redis embedding cache** — cached embeddings with configurable TTL
- **Collection analytics** — document/chunk/conversation counts per collection
- **Dark/light mode** — toggle with localStorage persistence
- **Evaluation pipeline** — RAGAS-inspired metrics: faithfulness, answer relevancy, context precision

### Deployment
- **Docker Compose** — single command: `docker compose -f docker-compose.prod.yml up`
- **Production Dockerfiles** — Python 3.12 slim backend, Node 22 Alpine frontend (standalone output)
- **Health checks** — all services have health check endpoints
- **GitHub Actions CI** — ruff lint, pytest, eslint, tsc, build

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Frontend** | Next.js 15 (App Router), TypeScript, Tailwind CSS 4, React 19 |
| **Backend** | Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0 async |
| **Vector Store** | Qdrant (hybrid dense + sparse) |
| **Database** | PostgreSQL 16 (metadata, conversations, API keys) |
| **Cache** | Redis 7 (embedding cache) |
| **Embeddings** | BGE-M3 (local) / OpenAI text-embedding-3-large / Ollama |
| **Reranking** | Cross-encoder (ms-marco-MiniLM-L-12-v2) |
| **LLM** | OpenAI GPT-4o, Anthropic Claude, Ollama (Llama 3.3, etc.) |
| **Document Parsing** | PyMuPDF, python-docx |
| **Infrastructure** | Docker Compose, GitHub Actions CI |

---

## Quick Start

### Prerequisites
- Docker & Docker Compose
- Python 3.12+ (for local development)
- Node.js 20+ (for frontend development)

### Option 1: Docker (recommended)

```bash
git clone https://github.com/KhalidMHASNI/cognira-rag-app.git
cd cognira-rag-app
cp .env.example .env
# Edit .env with your API keys (or use Ollama for fully local setup)
docker compose -f docker-compose.prod.yml up
```

Open [http://localhost:3000](http://localhost:3000) and start uploading documents.

### Option 2: Local Development

```bash
# Start infrastructure
docker compose up -d qdrant postgres redis

# Backend
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
uvicorn app.main:app --reload

# Frontend (new terminal)
cd frontend
npm install
npm run dev
```

### Fully Local Setup (No API Keys)

```bash
# Install Ollama: https://ollama.ai
ollama pull llama3.3
ollama pull bge-m3

# Set in .env:
# LLM_PROVIDER=ollama
# EMBEDDING_PROVIDER=ollama
```

### Batch Ingestion

```bash
cd backend
python -m app.cli ingest ./path/to/documents/ [collection_id]
```

---

## Project Structure

```
cognira-rag-app/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI application
│   │   ├── config.py               # Settings and environment
│   │   ├── cli.py                  # CLI batch ingestion
│   │   ├── api/
│   │   │   ├── middleware.py       # API key authentication
│   │   │   └── routes/
│   │   │       ├── chat.py         # Chat / query endpoints
│   │   │       ├── documents.py    # Document upload & management
│   │   │       ├── collections.py  # Collection CRUD
│   │   │       ├── conversations.py# Conversation history
│   │   │       ├── analytics.py    # Collection statistics
│   │   │       └── keys.py         # API key management
│   │   ├── core/
│   │   │   ├── rag/
│   │   │   │   ├── pipeline.py     # Orchestrates the full RAG pipeline
│   │   │   │   ├── chunking.py     # Semantic chunking
│   │   │   │   ├── embeddings.py   # Embedding providers + Redis cache
│   │   │   │   ├── retriever.py    # Hybrid search + multi-hop + MMR
│   │   │   │   ├── reranker.py     # Cross-encoder reranking
│   │   │   │   ├── router.py       # Agentic query routing
│   │   │   │   └── generator.py    # LLM generation with citations
│   │   │   ├── ingestion/
│   │   │   │   ├── parser.py       # Multi-format document parsing
│   │   │   │   └── processor.py    # Ingestion pipeline + parent chunks
│   │   │   ├── evaluation/
│   │   │   │   ├── metrics.py      # RAGAS-inspired evaluation metrics
│   │   │   │   └── runner.py       # Evaluation runner
│   │   │   └── vectorstore/
│   │   │       └── qdrant.py       # Qdrant client wrapper
│   │   ├── models/
│   │   │   ├── database.py         # SQLAlchemy models
│   │   │   ├── db.py               # Async engine / session
│   │   │   └── schemas.py          # Pydantic models
│   │   └── services/
│   │       └── seed.py             # Default collection seeder
│   ├── evaluate.py                 # CLI evaluation entry point
│   ├── Dockerfile
│   └── pyproject.toml
├── frontend/
│   ├── app/                        # Next.js 15 App Router
│   │   ├── layout.tsx
│   │   ├── page.tsx
│   │   └── globals.css
│   ├── components/
│   │   ├── chat/
│   │   │   ├── chat-panel.tsx
│   │   │   ├── chat-input.tsx
│   │   │   └── message.tsx
│   │   ├── documents/
│   │   │   └── upload-panel.tsx
│   │   ├── collections/
│   │   │   └── collection-selector.tsx
│   │   ├── conversations/
│   │   │   └── conversation-sidebar.tsx
│   │   ├── analytics/
│   │   │   └── stats-bar.tsx
│   │   ├── theme-toggle.tsx
│   │   └── zellij.tsx              # Mosaic, stars, document colours
│   ├── lib/utils.ts
│   ├── Dockerfile
│   └── package.json
├── docker-compose.yml              # Development infrastructure
├── docker-compose.prod.yml         # Full production stack
├── .env.example
└── README.md
```

---

## Configuration

All configuration is via environment variables. See [`.env.example`](.env.example) for the full list.

| Variable | Default | Description |
|----------|---------|-------------|
| `LLM_PROVIDER` | `openai` | `openai`, `anthropic`, `ollama` |
| `LLM_MODEL` | `gpt-4o` | Model name for the provider |
| `EMBEDDING_PROVIDER` | `openai` | `openai`, `local`, `ollama` |
| `EMBEDDING_MODEL` | `text-embedding-3-large` | Embedding model name |
| `OLLAMA_EMBEDDING_MODEL` | `bge-m3` | Ollama embedding model |
| `QDRANT_URL` | `http://localhost:6333` | Qdrant connection URL |
| `DATABASE_URL` | `postgresql+asyncpg://...` | PostgreSQL connection |
| `REDIS_URL` | `redis://localhost:6379` | Redis connection URL |
| `EMBEDDING_CACHE_TTL` | `86400` | Embedding cache TTL (seconds) |

---

## Evaluation

Run the RAGAS-inspired evaluation pipeline against a JSON test set:

```bash
cd backend
python evaluate.py test_set.json [collection_id]
# Results saved to docs/eval/latest.json
```

Test set format:
```json
[
  {
    "query": "What is semantic chunking?",
    "expected_answer": "Semantic chunking splits documents at topic boundaries...",
    "expected_sources": ["doc1.pdf"]
  }
]
```

---

## Roadmap

- [x] **M1** — Core platform: PostgreSQL persistence, background ingestion, streaming chat with citations
- [x] **M2** — Advanced retrieval: multi-hop, parent-child chunks, MMR diversity, evaluation pipeline
- [x] **M3** — Application features: conversations, collections, analytics, dark/light theme
- [x] **M4** — Deployment: Dockerfiles, API keys, batch ingestion, Redis cache, Ollama embedding support

---

## Contributing

Contributions are welcome! Please open an issue first to discuss changes.

```bash
# Backend lint + tests
cd backend && ruff check . && pytest

# Frontend lint + type check
cd frontend && npx eslint . && npx tsc --noEmit
```

---

## License

MIT License — see [LICENSE](LICENSE) for details.

---

<p align="center">
  Built by <a href="https://github.com/KhalidMHASNI">Khalid MHASNI</a>
</p>
