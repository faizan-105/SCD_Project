"""M3 Validate workflow: retrieve evidence, score in parallel, call M11, trace every step."""
import asyncio
import os
import time
import uuid
from dataclasses import asdict, dataclass

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

DIMENSIONS = ("demand_pain", "competition", "differentiation", "feasibility", "risk", "learning")
AGENT_FOR_DIMENSION = {"demand_pain": "market_insights", "competition": "market_insights",
                       "differentiation": "product_strategy", "learning": "product_strategy",
                       "feasibility": "delivery", "risk": "risk"}


@dataclass
class Score:
    score: float
    confidence: float
    evidence_ids: list[str]
    reason: str

KNOWLEDGE_URL = os.getenv("KNOWLEDGE_URL", "http://knowledge:8000").rstrip("/")
SCORER_URL = os.getenv("SCORER_URL", "http://scorer:8000").rstrip("/")
VERDICT_URL = os.getenv("VERDICT_URL", "http://verdict:8000").rstrip("/")
AGENTOPS_URL = os.getenv("AGENTOPS_URL", "http://agentops:8000").rstrip("/")
RUBRIC_SET_VERSION = os.getenv("RUBRIC_SET_VERSION", "rubrics-v3")
SCORER_REQUEST_TIMEOUT_SECONDS = float(os.getenv("SCORER_REQUEST_TIMEOUT_SECONDS", "180"))
app = FastAPI(title="M3 Workflow Orchestrator", version="1.0.0")


class ValidateRequest(BaseModel):
    run_id: str | None = Field(default=None, pattern=r"^run_[a-f0-9]{12}$")
    idea: str = Field(min_length=5, max_length=5000)
    retrieval_query: str | None = Field(default=None, min_length=2, max_length=300)
    goal: str = "course_project"
    available_hours: float = Field(gt=0)
    estimated_hours: float = Field(ge=0)
    legal_or_safety_blocker: bool = False
    duplicate: bool = False
    duplicate_name: str | None = None
    accepted_objections: dict[str, int] = Field(default_factory=dict)
    profile: dict = Field(default_factory=dict)


async def trace(client: httpx.AsyncClient, run_id: str, step_id: int, agent: str,
                kind: str, tool: str, input_data: str, output_data: str,
                latency_ms: int = 0, error: str | None = None, tokens_in: int = 0,
                tokens_out: int = 0, cost_usd: float = 0, dimension: str | None = None,
                score: float | None = None, confidence: float | None = None, cache_hit: bool = False,
                model: str | None = None, fallback_used: bool = False, retries: int = 0):
    record = {"run_id": run_id, "step_id": step_id, "agent": agent, "kind": kind,
              "tool": tool, "input": input_data[:4000], "output": output_data[:4000],
              "latency_ms": latency_ms, "error": error, "cost_usd": cost_usd,
              "tokens_in": tokens_in, "tokens_out": tokens_out, "dimension": dimension,
              "score": score, "confidence": confidence, "model": model,
              "fallback_used": fallback_used, "cache_hit": cache_hit, "retries": retries}
    response = await client.post(f"{AGENTOPS_URL}/trace", json=record, timeout=10)
    if response.status_code == 429:
        raise HTTPException(status_code=429, detail="Run budget reached; approval or a larger budget is required")
    response.raise_for_status()


async def safe_request(client: httpx.AsyncClient, method: str, url: str, **kwargs) -> tuple[httpx.Response, int]:
    """Retry idempotent reads and deterministic M11 calls once on transient failure."""
    transient_statuses = {502, 503, 504}
    retryable_errors = (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout, httpx.WriteTimeout)
    for attempt in range(2):
        try:
            response = await client.request(method, url, **kwargs)
        except retryable_errors:
            if attempt == 1:
                raise
        else:
            if response.status_code not in transient_statuses or attempt == 1:
                return response, attempt
        await asyncio.sleep(0.25 * (attempt + 1))
    raise RuntimeError("Safe request retry loop exited unexpectedly")


