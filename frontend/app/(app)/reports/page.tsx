"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { PageHeader } from "@/components/layout/PageHeader";
import { Alert } from "@/components/ui/Alert";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { DataTable, Td } from "@/components/ui/DataTable";
import { EmptyState } from "@/components/ui/EmptyState";
import { LoadingRow } from "@/components/ui/Spinner";
import { JobStatusBadge } from "@/components/ui/StatusBadge";
import { ApiError, api } from "@/lib/api";
import { formatRelative } from "@/lib/format";
import type { AnalysisJob } from "@/types/api";

const MODULE_LABEL: Record<string, string> = {
  geometry: "Geometry",
  manufacturability: "Design review",
  cost: "Cost",
};

/**
 * Every analysis, with its engineering report one click away.
 *
 * Reports are generated on request from the stored results, so there is
 * nothing to "create" here: each analysis already has one, and it always
 * reflects what that analysis actually produced.
 */
export default function ReportsPage() {
  const [jobs, setJobs] = useState<AnalysisJob[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const result = await api.listAnalyses();
        if (!cancelled) setJobs(result);
      } catch (err) {
        if (cancelled) return;
        setJobs([]);
        setError(err instanceof ApiError ? err.message : "Could not load analyses.");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <>
      <PageHeader
        title="Reports"
        description="A PDF engineering report for every analysis: views of the part, measurements, design findings, cost estimate and the assumptions behind them."
      />

      {error ? (
        <Alert kind="danger" title="Could not load analyses" className="mb-6">
          {error}
        </Alert>
      ) : null}

      <Card>
        <CardHeader
          title="Available reports"
          description="Generated when you download, from the analysis's stored results."
        />
        <CardBody className="p-0 sm:p-0">
          {jobs === null ? (
            <LoadingRow label="Loading analyses" />
          ) : jobs.length === 0 ? (
            <EmptyState
              title="No analyses yet"
              description="Run an analysis and its report appears here."
              action={
                <Link
                  href="/upload"
                  className="inline-flex h-9 items-center rounded-md bg-accent px-4 text-sm font-medium text-on-accent hover:bg-accent-hover"
                >
                  New analysis
                </Link>
              }
            />
          ) : (
            <DataTable columns={["Analysis", "Contains", "Status", "Created", ""]}>
              {jobs.map((job) => (
                <tr key={job.id} className="hover:bg-hover">
                  <Td>
                    <Link href={`/analysis/${job.id}`} className="font-medium text-primary hover:underline">
                      {job.name}
                    </Link>
                    <span className="block text-[11px] text-muted">
                      {job.upload?.filename ?? "Model removed"}
                    </span>
                  </Td>
                  <Td className="text-secondary">
                    {job.tasks
                      .filter((t) => t.status === "completed")
                      .map((t) => MODULE_LABEL[t.module] ?? t.module)
                      .join(", ") || "No results"}
                  </Td>
                  <Td>
                    <JobStatusBadge status={job.status} />
                  </Td>
                  <Td className="text-secondary">{formatRelative(job.created_at)}</Td>
                  <Td>
                    <a
                      href={api.reportUrl(job.id)}
                      download
                      className="inline-flex h-8 items-center whitespace-nowrap rounded-md border border-line-strong px-3 text-xs text-secondary hover:bg-hover"
                    >
                      Download PDF
                    </a>
                  </Td>
                </tr>
              ))}
            </DataTable>
          )}
        </CardBody>
      </Card>
    </>
  );
}
