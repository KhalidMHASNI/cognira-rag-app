"""Live check of every service the app depends on."""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, Depends

from app.config import settings
from app.core import llm
from app.core.auth import admin_user
from app.core.rag.embeddings import get_embedding_provider, get_redis
from app.core.vectorstore.qdrant import get_client

router = APIRouter(prefix="/status", tags=["status"], dependencies=[Depends(admin_user)])
log = logging.getLogger(__name__)


async def _model() -> str:
    if not await llm.complete("Reply with the word ready.", max_tokens=200):
        raise RuntimeError("The model sent an empty reply")
    return settings.llm_model


async def _embeddings() -> str:
    provider = get_embedding_provider()
    # not embed(): a cached vector would hide a server that is down
    vector = (await provider._embed_raw(["ready"]))[0]
    return f"{provider.name.rsplit('/', 1)[-1]}, {len(vector)} dimensions"


async def _search() -> str:
    return f"{len((await (await get_client()).get_collections()).collections)} indexed collections"


async def _cache() -> str:
    if not await get_redis():
        raise RuntimeError("Redis cannot be reached")
    return "Connected"


async def _check(name: str, check) -> dict:
    try:
        return {"name": name, "ok": True, "detail": await asyncio.wait_for(check(), timeout=60)}
    except Exception as e:
        log.exception("Status check failed: %s", name)
        return {"name": name, "ok": False, "detail": f"{type(e).__name__}: {e}"[:300]}


@router.get("")
async def status() -> list[dict]:
    return list(await asyncio.gather(
        _check("Language model", _model),
        _check("Embedding model", _embeddings),
        _check("Search index", _search),
        _check("Cache and login limits", _cache),
    ))
