"""Deterministic M11 verdict engine. Model outputs never decide the verdict."""
from __future__ import annotations

from dataclasses import dataclass, replace
import os
from pathlib import Path
from typing import Literal

import yaml

Dimension = Literal["demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"]
DIMENSIONS: tuple[Dimension, ...] = (
    "demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"
)
DEFAULTS = {
    "startup": {"demand_pain": 25, "competition": 20, "differentiation": 20, "feasibility": 15, "risk": 15, "learning": 5},
    "portfolio": {"demand_pain": 15, "competition": 15, "differentiation": 15, "feasibility": 25, "risk": 10, "learning": 20},
    "course_project": {"demand_pain": 10, "competition": 10, "differentiation": 15, "feasibility": 35, "risk": 10, "learning": 20},
}
CONFIG_PATH = Path(os.getenv("VERDICT_CONFIG", Path(__file__).parents[1] / "config.yaml"))


def load_config() -> dict:
    with CONFIG_PATH.open(encoding="utf-8") as stream:
        config = yaml.safe_load(stream) or {}
    if not isinstance(config.get("weights"), dict) or not isinstance(config.get("thresholds"), dict):
        raise ValueError(f"Invalid verdict config at {CONFIG_PATH}")
    return config


@dataclass
class Score:
    score: float
    confidence: float
    evidence_ids: list[str]
    reason: str = ""


@dataclass
class Gates:
    evidence: bool
    feasibility: bool
    risk: bool
    duplicate: bool
    details: dict[str, str]


@dataclass
class Verdict:
    verdict: str
    stability: str
    score: float
    confidence: float
    gates: Gates
    weights: dict[str, float]
    thresholds: dict[str, float]
    scores: dict[str, Score]
    weakest_dimension: str | None
    what_would_make_go: list[dict]
    sensitivity: dict
    versions: dict[str, str]


def apply_challenges(scores: dict[str, Score], accepted_objections: dict[str, int]) -> dict[str, Score]:
    """Apply only critic-accepted objections; cap score reduction at 1.0 per dimension."""
    if set(accepted_objections) - set(DIMENSIONS):
        raise ValueError("Challenge contains an unknown dimension")
    updated = {dimension: replace(score, evidence_ids=list(score.evidence_ids))
               for dimension, score in scores.items()}
    for dimension, count in accepted_objections.items():
        if count < 0:
            raise ValueError("Objection counts cannot be negative")
        if count:
            score = updated[dimension]
            updated[dimension] = replace(
                score,
                score=max(0, score.score - 0.5 * min(count, 2)),
                confidence=max(0, score.confidence - 0.1 * count),
                reason=(score.reason + f" Critic accepted {count} evidence-backed objection(s).").strip(),
            )
    return updated


def _weighted_score(scores: dict[str, Score], weights: dict[str, float]) -> float:
    return round(sum(scores[d].score * weights[d] for d in DIMENSIONS) / 5, 2)


def _base_verdict(total: float, scores: dict[str, Score], t_go: float, t_no: float, floor: float) -> str:
    if total >= t_go and all(scores[d].score >= floor for d in DIMENSIONS[:5]):
        return "GO"
    if total >= t_no or any(scores[d].score < floor for d in DIMENSIONS[:5]):
        return "PIVOT"
    return "NO-GO"


