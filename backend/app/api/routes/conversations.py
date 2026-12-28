"""Conversation history, sharing and export. A conversation belongs to one person."""

from __future__ import annotations

import asyncio
import json
import re
import secrets
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.auth import current_user, open_collection
from app.core.export import to_docx
from app.models.database import Conversation, User
from app.models.db import get_db
from app.models.schemas import Source

router = APIRouter(tags=["conversations"])


class ConversationSummary(BaseModel):
    id: str
    title: str
    collection_id: str
    created_at: str
    updated_at: str


class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    sources: list[Source] = []
    created_at: str


class ConversationDetail(ConversationSummary):
    messages: list[MessageOut]
    share_token: str | None = None


def _detail(conv: Conversation) -> ConversationDetail:
    return ConversationDetail(
        id=conv.id, title=conv.title, collection_id=conv.collection_id,
        share_token=conv.share_token,
        created_at=conv.created_at.isoformat(), updated_at=conv.updated_at.isoformat(),
        messages=[
            MessageOut(
                id=m.id, role=m.role, content=m.content,
                sources=json.loads(m.sources_json or "[]"),
                created_at=m.created_at.isoformat(),
            )
            for m in conv.messages
        ],
    )


async def _own(db: AsyncSession, user: User, conversation_id: str) -> Conversation:
    result = await db.execute(
        select(Conversation)
        .where(Conversation.id == conversation_id, Conversation.user_id == user.id)
        .options(selectinload(Conversation.messages))
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(404, "Conversation not found")
    return conv


@router.get("/conversations", response_model=list[ConversationSummary])
async def list_conversations(
    collection_id: str = "default",
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ConversationSummary]:
    await open_collection(db, user, collection_id)
    result = await db.execute(
        select(Conversation)
        .where(Conversation.collection_id == collection_id, Conversation.user_id == user.id)
        .order_by(Conversation.updated_at.desc())
        .limit(200)
    )
    return [
        ConversationSummary(
            id=c.id, title=c.title, collection_id=c.collection_id,
            created_at=c.created_at.isoformat(), updated_at=c.updated_at.isoformat(),
        )
        for c in result.scalars()
    ]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
async def get_conversation(
    conversation_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> ConversationDetail:
    return _detail(await _own(db, user, conversation_id))


@router.delete("/conversations/{conversation_id}")
async def delete_conversation(
    conversation_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> dict:
    await db.delete(await _own(db, user, conversation_id))
    await db.commit()
    return {"deleted": conversation_id}


@router.post("/conversations/{conversation_id}/share")
async def share_conversation(
    conversation_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> dict:
    conv = await _own(db, user, conversation_id)
    if not conv.share_token:
        conv.share_token = secrets.token_urlsafe(24)
        await db.commit()
    return {"share_token": conv.share_token}


@router.delete("/conversations/{conversation_id}/share", status_code=204)
async def unshare_conversation(
    conversation_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> None:
    conv = await _own(db, user, conversation_id)
    conv.share_token = None
    await db.commit()


@router.get("/shared/{token}", response_model=ConversationDetail)
async def read_shared(
    token: str, _: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> ConversationDetail:
    """Open to every colleague with the link. An account is still required."""
    result = await db.execute(
        select(Conversation)
        .where(Conversation.share_token == token)
        .options(selectinload(Conversation.messages))
    )
    conv = result.scalar_one_or_none()
    if not conv:
        raise HTTPException(404, "This answer is no longer shared")
    return _detail(conv)


@router.get("/conversations/{conversation_id}/export")
async def export_conversation(
    conversation_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> Response:
    detail = _detail(await _own(db, user, conversation_id))
    content = await asyncio.to_thread(
        to_docx, detail.title, [(m.role, m.content, m.sources) for m in detail.messages]
    )
    name = re.sub(r'[\\/:*?"<>|\s]+', " ", detail.title).strip()[:60] or "Cognira"
    return Response(
        content,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}.docx"},
    )
