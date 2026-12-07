"""Typography, colour and page furniture for the engineering report.

Printed engineering documents are read on paper and in greyscale as often as
on screen, so the palette is restrained and every status is carried by a word
as well as a colour.
"""

from __future__ import annotations

from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

PAGE = A4
MARGIN = 18 * mm
CONTENT_WIDTH = PAGE[0] - 2 * MARGIN

INK = colors.HexColor("#1f1b17")
SECONDARY = colors.HexColor("#5b5249")
MUTED = colors.HexColor("#8a7e71")
RULE = colors.HexColor("#d8cfc2")
PANEL = colors.HexColor("#f5f0e8")
ACCENT = colors.HexColor("#0f6b64")

SEVERITY_COLOUR = {
    "high": colors.HexColor("#a93226"),
    "medium": colors.HexColor("#98620a"),
    "low": colors.HexColor("#0f6b64"),
    "info": colors.HexColor("#6e6458"),
}
SEVERITY_LABEL = {"high": "Blocking", "medium": "Concern", "low": "Minor", "info": "Note"}


def _style(name: str, **kw) -> ParagraphStyle:
    base = dict(fontName="Helvetica", fontSize=9, leading=12.5, textColor=INK, alignment=TA_LEFT)
    base.update(kw)
    return ParagraphStyle(name, **base)


STYLES = {
    "title": _style("title", fontName="Helvetica-Bold", fontSize=20, leading=24),
    "subtitle": _style("subtitle", fontSize=10.5, leading=14, textColor=SECONDARY),
    "h1": _style("h1", fontName="Helvetica-Bold", fontSize=13, leading=16, spaceBefore=6, spaceAfter=2),
    "kind": _style("kind", fontSize=7.5, leading=10, textColor=ACCENT, spaceAfter=6),
    "h2": _style("h2", fontName="Helvetica-Bold", fontSize=10, leading=13, spaceBefore=8, spaceAfter=3),
    "body": _style("body"),
    "small": _style("small", fontSize=7.5, leading=10, textColor=SECONDARY),
    "cell": _style("cell", fontSize=8, leading=10.5),
    "cell_bold": _style("cell_bold", fontName="Helvetica-Bold", fontSize=8, leading=10.5),
    "cell_muted": _style("cell_muted", fontSize=7.5, leading=10, textColor=SECONDARY),
    "label": _style("label", fontSize=7, leading=9, textColor=MUTED),
    "figure": _style("figure", fontName="Helvetica-Bold", fontSize=15, leading=18),
}

# Characters the built-in PDF fonts cannot draw, mapped to readable stand-ins.
# Without this, AI-written text such as "wall >= 2 mm" in Unicode prints as boxes.
_REPLACEMENTS = {
    "\u2265": ">=", "\u2264": "<=", "\u2260": "!=", "\u2248": "~",
    "\u2192": "->", "\u2190": "<-", "\u2194": "<->", "\u21d2": "=>",
    "\u2212": "-", "\u2010": "-", "\u2011": "-", "\u2012": "-",
    "\u2032": "'", "\u2033": '"', "\u00a0": " ", "\u202f": " ", "\u2009": " ",
    "\u2713": "yes", "\u2717": "no", "\u2022": "-", "\u03bc": "\u00b5",
    "\u2300": "dia. ", "\u00f8": "dia. ",
}


def text(value: object) -> str:
    """Make any value safe to place inside a Paragraph.

    Escapes markup characters - a file name containing '<' would otherwise
    break the layout, or be read as a formatting tag - and replaces characters
    the PDF's built-in fonts cannot draw.
    """
    s = "" if value is None else str(value)
    for bad, good in _REPLACEMENTS.items():
        s = s.replace(bad, good)
    s = s.encode("cp1252", errors="replace").decode("cp1252")
    return escape(s)


class NumberedCanvas(canvas.Canvas):
    """Draws the running header and footer, with 'page n of N'.

    The total is only known once every page exists, so pages are held and
    stamped at the end.
    """

    header_left = ""
    header_right = ""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._pages: list[dict] = []

    def showPage(self):  # noqa: N802 - ReportLab API
        self._pages.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total = len(self._pages)
        for state in self._pages:
            self.__dict__.update(state)
            self._furniture(total)
            super().showPage()
        super().save()

    def _furniture(self, total: int) -> None:
        width, height = PAGE
        self.setStrokeColor(RULE)
        self.setLineWidth(0.5)
        self.line(MARGIN, height - MARGIN + 6 * mm, width - MARGIN, height - MARGIN + 6 * mm)
        self.line(MARGIN, MARGIN - 6 * mm, width - MARGIN, MARGIN - 6 * mm)

        self.setFillColor(MUTED)
        self.setFont("Helvetica", 7)
        self.drawString(MARGIN, height - MARGIN + 8 * mm, self.header_left)
        self.drawRightString(width - MARGIN, height - MARGIN + 8 * mm, self.header_right)
        self.drawString(
            MARGIN, MARGIN - 10 * mm,
            "Preliminary design assistance - not certified engineering analysis.",
        )
        self.drawRightString(width - MARGIN, MARGIN - 10 * mm, f"Page {self._pageNumber} of {total}")


def canvas_with_header(left: str, right: str) -> type[NumberedCanvas]:
    """A canvas class carrying this report's header text."""
    def cp1252(s: str) -> str:
        return s.encode("cp1252", errors="replace").decode("cp1252")

    return type("ReportCanvas", (NumberedCanvas,), {"header_left": cp1252(left), "header_right": cp1252(right)})
