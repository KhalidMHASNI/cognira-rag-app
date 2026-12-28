import hashlib
import os
import tempfile

# before the app is imported: settings are read once
_dir = tempfile.mkdtemp(prefix="cognira-test-")
os.environ.update(
    DATABASE_URL=f"sqlite+aiosqlite:///{_dir}/test.db",
    UPLOAD_DIR=f"{_dir}/uploads",
    REDIS_URL="redis://127.0.0.1:1",
    LLM_PROVIDER="ollama",
)

import httpx
import pytest
from qdrant_client import AsyncQdrantClient

from app.core import llm
from app.core.auth import create_invite
from app.core.rag import embeddings, reranker
from app.core.vectorstore import qdrant
from app.main import app
from app.models.database import Base
from app.models.db import async_session, engine, init_db
from app.services.seed import seed_default_collection


class FakeEmbeddings(embeddings.EmbeddingProvider):
    """Same text, same vector. Enough to exercise storage and filters."""

    name = "fake"

    async def _embed_raw(self, texts):
        return [[b / 255 + 0.01 for b in hashlib.sha256(t.encode()).digest()] for t in texts]


class FakeRanker:
    def predict(self, pairs):
        return [len(set(q.lower().split()) & set(t.lower().split())) + 1.0 for q, t in pairs]


@pytest.fixture(autouse=True)
async def services(monkeypatch):
    async def no_redis():
        return None

    monkeypatch.setattr(embeddings, "get_redis", no_redis)
    monkeypatch.setattr("app.api.routes.auth.get_redis", no_redis)
    monkeypatch.setattr(embeddings, "_provider", FakeEmbeddings())
    monkeypatch.setattr(reranker, "_model", FakeRanker())
    monkeypatch.setattr(qdrant, "_client", AsyncQdrantClient(":memory:"))
    await init_db()
    async with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(table.delete())
    await seed_default_collection()
    yield
    await engine.dispose()


@pytest.fixture
def model_says(monkeypatch):
    """Set the reply of the language model. Returns the prompts it received."""
    prompts = []

    def set_reply(reply):
        async def stream(messages, max_tokens=0):
            prompts.append(messages[-1]["content"])
            yield reply

        monkeypatch.setattr(llm, "stream", stream)
        return prompts

    return set_reply


@pytest.fixture
async def person():
    """Create an account through an invitation, and return its logged in client."""
    clients = []

    async def create(name, is_admin=False):
        client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test/api"
        )
        clients.append(client)
        async with async_session() as db:
            _, link = await create_invite(db, f"{name}@example.com", is_admin)
        reply = await client.post(
            f"/auth/invites/{link.rsplit('/', 1)[1]}",
            json={"email": "", "name": name, "password": "a long password"},
        )
        assert reply.status_code == 200, reply.text
        client.user_id = reply.json()["id"]
        return client

    yield create
    for client in clients:
        await client.aclose()
