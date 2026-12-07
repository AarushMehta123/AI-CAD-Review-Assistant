"use client";

import { animate, svg } from "animejs";
import { useRef } from "react";

import { useAnimeScope } from "@/hooks/useAnimeScope";

/**
 * Minimal SVG line chart that draws itself in.
 *
 * Hand-rolled rather than pulling in a charting library: the dashboard needs
 * one small trend shape, and a dependency for that would not pay for itself.
 *
 * `points` are real values supplied by the caller. With fewer than two points
 * the component renders an explicit empty state instead of inventing a curve.
 */
export function LineChart({
  points,
  label,
  height = 64,
}: {
  points: number[];
  label: string;
  height?: number;
}) {
  const root = useRef<HTMLDivElement>(null);

  useAnimeScope(
    root,
    () => {
      animate(svg.createDrawable(".chart-line"), {
        draw: ["0 0", "0 1"],
        duration: 1100,
        ease: "inOut(3)",
      });
      animate(".chart-area", { opacity: [0, 1], duration: 900, ease: "out(2)" });
    },
    [points.join(",")],
  );

  if (points.length < 2) {
    return (
      <div
        className="flex items-center justify-center rounded border border-dashed border-line-strong text-[10px] text-muted"
        style={{ height }}
      >
        Not enough data yet
      </div>
    );
  }

  const width = 200;
  const max = Math.max(...points);
  const min = Math.min(...points);
  const span = max - min || 1;
  const stepX = width / (points.length - 1);

  const coords = points.map((value, i) => {
    const x = i * stepX;
    // Inset by 4px top and bottom so the stroke is never clipped.
    const y = height - 4 - ((value - min) / span) * (height - 8);
    return [x, y] as const;
  });

  const line = coords.map(([x, y], i) => `${i === 0 ? "M" : "L"}${x.toFixed(1)} ${y.toFixed(1)}`).join(" ");
  const area = `${line} L${width} ${height} L0 ${height} Z`;

  return (
    <div ref={root}>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full"
        preserveAspectRatio="none"
        role="img"
        aria-label={`${label}: ${points.join(", ")}`}
      >
        <defs>
          <linearGradient id={`fill-${label.replace(/\s/g, "")}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.28" />
            <stop offset="100%" stopColor="var(--accent)" stopOpacity="0" />
          </linearGradient>
        </defs>
        <path
          className="chart-area"
          d={area}
          fill={`url(#fill-${label.replace(/\s/g, "")})`}
        />
        <path
          className="chart-line"
          d={line}
          fill="none"
          stroke="var(--accent)"
          strokeWidth="1.75"
          strokeLinecap="round"
          strokeLinejoin="round"
          vectorEffect="non-scaling-stroke"
        />
      </svg>
    </div>
  );
}
