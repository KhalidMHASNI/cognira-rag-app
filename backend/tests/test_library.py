import asyncio
import io
import json

import docx
import pymupdf
import pytest

from app.core import llm
from app.core.ingestion import storage
from app.core.rag import embeddings
from app.core.rag.compare import _to_table
from app.models.schemas import DocumentRef


def pdf(*pages):
    doc = pymupdf.open()
    for lines in pages:
        doc.new_page().insert_text((72, 72), lines, fontsize=11)
    return doc.tobytes()


CONTRACT = pdf(
    "This rental agreement is made between the owner and the tenant.",
    "Either party may end this agreement with three months notice.\n"
    "The deposit is returned within thirty days.",
)


async def upload(client, name="contract.pdf", content=CONTRACT, collection="default"):
    reply = await client.post(
        "/documents/upload", files={"file": (name, content)}, data={"collection_id": collection}
    )
    assert reply.status_code == 202, reply.text
    await asyncio.gather(*storage._running)
    return (await client.get(f"/documents/{reply.json()['id']}")).json()


async def ask(client, question, **options):
    lines = (await client.post("/chat/stream", json={"query": question, **options})).text
    events = [json.loads(x[6:]) for x in lines.splitlines() if x.startswith("data: {")]
    return {e["type"]: e["data"] for e in events}


async def test_answer_cites_the_right_page(person, model_says):
    ann = await person("ann")
    prompts = model_says("Three months [1].")
    doc = await upload(ann)
    assert doc["status"] == "ready"

    answer = await ask(ann, "deposit returned within thirty days")
    assert answer["token"] == "Three months [1]."
    assert "[1] contract.pdf (page 2)" in prompts[-1]
    source = answer["sources"][0]
    assert (source["document_id"], source["page"]) == (doc["id"], 2)

    saved = (await ann.get(f"/conversations/{answer['conversation_id']}")).json()
    assert [m["role"] for m in saved["messages"]] == ["user", "assistant"]

    view = (await ann.get(f"/documents/{doc['id']}/view")).json()
    assert view["pages"] == 2
    page = f"/documents/{doc['id']}/pages"
    plain = await ann.get(f"{page}/2")
    marked = await ann.get(f"{page}/2", params={"quote": source["content"]})
    assert plain.content.startswith(b"\x89PNG") and marked.content != plain.content
    assert (await ann.get(f"{page}/3")).status_code == 404


async def test_private_collection_stays_private(person, model_says):
    model_says("Secret [1].")
    boss, ann, bob = await person("boss", is_admin=True), await person("ann"), await person("bob")
    secret = (await ann.post("/collections", json={"name": "Secret"})).json()["id"]
    doc = await upload(ann, collection=secret)
    conversation = (await ask(ann, "What is the notice?", collection_id=secret))["conversation_id"]

    async def reachable(client):
        doc_url, chat = f"/documents/{doc['id']}", {"query": "x", "collection_id": secret}
        replies = [
            await client.get(f"/collections/{secret}"),
            await client.get("/documents", params={"collection_id": secret}),
            await client.get("/conversations", params={"collection_id": secret}),
            await client.get(f"/analytics/{secret}"),
            await client.get(doc_url),
            await client.get(f"{doc_url}/view"),
            await client.get(f"{doc_url}/pages/1"),
            await client.get(f"{doc_url}/file"),
            await client.post("/chat", json=chat),
            await client.post("/chat/stream", json=chat),
        ]
        return {r.status_code for r in replies}

    for outsider in (bob, boss):
        assert await reachable(outsider) == {404}
        assert secret not in [c["id"] for c in (await outsider.get("/collections")).json()]
        assert (await outsider.delete(f"/collections/{secret}")).status_code == 404
        assert (await outsider.delete(f"/documents/{doc['id']}")).status_code == 404
        # a document of another collection cannot be pulled in through an open one
        sneaky = {"query": "x", "document_ids": [doc["id"]]}
        assert (await outsider.post("/chat", json=sneaky)).status_code == 400

    access = {"user_ids": [bob.user_id]}
    assert (await ann.put(f"/collections/{secret}/access", json=access)).status_code == 200
    assert await reachable(bob) == {200}
    # shared documents, not shared conversations or control
    assert (await bob.get(f"/conversations/{conversation}")).status_code == 404
    assert (await bob.put(f"/collections/{secret}/access", json=access)).status_code == 403
    assert (await bob.delete(f"/collections/{secret}")).status_code == 403
    assert (await bob.delete(f"/documents/{doc['id']}")).status_code == 403

    await ann.put(f"/collections/{secret}/access", json={"user_ids": []})
    assert await reachable(bob) == {404}


