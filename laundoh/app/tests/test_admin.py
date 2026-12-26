import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import user as user_api
from app.cli import create_superadmin
from app.core.config import engine, get_db
from app.main import app
from app.models.ai import Conversation, KnowledgeBase, Message
from app.models.user import User, UserProfile

PASSWORD = "password123"


async def _no_rate_limit(*args, **kwargs):
    return None


async def _begin():
    conn = await engine.connect()
    trans = await conn.begin()
    for model in (Message, Conversation, KnowledgeBase, UserProfile, User):
        await conn.execute(delete(model))
    return conn, trans


async def _end(conn, trans):
    await trans.rollback()
    await conn.close()
    await engine.dispose()


def _session(conn):
    return AsyncSession(
        bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint"
    )


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(user_api, "rate_limit", _no_rate_limit)
    with TestClient(app) as client:
        conn, trans = client.portal.call(_begin)

        async def _test_db():
            async with _session(conn) as session:
                yield session

        app.dependency_overrides[get_db] = _test_db
        client.conn = conn
        try:
            yield client
        finally:
            app.dependency_overrides.clear()
            client.portal.call(_end, conn, trans)


def _run(client, fn, *args):
    async def call():
        async with _session(client.conn) as session:
            return await fn(session, *args)

    return client.portal.call(call)


def _login(client, email):
    response = client.post("/user/token", json={"email": email, "password": PASSWORD})
    return {"Authorization": f"Bearer {response.json()['token']}"}


@pytest.fixture
def superadmin(client):
    email = "root@example.com"
    user = _run(client, create_superadmin, email, PASSWORD)
    return user, _login(client, email)


def _register(client, email):
    return client.post("/user/register", json={"email": email, "password": PASSWORD})


def _set_role(client, headers, user_id, role):
    return client.patch(
        f"/admin/users/{user_id}/role", headers=headers, json={"role": role}
    )


def test_new_user_registers_as_member(client):
    response = _register(client, "user@example.com")
    profile = client.get("/user/profile", headers=_login(client, "user@example.com"))

    assert response.status_code == 201
    assert uuid.UUID(response.json()["id"])
    data = profile.json()["data"]
    assert data["role"] == "member"
    assert data["is_superadmin"] is False


def test_superadmin_profile(client, superadmin):
    _, headers = superadmin

    assert client.get("/user/profile", headers=headers).json()["data"]["is_superadmin"]


def test_second_superadmin_is_rejected(client, superadmin):
    with pytest.raises(ValueError, match="A super-admin already exists"):
        _run(client, create_superadmin, "other@example.com", PASSWORD)


def test_create_superadmin_rejects_existing_email(client):
    _register(client, "user@example.com")

    with pytest.raises(ValueError, match="An account with this email already exists"):
        _run(client, create_superadmin, "user@example.com", PASSWORD)


def test_superadmin_sets_role(client, superadmin):
    _, headers = superadmin
    user_id = _register(client, "user@example.com").json()["id"]

    promoted = _set_role(client, headers, user_id, "admin")
    demoted = _set_role(client, headers, user_id, "member")

    assert promoted.status_code == 200
    assert promoted.json()["role"] == "admin"
    assert demoted.json()["role"] == "member"


def test_only_superadmin_sets_roles(client, superadmin):
    _, root = superadmin
    admin_id = _register(client, "admin@example.com").json()["id"]
    _set_role(client, root, admin_id, "admin")
    member_id = _register(client, "member@example.com").json()["id"]

    for email in ("admin@example.com", "member@example.com"):
        headers = _login(client, email)
        assert _set_role(client, headers, member_id, "admin").status_code == 403


def test_set_role_rejects_bad_requests(client, superadmin):
    admin, headers = superadmin
    user_id = _register(client, "user@example.com").json()["id"]

    assert _set_role(client, headers, user_id, "owner").status_code == 422
    assert _set_role(client, headers, uuid.uuid4(), "admin").status_code == 404
    assert _set_role(client, headers, admin.id, "member").status_code == 409


async def _insert_second_superadmin(session):
    session.add(User(email="other@example.com", password="x", is_superadmin=True))
    await session.commit()


async def _insert_unknown_role(session):
    session.add(User(email="user@example.com", password="x", role="owner"))
    await session.commit()


def test_database_allows_only_one_superadmin(client, superadmin):
    with pytest.raises(IntegrityError, match="uq_user_single_superadmin"):
        _run(client, _insert_second_superadmin)


def test_database_rejects_unknown_role(client):
    with pytest.raises(IntegrityError, match="ck_user_role"):
        _run(client, _insert_unknown_role)
