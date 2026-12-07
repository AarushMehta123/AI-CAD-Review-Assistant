"use client";

import { animate, stagger, svg } from "animejs";
import { useRef } from "react";

import { useAnimeScope } from "@/hooks/useAnimeScope";

/**
 * A machined bracket that draws itself, then loops.
 *
 * Chosen over a generic abstract graphic because it says what the product is:
 * a part outline with hole features and dimension lines, rendered the way CAD
 * software would. The stroke-drawing effect comes from anime.js `createDrawable`.
 */
export function BlueprintDraw({ className }: { className?: string }) {
  const root = useRef<HTMLDivElement>(null);

  useAnimeScope(root, () => {
    // Outline and features draw on, hold, then clear and repeat.
    animate(svg.createDrawable(".draw-line"), {
      draw: ["0 0", "0 1"],
      duration: 2600,
      delay: stagger(180),
      ease: "inOut(3)",
      loop: true,
      alternate: true,
    });

    animate(".blueprint-node", {
      opacity: [0, 1],
      scale: [0.4, 1],
      duration: 900,
      delay: stagger(140, { start: 1400 }),
      ease: "outBack(2)",
      loop: true,
      alternate: true,
    });

    animate(".blueprint-sweep", {
      translateY: ["-100%", "100%"],
      duration: 4200,
      loop: true,
      ease: "inOut(2)",
    });
  });

  return (
    <div ref={root} className={className}>
      <div className="relative overflow-hidden rounded-lg border border-line bg-sunken/60">
        {/* Scanning highlight passing over the drawing. */}
        <div className="blueprint-sweep pointer-events-none absolute inset-x-0 h-24 bg-[linear-gradient(180deg,transparent,var(--accent-soft),transparent)] opacity-60" />

        <svg
          viewBox="0 0 320 200"
          className="relative w-full"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
          role="img"
          aria-label="Animated technical drawing of a machined bracket"
        >
          {/* Part outline */}
          <path
            className="draw-line text-accent"
            d="M40 160 L40 60 Q40 45 55 45 L150 45 L190 85 L265 85 Q280 85 280 100 L280 160 Z"
          />
          {/* Internal pocket */}
          <path
            className="draw-line text-accent/70"
            d="M70 145 L70 100 Q70 92 78 92 L135 92 L160 118 L160 145 Z"
          />
          {/* Dimension lines */}
          <path className="draw-line text-muted" d="M40 178 L280 178" />
          <path className="draw-line text-muted" d="M40 172 L40 184" />
          <path className="draw-line text-muted" d="M280 172 L280 184" />
          <path className="draw-line text-muted" d="M300 60 L300 160" />

          {/* Hole features */}
          <circle className="blueprint-node text-accent" cx="225" cy="120" r="14" />
          <circle className="blueprint-node text-accent" cx="225" cy="120" r="4" />
          <circle className="blueprint-node text-ok" cx="60" cy="62" r="5" />
          <circle className="blueprint-node text-ok" cx="140" cy="62" r="5" />
        </svg>

        <div className="flex items-center justify-between border-t border-line px-3 py-2">
          <span className="numeric text-[10px] uppercase tracking-wider text-muted">
            Bracket / illustrative
          </span>
          <span className="numeric text-[10px] text-muted">Illustration</span>
        </div>
      </div>
    </div>
  );
}
