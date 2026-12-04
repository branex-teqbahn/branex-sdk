"""The branex command."""
from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path

from . import __version__
from .spec import check

STARTER = """## FLOW
name: {title}
desc: |
  What this Brane does, in a sentence or two.
brane_id: {slug}

## POD
commissioner: {title}
domain: Your domain
acceptance_test: |
  A visitor says hello, and the Brane remembers them.

## MEMBRANE
customer:*   may send  Hello

## MESSAGES
message: Hello
fields: text: text

## GRAPHS
graph: visitors
label: Visitors
description: |
  One memory for each message a visitor sends: who they are and what they said.

## AGENTS
agent: greeter
role: worker
accepts: Hello
writes: visitors
on Hello: keep hellos by text, remember visitors

## NOTES
note: owner_is_sender
text: A message belongs to whoever sent it, never to what it claims.
"""

LATER = {}


CURRENCY = {}


def currency_of(brane: str) -> str | None:
    """The Brane's currency, asked once, and only when a line holds money. None if it can't be read."""
    if brane not in CURRENCY:
        from . import client
        try:
            code, body = client.constants(brane)
            CURRENCY[brane] = body.get("currency") if code == 200 and isinstance(body, dict) else None
        except Exception:
            CURRENCY[brane] = None
    return CURRENCY[brane]


def show(line: dict, brane: str | None = None) -> str:
    from .constants import fields_text, is_money
    seq, frm, to = line.get("seq", 0), line.get("from", ""), line.get("to") or ""
    kind, dec, why = line.get("kind", ""), line.get("decision", ""), line.get("reason", "")
    f = line.get("fields") or {}
    cur = currency_of(brane) if brane and any(is_money(k) for k in f) else None
    fields = fields_text(f, cur)
    if kind == "Say" and dec == "accepted":
        # a chat line: who said it (as the agent they hold), on whose line, and what
        f = line.get("fields") or {}
        who = f"{frm} as {f['as']}" if f.get("as") else frm
        where = "the room" if f.get("party") == "room" else (f"{f.get('party')}'s line with {f.get('with')}")
        return f"#{seq:02}  {who} in {where}: {f.get('text', '')}"
    if dec == "erased":
        # a line whose person asked to be erased: its place stays, who and what are gone
        return f"#{seq:02}  {'(erased)':<14} -> {to:<12} {kind:<10} ERASED at the request of the person it was about (#{line.get('erased_by', '?')})"
    head = f"#{seq:02}  {frm:<14} -> {to:<12} {kind:<10}"
    if dec == "accepted":
        return f"{head} {fields}"
    # a refusal names the message it was about: its fields first, then why
    return f"{head} {dec.upper()}" + (f" ({fields})" if fields else "") + f": {why}"


def problems_out(body: dict) -> None:
    for pr in body.get("problems", []) or [body]:
        print(f"  {pr}")


def cmd_deploy(path: str) -> int:
    from . import client
    p = Path(path)
    if not p.is_file():
        print(f"branex: no file {path}")
        return 2
    spec, problems = load(p)
    if problems:
        for pr in problems:
            print(f"{p.name}: {pr}")
        print("\nNot deployed. Fix these first (branex check shows them too).")
        return 1
    code, body = client.deploy(p, spec)
    if code != 200:
        print(f"BraneX refused the deploy ({code or 'no connection'}):")
        problems_out(body)
        if code == 403 and "Branes per key" in " ".join(map(str, body.get("problems", []))):
            print("  Retiring keeps a Brane on BraneX's shelf, journal and all: branex restore <brane> brings it back later.")
        return 1
    print(f"{body['brane']} is alive{' (updated, state kept)' if body.get('redeploy') else ''}. Its one door: {client.host_url()}{body['door']}")
    print(f"  agents  {', '.join(body.get('agents', []))}")
    for r in body.get("rules", []):
        print(f"  rule    {r}")
    return 0


def parse_value(v: str):
    if v.lstrip("-").isdigit():
        return int(v)
    if v in ("true", "false"):
        return v == "true"
    return v


def cmd_send(brane: str, sender: str, kind: str, pairs: list) -> int:
    from . import client
    fields = {}
    for pair in pairs:
        if "=" not in pair:
            print(f"branex: '{pair}' should read field=value")
            return 2
        k, v = pair.split("=", 1)
        fields[k] = parse_value(v)
    code, body = client.send(brane, sender, kind, fields)
    if code != 200:
        print(f"not sent ({code or 'no connection'}):")
        problems_out(body)
        return 1
    print(show(body, brane))
    if body.get("decision") != "accepted":
        return 1
    turned = False
    for line in follow(brane, body, lambda l: print("  then " + show(l, brane))):
        turned = turned or line.get("decision") in ("refused", "held")
    return 1 if turned else 0


def follow(brane: str, body: dict, each=None) -> list:
    """What happened next inside the Brane: the agents' sends, and any gate that refused or figure that held.
    Lines are read until the Brane has been quiet a moment; a message whose agent asks the decision model
    first waits for that answer (the reply says "asking")."""
    import time
    from . import client
    seen, got = body.get("seq", 0), []
    start = last = time.monotonic()
    first_wait = 25.0 if body.get("asking") else 0.4
    time.sleep(0.3)
    while True:
        code, j = client.journal(brane, seen)
        new = j.get("journal", []) if code == 200 else []
        for line in new:
            got.append(line)
            if each:
                each(line)
            seen = max(seen, line.get("seq", seen))
        now = time.monotonic()
        if new:
            last = now
        quiet = now - last
        if (seen == body.get("seq", 0) and quiet > first_wait) or (seen != body.get("seq", 0) and quiet > 0.8) or now - start > 30:
            return got
        time.sleep(0.25)


RECALL_CLOSE, RECALL_RELATED, RECALL_STANDS_OUT = 0.6, 0.4, 0.12
PRICE_Q = re.compile(r"\b(price|prices|cost|costs|how much)\b", re.I)
COUNT_Q = re.compile(r"\b(how many|count|list|every|total|totals|sum|average|takings|revenue|all (the|my|our))\b", re.I)


def cutoffs(body: dict) -> tuple:
    """What a score means depends on the memory model, so the host says, with every recall. Today's values otherwise."""
    c = body.get("cutoffs") or {}
    try:
        return float(c.get("close", RECALL_CLOSE)), float(c.get("related", RECALL_RELATED)), float(c.get("stands_out", RECALL_STANDS_OUT))
    except (TypeError, ValueError):
        return RECALL_CLOSE, RECALL_RELATED, RECALL_STANDS_OUT


