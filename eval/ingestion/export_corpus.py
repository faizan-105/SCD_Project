"""Export a portable, source-attributed JSONL snapshot of the M6 card store."""
import argparse
import json
import sqlite3
from pathlib import Path

FIELDS = (
    "id", "name", "summary", "problem", "customer", "niche", "stage",
    "source", "url", "published_at", "fetched_at", "text",
)

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", default="data/knowledge/knowledge.sqlite3")
    parser.add_argument("--output", default="eval/ingestion/corpus_snapshot_2026-12-06.jsonl")
    args = parser.parse_args()
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with sqlite3.connect(args.database) as db, output.open("w", encoding="utf-8", newline="\n") as stream:
        db.row_factory = sqlite3.Row
        rows = db.execute("SELECT " + ",".join(FIELDS) + " FROM cards ORDER BY source, id")
        for row in rows:
            stream.write(json.dumps({field: row[field] for field in FIELDS}, ensure_ascii=False) + "\n")
            count += 1
    print(f"Exported {count} cards to {output}")

if __name__ == "__main__":
    main()
