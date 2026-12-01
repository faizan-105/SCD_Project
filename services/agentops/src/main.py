"""M13 append-only run trace store with per-run cost and step limits."""
import json
import os
import re
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

TRACE_DIR = Path(os.getenv("TRACE_DIR", "/data/traces"))
MAX_RUN_COST = float(os.getenv("MAX_RUN_COST_USD", "0.05"))
MAX_RUN_STEPS = int(os.getenv("MAX_RUN_STEPS", "100"))
MAX_RUN_TOKENS = int(os.getenv("MAX_RUN_TOKENS", "20000"))
MAX_RUN_PAGES = int(os.getenv("MAX_RUN_PAGES", "50"))
_lock = threading.Lock()
app = FastAPI(title="M13 AgenticOps", version="1.0.0")


class TraceRecord(BaseModel):
    run_id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")
    step_id: int = Field(ge=0)
    parent_step: int | None = Field(default=None, ge=0)
    agent: str = Field(min_length=1, max_length=100)
    kind: str = Field(pattern=r"^(tool_call|llm_call|decision|event)$")
    tool: str | None = None
    input: str = Field(default="", max_length=10000)
    output: str = Field(default="", max_length=10000)
    tokens_in: int = Field(default=0, ge=0)
    tokens_out: int = Field(default=0, ge=0)
    cost_usd: float = Field(default=0, ge=0)
    pages_fetched: int = Field(default=0, ge=0)
    latency_ms: int = Field(default=0, ge=0)
    retries: int = Field(default=0, ge=0)
    model: str | None = None
    dimension: str | None = None
    score: float | None = Field(default=None, ge=0, le=5)
    confidence: float | None = Field(default=None, ge=0, le=1)
    fallback_used: bool = False
    cache_hit: bool = False
    error: str | None = None
    ts: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class ApprovalRecord(BaseModel):
    request_id: str = Field(pattern=r"^[A-Fa-f0-9]{32}$")
    decision: Literal["requested", "approved", "declined", "expired"]
    candidate_count: int = Field(ge=1, le=3)
    max_cost_usd: float = Field(ge=0, le=100)
    ts: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


def trace_path(run_id: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", run_id):
        raise HTTPException(status_code=422, detail="Invalid run ID")
    return TRACE_DIR / f"{run_id}.jsonl"


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
def ready():
    try:
        TRACE_DIR.mkdir(parents=True, exist_ok=True)
        return {"status": "ready"}
    except OSError as exc:
        raise HTTPException(status_code=503, detail="Trace storage unavailable") from exc


@app.post("/trace")
def write_trace(record: TraceRecord):
    path = trace_path(record.run_id)
    TRACE_DIR.mkdir(parents=True, exist_ok=True)
    with _lock:
        existing = []
        if path.exists():
            try:
                existing = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
            except (OSError, json.JSONDecodeError) as exc:
                raise HTTPException(status_code=500, detail="Existing trace is unreadable") from exc
        total_cost = sum(float(item.get("cost_usd", 0)) for item in existing)
        total_tokens = sum(int(item.get("tokens_in", 0)) + int(item.get("tokens_out", 0)) for item in existing)
        total_pages = sum(int(item.get("pages_fetched", 0)) for item in existing)
        if len(existing) >= MAX_RUN_STEPS:
            raise HTTPException(status_code=429, detail="Run step budget exhausted")
        if total_cost + record.cost_usd > MAX_RUN_COST:
            raise HTTPException(status_code=429, detail="Run cost budget exceeded")
        if total_tokens + record.tokens_in + record.tokens_out > MAX_RUN_TOKENS:
            raise HTTPException(status_code=429, detail="Run token budget exceeded")
        if total_pages + record.pages_fetched > MAX_RUN_PAGES:
            raise HTTPException(status_code=429, detail="Run page budget exceeded")
        with path.open("a", encoding="utf-8") as output:
            output.write(record.model_dump_json() + "\n")
    return {"accepted": True, "run_id": record.run_id, "step_id": record.step_id,
            "steps": len(existing) + 1, "cost_usd": round(total_cost + record.cost_usd, 6)}


@app.post("/approvals")
def record_approval(record: ApprovalRecord):
    """Record a user decision before a bounded multi-idea assessment starts."""
    path = TRACE_DIR / "approvals" / "decisions.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        with path.open("a", encoding="utf-8") as output:
            output.write(record.model_dump_json() + "\n")
    return {"accepted": True, "request_id": record.request_id, "decision": record.decision}


@app.get("/runs/{run_id}/trace")
def read_trace(run_id: str):
    path = trace_path(run_id)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Trace not found")
    try:
        records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=500, detail="Trace is unreadable") from exc
    return {"run_id": run_id, "count": len(records), "records": records}


