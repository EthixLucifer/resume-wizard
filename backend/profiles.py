"""Profile selection is per tab. Only the hub and profile labels are shared."""

import hashlib
import hmac
import secrets
import time
from collections import deque
from threading import RLock
from uuid import uuid4

from fastapi import HTTPException, Request
from pydantic import BaseModel, SecretStr
from . import store
from .models import Template

DEMO = "ac4fdd15-55af-48af-a74e-1bfced092564"
sessions = {}
failures = {}
lock = RLock()


class Login(BaseModel):
    profile_id: str
    password: SecretStr = SecretStr("")


class ProfileWrite(Template):
    password: SecretStr | None = None


def public(row):
    return {k: v for k, v in row.items() if k != "password_hash"}


def label(row):
    return dict(
        id=row["id"],
        profile_name=row["profile_name"],
        locked=bool(row.get("password_hash")),
        sample=row["id"] == DEMO,
    )


def digest(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), 600000
    ).hex()


def current(request: Request):
    token = request.headers.get("x-wizard-session", "")
    if not token:
        return DEMO
    with lock:
        member, until = sessions.get(token, (None, 0))
        if until <= time.monotonic():
            sessions.pop(token, None)
            raise HTTPException(401, "Please reopen your profile.")
        return member


def check(request, profile_id):
    if current(request) != profile_id:
        raise HTTPException(403, "Switch to the correct profile first.")


def logout(request: Request):
    with lock:
        sessions.pop(request.headers.get("x-wizard-session", ""), None)
    return {"ok": True}


def revoke(pid):
    with lock:
        for token, (member, _) in list(sessions.items()):
            if member == pid:
                sessions.pop(token, None)


def issue(request, row):
    with lock:
        logout(request)
        now = time.monotonic()
        for key, (_, expiry) in list(sessions.items()):
            if expiry <= now:
                sessions.pop(key, None)
        token = secrets.token_urlsafe(32)
        sessions[token] = (row["id"], now + 12 * 3600)
    return dict(id=row["id"], token=token)


def login(request: Request, body: Login):
    with store.lock:
        rows = store.rows("resume_template", id=body.profile_id)
        if not rows:
            raise HTTPException(404, "Profile no longer available.")
        row = rows[0]
        saved = row.get("password_hash")
        if saved:
            now = time.monotonic()
            attempts = failures.setdefault(
                (body.profile_id, request.client.host if request.client else ""),
                deque(),
            )
            while attempts and attempts[0] < now - 60:
                attempts.popleft()
            if len(attempts) >= 6:
                raise HTTPException(429, "Please wait a minute before trying again.")
            salt, expected = saved.split(":")
            password = body.password.get_secret_value()
            if len(password) > 256 or not hmac.compare_digest(
                digest(password, salt), expected
            ):
                attempts.append(now)
                raise HTTPException(403, "Incorrect profile password.")
            attempts.clear()
        return issue(request, row)


def save(request: Request, p: ProfileWrite):
    with store.lock:
        profiles = store.rows("resume_template")
        existing = next((r for r in profiles if r["id"] == p.id), None)
        if existing:
            check(request, p.id)
        if any(
            r["profile_name"].casefold() == p.profile_name.casefold()
            and r["id"] != p.id
            for r in profiles
        ):
            raise HTTPException(409, "Choose a unique profile label.")
        row = p.model_dump(exclude={"password"})
        if not existing:
            row["id"] = str(uuid4())
        row["updated_at"] = store.now()
        row["password_hash"] = (existing or {}).get("password_hash")
        if p.password:
            if p.id == DEMO:
                raise HTTPException(422, "Create a personal profile to set a password.")
            password = p.password.get_secret_value()
            if len(password) < 8 or len(password) > 256:
                raise HTTPException(422, "Use 8–256 characters for your password.")
            salt = secrets.token_hex(16)
            row["password_hash"] = salt + ":" + digest(password, salt)
        store.put("resume_template", row)
        if p.password:
            revoke(row["id"])
        return issue(request, row)
