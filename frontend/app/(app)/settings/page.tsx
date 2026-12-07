"use client";

import { PageHeader } from "@/components/layout/PageHeader";
import { AiKeyCard } from "@/components/settings/AiKeyCard";
import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { DataTable, Td } from "@/components/ui/DataTable";
import { LoadingRow } from "@/components/ui/Spinner";
import { useCapabilities } from "@/hooks/useCapabilities";
import { API_BASE_URL } from "@/lib/api";
import { formatBytes } from "@/lib/format";

/**
 * Environment and capability inspector.
 *
 * Useful during development and demonstrations: it shows exactly what the
 * connected backend reports it can do, straight from the API.
 */
export default function SettingsPage() {
  const { capabilities, error, loading } = useCapabilities();

  return (
    <>
      <PageHeader
        title="Settings"
        description="Environment configuration and the capabilities reported by the connected backend."
      />

      {error ? (
        <Alert kind="danger" title="Backend unavailable" className="mb-6">
          {error.message} {error.detail}
        </Alert>
      ) : null}

      <div id="ai-key" className="mb-6 scroll-mt-24">
        <AiKeyCard ai={capabilities?.ai} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader
            title="Environment"
            description="Set via NEXT_PUBLIC_API_BASE_URL at build time."
          />
          <CardBody>
            <dl className="space-y-2 text-xs">
              <div className="flex justify-between gap-3">
                <dt className="text-secondary">API base URL</dt>
                <dd className="numeric truncate text-primary">{API_BASE_URL}</dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-secondary">Max upload size</dt>
                <dd className="numeric text-primary">
                  {capabilities ? formatBytes(capabilities.max_upload_bytes) : "-"}
                </dd>
              </div>
              <div className="flex justify-between gap-3">
                <dt className="text-secondary">Theme</dt>
                <dd className="text-primary">Toggled from the header</dd>
              </div>
            </dl>
          </CardBody>
        </Card>

        <Card>
          <CardHeader
            title="Analysis modules"
            description="Reported by the backend analyzer registry."
          />
          <CardBody className="p-0 sm:p-0">
            {loading ? (
              <LoadingRow label="Loading modules" />
            ) : capabilities ? (
              <DataTable columns={["Module", "Status"]}>
                {capabilities.modules.map((module) => (
                  <tr key={module.module}>
                    <Td className="font-medium text-primary">
                      {module.label}
                      <span className="mt-0.5 block max-w-sm text-[11px] font-normal leading-relaxed text-muted">
                        {module.description}
                      </span>
                    </Td>
                    <Td>
                      {module.implemented ? (
                        <Badge tone="ok">Available</Badge>
                      ) : (
                        <Badge tone="planned">{module.planned_in}</Badge>
                      )}
                    </Td>
                  </tr>
                ))}
              </DataTable>
            ) : (
              <p className="px-5 py-6 text-xs text-secondary">
                Unavailable while the backend is unreachable.
              </p>
            )}
          </CardBody>
        </Card>
      </div>

      <Alert kind="note" className="mt-6" title="Scope of this prototype">
        This is a capstone prototype for educational and preliminary design
        assistance. It is not certified engineering software and does not replace
        professional CAD/CAE tools or qualified engineering review.
      </Alert>
    </>
  );
}
