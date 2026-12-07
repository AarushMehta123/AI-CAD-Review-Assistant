"use client";

import { useSyncExternalStore } from "react";

type Theme = "light" | "dark";

/**
 * The applied theme lives on <html data-theme>, set by `ThemeScript` before
 * paint. This subscribes to that attribute rather than keeping a second copy
 * of the state, which keeps the toggle correct even if the theme is changed
 * elsewhere.
 */
function subscribe(onChange: () => void) {
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ["data-theme"],
  });
  return () => observer.disconnect();
}

function getSnapshot(): Theme {
  return document.documentElement.getAttribute("data-theme") === "dark"
    ? "dark"
    : "light";
}

/** The server cannot know the stored theme; it renders the default sheet. */
function getServerSnapshot(): Theme {
  return "dark";
}

export function ThemeToggle() {
  const theme = useSyncExternalStore(subscribe, getSnapshot, getServerSnapshot);
  const next: Theme = theme === "dark" ? "light" : "dark";

  function toggle() {
    document.documentElement.setAttribute("data-theme", next);
    try {
      localStorage.setItem("aieda-theme", next);
    } catch {
      // Storage can be unavailable (private mode); the toggle still applies
      // for this page view.
    }
  }

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={`Switch to ${next === "dark" ? "blueprint" : "paper"} theme`}
      className="inline-flex h-8 items-center rounded-md border border-line-strong px-2.5 text-xs text-secondary hover:bg-hover"
    >
      {next === "dark" ? "Blueprint" : "Paper"}
    </button>
  );
}
