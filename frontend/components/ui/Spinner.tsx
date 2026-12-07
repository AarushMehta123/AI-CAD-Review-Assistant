import { cn } from "@/lib/cn";

export function Spinner({ className }: { className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        "inline-block size-3.5 animate-spin rounded-full border-2 border-current border-r-transparent align-[-2px]",
        className,
      )}
    />
  );
}

export function LoadingRow({ label }: { label: string }) {
  return (
    <p className="flex items-center gap-2 px-1 py-6 text-xs text-secondary">
      <Spinner /> {label}
    </p>
  );
}
