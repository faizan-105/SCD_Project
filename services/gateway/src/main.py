"""M1 gateway with basic auth, student profiles, discovery, validation and history."""
import base64
import asyncio
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path

import httpx
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from src import database, repositories, services
from src.models import Profile

DB_PATH = os.getenv("GATEWAY_DB", "/data/gateway.sqlite3")
DATABASE_URL = os.getenv("DATABASE_URL", "")
database.configure(DB_PATH, DATABASE_URL)
AUTH_SECRET = os.getenv("AUTH_SECRET") or secrets.token_hex(32)
ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://orchestrator:8000").rstrip("/")
KNOWLEDGE_URL = os.getenv("KNOWLEDGE_URL", "http://knowledge:8000").rstrip("/")
CRITIC_URL = os.getenv("CRITIC_URL", "http://critic:8000").rstrip("/")
AGENTOPS_URL = os.getenv("AGENTOPS_URL", "http://agentops:8000").rstrip("/")
ANALYST_URL = os.getenv("ANALYST_URL", "http://analyst:8000").rstrip("/")
IDEATION_URL = os.getenv("IDEATION_URL", "http://ideation:8000").rstrip("/")
MAX_RUN_COST_USD = float(os.getenv("MAX_RUN_COST_USD", "0.05"))
APPROVAL_COST_THRESHOLD_USD = float(os.getenv("APPROVAL_COST_THRESHOLD_USD", "0.025"))
HOSTED_FALLBACK_ENABLED = os.getenv("HOSTED_FALLBACK_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
DISCOVERY_CANDIDATE_CONCURRENCY = max(1, int(os.getenv("DISCOVERY_CANDIDATE_CONCURRENCY", "1")))
APPROVAL_TTL_SECONDS = 15 * 60
TOKEN_TTL = 8 * 60 * 60
_attempts: dict[str, deque[float]] = defaultdict(deque)
app = FastAPI(title="M1 Idea Generator Gateway", version="1.0.0")


def initialize():
    database.configure(DB_PATH, DATABASE_URL)
    database.initialize()


@app.on_event("startup")
def startup():
    initialize()


class Credentials(BaseModel):
    email: str = Field(pattern=r"^[^@\s]{1,100}@[^@\s]{1,190}\.[^@\s]{2,30}$", max_length=254)
    password: str = Field(min_length=12, max_length=128)


class ValidateBody(BaseModel):
    idea: str = Field(min_length=5, max_length=5000)
    estimated_hours: float = Field(ge=0)
    duplicate: bool = False
    duplicate_name: str | None = None
    legal_or_safety_blocker: bool = False


class Claim(BaseModel):
    dimension: str = Field(min_length=2, max_length=50)
    claim: str = Field(min_length=5, max_length=1500)
    evidence_ids: list[str] = Field(max_length=10)


class ChallengeBody(BaseModel):
    claims: list[Claim] = Field(max_length=20)


class WhatIfBody(BaseModel):
    change: str = Field(min_length=5, max_length=1000)
    estimated_hours: float = Field(ge=0)


class GenerateBody(BaseModel):
    focus: str = Field(min_length=2, max_length=200)
    candidates: int = Field(default=3, ge=1, le=5)


class DiscoverDecision(BaseModel):
    approved: bool


def hash_password(password: str, salt: bytes | None = None) -> str:
    return services.hash_password(password, salt)


def verify_password(password: str, encoded: str) -> bool:
    return services.verify_password(password, encoded)


def make_token(email: str) -> str:
    payload = json.dumps({"sub": email, "exp": int(time.time()) + TOKEN_TTL}, separators=(",", ":")).encode()
    body = base64.urlsafe_b64encode(payload).decode().rstrip("=")
    signature = hmac.new(AUTH_SECRET.encode(), body.encode(), hashlib.sha256).digest()
    return body + "." + base64.urlsafe_b64encode(signature).decode().rstrip("=")


def current_user(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Bearer token required")
    try:
        body, signature = authorization[7:].split(".", 1)
        expected = hmac.new(AUTH_SECRET.encode(), body.encode(), hashlib.sha256).digest()
        supplied = base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4))
        if not hmac.compare_digest(expected, supplied):
            raise ValueError("bad signature")
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        if payload["exp"] < int(time.time()):
            raise ValueError("expired")
        return payload["sub"]
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from exc


