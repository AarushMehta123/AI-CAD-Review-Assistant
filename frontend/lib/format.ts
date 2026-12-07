/** Presentation helpers for file sizes, dates, identifiers and measurements. */

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const units = ["KB", "MB", "GB"];
  let value = bytes / 1024;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(value >= 100 ? 0 : 1)} ${units[unit]}`;
}

export function formatDateTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "-";
  return date.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatRelative(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "-";
  const seconds = Math.round((Date.now() - date.getTime()) / 1000);
  if (seconds < 60) return "just now";
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.round(hours / 24);
  if (days < 30) return `${days} d ago`;
  return formatDateTime(iso);
}

/** Short, readable form of a content hash for display in data tables. */
export function shortHash(hash: string): string {
  return hash ? hash.slice(0, 12) : "-";
}

// --- Measurements ---------------------------------------------------------
// The backend keeps full precision; rounding happens only here, for reading.

function decimalsFor(value: number): number {
  const magnitude = Math.abs(value);
  if (magnitude >= 1000) return 0;
  if (magnitude >= 100) return 1;
  if (magnitude >= 10) return 2;
  return 3;
}

export function formatNumber(value: number, decimals = decimalsFor(value)): string {
  return value.toLocaleString(undefined, {
    minimumFractionDigits: 0,
    maximumFractionDigits: decimals,
  });
}

export function formatLength(mm: number | null | undefined): string {
  return mm == null ? "-" : `${formatNumber(mm)} mm`;
}

export function formatArea(mm2: number | null | undefined): string {
  return mm2 == null ? "-" : `${formatNumber(mm2)} mm²`;
}

export function formatVolume(mm3: number | null | undefined): string {
  return mm3 == null ? "-" : `${formatNumber(mm3)} mm³`;
}

/** Volume in cm3, the unit material suppliers and slicers quote. */
export function formatVolumeCm3(mm3: number | null | undefined): string {
  return mm3 == null ? "-" : `${formatNumber(mm3 / 1000, 2)} cm³`;
}

export function formatPercent(ratio: number | null | undefined): string {
  return ratio == null ? "-" : `${formatNumber(ratio * 100, 1)}%`;
}

/** Money with cents below $1,000 and whole dollars above, where cents are noise. */
export function formatMoney(amount: number | null | undefined, currency = "USD"): string {
  if (amount == null) return "-";
  return amount.toLocaleString(undefined, {
    style: "currency",
    currency,
    maximumFractionDigits: Math.abs(amount) >= 1000 ? 0 : 2,
  });
}
