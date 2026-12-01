"""M1 gateway with basic auth, student profiles, discovery, validation and history."""
import base64
import asyncio
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
from collections import defaultdict, deque
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

import httpx
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field, field_validator

DB_PATH = os.getenv("GATEWAY_DB", "/data/gateway.sqlite3")
DATABASE_URL = os.getenv("DATABASE_URL", "")
pg_engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=5, max_overflow=5) if DATABASE_URL else None
AUTH_SECRET = os.getenv("AUTH_SECRET") or secrets.token_hex(32)
ORCHESTRATOR_URL = os.getenv("ORCHESTRATOR_URL", "http://orchestrator:8000").rstrip("/")
KNOWLEDGE_URL = os.getenv("KNOWLEDGE_URL", "http://knowledge:8000").rstrip("/")
CRITIC_URL = os.getenv("CRITIC_URL", "http://critic:8000").rstrip("/")
AGENTOPS_URL = os.getenv("AGENTOPS_URL", "http://agentops:8000").rstrip("/")
ANALYST_URL = os.getenv("ANALYST_URL", "http://analyst:8000").rstrip("/")
IDEATION_URL = os.getenv("IDEATION_URL", "http://ideation:8000").rstrip("/")
MAX_RUN_COST_USD = float(os.getenv("MAX_RUN_COST_USD", "0.05"))
APPROVAL_COST_THRESHOLD_USD = float(os.getenv("APPROVAL_COST_THRESHOLD_USD", "0.025"))
APPROVAL_TTL_SECONDS = 15 * 60
TOKEN_TTL = 8 * 60 * 60
_attempts: dict[str, deque[float]] = defaultdict(deque)
app = FastAPI(title="M1 Idea Generator Gateway", version="1.0.0")


@contextmanager
def db_connection():
    if pg_engine:
        with pg_engine.connect() as connection:
            yield PostgresCompatConnection(connection)
        return
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    try:
        yield db
    finally:
        db.close()


class CompatRow:
    """Allow the gateway's SQLite-style numeric and named row indexing with PostgreSQL."""
    def __init__(self, row):
        self._mapping = row._mapping
        self._values = tuple(row)

    def __getitem__(self, key):
        return self._values[key] if isinstance(key, int) else self._mapping[key]


class CompatResult:
    def __init__(self, result):
        self.result = result

    def fetchone(self):
        row = self.result.fetchone()
        return CompatRow(row) if row is not None else None

    def fetchall(self):
        return [CompatRow(row) for row in self.result.fetchall()]

    @property
    def rowcount(self):
        return self.result.rowcount


class PostgresCompatConnection:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, sql, parameters=()):
        binds = {}
        def bind(_):
            key = f"p{len(binds)}"
            binds[key] = parameters[len(binds)]
            return f":{key}"
        statement = re.sub(r"\?", bind, sql)
        return CompatResult(self.connection.execute(text(statement), binds))

    def commit(self):
        self.connection.commit()


def initialize():
    with db_connection() as db:
        schema = """
        CREATE TABLE IF NOT EXISTS users(email TEXT PRIMARY KEY, password_hash TEXT NOT NULL, profile_json TEXT, created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, user_email TEXT NOT NULL, idea TEXT NOT NULL,
          profile_json TEXT NOT NULL, result_json TEXT NOT NULL, version INTEGER NOT NULL, parent_id TEXT, created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_runs_user_created ON runs(user_email, created_at DESC);
        CREATE TABLE IF NOT EXISTS approval_requests(id TEXT PRIMARY KEY, user_email TEXT NOT NULL,
          query TEXT NOT NULL, candidate_limit INTEGER NOT NULL, candidate_count INTEGER NOT NULL,
          card_ids_json TEXT NOT NULL, max_cost_usd REAL NOT NULL, decision TEXT NOT NULL,
          status TEXT NOT NULL, created_at TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_approvals_user_created ON approval_requests(user_email, created_at DESC);
        """
        if pg_engine:
            for statement in schema.split(";"):
                if statement.strip():
                    db.execute(statement)
        else:
            db.executescript(schema)
        db.commit()


@app.on_event("startup")
def startup():
    initialize()


class Credentials(BaseModel):
    email: str = Field(pattern=r"^[^@\s]{1,100}@[^@\s]{1,190}\.[^@\s]{2,30}$", max_length=254)
    password: str = Field(min_length=12, max_length=128)


