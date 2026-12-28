"""Cognira — Intelligent RAG Platform."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import analytics, chat, collections, conversations, documents, keys
from app.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    from app.core.vectorstore.qdrant import ensure_collection
    from app.models.db import init_db
    from app.services.seed import seed_default_collection

    await init_db()
    await ensure_collection("default")
    await seed_default_collection()
    yield


app = FastAPI(
    title="Cognira",
    description="Intelligent RAG Platform — Ask your documents anything",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(chat.router, prefix="/api")
app.include_router(documents.router, prefix="/api")
app.include_router(collections.router, prefix="/api")
app.include_router(conversations.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")
app.include_router(keys.router, prefix="/api")


@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}
