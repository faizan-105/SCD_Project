"""SQL access for gateway accounts, profiles, idea runs, and approvals."""
import json

from .database import connection


def ping():
    with connection() as db:
        db.execute("SELECT 1").fetchone()


def create_user(email: str, password_hash: str, created_at: str):
    with connection() as db:
        db.execute("INSERT INTO users VALUES (?,?,?,?)", (email, password_hash, None, created_at))
        db.commit()


def password_hash_for(email: str):
    with connection() as db:
        row = db.execute("SELECT password_hash FROM users WHERE email=?", (email,)).fetchone()
    return row["password_hash"] if row else None


def profile_for(email: str):
    with connection() as db:
        row = db.execute("SELECT profile_json FROM users WHERE email=?", (email,)).fetchone()
    return row["profile_json"] if row else None


def save_profile(email: str, profile_json: str):
    with connection() as db:
        db.execute("UPDATE users SET profile_json=? WHERE email=?", (profile_json, email))
        db.commit()


def get_run(email: str, run_id: str):
    with connection() as db:
        return db.execute("SELECT * FROM runs WHERE id=? AND user_email=?", (run_id, email)).fetchone()


def save_run(email: str, profile_json: str, result_json: str, idea: str,
             run_id: str, parent_id: str | None, created_at: str) -> int:
    with connection() as db:
        if parent_id:
            row = db.execute("SELECT MAX(version) FROM runs WHERE id=? OR parent_id=?",
                             (parent_id, parent_id)).fetchone()
            version = int(row[0] or 1) + 1
        else:
            version = 1
        db.execute("INSERT INTO runs VALUES (?,?,?,?,?,?,?,?)",
                   (run_id, email, idea, profile_json, result_json, version, parent_id, created_at))
        db.commit()
    return version


def update_run_result(email: str, run_id: str, result_json: str) -> int:
    with connection() as db:
        cursor = db.execute("UPDATE runs SET result_json=? WHERE id=? AND user_email=?",
                             (result_json, run_id, email))
        db.commit()
    return cursor.rowcount


def list_runs(email: str):
    with connection() as db:
        return db.execute("""SELECT id, idea, result_json, version, parent_id, created_at
            FROM runs WHERE user_email=? ORDER BY created_at DESC""", (email,)).fetchall()


def run_versions(email: str, root_id: str):
    with connection() as db:
        return db.execute("""WITH RECURSIVE chain(id, idea, result_json, version, parent_id, created_at) AS (
            SELECT id, idea, result_json, version, parent_id, created_at FROM runs WHERE id=? AND user_email=?
            UNION ALL
            SELECT r.id, r.idea, r.result_json, r.version, r.parent_id, r.created_at
            FROM runs r JOIN chain c ON r.parent_id=c.id WHERE r.user_email=?
        ) SELECT id, idea, result_json, version, created_at FROM chain ORDER BY version""",
                          (root_id, email, email)).fetchall()


def create_approval(approval_id: str, email: str, query: str, limit: int, count: int,
                    card_ids_json: str, max_cost: float, created_at: str):
    with connection() as db:
        db.execute("""INSERT INTO approval_requests
            (id,user_email,query,candidate_limit,candidate_count,card_ids_json,max_cost_usd,decision,status,created_at)
            VALUES (?,?,?,?,?,?,?,?,?,?)""",
                   (approval_id, email, query, limit, count, card_ids_json, max_cost,
                    "pending", "pending", created_at))
        db.commit()


def get_approval(email: str, approval_id: str):
    with connection() as db:
        return db.execute("SELECT * FROM approval_requests WHERE id=? AND user_email=?",
                          (approval_id, email)).fetchone()


def set_approval_state(approval_id: str, decision: str, status: str, *, pending_only: bool = False):
    condition = " AND status='pending'" if pending_only else ""
    with connection() as db:
        result = db.execute(f"UPDATE approval_requests SET decision=?,status=? WHERE id=?{condition}",
                            (decision, status, approval_id))
        db.commit()
        return result.rowcount


def clear_approval(approval_id: str, status: str | None = None):
    with connection() as db:
        if status:
            db.execute("UPDATE approval_requests SET status=?,query='',card_ids_json='[]' WHERE id=?",
                       (status, approval_id))
        else:
            db.execute("UPDATE approval_requests SET query='',card_ids_json='[]' WHERE id=?", (approval_id,))
        db.commit()
