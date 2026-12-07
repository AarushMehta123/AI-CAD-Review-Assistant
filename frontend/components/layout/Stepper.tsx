import { cn } from "@/lib/cn";

/**
 * Workflow progress: Upload -> Configure -> Workspace.
 * Shows the user where they are in the analysis pipeline.
 */
const STEPS = ["Upload model", "Configure analysis", "Analysis workspace"];

export function Stepper({ current }: { current: 0 | 1 | 2 }) {
  return (
    <ol className="mb-6 flex flex-wrap items-center gap-x-2 gap-y-2 text-xs">
      {STEPS.map((label, index) => {
        const state =
          index < current ? "done" : index === current ? "current" : "todo";
        return (
          <li key={label} className="flex items-center gap-2">
            <span
              className={cn(
                "grid size-5 place-items-center rounded-full border text-[10px] font-semibold",
                state === "done" && "border-transparent bg-ok-soft text-ok",
                state === "current" && "border-accent bg-accent text-on-accent",
                state === "todo" && "border-line-strong text-muted",
              )}
              aria-hidden
            >
              {state === "done" ? "\u2713" : index + 1}
            </span>
            <span
              className={cn(
                state === "current" ? "font-medium text-primary" : "text-muted",
              )}
            >
              {label}
              {state === "current" ? (
                <span className="sr-only"> (current step)</span>
              ) : null}
            </span>
            {index < STEPS.length - 1 ? (
              <span aria-hidden className="ml-1 text-muted">
                /
              </span>
            ) : null}
          </li>
        );
      })}
    </ol>
  );
}
