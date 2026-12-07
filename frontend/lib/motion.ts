/**
 * Shared motion tokens.
 *
 * Animation here is meant to aid comprehension - showing hierarchy on entrance
 * and making changing numbers legible - not to decorate. Durations stay short
 * so the interface never feels like it is making the user wait.
 */

export const DURATION = {
  fast: 260,
  base: 420,
  slow: 700,
  count: 900,
} as const;

/** Decelerating ease: quick to start, settles softly. anime.js v4 syntax. */
export const EASE = {
  out: "out(3)",
  outBack: "outBack(1.4)",
  inOut: "inOut(2)",
} as const;

/**
 * True when the viewer asked the OS to minimise motion.
 *
 * Callers skip animation entirely and render the final state, rather than
 * running a faster version of it.
 */
export function prefersReducedMotion(): boolean {
  if (typeof window === "undefined") return false;
  return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}
