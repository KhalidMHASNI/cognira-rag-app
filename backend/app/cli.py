"""CLI for batch document ingestion: python -m app.cli ingest ./docs/"""

from __future__ import annotations

import asyncio
import sys
import uuid
from pathlib import Path

from app.config import settings

SUPPORTED_EXTENSIONS = {".pdf", ".docx", ".doc", ".txt", ".md", ".csv", ".html"}


async def ingest_directory(dir_path: str, collection_id: str = "default"):
    from app.api.routes.documents import _run_ingestion
    from app.core.vectorstore.qdrant import ensure_collection
    from app.models.database import Document
    from app.models.db import async_session, init_db
    from app.services.seed import seed_default_collection

    await init_db()
    await ensure_collection(collection_id)
    await seed_default_collection()

    source = Path(dir_path)
    if not source.is_dir():
        print(f"Error: {dir_path} is not a directory")
        return

    files = [f for f in source.rglob("*") if f.suffix.lower() in SUPPORTED_EXTENSIONS]
    print(f"Found {len(files)} documents to ingest")

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    for i, file_path in enumerate(files, 1):
        doc_id = str(uuid.uuid4())
        dest = upload_dir / f"{doc_id}{file_path.suffix}"
        dest.write_bytes(file_path.read_bytes())

        async with async_session() as db:
            doc = Document(
                id=doc_id,
                filename=file_path.name,
                collection_id=collection_id,
                content_type="application/octet-stream",
                size_bytes=file_path.stat().st_size,
            )
            db.add(doc)
            await db.commit()

        try:
            await _run_ingestion(
                doc_id, str(dest),
                "application/octet-stream",
                file_path.name, collection_id,
            )
            print(f"[{i}/{len(files)}] {file_path.name} ✓")
        except Exception as e:  # noqa: BLE001 - one bad file must not stop the batch
            print(f"[{i}/{len(files)}] {file_path.name} ✗ — {e}")


def main():
    if len(sys.argv) < 3 or sys.argv[1] != "ingest":
        print("Usage: python -m app.cli ingest <directory> [collection_id]")
        sys.exit(1)

    dir_path = sys.argv[2]
    collection_id = sys.argv[3] if len(sys.argv) > 3 else "default"
    asyncio.run(ingest_directory(dir_path, collection_id))


if __name__ == "__main__":
    main()