def auth_rate_limit(request: Request):
    now = time.monotonic()
    key = request.client.host if request.client else "unknown"
    attempts = _attempts[key]
    while attempts and now - attempts[0] > 60:
        attempts.popleft()
    if len(attempts) >= 10:
        raise HTTPException(status_code=429, detail="Authentication rate limit reached")
    attempts.append(now)


def get_profile(email: str) -> Profile:
    return services.get_profile(email)


def owned_run(email: str, run_id: str):
    return services.owned_run(email, run_id)


def save_run(email: str, profile: Profile, result: dict, idea: str, parent_id: str | None = None):
    return services.save_run(email, profile, result, idea, parent_id)


async def workflow(idea: str, profile: Profile, estimated_hours: float, **kwargs):
    async with httpx.AsyncClient(timeout=180) as client:
        guard = await client.post(f"{CRITIC_URL}/input", json={"text": idea}, timeout=10)
        guard.raise_for_status()
        if not guard.json().get("accepted"):
            raise HTTPException(status_code=422, detail="Idea text was rejected by the input guardrail")
        payload = {"idea": idea, "goal": profile.goal, "available_hours": profile.available_hours,
                   "estimated_hours": estimated_hours, "profile": profile.model_dump(), **kwargs}
        response = await client.post(f"{ORCHESTRATOR_URL}/validate", json=payload)
        response.raise_for_status()
        return response.json()


