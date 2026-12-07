"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { GoalRoadmap } from "@/components/dashboard/GoalRoadmap";
import { PipelineFlow } from "@/components/dashboard/PipelineFlow";
import { RecentAnalyses } from "@/components/dashboard/RecentAnalyses";
import { StatCard } from "@/components/dashboard/StatCard";
import { LineChart } from "@/components/charts/LineChart";
import { PageHeader } from "@/components/layout/PageHeader";
import { AiKeyPrompt } from "@/components/settings/AiKeyPrompt";
import { Alert } from "@/components/ui/Alert";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { Reveal } from "@/components/ui/Reveal";
import { LoadingRow } from "@/components/ui/Spinner";
import { FormatSupportTable } from "@/components/upload/FormatSupportTable";
import { useCapabilities } from "@/hooks/useCapabilities";
import { ApiError, api } from "@/lib/api";
import { formatBytes } from "@/lib/format";
import type { AnalysisJob, UploadRecord } from "@/types/api";

export default function DashboardPage() {
  const { capabilities, error: capError, loading: capLoading } = useCapabilities();
  const [jobs, setJobs] = useState<AnalysisJob[] | null>(null);
  const [uploads, setUploads] = useState<UploadRecord[] | null>(null);
  const [listError, setListError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        const [jobList, uploadList] = await Promise.all([
          api.listAnalyses(),
          api.listUploads(),
        ]);
        if (cancelled) return;
        setJobs(jobList);
        setUploads(uploadList);
      } catch (err) {
        if (cancelled) return;
        setJobs([]);
        setUploads([]);
        setListError(
          err instanceof ApiError ? err.message : "Could not load recent activity.",
        );
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const liveModules = capabilities
    ? capabilities.modules.filter((m) => m.implemented).length
    : null;

  /** Real measured series: bytes per uploaded model, oldest first. */
  const sizeSeries = useMemo(() => {
    if (!uploads) return [];
    return [...uploads]
      .sort((a, b) => a.created_at.localeCompare(b.created_at))
      .map((u) => u.size_bytes);
  }, [uploads]);

  const storageBytes = useMemo(
    () => (uploads ?? []).reduce((total, u) => total + u.size_bytes, 0),
    [uploads],
  );

  const newAnalysisLink = (
    <Link
      href="/upload"
      className="inline-flex h-9 items-center rounded-md bg-accent px-4 text-sm font-medium text-on-accent transition-colors hover:bg-accent-hover"
    >
      New analysis
    </Link>
  );

  return (
    <>
      <PageHeader
        title="Dashboard"
        description="Your models, analyses and what the platform can currently do with them."
        actions={newAnalysisLink}
      />

      {capError ? (
        <Alert kind="danger" title="Backend unavailable" className="mb-6">
          {capError.message} {capError.detail}
        </Alert>
      ) : null}

      <AiKeyPrompt ai={capabilities?.ai} className="mb-6" />

      {listError && !capError ? (
        <Alert kind="warn" title="Could not load recent activity" className="mb-6">
          {listError}
        </Alert>
      ) : null}

      <Reveal className="mb-6 grid gap-3 sm:grid-cols-3" gap={70}>
        <StatCard
          label="Analyses"
          value={jobs === null ? null : jobs.length}
          hint="Created in this environment"
        />
        <StatCard
          label="Models uploaded"
          value={uploads === null ? null : uploads.length}
          hint={`${formatBytes(storageBytes)} stored as working data`}
        />
        <StatCard
          label="Analysis modules live"
          value={liveModules}
          suffix={capabilities ? `/ ${capabilities.modules.length}` : undefined}
          meter={
            capabilities
              ? { value: liveModules ?? 0, max: capabilities.modules.length }
              : undefined
          }
        />
      </Reveal>

      <div className="mb-6 grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader
            title="Recent analyses"
            description="Every analysis you have created, newest first."
            actions={
              <Link
                href="/history"
                className="inline-flex h-8 items-center rounded-md border border-line-strong px-3 text-xs text-secondary hover:bg-hover"
              >
                View all
              </Link>
            }
          />
          <CardBody className="p-0 sm:p-0">
            {jobs === null ? (
              <LoadingRow label="Loading analyses" />
            ) : (
              <RecentAnalyses jobs={jobs.slice(0, 5)} emptyAction={newAnalysisLink} />
            )}
          </CardBody>
        </Card>

        <div className="space-y-6">
          <Card>
            <CardHeader
              title="Model size trend"
              description="Bytes per uploaded model, oldest first."
            />
            <CardBody>
              <LineChart points={sizeSeries} label="Uploaded model size" height={72} />
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Project status" description="What is built versus planned." />
            <CardBody>
              <GoalRoadmap />
            </CardBody>
          </Card>
        </div>
      </div>

      <Card className="mb-6">
        <CardHeader
          title="Processing pipeline"
          description="Geometry is measured deterministically before the AI interprets it."
        />
        <CardBody>
          <PipelineFlow />
        </CardBody>
      </Card>

      <Card>
        <CardHeader
          title="Supported CAD formats"
          description="Accepted, validated and measured with the Open CASCADE geometry engine."
        />
        <CardBody className="p-0 sm:p-0">
          {capLoading ? (
            <LoadingRow label="Loading formats" />
          ) : capabilities ? (
            <FormatSupportTable formats={capabilities.formats} />
          ) : (
            <p className="px-5 py-6 text-xs text-secondary">
              Format information is unavailable while the backend is unreachable.
            </p>
          )}
        </CardBody>
      </Card>
    </>
  );
}
