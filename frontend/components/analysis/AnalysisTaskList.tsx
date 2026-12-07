import { TaskStatusBadge } from "@/components/ui/StatusBadge";
import { formatMoney } from "@/lib/format";
import {
  isCostEstimate,
  isGeometryReport,
  isManufacturabilityResult,
  type AnalysisTask,
} from "@/types/api";

/**
 * Per-module status panel in the analysis workspace.
 *
 * Where a module has no result, this says so and why. It does not render
 * placeholder numbers.
 */
export function AnalysisTaskList({ tasks }: { tasks: AnalysisTask[] }) {
  return (
    <ul className="divide-y divide-[color:var(--border-subtle)]">
      {tasks.map((task) => (
        <li
          key={task.module}
          className="flex flex-wrap items-start justify-between gap-3 px-5 py-3.5"
        >
          <div className="min-w-0">
            <p className="text-sm font-medium text-primary">{task.label}</p>
            {task.message ? (
              <p className="mt-0.5 max-w-xl text-xs leading-relaxed text-secondary">
                {task.message}
              </p>
            ) : null}
            {task.status === "completed" && isGeometryReport(task.result) ? (
              <p className="mt-0.5 text-xs text-secondary">
                Measured in {Math.round(task.result.computed_in_ms)} ms. Full
                report in the Geometry section.
              </p>
            ) : task.status === "completed" && isManufacturabilityResult(task.result) ? (
              <p className="mt-0.5 text-xs text-secondary">
                {task.result.findings.length === 0
                  ? "No issues found against the chosen process limits."
                  : `${task.result.findings.length} finding(s). Full review below.`}
              </p>
            ) : task.status === "completed" && isCostEstimate(task.result) ? (
              <p className="mt-0.5 text-xs text-secondary">
                {formatMoney(task.result.unit_cost, task.result.currency)} per part at{" "}
                {task.result.quantity}. Breakdown in the Cost estimate section.
              </p>
            ) : task.status === "completed" && task.result ? (
              <pre className="numeric mt-2 max-w-xl overflow-x-auto rounded border border-line bg-sunken p-2 text-[11px] text-secondary">
                {JSON.stringify(task.result, null, 2)}
              </pre>
            ) : null}
          </div>
          <TaskStatusBadge status={task.status} />
        </li>
      ))}
    </ul>
  );
}
