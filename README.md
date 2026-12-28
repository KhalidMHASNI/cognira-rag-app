<p align="center">
  <img src="docs/assets/cognira-banner.svg" alt="Cognira" width="600"/>
</p>

<h1 align="center">Cognira · بصيرة</h1>

<p align="center">
  <strong>Intelligent RAG Platform: ask your documents anything</strong><br/>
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
  Cognira answers questions from your team's documents, in Arabic, French and English.<br/>
  Every answer cites the exact page, and one click opens the original with the passage highlighted.<br/>
  It runs on your own server, with your own models: Ollama, vLLM, LM Studio, OpenAI or Anthropic.
</p>

---

## Why Cognira?

Most RAG apps do naive fixed-size chunking and single-vector search. That gets you 60% of the way. Cognira implements the techniques that close the remaining 40%:

| Problem | Naive RAG | Cognira |
|---------|-----------|---------|
| Chunk boundaries split sentences | Fixed 512-token windows | **Semantic chunking**, splits on topic shifts |
| Misses keyword-exact matches | Dense vectors only | **Hybrid search**, dense and sparse keyword vectors |
| Top-K has irrelevant noise | Raw cosine similarity | **Multilingual reranking** and MMR diversity |
| Simple queries treated like complex ones | One retrieval path | **Query routing**, picks a strategy for each question |
| Complex questions need multiple lookups | Single retrieval | **Multi-hop decomposition** into smaller questions |
| Small chunks lose context | Fixed-size chunks | **Parent-child retrieval**, searches small, reads large |
| No idea if the answer is grounded | Generate and hope | **Corrective retrieval**, searches again when results are weak |
| "According to the document..." | No attribution | **Citations** that open the exact page, highlighted |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Caddy (HTTPS, one address)                   │
└──────────────────────────────┬──────────────────────────────────┘
                               ▼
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
│  │  + OCR and │  │   OpenAI)    │  │   vLLM / LM Studio / │    │
│  │  page data │  └──────────────┘  │   Anthropic)         │    │
│  └────────────┘                    └──────────────────────┘    │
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

### Answers you can check
- **Source viewer**: a citation opens the original document at the right page, with the passage highlighted
- **Document comparison**: pick 2 to 4 documents and get a table of what is the same, different or in conflict. A citation that points to the wrong document is removed
- **Ask some documents only**: pick them in the library
- **Sharing**: a link for colleagues that you can turn off, Word export, and a clean printed page or PDF

