"use client";

import { useCallback, useRef, useState } from "react";

import { ApiError, uploadCadFile } from "@/lib/api";
import type { UploadRecord } from "@/types/api";

export type UploadPhase = "idle" | "uploading" | "done" | "error";

/**
 * Owns the client-side upload lifecycle: validation, progress, cancellation
 * and the resulting record.
 */
export function useCadUpload(options: {
  acceptedExtensions: string[];
  maxBytes: number;
}) {
  const { acceptedExtensions, maxBytes } = options;

  const [file, setFile] = useState<File | null>(null);
  const [record, setRecord] = useState<UploadRecord | null>(null);
  const [phase, setPhase] = useState<UploadPhase>("idle");
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [detail, setDetail] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);

  /**
   * Client-side pre-check. Purely for fast feedback -- the backend performs the
   * authoritative validation, since client checks can be bypassed.
   */
  const validate = useCallback(
    (candidate: File): string | null => {
      const dot = candidate.name.lastIndexOf(".");
      const ext = dot === -1 ? "" : candidate.name.slice(dot).toLowerCase();

      if (!ext) return "This file has no extension, so its format cannot be determined.";
      if (!acceptedExtensions.includes(ext)) {
        return `${ext} files are not supported. Accepted formats: ${acceptedExtensions.join(", ")}.`;
      }
      if (candidate.size === 0) return "This file is empty.";
      if (candidate.size > maxBytes) {
        return `This file is larger than the ${Math.round(maxBytes / (1024 * 1024))} MB limit.`;
      }
      return null;
    },
    [acceptedExtensions, maxBytes],
  );

  const reset = useCallback(() => {
    controller.current?.abort();
    controller.current = null;
    setFile(null);
    setRecord(null);
    setPhase("idle");
    setProgress(0);
    setError(null);
    setDetail(null);
  }, []);

  const start = useCallback(
    async (candidate: File) => {
      const problem = validate(candidate);
      setFile(candidate);
      setRecord(null);
      setDetail(null);

      if (problem) {
        setPhase("error");
        setError(problem);
        return;
      }

      setPhase("uploading");
      setProgress(0);
      setError(null);
      controller.current = new AbortController();

      try {
        const result = await uploadCadFile(candidate, {
          onProgress: setProgress,
          signal: controller.current.signal,
        });
        setRecord(result);
        setPhase("done");
      } catch (err) {
        const apiError =
          err instanceof ApiError
            ? err
            : new ApiError("Upload failed unexpectedly.", 0, "unknown");
        // A user-initiated cancel is not an error state.
        if (apiError.code === "aborted") {
          reset();
          return;
        }
        setPhase("error");
        setError(apiError.message);
        setDetail(apiError.detail ?? null);
      } finally {
        controller.current = null;
      }
    },
    [validate, reset],
  );

  const cancel = useCallback(() => controller.current?.abort(), []);

  return { file, record, phase, progress, error, detail, start, reset, cancel };
}
