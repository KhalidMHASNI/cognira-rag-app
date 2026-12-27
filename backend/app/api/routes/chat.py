"""Chat endpoints — query the RAG pipeline."""

from __future__ import annotations

import json

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.core.rag.pipeline import query, query_stream
from app.models.schemas import ChatRequest, ChatResponse

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse:
    return await query(request)


@router.post("/stream")
async def chat_stream(request: ChatRequest) -> StreamingResponse:
    async def event_generator():
        async for event in query_stream(request):
            yield f"data: {json.dumps(event)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
