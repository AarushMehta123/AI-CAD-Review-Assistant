"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";

type State = "checking" | "online" | "offline";

/**
 * Live backend reachability indicator.
 *
 * A prototype that talks to a separately-run API should say plainly when that
 * API is down, rather than surfacing it as a confusing failure mid-workflow.
 */
export function BackendStatus() {
  const [state, setState] = useState<State>("checking");

  useEffect(() => {
    let cancelled = false;

    async function check() {
      try {
        await api.health();
        if (!cancelled) setState("online");
      } catch {
        if (!cancelled) setState("offline");
      }
    }

    check();
    const timer = setInterval(check, 30_000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, []);

  const config = {
    checking: { dot: "bg-neutral", text: "Checking API" },
    online: { dot: "bg-ok", text: "API online" },
    offline: { dot: "bg-danger", text: "API offline" },
  }[state];

  return (
    <span
      className="hidden items-center gap-1.5 rounded-md border border-line-strong px-2.5 py-1.5 text-[11px] text-secondary sm:inline-flex"
      role="status"
    >
      <span aria-hidden className={`size-1.5 rounded-full ${config.dot}`} />
      {config.text}
    </span>
  );
}
