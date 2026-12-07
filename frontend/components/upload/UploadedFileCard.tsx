"use client";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Progress } from "@/components/ui/Progress";
import { Spinner } from "@/components/ui/Spinner";
import { formatBytes, shortHash } from "@/lib/format";
import type { UploadPhase } from "@/hooks/useCadUpload";
import type { UploadRecord } from "@/types/api";

export function UploadedFileCard({
  file,
  record,
  phase,
  progress,
  error,
  detail,
  onRemove,
  onCancel,
}: {
  file: File;
  record: UploadRecord | null;
  phase: UploadPhase;
  progress: number;
  error: string | null;
  detail: string | null;
  onRemove: () => void;
  onCancel: () => void;
}) {
  return (
    <div className="rounded-lg border border-line bg-panel p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-sm font-medium text-primary" title={file.name}>
            {file.name}
          </p>
          <p className="mt-0.5 text-xs text-secondary">
            <span className="numeric">{formatBytes(file.size)}</span>
            {record ? (
              <>
                {" \u00b7 "}
                {record.format_label}
                {" \u00b7 SHA-256 "}
                <span className="numeric">{shortHash(record.content_hash)}</span>
              </>
            ) : null}
          </p>
        </div>

        <div className="flex shrink-0 items-center gap-2">
          {phase === "uploading" ? (
            <Badge tone="info">
              <Spinner className="size-3" /> Uploading
            </Badge>
          ) : null}
          {phase === "done" ? <Badge tone="ok">Uploaded</Badge> : null}
          {phase === "error" ? <Badge tone="danger">Failed</Badge> : null}

          {phase === "uploading" ? (
            <Button variant="secondary" size="sm" onClick={onCancel}>
              Cancel
            </Button>
          ) : (
            <Button variant="danger" size="sm" onClick={onRemove}>
              Remove
            </Button>
          )}
        </div>
      </div>

      {phase === "uploading" ? (
        <div className="mt-3 space-y-1.5">
          <Progress value={progress} label={`Uploading ${file.name}`} />
          <p className="numeric text-right text-[11px] text-muted">{progress}%</p>
        </div>
      ) : null}

      {phase === "error" && error ? (
        <div className="mt-3 rounded-md border border-danger/40 bg-danger-soft px-3 py-2">
          <p className="text-xs font-medium text-primary">{error}</p>
          {detail ? (
            <p className="mt-0.5 text-xs text-secondary">{detail}</p>
          ) : null}
        </div>
      ) : null}

      {phase === "done" ? (
        <p className="mt-3 rounded-md border border-line bg-sunken px-3 py-2 text-xs leading-relaxed text-secondary">
          Stored as working data and validated. The model is measured when you
          run an analysis with Geometry Analysis selected.
        </p>
      ) : null}
    </div>
  );
}
