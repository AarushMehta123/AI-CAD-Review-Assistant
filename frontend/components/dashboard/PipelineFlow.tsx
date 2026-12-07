"use client";

import { animate, stagger } from "animejs";
import { useRef } from "react";

import { useAnimeScope } from "@/hooks/useAnimeScope";
import { cn } from "@/lib/cn";

/**
 * The processing pipeline, with a pulse travelling along it.
 *
 * This doubles as documentation: it shows the architectural rule that
 * deterministic geometry and engineering maths run *before* the AI, which only
 * ever interprets verified numbers. Stages that are not built yet are marked,
 * so the animation never implies work is happening.
 */
const STAGES = [
  { key: "upload", label: "CAD upload", detail: "Validated + stored", live: true },
  { key: "occt", label: "OCCT geometry", detail: "Measured", live: true },
  { key: "analysis", label: "Engineering analysis", detail: "DFM rules + cost", live: true },
  { key: "ai", label: "AI interpretation", detail: "Explains findings", live: true },
];

export function PipelineFlow() {
  const root = useRef<HTMLDivElement>(null);

  useAnimeScope(root, () => {
    // A pulse runs the length of the pipeline on a loop.
    animate(".pipe-pulse", {
      left: ["0%", "100%"],
      opacity: [0, 1, 1, 0],
      duration: 3200,
      loop: true,
      ease: "inOut(2)",
    });

    // Live stages breathe; pending stages stay still.
    animate(".stage-live-dot", {
      scale: [1, 1.6, 1],
      opacity: [1, 0.4, 1],
      duration: 2000,
      loop: true,
      ease: "inOut(2)",
    });

    animate(".stage-card", {
      opacity: [0, 1],
      translateY: [10, 0],
      duration: 500,
      delay: stagger(90),
      ease: "out(3)",
    });
  });

  return (
    <div ref={root}>
      {/* Connector track with the travelling pulse. */}
      <div className="relative mb-4 hidden h-px bg-line sm:block">
        <span className="pipe-pulse absolute -top-[3px] size-1.5 rounded-full bg-accent shadow-[0_0_12px_3px_var(--accent)]" />
      </div>

      <ol className="grid gap-3 sm:grid-cols-4">
        {STAGES.map((stage) => (
          <li
            key={stage.key}
            className={cn(
              "stage-card rounded-lg border px-3 py-2.5",
              stage.live
                ? "border-ok/40 bg-ok-soft/40"
                : "border-dashed border-line-strong bg-panel/40",
            )}
          >
            <div className="flex items-center gap-2">
              <span
                className={cn(
                  "size-1.5 rounded-full",
                  stage.live ? "stage-live-dot bg-ok" : "bg-neutral",
                )}
                aria-hidden
              />
              <span className="text-xs font-medium text-primary">{stage.label}</span>
            </div>
            <p className="mt-1 pl-3.5 text-[11px] text-muted">{stage.detail}</p>
          </li>
        ))}
      </ol>
    </div>
  );
}
