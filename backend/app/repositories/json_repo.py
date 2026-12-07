"""JSON-file repository.

Deliberately simple: Goal 1 needs metadata to survive between the upload
request and the analysis request, and nothing more. It satisfies the same
`Repository` protocol a PostgreSQL/SQLAlchemy implementation will, so the
upgrade path is additive.

Not suitable for multi-process deployment -- a process-local lock only
serialises writes within one worker. That is the trigger to move to Postgres.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from datetime import datetime, timezone

from app.models.domain import AnalysisJob, Session, Upload, User

_EMPTY: dict[str, dict] = {"uploads": {}, "jobs": {}, "users": {}, "sessions": {}}


class JsonRepository:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    # --- low-level ---------------------------------------------------------
    def _read(self) -> dict:
        if not self.path.is_file():
            return json.loads(json.dumps(_EMPTY))
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            # A corrupt store must not take the API down; start clean.
            return json.loads(json.dumps(_EMPTY))
        for key, default in _EMPTY.items():
            data.setdefault(key, dict(default))
        return data

    def _write(self, data: dict) -> None:
        # Write a sibling temp file, then atomically swap it into place, so a
        # crash mid-write cannot leave a truncated store behind.
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        os.replace(tmp, self.path)

    # --- accounts ----------------------------------------------------------
    def add_user(self, user: User) -> User:
        with self._lock:
            data = self._read()
            data["users"][user.id] = user.model_dump(mode="json")
            self._write(data)
        return user

    def get_user(self, user_id: str) -> User | None:
        raw = self._read()["users"].get(user_id)
        return User.model_validate(raw) if raw else None

    def get_user_by_email(self, email: str) -> User | None:
        for raw in self._read()["users"].values():
            if raw.get("email") == email:
                return User.model_validate(raw)
        return None

    def count_users(self) -> int:
        return len(self._read()["users"])

    def add_session(self, session: Session) -> Session:
        with self._lock:
            data = self._read()
            # Drop expired sessions while the store is open anyway.
            now = datetime.now(timezone.utc)
            data["sessions"] = {
                k: v
                for k, v in data["sessions"].items()
                if datetime.fromisoformat(v["expires_at"]) > now
            }
            data["sessions"][session.token_hash] = session.model_dump(mode="json")
            self._write(data)
        return session

    def get_session(self, token_hash: str) -> Session | None:
        raw = self._read()["sessions"].get(token_hash)
        return Session.model_validate(raw) if raw else None

    def delete_session(self, token_hash: str) -> None:
        with self._lock:
            data = self._read()
            if data["sessions"].pop(token_hash, None) is not None:
                self._write(data)

    def adopt_unowned(self, owner_id: str) -> int:
        """Give records made before accounts existed to `owner_id`."""
        with self._lock:
            data = self._read()
            count = 0
            for bucket in ("uploads", "jobs"):
                for raw in data[bucket].values():
                    if not raw.get("owner_id"):
                        raw["owner_id"] = owner_id
                        count += 1
            if count:
                self._write(data)
        return count

    # --- uploads -----------------------------------------------------------
    def add_upload(self, upload: Upload) -> Upload:
        with self._lock:
            data = self._read()
            data["uploads"][upload.id] = upload.model_dump(mode="json")
            self._write(data)
        return upload

    def get_upload(self, upload_id: str) -> Upload | None:
        raw = self._read()["uploads"].get(upload_id)
        return Upload.model_validate(raw) if raw else None

    def list_uploads(self, limit: int = 50, owner_id: str | None = None) -> list[Upload]:
        items = [
            Upload.model_validate(v)
            for v in self._read()["uploads"].values()
            if owner_id is None or v.get("owner_id") == owner_id
        ]
        items.sort(key=lambda u: u.created_at, reverse=True)
        return items[:limit]

    def delete_upload(self, upload_id: str) -> bool:
        with self._lock:
            data = self._read()
            existed = data["uploads"].pop(upload_id, None) is not None
            if existed:
                self._write(data)
        return existed

    def update_upload(self, upload: Upload) -> Upload:
        """Replace an upload record, e.g. to cache its computed geometry."""
        return self.add_upload(upload)

    # --- jobs --------------------------------------------------------------
    def add_job(self, job: AnalysisJob) -> AnalysisJob:
        with self._lock:
            data = self._read()
            data["jobs"][job.id] = job.model_dump(mode="json")
            self._write(data)
        return job

    def get_job(self, job_id: str) -> AnalysisJob | None:
        raw = self._read()["jobs"].get(job_id)
        return AnalysisJob.model_validate(raw) if raw else None

    def list_jobs(self, limit: int = 50, owner_id: str | None = None) -> list[AnalysisJob]:
        items = [
            AnalysisJob.model_validate(v)
            for v in self._read()["jobs"].values()
            if owner_id is None or v.get("owner_id") == owner_id
        ]
        items.sort(key=lambda j: j.created_at, reverse=True)
        return items[:limit]

    def update_job(self, job: AnalysisJob) -> AnalysisJob:
        return self.add_job(job)
