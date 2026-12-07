"use client";

import { animate } from "animejs";
import { useEffect, useRef, useState } from "react";

import { DURATION, EASE, prefersReducedMotion } from "@/lib/motion";

/**
 * Counts up to `value` when it changes.
 *
 * Engineering dashboards show counts that shift as work lands; animating the
 * transition makes the change visible instead of a silent swap.
 *
 * `value` remains the source of truth: the in-flight number is held separately
 * and dropped the moment the animation ends, so the displayed figure is always
 * exact at rest - and exact immediately under reduced motion.
 */
export function AnimatedNumber({
  value,
  className,
}: {
  value: number;
  className?: string;
}) {
  const [inFlight, setInFlight] = useState<number | null>(null);
  const previous = useRef(value);

  useEffect(() => {
    const from = previous.current;
    previous.current = value;

    if (from === value || prefersReducedMotion()) return;

    const proxy = { n: from };
    const animation = animate(proxy, {
      n: value,
      duration: DURATION.count,
      ease: EASE.out,
      onUpdate: () => setInFlight(Math.round(proxy.n)),
      onComplete: () => setInFlight(null),
    });

    return () => {
      animation.revert();
      setInFlight(null);
    };
  }, [value]);

  // aria-live is deliberately absent: intermediate values are decorative and
  // would be announced as a stream of noise.
  return <span className={className}>{inFlight ?? value}</span>;
}
