"""Render a compact comparison table from evaluate_model.py JSON results."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


COLUMNS = (
    ("label", "Model"),
    ("examples", "Examples"),
    ("mae", "MAE"),
    ("within_one_point_rate", "Within 1 point"),
    ("score_coverage", "Score coverage"),
    ("valid_json_rate", "Valid JSON"),
    ("valid_score_schema_rate", "Valid schema"),
    ("evidence_id_precision", "Evidence ID precision"),
    ("mean_latency_ms", "Mean latency ms"),
    ("mean_cost_usd", "Mean cost USD"),
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", nargs="+", type=Path, help="evaluate_model.py JSON result files")
    parser.add_argument("--output", type=Path, default=Path("jobs/finetuning/results/comparison.csv"))
    args = parser.parse_args()
    rows = [json.loads(path.read_text(encoding="utf-8")) for path in args.results]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=[key for key, _ in COLUMNS])
        writer.writeheader()
        writer.writerows({key: result.get(key) for key, _ in COLUMNS} for result in rows)
    widths = [max(len(label), *(len(str(row.get(key, ""))) for row in rows)) for key, label in COLUMNS]
    print("| " + " | ".join(label.ljust(width) for (_, label), width in zip(COLUMNS, widths, strict=True)) + " |")
    print("| " + " | ".join("-" * width for width in widths) + " |")
    for row in rows:
        print("| " + " | ".join(str(row.get(key, "")).ljust(width) for (key, _), width in zip(COLUMNS, widths, strict=True)) + " |")
    print(f"\nCSV saved to {args.output}")


if __name__ == "__main__":
    main()