def evaluate(*, scores: dict[str, Score], goal: str, source_count: int,
             platforms: int, estimated_hours: float, available_hours: float,
             legal_or_safety_blocker: bool = False, duplicate: bool = False,
             duplicate_name: str | None = None, weights: dict[str, float] | None = None,
             t_go: float | None = None, t_no: float | None = None, floor: float | None = None,
             min_confidence: float | None = None, engine_version: str | None = None) -> Verdict:
    if set(scores) != set(DIMENSIONS):
        missing = sorted(set(DIMENSIONS) - set(scores))
        extra = sorted(set(scores) - set(DIMENSIONS))
        raise ValueError(f"Expected exactly six dimensions; missing={missing}, extra={extra}")
    for name, item in scores.items():
        if not 0 <= item.score <= 5 or not 0 <= item.confidence <= 1:
            raise ValueError(f"{name}: score must be 0..5 and confidence 0..1")
    config = load_config()
    thresholds = config["thresholds"]
    t_go = float(t_go if t_go is not None else thresholds["T_go"])
    t_no = float(t_no if t_no is not None else thresholds["T_no"])
    floor = float(floor if floor is not None else thresholds["floor"])
    min_confidence = float(min_confidence if min_confidence is not None else thresholds["min_confidence"])
    chosen = dict(weights or config["weights"].get(goal, config["weights"].get("course_project", DEFAULTS["course_project"])))
    if set(chosen) != set(DIMENSIONS) or round(sum(chosen.values()), 6) != 100 or any(v < 0 for v in chosen.values()):
        raise ValueError("Weights must cover six dimensions, be nonnegative, and sum to 100")

    evidence_pass = source_count >= 3 and platforms >= 2 and all(scores[d].evidence_ids for d in DIMENSIONS)
    feasibility_pass = estimated_hours <= available_hours
    risk_pass = not legal_or_safety_blocker
    duplicate_pass = not duplicate or scores["differentiation"].score >= 3
    gates = Gates(evidence_pass, feasibility_pass, risk_pass, duplicate_pass, {
        "evidence": "at least 3 independent sources across 2+ platforms required",
        "feasibility": f"estimated {estimated_hours:g}h; available {available_hours:g}h",
        "risk": "legal or safety blocker present" if legal_or_safety_blocker else "no legal or safety blocker reported",
        "duplicate": (f"duplicate of {duplicate_name or 'an existing product'}; differentiation must be 3+" if duplicate else "no same-user duplicate reported"),
    })
    confidence = round(0.7 * sum(scores[d].confidence for d in DIMENSIONS) / 6 + 0.3 * min(1, source_count / 5), 3)
    total = _weighted_score(scores, chosen)
    weak = min(DIMENSIONS, key=lambda d: scores[d].score)
    if not evidence_pass or confidence < min_confidence:
        result = "INSUFFICIENT_EVIDENCE"
    elif not feasibility_pass or not risk_pass or not duplicate_pass:
        result = "NO-GO"
    else:
        result = _base_verdict(total, scores, t_go, t_no, floor)

    sensitivity_runs = []
    if result not in ("NO-GO", "INSUFFICIENT_EVIDENCE"):
        # Perturb one weight by +/-20%; redistribute proportionally across the others.
        for dim in DIMENSIONS:
            for sign in (-1, 1):
                changed = dict(chosen)
                delta = chosen[dim] * 0.2 * sign
                changed[dim] += delta
                others = [d for d in DIMENSIONS if d != dim]
                other_sum = sum(chosen[d] for d in others)
                for other in others:
                    changed[other] -= delta * chosen[other] / other_sum
                sensitivity_runs.append(_base_verdict(_weighted_score(scores, changed), scores, t_go, t_no, floor))
        least = min(DIMENSIONS, key=lambda d: scores[d].confidence)
        for sign in (-1, 1):
            changed_scores = {d: Score(s.score, s.confidence, s.evidence_ids, s.reason) for d, s in scores.items()}
            changed_scores[least].score = min(5, max(0, changed_scores[least].score + sign))
            sensitivity_runs.append(_base_verdict(_weighted_score(changed_scores, chosen), changed_scores, t_go, t_no, floor))
    flipped = sum(v != result for v in sensitivity_runs)
    stability = "BORDERLINE" if flipped else "STABLE"

    what_if = []
    gates_pass = evidence_pass and feasibility_pass and risk_pass and duplicate_pass
    if result in ("PIVOT", "NO-GO") and gates_pass and confidence >= min_confidence:
        # Find the smallest half-point score increase that crosses the GO threshold.
        for dim in sorted(DIMENSIONS, key=lambda d: scores[d].score):
            for proposed in [round(scores[dim].score + step * 0.5, 1) for step in range(1, 11) if scores[dim].score + step * 0.5 <= 5]:
                changed_scores = {d: Score(s.score, s.confidence, s.evidence_ids, s.reason) for d, s in scores.items()}
                changed_scores[dim].score = proposed
                new_total = _weighted_score(changed_scores, chosen)
                if _base_verdict(new_total, changed_scores, t_go, t_no, floor) == "GO":
                    what_if.append({"dimension": dim, "from_score": scores[dim].score, "to_score": proposed,
                                    "new_score": new_total, "new_verdict": "GO",
                                    "change": f"Improve {dim.replace('_', ' ')} from {scores[dim].score:g} to {proposed:g}"})
                    break
            if what_if:
                break
    return Verdict(result, stability, total, confidence, gates, chosen,
                   {"T_go": t_go, "T_no": t_no, "floor": floor, "min_confidence": min_confidence},
                   scores, weak, what_if, {"runs": len(sensitivity_runs), "flipped": flipped},
                   {"engine": engine_version or config.get("version", "m11@v1"),
                    "weights": config.get("weight_versions", {}).get(goal, f"{goal}@v1")})
