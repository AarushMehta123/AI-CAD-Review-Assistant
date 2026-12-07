"""The database backends used by hosted deployments.

Run against SQLite here. The whole API suite can also run on them with
`AIEDA_TEST_SQL=1 pytest`.
"""

from __future__ import annotations

import io
from datetime import datetime, timedelta, timezone

import pytest

from app.models.domain import AnalysisConfig, AnalysisJob, Session, Upload, User
from app.models.enums import AnalysisModule, ManufacturingProcess
from app.repositories.sql_repo import SqlRepository, make_engine, normalize_database_url
from app.storage.database import DatabaseStorage
from app.storage.local import LocalStorage


@pytest.fixture
def engine(tmp_path):
    eng = make_engine(f"sqlite:///{(tmp_path / 'store.db').as_posix()}")
    yield eng
    eng.dispose()


@pytest.fixture
def repo(engine) -> SqlRepository:
    return SqlRepository(engine)


def _upload(owner_id: str | None, **overrides) -> Upload:
    fields = dict(
        filename="part.step",
        extension=".step",
        format_label="STEP",
        size_bytes=10,
        content_hash="0" * 64,
        storage_key="k.step",
        owner_id=owner_id,
    )
    fields.update(overrides)
    return Upload(**fields)


def _job(upload_id: str, owner_id: str | None) -> AnalysisJob:
    return AnalysisJob(
        upload_id=upload_id,
        owner_id=owner_id,
        name="Test job",
        config=AnalysisConfig(
            material_id="al_6061_t6",
            process=ManufacturingProcess.CNC_MACHINING,
            quantity=1,
            modules=[next(iter(AnalysisModule))],
        ),
    )


def test_postgres_urls_use_psycopg_driver():
    assert normalize_database_url("postgres://u:p@h/db").startswith("postgresql+psycopg://")
    assert normalize_database_url("postgresql://u:p@h/db?sslmode=require") == (
        "postgresql+psycopg://u:p@h/db?sslmode=require"
    )
    assert normalize_database_url("sqlite:///x.db") == "sqlite:///x.db"


def test_host_specific_url_params_are_dropped():
    # Supabase's Vercel integration appends `supa=...`, which libpq rejects.
    assert normalize_database_url(
        "postgres://u:p@h:6543/postgres?sslmode=require&supa=base-pooler.x"
    ) == "postgresql+psycopg://u:p@h:6543/postgres?sslmode=require"
    assert normalize_database_url("postgres://u:p@h/db?pgbouncer=true") == (
        "postgresql+psycopg://u:p@h/db"
    )


def test_marketplace_database_variable_is_read(monkeypatch):
    from app.core.config import Settings

    monkeypatch.delenv("AIEDA_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("POSTGRES_URL", "postgres://u:p@h/db")
    assert Settings(_env_file=None).database_url.get_secret_value() == "postgres://u:p@h/db"


def test_users_and_sessions_round_trip(repo):
    user = repo.add_user(User(email="a@example.com", name="A", password_hash="scrypt$x"))
    assert repo.get_user(user.id).email == "a@example.com"
    assert repo.get_user_by_email("a@example.com").id == user.id
    assert repo.get_user_by_email("nobody@example.com") is None
    assert repo.count_users() == 1

    now = datetime.now(timezone.utc)
    repo.add_session(Session(token_hash="old", user_id=user.id, expires_at=now - timedelta(days=1)))
    repo.add_session(Session(token_hash="live", user_id=user.id, expires_at=now + timedelta(days=1)))
    # Adding a session prunes expired ones.
    assert repo.get_session("old") is None
    assert repo.get_session("live").user_id == user.id
    repo.delete_session("live")
    assert repo.get_session("live") is None


def test_uploads_are_listed_newest_first_and_per_owner(repo):
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    first = repo.add_upload(_upload("usr_a", created_at=base))
    second = repo.add_upload(_upload("usr_a", created_at=base + timedelta(hours=1)))
    repo.add_upload(_upload("usr_b"))

    assert [u.id for u in repo.list_uploads(owner_id="usr_a")] == [second.id, first.id]
    assert len(repo.list_uploads()) == 3
    assert len(repo.list_uploads(limit=1)) == 1

    first.filename = "renamed.step"
    repo.update_upload(first)
    assert repo.get_upload(first.id).filename == "renamed.step"
    assert repo.delete_upload(first.id) is True
    assert repo.delete_upload(first.id) is False


def test_jobs_round_trip_and_adoption(repo):
    upload = repo.add_upload(_upload(None))
    job = repo.add_job(_job(upload.id, None))
    assert repo.adopt_unowned("usr_first") == 2
    assert repo.get_upload(upload.id).owner_id == "usr_first"
    assert [j.id for j in repo.list_jobs(owner_id="usr_first")] == [job.id]
    assert repo.get_job(job.id).config.material_id == "al_6061_t6"


def test_storage_survives_a_wiped_disk(engine, tmp_path):
    store = DatabaseStorage(engine, LocalStorage(tmp_path / "cache-a"))
    assert store.save("upl_1.step", io.BytesIO(b"ISO-10303-21;")) == 13

    # A fresh container: empty local disk, same database.
    fresh = DatabaseStorage(engine, LocalStorage(tmp_path / "cache-b"))
    assert fresh.exists("upl_1.step")
    assert fresh.path("upl_1.step").read_bytes() == b"ISO-10303-21;"

    fresh.delete("upl_1.step")
    assert not DatabaseStorage(engine, LocalStorage(tmp_path / "cache-c")).exists("upl_1.step")


def test_storage_rejects_path_traversal(engine, tmp_path):
    store = DatabaseStorage(engine, LocalStorage(tmp_path / "cache"))
    with pytest.raises(ValueError):
        store.save("../escape.step", io.BytesIO(b"x"))


def test_an_upload_reaches_the_database(engine, repo, tmp_path, step_file):
    """The upload pipeline streams to the working copy; it must also be saved
    to the database, or a restarted container loses the file."""
    from app.core.config import Settings
    from app.services.upload_service import UploadService

    name, content, _ = step_file
    cache = LocalStorage(tmp_path / "cache")
    service = UploadService(repo, DatabaseStorage(engine, cache), Settings(_env_file=None))
    upload = service.create_upload(name, io.BytesIO(content))

    # A new container: empty disk, same database.
    fresh = DatabaseStorage(engine, LocalStorage(tmp_path / "fresh-cache"))
    assert fresh.path(upload.storage_key).read_bytes() == content
