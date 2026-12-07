"use client";

import { useState, useSyncExternalStore } from "react";

import { Alert } from "@/components/ui/Alert";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardBody, CardHeader } from "@/components/ui/Card";
import {
  clearVisitorKey,
  maskKey,
  readVisitorKey,
  saveVisitorKey,
  subscribeToKey,
} from "@/lib/visitorKey";
import { KEY_SOURCES, needsVisitorKey } from "@/components/settings/AiKeyPrompt";
import type { AiInfo } from "@/types/api";

/**
 * Lets a visitor use their own AI quota instead of the operator's.
 *
 * The key stays in this browser and is attached only to analysis requests.
 * Nothing about it is stored on the server, which is stated here rather than
 * merely being true.
 */
export function AiKeyCard({ ai }: { ai: AiInfo | undefined }) {
  // `undefined` until the browser has been read: localStorage does not exist
  // during server rendering, and reading it in an effect that immediately
  // sets state causes a second render pass. `useSyncExternalStore` reads it
  // during render with a server-safe fallback instead.
  const saved = useSyncExternalStore(subscribeToKey, readVisitorKey, () => null);
  const [draft, setDraft] = useState("");
  const [justSaved, setJustSaved] = useState(false);

  if (!ai) return null;

  if (!ai.accepts_visitor_key) {
    return (
      <Card>
        <CardHeader title="AI interpretation" description={ai.note} />
        <CardBody>
          <Badge tone={ai.enabled ? "ok" : "planned"}>
            {ai.enabled ? `Provided by this site (${ai.provider})` : "Not available here"}
          </Badge>
          <p className="mt-3 text-xs leading-relaxed text-secondary">
            {ai.enabled
              ? "No key is needed. The design findings never depend on it."
              : "Design findings are still produced in full; only the written interpretation is missing."}
          </p>
        </CardBody>
      </Card>
    );
  }

  const required = needsVisitorKey(ai);
  const source = KEY_SOURCES[ai.provider];

  const apply = (value: string) => {
    saveVisitorKey(value);
    setDraft("");
    setJustSaved(Boolean(value.trim()));
  };

  return (
    <Card>
      <CardHeader
        title="Your AI API key"
        description={
          required
            ? "Needed for the written AI interpretation. This site does not provide a shared key."
            : "Optional. Use your own free quota instead of this site's shared one."
        }
      />
      <CardBody className="space-y-4">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          {saved ? (
            <>
              <Badge tone="ok">Using your key</Badge>
              <span className="numeric text-muted">{maskKey(saved)}</span>
            </>
          ) : (
            <>
              <Badge tone={ai.enabled ? "info" : "warn"}>
                {ai.enabled ? "Using this site's shared key" : "No key added yet"}
              </Badge>
              {typeof ai.shared_remaining_today === "number" ? (
                <span className="text-muted">
                  {ai.shared_remaining_today} shared review(s) left today
                  {ai.per_hour_per_visitor ? `, ${ai.per_hour_per_visitor} per visitor per hour` : ""}
                </span>
              ) : null}
            </>
          )}
        </div>

        <div className="flex flex-wrap items-end gap-2">
          <label className="flex-1">
            <span className="mb-1 block text-xs font-medium text-primary">API key</span>
            <input
              type="password"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder={saved ? "Replace the stored key" : "Paste your key"}
              autoComplete="off"
              spellCheck={false}
              className="h-9 w-full rounded-md border border-line bg-panel px-3 text-xs text-primary placeholder:text-muted focus:border-accent focus:outline-none"
            />
          </label>
          <Button onClick={() => apply(draft)} disabled={!draft.trim()}>
            Save key
          </Button>
          {saved ? (
            <Button
              variant="secondary"
              onClick={() => {
                clearVisitorKey();
                setJustSaved(false);
              }}
            >
              Remove
            </Button>
          ) : null}
        </div>

        {justSaved ? (
          <Alert kind="note" title="Key saved in this browser">
            Your next analysis will use it.
          </Alert>
        ) : null}

        <div className="space-y-1.5 text-[11px] leading-relaxed text-muted">
          {source ? (
            <p>
              Get a free key from{" "}
              <a
                href={source.href}
                target="_blank"
                rel="noreferrer"
                className="font-medium text-accent-text underline"
              >
                {source.label}
              </a>
              .
            </p>
          ) : null}
          <p>{ai.note}</p>
          <p>
            The key is stored in this browser only and sent with your analysis
            requests so the provider bills your own free quota. This site does
            not store it; clearing your browser data removes it.
          </p>
        </div>
      </CardBody>
    </Card>
  );
}
