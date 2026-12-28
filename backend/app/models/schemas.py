from __future__ import annotations

import uuid
from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field


class LLMProvider(StrEnum):
    OPENAI = "openai"
    ANTHROPIC = "anthropic"
    OLLAMA = "ollama"


class EmbeddingProvider(StrEnum):
    OPENAI = "openai"
    LOCAL = "local"


# ── Documents ─────────────────────────────────────────────────


class DocumentUpload(BaseModel):
    collection_id: str = "default"


class DocumentMetadata(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    filename: str
    collection_id: str
    content_type: str
    size_bytes: int
    num_chunks: int = 0
    created_at: datetime = Field(default_factory=datetime.utcnow)
    status: str = "processing"


class Chunk(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    document_id: str
    collection_id: str
    content: str
    metadata: dict = Field(default_factory=dict)
    chunk_index: int = 0
    start_char: int = 0
    end_char: int = 0
    parent_id: str | None = None


# ── Chat ──────────────────────────────────────────────────────


class ChatMessage(BaseModel):
    role: str  # "user" | "assistant"
    content: str
    sources: list[Source] = []


class DocumentRef(BaseModel):
    id: str
    filename: str


class ChatRequest(BaseModel):
    query: str = Field(min_length=1, max_length=8000)
    collection_id: str = "default"
    conversation_id: str | None = None
    history: list[ChatMessage] = []
    # limit the answer to these documents, empty means the whole collection
    document_ids: list[str] = Field(default=[], max_length=50)
    mode: Literal["ask", "compare"] = "ask"
    focus: str = Field(default="", max_length=1000)  # what to compare


class Source(BaseModel):
    document_id: str
    filename: str
    chunk_id: str
    content: str
    score: float
    page: int | None = None


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    conversation_id: str
    retrieval_strategy: str = "hybrid"


# ── Collections ───────────────────────────────────────────────


class CollectionCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str = ""


class Collection(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    description: str = ""
    document_count: int = 0
    is_team: bool = False
    is_shared: bool = False
    can_manage: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)


# ── Retrieval internals ──────────────────────────────────────


class RetrievedChunk(BaseModel):
    chunk: Chunk
    score: float
    retrieval_method: str  # "dense" | "sparse" | "hybrid"


class QueryRoute(StrEnum):
    SIMPLE = "simple"
    COMPLEX = "complex"
    HYDE = "hyde"
    MULTI_HOP = "multi_hop"
