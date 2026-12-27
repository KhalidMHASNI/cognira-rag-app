"""Collection management endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.core.vectorstore.qdrant import ensure_collection
from app.models.schemas import Collection, CollectionCreate

router = APIRouter(prefix="/collections", tags=["collections"])

# in-memory store — will be replaced with PostgreSQL
_collections: dict[str, Collection] = {
    "default": Collection(id="default", name="Default", description="Default collection"),
}


@router.post("/", response_model=Collection)
async def create_collection(data: CollectionCreate) -> Collection:
    collection = Collection(name=data.name, description=data.description)
    await ensure_collection(collection.id)
    _collections[collection.id] = collection
    return collection


@router.get("/", response_model=list[Collection])
async def list_collections() -> list[Collection]:
    return list(_collections.values())


@router.get("/{collection_id}", response_model=Collection)
async def get_collection(collection_id: str) -> Collection:
    coll = _collections.get(collection_id)
    if not coll:
        raise HTTPException(404, "Collection not found")
    return coll


@router.delete("/{collection_id}")
async def delete_collection(collection_id: str) -> dict:
    if collection_id == "default":
        raise HTTPException(400, "Cannot delete the default collection")
    coll = _collections.pop(collection_id, None)
    if not coll:
        raise HTTPException(404, "Collection not found")
    return {"deleted": collection_id}
