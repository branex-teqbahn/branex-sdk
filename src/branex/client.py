"""Talk to a BraneX host. Standard library only."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_HOST = "https://door.branex.cloud"


def host_url() -> str:
    return os.environ.get("BRANEX_HOST", DEFAULT_HOST).rstrip("/")


def plain_http(url: str) -> bool:
    """True for a plain http:// address off this machine and the LAN. BraneX answers only over
    HTTPS there, and a key or a member token must never travel unencrypted."""
    import ipaddress
    from urllib.parse import urlparse
    u = urlparse(url)
    if u.scheme != "http":
        return False
    host = (u.hostname or "").lower()
    if host == "localhost" or host.endswith(".local"):
        return False
    try:
        ip = ipaddress.ip_address(host)
        return not (ip.is_loopback or ip.is_private)
    except ValueError:
        return True


def call(method: str, path: str, body=None) -> tuple[int, dict]:
    if plain_http(host_url()):
        return 0, {"problems": [f"BraneX answers only over HTTPS: BRANEX_HOST is {host_url()}. Use https://, so your key "
                                "and any token never travel unencrypted. Nothing was sent"]}
    data = json.dumps(body).encode() if body is not None else None
    from . import __version__
    headers = {"Content-Type": "application/json",
               "User-Agent": f"branex-sdk/{__version__} (+https://branex.cloud)"}
    from .keys import current
    key = current()                                          # BRANEX_KEY, else ~/.branex/key
    if key:
        headers["x-branex-key"] = key
    req = urllib.request.Request(host_url() + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {"problems": [f"HTTP {e.code}"]}
    except (urllib.error.URLError, OSError) as e:
        return 0, {"problems": [f"cannot reach BraneX at {host_url()}: {getattr(e, 'reason', e)}"]}


def door(body: dict) -> tuple[int, dict]:
    """The one door. Every call is a message, and its type says what it is.
    A Brane waking up after a restart answers 503 for a few seconds: wait and ask again."""
    import time
    for wait in (1, 2, 3, 4, 5):
        code, out = call("POST", "/message", body)
        if code != 503 or "waking up" not in " ".join(out.get("problems", [])):
            return code, out
        time.sleep(wait)
    return code, out


def deploy(spec_path: Path, spec) -> tuple[int, dict]:
    rules = {}
    for r in spec.rules.values():
        f = spec_path.parent / r.fields.get("file", "")
        rules[r.name] = json.loads(f.read_text(encoding="utf-8"))
    body = {"type": "deploy", "spec": spec_path.read_text(encoding="utf-8"), "rules": rules}
    if spec.members.get("secret") == "registered":
        from .members import secret_for
        body["member_secret"] = secret_for(spec.brane_id, create=True)   # sent only at deploy, over HTTPS, with the Builder's key
    return door(body)


def session(brane: str, sender: str) -> tuple[int, dict]:
    """Bind a sender once. Later messages carry only the session."""
    return door({"type": "session", "brane": brane, "sender": sender})


def _with_session(brane: str, sender: str, body: dict) -> tuple[int, dict]:
    token = os.environ.get("BRANEX_MEMBER_TOKEN", "").strip()
    if token:   # a member: the sender comes from the token, never from here
        code, s = door({"type": "session", "brane": brane, "token": token})
    else:
        code, s = session(brane, sender)
    if code != 200:
        return code, s
    return door({"brane": brane, "session_id": s["session_id"], **body})


def send(brane: str, sender: str, kind: str, fields: dict) -> tuple[int, dict]:
    return _with_session(brane, sender, {"type": "message", "kind": kind, "fields": fields})


def say(brane: str, sender: str, to: str, text: str, as_agent: str = "") -> tuple[int, dict]:
    """A chat line, through the membrane: to the room, an agent, a person, or a sender's own line."""
    body = {"type": "say", "to": to, "text": text}
    if as_agent:
        body["as"] = as_agent
    return _with_session(brane, sender, body)


def chat(brane: str, sender: str, with_: str = "", since: int = 0) -> tuple[int, dict]:
    """The chat this sender may read: their own lines, the agents they hold, and the room if they are in it."""
    return _with_session(brane, sender, {"type": "chat", "with": with_, "since": since})


def journal(brane: str, since: int = 0) -> tuple[int, dict]:
    return door({"type": "journal", "brane": brane, "since": since})


def recall(brane: str, sender: str, graph: str, question: str, k: int = 5) -> tuple[int, dict]:
    return _with_session(brane, sender, {"type": "recall", "graph": graph, "question": question, "k": k})


def report(brane: str, sender: str, name: str, cap: int = 100) -> tuple[int, dict]:
    return _with_session(brane, sender, {"type": "report", "report": name, "cap": cap})


def insight(scope: str = "mine", days: int = 30) -> tuple[int, dict]:
    """Who, where, when and what: your own Branes, or with an admin key, every Brane."""
    return door({"type": "insight", "scope": scope, "days": days})


def constants(brane: str, changes: dict | None = None) -> tuple[int, dict]:
    """The Builder's business constants: read them, or change some. Builder's key only."""
    body = {"type": "constants", "brane": brane}
    if changes:
        body["set"] = changes
    return door(body)
