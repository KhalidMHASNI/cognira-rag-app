import inspect
import subprocess
import sys
from types import SimpleNamespace

import pytest

from app import cli
from app.api.routes import collections, documents
from app.core.rag.chunking import semantic_chunk
from app.core.rag.router import route_query
from app.main import app
from app.models.schemas import CollectionCreate, QueryRoute


async def test_health_route_is_registered():
    assert app.url_path_for("health") == "/api/health"


def test_routes_have_no_trailing_slash():
    # Next.js strips it, and FastAPI would then redirect the browser to the internal host
    assert [path for path in app.openapi()["paths"] if path.endswith("/")] == []


async def test_route_query():
    assert await route_query("what is RAG") == QueryRoute.SIMPLE
    assert await route_query("explain how the hybrid search ranking works") == QueryRoute.HYDE
    assert await route_query("who wrote this? and when was it published?") == QueryRoute.MULTI_HOP


async def test_semantic_chunk_splits_on_topic_change():
    async def embed(windows):
        return [[1.0, 0.0] if "cat" in w else [0.0, 1.0] for w in windows]

    cats = "The cat sat quietly on the warm mat near the old kitchen door. " * 4
    tax = "Income tax returns must be filed before the end of the fiscal year. " * 4
    chunks = await semantic_chunk(cats + tax, embed)

    assert len(chunks) == 2
    assert "tax" not in chunks[0].content
    assert "cat" not in chunks[1].content


def test_sparse_vector_is_stable_across_processes():
    code = (
        "from app.core.vectorstore.qdrant import _build_sparse_vector;"
        "print(_build_sparse_vector('hybrid search بصيرة'))"
    )
    outputs = {
        subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, check=True
        ).stdout
        for _ in range(2)
    }
    assert len(outputs) == 1


async def test_create_collection_has_id_before_vector_store(monkeypatch):
    seen = []

    async def ensure(collection_id):
        seen.append(collection_id)

    class FakeSession:
        def add(self, model):
            self.model = model

        async def flush(self):
            self.model.id = "new-id"

        async def commit(self):
            self.model.created_at = "2026-01-01T00:00:00"

    monkeypatch.setattr(collections, "ensure_collection", ensure)
    result = await collections.create_collection(CollectionCreate(name="n"), FakeSession())
    assert seen == ["new-id"]
    assert result.id == "new-id"


async def test_cli_ingests_with_the_real_signature(monkeypatch, tmp_path):
    calls = []
    signature = inspect.signature(documents._run_ingestion)

    async def run(*args):
        calls.append(signature.bind(*args).arguments)

    async def noop(*args):
        pass

    class FakeSession:
        async def __aenter__(self):
            return SimpleNamespace(add=lambda doc: None, commit=noop)

        async def __aexit__(self, *exc):
            pass

    monkeypatch.setattr("app.models.db.init_db", noop)
    monkeypatch.setattr("app.models.db.async_session", FakeSession)
    monkeypatch.setattr("app.core.vectorstore.qdrant.ensure_collection", noop)
    monkeypatch.setattr("app.services.seed.seed_default_collection", noop)
    monkeypatch.setattr(documents, "_run_ingestion", run)
    monkeypatch.setattr(cli.settings, "upload_dir", str(tmp_path / "uploads"))
    source = tmp_path / "docs"
    source.mkdir()
    (source / "a.txt").write_text("hello")

    await cli.ingest_directory(str(source))

    assert calls[0]["filename"] == "a.txt"
    assert calls[0]["collection_id"] == "default"


async def test_failed_ingestion_is_recorded(monkeypatch):
    doc = SimpleNamespace(status="processing", num_chunks=0)

    async def broken(*args):
        raise ConnectionError("no embedding server")

    class FakeSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            pass

        async def get(self, model, doc_id):
            return doc

        async def commit(self):
            pass

    monkeypatch.setattr(documents, "ingest_document", broken)
    monkeypatch.setattr("app.models.db.async_session", FakeSession)

    with pytest.raises(ConnectionError):
        await documents._run_ingestion("id", "a.txt", "text/plain", "a.txt", "default")
    assert doc.status == "failed"
