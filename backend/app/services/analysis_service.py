"""Analysis job orchestration.

Creates jobs and runs each requested module through the analyzer registry.
Geometry is extracted once, before any module runs, if any requested module
needs it; modules that are not built yet resolve to `NOT_IMPLEMENTED` with the
goal that delivers them.
"""

from __future__ import annotations

from datetime import datetime, timezone

from app.core.errors import AppError, NotFoundError, NotImplementedYetError, ValidationError
from app.models.domain import AnalysisConfig, AnalysisJob, AnalysisTask
from app.models.enums import AnalysisModule, JobStatus, TaskStatus
from app.repositories.base import Repository
from app.services.analysis.registry import get_analyzer
from app.services.costing.materials import is_valid_material_id
from app.services.geometry_service import GeometryService


class _Context:
    """Concrete `AnalysisContext` passed to analyzers."""

    def __init__(
        self,
        config: AnalysisConfig,
        geometry: dict | None,
        geometry_error: Exception | None = None,
        review_agent: object | None = None,
    ) -> None:
        self.config = config
        self.geometry = geometry
        self.geometry_error = geometry_error
        self.review_agent = review_agent


class AnalysisService:
    def __init__(
        self,
        repo: Repository,
        geometry: GeometryService,
        review_agent: object | None = None,
    ) -> None:
        self.repo = repo
        self.geometry = geometry
        # Chosen per request, because a visitor may supply their own key.
        self.review_agent = review_agent

    def create_job(
        self,
        upload_id: str,
        name: str | None,
        config: AnalysisConfig,
        owner_id: str | None = None,
    ) -> AnalysisJob:
        upload = self.repo.get_upload(upload_id)
        if upload is None or (owner_id is not None and upload.owner_id != owner_id):
            raise NotFoundError(f"Upload '{upload_id}' was not found.")

        if not config.modules:
            raise ValidationError("Select at least one analysis module.")
        if not is_valid_material_id(config.material_id):
            raise ValidationError(f"Unknown material '{config.material_id}'.")

        job = AnalysisJob(
            upload_id=upload_id,
            name=(name or upload.filename).strip(),
            config=config,
            status=JobStatus.QUEUED,
            tasks=[AnalysisTask(module=m) for m in config.modules],
            owner_id=owner_id,
        )
        self.repo.add_job(job)
        return self.run_job(job)

    def run_job(self, job: AnalysisJob) -> AnalysisJob:
        """Execute every task through the analyzer registry.

        Runs inline. Geometry extraction is the expensive step, and it is
        cached per upload, so repeat analyses of one model are fast. When
        analyses grow heavier this method becomes a background worker body;
        the API contract (poll the job) already anticipates that.
        """
        geometry, geometry_error = self._geometry_for(job)
        context = _Context(job.config, geometry, geometry_error, self.review_agent)

        for task in job.tasks:
            analyzer = get_analyzer(task.module)
            task.started_at = datetime.now(timezone.utc)
            if analyzer is None:
                task.status = TaskStatus.FAILED
                task.message = f"No analyzer is registered for '{task.module}'."
            else:
                try:
                    task.result = analyzer.run(context)
                    task.status = TaskStatus.COMPLETED
                    task.message = None
                except NotImplementedYetError as exc:
                    task.status = TaskStatus.NOT_IMPLEMENTED
                    task.message = exc.detail or exc.message
                except AppError as exc:
                    # Expected, explainable failure - e.g. a corrupt model.
                    task.status = TaskStatus.FAILED
                    task.message = " ".join(filter(None, [exc.message, exc.detail]))
                except Exception as exc:  # noqa: BLE001 - surfaced to the user
                    task.status = TaskStatus.FAILED
                    task.message = f"Unexpected error: {exc}"
            task.finished_at = datetime.now(timezone.utc)

        job.status = self._derive_status(job)
        job.updated_at = datetime.now(timezone.utc)
        return self.repo.update_job(job)

    def _geometry_for(self, job: AnalysisJob) -> tuple[dict | None, Exception | None]:
        """Extract geometry only when a requested module needs it."""
        needed = False
        for task in job.tasks:
            analyzer = get_analyzer(task.module)
            if task.module == AnalysisModule.GEOMETRY or (
                analyzer and AnalysisModule.GEOMETRY in analyzer.info.depends_on
            ):
                needed = True
                break
        if not needed:
            return None, None

        upload = self.repo.get_upload(job.upload_id)
        if upload is None:
            return None, NotFoundError("The model for this analysis has been removed.")
        try:
            return self.geometry.get_or_compute(upload), None
        except AppError as exc:
            return None, exc

    @staticmethod
    def _derive_status(job: AnalysisJob) -> JobStatus:
        statuses = {t.status for t in job.tasks}
        if TaskStatus.FAILED in statuses:
            return JobStatus.FAILED
        if statuses == {TaskStatus.NOT_IMPLEMENTED}:
            # Nothing could run: honest signal, distinct from "completed".
            return JobStatus.BLOCKED
        if statuses <= {TaskStatus.COMPLETED, TaskStatus.NOT_IMPLEMENTED}:
            return JobStatus.COMPLETED
        return JobStatus.RUNNING

    def get_job(self, job_id: str, owner_id: str | None = None) -> AnalysisJob:
        job = self.repo.get_job(job_id)
        if job is None or (owner_id is not None and job.owner_id != owner_id):
            raise NotFoundError(f"Analysis '{job_id}' was not found.")
        return job

    def list_jobs(self, limit: int = 50, owner_id: str | None = None) -> list[AnalysisJob]:
        return self.repo.list_jobs(limit, owner_id=owner_id)