@app.post("/validate/events")
async def validate_events(body: ValidateBody, request: Request, email: str = Depends(current_user)):
    profile = get_profile(email)
    run_id = f"run_{secrets.token_hex(6)}"

    async def event_stream():
        task = asyncio.create_task(workflow(body.idea, profile, body.estimated_hours, run_id=run_id,
                                            duplicate=body.duplicate, duplicate_name=body.duplicate_name,
                                            legal_or_safety_blocker=body.legal_or_safety_blocker))
        cursor = 0
        latest_cost = 0.0

        def event(name: str, payload: dict) -> str:
            return f"event: {name}\ndata: {json.dumps(payload, ensure_ascii=True)}\n\n"

        try:
            yield event("started", {"run_id": run_id, "agent": "orchestrator"})
            async with httpx.AsyncClient(timeout=3) as client:
                while not task.done():
                    if await request.is_disconnected():
                        task.cancel()
                        return
                    try:
                        response = await client.get(f"{AGENTOPS_URL}/runs/{run_id}/trace")
                        if response.status_code == 200:
                            records = response.json().get("records", [])
                            for record in records[cursor:]:
                                latest_cost += float(record.get("cost_usd", 0))
                                yield event("progress", {"record": record, "run_cost_usd": round(latest_cost, 6)})
                            cursor = len(records)
                    except (httpx.HTTPError, ValueError, TypeError):
                        pass
                    await asyncio.sleep(0.5)

                result = task.result()
                result["estimated_hours"] = body.estimated_hours
                saved = save_run(email, profile, result, body.idea)
                try:
                    response = await client.get(f"{AGENTOPS_URL}/runs/{run_id}/trace")
                    if response.status_code == 200:
                        for record in response.json().get("records", [])[cursor:]:
                            latest_cost += float(record.get("cost_usd", 0))
                            yield event("progress", {"record": record, "run_cost_usd": round(latest_cost, 6)})
                except (httpx.HTTPError, ValueError, TypeError):
                    pass
                yield event("completed", saved)
        except HTTPException as exc:
            yield event("failed", {"run_id": run_id, "detail": exc.detail})
        except httpx.HTTPStatusError as exc:
            yield event("failed", {"run_id": run_id, "detail": f"Workflow service returned HTTP {exc.response.status_code}"})
        except Exception:
            yield event("failed", {"run_id": run_id, "detail": "Validation could not be completed; inspect the run trace."})
        finally:
            if not task.done():
                task.cancel()

    return StreamingResponse(event_stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


async def search_cards(query: str, limit: int) -> list[dict]:
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(f"{KNOWLEDGE_URL}/search", params={"q": query, "limit": limit})
        response.raise_for_status()
        return response.json().get("results", [])


def estimated_hosted_fallback_cost(candidate_count: int) -> float:
    if not HOSTED_FALLBACK_ENABLED:
        return 0.0
    return round(candidate_count * MAX_RUN_COST_USD, 6)


async def assess_discovered_cards(email: str, profile: Profile, cards: list[dict], query: str) -> dict:
    async def assess(card: dict):
        idea = f"{card['name']}: {card['quote']}"
        result = await workflow(idea, profile, 30)
        result["estimated_hours"] = 30
        return {"source": card, **save_run(email, profile, result, idea)}

    semaphore = asyncio.Semaphore(DISCOVERY_CANDIDATE_CONCURRENCY)

    async def bounded_assess(card: dict):
        async with semaphore:
            return await assess(card)

    results = await asyncio.gather(*(bounded_assess(card) for card in cards), return_exceptions=True)
    found = [result for result in results if isinstance(result, dict)]
    failures = []
    for card, result in zip(cards, results, strict=True):
        if not isinstance(result, Exception):
            continue
        if isinstance(result, httpx.HTTPStatusError):
            detail = f"HTTP {result.response.status_code}: {result.response.text[:300]}"
        elif isinstance(result, HTTPException):
            detail = f"HTTP {result.status_code}: {result.detail}"
        else:
            detail = f"{type(result).__name__}: {str(result)[:200]}"
        failures.append({"name": card.get("name", "Candidate"), "error": detail})
    found.sort(key=lambda row: (row["verdict"]["verdict"] == "GO", row["verdict"]["score"]), reverse=True)
    return {"query": query, "matched": len(cards), "results": found,
            "failed": len(failures), "failed_assessments": failures}


async def record_budget_decision(request_id: str, decision: str, candidate_count: int, max_cost_usd: float):
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(f"{AGENTOPS_URL}/approvals", json={
                "request_id": request_id, "decision": decision,
                "candidate_count": candidate_count, "max_cost_usd": max_cost_usd})
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Could not record the budget decision") from exc


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
async def ready():
    try:
        repositories.ping()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Gateway database is not ready") from exc
    async with httpx.AsyncClient(timeout=2) as client:
        for url in (ORCHESTRATOR_URL, KNOWLEDGE_URL, CRITIC_URL, AGENTOPS_URL, ANALYST_URL, IDEATION_URL):
            try:
                (await client.get(f"{url}/ready")).raise_for_status()
            except httpx.HTTPError as exc:
                raise HTTPException(status_code=503, detail="A required service is not ready") from exc
    return {"status": "ready"}


@app.get("/")
def index():
    return FileResponse(Path(__file__).parents[1] / "ui" / "index.html")


@app.post("/auth/register")
def register(body: Credentials, request: Request):
    auth_rate_limit(request)
    email = body.email.lower()
    services.register_user(email, body.password)
    return {"access_token": make_token(email), "token_type": "bearer"}


@app.post("/auth/login")
def login(body: Credentials, request: Request):
    auth_rate_limit(request)
    email = body.email.lower()
    services.authenticate_user(email, body.password)
    return {"access_token": make_token(email), "token_type": "bearer"}


@app.get("/profile")
def read_profile(email: str = Depends(current_user)):
    return get_profile(email).model_dump()


@app.put("/profile")
def write_profile(profile: Profile, email: str = Depends(current_user)):
    return services.update_profile(email, profile)


@app.post("/validate")
async def validate(body: ValidateBody, email: str = Depends(current_user)):
    profile = get_profile(email)
    try:
        result = await workflow(body.idea, profile, body.estimated_hours, duplicate=body.duplicate,
                                duplicate_name=body.duplicate_name, legal_or_safety_blocker=body.legal_or_safety_blocker)
    except httpx.HTTPStatusError as exc:
        raise HTTPException(status_code=502, detail=f"Workflow service failed: HTTP {exc.response.status_code}") from exc
    result["estimated_hours"] = body.estimated_hours
    return save_run(email, profile, result, body.idea)


@app.post("/discover")
async def discover(q: str = Query(min_length=2, max_length=200), limit: int = Query(3, ge=1, le=3),
                   email: str = Depends(current_user)):
    profile = get_profile(email)
    try:
        cards = await search_cards(q, limit)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail="Knowledge search failed") from exc
    if not cards:
        return {"query": q, "results": [], "failed": 0}

    # Every candidate is a separate run with the same AgenticOps cost ceiling.
    # Ask before a user starts work whose worst-case fallback cost exceeds the threshold.
    max_cost_usd = estimated_hosted_fallback_cost(len(cards))
    if max_cost_usd > APPROVAL_COST_THRESHOLD_USD:
        approval_id = secrets.token_hex(16)
        card_ids = [card["card_id"] for card in cards]
        repositories.create_approval(approval_id, email, q, limit, len(cards), json.dumps(card_ids),
                                      max_cost_usd, datetime.now(timezone.utc).isoformat())
        try:
            await record_budget_decision(approval_id, "requested", len(cards), max_cost_usd)
        except HTTPException:
            repositories.clear_approval(approval_id, status="failed")
            repositories.set_approval_state(approval_id, "failed", "failed")
            raise
        return {"approval_required": True, "approval_id": approval_id,
                "candidate_count": len(cards), "candidates": [
                    {"name": card["name"], "source": card["source"]} for card in cards],
                "max_cost_usd": max_cost_usd, "per_run_cap_usd": MAX_RUN_COST_USD,
                "approval_expires_seconds": APPROVAL_TTL_SECONDS,
                "message": "Hosted fallback can cost money; approve before multi-agent assessment starts."}
    return await assess_discovered_cards(email, profile, cards, q)