async def test_deleting_a_collection_removes_everything(person, model_says):
    from app.core.vectorstore.qdrant import collection_exists

    model_says("Yes.")
    ann = await person("ann")
    target = (await ann.post("/collections", json={"name": "Old"})).json()["id"]
    doc = await upload(ann, collection=target)
    conversation = (await ask(ann, "What is the notice?", collection_id=target))["conversation_id"]
    files = f"{doc['id']}.*"
    assert await collection_exists(target)
    assert list(storage.Path(storage.settings.upload_dir).glob(files))

    assert (await ann.delete(f"/collections/{target}")).status_code == 200
    assert not await collection_exists(target)
    assert not list(storage.Path(storage.settings.upload_dir).glob(files))
    assert (await ann.get(f"/conversations/{conversation}")).status_code == 404


async def test_shared_answer(person, model_says):
    model_says("Three months [1].")
    ann, bob = await person("ann"), await person("bob")
    await upload(ann)
    conversation = (await ask(ann, "What is the notice?"))["conversation_id"]
    url = f"/conversations/{conversation}/share"

    assert (await bob.post(url)).status_code == 404
    token = (await ann.post(url)).json()["share_token"]
    assert (await ann.post(url)).json()["share_token"] == token
    assert (await bob.get(f"/shared/{token}")).json()["messages"][1]["content"] == (
        "Three months [1]."
    )
    await ann.delete(url)
    assert (await bob.get(f"/shared/{token}")).status_code == 404


async def test_word_export(person, model_says):
    model_says("**Three months** [1].\n\n- one\n\n| Topic | A |\n| --- | --- |\n| Fee | x \\| y |")
    ann = await person("ann")
    await upload(ann)
    conversation = (await ask(ann, "ما هي مدة الإشعار؟"))["conversation_id"]
    reply = await ann.get(f"/conversations/{conversation}/export")
    doc = docx.Document(io.BytesIO(reply.content))
    text = [p.text for p in doc.paragraphs]
    assert text[0] == "ما هي مدة الإشعار؟" and "Three months [1]." in text and "one" in text
    assert any(line.startswith("[1] contract.pdf, page") for line in text)
    assert [c.text for c in doc.tables[0].rows[1].cells] == ["Fee", "x | y"]


async def test_compare(person, model_says):
    ann = await person("ann")
    first = await upload(ann, "a.txt", b"The notice period is three months.")
    second = await upload(ann, "b.txt", b"The notice period is one month.")
    row = {"topic": "Notice", "cells": ["Three months [1]", "One month [2]"], "verdict": "conflict"}
    model_says("Here you go: " + json.dumps({"rows": [row], "summary": "They differ."}))
    picked = {"mode": "compare", "document_ids": [first["id"], second["id"]]}

    answer = await ask(ann, "Compare a.txt and b.txt", **picked)
    assert "| Notice | Three months [1] | One month [2] | Conflict |" in answer["token"]
    assert [s["document_id"] for s in answer["sources"]] == [first["id"], second["id"]]

    too_few = {"query": "x", "mode": "compare", "document_ids": [first["id"]]}
    assert (await ann.post("/chat", json=too_few)).status_code == 400


def test_compare_drops_citations_of_the_wrong_document():
    docs = [DocumentRef(id="a", filename="a|1.pdf"), DocumentRef(id="b", filename="b.pdf")]
    owner = {1: "a", 2: "b"}
    rows = [
        {"topic": "Fee", "cells": ["10 [2]", "20 [2][9]"], "verdict": "odd"},
        {"topic": "Pets", "cells": ["No [1]", ""], "verdict": "same"},
        {"topic": "Broken", "cells": ["one"], "verdict": "same"},
    ]
    table = _to_table(json.dumps({"rows": rows}), docs, owner).splitlines()
    assert table == [
        "| Topic | a\\|1.pdf | b.pdf | Result |",
        "| --- | --- | --- | --- |",
        "| Fee | 10 | 20 [2] | Different |",
        "| Pets | No [1] | Not mentioned | Not in all |",
    ]
    for unusable in ("sorry", "{}", '{"rows": []}', '{"rows": [1]}', "[1]"):
        assert _to_table(unusable, docs, owner) == ""


