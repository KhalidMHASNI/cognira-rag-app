"""Seed the default collection if it doesn't exist."""

from __future__ import annotations

from sqlalchemy import select

from app.models.database import Collection
from app.models.db import async_session


async def seed_default_collection() -> None:
    async with async_session() as session:
        result = await session.execute(select(Collection).where(Collection.id == "default"))
        if result.scalar_one_or_none() is None:
            session.add(Collection(id="default", name="Default", description="Default collection"))
            await session.commit()
