"use client";

import Link from "next/link";

import { useAuth } from "@/components/auth/AuthProvider";
import { ThemeToggle } from "@/components/layout/ThemeToggle";

/** Header for the landing page: identity, theme, and a way in. */
export function IntroHeader() {
  const { status } = useAuth();
  const signedIn = status === "signed-in";

  return (
    <header className="sticky top-0 z-30 border-b border-line-subtle bg-base/80 backdrop-blur-md">
      <div className="mx-auto flex h-16 w-full max-w-5xl items-center gap-3 px-5">
        <Link href="/" className="flex items-center gap-2.5">
          <span
            aria-hidden
            className="grid size-7 place-items-center border-[1.5px] border-primary font-mono text-[10px] font-semibold text-primary"
          >
            AE
          </span>
          <span className="display text-sm text-primary">Engineering Design Assistant</span>
        </Link>

        <div className="ml-auto flex items-center gap-2">
          <ThemeToggle />
          {signedIn ? (
            <Link
              href="/dashboard"
              className="inline-flex h-8 items-center rounded-md bg-accent px-3.5 text-xs font-semibold text-on-accent transition-colors hover:bg-accent-hover"
            >
              Open the app
            </Link>
          ) : (
            <>
              <Link
                href="/login"
                className="hidden h-8 items-center rounded-md px-3 text-xs text-secondary transition-colors hover:bg-hover hover:text-primary sm:inline-flex"
              >
                Sign in
              </Link>
              <Link
                href="/login?mode=signup"
                className="inline-flex h-8 items-center rounded-md bg-accent px-3.5 text-xs font-semibold text-on-accent transition-colors hover:bg-accent-hover"
              >
                Get started
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
