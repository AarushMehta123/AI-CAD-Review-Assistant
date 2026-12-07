"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";

import { PageHeader } from "@/components/layout/PageHeader";
import { Stepper } from "@/components/layout/Stepper";
import { AiKeyPrompt } from "@/components/settings/AiKeyPrompt";
import { ModuleSelector } from "@/components/analysis/ModuleSelector";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { Field, Input, Select, Textarea } from "@/components/ui/Field";
import { LoadingRow } from "@/components/ui/Spinner";
import { useCapabilities } from "@/hooks/useCapabilities";
import { ApiError, api } from "@/lib/api";
import { formatBytes } from "@/lib/format";
import type {
  AnalysisModuleKey,
  ProcessKey,
  SurfaceFinish,
  ToleranceClass,
  UploadRecord,
} from "@/types/api";

function ConfigureAnalysis() {
  const router = useRouter();
  const params = useSearchParams();
  const uploadId = params.get("uploadId");

  const { capabilities, error: capError, loading } = useCapabilities();

  const [upload, setUpload] = useState<UploadRecord | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);

  // These hold the user's explicit choice, or null while the field is still
  // showing its derived default. Deriving avoids writing async-loaded defaults
  // back into state from an effect.
  const [nameInput, setName] = useState<string | null>(null);
  const [materialInput, setMaterialId] = useState<string | null>(null);
  const [process, setProcess] = useState<ProcessKey>("cnc_machining");
  const [quantity, setQuantity] = useState("1");
  const [moduleInput, setModules] = useState<AnalysisModuleKey[] | null>(null);
  const [notes, setNotes] = useState("");
  const [tolerance, setTolerance] = useState<ToleranceClass>("standard");
  const [finish, setFinish] = useState<SurfaceFinish>("as_made");
  const [margin, setMargin] = useState("0");

  const [errors, setErrors] = useState<Record<string, string>>({});
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<ApiError | null>(null);

  // Resolve the uploaded model this analysis is for.
  useEffect(() => {
    if (!uploadId) return;
    let cancelled = false;
    (async () => {
      try {
        const record = await api.getUpload(uploadId);
        if (cancelled) return;
        setUpload(record);
      } catch (err) {
        if (cancelled) return;
        setUploadError(
          err instanceof ApiError ? err.message : "Could not load the uploaded model.",
        );
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [uploadId]);

  // Effective values: the user's choice if made, else the default implied by
  // the loaded model and backend capabilities.
  const name = nameInput ?? upload?.filename ?? "";
  const materialId =
    materialInput ?? capabilities?.materials[0]?.id ?? "custom";
  const modules =
    moduleInput ?? capabilities?.modules.map((m) => m.module) ?? [];

  const selectedMaterial = capabilities?.materials.find((m) => m.id === materialId);

  function validate(): boolean {
    const next: Record<string, string> = {};
    const parsedQuantity = Number(quantity);

    if (!name.trim()) next.name = "Give this analysis a name.";
    if (!materialId) next.material = "Select a material.";
    if (!Number.isInteger(parsedQuantity) || parsedQuantity < 1) {
      next.quantity = "Enter a whole number of 1 or more.";
    }
    const parsedMargin = Number(margin);
    if (margin.trim() === "" || !Number.isFinite(parsedMargin) || parsedMargin < 0 || parsedMargin > 200) {
      next.margin = "Enter a percentage from 0 to 200.";
    }
    if (modules.length === 0) next.modules = "Select at least one module.";

    setErrors(next);
    return Object.keys(next).length === 0;
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (!uploadId || !validate()) return;

    setSubmitting(true);
    setSubmitError(null);
    try {
      const job = await api.createAnalysis({
        upload_id: uploadId,
        name: name.trim(),
        config: {
          material_id: materialId,
          process,
          quantity: Number(quantity),
          modules,
          notes: notes.trim() || null,
          tolerance,
          finish,
          margin_percent: Number(margin),
        },
      });
      router.push(`/analysis/${job.id}`);
    } catch (err) {
      setSubmitError(
        err instanceof ApiError
          ? err
          : new ApiError("Could not create the analysis.", 0, "unknown"),
      );
      setSubmitting(false);
    }
  }

  if (!uploadId) {
    return (
      <>
        <PageHeader title="Configure analysis" />
        <Alert kind="warn" title="No model selected">
          Start by uploading a CAD model.{" "}
          <Link href="/upload" className="font-medium text-accent-text underline">
            Go to upload
          </Link>
          .
        </Alert>
      </>
    );
  }

  return (
    <>
      <PageHeader
        title="Configure analysis"
        description="These inputs are recorded now and consumed by the analysis engines as they are built. Nothing here is calculated yet."
      />

      <Stepper current={1} />

      <AiKeyPrompt ai={capabilities?.ai} className="mb-6" />

      {capError ? (
        <Alert kind="danger" title="Backend unavailable" className="mb-6">
          {capError.message} {capError.detail}
        </Alert>
      ) : null}

      {uploadError ? (
        <Alert kind="danger" title="Model unavailable" className="mb-6">
          {uploadError}
        </Alert>
      ) : null}

      {loading ? (
        <Card>
          <CardBody>
            <LoadingRow label="Loading configuration options" />
          </CardBody>
        </Card>
      ) : capabilities ? (
        <form onSubmit={submit} noValidate className="grid gap-6 lg:grid-cols-3">
          <div className="space-y-6 lg:col-span-2">
            <Card>
              <CardHeader
                title="Analysis details"
                description="Identify this review and the part it covers."
              />
              <CardBody className="space-y-4">
                <Field label="Analysis name" htmlFor="name" error={errors.name}>
                  <Input
                    id="name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="e.g. Mounting bracket - revision B"
                  />
                </Field>

                <div className="rounded-md border border-line bg-sunken px-3 py-2.5">
                  <p className="text-[11px] font-medium uppercase tracking-wide text-muted">
                    CAD model
                  </p>
                  {upload ? (
                    <p className="mt-1 text-xs text-secondary">
                      <span className="font-medium text-primary">{upload.filename}</span>
                      {" \u00b7 "}
                      {upload.format_label}
                      {" \u00b7 "}
                      <span className="numeric">{formatBytes(upload.size_bytes)}</span>
                    </p>
                  ) : (
                    <p className="mt-1 text-xs text-muted">Loading model details</p>
                  )}
                </div>
              </CardBody>
            </Card>

            <Card>
              <CardHeader
                title="Manufacturing parameters"
                description="Used by the manufacturability review and the cost estimate."
              />
              <CardBody className="grid gap-4 sm:grid-cols-2">
                <Field
                  label="Material"
                  htmlFor="material"
                  error={errors.material}
                  hint={selectedMaterial?.note}
                >
                  <Select
                    id="material"
                    value={materialId}
                    onChange={(e) => setMaterialId(e.target.value)}
                  >
                    {capabilities.materials.map((material) => (
                      <option key={material.id} value={material.id}>
                        {material.name} ({material.category})
                      </option>
                    ))}
                    <option value="custom">Custom / other</option>
                  </Select>
                </Field>

                <Field label="Manufacturing process" htmlFor="process">
                  <Select
                    id="process"
                    value={process}
                    onChange={(e) => setProcess(e.target.value as ProcessKey)}
                  >
                    {capabilities.processes.map((option) => (
                      <option key={option.id} value={option.id}>
                        {option.label}
                      </option>
                    ))}
                  </Select>
                </Field>

                <Field
                  label="Production quantity"
                  htmlFor="quantity"
                  error={errors.quantity}
                  hint="One-off costs such as setup and tooling are shared across this many parts."
                >
                  <Input
                    id="quantity"
                    type="number"
                    min={1}
                    step={1}
                    inputMode="numeric"
                    value={quantity}
                    onChange={(e) => setQuantity(e.target.value)}
                  />
                </Field>

                <Field
                  label="Tolerance"
                  htmlFor="tolerance"
                  hint="Tighter tolerances add process time to the cost estimate."
                >
                  <Select
                    id="tolerance"
                    value={tolerance}
                    onChange={(e) => setTolerance(e.target.value as ToleranceClass)}
                  >
                    <option value="standard">Standard (about &plusmn;0.1 mm)</option>
                    <option value="tight">Tight (about &plusmn;0.05 mm)</option>
                    <option value="precision">Precision (about &plusmn;0.01 mm)</option>
                  </Select>
                </Field>

                <Field
                  label="Surface finish"
                  htmlFor="finish"
                  hint="Priced over the part's whole surface area."
                >
                  <Select
                    id="finish"
                    value={finish}
                    onChange={(e) => setFinish(e.target.value as SurfaceFinish)}
                  >
                    <option value="as_made">As made</option>
                    <option value="smooth">Smooth (blasted, tumbled or sanded)</option>
                    <option value="coated">Coated (anodised, powder coat or paint)</option>
                  </Select>
                </Field>

                <Field
                  label="Supplier margin (%)"
                  htmlFor="margin"
                  error={errors.margin}
                  hint="Added on top of cost. Leave at 0 for bare manufacturing cost."
                >
                  <Input
                    id="margin"
                    type="number"
                    min={0}
                    max={200}
                    step={1}
                    inputMode="decimal"
                    value={margin}
                    onChange={(e) => setMargin(e.target.value)}
                  />
                </Field>

                <div className="sm:col-span-2">
                  <Field
                    label="Design notes (optional)"
                    htmlFor="notes"
                    hint="Kept with the analysis for your own reference. Notes are not sent to the AI review."
                  >
                    <Textarea
                      id="notes"
                      rows={3}
                      maxLength={2000}
                      value={notes}
                      onChange={(e) => setNotes(e.target.value)}
                      placeholder="e.g. Bracket carries a 400 N static load at the outer hole."
                    />
                  </Field>
                </div>
              </CardBody>
            </Card>

            <Card>
              <CardHeader title="Analysis scope" />
              <CardBody>
                <ModuleSelector
                  modules={capabilities.modules}
                  selected={modules}
                  onChange={setModules}
                  error={errors.modules}
                />
              </CardBody>
            </Card>

            {submitError ? (
              <Alert kind="danger" title="Could not create analysis">
                {submitError.message} {submitError.detail}
              </Alert>
            ) : null}

            <div className="flex flex-wrap justify-end gap-2">
              <Link
                href="/upload"
                className="inline-flex h-10 items-center rounded-md border border-line-strong px-4 text-sm text-secondary hover:bg-hover"
              >
                Back
              </Link>
              <Button type="submit" disabled={submitting || !upload}>
                {submitting ? "Creating" : "Run analysis"}
              </Button>
            </div>
          </div>

          <div className="space-y-4">
            <Card>
              <CardHeader title="Material properties" />
              <CardBody>
                {selectedMaterial ? (
                  <dl className="space-y-2 text-xs">
                    {[
                      ["Density", `${selectedMaterial.density_kg_m3} kg/m3`],
                      ["Yield strength", `${selectedMaterial.yield_strength_mpa} MPa`],
                      ["Elastic modulus", `${selectedMaterial.elastic_modulus_gpa} GPa`],
                    ].map(([label, value]) => (
                      <div key={label} className="flex justify-between gap-3">
                        <dt className="text-secondary">{label}</dt>
                        <dd className="numeric text-primary">{value}</dd>
                      </div>
                    ))}
                  </dl>
                ) : (
                  <p className="text-xs text-secondary">
                    No catalog properties for a custom material. You will be able to
                    enter them when the analysis modules need them.
                  </p>
                )}
              </CardBody>
            </Card>

            <Alert kind="note" title="Reference data">
              Material values are nominal handbook figures that vary with temper, heat
              treatment and supplier. They are inputs for preliminary screening, not
              certified property data.
            </Alert>
          </div>
        </form>
      ) : null}
    </>
  );
}

export default function NewAnalysisPage() {
  // useSearchParams requires a Suspense boundary during prerendering.
  return (
    <Suspense fallback={<LoadingRow label="Loading configuration" />}>
      <ConfigureAnalysis />
    </Suspense>
  );
}
