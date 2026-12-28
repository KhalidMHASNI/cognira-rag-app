"""Collection management: private by default, shared with chosen people or the whole team."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import can_manage, current_user, open_collection, visible_to
from app.core.ingestion.storage import delete_file
from app.core.vectorstore.qdrant import delete_collection_vectors
from app.models.database import Collection as CollectionModel
from app.models.database import CollectionMember, Conversation, Document, User
from app.models.db import get_db
from app.models.schemas import Collection, CollectionCreate

router = APIRouter(prefix="/collections", tags=["collections"])


class Access(BaseModel):
    is_team: bool = False
    user_ids: list[str] = []


def _out(model: CollectionModel, user: User, documents: int = 0, members: int = 0) -> Collection:
    return Collection(
        id=model.id, name=model.name, description=model.description, created_at=model.created_at,
        document_count=documents, is_team=model.is_team, is_shared=members > 0,
        can_manage=can_manage(user, model),
    )


async def _managed(db: AsyncSession, user: User, collection_id: str) -> CollectionModel:
    collection = await open_collection(db, user, collection_id)
    if not can_manage(user, collection):
        raise HTTPException(403, "Only the owner can do this")
    if collection_id == "default":
        raise HTTPException(400, "The team library always stays open to everyone")
    return collection


@router.post("", response_model=Collection)
async def create_collection(
    data: CollectionCreate,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
) -> Collection:
    model = CollectionModel(name=data.name, description=data.description, owner_id=user.id)
    db.add(model)
    await db.commit()
    return _out(model, user)


@router.get("", response_model=list[Collection])
async def list_collections(
    user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> list[Collection]:
    documents = (
        select(func.count(Document.id))
        .where(Document.collection_id == CollectionModel.id)
        .scalar_subquery()
    )
    members = (
        select(func.count(CollectionMember.user_id))
        .where(CollectionMember.collection_id == CollectionModel.id)
        .scalar_subquery()
    )
    rows = await db.execute(
        select(CollectionModel, documents, members)
        .where(visible_to(user))
        .order_by(CollectionModel.created_at)
    )
    return [_out(model, user, docs, shared) for model, docs, shared in rows.all()]


@router.get("/{collection_id}", response_model=Collection)
async def get_collection(
    collection_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> Collection:
    return _out(await open_collection(db, user, collection_id), user)


@router.get("/{collection_id}/access", response_model=Access)
async def get_access(
    collection_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> Access:
    collection = await _managed(db, user, collection_id)
    members = select(CollectionMember.user_id).where(
        CollectionMember.collection_id == collection_id
    )
    return Access(
        is_team=collection.is_team, user_ids=list((await db.execute(members)).scalars())
    )


@router.put("/{collection_id}/access", response_model=Access)
async def set_access(
    collection_id: str,
    data: Access,
    user: User = Depends(current_user),
    db: AsyncSession = Depends(get_db),
) -> Access:
    collection = await _managed(db, user, collection_id)
    wanted = set(data.user_ids) - {collection.owner_id}
    known = set((await db.execute(select(User.id).where(User.id.in_(wanted)))).scalars())
    if wanted - known:
        raise HTTPException(400, "One of these people has no account")
    collection.is_team = data.is_team
    await db.execute(
        delete(CollectionMember).where(CollectionMember.collection_id == collection_id)
    )
    db.add_all(CollectionMember(collection_id=collection_id, user_id=u) for u in known)
    await db.commit()
    return Access(is_team=data.is_team, user_ids=sorted(known))


@router.delete("/{collection_id}")
async def delete_collection(
    collection_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> dict:
    collection = await _managed(db, user, collection_id)
    documents = (
        await db.execute(select(Document).where(Document.collection_id == collection_id))
    ).scalars().all()
    conversations = (
        await db.execute(select(Conversation).where(Conversation.collection_id == collection_id))
    ).scalars().all()

    await delete_collection_vectors(collection_id)
    for row in [*documents, *conversations]:
        await db.delete(row)
    await db.delete(collection)
    await db.commit()
    for document in documents:
        delete_file(document.id)
    return {"deleted": collection_id}
