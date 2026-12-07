"use client";

import { useEffect, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type { ThicknessMap } from "@/types/api";

export type ThicknessState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "ready"; map: ThicknessMap }
  | { status: "error"; message: string };

/** Fetch the wall-thickness map only once the viewer asks for it. */
export function useThicknessMap(uploadId: string | null | undefined, wanted: boolean): ThicknessState {
  const [result, setResult] = useState<{ id: string; state: ThicknessState } | null>(null);

  useEffect(() => {
    if (!uploadId || !wanted) return;
    if (result?.id === uploadId && result.state.status !== "error") return;

    let cancelled = false;
    api
      .getThickness(uploadId)
      .then((map) => {
        if (!cancelled) setResult({ id: uploadId, state: { status: "ready", map } });
      })
      .catch((err) => {
        if (cancelled) return;
        const message =
          err instanceof ApiError ? [err.message, err.detail].filter(Boolean).join(" ") : "The thickness map could not be loaded.";
        setResult({ id: uploadId, state: { status: "error", message } });
      });
    return () => {
      cancelled = true;
    };
  }, [uploadId, wanted, result]);

  if (!uploadId || !wanted) return { status: "idle" };
  if (!result || result.id !== uploadId) return { status: "loading" };
  return result.state;
}