@app.post("/discover/approvals/{approval_id}/decision")
async def decide_discover_approval(approval_id: str, body: DiscoverDecision,
                                   email: str = Depends(current_user)):
    if not re.fullmatch(r"[a-f0-9]{32}", approval_id):
        raise HTTPException(status_code=404, detail="Approval request not found")
    row = repositories.get_approval(email, approval_id)
    if not row:
        raise HTTPException(status_code=404, detail="Approval request not found")
    if row["status"] != "pending":
        raise HTTPException(status_code=409, detail="Approval request has already been handled")
    created_at = datetime.fromisoformat(row["created_at"])
    if (datetime.now(timezone.utc) - created_at).total_seconds() > APPROVAL_TTL_SECONDS:
        if repositories.set_approval_state(approval_id, "expired", "expired", pending_only=True) != 1:
            raise HTTPException(status_code=409, detail="Approval request has already been handled")
        repositories.clear_approval(approval_id)
        await record_budget_decision(approval_id, "expired", row["candidate_count"], row["max_cost_usd"])
        raise HTTPException(status_code=410, detail="Approval request expired; start Discover again")

    decision = "approved" if body.approved else "declined"
    status = "running" if body.approved else "declined"
    if repositories.set_approval_state(approval_id, decision, status, pending_only=True) != 1:
        raise HTTPException(status_code=409, detail="Approval request has already been handled")
    try:
        await record_budget_decision(approval_id, decision, row["candidate_count"], row["max_cost_usd"])
    except HTTPException:
        repositories.clear_approval(approval_id, status="failed")
        raise
    if not body.approved:
        repositories.clear_approval(approval_id)
        return {"approval_id": approval_id, "decision": "declined", "work_started": False}

    try:
        card_ids = json.loads(row["card_ids_json"])
        async with httpx.AsyncClient(timeout=20) as client:
            cards = []
            for card_id in card_ids:
                response = await client.get(f"{KNOWLEDGE_URL}/evidence", params={"evidence_id": f"{card_id}#c0"})
                response.raise_for_status()
                cards.append(response.json())
        if len(cards) != row["candidate_count"]:
            raise HTTPException(status_code=409, detail="Evidence changed; start Discover again")
        profile = get_profile(email)
        result = await assess_discovered_cards(email, profile, cards, row["query"])
        repositories.clear_approval(approval_id, status="completed")
        return {"approval_id": approval_id, "decision": "approved", **result}
    except HTTPException:
        repositories.clear_approval(approval_id, status="failed")
        raise
    except (httpx.HTTPError, KeyError, TypeError, json.JSONDecodeError) as exc:
        repositories.clear_approval(approval_id, status="failed")
        raise HTTPException(status_code=502, detail="Approved discovery could not complete") from exc


@app.post("/generate")
async def generate(body: GenerateBody, email: str = Depends(current_user)):
    """Turn retrieved public evidence into bounded hypotheses with an explicit skeptic pass."""
    profile = get_profile(email)
    async with httpx.AsyncClient(timeout=180) as client:
        guard = await client.post(f"{CRITIC_URL}/input", json={"text": body.focus}, timeout=10)
        guard.raise_for_status()
        if not guard.json().get("accepted"):
            raise HTTPException(status_code=422, detail="Focus text was rejected by the input guardrail")
        response = await client.get(f"{KNOWLEDGE_URL}/search", params={"q": body.focus, "limit": 50})
        response.raise_for_status()
        cards = response.json().get("results", [])
        analysis_input = {"focus": body.focus, "cards": [
            {"card_id": c["card_id"], "name": c["name"], "summary": c["quote"],
             "niche": c.get("niche", "general"), "source": c["source"],
             "published_at": c.get("published_at")} for c in cards]}
        analysis_response = await client.post(f"{ANALYST_URL}/analyze", json=analysis_input)
        analysis_response.raise_for_status()
        analysis = analysis_response.json()
        ideas_response = await client.post(f"{IDEATION_URL}/generate", json={
            "focus": body.focus, "gaps": analysis["gaps"], "skills": profile.skills,
            "candidates": body.candidates, "debate_rounds": 3})
        ideas_response.raise_for_status()
    return {"analysis": analysis, **ideas_response.json()}


