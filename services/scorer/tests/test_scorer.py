import json

import pytest

from src.main import DIMENSIONS, parse_score, rubric_for


def test_each_rubric_has_six_anchors():
    for dimension in DIMENSIONS:
        rubric = rubric_for(dimension)
        assert set(rubric["anchors"]) == set(range(6))


def test_valid_output_must_cite_supplied_evidence():
    raw = json.dumps({"score": 3.5, "confidence": 0.7, "evidence_ids": ["card_a#c0"], "reason": "Recurring pain is described."})
    result = parse_score(raw, {"card_a#c0"})
    assert result[0] == 3.5
    assert result[2] == ["card_a#c0"]
    with pytest.raises(ValueError):
        parse_score(raw, {"card_b#c0"})


def test_missing_citations_cause_abstention():
    raw = json.dumps({"score": None, "confidence": 0, "evidence_ids": [], "reason": "No support."})
    assert parse_score(raw, set())[-1] is True
