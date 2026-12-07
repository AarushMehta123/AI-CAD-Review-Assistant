"""Binary storage abstraction for CAD files.

Only this interface is used by services, so swapping local disk for S3 /
Supabase Storage at deployment time (Goal 8) is a single new implementation.
"""

from __future__ import annotations

from pathlib import Path
from typing import BinaryIO, Protocol


class StorageBackend(Protocol):
    def save(self, key: str, stream: BinaryIO) -> int:
        """Persist `stream` under `key`; return bytes written."""
        ...

    def path(self, key: str) -> Path:
        """Local filesystem path for `key`.

        Required by the OCCT pipeline (Goal 2), which reads files by path. A
        remote backend must materialise the object locally to satisfy this.
        """
        ...

    def commit(self, key: str) -> None:
        """Make a file written directly at `path(key)` durable.

        Services stream large files straight to `path()`; a backend whose local
        disk is only a cache copies the finished file to permanent storage here.
        """
        ...

    def delete(self, key: str) -> None: ...

    def exists(self, key: str) -> bool: ...