@app.get("/runs/{run_id}/replay")
def replay(run_id: str):
    """Return recorded tool outputs in step order for deterministic workflow replay."""
    result = read_trace(run_id)
    recorded_tools = [{"step_id": row["step_id"], "tool": row.get("tool"),
                       "input": row.get("input"), "output": row.get("output"),
                       "error": row.get("error")}
                      for row in result["records"] if row["kind"] == "tool_call"]
    return {"run_id": run_id, "tool_results": recorded_tools}


@app.get("/metrics")
def metrics():
    TRACE_DIR.mkdir(parents=True, exist_ok=True)
    runs = 0
    steps = 0
    cost = 0.0
    errors = 0
    cache_hits = 0
    verdict_cache_hits = 0
    tool_calls = 0
    for path in TRACE_DIR.glob("*.jsonl"):
        runs += 1
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            steps += 1
            cost += float(row.get("cost_usd", 0))
            errors += bool(row.get("error"))
            if row.get("kind") == "tool_call":
                tool_calls += 1
                cache_hits += bool(row.get("cache_hit"))
            if row.get("tool") == "M11":
                verdict_cache_hits += bool(row.get("cache_hit"))
    approvals = {"requested": 0, "approved": 0, "declined": 0, "expired": 0}
    approval_path = TRACE_DIR / "approvals" / "decisions.jsonl"
    if approval_path.exists():
        for line in approval_path.read_text(encoding="utf-8").splitlines():
            if not line:
                continue
            try:
                decision = json.loads(line).get("decision")
            except json.JSONDecodeError:
                continue
            if decision in approvals:
                approvals[decision] += 1
    return {"runs_total": runs, "steps_total": steps, "cost_usd_total": round(cost, 6),
            "errors_total": errors, "cache_hit_ratio": round(cache_hits / tool_calls, 4) if tool_calls else 0.0,
            "retrieval_cache_hits": cache_hits, "verdict_cache_hits": verdict_cache_hits,
            "approvals": approvals}


@app.get("/drift")
def drift(days: int = 7, minimum_samples: int = 10):
    """Compare the latest scoring window with the preceding window; small samples abstain."""
    if not 1 <= days <= 90 or not 2 <= minimum_samples <= 1000:
        raise HTTPException(status_code=422, detail="days must be 1..90 and minimum_samples 2..1000")
    now = datetime.now(timezone.utc)
    current_start = now - timedelta(days=days)
    baseline_start = now - timedelta(days=2 * days)
    groups: dict[str, dict[str, list[float]]] = {}
    TRACE_DIR.mkdir(parents=True, exist_ok=True)
    for path in TRACE_DIR.glob("*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line:
                continue
            try:
                row = json.loads(line)
                if not row.get("dimension") or row.get("score") is None:
                    continue
                ts = datetime.fromisoformat(row["ts"].replace("Z", "+00:00"))
                score = float(row["score"])
                if not baseline_start <= ts < now:
                    continue
            except (KeyError, TypeError, ValueError, json.JSONDecodeError):
                continue
            window = "current" if ts >= current_start else "baseline"
            groups.setdefault(row["dimension"], {"current": [], "baseline": []})[window].append(score)
    dimensions = {}
    for dimension, windows in sorted(groups.items()):
        current, baseline = windows["current"], windows["baseline"]
        enough = len(current) >= minimum_samples and len(baseline) >= minimum_samples
        delta = (sum(current) / len(current) - sum(baseline) / len(baseline)) if enough else None
        dimensions[dimension] = {"current_count": len(current), "baseline_count": len(baseline),
                                 "current_mean": round(sum(current) / len(current), 4) if current else None,
                                 "baseline_mean": round(sum(baseline) / len(baseline), 4) if baseline else None,
                                 "mean_delta": round(delta, 4) if delta is not None else None,
                                 "status": ("drift" if abs(delta) >= 0.75 else "stable") if enough else "insufficient_data"}
    return {"window_days": days, "minimum_samples_per_window": minimum_samples,
            "drift_threshold_points": 0.75, "dimensions": dimensions,
            "limitations": ["Score-distribution shift is a monitoring signal, not proof of model degradation.",
                            "New and baseline windows require enough recorded scorer calls."]}
