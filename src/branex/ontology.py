"""branex ontology: what a Brane's world is made of, and how it is used.

A view of the spec, made on your machine, never written by hand: to change the ontology, change the
spec, and it follows. Two layers:
  declared  from the spec: the actors, the messages at the boundary and inside, the agents, the state
            space (memory, tables, constants), what the decision model may say, and what decides.
  observed  from the Brane's own journal: what was sent, proposed, refused and held. Counted by actor
            and kind, never by person: the ontology names no one.
The Actor is its state space. The Message is the boundary."""
from __future__ import annotations

import html
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from .spec import Spec, kept_tables, parse_use, split_list

THEOREM = ["The Actor is its state space.", "The Message is the boundary."]


def _fields(spec: Spec, kind: str) -> list:
    m = spec.messages.get(kind)
    if not m:
        return []
    return [(f.split(":")[0].strip(), f.split(":")[1].strip()) for f in split_list(m.fields.get("fields", "")) if ":" in f]


def _options(q) -> list:
    out = []
    for o in split_list(q.fields.get("options", "")):
        label, _, means = o.partition("=")
        out.append((label.strip(), means.strip()))
    return out


def declared(spec: Spec, rules: dict) -> tuple[list, list]:
    """Concepts and relations, from the spec alone."""
    C, R = [], []
    def c(id, type, name, **kw):
        C.append({"id": id, "type": type, "name": name, **{k: v for k, v in kw.items() if v not in (None, "", [], {})}})
    def r(s, p, o, **kw):
        R.append({"s": s, "p": p, "o": o, "layer": "declared", **{k: v for k, v in kw.items() if v not in (None, "", [], {})}})

    b = f"brane:{spec.brane_id}"
    c(b, "Brane", spec.flow.get("name") or spec.brane_id, description=spec.flow.get("desc", "").strip(),
      domain=spec.pod.get("domain", ""), theorem=THEOREM)

    boundary = []
    for _, sender, kinds in spec.membrane:
        for k in kinds:
            boundary.append(k)
    boundary = list(dict.fromkeys(boundary))
    actors = list(dict.fromkeys(s for _, s, _ in spec.membrane + spec.recall + spec.report_mandate))
    for a in actors:
        c(f"actor:{a}", "Actor", a, many=a.endswith("*") or None, outside=True)
        r(f"actor:{a}", "outside_of", b)
    if spec.members:
        c("signin:members", "SignIn", "Members", sender=spec.members.get("sender", ""), roles=spec.members.get("roles", ""),
          note="Identity stays with the Builder's own sign-in. The Brane only ever sees a sender")
        r("signin:members", "names_senders_of", b)

    for name, m in spec.messages.items():
        where = "boundary" if name in boundary else "inside"
        c(f"message:{name}", "Message", name, where=where)
        for f, t in _fields(spec, name):
            c(f"field:{name}.{f}", "Field", f, of=name, value_type=t)
            r(f"message:{name}", "has_field", f"field:{name}.{f}", value_type=t)
        r(f"message:{name}", "crosses" if where == "boundary" else "moves_inside", b)
    for _, sender, kinds in spec.membrane:
        for k in kinds:
            r(f"actor:{sender}", "may_send", f"message:{k}")
    for _, sender, graphs in spec.recall:
        for g in graphs:
            r(f"actor:{sender}", "may_recall", f"memory:{g}")
    for _, sender, names in spec.report_mandate:
        for n in names:
            r(f"actor:{sender}", "may_report", f"report:{n}")

    for name, g in spec.graphs.items():
        c(f"memory:{name}", "Memory", g.fields.get("label", name), key=name, description=g.fields.get("description", "").strip(), part="state")
        r(b, "has_state", f"memory:{name}")
    for k, v in spec.params.items():
        c(f"constant:{k}", "Constant", k, value=v, part="state")
        r(b, "has_state", f"constant:{k}")

    for name, a in spec.agents.items():
        ag = f"agent:{name}"
        c(ag, "Agent", name, role=a.fields.get("role", a.fields.get("archetype", "")))
        r(ag, "inside", b)
        for k in split_list(a.fields.get("accepts", "")):
            r(ag, "accepts", f"message:{k}")
        for key, value in a.fields.items():
            if key.startswith("ask "):
                for q in split_list(value):
                    r(ag, "asks", f"question:{q}", about_message=key[4:])
            elif key.startswith("gate "):
                rule, binds = parse_use(value)
                r(ag, "gates", f"message:{key[5:]}", rule=rule, inputs=binds)
                r(f"rule:{rule}", "decides", f"message:{key[5:]}", how="gate", agent=name)
            elif key.startswith("figure "):
                rule, binds = parse_use(value)
                kind, _, field = key[7:].partition(".")
                r(f"rule:{rule}", "decides", f"field:{kind}.{field}", how="figure", agent=name, inputs=binds)
            elif key.startswith("on "):
                kind = key[3:]
                for step in split_list(value):
                    w = step.split()
                    if w[:1] == ["keep"] and len(w) == 4:
                        t = f"{name}_{w[1]}"
                        r(ag, "keeps", f"table:{t}", from_message=kind, key=w[3])
                    elif w[:1] == ["remember"] and len(w) == 2:
                        r(ag, "remembers", f"memory:{w[1]}", from_message=kind)
                    elif w[:1] == ["send"] and len(w) == 4:
                        r(ag, "sends", f"message:{w[1]}", to=f"agent:{w[3]}", on=kind)
        for t in sorted(kept_tables(a)):
            key = next((s.split()[3] for k2, v in a.fields.items() if k2.startswith("on ") for s in split_list(v)
                        if s.split()[:2] == ["keep", t] and len(s.split()) == 4), "")
            c(f"table:{name}_{t}", "Table", f"{name}_{t}", key=key, kept_by=name, part="state")
            r(b, "has_state", f"table:{name}_{t}")

    asked_on = {}
    for a in spec.agents.values():
        for key, value in a.fields.items():
            if key.startswith("ask "):
                for q in split_list(value):
                    asked_on.setdefault(q, key[4:])
    for name, q in spec.questions.items():
        c(f"question:{name}", "Question", name, kind=q.fields.get("type", ""), instructions=q.fields.get("instructions", ""),
          note="The decision model proposes an answer, with how sure it is. A rule decides")
        for f in split_list(q.fields.get("about", "")):
            r(f"question:{name}", "about", f"field:{asked_on[name]}.{f}" if name in asked_on else f"field:{f}")
        for label, means in _options(q):
            c(f"option:{name}={label}", "Option", label, of=name, means=means)
            r(f"question:{name}", "may_answer", f"option:{name}={label}")

    for name in spec.rules:
        data = rules.get(name) or {}
        c(f"rule:{name}", "Rule", data.get("name", name), output=data.get("output", ""),
          inputs=[i.get("name") for i in data.get("inputs", [])], tests=len(data.get("tests", [])))

    tables = {x["name"] for x in C if x["type"] == "Table"}
    for name, rep in spec.reports.items():
        c(f"report:{name}", "Report", name)
        sql = rep.fields.get("sql", "")
        for t in dict.fromkeys(re.findall(r'(?:FROM|JOIN)\s+"?([A-Za-z_][A-Za-z0-9_]*)"?', sql, re.I)):
            if t in tables:
                r(f"report:{name}", "reads", f"table:{t}")
            elif t in spec.messages:
                r(f"report:{name}", "reads", f"message:{t}")
            elif t == "messages":
                r(f"report:{name}", "reads", "journal")
    return C, R


