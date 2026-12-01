from dataclasses import asdict
import hashlib
import json
import os
import time

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from redis import Redis
from redis.exceptions import RedisError

from .engine import DIMENSIONS, Score, apply_challenges, evaluate, load_config

app = FastAPI(title="M11 Verdict Engine", version="1.0.0")
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
CACHE_TTL_SECONDS = int(os.getenv("VERDICT_CACHE_TTL_SECONDS", "300"))
_redis = Redis.from_url(REDIS_URL, decode_responses=True, socket_connect_timeout=0.1, socket_timeout=0.1)
_local_cache: dict[str, tuple[float, str]] = {}


class Request(BaseModel):
    goal: str = "course_project"
    scores: dict[str, dict]
    source_count: int = Field(ge=0)
    platforms: int = Field(ge=0)
    estimated_hours: float = Field(ge=0)
    available_hours: float = Field(ge=0)
    legal_or_safety_blocker: bool = False
    duplicate: bool = False
    duplicate_name: str | None = None
    accepted_objections: dict[str, int] = Field(default_factory=dict)
    profile: dict = Field(default_factory=dict)
    rubric_version: str = "v3"


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
def ready():
    try:
        load_config()
        return {"status": "ready"}
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="Verdict configuration unavailable") from exc


@app.post("/verdict")
def verdict(req: Request):
    try:
        config = load_config()
        cache_material = json.dumps({"request": req.model_dump(mode="json"), "config": config},
                                    sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        cache_key = "m11:verdict:v2:" + hashlib.sha256(cache_material.encode()).hexdigest()
        cached = None
        try:
            cached = _redis.get(cache_key)
        except RedisError:
            entry = _local_cache.get(cache_key)
            if entry and time.monotonic() - entry[0] <= CACHE_TTL_SECONDS:
                cached = entry[1]
            else:
                _local_cache.pop(cache_key, None)
        if cached:
            try:
                result = json.loads(cached)
            except (json.JSONDecodeError, TypeError):
                cached = None
        if cached:
            result["cache_hit"] = True
            return result
        if set(req.scores) != set(DIMENSIONS):
            raise ValueError("scores must contain all six dimension keys")
        scores = {d: Score(**req.scores[d]) for d in DIMENSIONS}
        scores = apply_challenges(scores, req.accepted_objections)
        result = evaluate(scores=scores, goal=req.goal, source_count=req.source_count,
                          platforms=req.platforms, estimated_hours=req.estimated_hours,
                          available_hours=req.available_hours,
                          legal_or_safety_blocker=req.legal_or_safety_blocker,
                          duplicate=req.duplicate, duplicate_name=req.duplicate_name)
        response = asdict(result)
        response["versions"]["rubrics"] = req.rubric_version
        response["cache_hit"] = False
        serialized = json.dumps(response, separators=(",", ":"), ensure_ascii=True)
        try:
            _redis.set(cache_key, serialized, ex=CACHE_TTL_SECONDS)
        except RedisError:
            if len(_local_cache) >= 2000:
                _local_cache.clear()
            _local_cache[cache_key] = (time.monotonic(), serialized)
        return response
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
