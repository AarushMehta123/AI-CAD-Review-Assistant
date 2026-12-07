import { cn } from "@/lib/cn";
import type { ReactNode } from "react";

type Kind = "info" | "warn" | "danger" | "note";

const KINDS: Record<Kind, { box: string; label: string }> = {
  info: { box: "border-line bg-info-soft text-primary", label: "Note" },
  warn: { box: "border-warn/40 bg-warn-soft text-primary", label: "Warning" },
  danger: { box: "border-danger/40 bg-danger-soft text-primary", label: "Error" },
  note: { box: "border-line bg-sunken text-secondary", label: "Note" },
};

export function Alert({
  kind = "info",
  title,
  children,
  className,
}: {
  kind?: Kind;
  title?: string;
  children: ReactNode;
  className?: string;
}) {
  const style = KINDS[kind];
  return (
    <div
      role={kind === "danger" ? "alert" : "note"}
      className={cn("rounded-md border px-4 py-3 text-xs leading-relaxed", style.box, className)}
    >
      {title ? (
        <p className="mb-1 text-xs font-semibold text-primary">{title}</p>
      ) : null}
      <div className={title ? "text-secondary" : undefined}>{children}</div>
    </div>
  );
}