def _pattern(sender: str, patterns: list) -> str | None:
    for p in patterns:
        if p == sender or (p.endswith("*") and sender.startswith(p[:-1])):
            return p
    return None


def observed(spec: Spec, lines: list) -> tuple[dict, list]:
    """What the journal shows, counted by actor and kind. People are never named."""
    patterns = list(dict.fromkeys(s for _, s, _ in spec.membrane + spec.recall + spec.report_mandate))
    agents = set(spec.agents)
    sent = Counter()            # (pattern, kind, decision)
    strangers = Counter()       # kind -> refusals from senders the membrane doesn't name
    proposals = defaultdict(list)
    ruled = Counter()           # (rule, decision, kind)
    unanswered, full = Counter(), Counter()
    reports, recalls, internal = Counter(), Counter(), Counter()
    for l in lines:
        frm, kind, dec, why = l.get("from") or "", l.get("kind", ""), l.get("decision", ""), l.get("reason", "") or ""
        f = l.get("fields") or {}
        if kind == "Ask" and dec == "proposed":
            for q in spec.questions:
                if q in f:
                    proposals[q].append((f[q], f.get(f"{q}_p")))
            continue
        if kind == "Report":
            reports[f.get("report", "")] += 1
            continue
        if kind == "Recall":
            recalls[f.get("graph", "")] += 1
            continue
        if frm in agents:
            m = re.search(r"rule ([a-z0-9][a-z0-9-]*)", why)
            if m and dec in ("refused", "held"):
                ruled[(m.group(1), dec, kind)] += 1
            elif "decision model" in why and dec == "held":
                unanswered[kind] += 1
            elif " is full" in why:
                full[why.split(" is full")[0].strip()] += 1
            elif dec == "accepted":
                internal[(frm, kind, l.get("to") or "")] += 1
            continue
        p = _pattern(frm, patterns)
        if p is None:
            strangers[kind] += 1
        else:
            sent[(p, kind, dec)] += 1

    R = []
    def r(s, p, o, **kw):
        R.append({"s": s, "p": p, "o": o, "layer": "observed", **kw})
    for (p, k, d), n in sorted(sent.items()):
        r(f"actor:{p}", "sent", f"message:{k}", decision=d, count=n)
    for k, n in sorted(strangers.items()):
        r("outside the membrane", "sent", f"message:{k}", decision="refused", count=n)
    for (a, k, to), n in sorted(internal.items()):
        r(f"agent:{a}", "sent", f"message:{k}", to=f"agent:{to}" if to else None, count=n)
    answers = {}
    for q, got in proposals.items():
        kind = spec.questions[q].fields.get("type", "")
        ps = [p for _, p in got if isinstance(p, (int, float))]
        if kind == "noul":
            vals = [v for v, _ in got if isinstance(v, (int, float))]
            yes = sum(1 for v in vals if v > 0.5)
            summary = {"count": len(got), "yes": yes, "no": len(vals) - yes,
                       "mean": round(sum(vals) / len(vals), 4) if vals else None}
            r(f"question:{q}", "proposed", "a yes or no", **summary)
            answers[q] = {"type": kind, **summary}
        elif kind == "score":
            vals = [v for v, _ in got if isinstance(v, (int, float))]
            summary = {"count": len(got), "mean": round(sum(vals) / len(vals), 4) if vals else None,
                       "min": min(vals) if vals else None, "max": max(vals) if vals else None}
            r(f"question:{q}", "proposed", "a score", **summary, mean_p=round(sum(ps) / len(ps), 4) if ps else None)
            answers[q] = {"type": kind, **summary}
        else:
            by = defaultdict(list)
            for v, p in got:
                by[str(v).lower()].append(p)
            answers[q] = {"type": kind, "count": len(got), "options": {}}
            for v, pl in sorted(by.items(), key=lambda kv: -len(kv[1])):
                pn = [p for p in pl if isinstance(p, (int, float))]
                mp = round(sum(pn) / len(pn), 4) if pn else None
                r(f"question:{q}", "proposed", f"option:{q}={v}", count=len(pl), mean_p=mp)
                answers[q]["options"][v] = {"count": len(pl), "mean_p": mp}
    for (rule, d, k), n in sorted(ruled.items()):
        r(f"rule:{rule}", d, f"message:{k}", count=n)
    for k, n in sorted(unanswered.items()):
        r("decision model", "held", f"message:{k}", count=n, why="no answer: unreachable, or this hour's asks used")
    for what, n in sorted(full.items()):
        r(what, "was full", "early access limit", count=n)
    for name, n in sorted(reports.items()):
        r(f"report:{name}", "was run", "times", count=n)
    for g, n in sorted(recalls.items()):
        r(f"memory:{g}", "was recalled", "times", count=n)
    summary = {
        "lines": len(lines),
        "decisions": dict(Counter(l.get("decision", "") for l in lines).most_common()),
        "answers": answers,
        "from_outside_the_membrane": sum(strangers.values()),
    }
    return summary, R


