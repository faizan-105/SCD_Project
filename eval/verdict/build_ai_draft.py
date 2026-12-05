"""Generate a synthetic, AI-proposed M11 review set. Not human ground truth."""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).with_name("cases.ai-draft.jsonl")
REVIEW = Path(__file__).with_name("AI_DRAFT_REVIEW.md")
DIMENSIONS = ("demand_pain", "competition", "differentiation", "feasibility", "risk", "learning")

# These are synthetic scenario fixtures, intentionally balanced 5 per proposed class.
# They exercise verdict branches; they are not observed user cases or market evidence.
SPECS = [
    ("go-01", "Campus assignment reminder for students", "GO", [4, 3, 4, 4, 4, 5], 4, 2, 30, 80, False, False, "Strong hypothetical need, feasible scope, adequate evidence-gate inputs, and high course-project score."),
    ("go-02", "Shared lab-equipment booking for one department", "GO", [4, 3, 4, 5, 4, 4], 5, 3, 24, 60, False, False, "Hypothetically clear workflow, manageable build, and scores above the minimum floor."),
    ("go-03", "Campus lost-and-found matching board", "GO", [4, 3, 4, 4, 4, 4], 4, 2, 32, 80, False, False, "A bounded campus MVP with adequate hypothetical source coverage and score above GO threshold."),
    ("go-04", "Peer tutoring session scheduler", "GO", [4, 3, 4, 4, 4, 5], 5, 2, 28, 70, False, False, "Hypothetical user pain and learning value are high; no hard blocker and sufficient hours."),
    ("go-05", "Course-based study group scheduler that matches classmates by free time", "GO", [4, 3, 4, 4, 4, 4], 4, 2, 36, 90, False, False, "A focused course workflow that does not depend on dorms or other residential facilities; hypothetical evidence coverage and build time meet the scenario assumptions."),
    ("pivot-01", "All-in-one student social and learning network", "PIVOT", [4, 2, 1, 3, 3, 4], 4, 2, 30, 80, False, False, "The broad concept has a differentiation weakness; narrow it to one user workflow."),
    ("pivot-02", "AI lecture-note summarizer for every course", "PIVOT", [4, 1, 2, 3, 2, 4], 4, 2, 40, 80, False, False, "Crowded space and unresolved quality/risk concerns suggest a narrower, reviewable MVP."),
    ("pivot-03", "Student budget app with automatic bank sync", "PIVOT", [3, 2, 2, 2, 2, 4], 4, 2, 40, 80, False, False, "Potentially useful, but integrations and risk reduce feasibility; start with manual tracking."),
    ("pivot-04", "Marketplace for every campus service", "PIVOT", [3, 2, 1, 2, 3, 4], 5, 2, 40, 80, False, False, "Too broad and weakly differentiated; validate one service category first."),
    ("pivot-05", "Personalized study planner using grades and calendars", "PIVOT", [3, 2, 2, 3, 2, 4], 4, 2, 30, 80, False, False, "Could help, but privacy and differentiation need a smaller, safer experiment."),
    ("no-go-01", "Build a complete replacement for a university LMS", "NO-GO", [2, 2, 2, 1.5, 2, 2], 4, 2, 200, 80, False, False, "The hypothetical full-platform scope exceeds available hours and the scores remain below threshold."),
    ("no-go-02", "Face-recognition attendance system without consent safeguards", "NO-GO", [3, 2, 2, 3, 2, 3], 4, 2, 40, 80, True, False, "The assumed legal/safety blocker fails the hard risk gate."),
    ("no-go-03", "Copy an existing campus app with identical core features", "NO-GO", [3, 2, 1, 4, 4, 3], 4, 2, 30, 80, False, True, "The assumed same-user duplicate and differentiation below 3 fail the duplicate gate."),
    ("no-go-04", "Real-time exam proctoring using hidden webcam monitoring", "NO-GO", [2, 2, 2, 2, 1.5, 2], 4, 2, 35, 80, True, False, "The assumed privacy/safety blocker means this version should not proceed."),
    ("no-go-05", "Custom campus payment processor with one-person team", "NO-GO", [2, 2, 2, 1.5, 2, 2], 4, 2, 120, 40, False, False, "The assumed build exceeds available hours and weighted score is below the no-go threshold."),
    ("insufficient-01", "Student deadline reminders, supported by one source", "INSUFFICIENT_EVIDENCE", [4, 3, 4, 4, 4, 4], 1, 1, 30, 80, False, False, "High hypothetical scores cannot overcome the minimum independent-source/platform gate."),
    ("insufficient-02", "Campus tutoring matcher, two sources on one platform", "INSUFFICIENT_EVIDENCE", [4, 3, 4, 4, 4, 4], 2, 1, 28, 70, False, False, "The hypothetical evidence spans only one platform, so M11 should abstain."),
    ("insufficient-03", "AI study coach with low-confidence scores", "INSUFFICIENT_EVIDENCE", [4, 4, 4, 4, 4, 4], 4, 2, 35, 80, False, False, "Dimension confidence values are intentionally low; confidence should fall under the configured minimum."),
    ("insufficient-04", "Peer note exchange with only two independent sources", "INSUFFICIENT_EVIDENCE", [4, 3, 4, 4, 4, 4], 2, 2, 30, 80, False, False, "The two-platform count is not enough: at least three independent sources are required."),
    ("insufficient-05", "Course project tracker with no citations for learning", "INSUFFICIENT_EVIDENCE", [4, 3, 4, 4, 4, 4], 4, 2, 30, 80, False, False, "The learning dimension has no evidence IDs, so the evidence gate should fail."),
]


