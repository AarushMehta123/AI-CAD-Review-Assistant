"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { AnalysisTaskList } from "@/components/analysis/AnalysisTaskList";
import { CostEstimateView } from "@/components/analysis/CostEstimateView";
import { GeometryReportView } from "@/components/analysis/GeometryReportView";
import { ManufacturabilityView } from "@/components/analysis/ManufacturabilityView";
import { RadialGauge } from "@/components/charts/RadialGauge";
import { PageHeader } from "@/components/layout/PageHeader";
import { Stepper } from "@/components/layout/Stepper";
import { FloatingPanel } from "@/components/panels/FloatingPanel";
import { Alert } from "@/components/ui/Alert";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { JobStatusBadge } from "@/components/ui/StatusBadge";
import { LoadingRow } from "@/components/ui/Spinner";
import { useCapabilities } from "@/hooks/useCapabilities";
import { ApiError, api } from "@/lib/api";
import {
  formatArea,
  formatBytes,
  formatDateTime,
  formatLength,
  formatNumber,
  formatVolume,
  shortHash,
} from "@/lib/format";
import {
  isCostEstimate,
  isGeometryReport,
  isManufacturabilityResult,
  type AnalysisJob,
} from "@/types/api";

// three.js cannot server-render, so the viewport loads on the client only.
const CadViewport = dynamic(
  () => import("@/components/viewport/CadViewport").then((m) => m.CadViewport),
  {
    ssr: false,
    loading: () => (
      <div className="h-[30rem] animate-pulse rounded-lg border border-line bg-[var(--viewport-bg)]" />
    ),
  },
);

