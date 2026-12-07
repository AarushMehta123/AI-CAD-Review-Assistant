"""Upload handling: validation, storage, and metadata."""

from __future__ import annotations

import hashlib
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
