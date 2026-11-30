"""Builders' keys: made on your machine, kept on your machine.

`branex key new` writes a random key to ~/.branex/key, readable only by you,
and prints its fingerprint (SHA-256). Only the fingerprint is ever shared:
BraneX keeps fingerprints, never keys."""
from __future__ import annotations

import hashlib
import os
import secrets
from pathlib import Path

KEY_FILE = Path(os.environ.get("BRANEX_KEY_FILE", Path.home() / ".branex" / "key"))


def fingerprint(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def current() -> str:
    """The key to use: BRANEX_KEY if set, else ~/.branex/key."""
    if os.environ.get("BRANEX_KEY"):
        return os.environ["BRANEX_KEY"].strip()
    try:
        return KEY_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def new(force: bool = False) -> tuple[bool, str]:
    if KEY_FILE.exists() and not force:
        return False, f"{KEY_FILE} exists already. Use --force to replace it (the old key stops working once its fingerprint is removed)"
    KEY_FILE.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(KEY_FILE.parent, 0o700)
    key = "bxk_" + secrets.token_hex(32)
    fd = os.open(KEY_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(key + "\n")
    return True, key
