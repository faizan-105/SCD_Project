from fastapi.testclient import TestClient

import src.main as agentops


def test_trace_storage_budget_and_replay(monkeypatch, tmp_path):
    monkeypatch.setattr(agentops, "TRACE_DIR", tmp_path)
    monkeypatch.setattr(agentops, "MAX_RUN_COST", 0.1)
    monkeypatch.setattr(agentops, "MAX_RUN_STEPS", 2)
    client = TestClient(agentops.app)
    record = {"run_id": "run_1", "step_id": 1, "agent": "scout", "kind": "tool_call",
              "tool": "fetch", "input": "safe request", "output": "recorded response", "cost_usd": 0.03}
    assert client.post("/trace", json=record).status_code == 200
    replay_result = client.get("/runs/run_1/replay").json()
    assert replay_result["tool_results"][0]["output"] == "recorded response"
    assert client.post("/trace", json={**record, "step_id": 2, "cost_usd": 0.08}).status_code == 429
    assert client.post("/trace", json={**record, "step_id": 2, "cost_usd": 0.03}).status_code == 200
    assert client.post("/trace", json={**record, "step_id": 3, "cost_usd": 0}).status_code == 429
