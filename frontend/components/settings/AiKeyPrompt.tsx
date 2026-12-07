"use client";

import Link from "next/link";
import { useSyncExternalStore } from "react";

import { Alert } from "@/components/ui/Alert";
import { readVisitorKey, subscribeToKey } from "@/lib/visitorKey";
import type { AiInfo } from "@/types/api";

/** Where a visitor gets a free key for the provider this site uses. */
export const KEY_SOURCES: Record<string, { label: string; href: string }> = {
  gemini: { label: "Google AI Studio", href: "https://aistudio.google.com/apikey" },
  openrouter: { label: "OpenRouter", href: "https://openrouter.ai/keys" },
};

/** True when the AI review only runs on a key the visitor brings. */
export function needsVisitorKey(ai: AiInfo | undefined): boolean {
  return Boolean(ai && ai.accepts_visitor_key && !ai.enabled);
}

/**
 * Asks the visitor to add their own AI key when this site has none to lend.
 *
 * Renders nothing once a key is saved in this browser, or when the site
 * provides the AI review itself.
 */
export function AiKeyPrompt({ ai, className }: { ai: AiInfo | undefined; className?: string }) {
  // Server render and first paint assume a key is present, so the prompt never
  // flashes for someone who already added one.
  const saved = useSyncExternalStore(subscribeToKey, readVisitorKey, () => "pending");

  if (!ai || !needsVisitorKey(ai) || saved) return null;

  const source = KEY_SOURCES[ai.provider];

  return (
    <Alert kind="warn" title="Add your own AI API key" className={className}>
      The design checks run without one, but the written AI interpretation uses
      your own key.{" "}
      {source ? (
        <>
          Get a free key from{" "}
          <a
            href={source.href}
            target="_blank"
            rel="noreferrer"
            className="font-medium text-accent-text underline"
          >
            {source.label}
          </a>
          , then{" "}
        </>
      ) : null}
      <Link href="/settings#ai-key" className="font-medium text-accent-text underline">
        add it in Settings
      </Link>
      . It stays in this browser.
    </Alert>
  );
}