async def score_dimension(client: httpx.AsyncClient, run_id: str, step_id: int,
                          dimension: str, idea: str, evidence: list[dict], profile: dict) -> Score:
    start = time.perf_counter()
    agent = AGENT_FOR_DIMENSION[dimension]
    await trace(client, run_id, step_id, f"{agent}_agent", "event", "scorer.score",
                dimension, "started", dimension=dimension)
    payload = {"dimension": dimension, "agent_role": agent, "idea": idea,
               "evidence": evidence, "profile": profile}
    # Local Ollama requests are bounded by M10; allow queued parallel dimensions time to finish.
    response = await client.post(f"{SCORER_URL}/score", json=payload,
                                 timeout=SCORER_REQUEST_TIMEOUT_SECONDS)
    response.raise_for_status()
    scored = response.json()
    await trace(client, run_id, step_id, f"{agent}_agent", "llm_call", "score",
                dimension, str(scored), round((time.perf_counter() - start) * 1000),
                tokens_in=scored.get("tokens_in", 0), tokens_out=scored.get("tokens_out", 0),
                cost_usd=scored.get("cost_usd", 0), dimension=dimension,
                score=scored.get("score"), confidence=scored.get("confidence"),
                model=scored.get("model"), fallback_used=scored.get("fallback_used", False))
    if scored.get("abstained") or scored.get("score") is None:
        return Score(0, 0, [], scored.get("reason", "Scorer abstained: no evidence"))
    return Score(scored["score"], scored["confidence"], scored["evidence_ids"], scored["reason"])


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
async def ready():
    async with httpx.AsyncClient(timeout=2) as client:
        for url in (KNOWLEDGE_URL, SCORER_URL, VERDICT_URL, AGENTOPS_URL):
            try:
                response = await client.get(f"{url}/ready")
                response.raise_for_status()
            except httpx.HTTPError as exc:
                raise HTTPException(status_code=503, detail=f"Dependency is not ready: {url}") from exc
    return {"status": "ready"}


@app.post("/validate")
async def validate(req: ValidateRequest):
    run_id = req.run_id or f"run_{uuid.uuid4().hex[:12]}"
    async with httpx.AsyncClient(timeout=30) as client:
        start = time.perf_counter()
        query = (req.retrieval_query or req.idea)[:300]
        await trace(client, run_id, 1, "knowledge_retriever", "event", "knowledge.search",
                    query, "started")
        evidence_response, evidence_retries = await safe_request(
            client, "GET", f"{KNOWLEDGE_URL}/search", params={"q": query, "limit": 8})
        evidence_response.raise_for_status()
        retrieval_result = evidence_response.json()
        evidence = retrieval_result.get("results", [])
        await trace(client, run_id, 1, "orchestrator", "tool_call", "knowledge.search", query,
                    str(retrieval_result), round((time.perf_counter() - start) * 1000),
                    retries=evidence_retries, cache_hit=bool(retrieval_result.get("cache_hit")))

        source_count = len({row["card_id"] for row in evidence})
        platform_count = len({row["source"] for row in evidence})
        scoring_profile = {**req.profile, "available_hours": req.available_hours,
                           "estimated_hours": req.estimated_hours, "goal": req.goal}
        scores = {}
        if source_count < 3 or platform_count < 2:
            reason = (f"Insufficient independent evidence ({source_count} sources across "
                      f"{platform_count} platforms); rubric scoring skipped.")
            for index, dimension in enumerate(DIMENSIONS):
                scores[dimension] = Score(0, 0, [], reason)
                await trace(client, run_id, index + 2, f"{AGENT_FOR_DIMENSION[dimension]}_agent",
                            "event", "score", dimension, "skipped: evidence gate failed")
        else:
            tasks = [score_dimension(client, run_id, i + 2, dimension, req.idea, evidence, scoring_profile)
                     for i, dimension in enumerate(DIMENSIONS)]
            outputs = await asyncio.gather(*tasks, return_exceptions=True)
            for dimension, output in zip(DIMENSIONS, outputs, strict=True):
                if isinstance(output, Exception):
                    reason = f"Scorer failed or abstained: {type(output).__name__}"
                    if isinstance(output, httpx.HTTPStatusError):
                        detail = output.response.text[:300].replace("\n", " ")
                        reason = f"Scorer returned HTTP {output.response.status_code}: {detail}"
                    scores[dimension] = Score(0, 0, [], reason)
                    await trace(client, run_id, DIMENSIONS.index(dimension) + 2, f"{AGENT_FOR_DIMENSION[dimension]}_agent",
                                "event", "score", dimension, "abstained", error=type(output).__name__)
                else:
                    scores[dimension] = output
        verdict_payload = {"goal": req.goal, "scores": {d: asdict(value) for d, value in scores.items()},
                           "source_count": source_count, "platforms": platform_count,
                           "estimated_hours": req.estimated_hours, "available_hours": req.available_hours,
                           "profile": req.profile, "rubric_version": RUBRIC_SET_VERSION,
                           "legal_or_safety_blocker": req.legal_or_safety_blocker,
                           "duplicate": req.duplicate, "duplicate_name": req.duplicate_name,
                           "accepted_objections": req.accepted_objections}
        await trace(client, run_id, 8, "verdict_engine", "event", "M11",
                    req.idea, "started")
        verdict_response, verdict_retries = await safe_request(
            client, "POST", f"{VERDICT_URL}/verdict", json=verdict_payload, timeout=10)
        verdict_response.raise_for_status()
        result = verdict_response.json()
        await trace(client, run_id, 8, "verdict_engine", "decision", "M11", req.idea,
                    str(result), round((time.perf_counter() - start) * 1000), retries=verdict_retries,
                    cache_hit=bool(result.get("cache_hit")))
    return {"run_id": run_id, "idea": req.idea, "evidence": evidence, "verdict": result}
