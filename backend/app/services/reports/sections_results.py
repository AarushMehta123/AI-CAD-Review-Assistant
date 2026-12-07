"""Report sections for analysis results: design review, cost, limitations."""

from __future__ import annotations

from reportlab.platypus import KeepTogether, Paragraph, Spacer

from app.services.reports.blocks import boxed, data_table, fmt, heading, money, para
from app.services.reports.styles import SEVERITY_COLOUR, SEVERITY_LABEL, STYLES, text

_ORDER = ("high", "medium", "low", "info")


def _severity_cell(severity: str) -> Paragraph:
    colour = SEVERITY_COLOUR.get(severity)
    label = SEVERITY_LABEL.get(severity, severity)
    return Paragraph(
        f'<font color="{colour.hexval() if colour else "#000000"}"><b>{text(label)}</b></font>',
        STYLES["cell"],
    )


def review_section(result: dict) -> list:
    out = heading("Design review", "Rule-based: measured geometry compared with process limits")
    findings = result["findings"]

    if not findings:
        out.append(boxed([para(
            "No rule was triggered for this material and process. That means nothing "
            "measurable crossed a published limit - not that the design is approved."
        )]))
    else:
        rows = []
        for finding in sorted(findings, key=lambda f: _ORDER.index(f["severity"])):
            measured = _describe(finding["measured"])
            limit = _describe(finding["limit"]) if finding.get("limit") else "-"
            rows.append([
                _severity_cell(finding["severity"]),
                Paragraph(f"<b>{text(finding['title'])}</b><br/>{text(finding['detail'])}", STYLES["cell"]),
                Paragraph(f"{text(measured)}<br/><font color='#8a7e71'>Limit: {text(limit)}</font>", STYLES["cell"]),
                finding.get("suggestion") or "-",
            ])
        out.append(data_table(["Severity", "Finding", "Measured", "Recommended change"],
                              rows, [0.11, 0.37, 0.22, 0.30]))
    out += [Spacer(0, 4), para(result["basis"], "small")]
    out += _ai(result["ai_review"], {f["id"]: f["title"] for f in findings})
    return out


def _ai(review: dict, titles: dict[str, str]) -> list:
    out = heading("Interpretation", "AI-written from the findings above - adds no engineering authority")
    if not review.get("available"):
        return out + [boxed([para(
            f"No AI interpretation is included. {review.get('reason') or ''} "
            "The findings above are unaffected: they come from measured geometry and "
            "process limits, not from the AI."
        )])]

    block = []
    if review.get("summary"):
        block.append(para(review["summary"]))
    if review.get("overall_risk"):
        block += [Spacer(0, 3), para(f"Overall risk stated: {review['overall_risk']}.", "small")]
    out.append(boxed(block))

    for note in review.get("notes", []):
        title = titles.get(note["finding_id"], note["finding_id"])
        parts = [Paragraph(f"<b>{text(title)}</b>", STYLES["body"]), para(note["explanation"])]
        if note.get("suggestion"):
            parts.append(Paragraph(f"<i>Suggested:</i> {text(note['suggestion'])}", STYLES["body"]))
        out += [Spacer(0, 5), KeepTogether(parts)]

    if review.get("questions"):
        out += [Spacer(0, 6), para("Information that would allow a fuller review:", "h2")]
        out += [para(f"- {question}") for question in review["questions"]]

    if review.get("unverified_figures"):
        out += [Spacer(0, 6), boxed([para(
            "Unverified figures: the text above mentions "
            f"{', '.join(review['unverified_figures'])}, which match no measurement "
            "supplied to the model. Treat those numbers as unfounded."
        )])]

    out += [Spacer(0, 4), para(
        f"{review.get('disclaimer', '')} Written by {review.get('provider') or 'the AI provider'}"
        f"{' (' + review['model'] + ')' if review.get('model') else ''}.", "small")]
    return out


