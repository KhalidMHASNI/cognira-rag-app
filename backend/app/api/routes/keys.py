"""API keys. A key acts as the person who created it."""

from __future__ import annotations

import secrets

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import current_user, hash_token
from app.models.database import ApiKey, User
from app.models.db import get_db

router = APIRouter(prefix="/keys", tags=["api-keys"])


class KeyCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class KeyInfo(BaseModel):
    id: str
    name: str
    created_at: str


class KeyResponse(KeyInfo):
    key: str


@router.post("", response_model=KeyResponse)
async def create_key(
    data: KeyCreate, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> KeyResponse:
    raw = f"cog_{secrets.token_urlsafe(32)}"
    row = ApiKey(name=data.name, key_hash=hash_token(raw), user_id=user.id)
    db.add(row)
    await db.commit()
    return KeyResponse(id=row.id, name=row.name, key=raw, created_at=row.created_at.isoformat())


@router.get("", response_model=list[KeyInfo])
async def list_keys(
    user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> list[KeyInfo]:
    result = await db.execute(
        select(ApiKey)
        .where(ApiKey.user_id == user.id, ApiKey.is_active)
        .order_by(ApiKey.created_at.desc())
    )
    return [
        KeyInfo(id=k.id, name=k.name, created_at=k.created_at.isoformat())
        for k in result.scalars()
    ]


@router.delete("/{key_id}")
async def delete_key(
    key_id: str, user: User = Depends(current_user), db: AsyncSession = Depends(get_db)
) -> dict:
    row = await db.get(ApiKey, key_id)
    if not row or row.user_id != user.id:
        raise HTTPException(404, "Key not found")
    row.is_active = False
    await db.commit()
    return {"deactivated": key_id}