def closeness(score: float, close: float = RECALL_CLOSE, related: float = RECALL_RELATED) -> str:
    return "close" if score >= close else "related" if score >= related else "distant"


def recall_steer(question: str, brane: str) -> str:
    """Recall finds what was said, by meaning. A question that asks for a price, or a count, a list or a total,
    is pointed to Constants or to a report, which answer exactly."""
    if PRICE_Q.search(question):
        return f"Prices aren't memories: branex constants {brane} shows them."
    if COUNT_Q.search(question):
        return f"For a count, a list or a total, a report answers exactly: branex report {brane} <sender> <report>."
    return ""


def cmd_recall(brane: str, sender: str, graph: str, question: str, k: int, everything: bool = False) -> int:
    from . import client
    code, body = client.recall(brane, sender, graph, question, k)
    if code != 200:
        print(f"no recall ({code or 'no connection'}):")
        problems_out(body)
        return 1
    if body.get("decision") == "refused":
        print(show(body, brane))
        return 1
    mems = body.get("memories", [])
    close, related, stands_out = cutoffs(body)
    from .constants import fields_text, is_money
    steer = recall_steer(question, brane)
    if steer:
        print(steer + "\n")
    ready = body.get("ready")
    if ready:
        print(f"{graph} is still being read by its memory model: {ready.get('memories')} of {ready.get('of')} memories ready, "
              "so some may not show yet. Ask again in a moment.\n")
    judged = bool(mems) and all("closeness" in m for m in mems)
    if judged:
        # the host judges each answer against its own graph, by the rule measured for its memory model
        word_of = lambda m: m["closeness"]
        lone = mems[0]["closeness"] == "best"
        near = [m for m in mems if everything or m["closeness"] != "distant"]
    else:
        # an older host: a score is a scale, not a verdict. With nothing related, one memory clearly ahead is the best match
        word_of = lambda m: closeness(m.get("score", 0), close, related)
        near = [m for m in mems if everything or m.get("score", 0) >= related]
        lone = bool(not near and mems and (len(mems) == 1 or mems[0].get("score", 0) - mems[1].get("score", 0) >= stands_out))
        if lone:
            near = mems[:1]
    far = len(mems) - len(near)
    groups = {}
    for m in near:
        groups.setdefault(m.get("memory", {}).get("sender", ""), []).append(m)
    if mems and not near:
        print(f"Nothing close to that in {graph}. Try other words, or ask about someone by name.")
    if lone:
        print(f"Nothing close to that in {graph}, but one memory stands out from the rest:")
    for who, ms in groups.items():
        print(f"{who}  {len(ms)} {'memory' if len(ms) == 1 else 'memories'}, {'the best match, though not close' if lone and ms[0] is mems[0] else word_of(ms[0])}")
        for m in ms:
            r = m.get("memory", {})
            rf = r.get("fields") or {}
            fields = fields_text(rf, currency_of(brane) if any(is_money(f) for f in rf) else None)
            word = "best" if lone and m is mems[0] else word_of(m)
            print(f"  {word:<8} {m.get('score', 0):.3f}  {r.get('kind', ''):<8} {fields}")
    tail = f", {far} distant left out (--all shows them)" if far else ""
    print(f"\n{len(near)} {'memory' if len(near) == 1 else 'memories'} from {graph}, closest in meaning first{tail} (journaled as #{body.get('seq')})")
    return 0


def cmd_report(brane: str, sender: str, name: str, cap: int) -> int:
    from . import client
    code, body = client.report(brane, sender, name, cap)
    if code != 200:
        print(f"no report ({code or 'no connection'}):")
        problems_out(body)
        return 1
    if body.get("decision") == "refused":
        print(show(body, brane))
        return 1
    res = body.get("result", {})
    cols, rows = res.get("fields", []), res.get("rows", [])
    # a report that names its currency shows its amounts as money: 242.00, not 242.0
    money = "currency" in cols
    cells = [[("" if v is None else f"{v:.2f}" if money and isinstance(v, float) else str(v)) for v in r] for r in rows]
    widths = [max([len(c)] + [len(r[i]) for r in cells]) for i, c in enumerate(cols)]
    print("  ".join(c.ljust(w) for c, w in zip(cols, widths)))
    print("  ".join("-" * w for w in widths))
    for r in cells:
        print("  ".join(v.ljust(w) for v, w in zip(r, widths)))
    print(f"\n{len(rows)} row{'s' if len(rows) != 1 else ''}{' (more not shown)' if res.get('more') else ''}, {res.get('ms', 0)} ms (journaled as #{body.get('seq')})")
    return 0


def cmd_simulate(path: str, dataset: str) -> int:
    from .simulate import make
    p = Path(path)
    if not p.is_file():
        print(f"branex: no file {path}")
        return 2
    spec, problems = load(p)
    if problems:
        for pr in problems:
            print(f"{p.name}: {pr}")
        return 1
    return make(p, spec, dataset)


def cmd_ontology(path: str, export: str, declared_only: bool, out: str) -> int:
    from .ontology import make
    p = Path(path)
    if not p.is_file():
        print(f"branex: no file {path}")
        return 2
    spec, problems = load(p)
    if problems:
        for pr in problems:
            print(f"{p.name}: {pr}")
        return 1
    return make(p, spec, export, declared_only, out)


def cmd_guide(path: str, samples: str, live: bool, out: str) -> int:
    from .guide import make
    p = Path(path)
    if not p.is_file():
        print(f"branex: no file {path}")
        return 2
    spec, problems = load(p)
    if problems:
        for pr in problems:
            print(f"{p.name}: {pr}")
        return 1
    return make(p, spec, samples, live, out)


