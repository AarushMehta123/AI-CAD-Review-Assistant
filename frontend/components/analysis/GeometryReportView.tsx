import type { ReactNode } from "react";

import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import {
  formatArea,
  formatLength,
  formatNumber,
  formatPercent,
  formatVolume,
  formatVolumeCm3,
} from "@/lib/format";
import type { GeometryReport, ThicknessBin, Vec3 } from "@/types/api";

/**
 * Full geometry report for one model.
 *
 * Each section states what kind of number it holds - exact kernel integrals,
 * sampled estimates, or a counted heuristic. Anything the file cannot support
 * is shown as unavailable with the reason.
 */
export function GeometryReportView({ report }: { report: GeometryReport }) {
  const { bounding_box: box, oriented_box: obb, mass } = report;
  const exact = report.representation === "brep";
  const source = exact ? "Exact" : "From mesh";

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone={exact ? "ok" : "info"}>{exact ? "Exact B-Rep" : "Triangle mesh"}</Badge>
        <Badge tone="neutral">{report.source_format.toUpperCase()}</Badge>
        <span className="text-[11px] text-muted">{report.unit_note}</span>
      </div>

      {report.integrity.warnings.length > 0 ? (
        <Alert kind="warn" title="Limits of this measurement">
          <ul className="list-disc space-y-1 pl-4">
            {report.integrity.warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </Alert>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-2">
        <Section title="Dimensions" kind={source}>
          <Rows
            rows={[
              ["Bounding box", dims(box.size)],
              ["Diagonal", formatLength(box.diagonal_mm)],
              [
                "Oriented box",
                obb
                  ? `${obb.sizes_mm.map((s) => formatNumber(s)).join(" \u00d7 ")} mm`
                  : unavailable("not computed for meshes"),
              ],
              ["Min corner", point(box.min)],
              ["Max corner", point(box.max)],
            ]}
          />
        </Section>

        <Section title="Mass properties" kind={source}>
          <Rows
            rows={[
              [
                "Volume",
                mass.volume_mm3 == null
                  ? unavailable("geometry is not closed")
                  : `${formatVolume(mass.volume_mm3)} (${formatVolumeCm3(mass.volume_mm3)})`,
              ],
              ["Surface area", formatArea(mass.surface_area_mm2)],
              ["Centroid", mass.centroid ? point(mass.centroid) : unavailable("geometry is not closed")],
              ["Fill of bounding box", formatPercent(mass.bounding_box_fill_ratio)],
              [
                "Area / volume",
                mass.area_to_volume_ratio_per_mm == null
                  ? "-"
                  : `${formatNumber(mass.area_to_volume_ratio_per_mm, 4)} /mm`,
              ],
            ]}
          />
        </Section>

        <WallThicknessSection report={report} />
        <TopologySection report={report} />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <ComplexitySection report={report} />
        <IntegritySection report={report} />
      </div>
    </div>
  );
}

// --- sections -----------------------------------------------------------------
function WallThicknessSection({ report }: { report: GeometryReport }) {
  const wall = report.wall_thickness;
  return (
    <Section title="Wall thickness" kind="Sampled">
      {wall ? (
        <>
          <Rows
            rows={[
              ["Minimum", formatLength(wall.min_mm)],
              ["5th percentile", formatLength(wall.p05_mm)],
              ["Median", formatLength(wall.median_mm)],
              ["Maximum", formatLength(wall.max_mm)],
              ["Samples", `${wall.samples_resolved} / ${wall.samples_requested}`],
            ]}
          />
          <ThicknessHistogram bins={wall.histogram} />
          <p className="mt-2 text-[11px] leading-relaxed text-muted">{wall.note}</p>
        </>
      ) : (
        <p className="text-xs text-secondary">
          {unavailable("requires a closed solid or watertight mesh")}
        </p>
      )}
    </Section>
  );
}

function TopologySection({ report }: { report: GeometryReport }) {
  const t = report.topology;
  return (
    <Section title="Topology" kind={t ? "Counted" : undefined}>
      {t ? (
        <>
          <Rows
            rows={[
              ["Through openings", t.through_holes == null ? "-" : String(t.through_holes)],
              ["Round holes", String(report.features?.hole_count ?? 0)],
              ["Faces", String(t.faces)],
              ["Edges / vertices", `${t.edges} / ${t.vertices}`],
              ["Solids / shells", `${t.solids} / ${t.shells}`],
              ["Planar faces", formatPercent(t.planar_face_fraction)],
            ]}
          />
          <div className="mt-3 flex flex-wrap gap-1.5">
            {Object.entries(t.surface_types).map(([type, count]) => (
              <Badge key={type} tone="neutral">
                {type} <span className="numeric ml-1 text-muted">{count}</span>
              </Badge>
            ))}
          </div>
        </>
      ) : (
        <p className="text-xs text-secondary">
          {unavailable("STL meshes carry no face or feature data")}
        </p>
      )}
    </Section>
  );
}

function ComplexitySection({ report }: { report: GeometryReport }) {
  const c = report.complexity;
  return (
    <Section title="Complexity" kind={c ? "Heuristic" : undefined}>
      {c ? (
        <>
          <div className="flex items-baseline gap-2">
            <span className="numeric text-2xl font-semibold text-primary">
              {formatNumber(c.index, 1)}
            </span>
            <span className="text-xs text-muted">/ 100</span>
            <Badge tone={c.band === "high" ? "warn" : "neutral"}>{c.band}</Badge>
          </div>
          <p className="mt-2 text-[11px] leading-relaxed text-muted">{c.note}</p>
        </>
      ) : (
        <p className="text-xs text-secondary">{unavailable("needs B-Rep features")}</p>
      )}
    </Section>
  );
}

function IntegritySection({ report }: { report: GeometryReport }) {
  const { integrity, mesh, engine } = report;
  return (
    <Section title="Model integrity">
      <Rows
        rows={[
          ["Closed", yesNo(integrity.closed)],
          ["Valid B-Rep", integrity.valid_brep == null ? "-" : yesNo(integrity.valid_brep)],
          ["Auto-repaired", yesNo(integrity.healed)],
          ["Triangles", formatNumber(mesh.triangles, 0)],
          [
            "Tessellation tolerance",
            mesh.linear_deflection_mm == null ? "as supplied" : formatLength(mesh.linear_deflection_mm),
          ],
        ]}
      />
      <p className="mt-2 text-[11px] text-muted">
        {engine.kernel} &middot; {engine.bindings} {engine.bindings_version} &middot;{" "}
        {formatNumber(report.computed_in_ms, 0)} ms
      </p>
    </Section>
  );
}

// --- pieces -------------------------------------------------------------------
function Section({ title, kind, children }: { title: string; kind?: string; children: ReactNode }) {
  return (
    <section className="rounded-lg border border-line bg-panel p-4">
      <header className="mb-3 flex items-center justify-between gap-2">
        <h3 className="text-[11px] font-semibold uppercase tracking-wider text-secondary">{title}</h3>
        {kind ? <span className="text-[10px] uppercase tracking-wider text-muted">{kind}</span> : null}
      </header>
      {children}
    </section>
  );
}

function Rows({ rows }: { rows: [string, ReactNode][] }) {
  return (
    <dl className="space-y-1.5 text-xs">
      {rows.map(([label, value]) => (
        <div key={label} className="flex justify-between gap-4">
          <dt className="shrink-0 text-secondary">{label}</dt>
          <dd className="numeric text-right text-primary">{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function ThicknessHistogram({ bins }: { bins: ThicknessBin[] }) {
  const peak = Math.max(...bins.map((b) => b.count), 1);
  return (
    <div className="mt-3" role="img" aria-label="Wall thickness distribution">
      <div className="flex h-14 items-end gap-0.5">
        {bins.map((bin) => (
          <div
            key={`${bin.from_mm}-${bin.to_mm}`}
            title={`${formatLength(bin.from_mm)} to ${formatLength(bin.to_mm)}: ${bin.count} samples`}
            className="flex-1 rounded-t-sm bg-accent/70"
            style={{ height: `${Math.max(3, (bin.count / peak) * 100)}%` }}
          />
        ))}
      </div>
      <div className="numeric mt-1 flex justify-between text-[10px] text-muted">
        <span>{formatLength(bins[0]?.from_mm)}</span>
        <span>{formatLength(bins[bins.length - 1]?.to_mm)}</span>
      </div>
    </div>
  );
}

function dims(v: Vec3): string {
  return `${formatNumber(v.x)} \u00d7 ${formatNumber(v.y)} \u00d7 ${formatNumber(v.z)} mm`;
}

function point(v: Vec3): string {
  return `(${formatNumber(v.x)}, ${formatNumber(v.y)}, ${formatNumber(v.z)})`;
}

function yesNo(value: boolean): string {
  return value ? "Yes" : "No";
}

function unavailable(reason: string): string {
  return `Not available: ${reason}`;
}
