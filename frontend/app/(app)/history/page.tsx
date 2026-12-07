"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { RecentAnalyses } from "@/components/dashboard/RecentAnalyses";
import { PageHeader } from "@/components/layout/PageHeader";
import { Alert } from "@/components/ui/Alert";
import { Card, CardBody } from "@/components/ui/Card";
import { LoadingRow } from "@/components/ui/Spinner";
import { ApiError, api } from "@/lib/api";
import type { AnalysisJob } from "@/types/api";

export default function HistoryPage() {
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
        setError(
          err instanceof ApiError ? err.message : "Could not load analysis history.",
        );
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const newAnalysisLink = (
    <Link
      href="/upload"
      className="inline-flex h-9 items-center rounded-md bg-accent px-4 text-sm font-medium text-on-accent hover:bg-accent-hover"
    >
      New Analysis
    </Link>
  );

  return (
    <>
      <PageHeader
        title="Analysis history"
        description="Every analysis created in this environment."
        actions={newAnalysisLink}
      />

      {error ? (
        <Alert kind="danger" title="Could not load history" className="mb-6">
          {error}
        </Alert>
      ) : null}

      <Card>
        <CardBody className="p-0 sm:p-0">
          {jobs === null ? (
            <LoadingRow label="Loading analyses" />
          ) : (
            <RecentAnalyses jobs={jobs} emptyAction={newAnalysisLink} />
          )}
        </CardBody>
      </Card>
    </>
  );
}
