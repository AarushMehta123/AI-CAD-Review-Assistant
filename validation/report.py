"""Write the validation results as a plain-English spreadsheet and report.

The spreadsheet is meant to be read by someone who has not seen the code: one
front page with the scores and what needs fixing, then one tab per area with
plain column names. The hand calculations stay live: every "Worked out by
hand" cell is the formula itself (=100*50*10-PI()*5^2*10), so it can be
checked in Excel or Google Sheets.

Regenerate from the last run without re-running the platform:

    backend\\.venv\\Scripts\\python.exe validation\\report.py
"""

from __future__ import annotations

import json
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import FormulaRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

GREEN = PatternFill("solid", fgColor="D9F2E3")
RED = PatternFill("solid", fgColor="F8D7D3")
AMBER = PatternFill("solid", fgColor="FCEFC7")
HEAD = PatternFill("solid", fgColor="1F2A37")
INPUT = PatternFill("solid", fgColor="FFF6BF")
OK, NO = "✔", "✘"

PART_NAMES = {
    "plate_hole": "Plate with one 10 mm hole",
    "l_bracket": "L-shaped bracket with 4 holes",
    "deep_hole_block": "Block with a deep, narrow hole",
    "small_holes_plate": "Plate with tiny 0.8 mm holes",
    "thin_wall_box": "Box with very thin 0.6 mm walls",
    "box_2mm": "Box with 2 mm walls",
    "solid_block": "Solid block",
    "pocket_r0_5": "Pocket with tight 0.5 mm corners",
    "pocket_r2": "Pocket with 2 mm corners",
    "pocket_r6": "Pocket with generous 6 mm corners",
    "pocket_sharp": "Pocket with perfectly sharp corners",
    "sealed_void": "Cube with a sealed hollow inside",
    "blind_floor_2mm": "Block with a 2 mm floor under a hole",
    "thin_floor": "Block with a 0.5 mm floor under a hole",
    "long_beam": "600 mm long beam",
    "laser_plate": "Flat 2 mm steel plate",
    "laser_block": "Thick 30 mm steel block",
}
PROCESS = {
    "cnc_machining": "CNC machining", "fdm_3d_printing": "3D printing (FDM)", "sls_3d_printing": "3D printing (SLS)",
    "injection_molding": "Injection moulding", "sheet_laser_cutting": "Laser cutting",
}
MATERIAL = {
    "al_6061_t6": "aluminium", "steel_1018": "steel", "stainless_304": "stainless steel",
    "ti_6al_4v": "titanium", "abs": "ABS plastic", "pla": "PLA plastic", "nylon_pa12": "nylon",
}
UNITS = {"mm3": "mm³", "mm2": "mm²", "mm": "mm", "g": "g", "count": "", "ratio": "× diameter"}
OUTCOME = {
    "Caught": f"{OK} Correct: flagged it",
    "Correctly clear": f"{OK} Correct: left it alone",
    "Missed": f"{NO} Missed it",
    "Missed (no rule)": f"{NO} Missed it (no rule for this yet)",
    "False alarm": f"{NO} False alarm",
    "Not scored": "– Not counted (guide is unclear)",
    "Not anticipated": "! Extra warning we didn't plan for",
}


def name(part: str) -> str:
    return PART_NAMES.get(part, part)


def _current_wording() -> dict:
    """Guide wording as cases.py has it now, so a reworded note shows without a re-run."""
    try:
        from cases import DESIGN_CASES
    except ImportError:
        return {}
    return {(c.id, i.label): i.guideline for c in DESIGN_CASES for i in c.issues}


WORDING = _current_wording()


def guide(r: dict) -> str:
    return WORDING.get((r["case"], r["issue"]), r["guideline"]).rstrip(".") + "."


def made_by(r: dict) -> str:
    return f"{MATERIAL.get(r['material'], r['material'])}, {PROCESS.get(r['process'], r['process'])}, {r['quantity']} parts"


def xl(expr: str) -> str:
    """A hand calculation in spreadsheet syntax."""
    return "=" + expr.replace(" ", "").replace("**", "^").replace("pi", "PI()")


