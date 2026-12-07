"use client";

import { animate, text } from "animejs";
import { useRef } from "react";

import { useAnimeScope } from "@/hooks/useAnimeScope";
import { prefersReducedMotion } from "@/lib/motion";

/**
 * Resolves a heading out of scrambled characters, like a value settling.
 *
 * The real text is present in the DOM from the first render, so screen readers
 * and search engines see the finished string; the scramble only overwrites it
 * visually once anime.js takes over.
 */
export function ScrambleHeading({
  children,
  className,
  duration = 1600,
}: {
  children: string;
  className?: string;
  duration?: number;
}) {
  const root = useRef<HTMLHeadingElement>(null);

  useAnimeScope(
    root,
    () => {
      animate(".scramble-target", {
        text: text.scrambleText({
          // Mixed alphanumerics read as data resolving rather than as noise.
          chars: "A-Z0-9",
        }),
        duration,
        ease: "out(2)",
      });
    },
    [children],
  );

  return (
    <h1 ref={root} className={className}>
      <span className="scramble-target">{children}</span>
      {/* Announce the settled text once, not every scrambled frame. */}
      {!prefersReducedMotion() ? <span className="sr-only">{children}</span> : null}
    </h1>
  );
}