### Documents
- **Formats**: PDF, Word, text, Markdown, HTML, CSV and images
- **Scans and photos**: text recognition in Arabic, French and English
- **Background processing** that continues after a restart, with a retry for documents that failed
- **Bulk import** from a folder, see [Everyday tasks](#everyday-tasks)

### Teams
- **Accounts by invitation**: an admin creates a link and sends it, no mail server needed
- **Private by default**: a collection is visible to its owner until it is shared with chosen people or the whole team. Admins cannot open private collections
- **Private questions**: nobody else sees your conversations unless you share one
- **API keys** for scripts, with the same rights as the person who created them

### Operations
- **One Docker Compose file** with automatic HTTPS
- **Database migrations** at startup, and **daily backups**
- **System check** in Settings that tests the models, the search index and the cache
- **Evaluation**: faithfulness, answer relevancy and context precision on your own test set

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| **Frontend** | Next.js 15 (App Router), TypeScript, Tailwind CSS 4, React 19 |
| **Backend** | Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0 async |
| **Vector Store** | Qdrant (hybrid dense + sparse) |
| **Database** | PostgreSQL 16 (accounts, documents, conversations), Alembic migrations |
| **Cache** | Redis 7 (embedding cache, login limits) |
| **Embeddings** | BGE-M3 (local) / OpenAI text-embedding-3-large / Ollama |
| **Reranking** | Multilingual cross-encoder (mmarco-mMiniLMv2-L12-H384-v1) |
| **LLM** | Ollama, vLLM, LM Studio, OpenAI, Anthropic Claude |
| **Document Parsing** | PyMuPDF, python-docx, Tesseract language data |
| **Infrastructure** | Docker Compose, Caddy, GitHub Actions CI |

---

## Install on a server

You need a Linux server with Docker, 4 GB of memory and 10 GB of disk space, plus a model server or an API key. The models themselves can run on another machine.

**1. Get the code**

```bash
git clone https://github.com/KhalidMHASNI/cognira-rag-app.git
cd cognira-rag-app
```

**2. Create a file named `.env`** in this folder with the address people will open, a password for the database, and one of the model blocks below.

```bash
PUBLIC_URL=https://cognira.example.com
# create it with: openssl rand -hex 24
POSTGRES_PASSWORD=
```

| `PUBLIC_URL` | Use it for |
|--------------|------------|
| `https://cognira.example.com` | A public server. Point the domain to the server and open ports 80 and 443. The certificate is created and renewed for you |
| `https://192.168.1.20` | An office network without a domain. Browsers warn about the certificate |
| `http://localhost` | A test on your own computer |

Ollama:

```bash
LLM_PROVIDER=ollama
LLM_MODEL=llama3.3
OLLAMA_BASE_URL=http://host.docker.internal:11434
EMBEDDING_PROVIDER=ollama
OLLAMA_EMBEDDING_MODEL=bge-m3
```

vLLM (usually port 8000) or LM Studio (port 1234):

```bash
LLM_PROVIDER=openai
LLM_MODEL=the-model-name-your-server-shows
OPENAI_BASE_URL=http://host.docker.internal:1234/v1
OPENAI_API_KEY=not-needed
EMBEDDING_PROVIDER=openai
EMBEDDING_MODEL=the-embedding-model-name
# only if the embeddings run on another server
# EMBEDDING_BASE_URL=http://host.docker.internal:8001/v1
```

`host.docker.internal` is the machine that runs Docker. For a model server elsewhere, write its address instead. The model server must accept connections from the network, for Ollama that is `OLLAMA_HOST=0.0.0.0`. Keep its port closed to the internet.

OpenAI and Anthropic (Anthropic has no embeddings, `local` computes them on your server):

```bash
LLM_PROVIDER=openai            # or anthropic
LLM_MODEL=gpt-4o
OPENAI_API_KEY=                # or ANTHROPIC_API_KEY
EMBEDDING_PROVIDER=openai      # or local
```

**3. Start it and create the first admin**

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml logs backend | grep /invite/
```

Open the printed link and create your account. Then open **Settings**, run the **system check**, and invite your team.

## Everyday tasks

```bash
alias cognira="docker compose -f docker-compose.prod.yml"

# update to the newest version, the database is upgraded at startup
git pull && cognira up -d --build

# import a folder into the team library, or into the collection with this id
cognira run --rm -v /path/to/documents:/import:ro backend python -m app.cli ingest /import [collection_id]

# after a change of the embedding model: read all documents again
cognira exec backend python -m app.cli reindex

# make a backup now
cognira exec backup sh /backup.sh now
```

### Backups

The database and the uploaded files are saved every day in `./backups` and kept for `BACKUP_KEEP_DAYS`. **Copy this folder to another machine**, a backup on the same disk does not survive the loss of that disk. Your `.env` file is not included.

To restore, put the two files of the same date in `./backups`, then:

```bash
STAMP=2026-01-31_0300
cognira stop backend
cognira exec backup sh -c "pg_restore --clean --if-exists -h postgres -U cognira -d cognira /backups/$STAMP.dump"
cognira run --rm --no-deps -u root -v ./backups:/backups:ro backend tar -xzf /backups/$STAMP.uploads.tar.gz -C /app/uploads
cognira start backend
cognira exec backend python -m app.cli reindex
```

## Development

```bash
# databases
docker compose up -d

# backend, reads backend/.env
cd backend
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
uvicorn app.main:app --reload

# frontend, in a new terminal
cd frontend
npm install
npm run dev
```

Text recognition needs the Tesseract language files and `TESSDATA_PREFIX`, see `backend/Dockerfile`.

---

## Project Structure

```
cognira-rag-app/
├── backend/
│   ├── app/
│   │   ├── main.py                 # FastAPI application
│   │   ├── config.py               # Settings and environment
│   │   ├── cli.py                  # Bulk import and reindex
│   │   ├── api/
│   │   │   └── routes/
│   │   │       ├── auth.py         # Login, invitations, people
│   │   │       ├── chat.py         # Chat / query endpoints
│   │   │       ├── documents.py    # Upload, source pages, retry
│   │   │       ├── collections.py  # Collections and who can open them
│   │   │       ├── conversations.py# History, sharing, Word export
│   │   │       ├── analytics.py    # Collection statistics
│   │   │       ├── status.py       # System check
│   │   │       └── keys.py         # API key management
│   │   ├── core/
│   │   │   ├── auth.py             # Passwords, sessions, access rules
│   │   │   ├── llm.py              # One interface for all model providers
│   │   │   ├── export.py           # Word documents
│   │   │   ├── rag/
│   │   │   │   ├── pipeline.py     # Orchestrates the full RAG pipeline
│   │   │   │   ├── chunking.py     # Semantic chunking
│   │   │   │   ├── embeddings.py   # Embedding providers + Redis cache
│   │   │   │   ├── retriever.py    # Hybrid search + multi-hop + MMR
│   │   │   │   ├── reranker.py     # Cross-encoder reranking
│   │   │   │   ├── router.py       # Agentic query routing
│   │   │   │   ├── compare.py      # Document comparison
│   │   │   │   └── generator.py    # LLM generation with citations
│   │   │   ├── ingestion/
│   │   │   │   ├── parser.py       # Text, pages and text recognition
│   │   │   │   ├── viewer.py       # Page images with highlights
│   │   │   │   ├── storage.py      # Files, background work, recovery
│   │   │   │   └── processor.py    # Ingestion pipeline + parent chunks
│   │   │   ├── evaluation/
│   │   │   │   ├── metrics.py      # RAGAS-inspired evaluation metrics
│   │   │   │   └── runner.py       # Evaluation runner
│   │   │   └── vectorstore/
│   │   │       └── qdrant.py       # Qdrant client wrapper
│   │   ├── migrations/             # Database versions (Alembic)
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
│   │   ├── login/, invite/         # Accounts
│   │   ├── settings/               # People, system check, API keys
│   │   ├── shared/                 # Shared answers
│   │   └── globals.css
│   ├── components/
│   │   ├── chat/
│   │   │   ├── chat-panel.tsx
│   │   │   ├── chat-input.tsx
│   │   │   ├── message.tsx
│   │   │   └── share-answer.tsx
│   │   ├── documents/
│   │   │   ├── upload-panel.tsx
│   │   │   └── source-viewer.tsx
│   │   ├── collections/
│   │   │   ├── collection-selector.tsx
│   │   │   └── share-collection.tsx
│   │   ├── conversations/
│   │   │   └── conversation-sidebar.tsx
│   │   ├── analytics/
│   │   │   └── stats-bar.tsx
│   │   ├── theme-toggle.tsx
│   │   └── zellij.tsx              # Mosaic, stars, document colours
│   ├── lib/utils.ts
│   ├── Dockerfile
│   └── package.json
├── deploy/                         # Caddy and backup scripts
├── docker-compose.yml              # Development infrastructure
├── docker-compose.prod.yml         # Full production stack
└── README.md
```

---

## Configuration

Everything is set in `.env`. The names are the ones in [`backend/app/config.py`](backend/app/config.py), in capitals. The most useful ones:

| Variable | Default | Description |
|----------|---------|-------------|
| `PUBLIC_URL` | required | The address people open, without a slash at the end |
| `POSTGRES_PASSWORD` | required | Letters and digits. Fixed at the first start |
| `BACKUP_KEEP_DAYS` | `7` | Days before a backup is deleted |
| `LLM_PROVIDER` | `openai` | `openai` (also vLLM and LM Studio), `ollama`, `anthropic` |
| `LLM_MODEL` | `gpt-4o` | Model name |
| `OPENAI_BASE_URL` | | Address of a vLLM or LM Studio server, ends with `/v1` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Address of the Ollama server |
| `OLLAMA_CONTEXT` | `8192` | Tokens per request. Less memory with a lower value, but long questions are cut |
| `EMBEDDING_PROVIDER` | `openai` | `openai`, `ollama`, `local` |
| `EMBEDDING_MODEL` | `text-embedding-3-large` | Embedding model for `openai` |
| `OLLAMA_EMBEDDING_MODEL` | `bge-m3` | Embedding model for `ollama` |
| `EMBEDDING_BASE_URL` | | Only if it differs from `OPENAI_BASE_URL` |
| `RERANK_MODEL` | `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | Any cross-encoder from Hugging Face |
| `OCR_LANGUAGES` | `eng+fra+ara` | Tesseract languages for scans |
| `MAX_UPLOAD_SIZE_MB` | `50` | Limit for one file |
| `SESSION_DAYS` | `30` | Days before a new login |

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

- [x] **M1**: Core platform: PostgreSQL persistence, background ingestion, streaming chat with citations
- [x] **M2**: Advanced retrieval: multi-hop, parent-child chunks, MMR diversity, evaluation pipeline
- [x] **M3**: Application features: conversations, collections, analytics, dark/light theme
- [x] **M4**: Deployment: Dockerfiles, API keys, batch ingestion, Redis cache, Ollama embedding support
- [x] **M5**: Teams: accounts, private collections, source viewer, comparison, text recognition, sharing, backups, HTTPS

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

MIT License, see [LICENSE](LICENSE) for details.

---

<p align="center">
  Built by <a href="https://github.com/KhalidMHASNI">Khalid MHASNI</a>
</p>
