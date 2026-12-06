# Retrieval evaluation

## Corpus and query set

The 2026-12-06 comparison uses the same `queries.jsonl` file and its existing relevance IDs in both retrieval modes. Both instances read copies of the same 1,581-card SQLite corpus: Stack Overflow (1,500), GitHub (50), and Hacker News (31). The hybrid database was backfilled to 1,581/1,581 `nomic-embed-text:latest` vectors. The FTS5 baseline used the identical corpus with embeddings disabled.

The query/relevance set was carried forward from the earlier exploratory pilot and was not independently re-reviewed against the expanded corpus for this run. Treat the numbers as an engineering comparison on these saved labels, not as an independent or representative benchmark.

## Results

| Mode | Cards indexed with vectors | Queries | Recall@5 | MRR@5 |
|---|---:|---:|---:|---:|
| Hybrid RRF + lexical rerank | 1,581/1,581 | 20 | 0.8750 | 0.8167 |
| FTS5 lexical rerank | 0/1,581 (vectors disabled) | 20 | 0.7250 | 0.7100 |

The earlier partial-index hybrid run (403/1,581 vectors) measured Recall@5 0.8750 and MRR@5 0.8417. Full backfill preserved recall while changing ranking on these queries; this small exploratory set is not enough to infer that full indexing generally lowers MRR.

## Reproduce

The evaluator calls the knowledge service's `/search` endpoint and reads `queries.jsonl`:

```powershell
$env:KNOWLEDGE_URL = 'http://localhost:8006'
python eval/retrieval/evaluate.py --queries eval/retrieval/queries.jsonl --k 5
```

Run once against the hybrid service and once against an otherwise identical FTS5-only service. Keep the corpus, query file, and k identical, and record the service retrieval mode from each response. For the 2026-12-06 run, the full per-query outputs are `results-2026-12-06-hybrid-full-index.json`, `results-2026-12-06-fts5.json`, and `results-2026-12-06-hybrid-partial-index.json`.
