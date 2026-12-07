import Link from "next/link";

import { PageHeader } from "@/components/layout/PageHeader";
import { EmptyState } from "@/components/ui/EmptyState";

export default function NotFound() {
  return (
    <>
      <PageHeader title="Page not found" />
      <EmptyState
        title="That page does not exist"
        description="The link may be out of date, or the analysis may have been removed."
        action={
          <Link
            href="/dashboard"
            className="inline-flex h-9 items-center rounded-md bg-accent px-4 text-sm font-medium text-on-accent hover:bg-accent-hover"
          >
            Back to dashboard
          </Link>
        }
      />
    </>
  );
}
