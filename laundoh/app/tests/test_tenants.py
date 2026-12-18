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
from app.models.user import Tenant, User, UserProfile

PASSWORD = "password123"


async def _no_rate_limit(*args, **kwargs):
    return None


async def _begin():
    conn = await engine.connect()
    trans = await conn.begin()
    await conn.execute(delete(UserProfile))
    await conn.execute(delete(User).where(User.is_superadmin.is_(False)))
    await conn.execute(delete(Tenant))
    await conn.execute(delete(User))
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
    email = f"admin-{uuid.uuid4()}@example.com"
    user = _run(client, create_superadmin, email, PASSWORD)
    return user, _login(client, email)


def _create_tenant(client, headers, slug, tenant_type="standard"):
    return client.post(
        "/admin/tenants",
        headers=headers,
        json={"name": slug.title(), "slug": slug, "type": tenant_type},
    )


def _register(client, email):
    return client.post("/user/register", json={"email": email, "password": PASSWORD})


def test_register_without_default_tenant_asks_to_contact_admin(client):
    response = _register(client, "user@example.com")

    assert response.status_code == 503
    assert response.json()["detail"] == "Please contact admin"


def test_superadmin_creates_default_tenant(client, superadmin):
    admin, headers = superadmin

    response = _create_tenant(client, headers, "acme", "default")

    assert response.status_code == 201
    body = response.json()
    assert body["type"] == "default"
    assert body["created_by_id"] == str(admin.id)


def test_second_default_tenant_is_rejected(client, superadmin):
    _, headers = superadmin
    _create_tenant(client, headers, "acme", "default")

    response = _create_tenant(client, headers, "other", "default")

    assert response.status_code == 409
    assert response.json()["detail"] == "A default tenant already exists"


def test_duplicate_slug_is_rejected(client, superadmin):
    _, headers = superadmin
    _create_tenant(client, headers, "acme")

    response = client.post(
        "/admin/tenants", headers=headers, json={"name": "Other", "slug": "acme"}
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "A tenant with this slug already exists"


def test_duplicate_name_is_rejected(client, superadmin):
    _, headers = superadmin
    _create_tenant(client, headers, "acme")

    response = client.post(
        "/admin/tenants", headers=headers, json={"name": "Acme", "slug": "acme-2"}
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "A tenant with this name already exists"


def test_tenant_name_is_stored_lowercase(client, superadmin):
    _, headers = superadmin

    response = client.post(
        "/admin/tenants", headers=headers, json={"name": "Acme Bank", "slug": "acme"}
    )

    assert response.json()["name"] == "acme bank"


def test_superadmin_lists_tenants(client, superadmin):
    _, headers = superadmin
    _create_tenant(client, headers, "acme", "default")
    _create_tenant(client, headers, "other")

    response = client.get("/admin/tenants", headers=headers)

    assert [tenant["slug"] for tenant in response.json()] == ["acme", "other"]


def test_member_cannot_manage_tenants(client, superadmin):
    _, headers = superadmin
    _create_tenant(client, headers, "acme", "default")
    _register(client, "user@example.com")
    member_headers = _login(client, "user@example.com")

    assert _create_tenant(client, member_headers, "other").status_code == 403
    assert client.get("/admin/tenants", headers=member_headers).status_code == 403


def test_new_user_joins_default_tenant_as_member(client, superadmin):
    _, headers = superadmin
    _create_tenant(client, headers, "acme", "default")

    response = _register(client, "user@example.com")
    profile = client.get("/user/profile", headers=_login(client, "user@example.com"))

    assert response.status_code == 201
    assert uuid.UUID(response.json()["id"])
    data = profile.json()["data"]
    assert data["role"] == "member"
    assert data["is_superadmin"] is False
    assert data["tenant"]["slug"] == "acme"


def test_superadmin_has_no_tenant(client, superadmin):
    _, headers = superadmin

    data = client.get("/user/profile", headers=headers).json()["data"]

    assert data["is_superadmin"] is True
    assert data["tenant"] is None


def test_create_superadmin_rejects_existing_email(client, superadmin):
    admin, _ = superadmin

    with pytest.raises(ValueError, match="already exists"):
        _run(client, create_superadmin, admin.email, PASSWORD)


async def _insert_second_default(session, admin_id):
    session.add(Tenant(name="a", slug="a", type="default", created_by_id=admin_id))
    await session.commit()
    session.add(Tenant(name="b", slug="b", type="default", created_by_id=admin_id))
    await session.commit()


async def _insert_user_without_tenant(session):
    session.add(User(email="no-tenant@example.com", password="x"))
    await session.commit()


async def _insert_tenant_with_bad_type(session, admin_id):
    session.add(Tenant(name="a", slug="a", type="premium", created_by_id=admin_id))
    await session.commit()


def test_database_allows_only_one_default_tenant(client, superadmin):
    admin, _ = superadmin

    with pytest.raises(IntegrityError, match="uq_tenant_single_default"):
        _run(client, _insert_second_default, admin.id)


def test_database_requires_tenant_for_non_superadmin(client):
    with pytest.raises(IntegrityError, match="ck_user_tenant_required"):
        _run(client, _insert_user_without_tenant)


async def _insert_duplicate_name(session, admin_id):
    session.add(Tenant(name="acme", slug="a", created_by_id=admin_id))
    await session.commit()
    session.add(Tenant(name="acme", slug="b", created_by_id=admin_id))
    await session.commit()


def test_database_rejects_duplicate_tenant_name(client, superadmin):
    admin, _ = superadmin

    with pytest.raises(IntegrityError, match="uq_tenant_name"):
        _run(client, _insert_duplicate_name, admin.id)


def test_database_rejects_unknown_tenant_type(client, superadmin):
    admin, _ = superadmin

    with pytest.raises(IntegrityError, match="ck_tenant_type"):
        _run(client, _insert_tenant_with_bad_type, admin.id)


async def _insert_uppercase_name(session, admin_id):
    session.add(Tenant(name="Acme", slug="a", created_by_id=admin_id))
    await session.commit()


def test_database_rejects_uppercase_tenant_name(client, superadmin):
    admin, _ = superadmin

    with pytest.raises(IntegrityError, match="ck_tenant_name_lowercase"):
        _run(client, _insert_uppercase_name, admin.id)