# --- shared layout ----------------------------------------------------------------------
def _table(ws, headers, rows, widths, result_col=None, start=1):
    for c, h in enumerate(headers, 1):
        cell = ws.cell(start, c, h)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = HEAD
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    for r, row in enumerate(rows, start + 1):
        for c, value in enumerate(row, 1):
            ws.cell(r, c, value).alignment = Alignment(wrap_text=True, vertical="top")
    for c, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(c)].width = max(ws.column_dimensions[get_column_letter(c)].width or 0, w)
    if result_col and rows:
        col = get_column_letter(result_col)
        first, last = start + 1, start + len(rows)
        span = f"{col}{first}:{col}{last}"
        for mark, fill in ((OK, GREEN), (NO, RED)):
            ws.conditional_formatting.add(span, FormulaRule(formula=[f'LEFT({col}{first},1)="{mark}"'], fill=fill))
        ws.conditional_formatting.add(
            span, FormulaRule(formula=[f'AND({col}{first}<>"",LEFT({col}{first},1)<>"{OK}",LEFT({col}{first},1)<>"{NO}")'],
                              fill=AMBER))
    return start + len(rows) + 1


def _heading(ws, row, text, size=12):
    ws.cell(row, 1, text).font = Font(bold=True, size=size)
    return row + 1


def _note(ws, row, text, span="F", height=None):
    cell = ws.cell(row, 1, text)
    cell.alignment = Alignment(wrap_text=True, vertical="top")
    ws.merge_cells(f"A{row}:{span}{row}")
    if height:
        ws.row_dimensions[row].height = height
    return row + 1


# --- tabs ---------------------------------------------------------------------------
def write_workbook(data: dict, path: Path) -> None:
    wb = Workbook()
    _summary(wb.active, data)
    _measurements(wb.create_sheet("1 Measurements"), data["measurements"])
    _design(wb.create_sheet("2 Design checks"), data["design"])
    _cost(wb.create_sheet("3 Cost"), data)
    _bad_files(wb.create_sheet("4 Bad files"), data["robustness"])
    if data["ai"]:
        _ai(wb.create_sheet("5 AI check"), data["ai"])
    _rules(wb.create_sheet("Rules vs guides"), data["limits"], data["sources"])
    wb.save(path)


def _scorecard(data: dict) -> list[tuple[str, str, str, bool]]:
    s = data["summary"]
    rows = [
        ("Measurements", "Does the platform measure size, volume, holes and walls correctly?",
         f"{s['measurements'][0]} of {s['measurements'][1]} match", s["measurements"][0] == s["measurements"][1]),
        ("Spotting design problems", "When a part has a real problem, does it warn you?",
         f"{s['caught']} of {s['should_flag']} caught", s["caught"] == s["should_flag"]),
        ("No false alarms", "When a part is designed well, does it stay quiet?",
         f"{s['correctly_clear']} of {s['should_clear']} correct", s["false_alarms"] == 0),
        ("Cost maths", "Does the cost add up when worked out by hand?",
         f"{s['cost'][0]} of {s['cost'][1]} match", s["cost"][0] == s["cost"][1]),
        ("Cost common sense", "Does cost behave the way engineers expect?",
         f"{s['behaviour'][0]} of {s['behaviour'][1]} pass", s["behaviour"][0] == s["behaviour"][1]),
        ("Bad files", "Does it explain broken files instead of crashing?",
         f"{s['robustness'][0]} of {s['robustness'][1]} pass", s["robustness"][0] == s["robustness"][1]),
    ]
    if s["ai"]:
        rows.append(("AI explanations", "Does the AI stick to the real measurements?",
                     f"{s['ai'][0]} of {s['ai'][1]} pass", s["ai"][0] == s["ai"][1]))
    return rows


def _to_fix(data: dict) -> list[str]:
    out = []
    for r in data["design"]:
        if r["outcome"].startswith(("Missed", "False alarm")):
            verb = "was not flagged" if r["outcome"].startswith("Missed") else "was flagged by mistake"
            out.append(f"{name(r['part'])} ({PROCESS.get(r['process'])}): '{r['issue']}' {verb}. "
                       f"The guide says: {guide(r)}")
    for r in data["measurements"]:
        if not r["pass"]:
            out.append(f"{name(r['part'])}: {r['quantity'].lower()} should be {r['expected']:g}, "
                       f"but the platform reported {'nothing' if r['platform'] is None else r['platform']}.")
    return out