async def test_question_limited_to_picked_documents(person, model_says):
    model_says("ok")
    ann = await person("ann")
    first = await upload(ann, "a.txt", b"The notice period is three months.")
    await upload(ann, "b.txt", b"The notice period is one month.")
    answer = await ask(ann, "notice period", document_ids=[first["id"]])
    assert {s["document_id"] for s in answer["sources"]} == {first["id"]}


async def test_upload_refuses_unknown_and_large_files(person, monkeypatch):
    ann = await person("ann")
    for name in ("run.exe", "old.doc", "noextension"):
        reply = await ann.post("/documents/upload", files={"file": (name, b"x")})
        assert reply.status_code == 415
    monkeypatch.setattr(storage.settings, "max_upload_size_mb", 0)
    reply = await ann.post("/documents/upload", files={"file": ("a.txt", b"x")})
    assert reply.status_code == 413


async def test_failed_document_can_be_retried(person, monkeypatch):
    ann = await person("ann")
    working = embeddings._provider

    class Broken:
        async def embed(self, texts):
            raise ConnectionError("no embedding server")

    monkeypatch.setattr(embeddings, "_provider", Broken())
    doc = await upload(ann)
    assert doc["status"] == "failed"

    monkeypatch.setattr(embeddings, "_provider", working)
    await ann.post(f"/documents/{doc['id']}/retry")
    await asyncio.gather(*storage._running)
    assert (await ann.get(f"/documents/{doc['id']}")).json()["status"] == "ready"


async def test_interrupted_document_is_picked_up_after_a_restart(person, monkeypatch):
    ann = await person("ann")
    with monkeypatch.context() as stopped:
        stopped.setattr(storage, "start", lambda document_id: None)  # the server stops here
        doc = await upload(ann)
    assert doc["status"] == "processing"
    await storage.resume_interrupted()
    await asyncio.gather(*storage._running)
    assert (await ann.get(f"/documents/{doc['id']}")).json()["num_chunks"] > 0


async def test_changed_embedding_model_needs_a_reindex(person, monkeypatch, caplog):
    from app import cli

    class Smaller(embeddings.EmbeddingProvider):
        name = "smaller"

        async def _embed_raw(self, texts):
            return [[1.0, 0.5]] * len(texts)

    ann = await person("ann")
    before = embeddings._provider
    await upload(ann, "a.txt", b"The notice period is three months.")
    monkeypatch.setattr(embeddings, "_provider", Smaller())
    assert (await upload(ann, "b.txt", b"One month."))["status"] == "failed"
    assert "app.cli reindex" in caplog.text
    await cli.reindex()
    documents = (await ann.get("/documents")).json()
    assert [d["status"] for d in documents] == ["ready", "ready"]

    # an index without documents is simply replaced
    for d in documents:
        await ann.delete(f"/documents/{d['id']}")
    monkeypatch.setattr(embeddings, "_provider", before)
    assert (await upload(ann))["status"] == "ready"


async def test_pages_are_read_while_others_are_shown():
    from app.core.ingestion import parser, viewer

    path = storage.Path(storage.settings.upload_dir) / "many.pdf"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(pdf(*[f"This is the text of page number {n}." for n in range(1, 31)]))
    work = [asyncio.to_thread(parser.parse_document, path) for _ in range(3)]
    work += [asyncio.to_thread(viewer.render_page, path, n, "This is the text") for n in range(1, 13)]
    results = await asyncio.gather(*work)
    text, starts = results[0]
    assert text[starts[29]:].strip() == "This is the text of page number 30."
    assert all(r == results[0] for r in results[:3]) and all(r[:4] == b"\x89PNG" for r in results[3:])


async def test_model_failure_is_reported(person, monkeypatch):
    async def broken(messages, max_tokens=0):
        raise ConnectionError("no model server")
        yield

    ann = await person("ann")
    await upload(ann)
    monkeypatch.setattr(llm, "stream", broken)
    assert "error" in await ask(ann, "What is the notice period?")
    assert (await ann.get("/conversations")).json() == []


@pytest.mark.parametrize(
    ("tokens", "expected"),
    [
        (["Hel", "lo"], "Hello"),
        (["<th", "ink>plan", "</thi", "nk>\n\nHel", "lo"], "Hello"),
        (["<b>", "Hello"], "<b>Hello"),
        (["<"], "<"),
        (["<think>never finished"], ""),
    ],
)
async def test_reasoning_notes_are_removed(tokens, expected):
    async def source():
        for token in tokens:
            yield token

    assert "".join([t async for t in llm._without_thinking(source())]) == expected