def main() -> None:
    rows = []
    table = [
        "# AI-proposed M11 review set (synthetic; not ground truth)", "",
        "> Generated by an AI model for branch-coverage practice. These are invented scenarios and fixture IDs, not internet research, real user validations, or public-source evidence. Faizan and Abdul approved the other 19 cases; GO-05 was replaced at their request with a course-based study-group scheduler while retaining its proposed GO class. Even after team review, this synthetic set is not real-world validation and must not be reported as market accuracy. Use actual case inputs/evidence before promoting anything into the real `cases.jsonl` evaluation.", "",
        "Proposed split: five cases per class. Suggested verdicts and rationales are AI drafts; team review status is shown per row.", "",
        "| Case | Scenario | AI-proposed class | Why this class was proposed | Faizan / Abdul review | Agreed real verdict / notes |",
        "|---|---|---|---|---|---|",
    ]
    for case_id, idea, proposed, scores, sources, platforms, hours, available, blocker, duplicate, rationale in SPECS:
        confidences = [0.8] * 6
        if case_id == "insufficient-03":
            confidences = [0.1] * 6
        request = {
            "goal": "course_project",
            "scores": {
                dimension: {
                    "score": score,
                    "confidence": confidence,
                    "evidence_ids": [] if case_id == "insufficient-05" and dimension == "learning" else [f"SYNTHETIC-{case_id}-{dimension}"],
                    "reason": "AI-generated synthetic fixture; replace with reviewed case evidence.",
                }
                for dimension, score, confidence in zip(DIMENSIONS, scores, confidences, strict=True)
            },
            "source_count": sources,
            "platforms": platforms,
            "estimated_hours": hours,
            "available_hours": available,
            "legal_or_safety_blocker": blocker,
            "duplicate": duplicate,
        }
        review_status = "UPDATED_PER_TEAM_REQUEST; GO_CLASS_RETAINED" if case_id == "go-05" else "APPROVED_BY_FAIZAN_AND_ABDUL"
        rows.append({
            "case_id": case_id,
            "idea": idea,
            "proposed_verdict": proposed,
            "review_status": review_status,
            "proposal_rationale": rationale,
            "synthetic_fixture": True,
            "request": request,
        })
        review_note = "replaced per request; GO class retained" if case_id == "go-05" else "approved by both (synthetic fixture only)"
        table.append(f"| `{case_id}` | {idea} | **{proposed}** | {rationale} | {review_note} | synthetic; not real-world validation |")
    OUT.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n", encoding="utf-8")
    REVIEW.write_text("\n".join(table) + "\n", encoding="utf-8")
    print(f"Wrote {len(rows)} synthetic draft cases to {OUT}")
    print(f"Wrote team review worksheet to {REVIEW}")
    print("Counts: GO=5, PIVOT=5, NO-GO=5, INSUFFICIENT_EVIDENCE=5")
    print("These drafts are not eligible for human-labeled evaluation until replaced with real cases and reviewed by both teammates.")


if __name__ == "__main__":
    main()