def _describe(measurement: dict) -> str:
    if measurement.get("text"):
        return f"{measurement['name']}: {measurement['text']}"
    unit = measurement.get("unit") or ""
    return f"{measurement['name']}: {fmt(measurement.get('value'), unit)}"


def cost_section(cost: dict) -> list:
    out = heading("Cost estimate", "Estimate: measured geometry priced with nominal shop rates - not a quotation")
    quantity = cost["quantity"]
    margin = cost.get("margin_per_unit") or 0.0

    rows = [[line["label"], money(line["amount"]), line["working"]] for line in cost["per_unit"]]
    for line in cost["per_batch"]:
        rows.append([
            line["label"],
            money(line["amount"] / quantity),
            f"{line['working']}. {money(line['amount'])} shared across {quantity:,} part(s).",
        ])
    if margin > 0:
        rows.append(["Supplier margin", money(margin),
                     f"{fmt(cost.get('margin_percent'), '%', 0)} on top of cost, as entered."])
    rows.append([
        Paragraph("<b>Total per part</b>", STYLES["cell"]),
        Paragraph(f"<b>{text(money(cost['unit_cost']))}</b>", STYLES["cell"]),
        f"Likely range {money(cost['unit_cost_low'])} to {money(cost['unit_cost_high'])}. "
        f"Batch of {quantity:,}: {money(cost['batch_cost'])}.",
    ])

    out += [
        data_table(["Cost", "Per part", "How it was worked out"], rows, [0.2, 0.13, 0.67], numeric=(1,)),
        Spacer(0, 4),
        para(f"{cost['process']}, {cost['material']}. Cycle time {fmt(cost['cycle_minutes'], 'min')} per part; "
             f"part mass {fmt(cost['part_mass_g'], 'g')}.", "small"),
    ]

    curve = [[f"{p['quantity']:,}", money(p["unit_cost"]), "This analysis" if p["quantity"] == quantity else ""]
             for p in cost["quantity_curve"]]
    out += heading("Price against quantity")
    out.append(data_table(["Quantity", "Per part", ""], curve, [0.2, 0.2, 0.6], numeric=(0, 1)))
    out += [Spacer(0, 3), para(
        "One-off costs such as setup and tooling are shared across the run, so the "
        "unit price falls as quantity rises. Comparing these curves between "
        "processes shows where one overtakes another.", "small")]

    out += heading("Assumptions")
    out += [para(f"- {assumption}") for assumption in cost["assumptions"]]
    out += heading("Rates used", f"Nominal rate book, reviewed {cost['rate_book_date']}")
    rates = [[r["name"], f"{fmt(r['value'])} {r['unit']}", r["basis"]] for r in cost["rates"]]
    out.append(data_table(["Rate", "Value", "What it represents"], rates, [0.26, 0.2, 0.54]))
    out += [Spacer(0, 4), para(cost["disclaimer"], "small")]
    return out


def unavailable_section(title: str, message: str | None) -> list:
    """A requested module that produced no result, stated rather than omitted."""
    return heading(title) + [boxed([para(message or "This module did not produce a result.")])]


def limitations() -> list:
    out = heading("Scope and limitations")
    points = [
        "This report was produced by a capstone prototype for preliminary design "
        "assistance. It is not certified engineering analysis and does not replace "
        "review by a qualified engineer.",
        "Sections are labelled by the kind of evidence they contain. Measured values "
        "come from the CAD kernel. Findings come from deterministic rules using "
        "nominal process guidelines. Interpretation is written by an AI model and "
        "adds no authority of its own. Costs are parametric estimates.",
        "Process limits and shop rates are nominal industry figures, not any "
        "supplier's specification or prices. Confirm both before committing to a design.",
        "Not assessed: tolerance stack-up, threads, draft angles, undercuts, surface "
        "finish requirements and structural loading.",
        "The CAD file itself was never sent to the AI model; it received measured "
        "numbers and rule findings only.",
    ]
    return out + [para(f"- {point}") for point in points]