def build(spec: Spec, rules: dict, lines: list | None, source: str) -> dict:
    C, R = declared(spec, rules)
    out = {"brane": spec.brane_id, "theorem": THEOREM, "made_from": {"spec": source}, "concepts": C, "relations": R}
    if lines is not None:
        summary, O = observed(spec, lines)
        out["observed"] = summary
        out["relations"] = R + O
    return out


def jsonl(onto: dict) -> str:
    rows = [{"brane": onto["brane"], "theorem": onto["theorem"], "made_from": onto["made_from"]}]
    rows += [{"concept": x} for x in onto["concepts"]]
    rows += [{"relation": x} for x in onto["relations"]]
    return "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in rows)


# ── the readable view ──────────────────────────────────────────────────────────

def esc(v) -> str:
    return html.escape("" if v is None else str(v))


def _diagram(onto: dict) -> str:
    """Actors | messages at the boundary | agents | the state space, and what joins them."""
    C = {x["id"]: x for x in onto["concepts"]}
    D = [r for r in onto["relations"] if r["layer"] == "declared"]
    cols = [[x["id"] for x in onto["concepts"] if x["type"] == "Actor"],
            [x["id"] for x in onto["concepts"] if x["type"] == "Message" and x.get("where") == "boundary"],
            [x["id"] for x in onto["concepts"] if x["type"] == "Agent"],
            [x["id"] for x in onto["concepts"] if x["type"] in ("Memory", "Table")]]
    heads = ["Actors, outside", "Messages, the boundary", "Agents, inside", "State space"]
    W, colw, rowh, top = 960, 200, 40, 64
    xs = [20, 270, 520, 760]
    pos = {}
    for ci, col in enumerate(cols):
        for ri, id in enumerate(col):
            pos[id] = (xs[ci], top + ri * rowh)
    H = top + max([len(c) for c in cols] + [1]) * rowh + 16
    edges = []
    def link(a, b, dashed=False):
        if a in pos and b in pos:
            (x1, y1), (x2, y2) = pos[a], pos[b]
            if x1 > x2:
                (x1, y1), (x2, y2) = (x2, y2), (x1, y1)
            x1 += 180 if x1 != 760 else 180
            y1 += 14; y2 += 14
            mid = (x1 + x2) / 2
            edges.append(f'<path d="M{x1},{y1} C{mid},{y1} {mid},{y2} {x2},{y2}" class="e{" d" if dashed else ""}"/>')
    for r in D:
        if r["p"] in ("may_send",):
            link(r["s"], r["o"])
        elif r["p"] == "accepts":
            link(r["o"], r["s"])
        elif r["p"] in ("keeps", "remembers"):
            link(r["s"], r["o"])
        elif r["p"] == "may_recall":
            link(r["s"], r["o"], True)
    boxes = []
    for id, (x, y) in pos.items():
        cpt = C[id]
        cls = {"Actor": "a", "Message": "m", "Agent": "g", "Memory": "s", "Table": "s"}[cpt["type"]]
        label = cpt["name"] if cpt["type"] != "Memory" else f'{cpt.get("key", cpt["name"])} (memory)'
        boxes.append(f'<g><rect x="{x}" y="{y}" width="180" height="28" rx="7" class="{cls}"/>'
                     f'<text x="{x + 10}" y="{y + 18}">{esc(label[:26])}</text></g>')
    heads_svg = "".join(f'<text x="{x}" y="40" class="h">{esc(h)}</text>' for x, h in zip(xs, heads))
    dome = f'<rect x="250" y="50" width="{W - 260}" height="{H - 56}" rx="18" class="dome"/>'
    return (f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="The Brane: actors outside, messages at the boundary, agents and state inside">'
            f'{dome}{heads_svg}{"".join(edges)}{"".join(boxes)}</svg>')


