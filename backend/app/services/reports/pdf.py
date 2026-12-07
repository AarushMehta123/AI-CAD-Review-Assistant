"""PDF engineering report (Goal 6).

Built only from what the analysis already produced, never by re-running it, so
the report says exactly what the app showed. Order follows what a reviewer
needs: what the part is and the headline answer first, then the evidence for
each conclusion, then the limits of all of it.
"""

from __future__ import annotations

import io

from reportlab.platypus import PageBreak, SimpleDocTemplate

from app.models.domain import AnalysisJob, Upload
from app.models.enums import AnalysisModule, TaskStatus
from app.services.cad.mesh import TriangleMesh, from_binary_stl
from app.services.costing.materials import get_material
from app.services.reports import sections_part as part
from app.services.reports import sections_results as results
from app.services.reports.styles import MARGIN, PAGE, canvas_with_header

_TITLES = {
    AnalysisModule.GEOMETRY: "Geometry",
    AnalysisModule.MANUFACTURABILITY: "Design review",
    AnalysisModule.COST: "Cost estimate",
}


class PdfReportGenerator:
    def generate(
        self,
        job: AnalysisJob,
        upload: Upload | None = None,
        mesh: TriangleMesh | None = None,
    ) -> bytes:
        done = {t.module: t.result for t in job.tasks if t.status is TaskStatus.COMPLETED and t.result}
        by_name = {module.value: result for module, result in done.items()}
        material = get_material(job.config.material_id)

        story = part.cover(job, upload, by_name, mesh)
        story.append(PageBreak())

        for task in job.tasks:
            if task.module not in _TITLES:
                continue  # unbuilt modules appear in the status table on the cover
            if task.module in done:
                result = done[task.module]
                if task.module is AnalysisModule.GEOMETRY:
                    story += part.geometry_section(result, material)
                elif task.module is AnalysisModule.MANUFACTURABILITY:
                    story += results.review_section(result)
                else:
                    story += results.cost_section(result)
            else:
                story += results.unavailable_section(_TITLES[task.module], task.message)

        story += results.limitations()

        buffer = io.BytesIO()
        document = SimpleDocTemplate(
            buffer,
            pagesize=PAGE,
            leftMargin=MARGIN, rightMargin=MARGIN, topMargin=MARGIN, bottomMargin=MARGIN,
            title=f"Engineering Design Review - {job.name}",
            author="AI Engineering Design Assistant",
            subject="Preliminary design review: measurements, findings and cost estimate",
            creator="AI Engineering Design Assistant",
        )
        document.build(
            story,
            canvasmaker=canvas_with_header(
                f"Engineering Design Review - {job.name}",
                upload.filename if upload else job.id,
            ),
        )
        return buffer.getvalue()


def mesh_from_binary_stl(data: bytes) -> TriangleMesh:
    """Read the display mesh the backend writes for the 3D viewer."""
    return from_binary_stl(data)