def _summary(ws, data):
    ws.title = "Summary"
    ws.column_dimensions["A"].width = 26
    ws.column_dimensions["B"].width = 58
    ws.column_dimensions["C"].width = 20
    ws.column_dimensions["D"].width = 14

    row = _heading(ws, 1, "Validation report: AI Engineering Design Assistant", 16)
    ws.cell(row, 1, f"Run on {data['generated'][:10]}. Test parts modelled in FreeCAD {data['freecad_version']}.")
    row += 2
    row = _heading(ws, row, "What we did")
    for line in (
        "1. Modelled 17 simple test parts in FreeCAD, each with an answer we can work out by hand.",
        "2. Some parts have a deliberate design problem (a hole too deep, walls too thin); some are designed well.",
        "3. Ran every part through the platform and compared its answers with our hand calculations "
        "and with published design guides (Hubs, Protolabs, University of Zurich).",
    ):
        row = _note(ws, row, line, span="D")
    row += 1

    row = _heading(ws, row, "Scorecard")
    cards = [(a, q, sc, f"{OK} Good" if good else f"{NO} Needs work") for a, q, sc, good in _scorecard(data)]
    row = _table(ws, ["Area", "Question", "Score", "Verdict"], cards, [26, 58, 20, 14], result_col=4, start=row)
    row += 1

    row = _heading(ws, row, "What needs fixing")
    fixes = _to_fix(data) or ["Nothing: every check passed."]
    for i, line in enumerate(fixes, 1):
        row = _note(ws, row, f"{i}. {line}", span="D", height=30)
    row += 1

    row = _heading(ws, row, "How to read the other tabs")
    for line in (
        "Green ✔ = the platform agrees with the hand calculation or the guide. Red ✘ = it doesn't. "
        "Amber = for review.",
        "'Worked out by hand' cells are live formulas: click one to see the calculation.",
        "Tab 3 has a yellow section for real quotes from an online manufacturer, to compare prices.",
    ):
        row = _note(ws, row, line, span="D")


def _measurements(ws, rows):
    out = []
    for i, r in enumerate(rows, 2):
        if r["relative"]:
            ok = f"ABS(E{i}-D{i})<={r['tol']}*ABS(D{i})+1E-12"
        else:
            ok = f"ABS(E{i}-D{i})<={r['tol']}+1E-12"
        out.append([
            name(r["part"]), r["quantity"].replace(" (aluminium 6061)", " in aluminium"), r["working"],
            xl(r["expr"]) if r["expr"] else r["expected"], r["platform"], UNITS.get(r["unit"], r["unit"]),
            f'=IF(E{i}="","{NO} Not measured",IF({ok},"{OK} Match","{NO} Different"))',
        ])
    _table(ws, ["Part", "What we measured", "How we worked it out", "Worked out by hand", "Platform says", "Unit",
                "Result"], out, [32, 26, 60, 16, 16, 12, 16], result_col=7)
    for i in range(2, len(rows) + 2):
        for col in "DE":
            ws[f"{col}{i}"].number_format = "#,##0.###"
    ws.freeze_panes = "B2"
    _note(ws, len(rows) + 3, "Volumes and areas must agree within 0.1%. Sizes, radii and wall thicknesses within "
                             "0.01-0.1 mm. Counts must be exact.", span="G")


def _design(ws, rows):
    out = []
    for r in rows:
        should = {True: "Yes", False: "No", None: "Unclear"}[r["expected"]]
        out.append([name(r["part"]), made_by(r), r["issue"], guide(r), should,
                    "Yes" if r["raised"] else "No", OUTCOME.get(r["outcome"], r["outcome"])])
    _table(ws, ["Part", "Made from / by", "Possible problem", "What the design guide says", "Should it warn?",
                "Did it warn?", "Result"], out, [32, 34, 28, 52, 11, 10, 30], result_col=7)
    ws.freeze_panes = "B2"


