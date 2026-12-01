from fastapi.testclient import TestClient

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
