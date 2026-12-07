"use client";

import type { ReactNode } from "react";

import { MeterBar } from "@/components/ui/MeterBar";
import { AnimatedNumber } from "@/components/ui/AnimatedNumber";

/**
 * A single dashboard metric.
 *
 * When `value` is numeric it counts up; when a `meter` is supplied the bar
 * grows alongside it. A `null` value means "not loaded yet" and renders a
 * neutral dash rather than a misleading zero.
 */
export function StatCard({
  label,
  value,
  suffix,
  hint,
  meter,
}: {
  label: string;
  value: number | null;
  /** Trailing text, e.g. "/ 4" for a ratio. */
  suffix?: ReactNode;
  hint?: string;
  meter?: { value: number; max: number };
}) {
  return (
    <div className="reveal-item glass rounded-lg border border-line px-4 py-3.5 transition-[transform,border-color] duration-200 hover:-translate-y-0.5 hover:border-line-strong">
      <p className="text-[11px] font-medium uppercase tracking-wide text-muted">
        {label}
      </p>

      <p className="numeric mt-1.5 flex items-baseline gap-1.5 text-2xl font-semibold text-primary">
        {value === null ? (
          <span className="text-muted">-</span>
        ) : (
          <AnimatedNumber value={value} />
        )}
        {suffix ? (
          <span className="text-base font-normal text-muted">{suffix}</span>
        ) : null}
      </p>

      {meter ? (
        <div className="mt-2.5">
          <MeterBar
            value={meter.value}
            max={meter.max}
            label={label}
            tone={meter.value === 0 ? "muted" : "ok"}
          />
        </div>
      ) : null}

      {hint ? <p className="mt-1.5 text-xs text-secondary">{hint}</p> : null}
    </div>
  );
}
