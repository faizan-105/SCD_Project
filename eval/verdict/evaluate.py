"""Evaluate M11 verdicts against team-reviewed labels and save per-case predictions."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import httpx
from compare import compare as compare_reports, read_report

LABELS = ("GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE")
DEFAULT_CASES = Path(__file__).with_name("cases.jsonl")


def read_cases(path: Path, minimum: int) -> list[dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(rows) < minimum:
        raise ValueError(f"Verdict evaluation requires at least {minimum} reviewed cases; found {len(rows)}")
    seen: set[str] = set()
    for index, row in enumerate(rows, start=1):
        if not isinstance(row, dict):
            raise ValueError(f"Case {index} must be a JSON object")
        case_id = row.get("case_id")
        if not isinstance(case_id, str) or not case_id.strip() or case_id in seen:
            raise ValueError(f"Case {index} needs a unique non-empty case_id")
        seen.add(case_id)
        if row.get("human_verdict") not in LABELS:
            raise ValueError(f"Case {case_id}: human_verdict must be one of {', '.join(LABELS)}")
        if not isinstance(row.get("request"), dict):
            raise ValueError(f"Case {case_id} needs a request object matching POST /verdict")
    missing_labels = set(LABELS) - {row["human_verdict"] for row in rows}
    if missing_labels:
        raise ValueError(f"Reviewed set must include examples from all four verdict classes; missing {sorted(missing_labels)}")
    return rows


def evaluate(rows: list[dict], url: str, timeout: float) -> dict:
    matrix = {actual: {predicted: 0 for predicted in LABELS} for actual in LABELS}
    cases = []
    with httpx.Client(timeout=timeout) as client:
        for row in rows:
            response = client.post(f"{url.rstrip('/')}/verdict", json=row["request"])
            response.raise_for_status()
            predicted = response.json().get("verdict")
            if predicted not in LABELS:
                raise ValueError(f"Case {row['case_id']}: service returned unexpected verdict {predicted!r}")
            actual = row["human_verdict"]
            matrix[actual][predicted] += 1
            cases.append({"case_id": row["case_id"], "human_verdict": actual,
                          "predicted_verdict": predicted, "match": actual == predicted})
    count = len(cases)
    correct = sum(case["match"] for case in cases)
    no_go_total = sum(matrix["NO-GO"].values())
    return {
        "engine": "M11 verdict endpoint",
        "endpoint": url.rstrip("/"),
        "cases": count,
        "human_label_counts": dict(Counter(row["human_verdict"] for row in rows)),
        "accuracy": round(correct / count, 4),
        "confusion_matrix": {"rows": "human verdict", "columns": "predicted verdict", "labels": list(LABELS), "counts": matrix},
        "false_go_on_human_no_go": matrix["NO-GO"]["GO"],
        "human_no_go_cases": no_go_total,
        "false_go_rate_on_human_no_go": round(matrix["NO-GO"]["GO"] / no_go_total, 4) if no_go_total else None,
        "results": cases,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, default=DEFAULT_CASES)
    parser.add_argument("--url", required=True, help="Base URL for one M11 configuration, such as http://localhost:8005")
    parser.add_argument("--output", type=Path, default=Path("-"), help="JSON output path, or - for stdout")
    parser.add_argument("--minimum", type=int, default=20, help="Minimum team-reviewed cases (default: 20)")
    parser.add_argument("--timeout", type=float, default=30)
    parser.add_argument("--baseline-report", type=Path, help="Compare this run with a saved baseline report")
    args = parser.parse_args()
    if args.minimum < 1 or args.timeout <= 0:
        parser.error("--minimum and --timeout must be positive")
    report = evaluate(read_cases(args.cases, args.minimum), args.url, args.timeout)
    if args.baseline_report:
        report = {"run": report, "comparison_to_baseline": compare_reports(read_report(args.baseline_report), report)}
    rendered = json.dumps(report, indent=2) + "\n"
    if str(args.output) == "-":
        print(rendered, end="")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
        print(json.dumps({key: value for key, value in report.items() if key != "results"}, indent=2))