@app.get("/evidence/stats")
async def evidence_stats(email: str = Depends(current_user)):
    """Expose ingestion coverage for the signed-in team report workflow."""
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(f"{KNOWLEDGE_URL}/stats")
        response.raise_for_status()
        return response.json()


@app.get("/ops/metrics")
async def ops_metrics(email: str = Depends(current_user)):
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(f"{AGENTOPS_URL}/metrics")
        response.raise_for_status()
        return response.json()


@app.get("/ops/drift")
async def ops_drift(days: int = Query(7, ge=1, le=90), email: str = Depends(current_user)):
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(f"{AGENTOPS_URL}/drift", params={"days": days})
        response.raise_for_status()
        return response.json()


@app.get("/ideas")
def list_ideas(email: str = Depends(current_user)):
    return services.list_runs(email)


@app.get("/ideas/{idea_id}/versions")
def versions(idea_id: str, email: str = Depends(current_user)):
    return services.versions(email, idea_id)


@app.get("/runs/{run_id}")
def get_run(run_id: str, email: str = Depends(current_user)):
    row, result = owned_run(email, run_id)
    return {**result, "version": row["version"], "parent_id": row["parent_id"]}


@app.get("/runs/{run_id}/trace")
async def get_trace(run_id: str, email: str = Depends(current_user)):
    owned_run(email, run_id)
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(f"{AGENTOPS_URL}/runs/{run_id}/trace")
        response.raise_for_status()
        return response.json()


@app.get("/compare")
def compare(idea_a: str, idea_b: str, email: str = Depends(current_user)):
    _, left = owned_run(email, idea_a)
    _, right = owned_run(email, idea_b)
    return {"idea_a": {"id": idea_a, "title": left["idea"], "scores": left["verdict"]["scores"]},
            "idea_b": {"id": idea_b, "title": right["idea"], "scores": right["verdict"]["scores"]}}


@app.post("/ideas/{idea_id}/challenge")
async def challenge(idea_id: str, body: ChallengeBody, email: str = Depends(current_user)):
    row, previous = owned_run(email, idea_id)
    async with httpx.AsyncClient(timeout=30) as client:
        checked = await client.post(f"{CRITIC_URL}/check", json={"claims": [c.model_dump() for c in body.claims]})
        checked.raise_for_status()
    accepted: dict[str, int] = {}
    for item in checked.json()["results"]:
        if item["accepted"]:
            accepted[item["dimension"]] = accepted.get(item["dimension"], 0) + 1
    if not accepted:
        # A rejected challenge adds review metadata but does not create a score version.
        previous["challenge_review"] = checked.json()
        services.update_run_result(email, idea_id, previous)
        return {**previous, "version": row["version"], "parent_id": row["parent_id"]}
    profile = Profile.model_validate_json(row["profile_json"])
    result = await workflow(row["idea"], profile, previous.get("estimated_hours", 30), accepted_objections=accepted)
    result["estimated_hours"] = previous.get("estimated_hours", 30)
    return {**save_run(email, profile, result, row["idea"], idea_id), "challenge_review": checked.json()}


@app.post("/ideas/{idea_id}/whatif")
async def whatif(idea_id: str, body: WhatIfBody, email: str = Depends(current_user)):
    row, previous = owned_run(email, idea_id)
    profile = Profile.model_validate_json(row["profile_json"])
    idea = row["idea"] + "\nProposed change: " + body.change
    # Keep evidence retrieval tied to the original problem. The proposed change is
    # assessed against that evidence, but should not distort retrieval into unrelated
    # sources (which can unexpectedly trigger six slow local scorer calls).
    result = await workflow(idea, profile, body.estimated_hours, retrieval_query=row["idea"][:300])
    result["estimated_hours"] = body.estimated_hours
    if previous.get("challenge_review"):
        result["challenge_review"] = previous["challenge_review"]
    return save_run(email, profile, result, idea, idea_id)
