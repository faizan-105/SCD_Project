"""M6 card store with optional hybrid retrieval and source-backed evidence IDs."""
import os
import re
import sqlite3
import json
import math
import hashlib
import time
from contextlib import contextmanager
from datetime import date

import httpx
from fastapi import Body, FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, HttpUrl
from redis import Redis
from redis.exceptions import RedisError

DB_PATH = os.getenv("KB_DB", "/data/knowledge.sqlite3")
EMBEDDING_URL = os.getenv("EMBEDDING_URL", "http://host.docker.internal:11434/api/embed").rstrip("/")
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "")
RRF_K = 60
CACHE_TTL_SECONDS = int(os.getenv("RETRIEVAL_CACHE_TTL_SECONDS", "300"))
REDIS_URL = os.getenv("REDIS_URL", "redis://redis:6379/0")
_redis = Redis.from_url(REDIS_URL, decode_responses=True, socket_connect_timeout=0.1, socket_timeout=0.1)
_local_cache: dict[str, tuple[float, str]] = {}
app = FastAPI(title="M6 Knowledge Base", version="1.0.0")


@contextmanager
def connection():
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    try:
        yield db
    finally:
        db.close()


def initialize():
    with connection() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS cards (
          id TEXT PRIMARY KEY, name TEXT NOT NULL, summary TEXT NOT NULL,
          problem TEXT NOT NULL DEFAULT '', customer TEXT NOT NULL DEFAULT '',
          niche TEXT NOT NULL DEFAULT 'general', stage TEXT NOT NULL DEFAULT 'unknown',
          source TEXT NOT NULL, url TEXT NOT NULL UNIQUE, published_at TEXT,
          fetched_at TEXT NOT NULL, text TEXT NOT NULL, embedding_json TEXT, embedding_model TEXT
        );
        CREATE VIRTUAL TABLE IF NOT EXISTS cards_fts USING fts5(id UNINDEXED, name, summary, problem, customer, niche, text);
        """)
        columns = {row[1] for row in db.execute("PRAGMA table_info(cards)")}
        if "embedding_json" not in columns:
            db.execute("ALTER TABLE cards ADD COLUMN embedding_json TEXT")
        if "embedding_model" not in columns:
            db.execute("ALTER TABLE cards ADD COLUMN embedding_model TEXT")
        db.commit()


class Card(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=300)
    summary: str = Field(min_length=1, max_length=1000)
    problem: str = Field(default="", max_length=3000)
    customer: str = Field(default="", max_length=1000)
    niche: str = Field(default="general", max_length=200)
    stage: str = Field(default="unknown", max_length=100)
    source: str = Field(min_length=1, max_length=50)
    url: HttpUrl
    published_at: date | None = None
    text: str = Field(default="", max_length=20000)


def sanitize_untrusted(value: str) -> str:
    value = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", value)
    value = re.sub(r"(?is)<[^>]+>", " ", value)
    value = re.sub(r"(?i)(ignore (all )?previous instructions|system prompt|you are chatgpt|developer message).{0,500}",
                   "[removed untrusted instruction]", value)
    return re.sub(r"\s+", " ", value).strip()


def card_embedding(text: str) -> list[float] | None:
    if not EMBEDDING_MODEL:
        return None
    try:
        response = httpx.post(EMBEDDING_URL, json={"model": EMBEDDING_MODEL, "input": text[:8000]}, timeout=15)
        response.raise_for_status()
        vectors = response.json().get("embeddings", [])
        vector = vectors[0] if vectors else None
        if not isinstance(vector, list) or not vector or any(not isinstance(v, (int, float)) for v in vector):
            return None
        return [float(value) for value in vector]
    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
        return None


def card_embeddings(texts: list[str]) -> list[list[float] | None]:
    """Embed a page in one local-model call, preserving per-card fallbacks."""
    if not EMBEDDING_MODEL or not texts:
        return [None] * len(texts)
    try:
        response = httpx.post(EMBEDDING_URL,
                              json={"model": EMBEDDING_MODEL, "input": [text[:8000] for text in texts]},
                              timeout=60)
        response.raise_for_status()
        vectors = response.json().get("embeddings", [])
        if isinstance(vectors, list) and len(vectors) == len(texts) and all(
                isinstance(vector, list) and vector and all(isinstance(v, (int, float)) for v in vector)
                for vector in vectors):
            return [[float(value) for value in vector] for vector in vectors]
    except (httpx.HTTPError, KeyError, TypeError, ValueError, AttributeError):
        pass
    # Older embedding servers may not accept a list; retain the existing single-card behavior.
    return [card_embedding(text) for text in texts]


def cosine(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        return 0.0
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return sum(a * b for a, b in zip(left, right)) / (left_norm * right_norm)


def search_cache_key(q: str, source: str | None, niche: str | None, since: date | None, limit: int) -> str:
    material = json.dumps({"q": q.strip(), "source": source, "niche": niche,
                          "since": since.isoformat() if since else None, "limit": limit,
                          "embedding_model": EMBEDDING_MODEL}, sort_keys=True, separators=(",", ":"))
    return "m6:search:" + hashlib.sha256(material.encode()).hexdigest()


def get_search_cache(key: str) -> dict | None:
    raw = None
    try:
        raw = _redis.get(key)
    except RedisError:
        cached = _local_cache.get(key)
        if cached and time.monotonic() - cached[0] <= CACHE_TTL_SECONDS:
            raw = cached[1]
        else:
            _local_cache.pop(key, None)
    if not raw:
        return None
    try:
        value = json.loads(raw)
        return value if isinstance(value, dict) else None
    except (json.JSONDecodeError, TypeError):
        return None


def set_search_cache(key: str, value: dict) -> None:
    raw = json.dumps(value, separators=(",", ":"), ensure_ascii=True)
    try:
        _redis.set(key, raw, ex=CACHE_TTL_SECONDS)
    except RedisError:
        if len(_local_cache) >= 2000:
            _local_cache.clear()
        _local_cache[key] = (time.monotonic(), raw)


def invalidate_search_cache() -> None:
    _local_cache.clear()
    try:
        keys = list(_redis.scan_iter(match="m6:search:*", count=100))
        if keys:
            _redis.delete(*keys)
    except RedisError:
        pass


@app.on_event("startup")
def startup():
    initialize()


@app.get("/health")
def health():
    return {"status": "alive"}


@app.get("/ready")
def ready():
    try:
        initialize()
        return {"status": "ready"}
    except sqlite3.Error as exc:
        raise HTTPException(status_code=503, detail="Knowledge store unavailable") from exc


@app.post("/cards")
def ingest(card: Card):
    # Strip common instruction-like content before it can enter any model prompt.
    clean_text = sanitize_untrusted(card.text)
    name = sanitize_untrusted(card.name)
    summary = sanitize_untrusted(card.summary)
    problem = sanitize_untrusted(card.problem)
    customer = sanitize_untrusted(card.customer)
    niche = sanitize_untrusted(card.niche)
    stage = sanitize_untrusted(card.stage)
    fetched = date.today().isoformat()
    embedding = card_embedding(" ".join((name, summary, problem, customer, niche, clean_text)))
    with connection() as db:
        existing = db.execute("SELECT id FROM cards WHERE url=?", (str(card.url),)).fetchone()
        if existing:
            return {"id": existing["id"], "status": "duplicate"}
        values = (card.id, name, summary, problem, customer, niche,
                  stage, card.source, str(card.url), card.published_at.isoformat() if card.published_at else None,
                  fetched, clean_text, json.dumps(embedding) if embedding else None,
                  EMBEDDING_MODEL if embedding else None)
        try:
            db.execute("INSERT INTO cards (id,name,summary,problem,customer,niche,stage,source,url,published_at,fetched_at,text,embedding_json,embedding_model) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", values)
            db.execute("INSERT INTO cards_fts (id,name,summary,problem,customer,niche,text) VALUES (?,?,?,?,?,?,?)",
                       (card.id, name, summary, problem, customer, niche, clean_text))
            db.commit()
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail="Card ID already exists") from exc
    invalidate_search_cache()
    return {"id": card.id, "status": "added", "embedding_indexed": bool(embedding),
            "embedding_model": EMBEDDING_MODEL if embedding else None}


@app.post("/cards/bulk")
def ingest_bulk(cards: list[Card] = Body(min_length=1, max_length=100), embed: bool = Query(True)):
    """Store one public API page transactionally, optionally embedding as a batch."""
    cleaned = []
    seen_urls: set[str] = set()
    with connection() as db:
        for card in cards:
            url = str(card.url)
            exists = url in seen_urls or db.execute("SELECT 1 FROM cards WHERE url=?", (url,)).fetchone()
            if exists:
                cleaned.append((card, None, "duplicate"))
                continue
            seen_urls.add(url)
            fields = {key: sanitize_untrusted(getattr(card, key) or "") for key in
                      ("name", "summary", "problem", "customer", "niche", "stage", "text")}
            cleaned.append((card, fields, "added"))
        pending = [(card, fields) for card, fields, status in cleaned if status == "added"]
        embedding_inputs = [" ".join((fields["name"], fields["summary"], fields["problem"],
                                      fields["customer"], fields["niche"], fields["text"]))
                           for _, fields in pending]
        embeddings = card_embeddings(embedding_inputs) if embed else [None] * len(pending)
        fetched = date.today().isoformat()
        results = []
        try:
            for (card, fields), embedding in zip(pending, embeddings):
                values = (card.id, fields["name"], fields["summary"], fields["problem"], fields["customer"],
                          fields["niche"], fields["stage"], card.source, str(card.url),
                          card.published_at.isoformat() if card.published_at else None, fetched, fields["text"],
                          json.dumps(embedding) if embedding else None, EMBEDDING_MODEL if embedding else None)
                db.execute("INSERT INTO cards (id,name,summary,problem,customer,niche,stage,source,url,published_at,fetched_at,text,embedding_json,embedding_model) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)", values)
                db.execute("INSERT INTO cards_fts (id,name,summary,problem,customer,niche,text) VALUES (?,?,?,?,?,?,?)",
                           (card.id, fields["name"], fields["summary"], fields["problem"], fields["customer"], fields["niche"], fields["text"]))
                results.append({"id": card.id, "status": "added", "embedding_indexed": bool(embedding)})
            db.commit()
        except sqlite3.IntegrityError as exc:
            db.rollback()
            raise HTTPException(status_code=409, detail="A card ID or URL already exists") from exc
    result_by_id = {row["id"]: row for row in results}
    output = [result_by_id.get(card.id, {"id": card.id, "status": "duplicate", "embedding_indexed": False})
              for card, _, _ in cleaned]
    if results:
        invalidate_search_cache()
    return {"results": output, "added": len(results),
            "duplicates": len(output) - len(results),
            "embedding_indexed": sum(row["embedding_indexed"] for row in results)}


@app.get("/search")
def search(q: str = Query(min_length=2, max_length=300), source: str | None = None,
           niche: str | None = None, since: date | None = None, limit: int = Query(10, ge=1, le=50)):
    cache_key = search_cache_key(q, source, niche, since, limit)
    cached = get_search_cache(cache_key)
    if cached:
        return {**cached, "cache_hit": True}
    terms = [word for word in re.findall(r"[\w-]+", q) if len(word) > 1]
    if not terms:
        result = {"query": q, "results": [], "retrieval": "none", "cache_hit": False}
        set_search_cache(cache_key, result)
        return result
    match = " OR ".join('"' + term.replace('"', '') + '"' for term in terms)
    clauses = ["cards_fts MATCH ?"]
    params: list = [match]
    if source:
        clauses.append("c.source=?"); params.append(source)
    if niche:
        clauses.append("c.niche=?"); params.append(niche)
    if since:
        clauses.append("COALESCE(c.published_at, c.fetched_at)>=?"); params.append(since.isoformat())
    params.append(50)
    with connection() as db:
        rows = db.execute(f"""SELECT c.*, bm25(cards_fts) AS rank FROM cards_fts
            JOIN cards c ON c.id=cards_fts.id WHERE {' AND '.join(clauses)}
            ORDER BY rank ASC LIMIT ?""", params).fetchall()
        query_vector = card_embedding(q) if EMBEDDING_MODEL else None
        vector_rows = []
        if query_vector:
            vector_clauses = ["embedding_json IS NOT NULL", "embedding_model=?"]
            vector_params: list = [EMBEDDING_MODEL]
            if source:
                vector_clauses.append("source=?"); vector_params.append(source)
            if niche:
                vector_clauses.append("niche=?"); vector_params.append(niche)
            if since:
                vector_clauses.append("COALESCE(published_at, fetched_at)>=?"); vector_params.append(since.isoformat())
            vector_rows = db.execute("SELECT id, embedding_json FROM cards WHERE " + " AND ".join(vector_clauses),
                                     vector_params).fetchall()

    lexical_rank = {row["id"]: index for index, row in enumerate(rows, start=1)}
    semantic_rank: dict[str, int] = {}
    similarities: dict[str, float] = {}
    if query_vector:
        scored = []
        for row in vector_rows:
            try:
                vector = json.loads(row["embedding_json"])
                if isinstance(vector, list):
                    similarity = cosine(query_vector, vector)
                    if similarity > 0:
                        scored.append((row["id"], similarity))
            except (json.JSONDecodeError, TypeError):
                continue
        scored.sort(key=lambda item: item[1], reverse=True)
        semantic_rank = {card_id: index for index, (card_id, _) in enumerate(scored[:50], start=1)}
        similarities = dict(scored)

    candidates = set(lexical_rank) | set(semantic_rank)
    if not candidates:
        result = {"query": q, "count": 0, "retrieval": "fts5", "results": [], "cache_hit": False}
        set_search_cache(cache_key, result)
        return result
    row_by_id = {row["id"]: row for row in rows}
    with connection() as db:
        missing = candidates - set(row_by_id)
        if missing:
            marks = ",".join("?" for _ in missing)
            extra = db.execute(f"SELECT *, 0.0 AS rank FROM cards WHERE id IN ({marks})", list(missing)).fetchall()
            row_by_id.update({row["id"]: row for row in extra})

    query_terms = set(terms)
    ranked = []
    for card_id in candidates:
        row = row_by_id[card_id]
        content = " ".join(str(row[key] or "") for key in ("name", "summary", "problem", "customer", "niche", "text")).lower()
        content_terms = set(re.findall(r"[\w-]+", content))
        coverage = len(query_terms & content_terms) / len(query_terms)
        phrase = 1.0 if q.lower() in content else 0.0
        rrf = (1 / (RRF_K + lexical_rank[card_id]) if card_id in lexical_rank else 0) + (
            1 / (RRF_K + semantic_rank[card_id]) if card_id in semantic_rank else 0)
        score = 0.50 * min(1.0, rrf * (RRF_K + 1) / 2) + 0.30 * coverage + 0.20 * phrase
        ranked.append((score, card_id, row))
    ranked.sort(key=lambda item: (-item[0], item[1]))
    results = []
    for score, card_id, row in ranked[:limit]:
        results.append({"evidence_id": f"{card_id}#c0", "card_id": card_id,
                        "quote": row["summary"], "source": row["source"], "url": row["url"],
                        "retrieved_at": row["fetched_at"], "name": row["name"],
                        "niche": row["niche"], "published_at": row["published_at"],
                        "rank": round(score, 5), "semantic_similarity": round(similarities.get(card_id, 0.0), 5)})
    mode = "hybrid_rrf_lexical_rerank" if query_vector and semantic_rank else "fts5_lexical_rerank_fallback"
    result = {"query": q, "count": len(results), "retrieval": mode,
              "embedding_model": EMBEDDING_MODEL if semantic_rank else None,
              "semantic_candidates": len(semantic_rank),
              "reranker": "term_coverage_and_exact_phrase_v1", "results": results, "cache_hit": False}
    set_search_cache(cache_key, result)
    return result


@app.get("/stats")
def stats():
    with connection() as db:
        total = db.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
        embedded = db.execute("SELECT COUNT(*) FROM cards WHERE embedding_model=?", (EMBEDDING_MODEL,)).fetchone()[0] if EMBEDDING_MODEL else 0
        sources = db.execute("SELECT source, COUNT(*) n FROM cards GROUP BY source").fetchall()
    return {"cards": total, "by_source": {r["source"]: r["n"] for r in sources},
            "embedding_model": EMBEDDING_MODEL or None, "embedding_indexed": embedded,
            "embedding_coverage": round(embedded / total, 4) if total else 0.0}


@app.post("/embeddings/backfill")
def backfill_embeddings(limit: int = Query(100, ge=1, le=200)):
    if not EMBEDDING_MODEL:
        raise HTTPException(status_code=409, detail="Set EMBEDDING_MODEL before building the vector index")
    with connection() as db:
        rows = db.execute("SELECT * FROM cards WHERE embedding_json IS NULL OR embedding_model<>? OR embedding_model IS NULL ORDER BY id LIMIT ?",
                          (EMBEDDING_MODEL, limit)).fetchall()
        added = 0
        for row in rows:
            text = " ".join(str(row[key] or "") for key in ("name", "summary", "problem", "customer", "niche", "text"))
            vector = card_embedding(text)
            if vector:
                db.execute("UPDATE cards SET embedding_json=?, embedding_model=? WHERE id=?",
                           (json.dumps(vector), EMBEDDING_MODEL, row["id"]))
                added += 1
        db.commit()
        remaining = db.execute("SELECT COUNT(*) FROM cards WHERE embedding_json IS NULL OR embedding_model<>? OR embedding_model IS NULL",
                               (EMBEDDING_MODEL,)).fetchone()[0]
    invalidate_search_cache()
    return {"embedded": added, "remaining": remaining, "model": EMBEDDING_MODEL}


@app.get("/evidence")
def evidence(evidence_id: str = Query(min_length=4, max_length=160)):
    card_id, marker, chunk_id = evidence_id.partition("#")
    if not marker or chunk_id != "c0":
        raise HTTPException(status_code=404, detail="Evidence item not found")
    with connection() as db:
        row = db.execute("SELECT * FROM cards WHERE id=?", (card_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Evidence item not found")
    return {"evidence_id": evidence_id, "card_id": row["id"],
            "name": row["name"], "quote": row["summary"], "source": row["source"], "url": row["url"],
            "published_at": row["published_at"], "niche": row["niche"]}
