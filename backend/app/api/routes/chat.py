"""Chat endpoints: query the RAG pipeline and persist to conversation history."""

from __future__ import annotations

import json
import logging

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import current_user, open_collection
from app.core.rag.pipeline import query, query_stream
from app.models.database import Conversation, Document, Message, User, utcnow
from app.models.db import async_session, get_db
from app.models.schemas import ChatRequest, ChatResponse, DocumentRef

router = APIRouter(prefix="/chat", tags=["chat"])
log = logging.getLogger(__name__)

MAX_COMPARED = 4


async def _authorize(db: AsyncSession, user: User, request: ChatRequest) -> list[DocumentRef]:
    """Check everything the request points to, and return the picked documents."""
    await open_collection(db, user, request.collection_id)
    if request.conversation_id:
        conv = await db.get(Conversation, request.conversation_id)
        if not conv or conv.user_id != user.id or conv.collection_id != request.collection_id:
            raise HTTPException(404, "Conversation not found")
    if request.mode == "compare" and not 2 <= len(set(request.document_ids)) <= MAX_COMPARED:
        raise HTTPException(400, f"Pick 2 to {MAX_COMPARED} documents to compare")
    if not request.document_ids:
        return []
    found = await db.execute(
        select(Document)
        .where(
            Document.id.in_(request.document_ids),
            Document.collection_id == request.collection_id,
            Document.status == "ready",
        )
        .order_by(Document.filename)
    )
    documents = [DocumentRef(id=d.id, filename=d.filename) for d in found.scalars()]
    if len(documents) != len(set(request.document_ids)):
        raise HTTPException(400, "A picked document was deleted or is not ready yet")
    return documents


async def _save(user_id: str, request: ChatRequest, answer: str, sources: list[dict]) -> str:
    async with async_session() as db:
        conv = None
        if request.conversation_id:
            conv = await db.get(Conversation, request.conversation_id)
        if not conv:
            conv = Conversation(
                title=request.query[:80], collection_id=request.collection_id, user_id=user_id
            )
            db.add(conv)
            await db.flush()
        conv.updated_at = utcnow()
        db.add(Message(conversation_id=conv.id, role="user", content=request.query))
        await db.flush()
        db.add(Message(
            conversation_id=conv.id, role="assistant", content=answer,
            sources_json=json.dumps(sources),
        ))
        await db.commit()
        return conv.id


@router.post("", response_model=ChatResponse)
async def chat(
    request: ChatRequest, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> ChatResponse:
    documents = await _authorize(db, user, request)
    response = await query(request, documents)
    response.conversation_id = await _save(
        user.id, request, response.answer, [s.model_dump() for s in response.sources]
    )
    return response


@router.post("/stream")
async def chat_stream(
    request: ChatRequest, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> StreamingResponse:
    documents = await _authorize(db, user, request)
    user_id = user.id

    async def event_generator():
        tokens: list[str] = []
        sources: list[dict] = []
        try:
            async for event in query_stream(request, documents):
                if event["type"] == "token":
                    tokens.append(event["data"])
                elif event["type"] == "sources":
                    sources = event["data"]
                yield f"data: {json.dumps(event)}\n\n"
            conv_id = await _save(user_id, request, "".join(tokens), sources)
        except Exception:
            log.exception("Answering failed")
            yield f"data: {json.dumps({'type': 'error', 'data': None})}\n\n"
            return
        yield f"data: {json.dumps({'type': 'conversation_id', 'data': conv_id})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
