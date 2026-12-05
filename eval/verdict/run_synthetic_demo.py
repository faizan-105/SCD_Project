"""Send explicitly synthetic demonstration cases to M11; never compute accuracy."""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def post_verdict(url: str, payload: dict, timeout: float) -> dict:
    request = Request(url.rstrip("/") + "/verdict",
                      data=json.dumps(payload).encode("utf-8"),
                      headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError) as exc:
        raise RuntimeError(f"M11 request failed: {exc}") from exc


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--timeout", type=float, default=30)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.cases.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(rows) != 20 or not all(row.get("synthetic") is True for row in rows):
        raise ValueError("This demonstration accepts exactly 20 cases explicitly marked synthetic")
    results = []
    engine_versions = None
    for row in rows:
        answer = post_verdict(args.url, row["request"], args.timeout)
        predicted = answer.get("verdict")
        if engine_versions is None:
            engine_versions = answer.get("versions")
        results.append({
            "case_id": row["case_id"],
            "fictional_response_count": len(row["synthetic_student_responses"]),
            "ai_demo_reference_verdict": row["ai_demo_reference_verdict"],
            "m11_verdict": predicted,
            "demo_branch_match": predicted == row["ai_demo_reference_verdict"],
            "score": answer.get("score"),
            "confidence": answer.get("confidence"),
            "stability": answer.get("stability"),
            "gates": answer.get("gates"),
            "versions": answer.get("versions"),
        })
    report = {
        "report_type": "SYNTHETIC M11 LOGIC DEMONSTRATION; NOT REAL STUDENT RESEARCH OR MODEL ACCURACY",
        "cases": len(results),
        "fictional_responses": sum(row["fictional_response_count"] for row in results),
        "demo_reference_counts": dict(Counter(row["ai_demo_reference_verdict"] for row in results)),
        "verdict_counts": dict(Counter(row["m11_verdict"] for row in results)),
        "m11_versions": engine_versions,
        "branch_alignment_count": sum(row["demo_branch_match"] for row in results),
        "accuracy": None,
        "note": "All response text, rubric scores, and reference classes are generated fixtures. Branch alignment checks only that the chosen inputs exercise intended deterministic paths; it is not accuracy or validation.",
        "results": results,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "results"}, indent=2))


if __name__ == "__main__":
    main()
