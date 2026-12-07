"use client";

import { animate, stagger } from "animejs";
import Link from "next/link";
import { useRef } from "react";

import { DataTable, Td } from "@/components/ui/DataTable";
import { EmptyState } from "@/components/ui/EmptyState";
import { JobStatusBadge } from "@/components/ui/StatusBadge";
import { formatRelative } from "@/lib/format";
import { DURATION, EASE } from "@/lib/motion";
import { useAnimeScope } from "@/hooks/useAnimeScope";
import type { AnalysisJob } from "@/types/api";

export function RecentAnalyses({
  jobs,
  emptyAction,
}: {
  jobs: AnalysisJob[];
  emptyAction?: React.ReactNode;
}) {
  const root = useRef<HTMLDivElement>(null);

  // Rows arrive together from one request, so staggering them makes the list
  // read top-to-bottom instead of appearing as a single block.
  useAnimeScope(
    root,
    () => {
      animate(".job-row", {
        opacity: [0, 1],
        translateY: [8, 0],
        duration: DURATION.base,
        delay: stagger(50),
        ease: EASE.out,
      });
    },
    [jobs.length],
  );

  if (jobs.length === 0) {
    return (
      <EmptyState
        title="No analyses yet"
        description="Upload a CAD model to create your first analysis. It will appear here with its per-module status."
        action={emptyAction}
      />
    );
  }

  return (
    <div ref={root}>
      <DataTable columns={["Analysis", "Model", "Modules", "Status", "Created"]}>
      {jobs.map((job) => (
        <tr key={job.id} className="job-row hover:bg-hover">
          <Td>
            <Link
              href={`/analysis/${job.id}`}
              className="font-medium text-accent-text hover:underline"
            >
              {job.name}
            </Link>
            <span className="numeric mt-0.5 block text-[11px] text-muted">
              {job.id}
            </span>
          </Td>
          <Td>{job.upload?.filename ?? "-"}</Td>
          <Td numeric>{job.config.modules.length}</Td>
          <Td>
            <JobStatusBadge status={job.status} />
          </Td>
          <Td>{formatRelative(job.created_at)}</Td>
        </tr>
        ))}
      </DataTable>
    </div>
  );
}
