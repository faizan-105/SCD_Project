"""M5 controlled egress service for public official APIs only."""
import os
import re
import time
import asyncio
import json
from urllib.parse import urlsplit

import httpx
from redis.asyncio import Redis
from redis.exceptions import RedisError
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, HttpUrl

app = FastAPI(title="M5 Public API Tool Layer", version="1.0.0")
ALLOWED = {"hacker-news.firebaseio.com": re.compile(r"^/v0/(topstories|newstories|beststories|item/\d+)\.json$"),
           "api.github.com": re.compile(r"^/search/repositories$|^/repos/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$"),
           "api.stackexchange.com": re.compile(r"^/2\.3/questions$"),
           "api.producthunt.com": re.compile(r"^/v2/api/graphql$"),
           "api.openai.com": re.compile(r"^/v1/chat/completions$")}
_last_call: dict[str, float] = {}
_cache: dict[str, tuple[float, object, int]] = {}
_request_lock = asyncio.Lock()
MIN_INTERVAL = float(os.getenv("MIN_DOMAIN_INTERVAL_SECONDS", "1.0"))
HOSTED_FALLBACK_ENABLED = os.getenv("HOSTED_FALLBACK_ENABLED", "false").strip().lower() in {"1", "true", "yes", "on"}
CACHE_TTL = int(os.getenv("FETCH_CACHE_TTL_SECONDS", "3600"))
REDIS_URL = os.getenv("REDIS_URL", "")
_redis: Redis | None = Redis.from_url(REDIS_URL, decode_responses=True) if REDIS_URL else None


async def cache_get(key: str):
    if _redis:
        try:
            value = await _redis.get("fetch:" + key)
            return json.loads(value) if value else None
        except RedisError:
            pass
    row = _cache.get(key)
    return row[1:] if row and time.monotonic() - row[0] < CACHE_TTL else None


async def cache_put(key: str, body: object, status: int):
    _cache[key] = (time.monotonic(), body, status)
    if _redis:
        try:
            await _redis.set("fetch:" + key, json.dumps([body, status]), ex=CACHE_TTL)
        except RedisError:
            # Keep the in-process cache as a resilient fallback when Redis is down.
            pass


class FetchRequest(BaseModel):
    url: HttpUrl
    method: str = Field(default="GET", pattern=r"^(GET|POST)$")
    body: dict | None = None


def validate_url(url: str) -> tuple[str, str]:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    path = parts.path
    if parts.scheme != "https" or host not in ALLOWED or not ALLOWED[host].fullmatch(path):
        raise ValueError("URL is outside the official API allow-list")
    if parts.username or parts.password or parts.port not in (None, 443):
        raise ValueError("Credentials and non-standard ports are not allowed")
    return host, path


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
def ready():
    return {"status": "ready"}


@app.post("/fetch")
async def fetch(req: FetchRequest):
    url = str(req.url)
    try:
        host, _ = validate_url(url)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    if host == "api.openai.com":
        if req.method != "POST" or not req.body or set(req.body) - {"model", "messages", "temperature", "max_tokens", "response_format"}:
            raise HTTPException(status_code=422, detail="Hosted fallback accepts bounded chat-completion requests only")
        messages = req.body.get("messages", [])
        max_tokens = req.body.get("max_tokens")
        if (not HOSTED_FALLBACK_ENABLED or not os.getenv("HOSTED_MODEL_API_KEY")
                or req.body.get("model") != os.getenv("HOSTED_MODEL", "gpt-4o-mini")
                or not isinstance(messages, list) or not 1 <= len(messages) <= 8
                or len(json.dumps(messages)) > 20000 or not isinstance(max_tokens, int) or not 1 <= max_tokens <= 2000):
            raise HTTPException(status_code=403, detail="Hosted fallback request is missing credentials or exceeds limits")
    elif host == "api.producthunt.com":
        if req.method != "POST" or not req.body or set(req.body) - {"query", "variables"}:
            raise HTTPException(status_code=422, detail="Product Hunt accepts a read-only GraphQL query")
        query = req.body.get("query", "")
        if (not isinstance(query, str) or len(query) > 10000 or query.count("{") > 50
                or len(json.dumps(req.body.get("variables", {}))) > 3000
                or "mutation" in query.lower() or "introspection" in query.lower()):
            raise HTTPException(status_code=403, detail="Only bounded public GraphQL queries are allowed")
        if not os.getenv("PRODUCT_HUNT_TOKEN"):
            raise HTTPException(status_code=503, detail="PRODUCT_HUNT_TOKEN is not configured")
    elif req.method != "GET" or req.body is not None:
        raise HTTPException(status_code=403, detail="This source only allows GET requests")
    cache_key = url + ("|" + json.dumps(req.body, sort_keys=True) if req.body else "")
    cacheable = host not in ("api.openai.com",)
    # A single M5 request lock is intentionally conservative and prevents concurrent
    # callers from bypassing the per-domain pacing check.
    async with _request_lock:
        cached = await cache_get(cache_key) if cacheable else None
        if cached:
            source = ("hackernews" if host.startswith("hacker") else "producthunt" if host == "api.producthunt.com"
                      else "stackoverflow" if host == "api.stackexchange.com" else "github")
            return {"source": source, "url": url, "status": cached[1], "cache_hit": True, "data": cached[0]}
        wait = MIN_INTERVAL - (time.monotonic() - _last_call.get(host, 0))
        if wait > 0:
            await asyncio.sleep(wait)
        headers = {"User-Agent": "IdeaGeneratorStudentProject/1.0 (public API research)"}
        token = os.getenv("GITHUB_TOKEN")
        if host == "api.github.com" and token:
            headers["Authorization"] = f"Bearer {token}"
        if host == "api.producthunt.com":
            headers["Authorization"] = f"Bearer {os.environ['PRODUCT_HUNT_TOKEN']}"
        if host == "api.openai.com":
            headers["Authorization"] = f"Bearer {os.environ['HOSTED_MODEL_API_KEY']}"
        try:
            async with httpx.AsyncClient(timeout=15, follow_redirects=False) as client:
                if req.method == "POST":
                    response = await client.post(url, headers=headers, json=req.body)
                else:
                    response = await client.get(url, headers=headers)
            _last_call[host] = time.monotonic()
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"Upstream API request failed: {type(exc).__name__}") from exc
        if response.status_code == 429:
            raise HTTPException(status_code=429, detail="Source rate limit reached; retry later")
        if response.is_redirect:
            raise HTTPException(status_code=502, detail="Redirects are not followed by the tool layer")
        if response.status_code >= 400:
            raise HTTPException(status_code=502, detail=f"Source API returned HTTP {response.status_code}")
        try:
            body = response.json()
        except ValueError as exc:
            raise HTTPException(status_code=502, detail="Source returned invalid JSON") from exc
        if len(_cache) > 1000:
            now = time.monotonic()
            for key in [key for key, value in _cache.items() if now - value[0] >= CACHE_TTL]:
                _cache.pop(key, None)
        if cacheable:
            await cache_put(cache_key, body, response.status_code)
    source = ("hackernews" if host.startswith("hacker") else "producthunt" if host == "api.producthunt.com"
              else "stackoverflow" if host == "api.stackexchange.com"
              else "openai" if host == "api.openai.com" else "github")
    return {"source": source,
            "url": url, "status": response.status_code, "cache_hit": False, "data": body}
