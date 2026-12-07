"""Run the AI design review over the evaluation cases and score it.

    .venv/Scripts/python.exe -m evals.run              # score the current prompt
    .venv/Scripts/python.exe -m evals.run --label v2   # save under a name to compare

Each run writes a JSON record under `evals/results/`, so a prompt change can be
shown to have helped rather than asserted to have helped. This calls the live
provider and therefore costs quota, which is why it is a script and not part of
the test suite.
"""

from __future__ import annotations

import argparse
import json
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from app.services.ai.factory import build_review_agent
from app.services.analysis.dfm.rules import evaluate
from app.services.cad.occt.loader import silence_occt
from app.services.cad.occt_processor import OcctCadProcessor
from evals.cases import CASES, EvalCase
from evals.score import score_review

RESULTS = Path(__file__).resolve().parent / "results"


def run_case(engine: OcctCadProcessor, case: EvalCase) -> dict:
    geometry = engine.extract_geometry(case.path(), case.extension).model_dump(mode="json")
    config = case.config()
    findings = evaluate(geometry, config)

    started = time.perf_counter()
    review = build_review_agent().review(geometry, config, findings)
    elapsed = round((time.perf_counter() - started) * 1000)

    metrics = score_review(case, findings, review)
    return {
        "case": case.name,
        "findings": [f"{f.severity.value}:{f.id}" for f in findings],
        "score": round(statistics.mean(m.score for m in metrics), 3),
        "metrics": {m.name: {"score": round(m.score, 3), "detail": m.detail} for m in metrics},
        "latency_ms": elapsed,
        "model": review.model,
        "summary": review.summary,
        "notes": [n.model_dump() for n in review.notes],
        "questions": review.questions,
        "unverified_figures": review.unverified_figures,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Score the AI design review.")
    parser.add_argument("--label", default="run", help="Name this run for comparison.")
    parser.add_argument("--only", help="Run a single case by name.")
    args = parser.parse_args()

    silence_occt()
    engine = OcctCadProcessor()
    cases = [c for c in CASES if not args.only or c.name == args.only]

    results = []
    for case in cases:
        result = run_case(engine, case)
        results.append(result)
        print(f"\n{'=' * 78}\n{case.name}  score {result['score']:.2f}  ({result['latency_ms']} ms)")
        print(f"  rules: {', '.join(result['findings']) or 'none'}")
        for name, metric in result["metrics"].items():
            mark = "ok  " if metric["score"] == 1 else "FAIL" if metric["score"] == 0 else "part"
            print(f"  {mark} {name:22s} {metric['score']:.2f}  {metric['detail']}")
        print(f"  summary: {result['summary']}")

    overall = round(statistics.mean(r["score"] for r in results), 3) if results else 0.0
    weakest = sorted(results, key=lambda r: r["score"])[:3]
    print(f"\n{'=' * 78}\nOVERALL {overall:.3f} over {len(results)} case(s)")
    print("weakest:", ", ".join(f"{r['case']} {r['score']:.2f}" for r in weakest))

    RESULTS.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    path = RESULTS / f"{stamp}-{args.label}.json"
    path.write_text(
        json.dumps({"label": args.label, "overall": overall, "cases": results}, indent=2),
        encoding="utf-8",
    )
    print("saved", path.name)


if __name__ == "__main__":
    main()
