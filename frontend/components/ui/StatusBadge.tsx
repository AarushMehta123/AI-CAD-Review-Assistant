import { Badge, type Tone } from "./Badge";
import type { JobStatus, TaskStatus } from "@/types/api";

/**
 * Status presentation is centralised so every screen describes the same state
 * with the same words. Each badge pairs colour with a text label, so the
 * meaning does not depend on colour perception.
 */

const TASK: Record<TaskStatus, { tone: Tone; label: string }> = {
  pending: { tone: "neutral", label: "Pending" },
  running: { tone: "info", label: "Running" },
  completed: { tone: "ok", label: "Completed" },
  failed: { tone: "danger", label: "Failed" },
  not_implemented: { tone: "planned", label: "Not implemented" },
};

const JOB: Record<JobStatus, { tone: Tone; label: string }> = {
  queued: { tone: "neutral", label: "Queued" },
  running: { tone: "info", label: "Running" },
  completed: { tone: "ok", label: "Completed" },
  failed: { tone: "danger", label: "Failed" },
  blocked: { tone: "planned", label: "Awaiting modules" },
};

export function TaskStatusBadge({ status }: { status: TaskStatus }) {
  const { tone, label } = TASK[status] ?? TASK.pending;
  return <Badge tone={tone}>{label}</Badge>;
}

export function JobStatusBadge({ status }: { status: JobStatus }) {
  const { tone, label } = JOB[status] ?? JOB.queued;
  return <Badge tone={tone}>{label}</Badge>;
}
