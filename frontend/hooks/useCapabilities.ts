"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type { Capabilities } from "@/types/api";

/**
 * Loads the backend capability manifest.
 *
 * The UI derives its supported-format list, material options and
 * implemented-vs-planned badges from this, so the interface cannot claim
 * something the backend does not actually provide.
 */
export function useCapabilities() {
  const [data, setData] = useState<Capabilities | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [loading, setLoading] = useState(true);
  // Bumping this re-runs the fetch. Kept as state rather than calling a
  // setState-ful loader directly from the effect body.
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;

    (async () => {
      try {
        const result = await api.capabilities();
        if (!cancelled) {
          setData(result);
          setError(null);
        }
      } catch (err) {
        if (cancelled) return;
        setError(
          err instanceof ApiError
            ? err
            : new ApiError("Unexpected error loading capabilities.", 0, "unknown"),
        );
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
    };
  }, [attempt]);

  const reload = useCallback(() => {
    setLoading(true);
    setAttempt((n) => n + 1);
  }, []);

  return { capabilities: data, error, loading, reload };
}
