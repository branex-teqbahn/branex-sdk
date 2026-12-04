"""branex simulate: play a Brane's dataset through the one door, and see it learn.

Every archetype in the Library ships a dataset.json: a short, fictional story of a few dozen messages,
reports and recalls. Playing it fills the Brane's memory and tables, lets the decision model propose and
the rules decide, and ends with what the journal shows and the Brane's ontology, both its declared and its
observed layer. Everything goes through the door with your key, as any message would; members sign in with
test tokens made here, as `branex guide --live` does."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from .spec import Spec


def _pct(p) -> str:
    return f" {round(100 * p)}%" if isinstance(p, (int, float)) else ""


def story(spec: Spec, s: dict) -> str:
    """One line: what the Brane did with this step."""
    got = s.get("got") or {}
    body = got.get("body", {})
    if got.get("code") is None:
        return "; ".join(map(str, body.get("problems", [])))
    if got["code"] != 200:
        return f"the door said no ({got['code'] or 'no connection'}): " + "; ".join(map(str, body.get("problems", [])))
    if "report" in s:
        n = len(body.get("result", {}).get("rows", []))
        return f"{n} row{'' if n == 1 else 's'}"
    if "recall" in s:
        mems = body.get("memories", [])
        if not mems:
            return "no memories yet"
        top = mems[0].get("memory", {})
        who = top.get("sender", "")
        return f"{len(mems)} memor{'y' if len(mems) == 1 else 'ies'}; nearest from {who} ({mems[0].get('score', 0):.2f})"
    if body.get("decision") == "refused":
        return "REFUSED at the membrane: " + body.get("reason", "")
    if "chat" in s:
        f = body.get("fields") or {}
        return "said in the room" if f.get("party") == "room" else f"said on {f.get('party')}'s line with {f.get('with')}"
    parts = []
    for l in s.get("then", []):
        dec, f = l.get("decision"), l.get("fields") or {}
        if dec == "proposed":
            said = []
            for q in spec.questions:
                if q not in f:
                    continue
                qtype = spec.questions[q].fields.get("type", "").strip()
                if qtype == "noul" and isinstance(f[q], (int, float)):
                    said.append(f"{q}={'yes' if f[q] > 0.5 else 'no'}{_pct(max(f[q], 1 - f[q]))}")
                elif qtype == "score" and isinstance(f[q], (int, float)) and not isinstance(f[q], bool):
                    levels = [o.strip() for o in spec.questions[q].fields.get("options", "").split(",") if o.strip()]
                    name = levels[max(0, min(len(levels) - 1, round(f[q])))] if levels else ""
                    said.append(f"{q}={name} ({f[q]:.2f}){_pct(f.get(q + '_p'))}" if name else f"{q}={f[q]:.2f}{_pct(f.get(q + '_p'))}")
                else:
                    said.append(f"{q}={f[q]}{_pct(f.get(q + '_p'))}")
            parts.append("proposed " + ", ".join(said))
        elif dec in ("refused", "held"):
            why = l.get("reason", "")
            rule = why.split("rule ", 1)[1].split(" ", 1)[0] if "rule " in why else ""
            parts.append(f"then {dec.upper()}" + (f" by {rule}" if rule else f": {why}"))
        elif l.get("to"):
            parts.append(f"{l.get('kind')} to {l.get('to')}")
    return "let in" + ("; " + "; ".join(parts) if parts else "")


def summary(spec: Spec, lines: list) -> list:
    """What the journal shows, in a few lines, counted by actor and kind."""
    from .ontology import observed
    obs, rel = observed(spec, lines)
    out = [f"{obs['lines']} journal lines: " + ", ".join(f"{n} {d}" for d, n in obs["decisions"].items())]
    for q, a in obs.get("answers", {}).items():
        if a.get("type") == "noul":
            out.append(f"the decision model on {q}: {a['count']} answers, {a['yes']} leaning yes, {a['no']} leaning no")
        elif a.get("type") == "score":
            out.append(f"the decision model on {q}: {a['count']} answers, from {a['min']} to {a['max']}, {a['mean']} on average")
        else:
            opts = ", ".join(f"{v} {o['count']}" + (f" ({round(100 * o['mean_p'])}% sure)" if o.get("mean_p") is not None else "")
                             for v, o in a.get("options", {}).items())
            out.append(f"the decision model on {q}: {opts}")
    ruled = Counter()
    for r in rel:
        if r["s"].startswith("rule:") and r["p"] in ("refused", "held"):
            ruled[(r["s"][5:], r["p"])] += r["count"]
    for (rule, d), n in sorted(ruled.items()):
        out.append(f"rule {rule} {d} {n}")
    if obs.get("from_outside_the_membrane"):
        out.append(f"{obs['from_outside_the_membrane']} refused at the membrane, from senders it doesn't name")
    for r in rel:
        if r["p"] == "was full":
            out.append(f"{r['s']} was full {r['count']} time{'s' if r['count'] != 1 else ''}: an early access limit")
    return out


def make(spec_path: Path, spec: Spec, dataset: str) -> int:
    from . import client, ontology
    from .guide import check_steps, run_live
    dp = Path(dataset) if dataset else spec_path.parent / "dataset.json"
    if not dp.is_file():
        print(f"branex: no dataset at {dp}. Every archetype in the Library has one: start from it with branex new --from <archetype>")
        return 2
    try:
        data = json.loads(dp.read_text(encoding="utf-8"))
    except ValueError as e:
        print(f"{dp}: not JSON ({e})")
        return 1
    steps = data.get("steps", [])
    problems = check_steps(spec, steps)
    if problems:
        for p in problems:
            print(f"{dp.name}: {p}")
        return 1
    if data.get("about"):
        print(data["about"])
    print(f"playing {len(steps)} steps from {dp.name} into {spec.brane_id}, through the door at {client.host_url()}")
    print(f"  if its page is open (branex ui {spec_path}), it lights up as each message arrives")
    run_live(spec, steps)
    width = len(str(len(steps)))
    for i, s in enumerate(steps, 1):
        what = s.get("send") or ("report " + s["report"] if "report" in s else
                                 "say to " + s["to"] + (f" as {s['speak_as']}" if s.get("speak_as") else "") if "chat" in s else
                                 "recall " + s.get("recall", ""))
        print(f"  {i:>{width}}  {s['as'][:16]:16} {what[:30]:30} {story(spec, s)}"[:230])
    code, body = client.journal(spec.brane_id, 0)
    if code == 200:
        print()
        for line in summary(spec, body.get("journal", [])):
            print("  " + line)
    print()
    return ontology.make(spec_path, spec, "", False, "")
