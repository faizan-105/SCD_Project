from fastapi.testclient import TestClient

import src.main as kb


def test_card_dedup_and_citation(monkeypatch, tmp_path):
    monkeypatch.setattr(kb, "DB_PATH", str(tmp_path / "kb.sqlite3"))
    kb.initialize()
    client = TestClient(kb.app)
    card = {"id": "test-1", "name": "Study Buddy", "summary": "Students need better study planning", "problem": "Planning is hard", "customer": "Students", "niche": "education", "source": "hackernews", "url": "https://news.ycombinator.com/item?id=1", "text": "Planning study sessions"}
    assert client.post("/cards", json=card).json()["status"] == "added"
    assert client.post("/cards", json=card).json()["status"] == "duplicate"
    result = client.get("/search", params={"q": "study planning"}).json()
    assert result["count"] == 1
    assert result["results"][0]["evidence_id"] == "test-1#c0"
