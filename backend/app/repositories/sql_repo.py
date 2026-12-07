"""SQL repository (PostgreSQL in production, SQLite in tests).

Free hosts give the API a disk that is wiped on every restart, so accounts and
saved work live in a database instead. Each table keeps the full Pydantic
record as JSON, plus the few columns that queries filter or sort on. That keeps
this a drop-in replacement for `JsonRepository` with no schema migrations to
maintain while the models are still changing.
"""

from __future__ import annotations

from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy.engine import Engine

from app.models.domain import AnalysisJob, Session, Upload, User

metadata = sa.MetaData()

users = sa.Table(
    "users",
    metadata,
    sa.Column("id", sa.String(64), primary_key=True),
    sa.Column("email", sa.String(320), nullable=False, unique=True, index=True),
    sa.Column("data", sa.JSON, nullable=False),
)

sessions = sa.Table(
    "sessions",
    metadata,
    sa.Column("token_hash", sa.String(128), primary_key=True),
    sa.Column("user_id", sa.String(64), nullable=False, index=True),
    sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False, index=True),
    sa.Column("data", sa.JSON, nullable=False),
)


def _owned_table(name: str) -> sa.Table:
    return sa.Table(
        name,
        metadata,
        sa.Column("id", sa.String(64), primary_key=True),
        sa.Column("owner_id", sa.String(64), nullable=True, index=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, index=True),
        sa.Column("data", sa.JSON, nullable=False),
    )


uploads = _owned_table("uploads")
jobs = _owned_table("jobs")


# Query parameters some hosts add for their own tooling that libpq rejects
# (Supabase's Vercel integration appends `supa=...`, Prisma-style `pgbouncer`).
_FOREIGN_URL_PARAMS = {"supa", "pgbouncer", "connection_limit", "pool_timeout"}


