"""
Run: python -m evals.run [--compare baseline.json] [--lite]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

# --lite before cached settings (fewer LLM calls for free Gemini tier)
if "--lite" in sys.argv:
    os.environ.setdefault("GRAPH_LITE_MODE", "true")

from app.config import get_settings
from app.observability.langfuse_tracing import flush_langfuse

# Populate os.environ from HiddenForces/.env before any graph/LLM calls.
_settings = get_settings()
if _settings.graph_lite_mode:
    print("Graph: LITE mode (1 critique pass, no critique LLM, fewer tests)")
if _settings.langfuse_enabled:
    print("Langfuse: enabled (traces flush after each problem)")
else:
    print("Langfuse: disabled (set LANGFUSE_ENABLED=true in .env)")

from app.clients.code_runner import run_on_inputs_sync
from app.models import Problem, Solution
from app.schemas.problem_spec import ProblemSpec, ScalarBound, TestCategory
from app.services.constraint_validator import validate_input_against_spec
from app.services.dedupe import input_fingerprint
from app.test_generation_service import generate_hidden_test_cases_verbose

DATASET_DIR = Path(__file__).parent / "dataset"
REPORTS_DIR = Path(__file__).parent / "reports"


def load_problems() -> List[Dict[str, Any]]:
    files = sorted(DATASET_DIR.glob("*.json"))
    items = []
    for path in files:
        if path.name == "README.md":
            continue
        items.append(json.loads(path.read_text(encoding="utf-8")))
    return items


def mutant_kill_rate(
    inputs: List[str],
    reference_code: str,
    mutants: List[Dict[str, Any]],
) -> float:
    if not inputs or not mutants:
        return 0.0

    expected = run_on_inputs_sync(reference_code, inputs, language="python")
    killed = 0
    for mutant in mutants:
        outs = run_on_inputs_sync(mutant["code"], inputs, language=mutant.get("language", "python"))
        for i, out in enumerate(outs):
            ref = expected[i] if i < len(expected) else None
            if ref is not None and out != ref:
                killed += 1
                break

    return killed / len(mutants)


def validity_rate(inputs: List[str], spec: ProblemSpec) -> float:
    if not inputs:
        return 0.0
    ok = sum(1 for text in inputs if validate_input_against_spec(text, spec)[0])
    return ok / len(inputs)


def dedupe_ratio(inputs: List[str]) -> float:
    if not inputs:
        return 1.0
    fps = [input_fingerprint(t) for t in inputs]
    return len(set(fps)) / len(fps)


def category_coverage(categories: List[str]) -> float:
    required = {"minimal", "boundary", "special_structure"}
    if not categories:
        return 0.0
    present = set(categories)
    return len(required & present) / len(required)


def run_eval(limit: int | None = None) -> Dict[str, Any]:
    problems = load_problems()
    if limit:
        problems = problems[:limit]

    rows = []
    started = time.perf_counter()

    for item in problems:
        problem = Problem.model_validate(item["problem"])
        solution = Solution.model_validate(item["reference_solution"])
        t0 = time.perf_counter()

        state = generate_hidden_test_cases_verbose(problem, item.get("platform", "codeforces"), solution)
        latency = time.perf_counter() - t0

        inputs = state.get("hidden_test_cases") or []
        verified = state.get("verified_tests") or []
        categories = [v.get("category") for v in verified]
        stats = state.get("verification_stats") or {}

        spec = state.get("problem_spec") or {}
        pspec = ProblemSpec(
            title=spec.get("title", problem.title),
            platform=spec.get("platform", item.get("platform", "codeforces")),
            scalar_bounds=[ScalarBound.model_validate(b) for b in spec.get("scalar_bounds", [])],
            raw_constraints=spec.get("raw_constraints", []),
            edge_case_categories=[TestCategory(c) for c in spec.get("edge_case_categories", []) if c],
        )

        row = {
            "id": item["id"],
            "validity_rate": validity_rate(inputs, pspec),
            "solution_agreement": 1.0
            - (stats.get("disagreement_count", 0) / max(stats.get("valid_count", 0) + stats.get("disagreement_count", 0), 1)),
            "mutant_kill_rate": mutant_kill_rate(inputs, solution.code, item.get("mutants", [])),
            "category_coverage": category_coverage(categories),
            "dedupe_ratio": dedupe_ratio(inputs),
            "latency_s": round(latency, 2),
            "retry_count": state.get("llm_retry_count", 0),
            "iterations": state.get("critique_iteration", 0),
            "test_count": len(inputs),
            "status": state.get("status"),
        }
        rows.append(row)
        flush_langfuse()

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "problem_count": len(rows),
        "total_latency_s": round(time.perf_counter() - started, 2),
        "averages": {
            "validity_rate": round(sum(r["validity_rate"] for r in rows) / max(len(rows), 1), 3),
            "mutant_kill_rate": round(sum(r["mutant_kill_rate"] for r in rows) / max(len(rows), 1), 3),
            "solution_agreement": round(sum(r["solution_agreement"] for r in rows) / max(len(rows), 1), 3),
        },
        "problems": rows,
    }
    return summary


def print_table(summary: Dict[str, Any]) -> None:
    print("\n| problem | tests | validity | mutant_kill | agreement | latency_s | status |")
    print("|---|--:|--:|--:|--:|--:|---|")
    for row in summary["problems"]:
        print(
            f"| {row['id']} | {row['test_count']} | {row['validity_rate']:.2f} | "
            f"{row['mutant_kill_rate']:.2f} | {row['solution_agreement']:.2f} | "
            f"{row['latency_s']} | {row['status']} |"
        )
    avg = summary["averages"]
    print(
        f"\nAverages — validity {avg['validity_rate']:.2f}, "
        f"mutant_kill {avg['mutant_kill_rate']:.2f}, agreement {avg['solution_agreement']:.2f}"
    )


def compare_reports(a_path: Path, b_path: Path) -> None:
    a = json.loads(a_path.read_text(encoding="utf-8"))
    b = json.loads(b_path.read_text(encoding="utf-8"))
    print(f"\nCompare {a_path.name} → {b_path.name}")
    for key in ("validity_rate", "mutant_kill_rate", "solution_agreement"):
        delta = b["averages"][key] - a["averages"][key]
        print(f"  {key}: {a['averages'][key]:.3f} → {b['averages'][key]:.3f} ({delta:+.3f})")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument(
        "--lite",
        action="store_true",
        help="Low Gemini usage: no critique LLM, no generate loop, fewer tests (free tier)",
    )
    parser.add_argument("--compare", type=str, default=None, help="Path to baseline report JSON")
    args = parser.parse_args()

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    summary = run_eval(limit=args.limit)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    report_path = REPORTS_DIR / f"eval_{stamp}.json"
    report_path.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    md_path = REPORTS_DIR / f"eval_{stamp}.md"
    md_path.write_text(
        f"# Eval report {stamp}\n\n```json\n{json.dumps(summary, indent=2)}\n```\n",
        encoding="utf-8",
    )

    print_table(summary)
    print(f"\nReport: {report_path}")

    if args.compare:
        compare_reports(Path(args.compare), report_path)


if __name__ == "__main__":
    main()