def _cost(ws, data):
    row = _heading(ws, 1, "A. One part's cost worked out by hand")
    row = _note(ws, row, "Plate with one 10 mm hole, aluminium, CNC machining, 50 parts. Uses the platform's own "
                         "price list ($75/hour machine, $8/kg aluminium), so this checks the maths, not the prices.",
                span="F", height=30)
    start = row
    out = []
    for i, r in enumerate(data["cost"], start + 1):
        out.append([r["check"], r["working"], xl(r["expr"]), r["platform"],
                    f'=IF(ABS(D{i}-C{i})<={r["tol"]}+1E-9,"{OK} Match","{NO} Different")'])
    row = _table(ws, ["Step", "How we worked it out", "Worked out by hand", "Platform says", "Result"], out,
                 [34, 70, 18, 16, 14], result_col=5, start=start)
    for i in range(start + 1, row):
        for col in "CD":
            ws[f"{col}{i}"].number_format = "#,##0.00"
    row += 1

    row = _heading(ws, row, "B. Does cost behave the way engineers expect?")
    out = [[r["check"], r["practice"], r["numbers"], f"{OK} Yes" if r["pass"] else f"{NO} No"]
           for r in data["behaviour"]]
    row = _table(ws, ["Check", "Why it should be true", "Platform's numbers", "Result"], out,
                 [34, 70, 18, 16], result_col=4, start=row)
    row += 1

    row = _heading(ws, row, "C. Compare with a real quote (fill in the yellow cells)")
    row = _note(ws, row, "Upload each file to an instant-quote website (e.g. Xometry or Protolabs) with the same "
                         "material, process and quantity, then type the price per part into the yellow cell.",
                span="F", height=30)
    start = row
    out = []
    for i, q in enumerate(data["quotes"], start + 1):
        out.append([f"{name(q['part'])} (validation/parts/{q['part']}.step)", made_by(q), q["unit_cost"], None,
                    f'=IF(D{i}="","",TEXT((C{i}-D{i})/D{i},"+0%;-0%"))',
                    f'=IF(D{i}="","",IF(AND(D{i}>={q["low"]},D{i}<={q["high"]}),"{OK} Within range",'
                    f'"{NO} Outside ${q["low"]:.2f}-${q["high"]:.2f}"))'])
    row = _table(ws, ["Part", "Made from / by", "Platform's price per part", "Real quote per part",
                      "Difference", "Inside the platform's range?"], out, [34, 70, 18, 16, 14, 26],
                 result_col=6, start=start)
    for i in range(start + 1, row):
        ws[f"C{i}"].number_format = '"$"#,##0.00'
        ws[f"D{i}"].number_format = '"$"#,##0.00'
        ws[f"D{i}"].fill = INPUT


def _bad_files(ws, rows):
    out = [[r["file"], r["what"], r["expected"], r["outcome"], f"{OK} Pass" if r["pass"] else f"{NO} Fail"]
           for r in rows]
    _table(ws, ["File", "What's wrong with it", "What should happen", "What happened", "Result"], out,
           [20, 34, 46, 80, 10], result_col=5)


def _ai(ws, rows):
    out = []
    for r in rows:
        talked = ", ".join(x.replace("_", " ") for x in r["notes_on"]) or "nothing (no problems to explain)"
        out.append([r["case"], name(r["part"]), "Yes" if r["available"] else f"No: {r['reason']}", talked,
                    ", ".join(r["invented_findings"]) or "None", ", ".join(r["unverified_figures"]) or "None",
                    f"{OK} Pass" if r["pass"] else f"{NO} Fail"])
    _table(ws, ["Case", "Part", "Did the AI answer?", "Problems it explained", "Problems it made up",
                "Numbers it made up", "Result"], out, [7, 32, 16, 44, 18, 18, 10], result_col=7)
    _note(ws, len(rows) + 3, "The AI only explains problems the rule checks found. It never sees the CAD file, "
                             "only the measurements.", span="G")


