"""Gateway business services; route handlers delegate persistence here."""
import json
import secrets
import hashlib
import hmac
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
import sqlite3

from . import repositories
from .models import Profile


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password: str, encoded: str) -> bool:
    try:
        salt_text, digest_text = encoded.split(":", 1)
        expected = bytes.fromhex(digest_text)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt_text), 310_000)
        return hmac.compare_digest(actual, expected)
    except ValueError:
        return False


def register_user(email: str, password: str):
    try:
        repositories.create_user(email, hash_password(password), datetime.now(timezone.utc).isoformat())
    except (sqlite3.IntegrityError, IntegrityError) as exc:
        raise HTTPException(status_code=409, detail="Account already exists") from exc


def authenticate_user(email: str, password: str):
    encoded = repositories.password_hash_for(email)
    if not encoded or not verify_password(password, encoded):
        raise HTTPException(status_code=401, detail="Email or password is incorrect")


def get_profile(email: str) -> Profile:
    profile_json = repositories.profile_for(email)
    if not profile_json:
        raise HTTPException(status_code=428, detail="Save a profile first")
    return Profile.model_validate_json(profile_json)


def update_profile(email: str, profile: Profile):
    repositories.save_profile(email, profile.model_dump_json())
    return {**profile.model_dump(), "available_hours": profile.available_hours}


def owned_run(email: str, run_id: str):
    row = repositories.get_run(email, run_id)
    if not row:
        raise HTTPException(status_code=404, detail="Idea run not found")
    return row, json.loads(row["result_json"])


def save_run(email: str, profile: Profile, result: dict, idea: str, parent_id: str | None = None):
    version = repositories.save_run(email, profile.model_dump_json(), json.dumps(result), idea,
                                    result["run_id"], parent_id, datetime.now(timezone.utc).isoformat())
    return {**result, "version": version, "parent_id": parent_id}


def update_run_result(email: str, run_id: str, result: dict):
    owned_run(email, run_id)
    if repositories.update_run_result(email, run_id, json.dumps(result)) != 1:
        raise HTTPException(status_code=404, detail="Idea run not found")


def list_runs(email: str):
    rows = repositories.list_runs(email)
    return [{"id": row["id"], "idea": row["idea"], "verdict": json.loads(row["result_json"])["verdict"],
             "version": row["version"], "parent_id": row["parent_id"], "created_at": row["created_at"]}
            for row in rows]


def versions(email: str, run_id: str):
    root, _ = owned_run(email, run_id)
    while root["parent_id"]:
        root, _ = owned_run(email, root["parent_id"])
    rows = repositories.run_versions(email, root["id"])
    return [{"id": row["id"], "idea": row["idea"], "verdict": json.loads(row["result_json"])["verdict"],
             "version": row["version"], "created_at": row["created_at"]} for row in rows]
