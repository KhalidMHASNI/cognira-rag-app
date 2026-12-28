"""Async database engine, session factory and migrations."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, inspect
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings

engine = create_async_engine(settings.database_url, echo=False, pool_pre_ping=True)
async_session = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with async_session() as session:
        yield session


def _migrate(connection: Connection) -> None:
    config = Config()
    config.set_main_option(
        "script_location", str(Path(__file__).resolve().parent.parent / "migrations")
    )
    config.attributes["connection"] = connection
    tables = inspect(connection).get_table_names()
    if "collections" in tables and "alembic_version" not in tables:
        command.stamp(config, "0001")  # created before migrations existed
    command.upgrade(config, "head")


async def init_db() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(_migrate)
