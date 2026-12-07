import { Alert } from "@/components/ui/Alert";
import { Badge, type Tone } from "@/components/ui/Badge";
import { formatNumber } from "@/lib/format";
import type {
  AiReview,
  DfmFinding,
  DfmMeasurement,
  ManufacturabilityResult,
  Severity,
} from "@/types/api";

const SEVERITY: Record<Severity, { tone: Tone; label: string; hint: string }> = {
  high: { tone: "danger", label: "Blocking", hint: "Cannot be made as drawn" },
  medium: { tone: "warn", label: "Concern", hint: "Expect cost or quality problems" },
  low: { tone: "info", label: "Minor", hint: "Worth a look" },
  info: { tone: "neutral", label: "Note", hint: "Context or a limit of the analysis" },
};

const ORDER: Severity[] = ["high", "medium", "low", "info"];

/**
 * Design review for one part.
 *
 * The rule findings are the substance and come first; the AI commentary is
 * attached to the finding it explains, so a reader can always see the
 * measurement behind the prose.
 */
export function ManufacturabilityView({
  result,
  selectedId = null,
  onShowOnPart,
}: {
  result: ManufacturabilityResult;
  selectedId?: string | null;
  /** When given, findings with a location offer to show it in the 3D viewer. */
  onShowOnPart?: (id: string) => void;
}) {
  const notes = new Map(result.ai_review.notes.map((n) => [n.finding_id, n]));
  const order = new Map(result.ai_review.notes.map((n) => [n.finding_id, n.priority]));

  // Where the AI ranked findings, follow it; anything it did not rank keeps
  // rule order behind those it did.
  const findings = [...result.findings].sort(
    (a, b) => (order.get(a.id) ?? 99) - (order.get(b.id) ?? 99),
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2">
        {ORDER.filter((s) => (result.counts[s] ?? 0) > 0).map((s) => (
          <Badge key={s} tone={SEVERITY[s].tone}>
            {result.counts[s]} {SEVERITY[s].label.toLowerCase()}
          </Badge>
        ))}
        {result.findings.length === 0 ? (
          <Badge tone="ok">No issues found</Badge>
        ) : null}
        <span className="text-[11px] text-muted">
          against {result.process.replaceAll("_", " ")} limits
        </span>
      </div>

      <AiSummary review={result.ai_review} />

      {findings.length === 0 ? (
        <p className="text-xs leading-relaxed text-secondary">
          No rule was triggered for this process. That means nothing measurable
          crossed a published limit - not that the design is approved.
        </p>
      ) : (
        <ol className="space-y-3">
          {findings.map((finding) => (
            <FindingCard
              key={finding.id}
              finding={finding}
              note={notes.get(finding.id)}
              selected={selectedId === finding.id}
              onShowOnPart={onShowOnPart}
            />
          ))}
        </ol>
      )}

      <p className="text-[11px] leading-relaxed text-muted">{result.basis}</p>
    </div>
  );
}

function FindingCard({
  finding,
  note,
  selected,
  onShowOnPart,
}: {
  finding: DfmFinding;
  note?: { explanation: string; suggestion?: string | null };
  selected: boolean;
  onShowOnPart?: (id: string) => void;
}) {
  const severity = SEVERITY[finding.severity];
  const places = finding.locations?.length ?? 0;
  return (
    <li className={selected ? "rounded-lg border border-accent bg-panel p-4 ring-1 ring-accent/40" : "rounded-lg border border-line bg-panel p-4"}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <h4 className="text-sm font-semibold text-primary">{finding.title}</h4>
        <Badge tone={severity.tone}>{severity.label}</Badge>
      </div>

      <p className="mt-1.5 text-xs leading-relaxed text-secondary">{finding.detail}</p>

      <dl className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-[11px]">
        <Measured label="Measured" value={finding.measured} strong />
        {finding.limit ? <Measured label="Limit" value={finding.limit} /> : null}
      </dl>

      {finding.suggestion ? (
        <p className="mt-2 text-xs leading-relaxed text-secondary">
          <span className="font-medium text-primary">Fix: </span>
          {finding.suggestion}
        </p>
      ) : null}

      {note ? (
        <div className="mt-3 rounded-md border-l-2 border-accent bg-sunken px-3 py-2">
          <p className="text-xs leading-relaxed text-secondary">{note.explanation}</p>
          {note.suggestion ? (
            <p className="mt-1.5 text-xs leading-relaxed text-secondary">{note.suggestion}</p>
          ) : null}
          <p className="mt-1.5 text-[10px] uppercase tracking-wider text-muted">AI interpretation</p>
        </div>
      ) : null}

      <div className="mt-2 flex flex-wrap items-center justify-between gap-2">
        <p className="text-[10px] text-muted">{finding.basis}</p>
        {onShowOnPart ? (
          places > 0 ? (
            <button
              type="button"
              onClick={() => onShowOnPart(finding.id)}
              className="inline-flex h-7 items-center rounded-md border border-line-strong px-2.5 text-[11px] text-secondary transition-colors hover:bg-hover hover:text-primary"
            >
              Show on part{places > 1 ? ` (${places})` : ""}
            </button>
          ) : (
            <span className="text-[10px] text-muted">Applies to the whole part</span>
          )
        ) : null}
      </div>
    </li>
  );
}

function Measured({
  label,
  value,
  strong = false,
}: {
  label: string;
  value: DfmMeasurement;
  strong?: boolean;
}) {
  const shown =
    value.text ??
    (value.value == null ? "-" : `${formatNumber(value.value)}${value.unit ? ` ${value.unit}` : ""}`);
  return (
    <div className="flex gap-1.5">
      <dt className="text-muted">
        {label} &middot; {value.name}
      </dt>
      <dd className={strong ? "numeric font-medium text-primary" : "numeric text-secondary"}>
        {shown}
      </dd>
    </div>
  );
}

function AiSummary({ review }: { review: AiReview }) {
  if (!review.available) {
    return (
      <Alert kind="note" title="No AI interpretation">
        {review.reason} The findings below are unaffected: they come from
        measured geometry and process limits, not from the AI.
      </Alert>
    );
  }

  return (
    <section className="rounded-lg border border-line bg-sunken p-4">
      <header className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-[11px] font-semibold uppercase tracking-wider text-secondary">
          Review summary
        </h3>
        {review.overall_risk ? (
          <Badge tone={SEVERITY[review.overall_risk].tone}>
            {review.overall_risk} risk
          </Badge>
        ) : null}
      </header>

      {review.summary ? (
        <p className="text-xs leading-relaxed text-secondary">{review.summary}</p>
      ) : null}

      {review.questions.length > 0 ? (
        <div className="mt-3">
          <p className="text-[11px] font-medium text-primary">
            What the review would need to go further
          </p>
          <ul className="mt-1 list-disc space-y-0.5 pl-4 text-xs leading-relaxed text-secondary">
            {review.questions.map((question) => (
              <li key={question}>{question}</li>
            ))}
          </ul>
        </div>
      ) : null}

      {review.unverified_figures.length > 0 ? (
        <Alert kind="warn" title="Unverified figures" className="mt-3">
          The AI text mentions {review.unverified_figures.join(", ")}, which match
          no measurement supplied to it. Treat those numbers as unfounded.
        </Alert>
      ) : null}

      <p className="mt-3 text-[10px] leading-relaxed text-muted">
        {review.disclaimer}
        {review.provider ? ` Generated by ${review.provider} (${review.model}).` : null}
      </p>
    </section>
  );
}
