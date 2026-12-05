import asyncio
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
import src.main as gateway


def test_signup_profile_and_private_history(monkeypatch, tmp_path):
    monkeypatch.setattr(gateway, "DATABASE_URL", "")
    monkeypatch.setattr(gateway, "DB_PATH", str(tmp_path / "gateway.sqlite3"))
    gateway.initialize()
    client = TestClient(gateway.app)
    credentials = {"email": "student@example.edu", "password": "correct horse battery"}
    token = client.post("/auth/register", json=credentials).json()["access_token"]
    headers = {"Authorization": "Bearer " + token}
    profile = {"skills": ["python"], "hours_per_week": 10, "weeks_available": 12,
               "team_size": 1, "compute": "laptop", "goal": "course_project", "interests": ["education"]}
    assert client.put("/profile", json=profile, headers=headers).status_code == 200
    assert client.get("/profile", headers=headers).json()["goal"] == "course_project"
    assert client.get("/ideas", headers=headers).json() == []
    assert client.get("/ideas").status_code == 401


def test_gateway_service_layers_persist_owned_version_history(monkeypatch, tmp_path):
    monkeypatch.setattr(gateway, "DATABASE_URL", "")
    monkeypatch.setattr(gateway, "DB_PATH", str(tmp_path / "gateway-layers.sqlite3"))
    gateway.initialize()

    email = "layered@example.edu"
    password = "a sufficiently long password"
    gateway.services.register_user(email, password)
    gateway.services.authenticate_user(email, password)
    with pytest.raises(HTTPException) as duplicate:
        gateway.services.register_user(email, password)
    assert duplicate.value.status_code == 409

    profile = gateway.Profile.model_validate({
        "skills": ["python"], "hours_per_week": 10, "weeks_available": 12,
        "team_size": 1, "compute": "laptop", "goal": "course_project",
        "interests": ["education"],
    })
    gateway.services.update_profile(email, profile)
    assert gateway.services.get_profile(email).goal == "course_project"

    first = {"run_id": "run-root", "verdict": {"decision": "PIVOT"}}
    second = {"run_id": "run-child", "verdict": {"decision": "GO"}}
    gateway.services.save_run(email, profile, first, "Study planner")
    gateway.services.save_run(email, profile, second, "Study planner for tutors", "run-root")
    gateway.services.update_run_result(email, "run-root", {**first, "challenge_review": {"results": []}})
    assert gateway.services.owned_run(email, "run-root")[1]["challenge_review"] == {"results": []}

    history = gateway.services.list_runs(email)
    assert {row["id"] for row in history} == {"run-root", "run-child"}
    versions = gateway.services.versions(email, "run-child")
    assert [(row["id"], row["version"]) for row in versions] == [
        ("run-root", 1), ("run-child", 2),
    ]
    with pytest.raises(HTTPException) as private_run:
        gateway.services.owned_run("other@example.edu", "run-root")
    assert private_run.value.status_code == 404


def test_ui_route_serves_core_project_components_and_actions():
    response = TestClient(gateway.app).get("/")
    assert response.status_code == 200
    page = response.text

    for component_id in (
        "email", "password", "skills", "hours", "goal", "discoverQuery",
        "generateFocus", "idea", "verdict", "history", "compareResult", "opsMetrics",
    ):
        assert f'id="{component_id}"' in page

    for action in (
        "auth('register')", "saveProfile()", "discover()", "generateIdeas()", "id=\"runTrace\"",
        "validateIdea()", "compareRuns()", "loadOps()",
    ):
        assert action in page


def test_local_only_mode_has_no_hosted_budget(monkeypatch):
    monkeypatch.setattr(gateway, "HOSTED_FALLBACK_ENABLED", False)
    assert gateway.estimated_hosted_fallback_cost(3) == 0

    monkeypatch.setattr(gateway, "HOSTED_FALLBACK_ENABLED", True)
    assert gateway.estimated_hosted_fallback_cost(3) == 0.15


def test_discovered_candidates_are_assessed_with_bounded_concurrency(monkeypatch):
    monkeypatch.setattr(gateway, "DISCOVERY_CANDIDATE_CONCURRENCY", 1)
    active = 0
    peak_active = 0

    async def fake_workflow(idea, _profile, _hours, **_kwargs):
        nonlocal active, peak_active
        active += 1
        peak_active = max(peak_active, active)
        await asyncio.sleep(0.01)
        active -= 1
        return {"run_id": f"run_{len(idea):012d}",
                "verdict": {"verdict": "PIVOT", "score": 50}}

    monkeypatch.setattr(gateway, "workflow", fake_workflow)
    monkeypatch.setattr(gateway, "save_run", lambda _email, _profile, result, _idea: result)
    profile = gateway.Profile(hours_per_week=10, weeks_available=12, team_size=1,
                              compute="laptop", goal="course_project")
    cards = [{"name": f"Education idea {i}", "quote": "Students need help.",
              "card_id": f"card-{i}", "evidence_id": f"card-{i}#c0"} for i in range(3)]

    result = asyncio.run(gateway.assess_discovered_cards("student@example.edu", profile, cards, "education"))
    assert len(result["results"]) == 3
    assert result["failed"] == 0
    assert peak_active == 1


def test_discover_reports_matched_cards_when_assessments_fail(monkeypatch):
    async def failed_workflow(*_args, **_kwargs):
        raise HTTPException(status_code=502, detail="orchestrator unavailable")

    monkeypatch.setattr(gateway, "workflow", failed_workflow)
    profile = gateway.Profile(hours_per_week=10, weeks_available=12, team_size=1,
                              compute="laptop", goal="course_project")
    cards = [{"name": "Education idea", "quote": "Students need help.",
              "card_id": f"card-{i}", "evidence_id": f"card-{i}#c0"} for i in range(2)]

    result = asyncio.run(gateway.assess_discovered_cards("student@example.edu", profile, cards, "education"))
    assert result["matched"] == 2
    assert result["results"] == []
    assert result["failed"] == 2
    assert result["failed_assessments"][0]["error"] == "HTTP 502: orchestrator unavailable"
