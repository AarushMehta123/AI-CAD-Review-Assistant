/**
 * Wire types mirroring the FastAPI schemas in `backend/app/schemas/api.py`.
 * Keep the two in sync when the API changes.
 */

export type TaskStatus =
  | "pending"
  | "running"
  | "completed"
  | "failed"
  | "not_implemented";

export type JobStatus = "queued" | "running" | "completed" | "failed" | "blocked";

export type AnalysisModuleKey = "geometry" | "manufacturability" | "cost";

export type ProcessKey =
  | "cnc_machining"
  | "fdm_3d_printing"
  | "sla_3d_printing"
  | "sls_3d_printing"
  | "injection_molding"
  | "sheet_laser_cutting"
  | "other";

export interface HealthResponse {
  status: string;
  app: string;
  environment: string;
  version: string;
}

export interface FormatInfo {
  key: string;
  label: string;
  extensions: string[];
  kind: string;
  /** True when the CAD kernel on this server can read the format. */
  parsing_implemented: boolean;
  note: string;
}

export interface MaterialInfo {
  id: string;
  name: string;
  category: string;
  density_kg_m3: number;
  yield_strength_mpa: number;
  elastic_modulus_gpa: number;
  note: string;
}

export interface ProcessInfo {
  id: ProcessKey;
  label: string;
}

export interface ModuleInfo {
  module: AnalysisModuleKey;
  label: string;
  description: string;
  implemented: boolean;
  planned_in: string;
  depends_on: AnalysisModuleKey[];
}

export interface AiInfo {
  provider: "gemini" | "openrouter" | "ollama" | "none";
  /** True when a review runs without the visitor configuring anything. */
  enabled: boolean;
  accepts_visitor_key: boolean;
  per_hour_per_visitor?: number | null;
  shared_remaining_today?: number | null;
  note: string;
}

export interface Capabilities {
  formats: FormatInfo[];
  materials: MaterialInfo[];
  processes: ProcessInfo[];
  modules: ModuleInfo[];
  ai: AiInfo;
  max_upload_bytes: number;
}

export interface UploadRecord {
  id: string;
  filename: string;
  extension: string;
  format_label: string;
  size_bytes: number;
  content_hash: string;
  created_at: string;
  /** Null until geometry has been measured (on first analysis). */
  geometry_summary: GeometryReport | null;
}

export interface AnalysisConfigPayload {
  material_id: string;
  process: ProcessKey;
  quantity: number;
  modules: AnalysisModuleKey[];
  notes?: string | null;
  tolerance?: ToleranceClass;
  finish?: SurfaceFinish;
  /** Supplier margin on top of cost, 0-200. */
  margin_percent?: number;
}

export type ToleranceClass = "standard" | "tight" | "precision";
export type SurfaceFinish = "as_made" | "smooth" | "coated";

export interface AnalysisTask {
  module: AnalysisModuleKey;
  label: string;
  status: TaskStatus;
  message: string | null;
  started_at: string | null;
  finished_at: string | null;
  result: Record<string, unknown> | null;
}

export interface AnalysisJob {
  id: string;
  upload_id: string;
  name: string;
  status: JobStatus;
  config: AnalysisConfigPayload;
  tasks: AnalysisTask[];
  created_at: string;
  updated_at: string;
  upload: UploadRecord | null;
}

export interface ApiErrorBody {
  error: { code: string; message: string; detail?: string | null };
}

// --- Geometry report (Goal 2) ---------------------------------------------
// Mirrors backend `app/services/cad/geometry.py`. All lengths in millimetres.
// A null field means the source could not support that measurement; the
// reason is in `integrity.warnings`.

export interface Vec3 {
  x: number;
  y: number;
  z: number;
}

export interface ThicknessBin {
  from_mm: number;
  to_mm: number;
  count: number;
}

export interface GeometryReport {
  schema_version: number;
  source_format: "step" | "iges" | "stl";
  representation: "brep" | "mesh";
  units: "mm";
  unit_note: string;
  bounding_box: {
    min: Vec3;
    max: Vec3;
    size: Vec3;
    diagonal_mm: number;
    volume_mm3: number;
  };
  oriented_box: { sizes_mm: number[]; volume_mm3: number } | null;
  mass: {
    volume_mm3: number | null;
    surface_area_mm2: number;
    centroid: Vec3 | null;
    bounding_box_fill_ratio: number | null;
    area_to_volume_ratio_per_mm: number | null;
  };
  topology: {
    solids: number;
    shells: number;
    faces: number;
    edges: number;
    vertices: number;
    through_holes: number | null;
    surface_types: Record<string, number>;
    planar_face_fraction: number;
  } | null;
  /** Machinable features from the B-Rep; null for meshes. */
  features: {
    holes: { diameter_mm: number; depth_mm: number; through: boolean; depth_to_diameter: number }[];
    hole_count: number;
    smallest_hole_diameter_mm: number | null;
    deepest_hole_ratio: number | null;
    largest_flat_face?: { area_mm2: number; outline_mm: number; loops: number } | null;
    min_internal_corner_radius_mm: number | null;
  } | null;
  wall_thickness: {
    method: string;
    samples_requested: number;
    samples_resolved: number;
    min_mm: number;
    p05_mm: number;
    median_mm: number;
    mean_mm: number;
    max_mm: number;
    histogram: ThicknessBin[];
    note: string;
  } | null;
  complexity: {
    index: number;
    band: "low" | "moderate" | "high";
    basis: Record<string, number>;
    note: string;
  } | null;
  mesh: {
    triangles: number;
    linear_deflection_mm: number | null;
    watertight: boolean | null;
  };
  integrity: {
    closed: boolean;
    valid_brep: boolean | null;
    healed: boolean;
    warnings: string[];
  };
  engine: { kernel: string; bindings: string; bindings_version: string };
  computed_in_ms: number;
}

