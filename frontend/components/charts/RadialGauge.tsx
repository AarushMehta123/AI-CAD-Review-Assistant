"use client";

import { animate } from "animejs";
import { useRef, useState } from "react";

import { useAnimeScope } from "@/hooks/useAnimeScope";

/**
 * Arc gauge for a single ratio, animated from empty on mount.
 *
 * Used for genuinely-known proportions (analysis modules live, storage in use).
 * It is not used for engineering quantities, which are not computed yet.
 */
export function RadialGauge({
  value,
  max,
  label,
  unit,
}: {
  value: number;
  max: number;
  label: string;
  unit?: string;
}) {
  const root = useRef<HTMLDivElement>(null);
  const [shown, setShown] = useState(value);

  const size = 120;
  const stroke = 9;
  const radius = (size - stroke) / 2;
  // Three-quarter arc, opening at the bottom like an instrument dial.
  const circumference = 2 * Math.PI * radius;
  const arc = circumference * 0.75;
  const ratio = max > 0 ? Math.min(1, value / max) : 0;

  useAnimeScope(
    root,
    () => {
      const proxy = { v: 0 };
      animate(proxy, {
        v: value,
        duration: 1100,
        ease: "out(3)",
        onUpdate: () => setShown(proxy.v),
        onComplete: () => setShown(value),
      });

      animate(".gauge-arc", {
        strokeDashoffset: [arc, arc - arc * ratio],
        duration: 1100,
        ease: "out(3)",
      });
    },
    [value, max],
  );

  return (
    <div ref={root} className="flex flex-col items-center">
      <svg width={size} height={size} className="-rotate-[225deg]" aria-hidden>
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="var(--border-default)"
          strokeWidth={stroke}
          strokeDasharray={`${arc} ${circumference}`}
          strokeLinecap="round"
        />
        <circle
          className="gauge-arc"
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="var(--accent)"
          strokeWidth={stroke}
          strokeDasharray={`${arc} ${circumference}`}
          strokeDashoffset={arc - arc * ratio}
          strokeLinecap="round"
        />
      </svg>

      <div className="-mt-[4.6rem] flex flex-col items-center pb-6">
        <span className="numeric text-2xl font-semibold text-primary">
          {Number.isInteger(value) ? Math.round(shown) : shown.toFixed(2)}
        </span>
        {unit ? (
          <span className="text-[10px] uppercase tracking-wider text-muted">
            {unit}
          </span>
        ) : null}
      </div>

      <span className="mt-1 text-[11px] text-secondary">{label}</span>
    </div>
  );
}
