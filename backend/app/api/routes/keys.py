"""API key management endpoints."""

from __future__ import annotations

import hashlib
import secrets

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.database import ApiKey
from app.models.db import get_db

router = APIRouter(prefix="/keys", tags=["api-keys"])


class KeyCreate(BaseModel):
    name: str


class KeyResponse(BaseModel):
    id: str
    name: str
    key: str
    created_at: str


class KeyInfo(BaseModel):
    id: str
    name: str
    created_at: str
    is_active: bool


def _hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


@router.post("/", response_model=KeyResponse)
async def create_key(data: KeyCreate, db: AsyncSession = Depends(get_db)) -> KeyResponse:
    raw_key = f"cog_{secrets.token_urlsafe(32)}"
    api_key = ApiKey(name=data.name, key_hash=_hash_key(raw_key))
    db.add(api_key)
    await db.commit()
    return KeyResponse(
        id=api_key.id, name=api_key.name, key=raw_key,
        created_at=api_key.created_at.isoformat(),
    )


@router.get("/", response_model=list[KeyInfo])
async def list_keys(db: AsyncSession = Depends(get_db)) -> list[KeyInfo]:
    result = await db.execute(select(ApiKey).order_by(ApiKey.created_at.desc()))
    return [
        KeyInfo(id=k.id, name=k.name, created_at=k.created_at.isoformat(), is_active=k.is_active)
        for k in result.scalars().all()
    ]


@router.delete("/{key_id}")
async def delete_key(key_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    key = await db.get(ApiKey, key_id)
    if not key:
        raise HTTPException(404, "Key not found")
    key.is_active = False
    await db.commit()
    return {"deactivated": key_id}
