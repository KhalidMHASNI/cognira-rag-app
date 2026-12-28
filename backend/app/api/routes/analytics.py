"""Analytics endpoints — basic stats per collection."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import current_user, open_collection
from app.models.database import Conversation, Document, Message, User
from app.models.db import get_db

router = APIRouter(prefix="/analytics", tags=["analytics"])


class CollectionStats(BaseModel):
    collection_id: str
    total_documents: int = 0
    total_chunks: int = 0
    total_conversations: int = 0
    total_messages: int = 0


@router.get("/{collection_id}", response_model=CollectionStats)
async def get_analytics(
    collection_id: str,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
) -> CollectionStats:
    await open_collection(db, user, collection_id)
    doc_result = await db.execute(
        select(
            func.count(Document.id),
            func.coalesce(func.sum(Document.num_chunks), 0),
        ).where(Document.collection_id == collection_id)
    )
    doc_count, chunk_sum = doc_result.one()

    conv_result = await db.execute(
        select(func.count(Conversation.id))
        .where(Conversation.collection_id == collection_id)
    )
    conv_count = conv_result.scalar() or 0

    msg_result = await db.execute(
        select(func.count(Message.id))
        .join(Conversation, Message.conversation_id == Conversation.id)
        .where(Conversation.collection_id == collection_id)
    )
    msg_count = msg_result.scalar() or 0

    return CollectionStats(
        collection_id=collection_id,
        total_documents=doc_count,
        total_chunks=int(chunk_sum),
        total_conversations=conv_count,
        total_messages=msg_count,
    )
