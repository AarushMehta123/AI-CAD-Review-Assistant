"use client";

import Link from "next/link";
import { useState } from "react";

import { useAuth } from "@/components/auth/AuthProvider";
import type { ReactNode } from "react";

import { SidebarContent } from "./Sidebar";
import { ThemeToggle } from "./ThemeToggle";
import { BackendStatus } from "./BackendStatus";

/**
 * Application chrome: fixed sidebar on desktop, a disclosure drawer on mobile.
 */
export function AppShell({ children }: { children: ReactNode }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const { user, signOut } = useAuth();

  return (
    <div className="flex min-h-dvh flex-col">
      <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center gap-3 border-b border-line glass px-4">
        <button
          type="button"
          className="inline-flex size-8 items-center justify-center rounded-md border border-line-strong text-secondary lg:hidden"
          aria-expanded={menuOpen}
          aria-controls="mobile-nav"
          aria-label={menuOpen ? "Close navigation" : "Open navigation"}
          onClick={() => setMenuOpen((open) => !open)}
        >
          <span aria-hidden>{menuOpen ? "\u2715" : "\u2630"}</span>
        </button>

        <Link href="/dashboard" className="flex min-w-0 items-center gap-2.5">
          <span
            aria-hidden
            className="grid size-7 shrink-0 place-items-center border-[1.5px] border-primary font-mono text-[10px] font-semibold text-primary"
          >
            AE
          </span>
          <span className="display truncate text-sm text-primary">
            Engineering Design Assistant
          </span>
        </Link>

        <div className="ml-auto flex items-center gap-2">
          <BackendStatus />
          <ThemeToggle />
          {user ? (
            <div className="flex items-center gap-2 border-l border-line pl-2">
              <span className="hidden max-w-[10rem] truncate text-xs text-secondary sm:inline" title={user.email}>
                {user.name}
              </span>
              <button
                type="button"
                onClick={() => void signOut()}
                className="inline-flex h-8 items-center rounded-md border border-line-strong px-3 text-xs text-primary hover:bg-hover"
              >
                Sign out
              </button>
            </div>
          ) : null}
        </div>
      </header>

      <div className="flex flex-1">
        <aside className="hidden w-60 shrink-0 border-r border-line glass lg:block">
          <div className="sticky top-14">
            <SidebarContent />
          </div>
        </aside>

        {menuOpen ? (
          <div className="fixed inset-0 top-14 z-20 lg:hidden">
            <div
              className="absolute inset-0 bg-black/40"
              onClick={() => setMenuOpen(false)}
              aria-hidden
            />
            <div
              id="mobile-nav"
              className="relative h-full w-64 border-r border-line bg-panel"
            >
              <SidebarContent onNavigate={() => setMenuOpen(false)} />
            </div>
          </div>
        ) : null}

        <main className="min-w-0 flex-1">
          <div className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8">
            {children}
          </div>
        </main>
      </div>
    </div>
  );
}
