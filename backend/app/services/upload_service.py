"""Upload handling: validation, storage, and metadata."""

from __future__ import annotations

import hashlib
import io
import math
import re
from collections.abc import Iterator
from pathlib import Path
from typing import BinaryIO

from app.core.config import Settings
from app.core.errors import NotFoundError, PayloadTooLargeError, ValidationError
from app.models.domain import Upload
from app.repositories.base import Repository
from app.services.cad.formats import ACCEPTED_EXTENSIONS, format_for_extension
from app.services.cad.sniff import check_content
from app.services.geometry_service import thickness_map_key, view_mesh_key
from app.storage.base import StorageBackend

_CHUNK = 1024 * 1024

# Hosts cap one request body (Vercel: 4.5 MB), so the browser sends larger files
# in parts of at most this size and the server joins them.
MAX_PART_BYTES = 4 * 1024 * 1024
_SESSION_ID = re.compile(r"^[0-9a-f]{32}$")


class _JoinedParts(io.RawIOBase):
    """Read several stored files back to back as one stream."""

    def __init__(self, paths: list[Path]) -> None:
        self._paths: Iterator[Path] = iter(paths)
        self._current: BinaryIO | None = None

    def readable(self) -> bool:
        return True

    def readinto(self, buffer) -> int:  # type: ignore[override]
        while True:
            if self._current is None:
                nxt = next(self._paths, None)
                if nxt is None:
                    return 0
                self._current = nxt.open("rb")
            n = self._current.readinto(buffer)
            if n:
                return n
            self._current.close()
            self._current = None

    def close(self) -> None:
        if self._current is not None:
            self._current.close()
        super().close()


