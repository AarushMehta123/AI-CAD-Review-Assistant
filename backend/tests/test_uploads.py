"""Upload pipeline behaviour, including the failure paths."""

from __future__ import annotations

import io


def _post(client, name: str, content: bytes):
    return client.post(
        "/api/v1/uploads", files={"file": (name, io.BytesIO(content), "application/octet-stream")}
    )


def test_accepts_supported_cad_file(client, step_file):
    name, content, mime = step_file
    response = client.post("/api/v1/uploads", files={"file": (name, content, mime)})

    assert response.status_code == 201
    body = response.json()
    assert body["filename"] == "bracket.step"
    assert body["extension"] == ".step"
    assert body["format_label"] == "STEP"
    assert body["size_bytes"] == len(content)
    assert len(body["content_hash"]) == 64
    # Uploading does not parse the model; geometry is computed on first use.
    assert body["geometry_summary"] is None
    # The internal storage key must not leak to clients.
    assert "storage_key" not in body


def test_rejects_unsupported_extension(client):
    response = _post(client, "notes.txt", b"hello")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_rejects_file_without_extension(client):
    response = _post(client, "model", b"data")
    assert response.status_code == 422


def test_rejects_empty_file(client):
    response = _post(client, "empty.stl", b"")
    assert response.status_code == 422
    assert "empty" in response.json()["error"]["message"].lower()


def test_rejects_oversized_file(client, monkeypatch):
    monkeypatch.setenv("AIEDA_MAX_UPLOAD_BYTES", "128")
    from app.core.config import get_settings

    get_settings.cache_clear()

    response = _post(client, "big.step", b"x" * 512)
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "payload_too_large"


def test_path_traversal_in_filename_is_neutralised(client):
    response = _post(client, "../../evil.step", b"ISO-10303-21;")
    assert response.status_code == 201
    assert response.json()["filename"] == "evil.step"


def test_upload_can_be_fetched_and_removed(client, step_file):
    name, content, mime = step_file
    upload_id = client.post(
        "/api/v1/uploads", files={"file": (name, content, mime)}
    ).json()["id"]

    assert client.get(f"/api/v1/uploads/{upload_id}").status_code == 200
    assert client.delete(f"/api/v1/uploads/{upload_id}").status_code == 204
    assert client.get(f"/api/v1/uploads/{upload_id}").status_code == 404


def test_missing_upload_returns_not_found(client):
    response = client.get("/api/v1/uploads/upl_doesnotexist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"
