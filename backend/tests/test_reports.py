"""Engineering report (Goal 6): read back as text, as a reader would see it."""

from __future__ import annotations

import io

import pypdf
import pytest

from app.models.domain import AnalysisConfig, AnalysisJob, AnalysisTask
from app.models.enums import AnalysisModule, JobStatus, TaskStatus
from app.services.reports.pdf import PdfReportGenerator
from app.services.reports.styles import text as safe_text


def read(pdf: bytes) -> str:
    assert pdf.startswith(b"%PDF")
    return "\n".join(page.extract_text() for page in pypdf.PdfReader(io.BytesIO(pdf)).pages)


def pages(pdf: bytes) -> int:
    return len(pypdf.PdfReader(io.BytesIO(pdf)).pages)


@pytest.fixture
def full_job(client, step_file) -> tuple[str, dict]:
    name, content, mime = step_file
    upload_id = client.post("/api/v1/uploads", files={"file": (name, content, mime)}).json()["id"]
    job = client.post("/api/v1/analyses", json={"upload_id": upload_id, "name": "Bracket <rev B> & co", "config": {
        "material_id": "al_6061_t6", "process": "cnc_machining", "quantity": 25,
        "modules": ["geometry", "manufacturability", "cost"]}}).json()
    return job["id"], job


def report(client, job_id) -> tuple[bytes, object]:
    response = client.get(f"/api/v1/analyses/{job_id}/report")
    assert response.status_code == 200, response.text
    return response.content, response


# --- what the report contains ---------------------------------------------------------
def test_report_is_a_downloadable_pdf(client, full_job):
    job_id, _ = full_job
    pdf, response = report(client, job_id)
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["content-disposition"].startswith("attachment;")
    assert response.headers["content-disposition"].endswith('-report.pdf"')
    assert pages(pdf) >= 2


def test_report_quotes_the_analysis_results(client, full_job):
    job_id, job = full_job
    body = read(report(client, job_id)[0])
    tasks = {t["module"]: t["result"] for t in job["tasks"]}

    # Measured: the plate is 100 x 60 x 20 with one 20 mm hole.
    assert "100.0 x 60.0 x 20.0 mm" in body
    assert "113,717 mm3" in body
    # Rule-based: whatever the rules found is quoted by title.
    for finding in tasks["manufacturability"]["findings"]:
        assert finding["title"] in body
    # Estimate: the same unit cost the app shows.
    assert f"${tasks['cost']['unit_cost']:,.2f}" in body


def test_every_section_says_what_kind_of_evidence_it_holds(client, full_job):
    body = read(report(client, full_job[0])[0])
    assert "MEASURED BY OPEN CASCADE" in body
    assert "RULE-BASED" in body
    assert "AI-WRITTEN" in body
    assert "NOT A QUOTATION" in body
    assert "not certified engineering analysis" in body


def test_every_requested_module_is_listed(client, full_job):
    """A report must never read as more complete than the analysis behind it."""
    body = read(report(client, full_job[0])[0])
    for module in ("Geometry", "Manufacturability", "Cost"):
        assert module in body


def test_missing_ai_interpretation_is_stated(client, full_job):
    body = read(report(client, full_job[0])[0])
    # Tests run with the AI switched off (see conftest), and the report must
    # say so plainly rather than leave a gap.
    assert "No AI interpretation is included" in body
    assert "switched off" in body


def test_report_carries_the_page_frame(client, full_job):
    pdf = report(client, full_job[0])[0]
    total = pages(pdf)
    assert f"Page {total} of {total}" in read(pdf)


# --- hostile or awkward input ---------------------------------------------------------
def test_markup_in_names_is_printed_not_interpreted(client, full_job):
    """A name containing '<' or '&' must not break the layout or become a tag."""
    body = read(report(client, full_job[0])[0])
    assert "Bracket <rev B> & co" in body


def test_characters_the_pdf_fonts_cannot_draw_are_replaced():
    assert safe_text("wall \u2265 2 mm \u2192 ok") == "wall &gt;= 2 mm -&gt; ok"
    assert safe_text("12\u00b3 mm, \u00b10.1") == "12\u00b3 mm, \u00b10.1"  # in the font: kept
    assert safe_text("\u4e2d") == "?"


def test_filename_is_safe_for_headers_and_disks(client, full_job):
    _, response = report(client, full_job[0])
    filename = response.headers["content-disposition"].split("filename=")[1].strip('"')
    assert filename == "Bracket-rev-B-co-report.pdf"


# --- partial and failed analyses ----------------------------------------------------------
def test_failed_module_gets_its_own_section_with_the_reason(client, geometryless_step_file):
    name, content, mime = geometryless_step_file
    upload_id = client.post("/api/v1/uploads", files={"file": (name, content, mime)}).json()["id"]
    job = client.post("/api/v1/analyses", json={"upload_id": upload_id, "config": {
        "material_id": "al_6061_t6", "process": "cnc_machining", "quantity": 1,
        "modules": ["geometry", "cost"]}}).json()

    body = read(report(client, job["id"])[0])
    assert "Failed" in body
    assert "no transferable geometry" in body
    assert "No module produced results" in body


def test_report_survives_a_removed_model(client, full_job):
    job_id, job = full_job
    client.delete(f"/api/v1/uploads/{job['upload_id']}")
    body = read(report(client, job_id)[0])
    assert "Removed after analysis" in body
    assert "MEASURED BY OPEN CASCADE" in body  # stored results still reported


def test_unknown_analysis_is_404(client):
    assert client.get("/api/v1/analyses/job_missing/report").status_code == 404


def test_generator_needs_no_web_layer():
    """The generator works from a job alone, so it can run in a worker later."""
    job = AnalysisJob(
        upload_id="upl_x", name="Offline",
        config=AnalysisConfig(material_id="pla", process="fdm_3d_printing", quantity=1,
                              modules=[AnalysisModule.GEOMETRY]),
        status=JobStatus.BLOCKED,
        tasks=[AnalysisTask(module=AnalysisModule.GEOMETRY, status=TaskStatus.NOT_IMPLEMENTED,
                            message="Not built yet.")],
    )
    body = read(PdfReportGenerator().generate(job))
    assert "Offline" in body and "Not built yet." in body


def test_non_round_openings_are_reconciled_with_the_hole_table():
    """Regression: a plate with four round holes and a rectangular cut-out
    reported "5 through-holes" beside a table of 4. The AI review spotted it."""
    from tests.test_dfm_rules import geometry
    from app.services.reports.sections_part import _features

    flowables = _features(
        {"faces": 14, "edges": 36, "through_holes": 5, "surface_types": {"plane": 10, "cylinder": 4}},
        {"holes": [{"diameter_mm": 6.0, "depth_mm": 3.0, "through": True}] * 4,
         "min_internal_corner_radius_mm": None},
    )
    rendered = " ".join(str(getattr(f, "text", "")) for f in flowables)
    assert "1 through opening(s) are not round" in rendered


def test_ai_is_told_openings_and_round_holes_separately():
    from tests.test_dfm_rules import config, geometry
    from app.services.ai.payload import build_facts

    geom = geometry(topology={"through_holes": 5})
    facts = build_facts(geom, config(), [])
    assert facts["part"]["through_openings"] == 5
    assert "through_holes" not in facts["part"]
    assert len(facts["part"]["round_holes"]) == 1
