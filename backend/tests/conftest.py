"""Test fixtures.

Each test gets an isolated data directory, configured through the same
environment variable used in production, so tests exercise the real config path
and never touch developer data.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import os

from app.api import deps
from app.core.config import get_settings

SQL_MODE = os.environ.get("AIEDA_TEST_SQL") == "1"


@pytest.fixture
def client(tmp_path, monkeypatch) -> TestClient:
    monkeypatch.setenv("AIEDA_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("AIEDA_ENVIRONMENT", "test")
    # Never reach a real AI provider from tests. The developer's .env may hold
    # live keys, and without this every design review in a test would wait on
    # the network, spend quota, and pass or fail with the provider's mood.
    # Tests that exercise the agent give it a stub client instead.
    monkeypatch.setenv("AIEDA_AI_PROVIDER", "none")
    # `AIEDA_TEST_SQL=1 pytest` runs the whole suite against the database
    # backends used in hosted deployments, on a throwaway SQLite file.
    if SQL_MODE:
        monkeypatch.setenv("AIEDA_DATABASE_URL", f"sqlite:///{(tmp_path / 'store.db').as_posix()}")

    # These caches are process-wide; clear them so each test rebuilds settings,
    # repository and storage against its own tmp_path.
    get_settings.cache_clear()
    deps.get_repository.cache_clear()
    deps.get_storage.cache_clear()
    deps.get_rate_limiter.cache_clear()

    from app.main import app

    with TestClient(app) as c:
        # Saved work belongs to an account, so the default client is signed
        # in. Tests about signing in itself use `anon_client`.
        signup = c.post(
            "/api/v1/auth/signup",
            json={"name": "Test Engineer", "email": "tester@example.com", "password": "drafting-table"},
        )
        assert signup.status_code == 201, signup.text
        yield c

    get_settings.cache_clear()
    deps.get_repository.cache_clear()
    deps.get_storage.cache_clear()


@pytest.fixture
def anon_client(client) -> TestClient:
    """The same app and data directory, with nobody signed in."""
    client.post("/api/v1/auth/logout")
    client.cookies.clear()
    return client


@pytest.fixture(scope="session")
def cad_files(tmp_path_factory) -> dict[str, Path]:
    """Real STEP/IGES/STL files with known answers, built once per run."""
    pytest.importorskip("OCP", reason="OCCT bindings (cadquery-ocp) not installed")
    from tests.cad_fixtures import build_all

    return build_all(tmp_path_factory.mktemp("cad"))


@pytest.fixture
def step_file(cad_files) -> tuple[str, bytes, str]:
    """A genuine STEP export of the reference plate (see cad_fixtures)."""
    return ("bracket.step", cad_files["plate_step"].read_bytes(), "application/step")


@pytest.fixture
def geometryless_step_file() -> tuple[str, bytes, str]:
    """Structurally valid STEP that contains no shapes at all."""
    content = b"""ISO-10303-21;
HEADER;
FILE_DESCRIPTION((''),'2;1');
FILE_NAME('empty.step','2026-01-01T00:00:00',(''),(''),'','','');
FILE_SCHEMA(('AUTOMOTIVE_DESIGN'));
ENDSEC;
DATA;
ENDSEC;
END-ISO-10303-21;
"""
    return ("empty.step", content, "application/step")
