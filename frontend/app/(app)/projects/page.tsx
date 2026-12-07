import { PageHeader } from "@/components/layout/PageHeader";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";

export const metadata = { title: "Projects" };

/**
 * Placeholder for grouping analyses into projects.
 *
 * The route exists so navigation is complete and the future feature has a
 * home, but it states plainly that nothing is implemented behind it.
 */
export default function ProjectsPage() {
  return (
    <>
      <PageHeader
        title="Projects"
        description="Group related analyses, revisions and models into a single project."
      />
      <Card>
        <CardHeader title="Not implemented yet" />
        <CardBody>
          <EmptyState
            title="Projects are not available in this build"
            description="Analyses are currently tracked individually and listed under Analysis History. Project grouping, revision comparison and per-project settings are planned once the analysis engines produce results worth comparing."
          />
        </CardBody>
      </Card>
    </>
  );
}
