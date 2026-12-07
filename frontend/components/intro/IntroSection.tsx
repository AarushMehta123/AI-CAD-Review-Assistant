"use client";

import { animate, onScroll, stagger } from "animejs";
import { useRef, type ReactNode } from "react";

import { useAnimeScope } from "@/hooks/useAnimeScope";
import { cn } from "@/lib/cn";

/**
 * Section wrapper that eases its children in as they arrive.
 *
 * Scroll-linked rather than mount-linked, so content further down the page is
 * animated when it is actually looked at.
 */
export function IntroSection({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  const root = useRef<HTMLElement>(null);

  useAnimeScope(root, () => {
    animate(".intro-item", {
      opacity: [0, 1],
      translateY: [16, 0],
      duration: 620,
      delay: stagger(80),
      ease: "out(3)",
      // Play when the section scrolls into view rather than on page load, so
      // content below the fold animates when it is actually looked at.
      autoplay: onScroll({
        container: undefined,
        enter: "bottom-=80 top",
        repeat: false,
      }),
    });
  });

  return (
    <section ref={root} className={cn("mx-auto w-full max-w-5xl px-5", className)}>
      {children}
    </section>
  );
}