def _table(head: list, rows: list) -> str:
    return ("<table><tr>" + "".join(f"<th>{esc(h)}</th>" for h in head) + "</tr>"
            + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>")


def render(onto: dict) -> str:
    from .guide import _style
    C = onto["concepts"]
    by = defaultdict(list)
    for x in C:
        by[x["type"]].append(x)
    D = [r for r in onto["relations"] if r["layer"] == "declared"]
    O = [r for r in onto["relations"] if r["layer"] == "observed"]
    brane = by["Brane"][0]
    obs = onto.get("observed")
    sent = defaultdict(Counter)
    for r in O:
        if r["p"] == "sent" and r["s"].startswith("actor:"):
            sent[(r["s"], r["o"])][r["decision"]] += r["count"]

    def counts(c: Counter) -> str:
        return " · ".join(f'<span class="tag t-{esc(d)}">{n} {esc(d)}</span>' for d, n in c.most_common()) or '<span class="hint">none yet</span>'

    may = [r for r in D if r["p"] in ("may_send", "may_recall", "may_report")]
    boundary_rows = []
    for r in may:
        verb = {"may_send": "may send", "may_recall": "may recall", "may_report": "may report"}[r["p"]]
        what = r["o"].split(":", 1)[1]
        cells = [f'<code>{esc(r["s"].split(":", 1)[1])}</code>', esc(verb), f"<b>{esc(what)}</b>"]
        if obs is not None:
            if r["p"] == "may_send":
                cells.append(counts(sent[(r["s"], r["o"])]))
            else:
                n = next((x["count"] for x in O if x["s"] == r["o"] and x["p"] in ("was run", "was recalled")), 0)
                cells.append(("once" if n == 1 else f"{n} times") if n else '<span class="hint">none yet</span>')
        boundary_rows.append(cells)
    if obs and obs.get("from_outside_the_membrane"):
        boundary_rows.append(['<i>a sender the membrane doesn\'t name</i>', "tried", "", f'<span class="tag t-refused">{obs["from_outside_the_membrane"]} refused</span>'])

    fields_of = defaultdict(list)
    for x in by["Field"]:
        fields_of[x["of"]].append(f'{esc(x["name"])} <i>{esc(x["value_type"])}</i>')
    msg_rows = [[f"<b>{esc(m['name'])}</b>", "at the boundary" if m.get("where") == "boundary" else "inside", ", ".join(fields_of[m["name"]])]
                for m in by["Message"]]

    agent_rows = []
    for a in by["Agent"]:
        mine = [r for r in D if r["s"] == a["id"]]
        acc = ", ".join(r["o"].split(":")[1] for r in mine if r["p"] == "accepts")
        steps = []
        for r in mine:
            if r["p"] == "asks":
                steps.append(f'asks <b>{esc(r["o"].split(":")[1])}</b>')
            elif r["p"] == "gates":
                steps.append(f'gates {esc(r["o"].split(":")[1])} by rule <b>{esc(r["rule"])}</b>')
            elif r["p"] == "keeps":
                steps.append(f'keeps <b>{esc(r["o"].split(":")[1])}</b> by {esc(r["key"])}')
            elif r["p"] == "remembers":
                steps.append(f'remembers in <b>{esc(r["o"].split(":")[1])}</b>')
            elif r["p"] == "sends":
                steps.append(f'sends {esc(r["o"].split(":")[1])} to <b>{esc(r["to"].split(":")[1])}</b>')
        figs = [f'figures {esc(r["o"].split(":")[1])} by rule <b>{esc(r["s"].split(":")[1])}</b>' for r in D
                if r["p"] == "decides" and r.get("how") == "figure" and r.get("agent") == a["name"]]
        agent_rows.append([f"<b>{esc(a['name'])}</b>", esc(a.get("role", "")), esc(acc), "<br>".join(steps + figs)])

    state_rows = [[f"<b>{esc(m.get('key', m['name']))}</b>", "memory", esc(m.get("description", ""))] for m in by["Memory"]]
    state_rows += [[f"<b>{esc(t['name'])}</b>", "table", f"kept by {esc(t['kept_by'])}, by {esc(t.get('key', ''))}"] for t in by["Table"]]
    state_rows += [[f"<code>{esc(k['name'])}</code>", "constant",
                    esc(k.get("value", "")) + (f" <span style=\"opacity:.7\">(changed live; the spec says {esc(k['default'])})</span>" if k.get("default") else "")]
                   for k in by["Constant"]]

    q_html = []
    for q in by["Question"]:
        about = ", ".join(r["o"].split(":")[1].split(".")[-1] for r in D if r["s"] == q["id"] and r["p"] == "about")
        opts = [x for x in by["Option"] if x["of"] == q["name"]]
        ans = (obs or {}).get("answers", {}).get(q["name"]) if obs is not None else None
        rows = []
        if q.get("kind") == "noul":
            means = {o["name"]: o.get("means", "") for o in opts}
            if means.get("true"):
                table = (f'<p>A yes or no, given as how likely the answer is yes: <b>yes</b> means {esc(means["true"])}'
                         + (f'; <b>no</b> means {esc(means["false"])}' if means.get("false") else "") + ".</p>")
            else:
                table = f'<p>A yes or no answer to the question above, given as how likely the answer is yes.</p>'
            seen = (f'<p class="hint">Proposed {ans["count"]} times: {ans["yes"]} leaning yes, {ans["no"]} leaning no.</p>') if ans else ""
        elif q.get("kind") == "score":
            scale = " → ".join(f"<b>{esc(o['name'])}</b>" for o in opts)
            seen = (f'<p class="hint">Proposed {ans["count"]} times: from {ans["min"]} to {ans["max"]}, {ans["mean"]} on average '
                    f'(0 is “{esc(opts[0]["name"]) if opts else ""}”).</p>') if ans else ""
            table = f'<p>A score along this scale, from the first to the last: {scale}</p>' 
        else:
            total = (ans or {}).get("count", 0) or 1
            for o in opts:
                got = ((ans or {}).get("options") or {}).get(o["name"].lower())
                bar = (f'<span class="bar"><i style="width:{round(100 * got["count"] / total)}%"></i></span> {got["count"]}'
                       + (f', {round(100 * got["mean_p"])}% sure on average' if got.get("mean_p") is not None else "")) if got else ('<span class="hint">not yet</span>' if obs is not None else "")
                rows.append([f"<b>{esc(o['name'])}</b>", esc(o.get("means", ""))] + ([bar] if obs is not None else []))
            table = _table(["Option", "Means"] + (["Proposed"] if obs is not None else []), rows)
            seen = ""
        q_html.append(f'<div class="card"><h3>{esc(q["name"])} <span class="hint">{esc(q.get("kind", ""))}, about {esc(about)}</span></h3>'
                      f'<p>{esc(q.get("instructions", ""))}</p>{table}{seen}</div>')

    rule_rows = []
    for ru in by["Rule"]:
        uses = [r for r in D if r["s"] == ru["id"] and r["p"] == "decides"]
        where = "<br>".join(f'{esc(r["how"])} on {esc(r["o"].split(":")[1])}, at {esc(r["agent"])}' for r in uses)
        cells = [f"<b>{esc(ru['id'].split(':')[1])}</b><br><span class=hint>{esc(ru['name'])}</span>",
                 esc(", ".join(ru.get("inputs", []))), esc(ru.get("output", "")), esc(ru.get("tests", 0)), where]
        if obs is not None:
            c = Counter()
            for r in O:
                if r["s"] == ru["id"] and r["p"] in ("refused", "held"):
                    c[r["p"]] += r["count"]
            cells.append(counts(c) if c else '<span class="hint">no refusals or holds</span>')
        rule_rows.append(cells)

    rep_rows = [[f"<b>{esc(x['name'])}</b>", esc(", ".join(r["o"].split(":", 1)[-1] for r in D if r["s"] == x["id"] and r["p"] == "reads"))] for x in by["Report"]]

    extra = ""
    if obs is not None:
        other = [r for r in O if r["p"] in ("was full",) or r["s"] == "decision model"]
        if other:
            extra = '<h2>Limits and unanswered asks</h2>' + _table(["What", "", "How often"], [[esc(r["s"].split(":", 1)[-1]), esc(r["p"] + " " + r["o"].split(":", 1)[-1]), esc(r["count"])] for r in other])
    made = (f'Made from {esc(onto["made_from"]["spec"])} and {obs["lines"]} journal lines ({esc(onto["made_from"].get("journal", ""))}). Counted by actor and kind; no one is named.'
            if obs is not None else f'Made from {esc(onto["made_from"]["spec"])}. {esc(onto["made_from"].get("note", ""))}')
    css = _style() + """
.e{fill:none;stroke:var(--muted);stroke-width:1.2;opacity:.55}.e.d{stroke-dasharray:4 4}
svg{width:100%;height:auto;font:13px system-ui,-apple-system,sans-serif}svg text{fill:var(--ink)}svg .h{fill:var(--muted);font-size:12px;letter-spacing:.05em;text-transform:uppercase}
.dome{fill:var(--accent-soft);opacity:.45;stroke:var(--accent);stroke-dasharray:6 5}
rect.a{fill:var(--card);stroke:var(--line)}rect.m{fill:var(--card);stroke:var(--accent);stroke-width:1.6}rect.g{fill:var(--card);stroke:var(--line)}rect.s{fill:var(--held-soft);stroke:var(--held)}
.diagram{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px;overflow-x:auto}.diagram svg{min-width:720px}
h2{font-size:15px;margin:28px 0 8px}h3{font-size:14px;margin:0 0 6px}.card p{margin:4px 0 8px}
.qs{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}
.bar{display:inline-block;width:90px;height:8px;border-radius:9px;background:var(--line);vertical-align:middle;margin-right:4px}.bar i{display:block;height:8px;border-radius:9px;background:var(--accent)}
.tag.t-accepted{background:var(--accent-soft);color:var(--accent)}.tag.t-refused{background:var(--refused-soft);color:var(--refused)}.tag.t-held{background:var(--held-soft);color:var(--held)}
.theorem{font-size:17px;font-weight:600;margin:6px 0 2px}.tw{overflow-x:auto}
"""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(brane['name'])} · Ontology</title><style>{css}</style></head><body>
<header><div><h1>{esc(brane['name'])}: its ontology</h1><p>{esc(brane.get('description', ''))}</p></div></header>
<div class="wrap">
<p class="theorem">{esc(THEOREM[0])} {esc(THEOREM[1])}</p>
<p class="lead">What this Brane's world is made of, read from its spec, and how it has been used, read from its journal. It is a view: to change it, change the spec.
{made}</p>
<div class="diagram">{_diagram(onto)}</div>
<h2>The boundary: who may say what</h2><div class="tw">{_table(["Actor", "", "What"] + (["Seen in the journal"] if obs is not None else []), boundary_rows)}</div>
<h2>Messages and their fields</h2><div class="tw">{_table(["Message", "Where", "Fields"], msg_rows)}</div>
<h2>Agents, inside the dome</h2><div class="tw">{_table(["Agent", "Role", "Accepts", "Does"], agent_rows)}</div>
<h2>The state space</h2><div class="tw">{_table(["Name", "Kind", "About"], state_rows)}</div>
{('<h2>What the decision model may say</h2><p class="hint">It proposes, with how sure it is. A rule decides.</p><div class="qs">' + "".join(q_html) + "</div>") if q_html else ""}
<h2>What decides: the rules</h2><div class="tw">{_table(["Rule", "Inputs", "Gives", "Tests", "Where"] + (["In the journal"] if obs is not None else []), rule_rows)}</div>
<h2>Reports, and what they read</h2><div class="tw">{_table(["Report", "Reads"], rep_rows)}</div>
{extra}
<p class="hint" style="margin-top:28px">Also written beside this page: ontology.json, the whole of it, and ontology.jsonl, one concept or relation a line.</p>
</div></body></html>"""


def make(spec_path: Path, spec: Spec, export: str, declared_only: bool, out: str) -> int:
    rules = {}
    for r in spec.rules.values():
        f = spec_path.parent / r.fields.get("file", "")
        if f.is_file():
            rules[r.name] = json.loads(f.read_text(encoding="utf-8"))
    lines, made = None, {"spec": spec_path.name}
    if export:
        j = Path(export) / "journal.jsonl" if Path(export).is_dir() else Path(export)
        if not j.is_file():
            print(f"branex: no journal at {j}")
            return 2
        lines = [json.loads(x) for x in j.read_text(encoding="utf-8").splitlines() if x.strip()]
        made["journal"] = str(j)
    elif not declared_only:
        from . import client
        code, body = client.journal(spec.brane_id, 0)
        if code == 200:
            lines = body.get("journal", [])
            made["journal"] = f"{spec.brane_id}'s journal, read through the door at {client.host_url()}"
        else:
            if code == 401:
                why = "the journal can be read once your key is added (early access: see the README)"
            elif code == 404:
                why = f"{spec.brane_id} isn't deployed yet; the journal can be read once it is"
            elif code == 0:
                why = "BraneX couldn't be reached; the journal can be read once it can"
            else:
                why = "the journal could not be read: " + ("; ".join(map(str, body.get("problems", []))) or f"HTTP {code}")
            made["note"] = f"Only the declared layer: {why}."
            print(f"only the declared layer: {why}")
    onto = build(spec, rules, lines, spec_path.name)
    onto["made_from"] = made
    # the constants as they stand now, not only the spec's defaults: from the export, or through the door
    current = None
    if export:
        cj = (Path(export) if Path(export).is_dir() else Path(export).parent) / "constants.json"
        if cj.is_file():
            try:
                current = json.loads(cj.read_text(encoding="utf-8")).get("constants")
            except ValueError:
                current = None
    elif lines is not None:
        from . import client
        code, body = client.constants(spec.brane_id)
        if code == 200:
            current = body.get("constants")
    for row in current or []:
        for k in onto["concepts"]:
            if k.get("type") == "Constant" and k.get("name") == row.get("name") and row.get("value") is not None:
                if row.get("changed") or (row.get("default") and row.get("default") != row.get("value")):
                    k["default"] = row.get("default") or k.get("value")
                k["value"] = row.get("value")
    folder = Path(out) if out else spec_path.parent / f"{spec.brane_id}-ontology"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "ontology.json").write_text(json.dumps(onto, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (folder / "ontology.jsonl").write_text(jsonl(onto), encoding="utf-8")
    (folder / "ontology.html").write_text(render(onto), encoding="utf-8")
    n_c, n_r = len(onto["concepts"]), len(onto["relations"])
    layer = f", and what {len(lines)} journal line{'' if len(lines) == 1 else 's'} show{'s' if len(lines) == 1 else ''}" if lines is not None else ""
    print(f"wrote {folder}/ontology.html, ontology.json and ontology.jsonl: {n_c} concepts, {n_r} relations from the spec{layer}")
    return 0
