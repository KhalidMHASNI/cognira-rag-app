"""Collection management endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.vectorstore.qdrant import ensure_collection
from app.models.database import Collection as CollectionModel
from app.models.database import Document
from app.models.db import get_db
from app.models.schemas import Collection, CollectionCreate

router = APIRouter(prefix="/collections", tags=["collections"])


@router.post("", response_model=Collection)
async def create_collection(
    data: CollectionCreate,
    db: AsyncSession = Depends(get_db),
) -> Collection:
    model = CollectionModel(name=data.name, description=data.description)
    db.add(model)
    await db.flush()  # assigns model.id
    await ensure_collection(model.id)
    await db.commit()
    return Collection(id=model.id, name=model.name, description=model.description, created_at=model.created_at)


@router.get("", response_model=list[Collection])
async def list_collections(db: AsyncSession = Depends(get_db)) -> list[Collection]:
    result = await db.execute(
        select(
            CollectionModel,
            func.count(Document.id).label("doc_count"),
        )
        .outerjoin(Document, Document.collection_id == CollectionModel.id)
        .group_by(CollectionModel.id)
        .order_by(CollectionModel.created_at)
    )
    rows = result.all()
    return [
        Collection(
            id=coll.id, name=coll.name, description=coll.description,
            document_count=doc_count, created_at=coll.created_at,
        )
        for coll, doc_count in rows
    ]


@router.get("/{collection_id}", response_model=Collection)
async def get_collection(collection_id: str, db: AsyncSession = Depends(get_db)) -> Collection:
    coll = await db.get(CollectionModel, collection_id)
    if not coll:
        raise HTTPException(404, "Collection not found")
    return Collection(id=coll.id, name=coll.name, description=coll.description, created_at=coll.created_at)


@router.delete("/{collection_id}")
async def delete_collection(collection_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    if collection_id == "default":
        raise HTTPException(400, "Cannot delete the default collection")
    coll = await db.get(CollectionModel, collection_id)
    if not coll:
        raise HTTPException(404, "Collection not found")
    await db.delete(coll)
    await db.commit()
    return {"deleted": collection_id}