def cmd_ui(path: str, out: str, show: bool = True) -> int:
    from . import client
    from .ui import render
    p = Path(path)
    if not p.is_file():
        print(f"branex: no file {path}")
        return 2
    spec, problems = load(p)
    if problems:
        for pr in problems:
            print(f"{p.name}: {pr}")
        print("\nNo frontend written. Fix these first.")
        return 1
    target = Path(out) if out else p.parent / f"{spec.brane_id}.html"
    # the page's Ontology button opens <brane>-ontology/ontology.html beside the spec. If there isn't one yet,
    # write the declared layer now; branex simulate or branex ontology fill in what the journal shows.
    onto = p.parent / f"{spec.brane_id}-ontology" / "ontology.html"
    wrote_onto = False
    if not onto.is_file():
        import contextlib
        import io
        from . import ontology
        with contextlib.redirect_stdout(io.StringIO()):
            ontology.make(p, spec, "", True, "")
        wrote_onto = onto.is_file()
    rel = os.path.relpath(onto, target.resolve().parent if target.parent != Path("") else Path(".")).replace(os.sep, "/")
    story = None
    ds = p.parent / "dataset.json"
    if ds.is_file():
        import json
        from .guide import check_steps
        try:
            data = json.loads(ds.read_text(encoding="utf-8"))
            if not check_steps(spec, data.get("steps", [])):
                story = {"about": data.get("about", ""), "steps": data.get("steps", [])}
        except ValueError:
            pass
    target.write_text(render(spec, client.host_url(), rel, story), encoding="utf-8")
    opener = {"darwin": "open", "win32": "start \"\""}.get(sys.platform, "xdg-open")
    from .keys import current
    key = current()
    opened = False
    if show and sys.stdout.isatty():
        try:
            opened = _open_with_key(target, key)
        except Exception:
            opened = False
    if opened:
        print(f"{spec.brane_id}'s page is open in your browser" + (", with your key from ~/.branex/key already in it." if key else ".") + "\n")
        if story:
            print(f"  Press Play its story: {len(story['steps'])} steps, each message moving through the door.")
        print(f"  To open it again later: {opener} {target}")
        if key:
            print("  Your browser keeps your key for every Brane's page. If a page ever asks for it, run branex ui again.")
    else:
        print(f"{spec.brane_id}'s page is ready.\n")
        print(f"  1. Open it, {opener} {target}, and put your key from ~/.branex/key in the Key box")
        print("     (branex ui in your terminal, without --no-open, opens it with your key already in it)")
        if story:
            print(f"  2. Press Play its story: {len(story['steps'])} steps, each message moving through the door")
    if not key:
        print("\n  You have no Builder's key yet: branex key new --name <you>, then ask for early access (see the README)")
    print(f"\nThe page talks to {client.host_url()} through messages only. Its Ontology button opens {onto}"
          + (", written now from the spec" if wrote_onto else ""))
    return 0


