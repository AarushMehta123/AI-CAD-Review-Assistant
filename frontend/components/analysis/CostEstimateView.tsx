import { DataTable, Td } from "@/components/ui/DataTable";
import { formatMoney, formatNumber } from "@/lib/format";
import type { CostEstimate, CostLine } from "@/types/api";

/**
 * A cost estimate that shows its working.
 *
 * The headline is deliberately followed by the breakdown, the arithmetic and
 * the rates assumed: a number someone cannot check is a number they should
 * not use, and this one is an estimate rather than a quote.
 */
export function CostEstimateView({ estimate }: { estimate: CostEstimate }) {
  const money = (value: number) => formatMoney(value, estimate.currency);
  const perUnitTotal = estimate.per_unit.reduce((sum, l) => sum + l.amount, 0);
  // Estimates saved before tolerance, finish and margin existed lack these
  // fields; they were made at the defaults, so show them as such.
  const margin = estimate.margin_per_unit ?? 0;
  const tolerance = estimate.tolerance ?? "standard";
  const finish = (estimate.finish ?? "as_made").replace("_", " ");

  return (
    <div className="space-y-6">
      <div className="grid gap-3 sm:grid-cols-3">
        <Headline
          label="Per part"
          value={money(estimate.unit_cost)}
          hint={`Likely ${money(estimate.unit_cost_low)} to ${money(estimate.unit_cost_high)}`}
        />
        <Headline
          label={`Batch of ${formatNumber(estimate.quantity, 0)}`}
          value={money(estimate.batch_cost)}
          hint={`${estimate.process}, ${estimate.material}, ${tolerance} tolerance, ${finish}`}
        />
        <Headline
          label="Cycle time"
          value={`${formatNumber(estimate.cycle_minutes)} min`}
          hint={`${formatNumber(estimate.part_mass_g)} g per part`}
        />
      </div>

      <section>
        <SectionTitle>Where the money goes</SectionTitle>
        <DataTable columns={["Cost", "Per part", "How it was worked out"]}>
          {estimate.per_unit.map((line) => (
            <Row key={line.key} line={line} amount={money(line.amount)} />
          ))}
          {estimate.per_batch.map((line) => (
            <Row
              key={line.key}
              line={line}
              amount={money(line.amount / estimate.quantity)}
              note={`${money(line.amount)} shared across ${formatNumber(estimate.quantity, 0)}`}
            />
          ))}
          {margin > 0 ? (
            <tr>
              <Td className="font-medium text-primary">Supplier margin</Td>
              <Td numeric>{money(margin)}</Td>
              <Td className="text-secondary">
                {formatNumber(estimate.margin_percent ?? 0)}% on top of cost, as you entered
              </Td>
            </tr>
          ) : null}
          <tr className="border-t border-line-strong">
            <Td className="font-semibold text-primary">Total per part</Td>
            <Td numeric className="font-semibold text-primary">
              {money(estimate.unit_cost)}
            </Td>
            <Td className="text-muted">
              {money(perUnitTotal)} every part + {money(estimate.amortised_per_unit)} share of
              one-off costs
              {margin > 0 ? ` + ${money(margin)} margin` : ""}
            </Td>
          </tr>
        </DataTable>
      </section>

      <QuantityCurve estimate={estimate} money={money} />

      <details className="rounded-lg border border-line bg-panel">
        <summary className="cursor-pointer px-4 py-3 text-xs font-medium text-primary">
          Assumptions and rates used
        </summary>
        <div className="space-y-4 border-t border-line-subtle px-4 py-4">
          <ul className="list-disc space-y-1 pl-4 text-xs leading-relaxed text-secondary">
            {estimate.assumptions.map((assumption) => (
              <li key={assumption}>{assumption}</li>
            ))}
          </ul>
          <DataTable columns={["Rate", "Value", "What it represents"]}>
            {estimate.rates.map((rate) => (
              <tr key={rate.name}>
                <Td className="text-primary">{rate.name}</Td>
                <Td numeric>
                  {formatNumber(rate.value)} {rate.unit}
                </Td>
                <Td className="text-muted">{rate.basis}</Td>
              </tr>
            ))}
          </DataTable>
          <p className="text-[11px] text-muted">
            Rate book reviewed {estimate.rate_book_date}. These are nominal figures, not any
            supplier&apos;s prices.
          </p>
        </div>
      </details>

      <p className="text-[11px] leading-relaxed text-muted">{estimate.disclaimer}</p>
    </div>
  );
}

function Row({ line, amount, note }: { line: CostLine; amount: string; note?: string }) {
  return (
    <tr>
      <Td className="font-medium text-primary">{line.label}</Td>
      <Td numeric>{amount}</Td>
      <Td className="text-secondary">
        {line.working}
        {note ? <span className="mt-0.5 block text-[11px] text-muted">{note}</span> : null}
      </Td>
    </tr>
  );
}

function QuantityCurve({
  estimate,
  money,
}: {
  estimate: CostEstimate;
  money: (value: number) => string;
}) {
  const peak = Math.max(...estimate.quantity_curve.map((p) => p.unit_cost));
  return (
    <section>
      <SectionTitle>How the price moves with quantity</SectionTitle>
      <ul className="space-y-1.5">
        {estimate.quantity_curve.map((point) => {
          const chosen = point.quantity === estimate.quantity;
          return (
            <li key={point.quantity} className="flex items-center gap-3 text-xs">
              <span className="numeric w-16 shrink-0 text-right text-secondary">
                {formatNumber(point.quantity, 0)}
              </span>
              <span className="h-4 flex-1 overflow-hidden rounded-sm bg-sunken">
                <span
                  className={chosen ? "block h-full bg-accent" : "block h-full bg-accent/40"}
                  // A floor keeps very small bars visible next to a large one.
                  style={{ width: `${Math.max(1.5, (point.unit_cost / peak) * 100)}%` }}
                />
              </span>
              <span
                className={
                  chosen
                    ? "numeric w-24 shrink-0 font-semibold text-primary"
                    : "numeric w-24 shrink-0 text-secondary"
                }
              >
                {money(point.unit_cost)}
              </span>
            </li>
          );
        })}
      </ul>
      <p className="mt-2 text-[11px] text-muted">
        Cost per part at each quantity. One-off costs are shared across more parts as the run
        grows.
      </p>
    </section>
  );
}

function Headline({ label, value, hint }: { label: string; value: string; hint: string }) {
  return (
    <div className="rounded-lg border border-line bg-panel px-4 py-3.5">
      <p className="text-[11px] font-medium uppercase tracking-wide text-muted">{label}</p>
      <p className="numeric mt-1.5 text-2xl font-semibold text-primary">{value}</p>
      <p className="mt-1 text-xs text-secondary">{hint}</p>
    </div>
  );
}

function SectionTitle({ children }: { children: React.ReactNode }) {
  return (
    <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-secondary">
      {children}
    </h3>
  );
}
