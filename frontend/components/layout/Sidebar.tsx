"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/lib/cn";
import { NAV_ITEMS } from "./nav";

export function SidebarContent({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();

  return (
    <nav aria-label="Main" className="flex h-full flex-col">
      <ul className="flex-1 space-y-0.5 p-3">
        {NAV_ITEMS.map((item) => {
          const active =
            pathname === item.href || pathname.startsWith(`${item.href}/`);
          const planned = item.status === "planned";

          return (
            <li key={item.href}>
              <Link
                href={item.href}
                onClick={onNavigate}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex items-center justify-between gap-2 rounded-md px-3 py-2 text-sm transition-colors",
                  active
                    ? "bg-accent-soft font-medium text-accent-text"
                    : "text-secondary hover:bg-hover hover:text-primary",
                )}
              >
                <span>{item.label}</span>
                {planned ? (
                  <span
                    className="rounded border border-dashed border-line-strong px-1.5 py-px text-[10px] text-muted"
                    title={`Planned - ${item.planned_in}`}
                  >
                    Planned
                  </span>
                ) : null}
              </Link>
            </li>
          );
        })}
      </ul>

      <div className="border-t border-line-subtle p-3">
        <p className="text-[10px] leading-relaxed text-muted">
          Capstone prototype. Preliminary design assistance only - not a
          substitute for professional engineering review or certified CAE
          software.
        </p>
      </div>
    </nav>
  );
}