class Profile(BaseModel):
    skills: list[str] = Field(default_factory=list, max_length=30)
    hours_per_week: float = Field(gt=0, le=168)
    weeks_available: int = Field(ge=1, le=52)
    team_size: int = Field(ge=1, le=10)
    compute: str = Field(pattern=r"^(laptop|free_gpu|paid)$")
    goal: str = Field(pattern=r"^(startup|portfolio|course_project)$")
    interests: list[str] = Field(default_factory=list, max_length=30)

    @field_validator("skills", "interests")
    @classmethod
    def bound_profile_terms(cls, values):
        if any(len(value) > 80 for value in values):
            raise ValueError("Profile terms must be 80 characters or fewer")
        return [value.strip() for value in values if value.strip()]

    @property
    def available_hours(self):
        return self.hours_per_week * self.weeks_available * self.team_size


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
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    salt_hex, expected = encoded.split(":", 1)
    actual = hash_password(password, bytes.fromhex(salt_hex)).split(":", 1)[1]
    return hmac.compare_digest(actual, expected)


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
    with db_connection() as db:
        row = db.execute("SELECT profile_json FROM users WHERE email=?", (email,)).fetchone()
    if not row or not row["profile_json"]:
        raise HTTPException(status_code=428, detail="Save a profile first")
    return Profile.model_validate_json(row["profile_json"])


def owned_run(email: str, run_id: str):
    with db_connection() as db:
        row = db.execute("SELECT * FROM runs WHERE id=? AND user_email=?", (run_id, email)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Idea run not found")
    return row, json.loads(row["result_json"])


def save_run(email: str, profile: Profile, result: dict, idea: str, parent_id: str | None = None):
    with db_connection() as db:
        if parent_id:
            row = db.execute("SELECT MAX(version) FROM runs WHERE id=? OR parent_id=?", (parent_id, parent_id)).fetchone()
            version = int(row[0] or 1) + 1
        else:
            version = 1
        db.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?,?)", (result["run_id"], email, idea,
                   profile.model_dump_json(), json.dumps(result), version, parent_id, datetime.now(timezone.utc).isoformat()))
        db.commit()
    return {**result, "version": version, "parent_id": parent_id}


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


async def assess_discovered_cards(email: str, profile: Profile, cards: list[dict], query: str) -> dict:
    async def assess(card: dict):
        idea = f"{card['name']}: {card['quote']}"
        result = await workflow(idea, profile, 30)
        result["estimated_hours"] = 30
        return {"source": card, **save_run(email, profile, result, idea)}

    import asyncio
    results = await asyncio.gather(*(assess(card) for card in cards), return_exceptions=True)
    found = [result for result in results if isinstance(result, dict)]
    found.sort(key=lambda row: (row["verdict"]["verdict"] == "GO", row["verdict"]["score"]), reverse=True)
    return {"query": query, "results": found, "failed": len(results) - len(found)}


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
        with db_connection() as db:
            db.execute("SELECT 1").fetchone()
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
    with db_connection() as db:
        try:
            db.execute("INSERT INTO users VALUES (?,?,?,?)", (email, hash_password(body.password), None, datetime.now(timezone.utc).isoformat()))
            db.commit()
        except (sqlite3.IntegrityError, IntegrityError) as exc:
            raise HTTPException(status_code=409, detail="Account already exists") from exc
    return {"access_token": make_token(email), "token_type": "bearer"}


