"""Conversation history endpoints."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.database import Conversation, Message
from app.models.db import get_db

router = APIRouter(prefix="/conversations", tags=["conversations"])


class ConversationSummary(BaseModel):
    id: str
    title: str
    collection_id: str
    last_message: str = ""
    message_count: int = 0
    created_at: str
    updated_at: str


class ConversationDetail(BaseModel):
    id: str
    title: str
    collection_id: str
    messages: list[MessageOut]
    created_at: str
    updated_at: str


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    sources: list = []
    created_at: str


# forward ref fix
ConversationDetail.model_rebuild()


@router.get("/", response_model=list[ConversationSummary])
async def list_conversations(
    collection_id: str = "default",
    db: AsyncSession = Depends(get_db),
) -> list[ConversationSummary]:
    result = await db.execute(
        select(Conversation)
        .where(Conversation.collection_id == collection_id)
        .options(selectinload(Conversation.messages))
        .order_by(Conversation.updated_at.desc())
    )
    convos = result.scalars().all()
    out = []
    for c in convos:
        last = c.messages[-1].content[:100] if c.messages else ""
        out.append(ConversationSummary(
            id=c.id, title=c.title, collection_id=c.collection_id,
            last_message=last, message_count=len(c.messages),
            created_at=c.created_at.isoformat(), updated_at=c.updated_at.isoformat(),
        ))
    return out


@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
) -> ConversationDetail:
    result = await db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id)
        .options(selectinload(Conversation.messages))
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(404, "Conversation not found")
    messages = [
        MessageOut(
            id=m.id, role=m.role, content=m.content,
            sources=json.loads(m.sources_json) if m.sources_json else [],
            created_at=m.created_at.isoformat(),
        )
        for m in conv.messages
    ]
    return ConversationDetail(
        id=conv.id, title=conv.title, collection_id=conv.collection_id,
        messages=messages,
        created_at=conv.created_at.isoformat(), updated_at=conv.updated_at.isoformat(),
    )


@router.delete("/{conversation_id}")
async def delete_conversation(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
) -> dict:
    conv = await db.get(Conversation, conversation_id)
    if not conv:
        raise HTTPException(404, "Conversation not found")
    await db.delete(conv)
    await db.commit()
    return {"deleted": conversation_id}
