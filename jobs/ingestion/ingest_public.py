"""Fetch HN/GitHub and optional Product Hunt records through M5 into M6."""
import argparse
import json
import os
import re
import time
from datetime import datetime, timezone

import httpx

TOOL_LAYER_URL = os.getenv("TOOL_LAYER_URL", "http://tool-layer:8000").rstrip("/")
KNOWLEDGE_URL = os.getenv("KNOWLEDGE_URL", "http://knowledge:8000").rstrip("/")


def clean(value: str | None, limit: int = 2000) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", value)).strip()[:limit]


def hn_card(item: dict) -> dict | None:
    if not isinstance(item, dict):
        return None
    item_id = item.get("id")
    title = clean(item.get("title"), 300)
    if not item_id or not title or item.get("type") not in ("story", "job"):
        return None
    published = datetime.fromtimestamp(item["time"], tz=timezone.utc).date().isoformat() if item.get("time") else None
    discussion_url = f"https://news.ycombinator.com/item?id={item_id}"
    description = clean(item.get("text"))
    return {"id": f"hn_{item_id}", "name": title, "summary": description or title,
            "problem": description, "customer": "Hacker News community", "niche": "general",
            "stage": "unknown", "source": "hackernews", "url": discussion_url,
            "published_at": published, "text": f"{title}. {description}"}


def github_card(item: dict) -> dict | None:
    if not isinstance(item, dict):
        return None
    node_id = clean(item.get("node_id"), 80)
    name = clean(item.get("full_name"), 300)
    if not node_id or not name or not item.get("html_url"):
        return None
    summary = clean(item.get("description")) or f"Public GitHub repository: {name}"
    created = (item.get("created_at") or "")[:10] or None
    return {"id": f"gh_{node_id}", "name": name, "summary": summary,
            "problem": summary, "customer": "Developers", "niche": "developer tools",
            "stage": "public repository", "source": "github", "url": item["html_url"],
            "published_at": created, "text": f"{name}. {summary}"}


def producthunt_card(item: dict) -> dict | None:
    if not isinstance(item, dict):
        return None
    post_id = clean(str(item.get("id", "")), 80)
    name = clean(item.get("name"), 300)
    url = item.get("url")
    if not post_id or not name or not url:
        return None
    tagline = clean(item.get("tagline"), 1000)
    description = clean(item.get("description"))
    summary = tagline or description or name
    created = (item.get("createdAt") or "")[:10] or None
    return {"id": f"ph_{post_id}", "name": name, "summary": summary,
            "problem": description or tagline, "customer": "Product Hunt community",
            "niche": "general", "stage": "launched", "source": "producthunt",
            "url": url, "published_at": created, "text": f"{name}. {tagline}. {description}"}


def stackoverflow_card(item: dict) -> dict | None:
    """Turn a public Stack Overflow question into an attributed problem signal."""
    if not isinstance(item, dict):
        return None
    question_id = item.get("question_id")
    title = clean(item.get("title"), 300)
    url = item.get("link")
    if not question_id or not title or not url or not str(url).startswith("https://stackoverflow.com/questions/"):
        return None
    owner = item.get("owner") if isinstance(item.get("owner"), dict) else {}
    author = clean(owner.get("display_name"), 200) or "unknown author"
    tags = item.get("tags") if isinstance(item.get("tags"), list) else []
    niche = ", ".join(clean(str(tag), 80) for tag in tags[:5]) or "software development"
    created = item.get("creation_date")
    published = datetime.fromtimestamp(created, tz=timezone.utc).date().isoformat() if isinstance(created, (int, float)) else None
    # Keep the public post URL and author for CC BY-SA attribution; do not copy answer text.
    summary = f"{title} (question by {author}; Stack Overflow, CC BY-SA)"
    return {"id": f"so_{question_id}", "name": title, "summary": summary,
            "problem": title, "customer": "Developers", "niche": niche,
            "stage": "community-reported problem", "source": "stackoverflow", "url": url,
            "published_at": published, "text": f"{title}. Tags: {niche}. Author: {author}. Licensed CC BY-SA; source post: {url}"}


