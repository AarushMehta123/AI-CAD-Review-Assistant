import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { LoginForm } from "@/components/auth/LoginForm";
import { ThemeToggle } from "@/components/layout/ThemeToggle";
import { DraftingScene } from "@/components/visual/scenes/DraftingScene";

export const metadata: Metadata = {
  title: "Sign in",
  description: "Sign in to your AI Engineering Design Assistant account.",
};

export default function LoginPage() {
  return (
    <div className="flex min-h-dvh flex-col">
      <header className="mx-auto flex h-16 w-full max-w-6xl items-center gap-3 px-5">
        <Link href="/" className="flex items-center gap-2.5">
          <span aria-hidden className="grid size-7 place-items-center border-[1.5px] border-primary font-mono text-[10px] font-semibold text-primary">
            AE
          </span>
          <span className="display text-sm text-primary">Engineering Design Assistant</span>
        </Link>
        <div className="ml-auto">
          <ThemeToggle />
        </div>
      </header>

      <main className="mx-auto grid w-full max-w-6xl flex-1 items-center gap-10 px-5 pb-16 lg:grid-cols-[1fr_minmax(0,420px)]">
        <div className="hidden lg:block">
          <p className="annot text-accent-text">Sheet 01 · Sign in</p>
          <p className="display mt-3 max-w-md text-3xl leading-tight text-primary">
            Every model you review is kept on your account, ready when you come back.
          </p>
          <div className="mt-8 overflow-hidden rounded-md border border-line">
            <DraftingScene />
          </div>
        </div>

        <Suspense fallback={<div className="h-[460px] rounded-md border border-line bg-panel/60" />}>
          <LoginForm />
        </Suspense>
      </main>
    </div>
  );
}
