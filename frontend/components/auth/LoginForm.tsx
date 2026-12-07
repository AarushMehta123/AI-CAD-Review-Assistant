"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { Alert } from "@/components/ui/Alert";
import { Field, Input } from "@/components/ui/Field";
import { ApiError } from "@/lib/api";
import { cn } from "@/lib/cn";
import { safeNext, useAuth } from "./AuthProvider";

type Mode = "signin" | "signup";

/** Sign in, or create an account, then continue to where the visitor was going. */
export function LoginForm() {
  const { status, signIn, signUp } = useAuth();
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNext(params.get("next"));

  const [mode, setMode] = useState<Mode>(params.get("mode") === "signup" ? "signup" : "signin");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ message: string; detail?: string } | null>(null);

  // Already signed in: nothing to do here.
  useEffect(() => {
    if (status === "signed-in") router.replace(next);
  }, [status, next, router]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === "signin") await signIn(email, password);
      else await signUp(name, email, password);
      router.replace(next);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? { message: err.message, detail: err.detail }
          : { message: "Something went wrong. Please try again." },
      );
      setBusy(false);
    }
  }

  function switchTo(target: Mode) {
    setMode(target);
    setError(null);
  }

  return (
    <div className="sheet-corners rounded-md border border-line bg-panel/90 p-6 shadow-[0_20px_60px_-30px_var(--glow)] sm:p-8">
      <div role="tablist" aria-label="Account" className="grid grid-cols-2 gap-1 rounded-md border border-line bg-sunken p-1">
        {(
          [
            ["signin", "Sign in"],
            ["signup", "Create account"],
          ] as const
        ).map(([value, label]) => (
          <button
            key={value}
            type="button"
            role="tab"
            aria-selected={mode === value}
            onClick={() => switchTo(value)}
            className={cn(
              "h-9 rounded text-xs font-medium transition-colors",
              mode === value
                ? "bg-accent text-on-accent"
                : "text-secondary hover:bg-hover hover:text-primary",
            )}
          >
            {label}
          </button>
        ))}
      </div>

      <h1 className="display mt-6 text-2xl text-primary">
        {mode === "signin" ? "Welcome back" : "Open a new drawing set"}
      </h1>
      <p className="mt-1.5 text-sm text-secondary">
        {mode === "signin"
          ? "Sign in to pick up your models, analyses and reports."
          : "Your uploads, analyses and reports are saved to your account."}
      </p>

      <form className="mt-6 space-y-4" onSubmit={submit} noValidate>
        {mode === "signup" ? (
          <Field label="Name" htmlFor="name">
            <Input
              id="name"
              name="name"
              autoComplete="name"
              required
              maxLength={80}
              value={name}
              onChange={(e) => setName(e.target.value)}
            />
          </Field>
        ) : null}

        <Field label="Email" htmlFor="email">
          <Input
            id="email"
            name="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </Field>

        <Field
          label="Password"
          htmlFor="password"
          hint={mode === "signup" ? "At least 8 characters." : undefined}
        >
          <Input
            id="password"
            name="password"
            type="password"
            autoComplete={mode === "signin" ? "current-password" : "new-password"}
            required
            minLength={mode === "signup" ? 8 : undefined}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </Field>

        {error ? (
          <Alert kind="danger" title={error.message}>
            {error.detail ?? null}
          </Alert>
        ) : null}

        <button
          type="submit"
          disabled={busy}
          className="inline-flex h-11 w-full items-center justify-center rounded-md bg-accent text-sm font-semibold text-on-accent transition-colors hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-60"
        >
          {busy ? "One moment…" : mode === "signin" ? "Sign in" : "Create account"}
        </button>
      </form>

      <p className="mt-5 text-center text-xs text-muted">
        {mode === "signin" ? "New here? " : "Already have an account? "}
        <button
          type="button"
          onClick={() => switchTo(mode === "signin" ? "signup" : "signin")}
          className="font-medium text-accent-text hover:underline"
        >
          {mode === "signin" ? "Create an account" : "Sign in"}
        </button>
      </p>
    </div>
  );
}
