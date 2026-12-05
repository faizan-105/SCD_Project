"""Build visibly fictional M11 demonstration cases from public-research hypotheses.

These generated responses are not student research, not a random sample, and not
eligible for accuracy claims. Do not copy them into cases.jsonl or a project report
as collected evidence.
"""
from __future__ import annotations

import json
import random
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent
INPUT = ROOT / "cases.public-research.jsonl"
OUTPUT = ROOT / "cases.synthetic-demo.jsonl"
SEED = 20261206

RESPONSE_TEMPLATES = {
    "deadlines": [
        "I would use this only if I can correct imported due dates.",
        "I already check course messages; reminders might help during busy weeks.",
        "I sometimes forget a deadline, but I do not want another app notification.",
        "A weekly list would be useful if adding assignments takes under a minute.",
        "I would rather keep deadlines in my calendar.",
    ],
    "peer": [
        "Finding a common time is harder than finding classmates.",
        "I would join if the group is only for my course and I control my availability.",
        "I prefer asking friends directly and might not install another app.",
        "A tutor match would need a way to show course experience and trust.",
        "A study group helps me stay on task, though it does not always improve grades.",
    ],
    "materials": [
        "I have delayed buying a required book until I knew whether it was necessary.",
        "I would check used copies if the edition and seller are clear.",
        "A free reading link is useful only if the instructor confirms it matches the course.",
        "I usually ask classmates where they found course materials.",
        "I would not trust a listing without a safe way to verify the book and seller.",
    ],
    "support": [
        "I would use an official directory if its details were current and easy to understand.",
        "I would rather ask a staff member than enter personal information in an app.",
        "Knowing which office to contact could save time when I need help.",
        "This would only help if the services listed actually exist at my university.",
        "I do not want an app making eligibility decisions for me.",
    ],
    "policy_access": [
        "I want a direct quote from the syllabus before trusting a policy summary.",
        "I have seen different AI-use rules across courses and would check the instructor's version.",
        "Accessibility guidance should point to the university office, not replace it.",
        "I would use a course FAQ if it shows the source document for every answer.",
        "I would not upload private coursework unless the data handling is clear.",
    ],
}

# This balanced mix is for exercising each deterministic decision branch only.
# It is not a set of reviewed or observed verdicts.
DEMO_LABELS = ["GO"] * 5 + ["PIVOT"] * 5 + ["NO-GO"] * 5 + ["INSUFFICIENT_EVIDENCE"] * 5


def theme_for(case_id: str) -> str:
    number = int(case_id.split("-")[1])
    return ("deadlines" if number <= 4 else "peer" if number <= 8 else
            "materials" if number <= 12 else "support" if number <= 16 else "policy_access")


def scores_for(label: str, index: int, evidence_ids: list[str]) -> dict:
    if label == "GO":
        values = [4.0, 3.5, 4.0, 4.5, 4.0, 4.0]
        source_count, platforms, hours, available = 3, 3, 32, 80
    elif label == "PIVOT":
        values = [3.5, 3.0, 1.0, 4.0, 3.5, 4.0]
        source_count, platforms, hours, available = 3, 3, 40, 80
    elif label == "NO-GO":
        values = [2.0, 2.0, 2.0, 2.0, 2.0, 2.0]
        source_count, platforms, hours, available = 3, 3, 40, 80
    else:
        values = [4.0, 3.5, 4.0, 4.5, 4.0, 4.0]
        source_count, platforms, hours, available = 1, 1, 32, 80

    dims = ("demand_pain", "competition", "differentiation", "feasibility", "risk", "learning")
    result = {}
    for offset, (dimension, score) in enumerate(zip(dims, values, strict=True)):
        # Rotate real public citation IDs for traceability; the score itself is
        # fictional and must not be mistaken for a claim made by those sources.
        result[dimension] = {
            "score": score,
            "confidence": 0.8,
            "evidence_ids": [evidence_ids[offset % len(evidence_ids)]],
            "reason": "SYNTHETIC DEMO SCORE: illustrative only; public source does not assert this rubric score.",
        }
    return {
        "request": {
            "goal": "course_project", "scores": result,
            "source_count": source_count, "platforms": platforms,
            "estimated_hours": hours, "available_hours": available,
            "legal_or_safety_blocker": False, "duplicate": False,
        },
        "synthetic_gate_fixture": {"note": "Source-gate values are demo inputs; the insufficient-evidence cases deliberately understate the available citations to exercise abstention."},
    }


def main() -> None:
    rng = random.Random(SEED)
    source_rows = [json.loads(line) for line in INPUT.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(source_rows) != 20:
        raise ValueError(f"Expected 20 public-research hypotheses, found {len(source_rows)}")
    labels = DEMO_LABELS.copy()
    rng.shuffle(labels)
    output = []
    for index, (row, demo_label) in enumerate(zip(source_rows, labels, strict=True), start=1):
        evidence_ids = [item["source_id"] for item in row["evidence"]]
        inputs = scores_for(demo_label, index, evidence_ids)
        template = RESPONSE_TEMPLATES[theme_for(row["case_id"])].copy()
        rng.shuffle(template)
        output.append({
            "case_id": f"SYNTH-{row['case_id']}",
            "idea": row["idea"],
            "synthetic": True,
            "data_origin": "AI-generated fictional student-like responses; no real students were sampled or interviewed",
            "sampling_method": "seeded random selection from generated text templates; NOT a random sample",
            "synthetic_student_responses": [
                {"fictional_id": f"SYN-{row['case_id']}-{n:02d}",
                 "fictional_response": f"{text} (RANDOM/SYNTHETIC — NOT A REAL STUDENT QUOTE)",
                 "counts_as_evidence": False}
                for n, text in enumerate(template, start=1)
            ],
            "public_sources": row["evidence"],
            "ai_demo_reference_verdict": demo_label,
            "label_status": "SYNTHETIC_BRANCH_FIXTURE_NOT_HUMAN_GROUND_TRUTH",
            "request": inputs["request"],
            "synthetic_gate_fixture": inputs["synthetic_gate_fixture"],
        })
    OUTPUT.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in output), encoding="utf-8")
    print(f"Wrote {len(output)} synthetic M11 demo cases to {OUTPUT}")
    print("Balanced demo labels: 5 per class; generated responses are explicitly not real student evidence.")


if __name__ == "__main__":
    main()