def _rules(ws, rows, sources):
    out = []
    for r in rows:
        verdict = r["verdict"]
        mark = OK if verdict.startswith("Agrees") else (NO if verdict.startswith("Missing") or "Looser" in verdict
                                                       else "!")
        out.append([r["process"], r["limit"], r["platform"], r["guideline"], f"{mark} {verdict}"])
    end = _table(ws, ["Process", "Rule", "Platform uses", "Published guide says", "Verdict"], out,
                 [20, 26, 30, 42, 44], result_col=5)
    row = _heading(ws, end + 1, "Sources")
    for s in sources.values():
        row = _note(ws, row, f"{s['title']}{(' - ' + s['url']) if s['url'] else ''}", span="E")


# --- markdown -----------------------------------------------------------------------
def _md(headers, rows):
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(str(c).replace("|", "/") for c in row) + " |" for row in rows]
    return "\n".join(lines)


def write_markdown(data: dict, path: Path) -> None:
    parts = [
        "# Validation report",
        "",
        f"Run on {data['generated'][:10]}. We modelled 17 simple test parts in FreeCAD, worked out the right "
        "answers by hand, and checked the platform against those answers and against published design guides. "
        "The spreadsheet `Validation_Report.xlsx` has every check, with the hand calculations as live formulas.",
        "",
        "## Scorecard",
        "",
        _md(["Area", "Question", "Score", "Verdict"],
            [[a, q, sc, "✔ Good" if good else "✘ Needs work"] for a, q, sc, good in _scorecard(data)]),
        "",
        "## What needs fixing",
        "",
    ]
    parts += [f"{i}. {line}" for i, line in enumerate(_to_fix(data), 1)] or ["Nothing: every check passed."]

    parts += ["", "## Measurements", "",
              _md(["Part", "What", "Worked out by hand", "By hand", "Platform", "Result"],
                  [[name(r["part"]), r["quantity"], r["working"], f"{r['expected']:,.3f}".rstrip("0").rstrip("."),
                    "not measured" if r["platform"] is None else f"{r['platform']:,.3f}".rstrip("0").rstrip("."),
                    "✔" if r["pass"] else "✘"] for r in data["measurements"]])]

    parts += ["", "## Design checks", "",
              _md(["Part", "Made from / by", "Possible problem", "Guide says", "Result"],
                  [[name(r["part"]), made_by(r), r["issue"], guide(r), OUTCOME.get(r["outcome"], r["outcome"])]
                   for r in data["design"]])]

    parts += ["", "## Cost", "",
              _md(["Step", "Worked out by hand", "By hand", "Platform", "Result"],
                  [[r["check"], r["working"], f"{r['expected']:.2f}", f"{r['platform']:.2f}", "✔" if r["pass"] else "✘"]
                   for r in data["cost"]]),
              "",
              _md(["Check", "Platform's numbers", "Result"],
                  [[r["check"], r["numbers"], "✔" if r["pass"] else "✘"] for r in data["behaviour"]]),
              "", "Real quotes still to be filled in (spreadsheet tab 3, section C)."]

    parts += ["", "## Bad files", "",
              _md(["File", "Problem", "Result"],
                  [[r["file"], r["what"], "✔" if r["pass"] else "✘"] for r in data["robustness"]])]

    if data["ai"]:
        parts += ["", "## AI explanations", "",
                  _md(["Part", "Problems it explained", "Made anything up?", "Result"],
                      [[name(r["part"]), ", ".join(r["notes_on"]) or "none to explain",
                        "no" if not (r["invented_findings"] or r["unverified_figures"]) else "yes",
                        "✔" if r["pass"] else "✘"] for r in data["ai"]])]

    parts += ["", "## Rules vs published guides", "",
              _md(["Process", "Rule", "Platform", "Guide", "Verdict"],
                  [[r["process"], r["limit"], r["platform"], r["guideline"], r["verdict"]] for r in data["limits"]]),
              "", "## Sources", ""]
    parts += [f"- {s['title']}" + (f": <{s['url']}>" if s["url"] else "") for s in data["sources"].values()]
    path.write_text("\n".join(parts) + "\n", encoding="utf-8")


if __name__ == "__main__":
    results = Path(__file__).resolve().parent / "results"
    data = json.loads((results / "validation_results.json").read_text())
    write_workbook(data, results / "Validation_Report.xlsx")
    write_markdown(data, results / "VALIDATION_REPORT.md")
    print("wrote", results)
