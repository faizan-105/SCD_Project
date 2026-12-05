from fastapi.testclient import TestClient

from src import main
from src.main import app


def test_product_hunt_mutations_are_rejected_before_fetch():
    client = TestClient(app)
    response = client.post("/fetch", json={
        "url": "https://api.producthunt.com/v2/api/graphql",
        "method": "POST", "body": {"query": "mutation { userFollow(input: {}) { errors } }"}})
    assert response.status_code == 403


def test_non_get_hn_request_is_denied():
    client = TestClient(app)
    response = client.post("/fetch", json={
        "url": "https://hacker-news.firebaseio.com/v0/topstories.json", "method": "POST", "body": {}})
    assert response.status_code == 403


def test_hosted_fallback_is_blocked_when_disabled(monkeypatch):
    monkeypatch.setattr(main, "HOSTED_FALLBACK_ENABLED", False)
    monkeypatch.setenv("HOSTED_MODEL_API_KEY", "test-only-not-a-real-key")
    response = TestClient(app).post("/fetch", json={
        "url": "https://api.openai.com/v1/chat/completions",
        "method": "POST",
        "body": {"model": "gpt-4o-mini", "messages": [{"role": "user", "content": "test"}],
                 "max_tokens": 10},
    })
    assert response.status_code == 403
    assert "missing credentials" in response.json()["detail"]
