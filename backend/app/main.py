"""Cognira API."""

import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    analytics,
    auth,
    chat,
    collections,
    conversations,
    documents,
    keys,
    status,
)
from app.config import settings
from app.core.auth import announce_first_admin
from app.core.ingestion.storage import resume_interrupted
from app.core.rag.reranker import load_reranker
from app.models.db import async_session, init_db
from app.services.seed import seed_default_collection


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    await seed_default_collection()
    async with async_session() as db:
        await announce_first_admin(db)
    await resume_interrupted()
    # takes seconds, so not during the first question
    threading.Thread(target=load_reranker, daemon=True).start()
    yield


app = FastAPI(
    title="Cognira",
    description="Ask your documents anything",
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

app.include_router(auth.router, prefix="/api")
app.include_router(status.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(documents.router, prefix="/api")
app.include_router(collections.router, prefix="/api")
app.include_router(conversations.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")
app.include_router(keys.router, prefix="/api")


@app.get("/api/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}
