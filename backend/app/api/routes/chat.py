"""Chat endpoints — query the RAG pipeline and persist to conversation history."""

from __future__ import annotations

import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.core.rag.pipeline import query, query_stream
from app.models.database import Conversation, Message
from app.models.db import async_session
from app.models.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/chat", tags=["chat"])


async def _save_to_conversation(request: ChatRequest, response: ChatResponse) -> str:
    async with async_session() as db:
        conv_id = request.conversation_id
        if conv_id:
            conv = await db.get(Conversation, conv_id)
        else:
            conv = None

        if not conv:
            title = request.query[:80] if request.query else "New conversation"
            conv = Conversation(title=title, collection_id=request.collection_id)
            db.add(conv)
            await db.flush()

        db.add(Message(conversation_id=conv.id, role="user", content=request.query))
        db.add(Message(
            conversation_id=conv.id, role="assistant", content=response.answer,
            sources_json=json.dumps([s.model_dump() for s in response.sources]),
        ))
        await db.commit()
        return conv.id


@router.post("/", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    response = await query(request)
    conv_id = await _save_to_conversation(request, response)
    response.conversation_id = conv_id
    return response


@router.post("/stream")
async def chat_stream(request: ChatRequest) -> StreamingResponse:
    collected_tokens: list[str] = []
    collected_sources: list[dict] = []

    async def event_generator():
        async for event in query_stream(request):
            if event["type"] == "token":
                collected_tokens.append(event["data"])
            elif event["type"] == "sources":
                collected_sources.extend(event["data"])
            yield f"data: {json.dumps(event)}\n\n"

        # persist after streaming completes
        from app.models.schemas import ChatResponse, Source
        answer = "".join(collected_tokens)
        sources = [Source(**s) for s in collected_sources]
        response = ChatResponse(
            answer=answer, sources=sources,
            conversation_id=request.conversation_id or "",
        )
        conv_id = await _save_to_conversation(request, response)
        yield f"data: {json.dumps({'type': 'conversation_id', 'data': conv_id})}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
