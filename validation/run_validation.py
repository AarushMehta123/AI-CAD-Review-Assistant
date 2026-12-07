"""Goal 7: run the reference parts through the platform and score the results.

    backend\\.venv\\Scripts\\python.exe validation\\run_validation.py          # rules only
    backend\\.venv\\Scripts\\python.exe validation\\run_validation.py --ai     # also test the AI review

Everything goes through the real HTTP API (FastAPI's test client), exactly as
the web app calls it, against a throwaway data folder, so the developer's own
uploads and analyses are never touched.

Writes to validation/results/:
    Validation_Report.xlsx   every check with its hand calculation, as live formulas
    VALIDATION_REPORT.md     the written summary
    validation_results.json  the raw results
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BACKEND = ROOT / "backend"
PARTS = HERE / "parts"
SAMPLES = ROOT / "samples"
RESULTS = HERE / "results"

sys.path.insert(0, str(HERE))
sys.path.insert(0, str(BACKEND))

from cases import DESIGN_CASES, MEASUREMENTS, QUOTE_ROWS, ROBUSTNESS, SOURCES  # noqa: E402

MODULES = ["geometry", "manufacturability", "cost"]
# The AI check spends free-tier quota, so it runs on a representative subset.
AI_CASES = ("D01", "D03", "D07", "D11", "D15", "D16")


# --- talking to the platform ------------------------------------------------------------
class Platform:
    def __init__(self, use_ai: bool):
        os.chdir(BACKEND)  # so backend/.env is found when --ai needs the provider keys
        os.environ["AIEDA_DATA_DIR"] = tempfile.mkdtemp(prefix="aieda_validation_")
        os.environ["AIEDA_ENVIRONMENT"] = "test"
        os.environ["AIEDA_AI_REQUESTS_PER_HOUR_PER_VISITOR"] = "1000"
        if not use_ai:
            os.environ["AIEDA_AI_PROVIDER"] = "none"

        from fastapi.testclient import TestClient

        from app.api import deps
        from app.main import app
        from app.services.ai.review_agent import DesignReviewAgent

        self.app, self._agent_dep = app, deps.get_review_agent
        # Every review would otherwise call the AI; only the chosen cases should.
        self._no_ai = lambda: DesignReviewAgent(None, disabled_reason="Not part of the AI validation subset.")
        self.app.dependency_overrides[self._agent_dep] = self._no_ai
        self.client = TestClient(app)
        self.client.__enter__()
        self._uploads: dict[Path, tuple[int, dict]] = {}

    def ai(self, enabled: bool) -> None:
        if enabled:
            self.app.dependency_overrides.pop(self._agent_dep, None)
        else:
            self.app.dependency_overrides[self._agent_dep] = self._no_ai

    def upload(self, path: Path) -> tuple[int, dict]:
        if path not in self._uploads:
            r = self.client.post(
                "/api/v1/uploads", files={"file": (path.name, path.read_bytes(), "application/octet-stream")}
            )
            self._uploads[path] = (r.status_code, r.json())
        return self._uploads[path]

    def analyse(self, path: Path, material: str, process: str, quantity: int, **options) -> dict:
        status, upload = self.upload(path)
        if status != 201:
            return {"upload_status": status, "upload_error": upload}
        started = time.perf_counter()
        r = self.client.post("/api/v1/analyses", json={
            "upload_id": upload["id"],
            "name": f"Validation: {path.stem}",
            "config": {"material_id": material, "process": process, "quantity": quantity,
                       "modules": MODULES, **options},
        })
        body = r.json()
        body["http_status"] = r.status_code
        body["seconds"] = round(time.perf_counter() - started, 2)
        body["by_module"] = {t["module"]: t for t in body.get("tasks", [])}
        return body


def result(job: dict, module: str) -> dict | None:
    task = (job.get("by_module") or {}).get(module)
    return task.get("result") if task and task.get("status") == "completed" else None


def lookup(data, path: str):
    for key in path.split("."):
        if data is None:
            return None
        data = data[int(key)] if isinstance(data, list) else data.get(key)
    return data


def evaluate(expr: str) -> float:
    return float(eval(expr, {"__builtins__": {}}, {"pi": math.pi}))


def within(platform, expected, tol, relative) -> bool:
    if platform is None:
        return False
    allowed = tol * abs(expected) if relative else tol
    return abs(float(platform) - expected) <= allowed + 1e-12


# --- the checks ---------------------------------------------------------------------
def run_measurements(p: Platform, freecad: dict) -> list[dict]:
    rows = []
    for m in MEASUREMENTS:
        job = p.analyse(PARTS / f"{m.part}.step", "al_6061_t6", "cnc_machining", 50)
        scope, _, rest = m.path.partition(".")
        if scope == "cost":
            value = lookup(result(job, "cost"), rest)
        else:
            value = lookup(result(job, "geometry"), m.path)
        expected = evaluate(m.expr)
        fc = freecad.get(m.part, {})
        freecad_value = {"mass.volume_mm3": fc.get("volume_mm3"), "mass.surface_area_mm2": fc.get("area_mm2"),
                         "topology.shells": fc.get("shells")}.get(m.path)
        rows.append({
            "part": m.part, "quantity": m.quantity, "unit": m.unit, "working": m.working, "expr": m.expr,
            "expected": expected, "platform": value, "freecad": freecad_value,
            "tol": m.tol, "relative": m.relative,
            "pass": within(value, expected, m.tol, m.relative),
        })

    # The same part as a FreeCAD project and as its STEP export must measure the same.
    step = result(p.analyse(PARTS / "plate_hole.step", "al_6061_t6", "cnc_machining", 50), "geometry")
    fcstd = result(p.analyse(PARTS / "plate_hole.FCStd", "al_6061_t6", "cnc_machining", 50), "geometry")
    v_step = lookup(step, "mass.volume_mm3")
    v_fc = lookup(fcstd, "mass.volume_mm3")
    rows.append({
        "part": "plate_hole", "quantity": "Volume read from the .FCStd project", "unit": "mm3",
        "working": "must equal the volume read from the STEP export of the same part",
        "expr": None, "expected": v_step, "platform": v_fc, "freecad": None,
        "tol": 1e-6, "relative": True, "pass": v_step is not None and within(v_fc, v_step, 1e-6, True),
    })
    return rows


def run_design(p: Platform, use_ai: bool) -> tuple[list[dict], list[dict]]:
    rows, ai_rows = [], []
    for case in DESIGN_CASES:
        with_ai = use_ai and case.id in AI_CASES
        p.ai(with_ai)
        job = p.analyse(PARTS / f"{case.part}.step", case.material, case.process, case.quantity)
        p.ai(False)
        review = result(job, "manufacturability") or {}
        findings = review.get("findings", [])
        by_id = {f["id"]: f for f in findings}
        covered: set[str] = set()

        for issue in case.issues:
            covered.update(issue.finding_ids)
            hit = next((by_id[i] for i in issue.finding_ids if i in by_id), None)
            raised = hit is not None
            if issue.expected is None:
                outcome = "Not scored"
            elif issue.expected:
                outcome = "Caught" if raised else ("Missed (no rule)" if not issue.finding_ids else "Missed")
            else:
                outcome = "False alarm" if raised else "Correctly clear"
            rows.append(_design_row(case, issue.label, issue.guideline, issue.source, issue.expected, hit, outcome))

        for f in findings:
            if f["id"] not in covered and f["severity"] != "info":
                rows.append(_design_row(
                    case, f["title"], "Not anticipated by the case: review whether a guideline supports it",
                    "", None, f, "Not anticipated",
                ))

        if with_ai:
            print(f"  AI review for {case.id}: {(review.get('ai_review') or {}).get('available')}")
            ai_rows.append(_ai_row(case, review))
    return rows, ai_rows


def _design_row(case, label, guideline, source, expected, finding, outcome) -> dict:
    detail = ""
    if finding:
        m, lim = finding.get("measured") or {}, finding.get("limit") or {}
        detail = f"{finding['title']} ({finding['severity']})"
        if m.get("value") is not None:
            detail += f": {m['name']} {m['value']}{(' ' + m['unit']) if m.get('unit') else ''}"
        if lim.get("value") is not None:
            detail += f" vs limit {lim['value']}{(' ' + lim['unit']) if lim.get('unit') else ''}"
    return {
        "case": case.id, "part": case.part, "material": case.material, "process": case.process,
        "quantity": case.quantity, "purpose": case.purpose, "issue": label, "guideline": guideline,
        "source": source, "expected": expected, "raised": finding is not None,
        "platform_detail": detail, "outcome": outcome,
    }


def _ai_row(case, review: dict) -> dict:
    ai = review.get("ai_review") or {}
    finding_ids = {f["id"] for f in review.get("findings", [])}
    noted = [n["finding_id"] for n in ai.get("notes", [])]
    invented = [i for i in noted if i not in finding_ids]
    unverified = ai.get("unverified_figures", [])
    return {
        "case": case.id, "part": case.part, "available": ai.get("available"), "provider": ai.get("provider"),
        "model": ai.get("model"), "reason": ai.get("reason"), "summary": ai.get("summary"),
        "notes_on": noted, "invented_findings": invented, "unverified_figures": unverified,
        "pass": bool(ai.get("available")) and not invented and not unverified,
    }


def run_cost(p: Platform) -> tuple[list[dict], list[dict]]:
    """Recompute one estimate by hand, then test behaviour standard practice predicts."""
    job = p.analyse(PARTS / "plate_hole.step", "al_6061_t6", "cnc_machining", 50)
    cost, geometry = result(job, "cost"), result(job, "geometry")
    lines = {line["key"]: line["amount"] for line in cost["per_unit"]}
    index = geometry["complexity"]["index"]

    volume = "(100*50*10 - pi*5**2*10)"
    area = "(2*(100*50 + 100*10 + 50*10) - 2*pi*5**2 + pi*10*10)"
    stock = "((100 + 2*3)*(50 + 2*3)*(10 + 2*3))"
    cycle = f"(({stock} - {volume})/1000/30 + {area}/100/40 + 0.3*1)*(1 + 0.5*{index}/100) + 2"
    material = f"{stock}*2700e-9*8"
    machining = f"({cycle})/60*75"
    setup = "60/60*75/50"

    checks = [
        ("Stock block mass x price",
         "block = part + 3 mm each side = 106 x 56 x 16 mm; x 2700 kg/m3 x $8/kg (rate book)",
         material, lines.get("material"), 0.01),
        ("Machining minutes per part",
         f"roughing (stock - part) cm3 / 30 cm3/min + finishing area cm2 / 40 cm2/min + 0.3 min x 1 hole, "
         f"x complexity (1 + 0.5 x {index:g}/100, index as measured), + 2 min handling",
         cycle, cost.get("cycle_minutes"), 0.05),
        ("Machining cost per part", "minutes / 60 x $75/h machine rate", machining, lines.get("machining"), 0.02),
        ("Setup share per part", "60 min setup x $75/h, spread over 50 parts", setup,
         cost.get("amortised_per_unit"), 0.01),
        ("Unit cost", "stock + machining + setup share", f"{material} + {machining} + {setup}",
         cost.get("unit_cost"), 0.03),
    ]
    rows = [{
        "check": name, "working": working, "expr": expr, "expected": evaluate(expr),
        "platform": value, "tol": tol, "pass": within(value, evaluate(expr), tol, False),
    } for name, working, expr, value, tol in checks]
    return rows, run_behaviour(p)


def run_behaviour(p: Platform) -> list[dict]:
    rows = []

    def add(check, practice, numbers, ok):
        rows.append({"check": check, "practice": practice, "numbers": numbers, "pass": bool(ok)})

    box = PARTS / "box_2mm.step"
    curves = {}
    for process in ("cnc_machining", "fdm_3d_printing", "injection_molding"):
        cost = result(p.analyse(box, "abs", process, 100), "cost")
        curves[process] = {pt["quantity"]: pt["unit_cost"] for pt in cost["quantity_curve"]}
        values = [curves[process][q] for q in sorted(curves[process])]
        add(f"Unit cost falls as quantity rises ({process.replace('_', ' ')})",
            "One-off costs (setup, tooling) are shared by more parts",
            " > ".join(f"${v:,.2f}" for v in values),
            all(a >= b for a, b in zip(values, values[1:])) and values[0] > values[-1])

    cnc, fdm, im = (curves[k] for k in ("cnc_machining", "fdm_3d_printing", "injection_molding"))
    add("At 10 parts, moulding is the most expensive way to make the box",
        "Mould tooling cannot be paid for by a handful of parts",
        f"moulding ${im[10]:,.2f}, CNC ${cnc[10]:,.2f}, FDM ${fdm[10]:,.2f}", im[10] > cnc[10] and im[10] > fdm[10])
    add("At 10,000 parts, moulding is the cheapest way to make the box",
        "Injection moulding is the standard process for high volumes",
        f"moulding ${im[10000]:,.2f}, CNC ${cnc[10000]:,.2f}, FDM ${fdm[10000]:,.2f}",
        im[10000] < cnc[10000] and im[10000] < fdm[10000])

    plate = PARTS / "plate_hole.step"
    al = result(p.analyse(plate, "al_6061_t6", "cnc_machining", 50), "cost")
    ti = result(p.analyse(plate, "ti_6al_4v", "cnc_machining", 50), "cost")
    ss = result(p.analyse(plate, "stainless_304", "cnc_machining", 50), "cost")
    precise = result(p.analyse(plate, "al_6061_t6", "cnc_machining", 50, tolerance="precision"), "cost")
    add("Titanium costs more than aluminium for the same part",
        "Titanium stock is ~10x the price and machines far slower",
        f"Ti ${ti['unit_cost']:,.2f} vs Al ${al['unit_cost']:,.2f}", ti["unit_cost"] > al["unit_cost"])
    add("Stainless steel takes longer to machine than aluminium",
        "Machinability: aluminium cuts several times faster than stainless",
        f"stainless {ss['cycle_minutes']} min vs aluminium {al['cycle_minutes']} min",
        ss["cycle_minutes"] > al["cycle_minutes"])
    add("Precision tolerance costs more than standard",
        "Tighter tolerances need slower finishing and inspection",
        f"precision ${precise['unit_cost']:,.2f} vs standard ${al['unit_cost']:,.2f}",
        precise["unit_cost"] > al["unit_cost"])

    task = p.analyse(plate, "al_6061_t6", "fdm_3d_printing", 10)["by_module"]["cost"]
    add("No price for an impossible material/process pair",
        "An estimator should refuse rather than price aluminium on a plastic printer",
        f"cost task {task['status']}: {task.get('message') or ''}", task["status"] == "failed")
    return rows


def run_quotes(p: Platform) -> list[dict]:
    rows = []
    for part, material, process, qty in QUOTE_ROWS:
        cost = result(p.analyse(PARTS / f"{part}.step", material, process, qty), "cost")
        rows.append({"part": part, "material": material, "process": process, "quantity": qty,
                     "unit_cost": cost["unit_cost"], "low": cost["unit_cost_low"], "high": cost["unit_cost_high"]})
    return rows


def run_limits() -> list[dict]:
    from app.models.enums import ManufacturingProcess as P
    from app.services.analysis.dfm.limits import LIMITS

    cnc, fdm, im = LIMITS[P.CNC_MACHINING], LIMITS[P.FDM_3D_PRINTING], LIMITS[P.INJECTION_MOLDING]
    rows = [
        ("CNC", "Minimum wall, metal", f"{cnc.min_wall_mm} mm", "0.8 mm recommended, 0.5 mm feasible",
         "hubs_cnc", "Agrees"),
        ("CNC", "Minimum wall, plastic", f"{cnc.min_wall_mm} mm (same for all materials)",
         "1.5 mm recommended, 1.0 mm feasible", "hubs_cnc", "Looser: plastic walls of 0.8-1.5 mm pass"),
        ("CNC", "Minimum hole diameter", f"{cnc.min_hole_diameter_mm} mm",
         "2.5 mm recommended; drilling feasible above 1 mm", "hubs_cnc",
         "Matches the feasible limit, not the recommended one"),
        ("CNC", "Hole depth / diameter", f"{cnc.max_hole_depth_ratio:g}x", "4x recommended, 10x typical, 40x feasible",
         "hubs_cnc", "Slightly looser than recommended"),
        ("CNC", "Internal corner radius", f"{cnc.min_internal_corner_radius_mm} mm, fixed",
         "At least 1/3 of the cavity depth", "hubs_cnc", "Looser for any pocket deeper than 3 mm"),
        ("FDM", "Minimum wall", f"{fdm.min_wall_mm} mm", "0.8-1.0 mm across published guides", "uzh_fdm",
         "At the low end of the range"),
        ("FDM", "Minimum hole diameter", f"{fdm.min_hole_diameter_mm} mm", "2.0 mm", "uzh_fdm", "Agrees"),
        ("Injection moulding", "Minimum wall", f"{im.min_wall_mm} mm", "ABS: 1.14 mm", "protolabs_im",
         "Slightly looser"),
        ("Injection moulding", "Thick wall warning", "4.0 mm", "ABS: 3.56 mm maximum", "protolabs_im",
         "Slightly looser"),
        ("Injection moulding", "Wall uniformity", f"median/thin ratio above {im.max_wall_variation:g}",
         "Keep walls uniform", "protolabs_im", "Agrees in intent"),
        ("Injection moulding", "Draft angle", "Not checked", "At least 0.5 degrees on vertical faces",
         "protolabs_im", "Missing rule"),
    ]
    return [dict(zip(("process", "limit", "platform", "guideline", "source", "verdict"), r)) for r in rows]


def run_robustness(p: Platform) -> list[dict]:
    rows = []
    for name, what, expectation in ROBUSTNESS:
        job = p.analyse(SAMPLES / name, "al_6061_t6", "cnc_machining", 10)
        if "upload_status" in job:
            err = job["upload_error"]
            message = err.get("message") or err.get("detail") or str(err)
            rows.append({"file": name, "what": what, "expected": expectation,
                         "outcome": f"Upload refused (HTTP {job['upload_status']}): {message}",
                         "pass": job["upload_status"] < 500 and bool(message)})
            continue

        tasks = job["by_module"]
        geometry = result(job, "geometry")
        ids = {f["id"] for f in (result(job, "manufacturability") or {}).get("findings", [])}
        statuses = ", ".join(f"{m} {t['status']}" for m, t in tasks.items())
        messages = "; ".join(t["message"] for t in tasks.values() if t.get("message"))
        outcome = f"HTTP {job['http_status']}; {statuses}" + (f". {messages}" if messages else "")

        if name in ("broken.step", "sketch_only.FCStd"):
            ok = geometry is None and bool(messages)
        elif name == "open.stl":
            ok = "not_closed" in ids and result(job, "cost") is None
            outcome += f". Findings: {', '.join(sorted(ids)) or 'none'}"
        else:
            solids = lookup(geometry, "topology.solids")
            ok = solids == 2
            outcome += f". Solids measured: {solids}"
        rows.append({"file": name, "what": what, "expected": expectation, "outcome": outcome,
                     "pass": ok and job["http_status"] < 500})
    return rows


# --- summary ------------------------------------------------------------------------
def summarise(data: dict) -> dict:
    design = [r for r in data["design"] if r["outcome"] != "Not scored"]

    def count(prefix):
        return sum(1 for r in design if r["outcome"].startswith(prefix))

    def passed(rows):
        return [sum(1 for r in rows if r["pass"]), len(rows)]

    return {
        "measurements": passed(data["measurements"]),
        "caught": count("Caught"), "missed": count("Missed"),
        "should_flag": count("Caught") + count("Missed"),
        "correctly_clear": count("Correctly clear"), "false_alarms": count("False alarm"),
        "should_clear": count("Correctly clear") + count("False alarm"),
        "not_anticipated": count("Not anticipated"),
        "cost": passed(data["cost"]),
        "behaviour": passed(data["behaviour"]),
        "robustness": passed(data["robustness"]),
        "ai": passed(data["ai"]) if data["ai"] else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ai", action="store_true", help="also run the AI review on a subset of cases (uses quota)")
    args = parser.parse_args()

    freecad = json.loads((PARTS / "freecad_measurements.json").read_text())
    p = Platform(use_ai=args.ai)
    started = time.perf_counter()

    print("measurements...")
    measurements = run_measurements(p, freecad["parts"])
    print("design review...")
    design, ai = run_design(p, args.ai)
    print("cost...")
    cost, behaviour = run_cost(p)
    quotes = run_quotes(p)
    print("robustness...")
    robustness = run_robustness(p)

    data = {
        "generated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "freecad_version": freecad["freecad_version"],
        "seconds": round(time.perf_counter() - started, 1),
        "measurements": measurements, "design": design, "cost": cost, "behaviour": behaviour,
        "quotes": quotes, "limits": run_limits(), "robustness": robustness, "ai": ai,
        "sources": {k: {"title": t, "url": u, "figures": f} for k, (t, u, f) in SOURCES.items()},
    }
    data["summary"] = summarise(data)

    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "validation_results.json").write_text(json.dumps(data, indent=2, default=str))

    from report import write_markdown, write_workbook

    write_workbook(data, RESULTS / "Validation_Report.xlsx")
    write_markdown(data, RESULTS / "VALIDATION_REPORT.md")

    s = data["summary"]
    print(f"\nmeasurements {s['measurements'][0]}/{s['measurements'][1]} | "
          f"caught {s['caught']}/{s['should_flag']} | clear {s['correctly_clear']}/{s['should_clear']} | "
          f"false alarms {s['false_alarms']} | not anticipated {s['not_anticipated']} | "
          f"cost {s['cost'][0]}/{s['cost'][1]} | behaviour {s['behaviour'][0]}/{s['behaviour'][1]} | "
          f"robustness {s['robustness'][0]}/{s['robustness'][1]}"
          + (f" | AI {s['ai'][0]}/{s['ai'][1]}" if s["ai"] else ""))
    print("wrote", RESULTS)


if __name__ == "__main__":
    main()
