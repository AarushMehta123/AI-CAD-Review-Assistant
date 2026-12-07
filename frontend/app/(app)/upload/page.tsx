"use client";

import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";

import { PageHeader } from "@/components/layout/PageHeader";
import { Stepper } from "@/components/layout/Stepper";
import { Alert } from "@/components/ui/Alert";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { LoadingRow } from "@/components/ui/Spinner";
import { Dropzone } from "@/components/upload/Dropzone";
import { FormatSupportTable } from "@/components/upload/FormatSupportTable";
import { UploadedFileCard } from "@/components/upload/UploadedFileCard";
import { useCadUpload } from "@/hooks/useCadUpload";
import { useCapabilities } from "@/hooks/useCapabilities";

// three.js cannot render on the server, so the viewport is client-only.
const CadViewport = dynamic(
  () => import("@/components/viewport/CadViewport").then((m) => m.CadViewport),
  {
    ssr: false,
    loading: () => (
      <div className="h-[22rem] animate-pulse rounded-lg border border-line bg-[var(--viewport-bg)]" />
    ),
  },
);

export default function UploadPage() {
  const router = useRouter();
  const { capabilities, error: capError, loading } = useCapabilities();

  const acceptedExtensions =
    capabilities?.formats.flatMap((f) => f.extensions) ?? [];
  const maxBytes = capabilities?.max_upload_bytes ?? 0;

  const upload = useCadUpload({ acceptedExtensions, maxBytes });

  return (
    <>
      <PageHeader
        title="Upload CAD model"
        description="Select the model you want reviewed. The file is validated and stored as working data for the analysis step; it is never sent to an external service."
      />

      <Stepper current={0} />

      {capError ? (
        <Alert kind="danger" title="Backend unavailable" className="mb-6">
          {capError.message} {capError.detail}
        </Alert>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          {loading ? (
            <Card>
              <CardBody>
                <LoadingRow label="Loading supported formats" />
              </CardBody>
            </Card>
          ) : upload.file ? (
            <UploadedFileCard
              file={upload.file}
              record={upload.record}
              phase={upload.phase}
              progress={upload.progress}
              error={upload.error}
              detail={upload.detail}
              onRemove={upload.reset}
              onCancel={upload.cancel}
            />
          ) : (
            <Dropzone
              acceptedExtensions={acceptedExtensions}
              maxBytes={maxBytes}
              disabled={!capabilities}
              onFile={upload.start}
            />
          )}

          {upload.phase === "done" && upload.record ? (
            <CadViewport compact uploadId={upload.record.id} filename={upload.record.filename} />
          ) : null}

          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-xs text-muted">
              {upload.phase === "done"
                ? "Model uploaded. Continue to choose material, process and analysis modules."
                : "Upload a model to continue."}
            </p>
            <div className="flex gap-2">
              {upload.file ? (
                <Button variant="secondary" onClick={upload.reset}>
                  Replace file
                </Button>
              ) : null}
              <Button
                disabled={upload.phase !== "done" || !upload.record}
                onClick={() =>
                  router.push(`/analysis/new?uploadId=${upload.record!.id}`)
                }
              >
                Continue to analysis
              </Button>
            </div>
          </div>
        </div>

        <Card>
          <CardHeader
            title="Before you upload"
            description="What the platform does with your file today."
          />
          <CardBody className="space-y-3 text-xs leading-relaxed text-secondary">
            <p>
              <span className="font-medium text-primary">Validated:</span> file
              extension and size are checked by the backend, not just the browser.
            </p>
            <p>
              <span className="font-medium text-primary">Stored locally:</span>{" "}
              the file is written to the backend&apos;s working directory so the
              analysis step can read it. You can remove it at any time.
            </p>
            <p>
              <span className="font-medium text-primary">Measured on analysis:</span>{" "}
              once uploaded, the model is shown in the 3D viewer. When you run
              Geometry Analysis, Open CASCADE measures dimensions, volume,
              surface area, wall thickness and holes. FreeCAD projects are read
              directly, so no export is needed.
            </p>
            <p>
              <span className="font-medium text-primary">Not shared:</span> CAD
              files are never transmitted to an external AI service.
            </p>
          </CardBody>
        </Card>
      </div>

      <Card className="mt-6">
        <CardHeader
          title="Supported formats"
          description="Accepted for upload today. The right-hand column shows whether geometry can be read from each format yet."
        />
        <CardBody className="p-0 sm:p-0">
          {capabilities ? (
            <FormatSupportTable formats={capabilities.formats} />
          ) : (
            <p className="px-5 py-6 text-xs text-secondary">
              Unavailable while the backend is unreachable.
            </p>
          )}
        </CardBody>
      </Card>
    </>
  );
}
