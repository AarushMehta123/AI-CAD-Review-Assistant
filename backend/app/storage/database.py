"""Database-backed `StorageBackend`.

On hosts whose disk is wiped on restart, the uploaded CAD file itself has to
outlive the container. The bytes are stored in the database; a copy on local
disk serves the OCCT pipeline, which reads files by path, and is rebuilt from
the database whenever a fresh container needs it.
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import BinaryIO

import sqlalchemy as sa
from sqlalchemy.engine import Engine

from app.repositories.sql_repo import metadata
from app.storage.local import LocalStorage

blobs = sa.Table(
    "blobs",
    metadata,
    sa.Column("key", sa.String(255), primary_key=True),
    sa.Column("size", sa.BigInteger, nullable=False),
    sa.Column("content", sa.LargeBinary, nullable=False),
)


class DatabaseStorage:
    def __init__(self, engine: Engine, cache: LocalStorage) -> None:
        self.engine = engine
        self.cache = cache
        metadata.create_all(engine, tables=[blobs])

    def save(self, key: str, stream: BinaryIO) -> int:
        # Validates the key (no traversal) and writes the local copy first.
        self.cache.save(key, stream)
        return self.commit(key)

    def commit(self, key: str) -> int:
        """Copy the local file at `path(key)` into the database."""
        content = self.cache.path(key).read_bytes()
        with self.engine.begin() as conn:
            conn.execute(blobs.delete().where(blobs.c.key == key))
            conn.execute(
                blobs.insert().values(key=key, size=len(content), content=content)
            )
        return len(content)

    def path(self, key: str) -> Path:
        local = self.cache.path(key)
        if not local.is_file():
            with self.engine.connect() as conn:
                content = conn.execute(
                    sa.select(blobs.c.content).where(blobs.c.key == key)
                ).scalar_one_or_none()
            if content is not None:
                self.cache.save(key, io.BytesIO(content))
        return local

    def delete(self, key: str) -> None:
        self.cache.delete(key)
        with self.engine.begin() as conn:
            conn.execute(blobs.delete().where(blobs.c.key == key))

    def exists(self, key: str) -> bool:
        if self.cache.exists(key):
            return True
        with self.engine.connect() as conn:
            return (
                conn.execute(sa.select(blobs.c.key).where(blobs.c.key == key)).first()
                is not None
            )
