"use client";

import { animate, stagger } from "animejs";
import { useRef, type ReactNode } from "react";

import { DURATION, EASE } from "@/lib/motion";
import { useAnimeScope } from "@/hooks/useAnimeScope";

/**
 * Fades and lifts direct children into place on mount, one after another.
 *
 * Children render fully visible in markup; the effect only applies once
 * anime.js takes over, so the content is correct with JavaScript disabled or
 * reduced motion enabled.
 */
export function Reveal({
  children,
  className,
  delay = 0,
  gap = 60,
}: {
  children: ReactNode;
  className?: string;
  /** Delay before the first child starts, in ms. */
  delay?: number;
  /** Spacing between each child's start, in ms. */
  gap?: number;
}) {
  const root = useRef<HTMLDivElement>(null);

  useAnimeScope(root, () => {
    animate(".reveal-item", {
      opacity: [0, 1],
      translateY: [12, 0],
      duration: DURATION.base,
      delay: stagger(gap, { start: delay }),
      ease: EASE.out,
    });
  });

  return (
    <div ref={root} className={className}>
      {children}
    </div>
  );
}
