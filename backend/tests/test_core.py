import subprocess
import sys

from app import cli
from app.core.rag.chunking import semantic_chunk
from app.core.rag.router import route_query
from app.main import app
from app.models.schemas import QueryRoute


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


async def test_semantic_chunk_keeps_a_heading_with_its_text():
    async def embed(windows):  # every sentence is its own topic
        return [[float(i == j) for j in range(len(windows))] for i in range(len(windows))]

    text = "Ending the agreement\n" + "Either party may end it with notice in writing. " * 9
    chunks = await semantic_chunk(text, embed)
    assert chunks[0].content.startswith("Ending the agreement Either party")
    assert all(len(c.content) >= 100 for c in chunks)
    assert max(len(c.content) for c in await semantic_chunk("word " * 9000, embed)) < 2200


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


async def test_cli_ingests_a_directory(tmp_path, capsys):
    (tmp_path / "a.txt").write_text("The notice period is three months.", encoding="utf-8")
    (tmp_path / "skip.exe").write_text("x")
    await cli.ingest_directory(str(tmp_path))
    assert "[1/1] a.txt: ready" in capsys.readouterr().out
    await cli.reindex()
    assert "[1/1] a.txt: ready" in capsys.readouterr().out
