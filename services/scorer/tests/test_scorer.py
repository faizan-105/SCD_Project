import asyncio
import json

import pytest
from fastapi import HTTPException

from src import main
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


def test_wrapped_json_output_is_extracted_and_validated():
    raw = """Here is the score:
```json
{"score":4,"confidence":0.8,"evidence_ids":["card_a#c0"],"reason":"The source describes a recurring problem."}
```
Explanation: only one source was supplied.
"""
    result = parse_score(raw, {"card_a#c0"})
    assert result == (4.0, 0.8, ["card_a#c0"], "The source describes a recurring problem.", False)


def test_missing_citations_cause_abstention():
    raw = json.dumps({"score": None, "confidence": 0, "evidence_ids": [], "reason": "No support."})
    assert parse_score(raw, set())[-1] is True


def test_evidence_quote_accepts_knowledge_card_summary_limit():
    evidence = main.Evidence(evidence_id="card-1#c0", card_id="card-1",
                             quote="x" * 1000, source="github",
                             url="https://github.com/example/study")
    assert len(evidence.quote) == 1000


def test_local_only_mode_never_calls_hosted_fallback(monkeypatch):
    monkeypatch.setattr(main, "HOSTED_FALLBACK_ENABLED", False)
    monkeypatch.setattr(main, "OLLAMA_MODEL", "llama3.2:3b")

    async def local_failure(_messages):
        raise RuntimeError("Ollama unavailable")

    async def hosted_must_not_run(_messages):
        pytest.fail("hosted fallback must remain disabled")

    monkeypatch.setattr(main, "local_completion", local_failure)
    monkeypatch.setattr(main, "hosted_completion", hosted_must_not_run)
    request = main.ScoreRequest(
        dimension="demand_pain",
        idea="A study planner for students",
        evidence=[main.Evidence(evidence_id="card-1#c0", card_id="card-1",
                                quote="Students report repeated planning problems.",
                                source="github", url="https://github.com/example/study")],
    )

    with pytest.raises(HTTPException) as error:
        asyncio.run(main.score(request))
    assert error.value.status_code == 503
    assert "hosted fallback is disabled" in error.value.detail


def test_local_scoring_respects_concurrency_limit(monkeypatch):
    monkeypatch.setattr(main, "HOSTED_FALLBACK_ENABLED", False)
    active = 0
    peak_active = 0

    async def fake_local_completion(_messages):
        nonlocal active, peak_active
        active += 1
        peak_active = max(peak_active, active)
        await asyncio.sleep(0.01)
        active -= 1
        return (json.dumps({"score": 4, "confidence": 0.8,
                            "evidence_ids": ["card-1#c0"], "reason": "Limited sample."}), {})

    monkeypatch.setattr(main, "local_completion", fake_local_completion)
    request = main.ScoreRequest(
        dimension="demand_pain", idea="A study planner for students",
        evidence=[main.Evidence(evidence_id="card-1#c0", card_id="card-1",
                                quote="Students report repeated planning problems.",
                                source="github", url="https://github.com/example/study")],
    )

    async def run_parallel_requests():
        monkeypatch.setattr(main, "_LOCAL_SCORING_SEMAPHORE", asyncio.Semaphore(2))
        return await asyncio.gather(*(main.score(request) for _ in range(4)))

    responses = asyncio.run(run_parallel_requests())
    assert len(responses) == 4
    assert peak_active == 2
