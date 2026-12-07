"use client";

import { createScope } from "animejs";
import { useEffect, type RefObject } from "react";

import { prefersReducedMotion } from "@/lib/motion";

/** A builder may return a cleanup function, which the scope runs on revert. */
type Builder = () => void | (() => void);

/**
 * Runs anime.js inside a scope bound to a container element.
 *
 * A scope keeps selectors local to the container and reverts every animation
 * it created on cleanup, which matters under React strict mode and fast
 * refresh where effects run more than once.
 *
 * Two conditions skip the builder entirely, because entrance animations start
 * from `opacity: 0` and only reach their resting state once frames are being
 * drawn:
 *
 *  - reduced motion, which is the viewer's explicit request; and
 *  - a hidden document, where `requestAnimationFrame` does not fire. Building
 *    then would leave the content invisible until the tab is focused, so the
 *    animation is deferred until the page is actually on screen.
 *
 * Components therefore render their finished state by default and treat
 * animation strictly as an enhancement.
 *
 * `deps` declares when the animation should be rebuilt.
 */
export function useAnimeScope(
  root: RefObject<HTMLElement | null>,
  build: Builder,
  deps: unknown[] = [],
) {
  useEffect(() => {
    const element = root.current;
    if (!element) return;
    if (prefersReducedMotion()) return;

    let scope: ReturnType<typeof createScope> | null = null;

    const start = () => {
      if (scope || !root.current) return;
      scope = createScope({ root: root.current }).add(() => build());
    };

    if (document.hidden) {
      // Play the entrance the first time the viewer actually sees the page.
      const onVisible = () => {
        if (document.hidden) return;
        document.removeEventListener("visibilitychange", onVisible);
        start();
      };
      document.addEventListener("visibilitychange", onVisible);
      return () => {
        document.removeEventListener("visibilitychange", onVisible);
        scope?.revert();
      };
    }

    start();
    return () => {
      scope?.revert();
    };
    // The `deps` argument is the intended re-run contract for callers.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
}
