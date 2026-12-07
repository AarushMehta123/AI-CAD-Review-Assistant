/**
 * Navigation definition.
 *
 * `status: "planned"` marks a destination whose feature is not built yet. The
 * sidebar renders those distinctly so navigation never implies a capability
 * the platform lacks.
 */

export interface NavItem {
  href: string;
  label: string;
  status: "available" | "planned";
  /** Which project goal delivers this, shown on planned destinations. */
  planned_in?: string;
}

export const NAV_ITEMS: NavItem[] = [
  { href: "/dashboard", label: "Dashboard", status: "available" },
  { href: "/upload", label: "New Analysis", status: "available" },
  { href: "/history", label: "Analysis History", status: "available" },
  { href: "/projects", label: "Projects", status: "planned", planned_in: "Goal 1+" },
  { href: "/reports", label: "Reports", status: "available" },
  { href: "/settings", label: "Settings", status: "available" },
];
