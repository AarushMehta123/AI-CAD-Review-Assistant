"use client";

import { animate } from "animejs";
import { useRef } from "react";

import { DURATION, EASE } from "@/lib/motion";
import { useAnimeScope } from "@/hooks/useAnimeScope";
import { cn } from "@/lib/cn";

/**
 * A labelled proportion bar that grows to its value on mount.
 *
 * Unlike `Progress`, this represents a static ratio (for example, how many
 * analysis modules are live) rather than ongoing work.
 */
export function MeterBar({
  value,
  max,
  label,
  tone = "accent",
}: {
  value: number;
  max: number;
  label: string;
  tone?: "accent" | "ok" | "muted";
}) {
  const root = useRef<HTMLDivElement>(null);
  const percent = max > 0 ? Math.min(100, (value / max) * 100) : 0;

  useAnimeScope(
    root,
    () => {
      animate(".meter-fill", {
        width: ["0%", `${percent}%`],
        duration: DURATION.slow,
        ease: EASE.out,
      });
    },
    [percent],
  );

  const fill = {
    accent: "bg-accent",
    ok: "bg-ok",
    muted: "bg-neutral",
  }[tone];

  return (
    <div ref={root}>
      <div
        role="meter"
        aria-valuenow={value}
        aria-valuemin={0}
        aria-valuemax={max}
        aria-label={label}
        className="h-1.5 w-full overflow-hidden rounded-full bg-sunken"
      >
        {/* Width is set inline so the finished state is correct even when the
            animation never runs (reduced motion, no JS). */}
        <div
          className={cn("meter-fill h-full rounded-full", fill)}
          style={{ width: `${percent}%` }}
        />
      </div>
    </div>
  );
}