export default function AnalysisWorkspacePage() {
  const params = useParams<{ id: string }>();
  const jobId = params.id;

  const [job, setJob] = useState<AnalysisJob | null>(null);
  // The finding highlighted in the 3D viewer, shared with the findings list.
  const [selectedIssue, setSelectedIssue] = useState<string | null>(null);
  const viewerRef = useRef<HTMLDivElement>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const { capabilities } = useCapabilities();

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const result = await api.getAnalysis(jobId);
        if (!cancelled) setJob(result);
      } catch (err) {
        if (cancelled) return;
        setError(
          err instanceof ApiError
            ? err
            : new ApiError("Could not load this analysis.", 0, "unknown"),
        );
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [jobId]);

  if (error) {
    return (
      <>
        <PageHeader title="Analysis" />
        <Alert kind="danger" title="Analysis unavailable">
          {error.message} {error.detail}{" "}
          <Link href="/history" className="font-medium text-accent-text underline">
            Back to history
          </Link>
        </Alert>
      </>
    );
  }

  if (!job) {
    return (
      <>
        <PageHeader title="Analysis" />
        <Card>
          <CardBody>
            <LoadingRow label="Loading analysis" />
          </CardBody>
        </Card>
      </>
    );
  }

  const blocked = job.status === "blocked";

  // Prefer this job's own geometry result; fall back to a report cached on
  // the upload by an earlier analysis of the same model.
  const reviewTask = job.tasks.find((t) => t.module === "manufacturability");
  const review = isManufacturabilityResult(reviewTask?.result) ? reviewTask.result : null;
  const issues = (review?.findings ?? []).map((finding) => ({
    id: finding.id,
    title: finding.title,
    severity: finding.severity,
    locations: finding.locations ?? [],
  }));
  const showOnPart = (id: string) => {
    setSelectedIssue(id);
    viewerRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  };

  const costTask = job.tasks.find((t) => t.module === "cost");
  const cost = isCostEstimate(costTask?.result) ? costTask.result : null;

  const geometryTask = job.tasks.find((t) => t.module === "geometry");
  const geometry = isGeometryReport(geometryTask?.result)
    ? geometryTask.result
    : isGeometryReport(job.upload?.geometry_summary)
      ? job.upload.geometry_summary
      : null;
  const completedTasks = job.tasks.filter((t) => t.status === "completed").length;

  const materialName =
    capabilities?.materials.find((m) => m.id === job.config.material_id)?.name ??
    (job.config.material_id === "custom" ? "Custom / other" : job.config.material_id);
  const processLabel =
    capabilities?.processes.find((p) => p.id === job.config.process)?.label ??
    job.config.process.replaceAll("_", " ");

  return (
    <>
      <PageHeader
        title={job.name}
        description={<span className="numeric text-xs text-muted">{job.id}</span>}
        actions={<JobStatusBadge status={job.status} />}
      />

      <Stepper current={2} />

      {blocked ? (
        <Alert kind="warn" title="No results were produced" className="mb-6">
          Every module you selected is still in development, so this analysis has
          nothing to report. The configuration is saved: once those modules are
          built, this workspace will show real results rather than placeholders.
          Add Geometry Analysis to measure the model today.
        </Alert>
      ) : null}

      {/* --- Workspace: the model leads, tool palettes dock over it --- */}
      <div className="relative mb-6">
        <div ref={viewerRef}>
          <CadViewport
            uploadId={job.upload?.id}
            filename={job.upload?.filename}
            issues={issues}
            selectedIssueId={selectedIssue}
            onSelectIssue={setSelectedIssue}
            minWallMm={review?.min_wall_mm ?? null}
          />
        </div>

        {/* Palettes overlay the viewport on wide screens and stack beneath it
            on narrow ones, where covering the model would leave nothing. */}
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:pointer-events-none lg:absolute lg:inset-0 lg:mt-0 lg:grid-cols-[15rem_1fr_15rem] lg:gap-0 lg:p-3">
          <div className="space-y-3 lg:self-start lg:pt-11 lg:*:pointer-events-auto">
            <FloatingPanel title="Model">
              {job.upload ? (
                <dl className="space-y-1.5 text-[11px]">
                  {[
                    ["File", job.upload.filename],
                    ["Format", job.upload.format_label],
                    ["Size", formatBytes(job.upload.size_bytes)],
                    ["SHA-256", shortHash(job.upload.content_hash)],
                  ].map(([label, value]) => (
                    <div key={label} className="flex justify-between gap-2">
                      <dt className="shrink-0 text-secondary">{label}</dt>
                      <dd className="numeric truncate text-right text-primary">
                        {value}
                      </dd>
                    </div>
                  ))}
                </dl>
              ) : (
                <p className="text-[11px] text-secondary">
                  The source model has been removed.
                </p>
              )}
            </FloatingPanel>

            <FloatingPanel title="Measurements">
              {geometry ? (
                <dl className="space-y-1.5 text-[11px]">
                  {[
                    [
                      "Size",
                      `${formatNumber(geometry.bounding_box.size.x)} × ${formatNumber(geometry.bounding_box.size.y)} × ${formatNumber(geometry.bounding_box.size.z)}`,
                    ],
                    ["Volume", formatVolume(geometry.mass.volume_mm3)],
                    ["Area", formatArea(geometry.mass.surface_area_mm2)],
                    ["Min wall", formatLength(geometry.wall_thickness?.min_mm)],
                    [
                      "Openings",
                      geometry.topology?.through_holes == null
                        ? "-"
                        : String(geometry.topology.through_holes),
                    ],
                  ].map(([label, value]) => (
                    <div key={label} className="flex justify-between gap-2">
                      <dt className="shrink-0 text-secondary">{label}</dt>
                      <dd className="numeric truncate text-right text-primary">{value}</dd>
                    </div>
                  ))}
                </dl>
              ) : geometryTask?.status === "failed" ? (
                <p className="text-[11px] leading-relaxed text-danger">
                  {geometryTask.message}
                </p>
              ) : (
                <p className="text-[11px] leading-relaxed text-muted">
                  Geometry Analysis was not selected for this job, so the model
                  has not been measured.
                </p>
              )}
            </FloatingPanel>
          </div>

          <div aria-hidden className="hidden lg:block" />

          <div className="space-y-3 lg:self-start lg:pt-11 lg:*:pointer-events-auto">
            <FloatingPanel title="Modules complete">
              <RadialGauge
                value={completedTasks}
                max={job.tasks.length}
                label="Tasks with results"
                unit={`of ${job.tasks.length}`}
              />
            </FloatingPanel>

            <FloatingPanel title="Configuration">
              <dl className="space-y-1.5 text-[11px]">
                {[
                  ["Material", materialName],
                  ["Process", processLabel],
                  ["Quantity", String(job.config.quantity)],
                  ["Created", formatDateTime(job.created_at)],
                ].map(([label, value]) => (
                  <div key={label} className="flex justify-between gap-2">
                    <dt className="shrink-0 text-secondary">{label}</dt>
                    <dd className="numeric truncate text-right text-primary">
                      {value}
                    </dd>
                  </div>
                ))}
              </dl>
            </FloatingPanel>
          </div>
        </div>
      </div>

      {review ? (
        <Card className="mb-6">
          <CardHeader
            title="Design review"
            description="Measured geometry checked against process limits, then interpreted."
          />
          <CardBody>
            <ManufacturabilityView
              result={review}
              selectedId={selectedIssue}
              onShowOnPart={showOnPart}
            />
          </CardBody>
        </Card>
      ) : null}

      {cost ? (
        <Card className="mb-6">
          <CardHeader
            title="Cost estimate"
            description="Measured geometry priced with nominal shop rates. An estimate, not a quotation."
          />
          <CardBody>
            <CostEstimateView estimate={cost} />
          </CardBody>
        </Card>
      ) : null}

      {geometry ? (
        <Card className="mb-6">
          <CardHeader
            title="Geometry"
            description="Measured from the model with Open CASCADE. Lengths in millimetres."
          />
          <CardBody>
            <GeometryReportView report={geometry} />
          </CardBody>
        </Card>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader
            title="Analysis status"
            description="Per-module state for this job. Modules with no result say why."
          />
          <CardBody className="p-0 sm:p-0">
            <AnalysisTaskList tasks={job.tasks} />
          </CardBody>
        </Card>

        <div className="space-y-6">
          {job.config.notes ? (
            <Card>
              <CardHeader title="Design notes" />
              <CardBody>
                <p className="text-xs leading-relaxed text-secondary">
                  {job.config.notes}
                </p>
              </CardBody>
            </Card>
          ) : null}

          <Card>
            <CardHeader title="Report" />
            <CardBody>
              <p className="text-xs leading-relaxed text-secondary">
                A PDF with orthographic views of the part, its measurements,
                the design review, the cost estimate and its working. Each
                section says whether it is measured, rule-based, AI-written or
                an estimate, and any module that produced nothing is listed.
              </p>
              <a
                href={api.reportUrl(job.id)}
                download
                className="mt-3 inline-flex h-9 items-center rounded-md bg-accent px-4 text-xs font-medium text-on-accent transition-colors hover:bg-accent-hover"
              >
                Download report (PDF)
              </a>
            </CardBody>
          </Card>
        </div>
      </div>
    </>
  );
}
