# Corpus snapshot and provenance

The file corpus_snapshot_2026-12-06.jsonl is a portable snapshot exported from the persistent M6 SQLite store on 2026-12-06. It contains the source-linked card fields used by M6, but excludes database internals and embedding vectors.

The export contains 1,581 cards: 1,500 Stack Overflow, 50 GitHub, and 31 Hacker News. Stack Overflow cards contain only question titles and metadata, plus the author's display name and original post URL; answer bodies were not copied. Stack Exchange user contributions are licensed under CC BY-SA; the author and canonical link are retained for attribution. GitHub and Hacker News records retain their canonical source URLs.

Regenerate from the current local Compose store with:

    python eval/ingestion/export_corpus.py

Measured collection output is recorded in run-2026-12-06.json. Counts in the live service /stats response are the source of truth if the JSONL snapshot is regenerated later.
