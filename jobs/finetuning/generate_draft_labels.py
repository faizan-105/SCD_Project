"""Draft scorer labels from the local public-card catalog using Ollama.

The output is an annotation queue, not a reviewed training dataset. Newly
generated rows are marked hand_checked=false; holdout labels need team review
before prepare_dataset.py can use them for evaluation.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sqlite3
import time
import urllib.error
import urllib.request
from pathlib import Path


ROOT = Path(__file__).parents[2]
DIMENSIONS = (
    "demand_pain", "competition", "differentiation",
    "feasibility", "risk", "learning",
)
GUIDANCE = {
    "demand_pain": "recurring customer pain supported by independent evidence",
    "competition": "strength and saturation of direct competitors; higher means less competition",
    "differentiation": "an evidence-backed gap for a defined user group",
    "feasibility": "fit to the supplied student's skills, 80 team hours, and laptop compute",
    "risk": "legal, privacy, safety, and platform-dependency risk; higher means lower risk",
    "learning": "alignment with Python and machine-learning goals and demonstrable portfolio value",
}
FIELDS = [
    "idea", "dimension", "evidence_json", "score", "confidence",
    "evidence_ids_json", "reason", "hand_checked", "profile_json",
    "review_group", "label_source", "review_status",
]
PROFILE = {
    "skills": ["python", "machine learning"],
    "hours_per_week": 10,
    "weeks_available": 4,
    "available_hours": 80,
    "team_size": 2,
    "compute": "laptop",
    "goal": "course_project",
}


def select_cards(db_path: Path, count: int) -> list[dict]:
    with sqlite3.connect(db_path) as db:
        db.row_factory = sqlite3.Row
        rows = [dict(row) for row in db.execute(
            "SELECT id,name,summary,source,url FROM cards ORDER BY source,id"
        )]

    def usable(row: dict) -> bool:
        summary = re.sub(r"\s+", " ", (row.get("summary") or "")).strip()
        if not summary or len(summary) < 25:
            return False
        if summary.lower().startswith("public github repository:"):
            return False
        if any(term in summary.lower() for term in ("my name is", "showcasing my profile")):
            return False
        if row.get("source") == "github":
            return True
        name = row.get("name", "").lower()
        return name.startswith((
            "show hn:", "launching ", "sift:", "rex is now", "introducing ",
            "laravel for cobol", "introducing minimax", "launching s3 wormhole",
            "the e-ink computing challenge",
            "agent harnesses need", "man hooks up",
        ))

    chosen = [row for row in rows if row.get("source") == "github" and usable(row)]
    chosen.extend(row for row in rows if row.get("source") == "hackernews" and usable(row))
    unique = []
    seen = set()
    for row in chosen:
        if row["id"] in seen:
            continue
        seen.add(row["id"])
        row["summary"] = re.sub(r"\s+", " ", row["summary"]).strip()[:1000]
        unique.append(row)
        if len(unique) == count:
            break
    if len(unique) < count:
        raise ValueError(f"Need {count} usable idea cards; found {len(unique)}")
    return unique


def ask_ollama(batch: list[dict], model: str, endpoint: str, timeout: int) -> list[dict]:
    rubric = "\n".join(f"- {name}: {meaning}" for name, meaning in GUIDANCE.items())
    system = (
        "Draft proposed scorer labels for team review. Use only each supplied public card and profile; "
        "do not claim market validation, customer demand, competitor coverage, or safety facts that the "
        "card does not establish. Scores are integers 0..5 and confidence is 0..1. When evidence is "
        "insufficient, assign 0 and confidence 0. Return six scores and confidences in dimension order. "
        "These are unreviewed drafts, not ground truth. Return compact JSON arrays and no explanations.\n"
        f"Dimension definitions:\n{rubric}\n"
        "Return every requested idea in input order. Keep each reason to one short sentence, 12 words maximum. "
        "Return only JSON with shape {\"items\":[{\"idea_index\":1,\"scores\":{DIMENSION:{\"score\":0,\"confidence\":0.0,\"evidence_ids\":[\"id#c0\"],\"reason\":\"...\"}}}]}."
    )
    schema = {
        "type": "object",
        "properties": {
            "items": {
                "type": "array",
                "minItems": len(batch),
                "maxItems": len(batch),
                "items": {
                    "type": "object",
                    "properties": {
                        "idea_index": {"type": "integer", "enum": list(range(1, len(batch) + 1))},
                        "scores": {"type": "array", "items": {"type": "integer", "minimum": 0, "maximum": 5}, "minItems": len(DIMENSIONS), "maxItems": len(DIMENSIONS)},
                        "confidences": {"type": "array", "items": {"type": "number", "minimum": 0, "maximum": 1}, "minItems": len(DIMENSIONS), "maxItems": len(DIMENSIONS)},
                    },
                    "required": ["idea_index", "scores", "confidences"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["items"],
        "additionalProperties": False,
    }
    payload = {
        "model": model,
        "stream": False,
        "format": schema,
        "options": {"temperature": 0, "num_predict": 4096},
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": json.dumps(batch, ensure_ascii=False)},
        ],
    }
    request = urllib.request.Request(
        endpoint.rstrip("/") + "/api/chat",
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        response_data = json.loads(response.read().decode("utf-8"))
    content = response_data.get("message", {}).get("content", "")
    parsed = json.loads(content)
    items = parsed.get("items")
    if not isinstance(items, list) or len(items) != len(batch):
        raise ValueError(f"Ollama returned {len(items) if isinstance(items, list) else 'no'} idea labels for batch size {len(batch)}")
    return items


def validate_label(item: dict, evidence_id: str) -> None:
    scores = item.get("scores")
    if not isinstance(scores, dict) or set(scores) != set(DIMENSIONS):
        raise ValueError("Ollama did not return all six rubric dimensions")
    for dimension, label in scores.items():
        if (not isinstance(label, dict) or not isinstance(label.get("score"), int)
                or not 0 <= label["score"] <= 5
                or not isinstance(label.get("confidence"), (int, float))
                or not 0 <= label["confidence"] <= 1
                or evidence_id not in label.get("evidence_ids", [])
                or not isinstance(label.get("reason"), str) or not label["reason"].strip()):
            raise ValueError(f"Invalid draft label for {dimension}; leaving this batch unaccepted")


def build(db_path: Path, output: Path, model: str, endpoint: str, count: int,
          batch_size: int, timeout: int) -> dict:
    cards = select_cards(db_path, count)
    output.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    if output.is_file():
        with output.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
    covered = {}
    for row in rows:
        covered.setdefault(row["idea"], set()).add(row["dimension"])
    pending = [(index, card) for index, card in enumerate(cards)
               if not set(DIMENSIONS) <= covered.get(f"{card['name']}: {card['summary']}", set())]
    for offset in range(0, len(pending), batch_size):
        indexed_batch = pending[offset:offset + batch_size]
        cards_batch = [card for _, card in indexed_batch]
        prompt_batch = []
        for local_index, card in enumerate(cards_batch, start=1):
            evidence_id = f"{card['id']}#c0"
            prompt_batch.append({
                "idea_index": local_index,
                "idea": f"{card['name']}: {card['summary']}",
                "evidence_id": evidence_id,
                "evidence": [{
                    "evidence_id": evidence_id,
                    "card_id": card["id"],
                    "quote": card["summary"],
                    "source": card["source"],
                    "url": card["url"],
                }],
                "student_profile": PROFILE,
            })
        results = ask_ollama(prompt_batch, model, endpoint, timeout)
        for (index, card), prompt, result in zip(indexed_batch, prompt_batch, results):
            if isinstance(result.get("scores"), list) and isinstance(result.get("confidences"), list):
                result["scores"] = {
                    dimension: {
                        "score": score,
                        "confidence": confidence,
                        "evidence_ids": [prompt["evidence_id"]],
                        "reason": (
                            "One public card cannot establish this dimension; team review required."
                            if score == 0 else
                            "Provisional local-model judgment from one public card; team review required."
                        ),
                    }
                    for dimension, score, confidence in zip(DIMENSIONS, result["scores"], result["confidences"])
                }
            evidence_id = prompt["evidence_id"]
            validate_label(result, evidence_id)
            group = "HOLDOUT_CANDIDATE" if index < 10 else "TRAIN_CANDIDATE"
            evidence_json = json.dumps(prompt["evidence"], ensure_ascii=False, separators=(",", ":"))
            profile_json = json.dumps(PROFILE, ensure_ascii=False, separators=(",", ":"))
            idea = prompt["idea"]
            for dimension in DIMENSIONS:
                label = result["scores"][dimension]
                rows.append({
                    "idea": idea,
                    "dimension": dimension,
                    "evidence_json": evidence_json,
                    "score": label["score"],
                    "confidence": label["confidence"],
                    "evidence_ids_json": json.dumps(label["evidence_ids"], ensure_ascii=False),
                    "reason": label["reason"],
                    "hand_checked": "false",
                    "profile_json": profile_json,
                    "review_group": group,
                    "label_source": f"ollama-draft:{model}",
                    "review_status": "NEEDS_TEAM_REVIEW",
                })
        with output.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        print(f"Drafted {len(rows)}/{count * len(DIMENSIONS)} rows; completed card {offset + len(cards_batch)} of {len(pending)} pending", flush=True)
    return {"ideas": count, "rows": len(rows), "holdout_candidate_rows": min(10, count) * len(DIMENSIONS),
            "hand_checked_rows": sum(row.get("hand_checked", "").lower() == "true" for row in rows),
            "unreviewed_rows": sum(row.get("hand_checked", "").lower() != "true" for row in rows),
            "output": str(output)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=ROOT / "data" / "knowledge" / "knowledge.sqlite3")
    parser.add_argument("--output", type=Path, default=ROOT / "jobs" / "finetuning" / "data" / "score_examples_draft.csv")
    parser.add_argument("--model", default="llama3.2:3b")
    parser.add_argument("--endpoint", default="http://localhost:11434")
    parser.add_argument("--ideas", type=int, default=50)
    parser.add_argument("--batch-size", type=int, default=5)
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()
    if not args.db.is_file():
        raise SystemExit(f"Knowledge DB not found: {args.db}")
    if args.ideas < 50:
        raise SystemExit("Assignment target needs 50 ideas x 6 dimensions = at least 300 rows")
    if args.batch_size < 1 or args.batch_size > 5:
        raise SystemExit("Use a batch size from 1 to 5 for local model memory")
    started = time.time()
    summary = build(args.db, args.output, args.model, args.endpoint, args.ideas, args.batch_size, args.timeout)
    summary["elapsed_seconds"] = round(time.time() - started, 1)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
