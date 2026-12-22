"""Tests for the integration connector framework (catalog, OAuth flow, sync)."""
import base64
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import app.database as database_module
from app.auth import create_access_token, get_password_hash
from app.database import get_db as db_get_db
from app.integrations import oauth, remote, tokens
from app.main import app, get_db
from app.models import Base, IntegrationConnection, User

engine = create_engine(
    "sqlite:///./test_integrations.db", connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base.metadata.create_all(bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
app.dependency_overrides[db_get_db] = override_get_db

# get_current_user opens its own SessionLocal; point it at the test database
import app.auth as auth_module

auth_module.SessionLocal = TestingSessionLocal

client = TestClient(app)


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}
        self.text = text

    def json(self):
        return self._payload


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


def make_user():
    db = TestingSessionLocal()
    user = User(
        email="integration@test.local",
        hashed_password=get_password_hash("secret12345"),
        full_name="Test User",
        company="Test Co",
        role="manager",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    db.close()
    token = create_access_token(
        data={"sub": user.email}, expires_delta=timedelta(minutes=30)
    )
    return user.id, {"Authorization": f"Bearer {token}"}


def test_catalog_lists_providers_and_honest_status(monkeypatch):
    for env in (
        "PROCORE_CLIENT_ID",
        "PROCORE_CLIENT_SECRET",
        "AUTODESK_CLIENT_ID",
        "AUTODESK_CLIENT_SECRET",
    ):
        monkeypatch.delenv(env, raising=False)
    resp = client.get("/api/v1/integrations/catalog")
    assert resp.status_code == 200
    items = {i["key"]: i for i in resp.json()["integrations"]}
    assert len(items) == 8
    assert items["procore"]["status"] == "needs_credentials"
    assert items["procore"]["missing_env"] == ["PROCORE_CLIENT_ID", "PROCORE_CLIENT_SECRET"]
    assert items["plangrid"]["connectable"] == "autodesk"
    assert items["bluebeam"]["status"] == "unavailable"
    assert items["sage"]["status"] == "partner"
    assert items["primavera"]["status"] == "enterprise"


def test_authorize_requires_login():
    resp = client.get("/api/v1/integrations/procore/authorize")
    assert resp.status_code == 401


def test_authorize_without_credentials_is_503(monkeypatch):
    monkeypatch.delenv("PROCORE_CLIENT_ID", raising=False)
    monkeypatch.delenv("PROCORE_CLIENT_SECRET", raising=False)
    _, headers = make_user()
    resp = client.get("/api/v1/integrations/procore/authorize", headers=headers)
    assert resp.status_code == 503
    assert "PROCORE_CLIENT_ID" in resp.json()["detail"]


def test_unknown_provider_404():
    _, headers = make_user()
    resp = client.get("/api/v1/integrations/nope/authorize", headers=headers)
    assert resp.status_code == 404


def test_plangrid_authorize_uses_autodesk_connector(monkeypatch):
    monkeypatch.setenv("AUTODESK_CLIENT_ID", "cid")
    monkeypatch.setenv("AUTODESK_CLIENT_SECRET", "csecret")
    _, headers = make_user()
    resp = client.get(
        "/api/v1/integrations/plangrid/authorize",
        headers=headers,
        params={"redirect_uri": "https://example.test/cb"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["connectable"] == "autodesk"
    assert body["authorize_url"].startswith(
        "https://developer.api.autodesk.com/authentication/v2/authorize"
    )
    assert "client_id=cid" in body["authorize_url"]


def test_full_procore_connect_and_sync_flow(monkeypatch):
    monkeypatch.setenv("PROCORE_CLIENT_ID", "procore-cid")
    monkeypatch.setenv("PROCORE_CLIENT_SECRET", "procore-secret")
    user_id, headers = make_user()

    posted = {}

    def fake_post(url, data=None, headers=None, timeout=None):
        posted["url"] = url
        posted["data"] = dict(data or {})
        return FakeResponse(
            200,
            {
                "access_token": "AT-PLAINTEXT-SECRET",
                "refresh_token": "RT-PLAINTEXT-SECRET",
                "expires_in": 3600,
                "scope": "read write",
            },
        )

    def fake_get(url, headers=None, params=None, timeout=None):
        assert headers["Authorization"].startswith("Bearer ")
        if url.endswith("/companies"):
            return FakeResponse(200, {"data": [{"id": 4242, "name": "Test Builders"}]})
        if url.endswith("/projects"):
            assert params["company_id"] == "4242"
            return FakeResponse(200, [{"id": 99, "name": "Riverfront Tower", "active": True}])
        return FakeResponse(404, {"error": "unexpected url"})

    monkeypatch.setattr(oauth.requests, "post", fake_post)
    monkeypatch.setattr(remote.requests, "get", fake_get)

    # 1. authorize
    auth = client.get("/api/v1/integrations/procore/authorize", headers=headers)
    assert auth.status_code == 200
    state = auth.json()["state"]

    # 2. callback
    cb = client.get(
        "/api/v1/integrations/procore/callback",
        params={"code": "abc123", "state": state},
    )
    assert cb.status_code == 200, cb.text
    body = cb.json()
    assert body["status"] == "connected"
    assert body["account"] == "Test Builders"
    assert posted["data"]["grant_type"] == "authorization_code"
    assert posted["data"]["client_id"] == "procore-cid"

    # 3. tokens encrypted at rest
    db = TestingSessionLocal()
    row = db.query(IntegrationConnection).filter_by(user_id=user_id, provider="procore").one()
    assert row.access_token != "AT-PLAINTEXT-SECRET"
    assert tokens.decrypt(row.access_token) == "AT-PLAINTEXT-SECRET"
    assert row.external_id == "4242"
    db.close()

    # 4. list connections
    listed = client.get("/api/v1/integrations/connections", headers=headers)
    assert listed.status_code == 200
    assert listed.json()["connections"][0]["provider"] == "procore"
    assert "access_token" not in listed.json()["connections"][0]

    # 5. fetch remote projects
    proj = client.get("/api/v1/integrations/procore/projects", headers=headers)
    assert proj.status_code == 200, proj.text
    assert proj.json()["count"] == 1
    assert proj.json()["projects"][0]["name"] == "Riverfront Tower"

    # 6. force refresh
    ref = client.post("/api/v1/integrations/procore/refresh", headers=headers)
    assert ref.status_code == 200, ref.text
    assert posted["data"]["grant_type"] == "refresh_token"

    # 7. disconnect
    deleted = client.delete("/api/v1/integrations/connections/procore", headers=headers)
    assert deleted.status_code == 200
    again = client.delete("/api/v1/integrations/connections/procore", headers=headers)
    assert again.status_code == 404
    no_conn = client.get("/api/v1/integrations/procore/projects", headers=headers)
    assert no_conn.status_code == 404


def test_callback_rejects_tampered_state(monkeypatch):
    monkeypatch.setenv("PROCORE_CLIENT_ID", "cid")
    monkeypatch.setenv("PROCORE_CLIENT_SECRET", "csecret")
    _, headers = make_user()
    auth = client.get("/api/v1/integrations/procore/authorize", headers=headers)
    state = auth.json()["state"]
    bad = state[:-3] + ("aaa" if not state.endswith("aaa") else "bbb")
    resp = client.get(
        "/api/v1/integrations/procore/callback", params={"code": "x", "state": bad}
    )
    assert resp.status_code == 400


def test_callback_state_cannot_be_replayed_for_other_provider(monkeypatch):
    monkeypatch.setenv("PROCORE_CLIENT_ID", "cid")
    monkeypatch.setenv("PROCORE_CLIENT_SECRET", "csecret")
    monkeypatch.setenv("AUTODESK_CLIENT_ID", "aid")
    monkeypatch.setenv("AUTODESK_CLIENT_SECRET", "asecret")
    _, headers = make_user()
    auth = client.get("/api/v1/integrations/procore/authorize", headers=headers)
    state = auth.json()["state"]
    resp = client.get(
        "/api/v1/integrations/autodesk/callback", params={"code": "x", "state": state}
    )
    assert resp.status_code == 400


def test_vendor_error_param_is_reported():
    resp = client.get(
        "/api/v1/integrations/procore/callback",
        params={"error": "access_denied", "error_description": "user said no"},
    )
    assert resp.status_code == 400
    assert "access_denied" in resp.json()["detail"]


def test_quickbooks_realm_is_captured(monkeypatch):
    monkeypatch.setenv("QUICKBOOKS_CLIENT_ID", "qid")
    monkeypatch.setenv("QUICKBOOKS_CLIENT_SECRET", "qsecret")
    user_id, headers = make_user()

    def fake_post(url, data=None, headers=None, timeout=None):
        assert "oauth.platform.intuit.com" in url
        assert headers["Authorization"].startswith("Basic ")
        decoded = base64.b64decode(headers["Authorization"].split(" ")[1]).decode()
        assert decoded == "qid:qsecret"
        return FakeResponse(200, {"access_token": "qbo-at", "expires_in": 3600})

    def fake_get(url, headers=None, params=None, timeout=None):
        assert "/v3/company/9130345678/companyinfo/" in url
        return FakeResponse(200, {"CompanyInfo": {"Id": "9130345678", "CompanyName": "Acme Build Ltd"}})

    monkeypatch.setattr(oauth.requests, "post", fake_post)
    monkeypatch.setattr(remote.requests, "get", fake_get)

    state = client.get("/api/v1/integrations/quickbooks/authorize", headers=headers).json()["state"]
    cb = client.get(
        "/api/v1/integrations/quickbooks/callback",
        params={"code": "abc", "state": state, "realmId": "9130345678"},
    )
    assert cb.status_code == 200, cb.text
    assert cb.json()["account"] == "QuickBooks company 9130345678"

    proj = client.get("/api/v1/integrations/quickbooks/projects", headers=headers)
    assert proj.status_code == 200, proj.text
    assert proj.json()["projects"][0]["name"] == "Acme Build Ltd"


def test_non_oauth_provider_authorize_is_400(monkeypatch):
    _, headers = make_user()
    resp = client.get("/api/v1/integrations/sage/authorize", headers=headers)
    assert resp.status_code == 400
    assert "partner" in resp.json()["detail"]



def test_redirect_uri_keeps_api_v1_prefix(monkeypatch):
    """Authorize redirect_uri must carry /api/v1 so it matches the callback route."""
    from types import SimpleNamespace
    from app.api import integrations as api

    monkeypatch.delenv("INTEGRATIONS_PUBLIC_BASE_URL", raising=False)
    fake_request = SimpleNamespace(base_url="https://leanaiconstruction.com/")
    assert api._redirect_uri(fake_request, "procore") == (
        "https://leanaiconstruction.com/api/v1/integrations/procore/callback"
    )
    assert api._redirect_uri(None, "autodesk") == (
        "https://leanaiconstruction.com/api/v1/integrations/autodesk/callback"
    )
    monkeypatch.setenv("INTEGRATIONS_PUBLIC_BASE_URL", "https://example.com/api/v1/")
    assert api._redirect_uri(None, "procore") == "https://example.com/api/v1/integrations/procore/callback"
