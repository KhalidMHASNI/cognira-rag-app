import httpx
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from app.core.auth import announce_first_admin
from app.main import app
from app.models.database import Base
from app.models.db import _migrate, async_session

PUBLIC = {
    "/api/health",
    "/api/auth/login",
    "/api/auth/logout",
    "/api/auth/invites/{token}",
}


def anonymous():
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test")


async def test_every_other_route_needs_an_account():
    async with anonymous() as client:
        for path, methods in app.openapi()["paths"].items():
            if path in PUBLIC:
                continue
            for method in methods:
                reply = await client.request(method, path.replace("{number}", "1"))
                assert reply.status_code == 401, f"{method} {path} gave {reply.status_code}"


async def test_first_admin_link_works_once(capsys):
    async with async_session() as db:
        await announce_first_admin(db)
        await announce_first_admin(db)  # a restart prints another link
    links = [line for line in capsys.readouterr().out.splitlines() if "/invite/" in line]
    account = {"email": " Boss@Example.com ", "name": "Boss", "password": "a long password"}

    async with anonymous() as client:
        path = f"/api/auth/invites/{links[0].rsplit('/', 1)[1]}"
        reply = await client.post(path, json=account)
        assert reply.json()["is_admin"] and reply.json()["email"] == "boss@example.com"
        for link in links:
            path = f"/api/auth/invites/{link.rsplit('/', 1)[1]}"
            assert (await client.post(path, json=account)).status_code == 404

    async with async_session() as db:
        await announce_first_admin(db)
    assert "/invite/" not in capsys.readouterr().out


async def test_login_and_logout(person):
    ann = await person("ann")
    login = {"email": "ANN@example.com", "password": "a long password"}
    async with anonymous() as client:
        wrong = await client.post("/api/auth/login", json={**login, "password": "nope"})
        unknown = await client.post("/api/auth/login", json={**login, "email": "x@example.com"})
        assert (wrong.status_code, wrong.json()) == (unknown.status_code, unknown.json())

        cookie = (await client.post("/api/auth/login", json=login)).headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=lax" in cookie
        assert (await client.get("/api/auth/me")).json()["name"] == "ann"
        stolen = dict(client.cookies)
        await client.post("/api/auth/logout")
        assert (await client.get("/api/auth/me", cookies=stolen)).status_code == 401
    assert (await ann.get("/auth/me")).status_code == 200


async def test_password_change_ends_other_sessions(person):
    ann = await person("ann")
    change = {"current": "a long password", "new": "another long password"}
    async with anonymous() as other:
        await other.post(
            "/api/auth/login", json={"email": "ann@example.com", "password": change["current"]}
        )
        refused = await ann.post("/auth/password", json={**change, "current": "wrong"})
        assert refused.status_code == 400
        assert (await ann.post("/auth/password", json=change)).status_code == 204
        assert (await ann.get("/auth/me")).status_code == 200
        assert (await other.get("/api/auth/me")).status_code == 401


async def test_reset_link_sets_a_new_password(person):
    boss, ann = await person("boss", is_admin=True), await person("ann")
    url = f"/users/{ann.user_id}/reset-link"
    assert (await ann.post(url)).status_code == 403
    token = (await boss.post(url)).json()["link"].rsplit("/", 1)[1]
    account = {"email": "boss@example.com", "name": "Mallory", "password": "a brand new one"}
    async with anonymous() as client:
        invite = (await client.get(f"/api/auth/invites/{token}")).json()
        assert invite == {"email": "ann@example.com", "name": "ann"}
        reset = (await client.post(f"/api/auth/invites/{token}", json=account)).json()
        # the address comes from the link, never from the form
        assert (reset["id"], reset["name"], reset["is_admin"]) == (ann.user_id, "ann", False)
    assert (await ann.get("/auth/me")).status_code == 401


async def test_only_admins_manage_people(person):
    boss, ann = await person("boss", is_admin=True), await person("ann")
    assert (await ann.post("/invites", json={"email": "x@example.com"})).status_code == 403
    assert (await ann.patch(f"/users/{ann.user_id}", json={"is_admin": True})).status_code == 403
    assert (await ann.get("/status")).status_code == 403

    invite = (await boss.post("/invites", json={"email": "New@example.com"})).json()
    assert invite["email"] == "new@example.com" and "/invite/" in invite["link"]
    assert [i["email"] for i in (await boss.get("/invites")).json()] == ["new@example.com"]

    for change in ({"is_admin": False}, {"is_active": False}):
        assert (await boss.patch(f"/users/{boss.user_id}", json=change)).status_code == 400
    assert (await boss.get("/invites")).status_code == 200


async def test_deactivated_person_loses_every_way_in(person):
    boss, ann = await person("boss", is_admin=True), await person("ann")
    raw = (await ann.post("/keys", json={"name": "script"})).json()["key"]
    async with anonymous() as script:
        script.headers["Authorization"] = f"Bearer {raw}"
        assert (await script.get("/api/auth/me")).json()["name"] == "ann"
        await boss.patch(f"/users/{ann.user_id}", json={"is_active": False})
        assert (await script.get("/api/auth/me")).status_code == 401
    assert (await ann.get("/auth/me")).status_code == 401
    login = {"email": "ann@example.com", "password": "a long password"}
    assert (await ann.post("/auth/login", json=login)).status_code == 401


def test_migrations_match_the_models_and_keep_old_data(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/old.db")
    with engine.begin() as conn:
        _migrate(conn)
        # back to a database from before migrations: the first tables only, with data
        for table in reversed(inspect(conn).get_table_names()):
            conn.execute(text(f"DROP TABLE {table}"))
    with engine.begin() as conn:
        conn.execute(text(
            "CREATE TABLE collections (id VARCHAR(36) NOT NULL PRIMARY KEY, name VARCHAR(255) NOT NULL, "
            "description TEXT NOT NULL, created_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL)"
        ))
        for table, columns in {
            "documents": "filename VARCHAR(512) NOT NULL, collection_id VARCHAR(36) NOT NULL "
            "REFERENCES collections(id), content_type VARCHAR(128) NOT NULL, "
            "size_bytes INTEGER NOT NULL, num_chunks INTEGER NOT NULL, status VARCHAR(32) NOT NULL",
            "conversations": "title VARCHAR(512) NOT NULL, collection_id VARCHAR(36) NOT NULL, "
            "updated_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL",
            "messages": "conversation_id VARCHAR(36) NOT NULL REFERENCES conversations(id), "
            "role VARCHAR(16) NOT NULL, content TEXT NOT NULL, sources_json TEXT NOT NULL",
            "api_keys": "name VARCHAR(255) NOT NULL, key_hash VARCHAR(64) NOT NULL, "
            "is_active BOOLEAN NOT NULL",
        }.items():
            conn.execute(text(
                f"CREATE TABLE {table} (id VARCHAR(36) NOT NULL PRIMARY KEY, {columns}, "
                "created_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL)"
            ))
        conn.execute(text("CREATE UNIQUE INDEX ix_api_keys_key_hash ON api_keys (key_hash)"))
        conn.execute(text("INSERT INTO collections (id, name, description) VALUES ('c', 'n', '')"))
        _migrate(conn)
        assert conn.execute(text("SELECT name, is_team FROM collections")).one() == ("n", 1)
        assert compare_metadata(MigrationContext.configure(conn), Base.metadata) == []
    engine.dispose()