def _open_with_key(page, key):
    """Open a Brane's page in the browser with the Builder's key already in it.

    A browser opening a local file drops anything after # on some systems (macOS among them), so the key can't
    ride on the page's own address. Instead a one-time opener, in a folder only this user can read, sends the
    browser on to the page with the key after #; the page keeps the key and takes it out of its address at once.
    The opener is deleted half a minute later, by a small process of its own, so this command doesn't wait."""
    import json, os, subprocess, tempfile, webbrowser
    url = page.resolve().as_uri()
    if not key.startswith("bxk_"):
        return webbrowser.open(url)
    folder = tempfile.mkdtemp(prefix="branex-open-")            # readable by this user only
    opener = os.path.join(folder, "open.html")
    fd = os.open(opener, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write("<!doctype html><meta charset=\"utf-8\"><title>Opening your Brane</title>"
                f"<script>location.replace({json.dumps(url + '#key=' + key)})</script>")
    tidy = ("import os, shutil, sys, time\ntime.sleep(30)\n"
            "shutil.rmtree(sys.argv[1], ignore_errors=True)")
    extra = {"creationflags": 0x00000008} if os.name == "nt" else {"start_new_session": True}   # outlives this command
    subprocess.Popen([sys.executable, "-c", tidy, folder], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, close_fds=True, **extra)
    return webbrowser.open(Path(opener).as_uri())


EARLY_ACCESS = "https://github.com/branex-teqbahn/branex-sdk/issues/new?template=early-access.md"


def cmd_key(action: str, name: str, force: bool) -> int:
    from . import keys
    name_file = keys.KEY_FILE.parent / "name"
    if not name:
        try:
            name = name_file.read_text(encoding="utf-8").strip()
        except OSError:
            name = ""
    if action == "new":
        ok, out = keys.new(force)
        if not ok:
            print(f"branex: {out}")
            return 1
        if name:
            name_file.write_text(name + "\n", encoding="utf-8")
        print(f"Your key is in {keys.KEY_FILE}, readable only by you. Keep it there.")
        print("To ask for early access, open an issue with only this line in it:\n")
        print(f"  {name or 'yourname'} {keys.fingerprint(out)}\n")
        print(f"  {EARLY_ACCESS}\n")
        print("That is the key's fingerprint, a one-way hash: it can check your key, never become it. The key itself stays in that file, and goes only to BraneX's door, over HTTPS, with each call.")
        return 0
    k = keys.current()
    if not k:
        print(f"branex: no key. Make one with: branex key new --name yourname")
        return 1
    print(f"{name or 'yourname'} {keys.fingerprint(k)}")
    return 0


def cmd_member_token(path: str, sub: str, role: str, minutes: int) -> int:
    from .members import make_token, secret_for
    p = Path(path)
    spec, problems = load(p) if p.is_file() else (None, [f"no file {path}"])
    if problems:
        for pr in problems:
            print(f"branex: {pr}")
        return 1
    m = spec.members
    if m.get("secret") != "registered":
        print("branex: member-token makes HS256 tokens, for a Brane whose ## MEMBERS says secret: registered."
              " With jwks:, tokens come from your sign-in service")
        return 1
    secret = secret_for(spec.brane_id)
    if not secret:
        print(f"branex: no member secret yet. Deploy {spec.brane_id} once, and one is made and registered")
        return 1
    extra = {}
    if role:
        claim = m.get("roles", "").strip()[len("claim "):].split(",")[0].strip() if m.get("roles") else ""
        if not claim:
            print("branex: --role needs ## MEMBERS roles: to name the claim, for example: claim role, admin -> owner")
            return 1
        extra[claim] = role
    print(make_token(secret, m["issuer"], m["audience"], sub, minutes, extra))
    return 0


INSIGHT_ORDER = [
    ("host", "The host (admin)"), ("usage", "Each Brane, against its limits"),
    ("hints", "What to look at"), ("never_reached", "Never reached"),
    ("who_builders", "Who: Builders"), ("who_branes", "Who: Branes"),
    ("where_countries", "Where: countries"), ("where_clients", "Where: clients"), ("where_ips", "Where: addresses"),
    ("when_days", "When: by day (UTC)"), ("what_types", "What: message types"), ("what_kinds", "What: kinds in the journals"),
    ("deploys", "Deploys"), ("time_to_alive", "Time to alive (minutes)"),
    ("stumbles_door", "Stumbles at the door"), ("stumbles_journal", "Stumbles in the journals"), ("slow", "Slow reports and recalls"),
]


def table_out(rows: list, cols: list | None = None) -> None:
    if not rows:
        print("  nothing yet")
        return
    cols = cols or list(rows[0].keys())
    cell = lambda v: ", ".join(map(str, v)) if isinstance(v, list) else ("" if v is None else str(v))
    cells = [[cell(r.get(c)) for c in cols] for r in rows]
    widths = [min(60, max([len(c)] + [len(r[i]) for r in cells])) for i, c in enumerate(cols)]
    print("  " + "  ".join(c.replace("_", " ").ljust(w) for c, w in zip(cols, widths)))
    for r in cells:
        print("  " + "  ".join(v[:w].ljust(w) for v, w in zip(r, widths)))


def cmd_insight(everything: bool, days: int, page: str) -> int:
    from . import client
    if page:
        from .ui import render_insight
        Path(page).write_text(render_insight(client.host_url()), encoding="utf-8")
        print(f"wrote {page}. Open it in a browser and enter your key: it asks BraneX with an insight message")
        return 0
    code, body = client.insight("all" if everything else "mine", days)
    if code != 200:
        print(f"no insight ({code or 'no connection'}):")
        problems_out(body)
        return 1
    ins = body.get("insight", {})
    print(f"BraneX insight: {body.get('scope')}, last {body.get('days')} days")
    for key, title in INSIGHT_ORDER:
        if key not in ins:
            continue
        print(f"\n{title}")
        if key == "hints":
            for h in ins[key] or []:
                print(f"  [{h.get('brane')}] {h.get('hint')}")
            if not ins[key]:
                print("  nothing yet")
        else:
            table_out(ins[key], (ins.get("columns") or {}).get(key))
    return 0


def cmd_constants(brane: str, pairs: list) -> int:
    from . import client
    changes = {}
    for p in pairs:
        if "=" not in p:
            print(f"branex: {p} should read name=value, for example price.rye=7.00, or price.rye=default for the spec's value")
            return 2
        k, v = p.split("=", 1)
        changes[k] = v
    code, body = client.constants(brane, None)
    if code == 200 and changes:
        # a bare amount takes the Brane's currency: price.rye=7.00 means 7.00 USD
        kinds = {r["name"]: r for r in body.get("constants", [])}
        for k, v in changes.items():
            r = kinds.get(k)
            if r and v.strip().lower() == "default":
                # back to the spec's value: what it holds by default, or its value if it was never changed
                changes[k] = v = (r.get("default") if r.get("changed") else r.get("value")) or r.get("value")
            if r and r.get("kind") == "money" and re.match(r"^-?\d+(\.\d+)?$", v.strip()):
                changes[k] = f"{v.strip()} {r.get('unit')}"
        code, body = client.constants(brane, changes)
    if code != 200:
        print(f"no constants ({code or 'no connection'}):")
        problems_out(body)
        return 1
    if body.get("seq"):
        print(f"changed, journaled as #{body['seq']}. Used from the next message on\n")
    rows = [{"name": r["name"], "value": r["value"], "kind": r["kind"],
             "default": "" if not r.get("changed") else r.get("default") or ""} for r in body.get("constants", [])]
    table_out(rows)
    print(f"\ncurrency {body.get('currency') or 'none'}. A changed constant shows its spec default")
    return 0


def cmd_retire(brane: str, yes: bool) -> int:
    from . import client
    if not yes:
        print(f"Retiring {brane} stops it, and BraneX keeps it, journal and all, on its retired shelf. Its brane_id is")
        print(f"free again and your key may deploy another Brane. branex restore {brane} brings it back as it was.")
        print(f"To go ahead:\n\n  branex retire {brane} --yes")
        return 2
    code, body = client.door({"type": "retire", "brane": brane})
    if code != 200:
        print(f"not retired ({code or 'no connection'}):")
        problems_out(body)
        return 1
    when = ""
    stamp = str(body.get("kept_in") or "").rsplit("-", 1)[-1]
    if stamp.isdigit():
        import datetime
        when = datetime.datetime.fromtimestamp(int(stamp)).strftime(", %d %b %Y %H:%M")
    print(f"{brane} is retired, and kept on BraneX's retired shelf{when}. Your key may deploy another Brane now.")
    print(f"To bring it back, journal and all: branex restore {brane}")
    return 0


def cmd_say(brane: str, sender: str, to: str, words: list, as_agent: str) -> int:
    """A chat line through the membrane. ## PEOPLE says who may talk with whom; no rule ever reads it."""
    from . import client
    text = " ".join(words).strip()
    if not text:
        print("branex: say what? branex say <brane> <sender> <to> <words...>")
        return 2
    code, body = client.say(brane, sender, to, text, as_agent)
    if code != 200:
        print(f"not said ({code or 'no connection'}):")
        problems_out(body)
        return 1
    print(show(body, brane))
    return 0 if body.get("decision") == "accepted" else 1


def cmd_chat(brane: str, sender: str, with_: str, since: int) -> int:
    """The chat a sender may read, conversation by conversation, oldest first."""
    from . import client
    code, body = client.chat(brane, sender, with_, since)
    if code != 200:
        print(f"could not read ({code or 'no connection'}):")
        problems_out(body)
        return 1
    lines = body.get("chat", [])
    if not lines:
        print(f"{sender} has nothing to read in {brane}'s chat" + (f" with {with_}" if with_ else "") + ".")
        return 0
    talks = {}
    for l in lines:
        talks.setdefault((l.get("party"), l.get("with")), []).append(l)
    for (party, w), ls in talks.items():
        print("the room" if party == "room" else f"{party} with {w}")
        for l in ls:
            who = f"{l.get('from')} as {l['as']}" if l.get("as") else l.get("from")
            print(f"  #{l.get('seq', 0):02}  {_when(l.get('ts'))}  {who}: {l.get('text', '')}")
        print()
    return 0


def _erase_found(f: dict) -> str:
    n = lambda k, one, many: f"{f.get(k, 0)} {one if f.get(k, 0) == 1 else many}"
    return f"{n('lines', 'journal line', 'journal lines')}, {n('rows', 'kept row', 'kept rows')}, {n('memories', 'memory', 'memories')}"


def cmd_erase(brane: str, sender: str, mentions: str, yes: bool) -> int:
    """Erase a person from a Brane, at their request: what the DPDP Act 2023 (India) and the GDPR's Article 17 let
    them ask. A dry run first, always: --yes erases."""
    from . import client
    ask = {"type": "erase", "brane": brane, "sender": sender, **({"mentions": mentions} if mentions else {})}
    code, body = client.door({**ask, "apply": bool(yes)})
    if code != 200:
        print(f"{'not erased' if yes else 'could not look'} ({code or 'no connection'}):")
        problems_out(body)
        return 1
    places = body.get("branes", [])
    total = sum(sum((b.get("found") or {}).get(k, 0) for k in ("lines", "rows", "memories")) for b in places)
    logs = body.get("log_lines", 0)
    if not total and not logs:
        print(f"{brane} holds nothing from {sender}" + (f", and nothing that says {mentions!r}" if mentions else "") + ", running or retired.")
        if not mentions:
            print(f"If they are named in other people's words, a word finds them: branex erase {brane} {sender} --mentions <their name>")
        return 0
    w = max(len(b.get("in", "")) for b in places)
    print(f"{'Erased' if yes else 'Erasing'} {sender}{f' and every mention of {mentions!r}' if mentions else ''} {'from' if yes else 'in'} {brane}{'' if yes else ' would take'}:")
    for b in places:
        f = b.get("found") or {}
        receipt = f"   the erasure is #{f['receipt']}" if f.get("receipt") else ""
        print(f"  {b.get('in', ''):{w}}  {_erase_found(f)}{receipt}")
    if logs:
        print(f"  {'the door log':{w}}  {logs} line{'s' if logs != 1 else ''} naming them in a refusal: the name becomes (erased)")
    said = [m for b in places for m in (b.get("found") or {}).get("mentioned", [])]
    if said:
        print(f"\nLines found only because their words say {mentions!r}: other senders' messages, which go whole:")
        for m in said[:20]:
            print("  " + show({**m, "to": "", "decision": "accepted"}, brane))
        if len(said) > 20:
            print(f"  ... and {len(said) - 20} more")
    untraced = [((b.get("found") or {}).get("untraced_before"), b.get("in", "")) for b in places if (b.get("found") or {}).get("untraced_before")]
    for at, where in untraced:
        print(f"\nIn {where}, lines before #{at} don't say what followed from what: what {sender} sent goes, and their refusals,")
        print(f"but what an agent sent on from it is found only by a word" + ("." if mentions else f": add --mentions <their name>."))
    if not yes:
        print("\nEach line goes as a tombstone: its number, time and kind stay, so the journal stays whole; who and what go.")
        print("The erasure is journaled too, with how much went and when, never whose. Nothing has changed yet. To erase:")
        print(f"\n  branex erase {brane} {sender}" + (f" --mentions {mentions!r}" if mentions else "") + " --yes")
        return 2
    for pr in body.get("problems", []):
        print(f"  problem: {pr}")
    if body.get("copies"):
        print(f"\n{body['copies']}")
    print("A journal you took home with branex export still holds them: erase them there too, or delete that copy.")
    return 0 if body.get("ok") else 1


def _when(at) -> str:
    import datetime
    try:
        return datetime.datetime.fromtimestamp(int(at)).strftime("%d %b %Y %H:%M")
    except (TypeError, ValueError, OverflowError, OSError):
        return "?"


def cmd_retired() -> int:
    """The Branes your key has retired, newest first: each one can come back with branex restore."""
    from . import client
    code, body = client.door({"type": "retired"})
    if code != 200:
        print(f"branex: could not list your retired Branes ({code or 'no connection'}):")
        problems_out(body)
        return 1
    rows = body.get("retired", [])
    if not rows:
        print("Your key has no retired Branes.")
        return 0
    w = max(len(r.get("brane", "")) for r in rows)
    print(f"{'brane':{w}}  retired            messages  kept as")
    for r in rows:
        print(f"{r.get('brane', ''):{w}}  {_when(r.get('at')):17}  {r.get('journal_lines', 0):>8}  {r.get('kept', '')}")
    print("\nBring one back, journal and all: branex restore <brane>   (the newest of that name, or --kept <kept as>)")
    return 0


def cmd_restore(brane: str, kept: str) -> int:
    from . import client
    code, body = client.door({"type": "restore", "brane": brane, **({"kept": kept} if kept else {})})
    if code == 404 and client.journal(brane, 0)[0] == 200:
        print(f"{brane} is running now, and nothing of that name is on your retired shelf. branex retired lists what is.")
        return 1
    if code != 200:
        print(f"not restored ({code or 'no connection'}):")
        problems_out(body)
        return 1
    print(f"{brane} is alive again, as it was when you retired it: its journal, memory, tables and constants. Its one door: {client.host_url()}/message")
    return 0


def cmd_journal(brane: str, since: int) -> int:
    from . import client
    code, body = client.journal(brane, since)
    if code != 200:
        problems_out(body)
        return 1
    lines = body.get("journal", [])
    for line in lines:
        print(show(line, brane))
    refused = sum(1 for l in lines if l.get("decision") == "refused")
    held = sum(1 for l in lines if l.get("decision") == "held")
    print(f"\n{len(lines)} messages journaled, {refused} refused{f', {held} held' if held else ''}, each with its reason")
    return 0


def cmd_export(brane: str, to: str = "") -> int:
    """Take the Brane's system of record home: the whole journal, and its constants."""
    import json
    from collections import Counter
    from . import client
    code, body = client.journal(brane, 0)
    if code != 200:
        problems_out(body)
        return 1
    lines = body.get("journal", [])
    out = Path(to or f"{brane}-export")
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "journal.jsonl", "w", encoding="utf-8") as f:
        for line in lines:
            f.write(json.dumps(line, ensure_ascii=False, sort_keys=True) + "\n")
    code, cons = client.constants(brane)
    if code == 200:
        (out / "constants.json").write_text(json.dumps(cons, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    decisions = Counter(l.get("decision", "") for l in lines)
    told = ", ".join(f"{n} {d}" for d, n in decisions.most_common())
    print(f"{out}/journal.jsonl     {len(lines)} line{'' if len(lines) == 1 else 's'}" + (f": {told}" if told else ""))
    if code == 200:
        print(f"{out}/constants.json    your business numbers, as they stand")
    print(f"\nThis is {brane}'s system of record. Every message it ever received, and what happened to it, in order.")
    print("Its tables and memory are made from these messages. Your spec and rules are already on your machine.")
    return 0


def load(p: Path):
    spec, problems = check(p.read_text(encoding="utf-8"))
    import json
    from .spec import Problem, check_rule_file
    rule_inputs = {}
    for r in spec.rules.values():
        f = p.parent / r.fields.get("file", "")
        if r.fields.get("file") and not f.is_file():
            problems.append(Problem(r.lines.get("file", r.line), f"rule {r.name}: no file {r.fields['file']}"))
        elif r.fields.get("file"):
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except ValueError as e:
                problems.append(Problem(r.lines.get("file", r.line), f"rule {r.name}: {f.name} is not JSON ({e})"))
                continue
            shape = check_rule_file(r.name, data)
            problems += [Problem(r.lines.get("file", r.line), m) for m in shape]
            if not shape:
                from .rules import run_tests
                problems += [Problem(r.lines.get("file", r.line), m) for m in run_tests(r.name, data)]
            rule_inputs[r.name] = [i.get("name") for i in data.get("inputs", []) if isinstance(i, dict)]
    from .spec import parse_use
    fields_of = {m.name: [f.split(":")[0].strip() for f in m.fields.get("fields", "").split(",") if f.strip()]
                 for m in spec.messages.values()}
    for ag in spec.agents.values():
        for key, value in ag.fields.items():
            verb, _, arg = key.partition(" ")
            if verb not in ("gate", "figure"):
                continue
            rule, binds = parse_use(value)
            kind = arg if verb == "gate" else None
            if verb == "figure":
                # a figure reads the message that triggered it: the one its agent sends Paid from
                kind = next((k[3:] for k, v in ag.fields.items() if k.startswith("on ") and f"send {arg.split('.')[0]} " in v), None)
            for inp in rule_inputs.get(rule, []):
                if inp in binds or inp == "sender" or (kind and inp in fields_of.get(kind, [])):
                    continue
                problems.append(Problem(ag.lines.get(key, ag.line),
                                        f"agent {ag.name}: rule {rule} needs {inp}. Bind it ({inp} = ...) or carry it in {kind or 'the message'}"))
    return spec, problems


def cmd_check(path: str) -> int:
    p = Path(path)
    if not p.is_file():
        print(f"branex: no file {path}")
        return 2
    spec, problems = load(p)
    if problems:
        for pr in problems:
            print(f"{p.name}: {pr}")
        print(f"\n{len(problems)} problem{'s' if len(problems) != 1 else ''}. Nothing was sent anywhere.")
        return 1
    outside = sorted({k for _, _, kinds in spec.membrane for k in kinds})
    print(f"{p.name}: ok")
    print(f"  brane    {spec.brane_id}")
    print(f"  agents   {len(spec.agents)}: {', '.join(spec.agents)}")
    print(f"  messages {len(spec.messages)}, {len(outside)} from outside: {', '.join(outside)}")
    print(f"  memory   {len(spec.graphs)} graph{'s' if len(spec.graphs) != 1 else ''}: {', '.join(spec.graphs) or 'none'}")
    if spec.rules:
        print(f"  rules    {len(spec.rules)}: {', '.join(spec.rules)} (their tests pass here, and run again on BraneX at deploy)")
    if spec.questions:
        print(f"  asks     {len(spec.questions)}: {', '.join(spec.questions)} (the decision model proposes; your rules decide)")
    if spec.other:
        print(f"  left to the engine: ## {', ## '.join(spec.other)}")
    from .spec import cautions
    for c in cautions(spec):
        print(f"  worth a look: {c}")
    print(f"Next: branex deploy {path}")
    return 0


COPY_SCRIPT = 'function addCopyButtons(root) {\n  root.querySelectorAll("pre").forEach(pre => {\n    if (pre.parentNode.classList && pre.parentNode.classList.contains("codewrap")) return;\n    const wrap = document.createElement("div"); wrap.className = "codewrap";\n    pre.parentNode.insertBefore(wrap, pre); wrap.appendChild(pre);\n    const b = document.createElement("button"); b.type = "button"; b.className = "copy"; b.textContent = "Copy";\n    b.setAttribute("aria-label", "Copy this to paste in your terminal");\n    b.onclick = () => {\n      const text = pre.innerText.replace(/\\n+$/, "");\n      const done = () => { b.textContent = "Copied"; setTimeout(() => { b.textContent = "Copy"; }, 1400); };\n      if (navigator.clipboard && window.isSecureContext) navigator.clipboard.writeText(text).then(done, () => old(text, done));\n      else old(text, done);\n    };\n    wrap.appendChild(b);\n  });\n  function old(text, done) { const t = document.createElement("textarea"); t.value = text; t.style.position = "fixed"; t.style.opacity = "0";\n    document.body.appendChild(t); t.select(); try { document.execCommand("copy"); done(); } catch (e) {} t.remove(); }\n}\n'


def cmd_docs(out: str, show: bool = True) -> int:
    """The guides, as pages on your machine: the same words as on GitHub, readable without it."""
    import re
    from importlib import resources
    from .ui import guide_html
    names = {"Cheat-Sheet": "BraneX cheat sheet", "Builders-Guide": "BraneX Builder's Guide", "UI-Guide": "BraneX UI Guide",
             "Build-Your-UI": "Build your own UI", "Build-With-A-Model": "Building with a model", "Why-BraneX": "Why BraneX"}
    folder = Path(out or "branex-guides")
    folder.mkdir(parents=True, exist_ok=True)
    g = resources.files("branex").joinpath("guides")
    style = ("body{font:16px/1.6 system-ui,sans-serif;max-width:860px;margin:0 auto;padding:24px 16px;background:#f7f6f2;color:#1f2420}"
             "pre{background:#fff;border:1px solid #ddd;border-radius:8px;padding:10px;overflow:auto}code{font-family:ui-monospace,Menlo,monospace;font-size:14px}"
             "table{border-collapse:collapse;margin:8px 0}td,th{border-bottom:1px solid #ddd;padding:6px 8px;text-align:left;vertical-align:top}"
             "nav a{margin-right:14px}a{color:#1a7a66}blockquote{margin:10px 0;padding:2px 14px;border-left:3px solid #1a7a66}"
             "@media (prefers-color-scheme:dark){body{background:#171a18;color:#e6e8e4}pre{background:#202421;border-color:#333}td,th{border-color:#333}a{color:#5cc3a8}}"
             ".codewrap{position:relative}.codewrap .copy{position:absolute;top:6px;right:6px;font-size:12px;padding:2px 10px;border-radius:6px;border:1px solid #c9d6d2;background:#fff;color:#1a7a66;cursor:pointer;opacity:.85}.codewrap .copy:hover{opacity:1}@media (prefers-color-scheme:dark){.codewrap .copy{background:#202421;border-color:#3a443f;color:#5cc3a8}}")
    nav = " ".join(f'<a href="{n}.html">{t}</a>' for n, t in names.items())
    for n, title in names.items():
        md = re.sub(r"\(([\w-]+)\.md(#[\w-]*)?\)", lambda m: f"({m.group(1)}.html{m.group(2) or ''})", g.joinpath(f"{n}.md").read_text(encoding="utf-8"))
        body = guide_html(md).replace(' target="_blank" rel="noopener"', "")
        (folder / f"{n}.html").write_text(f"<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
                                       f"<title>{title}</title><style>{style}</style></head><body><nav>{nav}</nav>{body}<script>{COPY_SCRIPT}addCopyButtons(document);</script></body></html>\n", encoding="utf-8")
    print(f"wrote the guides to {folder}/, as pages to read in any browser:")
    for n, title in names.items():
        print(f"  {folder}/{n}.html   {title}")
    first = (folder / "Cheat-Sheet.html").resolve()
    opened = False
    if show and sys.stdout.isatty():
        try:
            import webbrowser
            opened = webbrowser.open(first.as_uri())
        except Exception:
            opened = False
    if opened:
        print("The Cheat Sheet is open in your browser; every guide links to the others.")
    else:
        opener = {"darwin": "open", "win32": "start \"\""}.get(sys.platform, "xdg-open")
        print(f"Open the Cheat Sheet: {opener} {folder}/Cheat-Sheet.html")
    return 0


def cmd_library() -> int:
    """The Library: archetypes, each a learning app with memory, tables, the decision model and tested rules."""
    import json
    from importlib import resources
    lib = resources.files("branex").joinpath("library")
    items = json.loads(lib.joinpath("library.json").read_text(encoding="utf-8"))
    from .spec import check
    domain = None
    for it in items:
        if it["domain"] != domain:
            domain = it["domain"]
            print(f"\n{domain}")
        spec, _ = check(lib.joinpath(it["name"], f"{it['name']}.brane").read_text(encoding="utf-8"))
        print(f"  {it['name']:<19} {it['line']}")
        print(f"  {'':<19} asks {', '.join(spec.questions)} · remembers {', '.join(spec.graphs)} · reports {', '.join(spec.reports)}")
    print("\nStart one, made yours:  branex new \"<your name for it>\" --from <archetype>")
    print("Early access runs up to 3 Branes per key. The examples bakery and members are there too.")
    return 0


def cmd_new(name: str, start: str = "") -> int:
    plain = name.lower().replace("'", "").replace("\u2019", "")    # Ana's Bakery -> anas-bakery
    slug = "-".join("".join(c if c.isalnum() else " " for c in plain).split())
    if len(slug) < 3:
        print("branex: give your Brane a name of three letters or more, for example: branex new \"Ana's Bakery\"")
        return 2
    if start:
        # a working example, made yours: its own folder, brane_id, name and audience
        from importlib import resources
        src = resources.files("branex").joinpath("library", start)
        if not src.is_dir():
            src = resources.files("branex").joinpath("examples", start)
        if not src.is_dir():
            have = ", ".join(sorted(e.name for d in ("library", "examples") for e in resources.files("branex").joinpath(d).iterdir() if e.is_dir()))
            print(f"branex: there is no archetype or example {start}. There are: {have}. See them with: branex library")
            return 2
        folder = Path(slug)
        if folder.exists():
            print(f"branex: {folder}/ exists already, so nothing was written. Give it another name, or carry on with: branex check {folder}/{slug}.brane")
            return 1
        (folder / "rules").mkdir(parents=True)
        for r in src.joinpath("rules").iterdir():
            (folder / "rules" / r.name).write_text(r.read_text(encoding="utf-8"), encoding="utf-8")
        for extra in ("samples.json", "dataset.json"):
            if src.joinpath(extra).is_file():
                (folder / extra).write_text(src.joinpath(extra).read_text(encoding="utf-8"), encoding="utf-8")
        brane = next((f for f in src.iterdir() if f.name.endswith(".brane")), None)
        text = brane.read_text(encoding="utf-8")
        text = re.sub(r"(?m)^name: .*$", f"name: {name}", text, count=1)
        text = re.sub(r"(?m)^brane_id: .*$", f"brane_id: {slug}", text, count=1)
        text = re.sub(r"(?m)^audience: .*$", f"audience: {slug}", text, count=1)
        spec = folder / f"{slug}.brane"
        spec.write_text(text, encoding="utf-8")
        what = "archetype" if "library" in str(src) else "example"
        print(f"wrote {spec} and its rules, from the {start} {what}, as {slug}. Next: branex check {spec}")
        return 0
    path = Path(f"{slug}.brane")
    if path.exists():
        print(f"branex: {path} exists already. Nothing written")
        return 1
    title = " ".join(w.capitalize() for w in slug.split("-"))
    path.write_text(STARTER.format(title=title, slug=slug), encoding="utf-8")
    print(f"wrote {path}. Next: branex check {path}")
    return 0

def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):   # the same output on every OS, even when piped on Windows
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="branex", description="Write a Brane, deploy it, and it is alive.")
    ap.add_argument("--version", action="version", version=f"branex {__version__}")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("check", help="check a .brane spec on this machine").add_argument("spec")
    np = sub.add_parser("new", help="write a starter .brane spec, or an archetype from the Library made yours with --from")
    np.add_argument("name"); np.add_argument("--from", dest="start", default="", help="a Library archetype (branex library lists them), or the examples bakery and members")
    dp = sub.add_parser("docs", help="the guides, as pages on your machine, to read without GitHub")
    dp.add_argument("--out", default=""); dp.add_argument("--no-open", action="store_true", help="write the pages only: don't open them")
    sub.add_parser("library", help="the Library: archetypes to start from, each with memory, tables, the decision model and rules")
    xp = sub.add_parser("export", help="take a Brane's system of record home: its whole journal, and its constants")
    xp.add_argument("brane"); xp.add_argument("--to", default="", help="the folder to write (default <brane>-export)")
    dp = sub.add_parser("draft", help="a model (OpenRouter, or one on your machine) drafts a Brane from your idea; branex check holds it to the spec")
    dp.add_argument("name"); dp.add_argument("idea"); dp.add_argument("--from", dest="start", default="help-desk", help="the archetype it learns from (default help-desk)")
    dp.add_argument("--rounds", type=int, default=3)
    sub.add_parser("deploy", help="bring a Brane alive on BraneX").add_argument("spec")
    sp = sub.add_parser("send", help="post a message through a Brane's membrane")
    sp.add_argument("brane"); sp.add_argument("sender"); sp.add_argument("kind"); sp.add_argument("fields", nargs="*")
    yp = sub.add_parser("say", help="say something in a Brane's chat: to the room, an agent, a person, or someone's own line")
    yp.add_argument("brane"); yp.add_argument("sender"); yp.add_argument("to", help="room, an agent, a person as owner, or a sender as customer:ana")
    yp.add_argument("words", nargs="+"); yp.add_argument("--as", dest="as_agent", default="", help="the agent you hold and speak as")
    cp = sub.add_parser("chat", help="read the chat a sender may see: their own lines, the agents they hold, the room")
    cp.add_argument("brane"); cp.add_argument("sender"); cp.add_argument("--with", dest="with_", default=""); cp.add_argument("--since", type=int, default=0)
    jp = sub.add_parser("journal", help="every message, accepted or refused, with the reason")
    jp.add_argument("brane"); jp.add_argument("--since", type=int, default=0)
    mp = sub.add_parser("member-token", help="make an HS256 member token, for testing a Brane with secret: registered")
    mp.add_argument("spec"); mp.add_argument("--sub", required=True); mp.add_argument("--role", default=""); mp.add_argument("--minutes", type=int, default=60)
    kp = sub.add_parser("key", help="make your Builder's key, or show its fingerprint")
    kp.add_argument("action", choices=["new", "show"]); kp.add_argument("--name", default=""); kp.add_argument("--force", action="store_true")
    sp = sub.add_parser("simulate", help="play a Brane's dataset.json through the door: watch its memory, tables and decisions fill, then see its ontology")
    sp.add_argument("spec"); sp.add_argument("--dataset", default="", help="a dataset file, rather than the dataset.json beside the spec")
    op = sub.add_parser("ontology", help="what a Brane's world is made of, from its spec, and how it is used, from its journal: a page, JSON and JSONL")
    op.add_argument("spec"); op.add_argument("--export", default="", help="read the journal from a branex export folder, not through the door")
    op.add_argument("--declared", action="store_true", help="only what the spec declares; leave the journal out"); op.add_argument("--out", default="")
    gp = sub.add_parser("guide", help="a visual step-by-step guide to a Brane's page, from its spec and samples.json; --live fills in real answers")
    gp.add_argument("spec"); gp.add_argument("--samples", default=""); gp.add_argument("--live", action="store_true"); gp.add_argument("--out", default="")
    up = sub.add_parser("ui", help="generate a local frontend from a .brane spec")
    up.add_argument("spec"); up.add_argument("--out", default="")
    up.add_argument("--no-open", action="store_true", help="write the page only: don't open it in your browser")
    pp = sub.add_parser("report", help="run a report the spec names, through the membrane")
    pp.add_argument("brane"); pp.add_argument("sender"); pp.add_argument("name"); pp.add_argument("--cap", type=int, default=100)
    rp = sub.add_parser("recall", help="ask a Brane's memory, through its membrane")
    rp.add_argument("brane"); rp.add_argument("sender"); rp.add_argument("graph"); rp.add_argument("question")
    rp.add_argument("-k", type=int, default=5)
    rp.add_argument("--all", action="store_true", help="show distant memories too")
    rp = sub.add_parser("retire", help="retire a Brane: it stops and is kept, and your key may deploy another")
    rp.add_argument("brane"); rp.add_argument("--yes", action="store_true")
    sub.add_parser("retired", help="the Branes your key has retired, newest first, each one ready to bring back")
    sp2 = sub.add_parser("restore", help="bring a retired Brane back, journal, memory, tables and constants as they were")
    sp2.add_argument("brane"); sp2.add_argument("--kept", default="")
    ep = sub.add_parser("erase", help="erase a person from a Brane at their request (DPDP Act 2023, GDPR Article 17): shows what would go, --yes erases")
    ep.add_argument("brane"); ep.add_argument("sender", help="the name the Brane knows them by, as customer:ana")
    ep.add_argument("--mentions", default="", help="also erase lines, rows and memories whose words say this (their name, say)")
    ep.add_argument("--yes", action="store_true")
    cp = sub.add_parser("constants", help="the Brane's business constants: list them, or change some with name=value")
    cp.add_argument("brane"); cp.add_argument("changes", nargs="*")
    ip = sub.add_parser("insight", help="who, where, when and what: your Branes, or every Brane with an admin key")
    ip.add_argument("--all", action="store_true"); ip.add_argument("--days", type=int, default=30); ip.add_argument("--page", default="")
    for c, h in LATER.items():
        sub.add_parser(c, help=h + " (coming)").add_argument("rest", nargs="*")
    a = ap.parse_args(argv)
    if a.cmd == "check":
        return cmd_check(a.spec)
    if a.cmd == "new":
        return cmd_new(a.name, a.start)
    if a.cmd == "library":
        return cmd_library()
    if a.cmd == "docs":
        return cmd_docs(a.out, not a.no_open)
    if a.cmd == "export":
        return cmd_export(a.brane, a.to)
    if a.cmd == "draft":
        plain = a.name.lower().replace("'", "").replace("\u2019", "")
        slug = "-".join("".join(c if c.isalnum() else " " for c in plain).split())
        if len(slug) < 3:
            print("branex: give the Brane a name of three letters or more")
            return 2
        from .draft import draft
        return draft(a.idea, slug, a.start, a.rounds)
    if a.cmd == "deploy":
        return cmd_deploy(a.spec)
    if a.cmd == "send":
        return cmd_send(a.brane, a.sender, a.kind, a.fields)
    if a.cmd == "say":
        return cmd_say(a.brane, a.sender, a.to, a.words, a.as_agent)
    if a.cmd == "chat":
        return cmd_chat(a.brane, a.sender, a.with_, a.since)
    if a.cmd == "member-token":
        return cmd_member_token(a.spec, a.sub, a.role, a.minutes)
    if a.cmd == "key":
        return cmd_key(a.action, a.name, a.force)
    if a.cmd == "ui":
        return cmd_ui(a.spec, a.out, not a.no_open)
    if a.cmd == "simulate":
        return cmd_simulate(a.spec, a.dataset)
    if a.cmd == "ontology":
        return cmd_ontology(a.spec, a.export, a.declared, a.out)
    if a.cmd == "guide":
        return cmd_guide(a.spec, a.samples, a.live, a.out)
    if a.cmd == "report":
        return cmd_report(a.brane, a.sender, a.name, a.cap)
    if a.cmd == "recall":
        return cmd_recall(a.brane, a.sender, a.graph, a.question, a.k, a.all)
    if a.cmd == "retire":
        return cmd_retire(a.brane, a.yes)
    if a.cmd == "retired":
        return cmd_retired()
    if a.cmd == "restore":
        return cmd_restore(a.brane, a.kept)
    if a.cmd == "erase":
        return cmd_erase(a.brane, a.sender, a.mentions, a.yes)
    if a.cmd == "constants":
        return cmd_constants(a.brane, a.changes)
    if a.cmd == "insight":
        return cmd_insight(a.all, a.days, a.page)
    if a.cmd == "journal":
        return cmd_journal(a.brane, a.since)
    if a.cmd in LATER:
        print(f"{LATER[a.cmd]}. It arrives with the first BraneX host release.")
        return 3
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