def normalize_database_url(url: str) -> str:
    """Accept the plain `postgres://` URLs hosts hand out; use psycopg 3."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg://" + url[len(prefix) :]
            break
    base, sep, query = url.partition("?")
    if not sep:
        return url
    kept = [
        part
        for part in query.split("&")
        if part and part.split("=", 1)[0] not in _FOREIGN_URL_PARAMS
    ]
    return base + ("?" + "&".join(kept) if kept else "")


def make_engine(url: str) -> Engine:
    url = normalize_database_url(url)
    # Transaction-mode poolers (Supabase on :6543, PgBouncer) cannot keep
    # server-side prepared statements between transactions.
    connect_args = {"prepare_threshold": None} if url.startswith("postgresql+psycopg") else {}
    # Serverless Postgres drops idle connections; check before reuse.
    engine = sa.create_engine(
        url, pool_pre_ping=True, pool_recycle=300, connect_args=connect_args
    )
    metadata.create_all(engine)
    return engine


def _aware(value: datetime) -> datetime:
    """SQLite hands datetimes back without a zone; treat them as UTC."""
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


class SqlRepository:
    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    # --- helpers -----------------------------------------------------------
    def _put(self, table: sa.Table, key_col: str, key: str, values: dict) -> None:
        """Insert or replace one row, the same way on PostgreSQL and SQLite."""
        with self.engine.begin() as conn:
            updated = conn.execute(
                table.update().where(table.c[key_col] == key).values(**values)
            ).rowcount
            if not updated:
                conn.execute(table.insert().values(**{key_col: key, **values}))

    def _get(self, table: sa.Table, key_col: str, key: str) -> dict | None:
        with self.engine.connect() as conn:
            return conn.execute(
                sa.select(table.c.data).where(table.c[key_col] == key)
            ).scalar_one_or_none()

    def _list(self, table: sa.Table, limit: int, owner_id: str | None) -> list[dict]:
        query = sa.select(table.c.data).order_by(table.c.created_at.desc()).limit(limit)
        if owner_id is not None:
            query = query.where(table.c.owner_id == owner_id)
        with self.engine.connect() as conn:
            return list(conn.execute(query).scalars())

    # --- accounts ----------------------------------------------------------
    def add_user(self, user: User) -> User:
        self._put(users, "id", user.id, {"email": user.email, "data": user.model_dump(mode="json")})
        return user

    def get_user(self, user_id: str) -> User | None:
        raw = self._get(users, "id", user_id)
        return User.model_validate(raw) if raw else None

    def get_user_by_email(self, email: str) -> User | None:
        raw = self._get(users, "email", email)
        return User.model_validate(raw) if raw else None

    def count_users(self) -> int:
        with self.engine.connect() as conn:
            return conn.execute(sa.select(sa.func.count()).select_from(users)).scalar_one()

    def add_session(self, session: Session) -> Session:
        with self.engine.begin() as conn:
            # Drop expired sessions while we are writing anyway.
            conn.execute(sessions.delete().where(sessions.c.expires_at <= datetime.now(timezone.utc)))
        self._put(
            sessions,
            "token_hash",
            session.token_hash,
            {
                "user_id": session.user_id,
                "expires_at": _aware(session.expires_at),
                "data": session.model_dump(mode="json"),
            },
        )
        return session

    def get_session(self, token_hash: str) -> Session | None:
        raw = self._get(sessions, "token_hash", token_hash)
        return Session.model_validate(raw) if raw else None

    def delete_session(self, token_hash: str) -> None:
        with self.engine.begin() as conn:
            conn.execute(sessions.delete().where(sessions.c.token_hash == token_hash))

    def adopt_unowned(self, owner_id: str) -> int:
        """Give records made before accounts existed to `owner_id`."""
        count = 0
        with self.engine.begin() as conn:
            for table in (uploads, jobs):
                rows = conn.execute(
                    sa.select(table.c.id, table.c.data).where(table.c.owner_id.is_(None))
                ).all()
                for row_id, data in rows:
                    conn.execute(
                        table.update()
                        .where(table.c.id == row_id)
                        .values(owner_id=owner_id, data={**data, "owner_id": owner_id})
                    )
                    count += 1
        return count

    # --- uploads -----------------------------------------------------------
    def _owned_values(self, record: Upload | AnalysisJob) -> dict:
        return {
            "owner_id": record.owner_id,
            "created_at": _aware(record.created_at),
            "data": record.model_dump(mode="json"),
        }

    def add_upload(self, upload: Upload) -> Upload:
        self._put(uploads, "id", upload.id, self._owned_values(upload))
        return upload

    def get_upload(self, upload_id: str) -> Upload | None:
        raw = self._get(uploads, "id", upload_id)
        return Upload.model_validate(raw) if raw else None

    def list_uploads(self, limit: int = 50, owner_id: str | None = None) -> list[Upload]:
        return [Upload.model_validate(raw) for raw in self._list(uploads, limit, owner_id)]

    def delete_upload(self, upload_id: str) -> bool:
        with self.engine.begin() as conn:
            return bool(conn.execute(uploads.delete().where(uploads.c.id == upload_id)).rowcount)

    def update_upload(self, upload: Upload) -> Upload:
        return self.add_upload(upload)

    # --- jobs --------------------------------------------------------------
    def add_job(self, job: AnalysisJob) -> AnalysisJob:
        self._put(jobs, "id", job.id, self._owned_values(job))
        return job

    def get_job(self, job_id: str) -> AnalysisJob | None:
        raw = self._get(jobs, "id", job_id)
        return AnalysisJob.model_validate(raw) if raw else None

    def list_jobs(self, limit: int = 50, owner_id: str | None = None) -> list[AnalysisJob]:
        return [AnalysisJob.model_validate(raw) for raw in self._list(jobs, limit, owner_id)]

    def update_job(self, job: AnalysisJob) -> AnalysisJob:
        return self.add_job(job)
