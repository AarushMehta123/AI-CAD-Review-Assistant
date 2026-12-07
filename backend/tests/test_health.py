def test_health_reports_ok(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_capabilities_reflect_what_is_actually_built(client):
    """The API must advertise exactly the capabilities it has - no more."""
    body = client.get("/api/v1/capabilities").json()

    assert {f["label"] for f in body["formats"]} == {"STEP", "IGES", "FreeCAD", "STL"}
    # Parsing is reported available because OCCT is installed in the test env.
    assert all(f["parsing_implemented"] is True for f in body["formats"])

    implemented = {m["module"]: m["implemented"] for m in body["modules"]}
    assert implemented == {
        "geometry": True,
        "manufacturability": True,
        "cost": True,
    }
    assert body["max_upload_bytes"] > 0
    assert any(m["id"] == "al_6061_t6" for m in body["materials"])


def test_capabilities_report_parsing_unavailable_without_occt(client, monkeypatch):
    """A server without the CAD kernel must say so rather than fail later."""
    from app.api import deps
    from app.main import app
    from app.services.cad.base import UnimplementedCadProcessor

    app.dependency_overrides[deps.get_cad_processor] = UnimplementedCadProcessor
    try:
        body = client.get("/api/v1/capabilities").json()
    finally:
        app.dependency_overrides.clear()
    assert all(f["parsing_implemented"] is False for f in body["formats"])
