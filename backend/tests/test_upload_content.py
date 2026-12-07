"""Upload content checks: the file must be what its extension claims."""

from __future__ import annotations

import io
import struct
import zipfile

import pytest

OLE_SIGNATURE = bytes.fromhex("d0cf11e0a1b11ae1")
UTF8_BOM = bytes.fromhex("efbbbf")


def _post(client, name: str, content: bytes):
    return client.post(
        "/api/v1/uploads",
        files={"file": (name, io.BytesIO(content), "application/octet-stream")},
    )


def _zip(entries: dict[str, bytes], comment: bytes = b"") -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
        archive.comment = comment
    return buffer.getvalue()


def _binary_stl(triangles: int, header: bytes = b"binary stl") -> bytes:
    body = struct.pack("<12fH", *([0.0] * 12), 0) * triangles
    return header.ljust(80, b" ") + struct.pack("<I", triangles) + body


# --- look-alikes are rejected with a specific explanation ------------------------
def test_freecad_project_saved_as_step_is_explained(client):
    """Regression: a FreeCAD Save As named .step was accepted, then failed late."""
    fcstd = _zip({"Document.xml": b"<Document/>", "Body.Shape.brp": b"..."}, b"FreeCAD Document")

    response = _post(client, "postit.step", fcstd)

    assert response.status_code == 422
    error = response.json()["error"]
    assert "FreeCAD project" in error["message"]
    assert "File > Export" in error["detail"]


def test_generic_zip_is_rejected(client):
    response = _post(client, "model.step", _zip({"readme.txt": b"hi"}))
    assert response.status_code == 422
    assert "ZIP archive" in response.json()["error"]["message"]


def test_3mf_is_named(client):
    response = _post(client, "print.stl", _zip({"3D/3dmodel.model": b"<model/>"}))
    assert response.status_code == 422
    assert "3MF" in response.json()["error"]["message"]


def test_native_ole_cad_file_is_rejected(client):
    response = _post(client, "part.step", OLE_SIGNATURE + b"\0" * 600)
    assert response.status_code == 422
    assert "native CAD file" in response.json()["error"]["message"]


def test_pdf_is_rejected(client):
    response = _post(client, "drawing.step", b"%PDF-1.7 rest of pdf")
    assert response.status_code == 422
    assert "PDF" in response.json()["error"]["message"]


@pytest.mark.parametrize(
    "name, content, label",
    [
        ("part.step", b"just some text, not step", "STEP"),
        ("part.igs", b"not iges at all\n" * 4, "IGES"),
        ("part.stl", b"garbage bytes that are neither format", "STL"),
    ],
)
def test_wrong_content_for_extension_is_rejected(client, name, content, label):
    response = _post(client, name, content)
    assert response.status_code == 422
    assert f"does not contain {label} data" in response.json()["error"]["message"]


def test_rejected_file_leaves_nothing_behind(client):
    _post(client, "postit.step", _zip({"Document.xml": b"<Document/>"}))
    assert client.get("/api/v1/uploads").json() == []


# --- genuine exports are still accepted ---------------------------------------------
def test_real_step_iges_and_stl_exports_are_accepted(client, cad_files):
    for key, name in [("plate_step", "a.step"), ("plate_iges", "a.igs"), ("box_stl", "a.stl")]:
        response = _post(client, name, cad_files[key].read_bytes())
        assert response.status_code == 201, (key, response.json())


def test_step_with_byte_order_mark_is_accepted(client):
    response = _post(client, "bom.step", UTF8_BOM + b"ISO-10303-21;\nHEADER;\n")
    assert response.status_code == 201


def test_binary_stl_is_accepted(client):
    assert _post(client, "bin.stl", _binary_stl(3)).status_code == 201


def test_binary_stl_whose_header_starts_with_solid_is_accepted(client):
    """Some exporters write 'solid' into a binary header; size decides."""
    assert _post(client, "tricky.stl", _binary_stl(2, header=b"solid exported")).status_code == 201


def test_binary_stl_with_wrong_size_is_rejected(client):
    truncated = _binary_stl(5)[:-30]
    assert _post(client, "cut.stl", truncated).status_code == 422
