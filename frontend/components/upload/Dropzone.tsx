"use client";

import { useRef, useState } from "react";
import type { DragEvent } from "react";

import { cn } from "@/lib/cn";
import { formatBytes } from "@/lib/format";

/**
 * Drag-and-drop CAD file input.
 *
 * Also operable by keyboard and by clicking through to a native file picker,
 * so drag-and-drop is never the only route.
 */
export function Dropzone({
  acceptedExtensions,
  maxBytes,
  disabled,
  onFile,
}: {
  acceptedExtensions: string[];
  maxBytes: number;
  disabled?: boolean;
  onFile: (file: File) => void;
}) {
  const [dragging, setDragging] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setDragging(false);
    if (disabled) return;
    const dropped = event.dataTransfer.files?.[0];
    if (dropped) onFile(dropped);
  }

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      className={cn(
        "rounded-lg border-2 border-dashed px-6 py-10 text-center transition-colors",
        dragging ? "border-accent bg-accent-soft" : "border-line-strong bg-panel",
        disabled && "opacity-60",
      )}
    >
      <input
        ref={inputRef}
        type="file"
        className="sr-only"
        accept={acceptedExtensions.join(",")}
        disabled={disabled}
        onChange={(e) => {
          const chosen = e.target.files?.[0];
          if (chosen) onFile(chosen);
          // Clear so re-selecting the same file still fires a change event.
          e.target.value = "";
        }}
        id="cad-file-input"
      />

      <p className="text-sm font-medium text-primary">
        Drag a CAD model here
      </p>
      <p className="mt-1 text-xs text-secondary">or</p>

      <button
        type="button"
        disabled={disabled}
        onClick={() => inputRef.current?.click()}
        className="mt-3 inline-flex h-9 items-center rounded-md border border-line-strong bg-panel px-4 text-sm font-medium text-primary hover:bg-hover disabled:cursor-not-allowed"
      >
        Choose a file
      </button>

      <p className="mt-4 text-xs text-muted">
        {acceptedExtensions.join(", ")} &middot; up to {formatBytes(maxBytes)}
      </p>
    </div>
  );
}
