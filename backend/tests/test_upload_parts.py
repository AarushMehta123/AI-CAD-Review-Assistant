"""Files larger than one request allows are sent in parts and joined."""

from __future__ import annotations

import hashlib
import uuid

from app.services.upload_service import MAX_PART_BYTES

PARTS = "/api/v1/uploads/parts"


def _send(client, content: bytes, *, size: int, name: str = "bracket.step", session=None):
    session = session or uuid.uuid4().hex
    pieces = [content[i : i + size] for i in range(0, len(content), size)]
    for index, piece in enumerate(pieces):
        r = client.put(f"{PARTS}/{session}/{index}", content=piece,
                       headers={"Content-Type": "application/octet-stream"})
        assert r.status_code == 204, r.text
    return session, len(pieces)


def test_parts_join_into_the_original_file(client, step_file):
    name, content, _ = step_file
    session, count = _send(client, content, size=max(1, len(content) // 3))
    assert count >= 3

    r = client.post(f"{PARTS}/{session}/complete", json={"filename": name, "parts": count})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["size_bytes"] == len(content)
    assert body["content_hash"] == hashlib.sha256(content).hexdigest()
    assert body["format_label"] == "STEP"

    # The joined file is a usable model, not just the right number of bytes.
    geometry = client.get(f"/api/v1/uploads/{body['id']}/geometry")
    assert geometry.status_code == 200, geometry.text


def test_a_missing_part_is_reported(client, step_file):
    name, content, _ = step_file
    session, count = _send(client, content, size=max(1, len(content) // 3))
    r = client.post(f"{PARTS}/{session}/complete", json={"filename": name, "parts": count + 1})
    assert r.status_code == 422
    assert "did not arrive" in r.json()["error"]["message"]


def test_parts_are_validated_like_a_direct_upload(client):
    session, count = _send(client, b"just some text, not a model", size=10, name="notes.step")
    r = client.post(f"{PARTS}/{session}/complete", json={"filename": "notes.step", "parts": count})
    assert r.status_code == 422


def test_unsupported_extension_is_refused_before_joining(client):
    session, count = _send(client, b"hello", size=5)
    r = client.post(f"{PARTS}/{session}/complete", json={"filename": "notes.txt", "parts": count})
    assert r.status_code == 422


def test_bad_session_ids_and_oversized_parts_are_refused(client):
    assert client.put(f"{PARTS}/../../etc/0", content=b"x").status_code in (404, 422)
    assert client.put(f"{PARTS}/not-hex/0", content=b"x").status_code == 422
    too_big = b"\0" * (MAX_PART_BYTES + 1)
    assert client.put(f"{PARTS}/{uuid.uuid4().hex}/0", content=too_big).status_code == 413


def test_parts_need_a_signed_in_account(anon_client):
    r = anon_client.put(f"{PARTS}/{uuid.uuid4().hex}/0", content=b"x")
    assert r.status_code == 401


def test_one_account_cannot_finish_another_accounts_upload(client, step_file):
    name, content, _ = step_file
    session, count = _send(client, content, size=max(1, len(content) // 2))

    client.post("/api/v1/auth/logout")
    client.cookies.clear()
    assert client.post("/api/v1/auth/signup", json={
        "name": "Other", "email": "other@example.com", "password": "drafting-table-2"}).status_code == 201

    r = client.post(f"{PARTS}/{session}/complete", json={"filename": name, "parts": count})
    assert r.status_code == 422  # the parts are not visible to this account
