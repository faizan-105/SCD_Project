"""Gateway database connections and schema initialization."""
import os
import re
import sqlite3
from contextlib import contextmanager

from sqlalchemy import create_engine, text

DB_PATH = os.getenv("GATEWAY_DB", "/data/gateway.sqlite3")
DATABASE_URL = os.getenv("DATABASE_URL", "")
_pg_engine = None


def configure(db_path: str | None = None, database_url: str | None = None):
    """Set the connection target; useful for isolated local SQLite runs and tests."""
    global DB_PATH, DATABASE_URL, _pg_engine
    if db_path is not None:
        DB_PATH = db_path
    if database_url is not None and (database_url != DATABASE_URL or (database_url and _pg_engine is None)):
        if _pg_engine is not None:
            _pg_engine.dispose()
        DATABASE_URL = database_url
        _pg_engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=5, max_overflow=5) if DATABASE_URL else None


class CompatRow:
    """Support SQLite-style numeric and named row indexing with PostgreSQL."""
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


@contextmanager
def connection():
    if _pg_engine:
        with _pg_engine.connect() as conn:
            yield PostgresCompatConnection(conn)
        return
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    try:
        yield db
    finally:
        db.close()


def initialize():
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
    with connection() as db:
        if _pg_engine:
            for statement in schema.split(";"):
                if statement.strip():
                    db.execute(statement)
        else:
            db.executescript(schema)
        db.commit()
