"use client";

/**
 * The visitor's own AI API key.
 *
 * Held in this browser only. It is sent with an analysis request so the
 * interpretation is charged to the visitor's own free quota instead of the
 * operator's shared one, and the server uses it for that request without
 * storing it.
 *
 * `localStorage` rather than a cookie: a cookie would travel with every
 * request to every endpoint, including ones that have no business seeing it.
 */
const STORAGE_KEY = "aieda-visitor-api-key";

export function readVisitorKey(): string | null {
  try {
    return window.localStorage.getItem(STORAGE_KEY);
  } catch {
    // Private browsing or blocked storage: behave as if no key were set.
    return null;
  }
}

/**
 * Notify subscribers that the stored key changed.
 *
 * `useSyncExternalStore` needs a subscription to re-render when the value
 * changes; `storage` events only fire in *other* tabs, so saving in this tab
 * dispatches its own event.
 */
const listeners = new Set<() => void>();

export function subscribeToKey(onChange: () => void): () => void {
  listeners.add(onChange);
  window.addEventListener("storage", onChange);
  return () => {
    listeners.delete(onChange);
    window.removeEventListener("storage", onChange);
  };
}

export function saveVisitorKey(key: string): void {
  try {
    const trimmed = key.trim();
    if (trimmed) window.localStorage.setItem(STORAGE_KEY, trimmed);
    else window.localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Nothing to do: the key simply will not persist.
  }
  listeners.forEach((notify) => notify());
}

export function clearVisitorKey(): void {
  saveVisitorKey("");
}

/** Show enough to recognise a key, never enough to use it. */
export function maskKey(key: string): string {
  if (key.length <= 8) return "*".repeat(key.length);
  return `${key.slice(0, 4)}${"*".repeat(Math.max(4, key.length - 8))}${key.slice(-4)}`;
}
