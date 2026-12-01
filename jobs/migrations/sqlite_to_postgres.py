"""Copy gateway users and idea runs from SQLite into the PostgreSQL schema."""
import argparse
import os
import sqlite3
from pathlib import Path

from sqlalchemy import create_engine, text


SCHEMA = (
    "CREATE TABLE IF NOT EXISTS users (email TEXT PRIMARY KEY, password_hash TEXT NOT NULL, profile_json TEXT, created_at TEXT NOT NULL)",
    "CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, user_email TEXT NOT NULL, idea TEXT NOT NULL, profile_json TEXT NOT NULL, result_json TEXT NOT NULL, version INTEGER NOT NULL, parent_id TEXT, created_at TEXT NOT NULL)",
    "CREATE INDEX IF NOT EXISTS idx_runs_user_created ON runs(user_email, created_at DESC)",
)


def copy_rows(sqlite_path: Path, database_url: str) -> dict[str, int]:
    if not sqlite_path.is_file():
        raise FileNotFoundError(f"SQLite database does not exist: {sqlite_path}")
    if not database_url.startswith(("postgresql://", "postgresql+psycopg://")):
        raise ValueError("Destination must be a PostgreSQL SQLAlchemy URL")
    if database_url.startswith("postgresql://"):
        database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)
    with sqlite3.connect(sqlite_path) as source:
        source.row_factory = sqlite3.Row
        users = [dict(row) for row in source.execute("SELECT email,password_hash,profile_json,created_at FROM users")]
        runs = [dict(row) for row in source.execute("SELECT id,user_email,idea,profile_json,result_json,version,parent_id,created_at FROM runs")]
    engine = create_engine(database_url, pool_pre_ping=True)
    counts = {}
    with engine.begin() as target:
        for statement in SCHEMA:
            target.execute(text(statement))
        for table, rows, keys in (
            ("users", users, "email,password_hash,profile_json,created_at"),
            ("runs", runs, "id,user_email,idea,profile_json,result_json,version,parent_id,created_at"),
        ):
            if not rows:
                counts[table] = 0
                continue
            columns = keys.split(",")
            binds = ",".join(f":{column}" for column in columns)
            result = target.execute(text(f"INSERT INTO {table} ({keys}) VALUES ({binds}) ON CONFLICT DO NOTHING"), rows)
            counts[table] = result.rowcount
    engine.dispose()
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sqlite_path", type=Path)
    parser.add_argument("--database-url", default=os.getenv("DATABASE_URL", ""))
    args = parser.parse_args()
    if not args.database_url:
        parser.error("Pass --database-url or set DATABASE_URL")
    print(copy_rows(args.sqlite_path, args.database_url))


if __name__ == "__main__":
    main()
