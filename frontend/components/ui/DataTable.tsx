import { cn } from "@/lib/cn";
import type { ReactNode } from "react";

/**
 * Measurement table. Wrapped in a horizontal scroll container so dense
 * engineering data never forces the page itself to scroll sideways.
 */
export function DataTable({
  columns,
  children,
  className,
}: {
  columns: ReactNode[];
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("overflow-x-auto", className)}>
      <table className="w-full min-w-[36rem] border-collapse text-left text-xs">
        <thead>
          <tr className="border-b border-line">
            {columns.map((col, i) => (
              <th
                key={i}
                scope="col"
                className="px-3 py-2 font-semibold uppercase tracking-wide text-muted text-[10px]"
              >
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-[color:var(--border-subtle)]">
          {children}
        </tbody>
      </table>
    </div>
  );
}

export function Td({
  children,
  numeric,
  className,
}: {
  children: ReactNode;
  numeric?: boolean;
  className?: string;
}) {
  return (
    <td
      className={cn(
        "px-3 py-2.5 align-middle text-secondary",
        numeric && "numeric text-primary",
        className,
      )}
    >
      {children}
    </td>
  );
}
