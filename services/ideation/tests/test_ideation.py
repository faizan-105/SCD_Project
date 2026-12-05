import json

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from src import main


def request_body(**overrides):
    body = {
        "focus": "study planning",
        "gaps": [{"gap": "Students need a weekly planning workflow", "signal": 8,
                   "evidence_ids": ["card-1#c0"]}],
        "skills": ["python"],
        "candidates": 2,
        "debate_rounds": 3,
    }
    body.update(overrides)
    return body


def test_debate_round_limit_is_at_most_three():
    with pytest.raises(ValidationError):
        main.GenerateRequest(**request_body(debate_rounds=4))


def test_model_idea_must_use_supplied_evidence_and_revision_target():
    req = main.GenerateRequest(**request_body())
    candidate = {
        "idea": "A weekly planner for course teams",
        "opportunity": "A weekly planning workflow",
        "evidence_ids": ["card-1#c0"],
        "skeptic_challenge": "Planning frequency alone does not prove retention.",
        "skeptic_evidence_ids": ["card-1#c0"],
        "defeats_idea": False,
        "next_test": "Interview five students.",
        "revises_idea": "Prior planner",
    }
    allowed = {"card-1#c0"}
    previous = [{"idea": "Prior planner"}]
    parsed = main.parse_model_ideas(json.dumps({"ideas": [candidate]}), allowed, req, previous)
    assert parsed[0]["revises_idea"] == "Prior planner"

    candidate["evidence_ids"] = ["unverified#c0"]
    with pytest.raises(ValueError, match="valid evidence citations"):
        main.parse_model_ideas(json.dumps({"ideas": [candidate]}), allowed, req, previous)


def test_generate_carries_survivors_through_three_critic_rounds(monkeypatch):
    rounds_seen = []

    async def retrieve(_ids):
        return [{"evidence_id": "card-1#c0", "card_id": "card-1", "quote": "weekly planning"}]

    async def propose(req, evidence, round_number, previous_ideas, defeated_ideas):
        rounds_seen.append((round_number, [item["idea"] for item in previous_ideas]))
        return [{
            "idea": f"Planner revision {round_number}",
            "opportunity": "A weekly planning workflow",
            "signal": 8,
            "skeptic_challenge": "Planning frequency alone does not prove retention.",
            "skeptic_evidence_ids": [],
            "next_test": "Interview five students.",
            "defeats_idea": False,
            "evidence_ids": ["card-1#c0"],
            "revises_idea": previous_ideas[0]["idea"] if previous_ideas else None,
        }]

    async def review(candidates, round_number):
        return ([{
            "idea": item["idea"],
            "skeptic": {"challenge": item["skeptic_challenge"], "review": f"reviewed round {round_number}"},
            "evidence_ids": item["evidence_ids"],
        } for item in candidates], [])

    monkeypatch.setattr(main, "retrieve_evidence", retrieve)
    monkeypatch.setattr(main, "model_ideas", propose)
    monkeypatch.setattr(main, "critic_filter", review)

    response = TestClient(main.app).post("/generate", json=request_body())

    assert response.status_code == 200
    result = response.json()
    assert result["debate_rounds"] == 3
    assert result["debate_status"] == "complete"
    assert result["ideas"][0]["idea"] == "Planner revision 3"
    assert rounds_seen == [
        (1, []),
        (2, ["Planner revision 1"]),
        (3, ["Planner revision 2"]),
    ]
