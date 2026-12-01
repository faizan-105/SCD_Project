from fastapi.testclient import TestClient
import src.main as gateway


def test_signup_profile_and_private_history(monkeypatch, tmp_path):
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
        "auth('register')", "saveProfile()", "discover()", "generateIdeas()",
        "validateIdea()", "compareRuns()", "loadOps()",
    ):
        assert action in page