class UploadService:
    def __init__(
        self, repo: Repository, storage: StorageBackend, settings: Settings
    ) -> None:
        self.repo = repo
        self.storage = storage
        self.settings = settings

    # --- validation --------------------------------------------------------
    def validate_filename(self, filename: str | None) -> str:
        if not filename or not filename.strip():
            raise ValidationError("A filename is required.")

        # Use only the basename: a client may send a path, and we must not let
        # it influence where the file lands.
        extension = Path(filename).suffix.lower()
        if not extension:
            raise ValidationError(
                "File has no extension, so its format cannot be determined.",
                detail=f"Accepted formats: {', '.join(ACCEPTED_EXTENSIONS)}",
            )
        if format_for_extension(extension) is None:
            raise ValidationError(
                f"'{extension}' is not a supported CAD format.",
                detail=f"Accepted formats: {', '.join(ACCEPTED_EXTENSIONS)}",
            )
        return extension

    # --- creation ----------------------------------------------------------
    def create_upload(
        self, filename: str | None, stream: BinaryIO, owner_id: str | None = None
    ) -> Upload:
        extension = self.validate_filename(filename)
        fmt = format_for_extension(extension)
        assert fmt is not None  # guaranteed by validate_filename

        safe_name = Path(filename or "").name
        record = Upload(
            filename=safe_name,
            extension=extension,
            format_label=fmt.label,
            size_bytes=0,
            content_hash="",
            storage_key="",
            owner_id=owner_id,
        )
        storage_key = f"{record.id}{extension}"

        size, digest = self._persist(storage_key, stream)
        if size == 0:
            self.storage.delete(storage_key)
            raise ValidationError("The uploaded file is empty.")

        # The extension is only a claim; make sure the content agrees before
        # accepting the file, so a mislabelled project fails now, clearly,
        # rather than later inside the CAD parser.
        mismatch = check_content(self.storage.path(storage_key), fmt.key, fmt.label)
        if mismatch:
            self.storage.delete(storage_key)
            raise ValidationError(mismatch.message, detail=mismatch.detail)

        # `_persist` wrote to the working copy; make it outlive this container.
        self.storage.commit(storage_key)

        record = record.model_copy(
            update={
                "size_bytes": size,
                "content_hash": digest,
                "storage_key": storage_key,
            }
        )
        return self.repo.add_upload(record)

    def _persist(self, storage_key: str, stream: BinaryIO) -> tuple[int, str]:
        """Stream to storage while hashing and enforcing the size cap.

        Streaming matters: CAD files are large, and buffering them in memory
        would not survive real assemblies.
        """
        hasher = hashlib.sha256()
        total = 0
        limit = self.settings.max_upload_bytes
        target = self.storage.path(storage_key)
        target.parent.mkdir(parents=True, exist_ok=True)

        try:
            with target.open("wb") as fh:
                while chunk := stream.read(_CHUNK):
                    total += len(chunk)
                    if total > limit:
                        raise PayloadTooLargeError(
                            "File exceeds the maximum upload size.",
                            detail=f"Limit is {limit // (1024 * 1024)} MB.",
                        )
                    hasher.update(chunk)
                    fh.write(chunk)
        except BaseException:
            # Never leave a partial file behind for the analysis stage to find.
            self.storage.delete(storage_key)
            raise

        return total, hasher.hexdigest()

    # --- uploads sent in parts --------------------------------------------
    def _max_parts(self) -> int:
        return math.ceil(self.settings.max_upload_bytes / (1024 * 1024)) + 1

    def _part_key(self, owner_id: str | None, session_id: str, index: int) -> str:
        if not _SESSION_ID.match(session_id):
            raise ValidationError("Invalid upload session id.")
        if not 0 <= index < self._max_parts():
            raise ValidationError("Upload part number is out of range.")
        # Namespaced by owner: one account cannot add to or finish another's upload.
        return f"parts/{owner_id or 'anonymous'}/{session_id}/{index:04d}"

    def save_part(
        self, owner_id: str | None, session_id: str, index: int, content: bytes
    ) -> int:
        key = self._part_key(owner_id, session_id, index)
        if not content:
            raise ValidationError("Upload part is empty.")
        if len(content) > MAX_PART_BYTES:
            raise PayloadTooLargeError(
                "Upload part is too large.",
                detail=f"Send parts of at most {MAX_PART_BYTES // (1024 * 1024)} MB.",
            )
        # The total size is enforced when the parts are joined (`_persist`).
        return self.storage.save(key, io.BytesIO(content))

    def complete_parts(
        self, owner_id: str | None, session_id: str, filename: str | None, parts: int
    ) -> Upload:
        """Join the stored parts into one upload, then discard the parts."""
        self.validate_filename(filename)
        if not 1 <= parts <= self._max_parts():
            raise ValidationError("Upload part count is out of range.")
        keys = [self._part_key(owner_id, session_id, i) for i in range(parts)]
        try:
            missing = [i for i, key in enumerate(keys) if not self.storage.exists(key)]
            if missing:
                raise ValidationError(
                    "Some parts of the upload did not arrive.",
                    detail=f"Missing part(s): {', '.join(str(i) for i in missing)}. Upload the file again.",
                )
            with _JoinedParts([self.storage.path(key) for key in keys]) as joined:
                return self.create_upload(filename, io.BufferedReader(joined), owner_id=owner_id)
        finally:
            for key in keys:
                self.storage.delete(key)

    # --- queries -----------------------------------------------------------
    def get(self, upload_id: str, owner_id: str | None = None) -> Upload:
        """Fetch an upload; with `owner_id`, only if that account owns it.

        Someone else's upload reads as "not found" rather than "forbidden", so
        the API never confirms that another account's record exists.
        """
        upload = self.repo.get_upload(upload_id)
        if upload is None or (owner_id is not None and upload.owner_id != owner_id):
            raise NotFoundError(f"Upload '{upload_id}' was not found.")
        return upload

    def list(self, limit: int = 50, owner_id: str | None = None) -> list[Upload]:
        return self.repo.list_uploads(limit, owner_id=owner_id)

    def delete(self, upload_id: str, owner_id: str | None = None) -> None:
        upload = self.get(upload_id, owner_id)
        self.storage.delete(upload.storage_key)
        self.storage.delete(view_mesh_key(upload))
        self.storage.delete(thickness_map_key(upload))
        self.repo.delete_upload(upload_id)