@app.post("/auth/login")
def login(body: Credentials, request: Request):
    auth_rate_limit(request)
    email = body.email.lower()
    with db_connection() as db:
        row = db.execute("SELECT password_hash FROM users WHERE email=?", (email,)).fetchone()
    if not row or not verify_password(body.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    return {"access_token": make_token(email), "token_type": "bearer"}


@app.get("/profile")
def read_profile(email: str = Depends(current_user)):
    return get_profile(email).model_dump()


@app.put("/profile")
def write_profile(profile: Profile, email: str = Depends(current_user)):
    with db_connection() as db:
        db.execute("UPDATE users SET profile_json=? WHERE email=?", (profile.model_dump_json(), email))
        db.commit()
    return {**profile.model_dump(), "available_hours": profile.available_hours}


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
    max_cost_usd = round(len(cards) * MAX_RUN_COST_USD, 6)
    if max_cost_usd > APPROVAL_COST_THRESHOLD_USD:
        approval_id = secrets.token_hex(16)
        created_at = datetime.now(timezone.utc).isoformat()
        card_ids = [card["card_id"] for card in cards]
        with db_connection() as db:
            db.execute("""INSERT INTO approval_requests
                (id,user_email,query,candidate_limit,candidate_count,card_ids_json,max_cost_usd,decision,status,created_at)
                VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (approval_id, email, q, limit, len(cards), json.dumps(card_ids), max_cost_usd,
                 "pending", "pending", created_at))
            db.commit()
        try:
            await record_budget_decision(approval_id, "requested", len(cards), max_cost_usd)
        except HTTPException:
            with db_connection() as db:
                db.execute("UPDATE approval_requests SET decision='failed',status='failed',query='',card_ids_json='[]' WHERE id=?",
                           (approval_id,))
                db.commit()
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
    with db_connection() as db:
        row = db.execute("SELECT * FROM approval_requests WHERE id=? AND user_email=?",
                         (approval_id, email)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Approval request not found")
    if row["status"] != "pending":
        raise HTTPException(status_code=409, detail="Approval request has already been handled")
    created_at = datetime.fromisoformat(row["created_at"])
    if (datetime.now(timezone.utc) - created_at).total_seconds() > APPROVAL_TTL_SECONDS:
        with db_connection() as db:
            db.execute("""UPDATE approval_requests SET decision='expired',status='expired',query='',card_ids_json='[]'
                WHERE id=? AND status='pending'""",
                       (approval_id,))
            db.commit()
        await record_budget_decision(approval_id, "expired", row["candidate_count"], row["max_cost_usd"])
        raise HTTPException(status_code=410, detail="Approval request expired; start Discover again")

    decision = "approved" if body.approved else "declined"
    status = "running" if body.approved else "declined"
    with db_connection() as db:
        changed = db.execute("""UPDATE approval_requests SET decision=?,status=?
            WHERE id=? AND user_email=? AND status='pending'""",
            (decision, status, approval_id, email))
        if changed.rowcount != 1:
            raise HTTPException(status_code=409, detail="Approval request has already been handled")
        db.commit()
    try:
        await record_budget_decision(approval_id, decision, row["candidate_count"], row["max_cost_usd"])
    except HTTPException:
        with db_connection() as db:
            db.execute("UPDATE approval_requests SET status='failed',query='',card_ids_json='[]' WHERE id=?",
                       (approval_id,))
            db.commit()
        raise
    if not body.approved:
        with db_connection() as db:
            db.execute("UPDATE approval_requests SET query='',card_ids_json='[]' WHERE id=?", (approval_id,))
            db.commit()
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
        with db_connection() as db:
            db.execute("UPDATE approval_requests SET status='completed',query='',card_ids_json='[]' WHERE id=?",
                       (approval_id,))
            db.commit()
        return {"approval_id": approval_id, "decision": "approved", **result}
    except HTTPException:
        with db_connection() as db:
            db.execute("UPDATE approval_requests SET status='failed',query='',card_ids_json='[]' WHERE id=?",
                       (approval_id,))
            db.commit()
        raise
    except (httpx.HTTPError, KeyError, TypeError, json.JSONDecodeError) as exc:
        with db_connection() as db:
            db.execute("UPDATE approval_requests SET status='failed',query='',card_ids_json='[]' WHERE id=?",
                       (approval_id,))
            db.commit()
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
    with db_connection() as db:
        rows = db.execute("SELECT id, idea, result_json, version, parent_id, created_at FROM runs WHERE user_email=? ORDER BY created_at DESC", (email,)).fetchall()
    return [{"id": row["id"], "idea": row["idea"], "verdict": json.loads(row["result_json"])["verdict"],
             "version": row["version"], "parent_id": row["parent_id"], "created_at": row["created_at"]} for row in rows]


@app.get("/ideas/{idea_id}/versions")
def versions(idea_id: str, email: str = Depends(current_user)):
    root, _ = owned_run(email, idea_id)
    while root["parent_id"]:
        root, _ = owned_run(email, root["parent_id"])
    with db_connection() as db:
        rows = db.execute("""WITH RECURSIVE chain(id, idea, result_json, version, parent_id, created_at) AS (
            SELECT id, idea, result_json, version, parent_id, created_at FROM runs WHERE id=? AND user_email=?
            UNION ALL
            SELECT r.id, r.idea, r.result_json, r.version, r.parent_id, r.created_at
            FROM runs r JOIN chain c ON r.parent_id=c.id WHERE r.user_email=?
        ) SELECT id, idea, result_json, version, created_at FROM chain ORDER BY version""",
                          (root["id"], email, email)).fetchall()
    return [{"id": row["id"], "idea": row["idea"], "verdict": json.loads(row["result_json"])["verdict"],
             "version": row["version"], "created_at": row["created_at"]} for row in rows]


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
    profile = Profile.model_validate_json(row["profile_json"])
    result = await workflow(row["idea"], profile, previous.get("estimated_hours", 30), accepted_objections=accepted)
    result["estimated_hours"] = previous.get("estimated_hours", 30)
    return {**save_run(email, profile, result, row["idea"], idea_id), "challenge_review": checked.json()}


@app.post("/ideas/{idea_id}/whatif")
async def whatif(idea_id: str, body: WhatIfBody, email: str = Depends(current_user)):
    row, _ = owned_run(email, idea_id)
    profile = Profile.model_validate_json(row["profile_json"])
    idea = row["idea"] + "\nProposed change: " + body.change
    result = await workflow(idea, profile, body.estimated_hours)
    result["estimated_hours"] = body.estimated_hours
    return save_run(email, profile, result, idea, idea_id)
