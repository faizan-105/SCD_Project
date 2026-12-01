import pytest

from src.engine import DIMENSIONS, Score, apply_challenges, evaluate


def score_set(overrides=None):
    values = {dimension: Score(4, 0.8, [f"e-{dimension}"]) for dimension in DIMENSIONS}
    values.update(overrides or {})
    return values


def evaluate_with(**kwargs):
    args = dict(scores=score_set(), goal="portfolio", source_count=5, platforms=3,
                estimated_hours=50, available_hours=100)
    args.update(kwargs)
    return evaluate(**args)


def test_evidence_gate_abstains():
    assert evaluate_with(source_count=2).verdict == "INSUFFICIENT_EVIDENCE"


def test_feasibility_gate_is_no_go():
    verdict = evaluate_with(estimated_hours=120)
    assert verdict.verdict == "NO-GO"
    assert "120h" in verdict.gates.details["feasibility"]


def test_risk_gate_is_no_go():
    assert evaluate_with(legal_or_safety_blocker=True).verdict == "NO-GO"


def test_duplicate_requires_differentiation_three():
    low_diff = score_set({"differentiation": Score(2.5, 0.8, ["e-d"])})
    assert evaluate_with(duplicate=True, scores=low_diff).verdict == "NO-GO"
    differentiated = score_set({"differentiation": Score(3, 0.8, ["e-d"])})
    assert evaluate_with(duplicate=True, scores=differentiated).verdict != "NO-GO"


def test_low_confidence_abstains():
    scores = score_set({d: Score(4, 0.2, [f"e-{d}"]) for d in DIMENSIONS})
    assert evaluate_with(scores=scores).verdict == "INSUFFICIENT_EVIDENCE"


def test_exact_six_dimensions_required():
    with pytest.raises(ValueError):
        evaluate_with(scores={"demand_pain": Score(4, 0.8, ["e"])})


def test_scores_and_weights_validated():
    with pytest.raises(ValueError):
        evaluate_with(scores=score_set({"risk": Score(6, 0.8, ["e"])}))
    with pytest.raises(ValueError):
        evaluate_with(weights={d: 10 for d in DIMENSIONS})


def test_accepted_challenges_lower_score_and_confidence_with_cap():
    original = score_set()
    adjusted = apply_challenges(original, {"demand_pain": 4})
    assert adjusted["demand_pain"].score == 3
    assert adjusted["demand_pain"].confidence == pytest.approx(0.4)
    assert original["demand_pain"].score == 4


def test_unsupported_or_unknown_challenges_are_not_applied():
    scores = score_set()
    assert apply_challenges(scores, {})["risk"].score == 4
    with pytest.raises(ValueError):
        apply_challenges(scores, {"unknown": 1})
