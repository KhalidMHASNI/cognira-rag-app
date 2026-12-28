"""Maintenance commands: python -m app.cli ingest|reindex"""

from __future__ import annotations

import asyncio
import mimetypes
import sys
from pathlib import Path

from sqlalchemy import select

from app.core.ingestion import storage
from app.core.ingestion.parser import SUPPORTED_EXTENSIONS
from app.core.vectorstore.qdrant import delete_collection_vectors
from app.models.database import Collection, Document
from app.models.db import async_session, init_db
from app.services.seed import seed_default_collection

USAGE = """Usage:
  python -m app.cli ingest <directory> [collection_id]   add every supported file in a directory
  python -m app.cli reindex                              rebuild the search index from the files,
                                                         after a restore or a new embedding model"""


async def ingest_directory(dir_path: str, collection_id: str = "default") -> None:
    source = Path(dir_path)
    if not source.is_dir():
        sys.exit(f"Error: {dir_path} is not a directory")

    await init_db()
    await seed_default_collection()
    async with async_session() as db:
        if not await db.get(Collection, collection_id):
            sys.exit(f"Error: there is no collection with the id {collection_id}")

    files = [f for f in source.rglob("*") if f.suffix.lower() in SUPPORTED_EXTENSIONS]
    print(f"Found {len(files)} documents to ingest")
    for i, path in enumerate(files, 1):
        doc = Document(
            filename=path.name,
            collection_id=collection_id,
            content_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream",
            size_bytes=path.stat().st_size,
            status="processing",
        )
        with open(path, "rb") as f:  # noqa: ASYNC230 - a command, nothing else is waiting
            await storage.save_file(doc, f)
        async with async_session() as db:
            db.add(doc)
            await db.commit()
        print(f"[{i}/{len(files)}] {path.name}: {await storage.process(doc.id)}")


async def reindex() -> None:
    await init_db()
    async with async_session() as db:
        collections = (await db.execute(select(Collection.id))).scalars().all()
        documents = (await db.execute(select(Document.id, Document.filename))).all()
    for collection_id in collections:
        await delete_collection_vectors(collection_id)
    for i, (document_id, filename) in enumerate(documents, 1):
        print(f"[{i}/{len(documents)}] {filename}: {await storage.process(document_id)}")


def main() -> None:
    match sys.argv[1:]:
        case ["ingest", directory, *rest] if len(rest) <= 1:
            asyncio.run(ingest_directory(directory, *rest))
        case ["reindex"]:
            asyncio.run(reindex())
        case _:
            sys.exit(USAGE)


if __name__ == "__main__":
    main()
