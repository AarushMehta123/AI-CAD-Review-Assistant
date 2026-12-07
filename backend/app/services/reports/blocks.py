"""Reusable report building blocks: headings, key-value tables, data tables."""

from __future__ import annotations

from reportlab.lib import colors
from reportlab.platypus import Paragraph, Spacer, Table, TableStyle

from app.services.reports.styles import CONTENT_WIDTH, PANEL, RULE, SECONDARY, STYLES, text


def heading(title: str, kind: str | None = None) -> list:
    """A section heading, with a line saying what kind of numbers follow.

    "Measured", "Rule-based", "AI-written" and "Estimate" are different
    standards of evidence, and the reader should never have to guess which.
    """
    out = [Paragraph(text(title), STYLES["h1"])]
    if kind:
        out.append(Paragraph(text(kind).upper(), STYLES["kind"]))
    else:
        out.append(Spacer(0, 4))
    return out


def para(value: object, style: str = "body") -> Paragraph:
    return Paragraph(text(value), STYLES[style])


def key_values(rows: list[tuple[str, object]], columns: int = 2) -> Table:
    """Label/value pairs laid out in `columns` pairs per row."""
    cells = [[para(label, "cell_muted"), para(value, "cell")] for label, value in rows]
    while len(cells) % columns:
        cells.append(["", ""])
    grid = [sum(cells[i:i + columns], []) for i in range(0, len(cells), columns)]
    pair = CONTENT_WIDTH / columns
    table = Table(grid, colWidths=[pair * 0.42, pair * 0.58] * columns)
    table.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, RULE),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 2),
    ]))
    return table


def data_table(header: list[str], rows: list[list[object]], widths: list[float],
               *, numeric: tuple[int, ...] = (), row_styles: list | None = None) -> Table:
    """A ruled table with a header row. `widths` are fractions of the page."""
    body = [[para(h, "cell_bold") for h in header]]
    for row in rows:
        body.append([
            cell if not isinstance(cell, (str, int, float)) or cell is None
            else para(cell, "cell")
            for cell in row
        ])
    table = Table(body, colWidths=[w * CONTENT_WIDTH for w in widths], repeatRows=1)
    style = [
        ("BACKGROUND", (0, 0), (-1, 0), PANEL),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, SECONDARY),
        ("LINEBELOW", (0, 1), (-1, -1), 0.25, RULE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    for column in numeric:
        style.append(("ALIGN", (column, 0), (column, -1), "RIGHT"))
    table.setStyle(TableStyle(style + (row_styles or [])))
    return table


def boxed(flowables: list, background=PANEL) -> Table:
    """A shaded panel around a group of paragraphs."""
    table = Table([[flowables]], colWidths=[CONTENT_WIDTH])
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), background),
        ("BOX", (0, 0), (-1, -1), 0.4, RULE),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]))
    return table


def fmt(value: float | None, unit: str = "", digits: int | None = None) -> str:
    """A measurement for print: '-' when absent, sensible precision otherwise."""
    if value is None:
        return "-"
    if digits is None and unit.strip() == "%":
        digits = 1
    if digits is None:
        magnitude = abs(value)
        digits = 0 if magnitude >= 1000 else 1 if magnitude >= 100 else 2 if magnitude >= 1 else 3
    number = f"{value:,.{digits}f}"
    return f"{number} {unit}".strip()


def money(value: float | None) -> str:
    if value is None:
        return "-"
    return f"${value:,.0f}" if abs(value) >= 1000 else f"${value:,.2f}"


def dims(values) -> str:
    """Dimensions at one precision, set by the largest: 120.0 x 80.0 x 68.0 mm."""
    values = [float(v) for v in values]
    largest = max(abs(v) for v in values)
    digits = 0 if largest >= 1000 else 1 if largest >= 10 else 2
    return " x ".join(f"{v:,.{digits}f}" for v in values) + " mm"


def grams(volume_mm3: float, density_kg_m3: float) -> float:
    """Part mass in grams, rounded once so every section quotes the same figure."""
    return round(volume_mm3 * 1e-9 * density_kg_m3 * 1000, 2)


def process_label(value: str) -> str:
    """Display name for a process, with its acronym intact."""
    from app.models.enums import ManufacturingProcess
    from app.services.analysis.dfm.limits import LIMITS

    try:
        limits = LIMITS.get(ManufacturingProcess(value))
    except ValueError:
        limits = None
    return limits.label if limits else plain(value)


def plain(value: str) -> str:
    """Enum-style values for print: 'cnc_machining' -> 'CNC machining'."""
    words = value.replace("_", " ")
    return words[:1].upper() + words[1:]


TRANSPARENT = colors.Color(0, 0, 0, alpha=0)
