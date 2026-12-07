"""Accounts: signing up and in, and keeping each account's work its own."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core.config import get_settings
from tests.conftest import SQL_MODE


def _upload(client, step_file):
    name, content, mime = step_file
    return client.post("/api/v1/uploads", files={"file": (name, content, mime)})


def test_saved_work_requires_sign_in(anon_client):
    for path in ("/api/v1/uploads", "/api/v1/analyses", "/api/v1/auth/me"):
        response = anon_client.get(path)
        assert response.status_code == 401, path
        assert response.json()["error"]["code"] == "unauthenticated"


def test_public_endpoints_stay_open(anon_client):
    assert anon_client.get("/api/v1/health").status_code == 200
    assert anon_client.get("/api/v1/capabilities").status_code == 200


def test_sign_up_signs_in_and_me_reports_the_account(client):
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "tester@example.com"
    assert "password_hash" not in me.json()


def test_session_cookie_is_http_only(anon_client):
    response = anon_client.post(
        "/api/v1/auth/signup",
        json={"name": "Ada", "email": "ada@example.com", "password": "long-enough-1"},
    )
    assert response.status_code == 201
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=lax" in cookie


def _raw_store_text() -> str:
    """Everything the active backend wrote to disk, as text."""
    settings = get_settings()
    if settings.database_url is not None:
        db_path = settings.database_url.get_secret_value().removeprefix("sqlite:///")
        return Path(db_path).read_bytes().decode("latin-1")
    return settings.db_file.read_text(encoding="utf-8")


def test_password_is_stored_hashed_and_session_token_is_not_stored(client):
    from app.api import deps

    user = deps.get_repository().get_user_by_email("tester@example.com")
    assert user.password_hash.startswith("scrypt$")
    raw = _raw_store_text()
    assert "drafting-table" not in raw
    token = client.cookies.get(get_settings().session_cookie_name)
    assert token and token not in raw


def test_sign_in_and_out(anon_client):
    creds = {"email": "tester@example.com", "password": "drafting-table"}
    assert anon_client.post("/api/v1/auth/login", json=creds).status_code == 200
    assert anon_client.get("/api/v1/auth/me").status_code == 200
    assert anon_client.post("/api/v1/auth/logout").status_code == 204
    assert anon_client.get("/api/v1/auth/me").status_code == 401


def test_email_is_case_insensitive(anon_client):
    creds = {"email": "  Tester@Example.COM ", "password": "drafting-table"}
    assert anon_client.post("/api/v1/auth/login", json=creds).status_code == 200


def test_wrong_password_and_unknown_email_get_the_same_answer(anon_client):
    wrong = anon_client.post(
        "/api/v1/auth/login", json={"email": "tester@example.com", "password": "nope-nope"}
    )
    unknown = anon_client.post(
        "/api/v1/auth/login", json={"email": "nobody@example.com", "password": "nope-nope"}
    )
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_repeated_failures_are_throttled(anon_client):
    creds = {"email": "throttle-me@example.com", "password": "wrong-password"}
    statuses = [anon_client.post("/api/v1/auth/login", json=creds).status_code for _ in range(11)]
    assert statuses[:10] == [401] * 10
    assert statuses[10] == 429


def test_duplicate_email_and_weak_password_are_refused(anon_client):
    dup = anon_client.post(
        "/api/v1/auth/signup",
        json={"name": "Again", "email": "TESTER@example.com", "password": "long-enough-1"},
    )
    assert dup.status_code == 409
    weak = anon_client.post(
        "/api/v1/auth/signup",
        json={"name": "Weak", "email": "weak@example.com", "password": "short"},
    )
    assert weak.status_code == 422


def test_each_account_sees_only_its_own_uploads(client, step_file):
    mine = _upload(client, step_file).json()["id"]

    client.post("/api/v1/auth/logout")
    client.cookies.clear()
    signup = client.post(
        "/api/v1/auth/signup",
        json={"name": "Other", "email": "other@example.com", "password": "another-pass"},
    )
    assert signup.status_code == 201

    assert client.get("/api/v1/uploads").json() == []
    # Someone else's record reads as missing, not forbidden.
    assert client.get(f"/api/v1/uploads/{mine}").status_code == 404
    assert client.delete(f"/api/v1/uploads/{mine}").status_code == 404

    client.post("/api/v1/auth/logout")
    client.post(
        "/api/v1/auth/login", json={"email": "tester@example.com", "password": "drafting-table"}
    )
    assert [u["id"] for u in client.get("/api/v1/uploads").json()] == [mine]


@pytest.mark.skipif(SQL_MODE, reason="Legacy data only ever lived in the JSON store.")
def test_first_account_adopts_work_saved_before_accounts(tmp_path, monkeypatch):
    """A local install that predates accounts keeps its history."""
    from fastapi.testclient import TestClient

    from app.api import deps

    monkeypatch.setenv("AIEDA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AIEDA_AI_PROVIDER", "none")
    get_settings.cache_clear()
    deps.get_repository.cache_clear()
    (tmp_path / "store.json").write_text(
        json.dumps(
            {
                "uploads": {
                    "upl_legacy": {
                        "id": "upl_legacy",
                        "filename": "old.step",
                        "extension": ".step",
                        "format_label": "STEP",
                        "size_bytes": 1,
                        "content_hash": "0" * 64,
                        "storage_key": "upl_legacy.step",
                        "created_at": "2026-01-01T00:00:00Z",
                    }
                },
                "jobs": {},
            }
        ),
        encoding="utf-8",
    )
    from app.main import app

    with TestClient(app) as c:
        c.post(
            "/api/v1/auth/signup",
            json={"name": "First", "email": "first@example.com", "password": "first-pass-1"},
        )
        assert [u["id"] for u in c.get("/api/v1/uploads").json()] == ["upl_legacy"]

    get_settings.cache_clear()
    deps.get_repository.cache_clear()
