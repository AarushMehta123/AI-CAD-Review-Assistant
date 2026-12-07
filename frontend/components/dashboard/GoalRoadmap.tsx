"use client";

import { animate, stagger } from "animejs";
import { useRef } from "react";

import { Badge } from "@/components/ui/Badge";
import { MeterBar } from "@/components/ui/MeterBar";
import { DURATION, EASE } from "@/lib/motion";
import { useAnimeScope } from "@/hooks/useAnimeScope";

/**
 * Project status panel.
 *
 * This is a capstone prototype, so the dashboard states plainly which goals are
 * built and which are planned rather than implying a finished product.
 */
const GOALS: { id: string; title: string; done: boolean }[] = [
  { id: "Goal 1", title: "Web platform, upload workflow and analysis interface", done: true },
  { id: "Goal 2", title: "OCCT CAD processing and geometry extraction", done: true },
  { id: "Goal 3", title: "AI design review agent", done: true },
  { id: "Goal 4", title: "Manufacturing cost estimation", done: true },
  { id: "Goal 5", title: "Interactive 3D viewer with issue highlighting", done: true },
  { id: "Goal 6", title: "Professional engineering reports", done: true },
  { id: "Goal 7", title: "Validation against reference components", done: true },
  { id: "Goal 8", title: "Deployment", done: false },
];

const COMPLETED = GOALS.filter((g) => g.done).length;

export function GoalRoadmap() {
  const root = useRef<HTMLDivElement>(null);

  useAnimeScope(root, () => {
    animate(".goal-row", {
      opacity: [0, 1],
      translateX: [-8, 0],
      duration: DURATION.base,
      delay: stagger(45, { start: 120 }),
      ease: EASE.out,
    });
  });

  return (
    <div ref={root}>
      <div className="mb-4">
        <div className="mb-1.5 flex items-baseline justify-between">
          <span className="text-xs text-secondary">Goals delivered</span>
          <span className="numeric text-xs font-medium text-primary">
            {COMPLETED} / {GOALS.length}
          </span>
        </div>
        <MeterBar
          value={COMPLETED}
          max={GOALS.length}
          label="Project goals delivered"
          tone="ok"
        />
      </div>

      <ul className="space-y-2">
        {GOALS.map((goal) => (
          <li key={goal.id} className="goal-row flex items-start gap-3">
            <span className="numeric mt-px w-12 shrink-0 text-[11px] text-muted">
              {goal.id}
            </span>
            <span className="min-w-0 flex-1 text-xs leading-relaxed text-secondary">
              {goal.title}
            </span>
            {goal.done ? (
              <Badge tone="ok">Built</Badge>
            ) : (
              <Badge tone="planned">Planned</Badge>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
