"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { useAuth } from "./AuthProvider";

/**
 * Keeps the application screens behind sign-in.
 *
 * Signed-out visitors go to /login and come back to the page they asked for.
 * This is a convenience, not the security boundary: the API refuses every
 * request for saved work without a valid session.
 */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { status, signedOutByUser, refresh } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (status !== "signed-out") return;
    // Pressing Sign out goes home; a lapsed session goes to sign-in and back.
    router.replace(
      signedOutByUser ? "/" : `/login?next=${encodeURIComponent(pathname)}`,
    );
  }, [status, signedOutByUser, pathname, router]);

  if (status === "signed-in") return <>{children}</>;

  return (
    <div className="grid min-h-dvh place-items-center px-6">
      <div className="sheet-corners max-w-sm rounded-md border border-line bg-panel/80 px-6 py-5 text-center">
        <p className="annot text-accent-text">
          {status === "unreachable" ? "Backend offline" : "Checking your session"}
        </p>
        <p className="mt-2 text-sm text-secondary">
          {status === "unreachable"
            ? "The analysis API could not be reached, so your account cannot be loaded."
            : "One moment…"}
        </p>
        {status === "unreachable" ? (
          <button
            type="button"
            onClick={() => void refresh()}
            className="mt-4 inline-flex h-9 items-center rounded-md border border-line-strong px-4 text-xs text-primary hover:bg-hover"
          >
            Try again
          </button>
        ) : null}
      </div>
    </div>
  );
}