def fetch(client: httpx.Client, url: str):
    response = client.post(f"{TOOL_LAYER_URL}/fetch", json={"url": url})
    response.raise_for_status()
    return response.json()["data"]


def store(client: httpx.Client, card: dict) -> str:
    response = client.post(f"{KNOWLEDGE_URL}/cards", json=card)
    response.raise_for_status()
    return response.json()["status"]


def store_many(client: httpx.Client, cards: list[dict]) -> list[str]:
    response = client.post(f"{KNOWLEDGE_URL}/cards/bulk?embed=false", json=cards)
    response.raise_for_status()
    results = response.json().get("results", [])
    if len(results) != len(cards):
        raise ValueError("Knowledge service returned an incomplete bulk-ingest result")
    return [row["status"] for row in results]


def run(max_items: int = 100, query: str = "education", stackoverflow_items: int = 0,
        stackoverflow_start_page: int = 1) -> dict:
    sources = ["hackernews", "github"]
    if os.getenv("PRODUCT_HUNT_ENABLED", "false").lower() in {"1", "true", "yes"}:
        sources.append("producthunt")
    if stackoverflow_items > 0:
        sources.append("stackoverflow")
    metrics = {source: {"items_processed": 0, "added": 0, "duplicates": 0,
                        "dropped": 0, "errors": 0, "elapsed_seconds": 0.0}
               for source in sources}

    def record(source: str, status: str):
        metrics[source]["items_processed"] += 1
        if status in ("added", "duplicate"):
            metrics[source]["duplicates" if status == "duplicate" else "added"] += 1
        else:
            metrics[source]["dropped"] += 1

    with httpx.Client(timeout=30) as client:
        started = time.perf_counter()
        try:
            story_ids = fetch(client, "https://hacker-news.firebaseio.com/v0/topstories.json")[:max_items]
        except (httpx.HTTPError, KeyError, ValueError):
            story_ids = []
            metrics["hackernews"]["errors"] += 1
        for item_id in story_ids:
            try:
                raw = fetch(client, f"https://hacker-news.firebaseio.com/v0/item/{item_id}.json")
                card = hn_card(raw)
                if not card:
                    record("hackernews", "dropped")
                    continue
                record("hackernews", store(client, card))
            except (httpx.HTTPError, KeyError, ValueError):
                record("hackernews", "dropped")
                metrics["hackernews"]["errors"] += 1
        metrics["hackernews"]["elapsed_seconds"] = round(time.perf_counter() - started, 3)

        started = time.perf_counter()
        for page in range(1, min(5, (max_items + 99) // 100) + 1):
            encoded_query = httpx.QueryParams({"q": query, "sort": "updated", "per_page": min(max_items, 100), "page": page})
            endpoint = f"https://api.github.com/search/repositories?{encoded_query}"
            try:
                payload = fetch(client, endpoint)
                for raw in payload.get("items", []):
                    card = github_card(raw)
                    if not card:
                        record("github", "dropped")
                        continue
                    try:
                        record("github", store(client, card))
                    except httpx.HTTPError:
                        record("github", "dropped")
                        metrics["github"]["errors"] += 1
            except (httpx.HTTPError, KeyError, ValueError):
                metrics["github"]["errors"] += 1
                metrics["github"]["dropped"] += 1
        metrics["github"]["elapsed_seconds"] = round(time.perf_counter() - started, 3)

        if "producthunt" in metrics:
            started = time.perf_counter()
            graphql_query = "query($first: Int!, $after: String) { posts(first: $first, after: $after) { edges { node { id name tagline description url createdAt } } pageInfo { endCursor hasNextPage } } }"
            cursor = None
            for _ in range(min(10, (max_items + 49) // 50)):
                try:
                    response = client.post(f"{TOOL_LAYER_URL}/fetch", json={
                        "url": "https://api.producthunt.com/v2/api/graphql", "method": "POST",
                        "body": {"query": graphql_query, "variables": {"first": 50, "after": cursor}}})
                    response.raise_for_status()
                    tool_result = response.json()
                    if not isinstance(tool_result, dict):
                        raise ValueError("Tool layer returned an unexpected response")
                    response_data = tool_result.get("data", {})
                    if not isinstance(response_data, dict):
                        raise ValueError("Product Hunt returned an unexpected response")
                    if response_data.get("errors"):
                        raise ValueError("Product Hunt returned a GraphQL error")
                    graphql_data = response_data.get("data", {})
                    if not isinstance(graphql_data, dict):
                        raise ValueError("Product Hunt returned an unexpected GraphQL response")
                    payload = graphql_data.get("posts", {})
                    if not isinstance(payload, dict) or not isinstance(payload.get("edges", []), list):
                        raise ValueError("Product Hunt response did not contain post edges")
                except (httpx.HTTPError, KeyError, ValueError):
                    metrics["producthunt"]["errors"] += 1
                    metrics["producthunt"]["dropped"] += 1
                    break
                for edge in payload.get("edges", []):
                    card = producthunt_card(edge.get("node", {}) if isinstance(edge, dict) else {})
                    if not card:
                        record("producthunt", "dropped")
                        continue
                    try:
                        record("producthunt", store(client, card))
                    except httpx.HTTPError:
                        record("producthunt", "dropped")
                        metrics["producthunt"]["errors"] += 1
                page_info = payload.get("pageInfo", {})
                if not page_info.get("hasNextPage"):
                    break
                cursor = page_info.get("endCursor")
            metrics["producthunt"]["elapsed_seconds"] = round(time.perf_counter() - started, 3)

        if "stackoverflow" in metrics:
            started = time.perf_counter()
            pages = min(26 - stackoverflow_start_page, (stackoverflow_items + 99) // 100)
            for offset in range(max(0, pages)):
                page = stackoverflow_start_page + offset
                params = httpx.QueryParams({"site": "stackoverflow", "pagesize": min(100, stackoverflow_items - offset * 100),
                                            "page": page, "order": "desc", "sort": "creation", "filter": "default"})
                try:
                    payload = fetch(client, f"https://api.stackexchange.com/2.3/questions?{params}")
                    cards = [card for raw in payload.get("items", [])
                             if (card := stackoverflow_card(raw))]
                    dropped = len(payload.get("items", [])) - len(cards)
                    metrics["stackoverflow"]["dropped"] += dropped
                    metrics["stackoverflow"]["items_processed"] += dropped
                    try:
                        for status in store_many(client, cards):
                            record("stackoverflow", status)
                    except (httpx.HTTPError, ValueError):
                        metrics["stackoverflow"]["dropped"] += len(cards)
                        metrics["stackoverflow"]["items_processed"] += len(cards)
                        metrics["stackoverflow"]["errors"] += 1
                    if not payload.get("has_more", False):
                        break
                except (httpx.HTTPError, KeyError, ValueError, TypeError):
                    metrics["stackoverflow"]["errors"] += 1
                    metrics["stackoverflow"]["dropped"] += 1
                    break
            metrics["stackoverflow"]["elapsed_seconds"] = round(time.perf_counter() - started, 3)

    return {"sources": sources, "source_metrics": metrics,
            "added": sum(row["added"] for row in metrics.values()),
            "duplicates": sum(row["duplicates"] for row in metrics.values()),
            "dropped": sum(row["dropped"] for row in metrics.values())}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-items", type=int, default=100)
    parser.add_argument("--github-query", default=os.getenv("GITHUB_SEARCH_QUERY", "education"))
    parser.add_argument("--stackoverflow-items", type=int, default=0,
                        help="Read up to this many recent, attributed Stack Overflow questions (maximum 2500)")
    parser.add_argument("--stackoverflow-start-page", type=int, default=1,
                        help="Stack Exchange API page to start from (anonymous access permits pages 1 through 25)")
    args = parser.parse_args()
    print(json.dumps(run(max(1, min(args.max_items, 500)), args.github_query,
                         max(0, min(args.stackoverflow_items, 2500)),
                         max(1, min(args.stackoverflow_start_page, 25))), sort_keys=True))
