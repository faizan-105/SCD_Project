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
