"use client";

import { animate } from "animejs";
import { useRef, type ReactNode } from "react";

import { cn } from "@/lib/cn";
import { useAnimeScope } from "@/hooks/useAnimeScope";

/**
 * A translucent panel docked over the viewport, in the manner of a CAD
 * application's tool palettes.
 *
 * Collapsible because the model underneath is the point: the user can clear
 * the view without losing the panel.
 */
export function FloatingPanel({
  title,
  children,
  className,
  dense = false,
}: {
  title: string;
  children: ReactNode;
  className?: string;
  dense?: boolean;
}) {
  const root = useRef<HTMLElement>(null);

  useAnimeScope(root, () => {
    animate(root.current!, {
      opacity: [0, 1],
      translateX: [-10, 0],
      duration: 460,
      ease: "out(3)",
    });
  });

  return (
    <section
      ref={root}
      className={cn(
        "rounded-lg border border-line bg-[var(--panel-float)] backdrop-blur-md",
        className,
      )}
    >
      <header className="flex items-center justify-between border-b border-line-subtle px-3 py-2">
        <h3 className="text-[11px] font-semibold uppercase tracking-wider text-secondary">
          {title}
        </h3>
      </header>
      <div className={dense ? "p-2" : "p-3"}>{children}</div>
    </section>
  );
}
