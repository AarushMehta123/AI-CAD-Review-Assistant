"use client";

import { animate } from "animejs";
import { useEffect, useRef } from "react";

import { cn } from "@/lib/cn";
import { useAnimeScope } from "@/hooks/useAnimeScope";

/**
 * Transient status pill, centred over the workspace.
 *
 * Shown only for events that actually happened - an upload completing, a job
 * being created. It never reports analysis outcomes, because none are computed.
 */
export function Toast({
  message,
  tone = "ok",
  onDismiss,
  duration = 4000,
}: {
  message: string;
  tone?: "ok" | "info" | "danger";
  onDismiss: () => void;
  duration?: number;
}) {
  const root = useRef<HTMLDivElement>(null);

  useAnimeScope(root, () => {
    animate(root.current!, {
      opacity: [0, 1],
      translateY: [-14, 0],
      scale: [0.96, 1],
      duration: 380,
      ease: "outBack(1.6)",
    });
  });

  useEffect(() => {
    const timer = setTimeout(onDismiss, duration);
    return () => clearTimeout(timer);
  }, [duration, onDismiss]);

  const styles = {
    ok: "border-ok/40 bg-ok-soft text-primary",
    info: "border-line bg-info-soft text-primary",
    danger: "border-danger/40 bg-danger-soft text-primary",
  }[tone];

  return (
    <div
      ref={root}
      role="status"
      className={cn(
        "pointer-events-auto flex items-center gap-2.5 rounded-full border px-4 py-2 text-xs font-medium shadow-lg backdrop-blur-md",
        styles,
      )}
    >
      <span
        aria-hidden
        className={cn(
          "grid size-4 place-items-center rounded-full text-[10px] text-on-accent",
          tone === "ok" ? "bg-ok" : tone === "danger" ? "bg-danger" : "bg-accent",
        )}
      >
        {tone === "danger" ? "!" : "\u2713"}
      </span>
      {message}
    </div>
  );
}