/** Narrow an untyped task result to a geometry report. */
export function isGeometryReport(value: unknown): value is GeometryReport {
  return (
    typeof value === "object" &&
    value !== null &&
    "schema_version" in value &&
    "bounding_box" in value &&
    "mass" in value
  );
}

// --- Manufacturability review (Goal 3) -------------------------------------
// Mirrors backend `services/analysis/dfm/models.py` and `services/ai/models.py`.
// Findings come from deterministic rules; the AI layer only explains them.

export type Severity = "high" | "medium" | "low" | "info";

export interface DfmMeasurement {
  name: string;
  value?: number | null;
  unit?: string;
  text?: string | null;
}

/** A place on the part a finding applies to, in model millimetres. */
export interface FindingLocation {
  x: number;
  y: number;
  z: number;
  label: string;
  size_mm?: number | null;
}

export interface DfmFinding {
  id: string;
  severity: Severity;
  title: string;
  detail: string;
  measured: DfmMeasurement;
  limit?: DfmMeasurement | null;
  suggestion?: string | null;
  basis: string;
  /** Empty for findings about the whole part. Absent on older analyses. */
  locations?: FindingLocation[];
}

export interface AiNote {
  finding_id: string;
  explanation: string;
  suggestion?: string | null;
  priority: number;
}

export interface AiReview {
  available: boolean;
  reason?: string | null;
  provider?: string | null;
  model?: string | null;
  summary?: string | null;
  overall_risk?: Severity | null;
  notes: AiNote[];
  questions: string[];
  unverified_figures: string[];
  generated_in_ms?: number | null;
  disclaimer: string;
}

export interface ManufacturabilityResult {
  process: string;
  /** The process's minimum wall; absent on older analyses. */
  min_wall_mm?: number | null;
  findings: DfmFinding[];
  counts: Record<Severity, number>;
  worst_severity: Severity | null;
  ai_review: AiReview;
  basis: string;
}

/** Narrow an untyped task result to a manufacturability review. */
export function isManufacturabilityResult(
  value: unknown,
): value is ManufacturabilityResult {
  return (
    typeof value === "object" &&
    value !== null &&
    "findings" in value &&
    "ai_review" in value &&
    "counts" in value
  );
}

// --- Cost estimate (Goal 4) -------------------------------------------------
// Mirrors backend `services/costing/models.py`. Amounts are US dollars.

export interface CostLine {
  key: string;
  label: string;
  amount: number;
  /** The arithmetic behind the amount, with its inputs. */
  working: string;
}

export interface CostEstimate {
  currency: string;
  process: string;
  material: string;
  quantity: number;
  unit_cost: number;
  batch_cost: number;
  unit_cost_low: number;
  unit_cost_high: number;
  per_unit: CostLine[];
  per_batch: CostLine[];
  amortised_per_unit: number;
  // Absent on estimates saved before these options existed.
  tolerance?: ToleranceClass;
  finish?: SurfaceFinish;
  margin_percent?: number;
  margin_per_unit?: number;
  cycle_minutes: number;
  part_mass_g: number;
  quantity_curve: { quantity: number; unit_cost: number }[];
  assumptions: string[];
  rates: { name: string; value: number; unit: string; basis: string }[];
  rate_book_date: string;
  disclaimer: string;
}

/** Narrow an untyped task result to a cost estimate. */
export function isCostEstimate(value: unknown): value is CostEstimate {
  return (
    typeof value === "object" &&
    value !== null &&
    "unit_cost" in value &&
    "per_unit" in value &&
    "quantity_curve" in value
  );
}

/** Wall thickness per triangle of the viewer mesh (`/uploads/{id}/thickness`). */
export interface ThicknessMap {
  triangles: number;
  thickness_mm: (number | null)[];
  min_mm: number | null;
  median_mm: number | null;
  max_mm: number | null;
  method: string;
  note: string;
}
