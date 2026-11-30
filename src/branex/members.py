"""Members: the Builder's own sign-in.

For a Brane whose ## MEMBERS says `secret: registered`, the member secret lives
on the Builder's machine in ~/.branex/<brane_id>.member-secret, and is sent
once, at deploy, over HTTPS with the Builder's key. `make_token` makes HS256
tokens with it: for testing, or for a Builder's own small backend.
Standard library only."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path


def secret_path(brane_id: str) -> Path:
    return Path(os.environ.get("BRANEX_KEY_FILE", Path.home() / ".branex" / "key")).parent / f"{brane_id}.member-secret"


def secret_for(brane_id: str, create: bool = False) -> str | None:
    p = secret_path(brane_id)
    if p.exists():
        return p.read_text(encoding="utf-8").strip()
    if not create:
        return None
    p.parent.mkdir(parents=True, exist_ok=True)
    s = secrets.token_hex(32)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(s + "\n")
    return s


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def make_token(secret: str, issuer: str, audience: str, sub: str, minutes: int = 60, extra: dict | None = None) -> str:
    now = int(time.time())
    claims = {"iss": issuer, "aud": audience, "sub": sub, "iat": now, "exp": now + minutes * 60, **(extra or {})}
    head = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    body = _b64(json.dumps(claims, separators=(",", ":")).encode())
    sig = hmac.new(secret.encode(), f"{head}.{body}".encode(), hashlib.sha256).digest()
    return f"{head}.{body}.{_b64(sig)}"
