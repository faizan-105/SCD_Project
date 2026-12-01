"""Compare two M11 evaluation JSON reports produced on the same labeled cases."""
import argparse
import json
from pathlib import Path


def read_report(path: Path) -> dict:
    report = json.loads(path.read_text(encoding="utf-8"))
    required = {"cases", "accuracy", "confusion_matrix", "false_go_on_human_no_go", "results"}
    missing = required - set(report)
    if missing:
        raise ValueError(f"{path}: missing report fields {sorted(missing)}")
    return report


def compare(before: dict, after: dict) -> dict:
    before_labels = {row["case_id"]: row["human_verdict"] for row in before["results"]}
    after_labels = {row["case_id"]: row["human_verdict"] for row in after["results"]}
    if before_labels != after_labels:
        raise ValueError("Before and after reports must use the same case IDs and human labels")
    return {
        "cases": len(before_labels),
        "accuracy": {"before": before["accuracy"], "after": after["accuracy"],
                     "change": round(after["accuracy"] - before["accuracy"], 4)},
        "false_go_on_human_no_go": {"before": before["false_go_on_human_no_go"],
                                     "after": after["false_go_on_human_no_go"],
                                     "change": after["false_go_on_human_no_go"] - before["false_go_on_human_no_go"]},
        "false_go_rate_on_human_no_go": {"before": before["false_go_rate_on_human_no_go"],
                                         "after": after["false_go_rate_on_human_no_go"]},
        "before_confusion_matrix": before["confusion_matrix"],
        "after_confusion_matrix": after["confusion_matrix"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    parser.add_argument("--output", type=Path, default=Path("-"))
    args = parser.parse_args()
    rendered = json.dumps(compare(read_report(args.before), read_report(args.after)), indent=2) + "\n"
    if str(args.output) == "-":
        print(rendered, end="")
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
        print(f"Wrote comparison to {args.output}")
