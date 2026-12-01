"""Measure Recall@k and MRR for a hand-labeled M6 retrieval query set."""
import argparse
import json
import os
from pathlib import Path

import httpx

KB_URL = os.getenv("KNOWLEDGE_URL", "http://localhost:8006").rstrip("/")
DEFAULT_QUERIES = Path(__file__).with_name("queries.jsonl")


def read_queries(path: Path) -> list[dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if len(rows) < 20:
        raise ValueError(f"Retrieval evaluation requires at least 20 queries; found {len(rows)}")
    for index, row in enumerate(rows, start=1):
        if not isinstance(row.get("query"), str) or not row["query"].strip():
            raise ValueError(f"Query {index} needs a non-empty query string")
        if not isinstance(row.get("relevant_card_ids"), list) or not row["relevant_card_ids"]:
            raise ValueError(f"Query {index} needs hand-checked relevant_card_ids before evaluation")
    return rows


def evaluate(rows: list[dict], k: int) -> dict:
    results = []
    with httpx.Client(timeout=30) as client:
        for row in rows:
            params = {key: row[key] for key in ("source", "niche", "since") if row.get(key)}
            params.update({"q": row["query"], "limit": 50})
            response = client.get(f"{KB_URL}/search", params=params)
            response.raise_for_status()
            ranked = response.json().get("results", [])
            relevant = set(row["relevant_card_ids"])
            top_k = ranked[:k]
            found = [item["card_id"] for item in top_k if item.get("card_id") in relevant]
            reciprocal_rank = next((1 / rank for rank, item in enumerate(ranked[:k], start=1)
                                    if item.get("card_id") in relevant), 0.0)
            results.append({"query": row["query"], "retrieval": response.json().get("retrieval", "unknown"),
                            "relevant_count": len(relevant),
                            "relevant_retrieved_at_k": len(set(found)),
                            "recall_at_k": len(set(found)) / len(relevant),
                            "reciprocal_rank_at_k": reciprocal_rank,
                            "top_card_ids": [item["card_id"] for item in top_k]})
    count = len(results)
    return {"retrieval_modes": sorted({row["retrieval"] for row in results}), "queries": count, "k": k,
            "recall_at_k": round(sum(row["recall_at_k"] for row in results) / count, 4),
            "mrr_at_k": round(sum(row["reciprocal_rank_at_k"] for row in results) / count, 4),
            "results": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--queries", type=Path, default=DEFAULT_QUERIES)
    parser.add_argument("--k", type=int, default=5)
    args = parser.parse_args()
    if not 1 <= args.k <= 50:
        parser.error("--k must be between 1 and 50")
    print(json.dumps(evaluate(read_queries(args.queries), args.k), indent=2))
