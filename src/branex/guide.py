"""branex guide: a visual, step-by-step cheatsheet for a Brane's page, made on your machine from
the spec and a samples.json beside it. Each step draws the page's own panel with the values filled
in, shows what to click, and what came back. With --live the samples go through the one door with
your key, so what came back is your Brane's real answer."""
from __future__ import annotations

import html
import json
import re
from importlib import resources
from pathlib import Path

from .constants import fields_text
from .spec import Spec, split_list

EXAMPLE = {"int": 1, "float": 1.5, "bool": True, "date": "2027-01-01"}


def esc(v) -> str:
    return html.escape("" if v is None else str(v))


def placeholder_steps(spec: Spec) -> list:
    """No samples.json: one step per thing the membrane allows, with values made from the field types."""
    fields_of = {m.name: [(f.split(":")[0].strip(), f.split(":")[1].strip())
                          for f in split_list(m.fields.get("fields", "")) if ":" in f]
                 for m in spec.messages.values()}
    steps = []
    for _, sender, kinds in spec.membrane:
        who = sender.replace("*", "ana")
        for k in kinds:
            fs = {f: EXAMPLE.get(t, f"a {f}") for f, t in fields_of.get(k, [])}
            steps.append({"say": f"{who} sends a {k}", "as": who, "send": k, "fields": fs})
    for _, sender, names in spec.report_mandate:
        for r in names:
            steps.append({"say": f"{sender} runs the {r} report", "as": sender.replace("*", "ana"), "report": r})
    for _, sender, graphs in spec.recall:
        for g in graphs:
            steps.append({"say": f"{sender} asks the {g} memory a question", "as": sender.replace("*", "ana"),
                          "recall": g, "question": "what do you remember?"})
    return steps


def check_steps(spec: Spec, steps: list) -> list:
    """Each sample must be something the page can do: a kind, report or graph the spec names."""
    problems = []
    for i, s in enumerate(steps, 1):
        if not s.get("as"):
            problems.append(f"step {i}: say who sends it, with \"as\"")
        if "send" in s and s["send"] not in spec.messages:
            problems.append(f"step {i}: the spec has no message {s['send']}")
        elif "report" in s and s["report"] not in spec.reports:
            problems.append(f"step {i}: the spec has no report {s['report']}")
        elif "recall" in s and s["recall"] not in spec.graphs:
            problems.append(f"step {i}: the spec has no graph {s['recall']}")
        elif "chat" in s and not s.get("to"):
            problems.append(f"step {i}: a chat step says who it is to, with \"to\"")
        elif "chat" in s and not (spec.room or spec.talks):
            problems.append(f"step {i}: the spec has no ## PEOPLE to chat with")
        elif not any(k in s for k in ("send", "report", "recall", "chat")):
            problems.append(f"step {i}: a step sends, reports, recalls or chats")
    return problems


def member_tokens(spec: Spec):
    """For a Brane whose members must sign in, with a secret registered at deploy: a way to make a short test
    token for a step's sender, here on your machine, as `branex member-token` does. None when there is none."""
    m = spec.members or {}
    if m.get("require", "").strip().lower() not in ("yes", "true") or m.get("secret", "").strip() != "registered":
        return None
    family, _, rest = m.get("sender", "").partition(":")
    if rest.strip() != "{sub}":
        return None
    from .members import make_token, secret_for
    secret = secret_for(spec.brane_id)
    if not secret:
        return None
    claim, roles = "", {}
    r = m.get("roles", "").strip()
    if r.startswith("claim "):
        parts = [x.strip() for x in r[len("claim "):].split(",")]
        claim = parts[0]
        for x in parts[1:]:
            if "->" in x:
                role, fam = (y.strip() for y in x.split("->", 1))
                roles[fam] = role
    def token_for(sender: str):
        fam, _, sub = sender.partition(":")
        if not sub or "*" in sub:
            return None
        if fam == family.strip():
            return make_token(secret, m["issuer"], m["audience"], sub, 15)
        if fam in roles and claim:
            return make_token(secret, m["issuer"], m["audience"], sub, 15, {claim: roles[fam]})
        return None
    return token_for


def _stops_everything(code, body) -> bool:
    """A refusal that every later step would meet too: say it once, rather than once a step."""
    why = " ".join(map(str, body.get("problems", [])))
    return code in (0, 401, 404) or (code == 403 and ("not your Brane" in why or "requires members" in why))


def run_live(spec: Spec, steps: list) -> None:
    """Send each sample through the one door, and keep what came back on the step. Members sign in with a
    test token made here; a sender no token can make is skipped, and says why."""
    import os
    from . import client
    from .cli import follow
    b = spec.brane_id
    members = (spec.members or {}).get("require", "").strip().lower() in ("yes", "true")
    tokens = member_tokens(spec) if members else None
    stopped = None
    for i, s in enumerate(steps, 1):
        if stopped:
            s["got"] = {"code": None, "body": {"problems": [f"not sent: the door's answer to step {stopped} would be the same for every step"]}}
            continue
        token = None
        if members:
            token = tokens(s["as"]) if tokens else None
            if not token:
                why = (f"{s['as']} can't sign in as a member of {b}: its tokens make senders like "
                       f"{(spec.members or {}).get('sender', '')}" if tokens else
                       f"{b} requires members, and no test token can be made here: deploy it first, or see branex member-token")
                s["got"] = {"code": None, "body": {"problems": [why]}}
                continue
        before = os.environ.get("BRANEX_MEMBER_TOKEN")
        if token:
            os.environ["BRANEX_MEMBER_TOKEN"] = token
        try:
            if "send" in s:
                code, body = client.send(b, s["as"], s["send"], s.get("fields", {}))
                s["got"] = {"code": code, "body": body}
                if code == 200 and body.get("decision") == "accepted":
                    s["then"] = follow(b, body)
            elif "report" in s:
                code, body = client.report(b, s["as"], s["report"], 20)
                s["got"] = {"code": code, "body": body}
            elif "chat" in s:
                code, body = client.say(b, s["as"], s["to"], s["chat"], s.get("speak_as", ""))
                s["got"] = {"code": code, "body": body}
            else:
                code, body = client.recall(b, s["as"], s["recall"], s.get("question", ""), s.get("k", 3))
                s["got"] = {"code": code, "body": body}
        finally:
            if before is None:
                os.environ.pop("BRANEX_MEMBER_TOKEN", None)
            else:
                os.environ["BRANEX_MEMBER_TOKEN"] = before
        if _stops_everything(code, body):
            stopped = i


def _who(sender: str, host: str, keyed: bool) -> str:
    return (f'<div class="who"><label>Send as</label><input value="{esc(sender)}" readonly class="filled">'
            f'<label>BraneX</label><input value="{esc(host)}" readonly size="22">'
            f'<label>Key</label><input value="{"••••••••" if keyed else ""}" readonly size="9" placeholder="Builder&#39;s key"></div>')


CURRENCY = {"code": None, "scores": {}}


def _with_levels(text: str, fields: dict | None) -> str:
    """urgency=2.06 -> urgency=2.06 (urgent), for each score question the spec names."""
    for k, v in (fields or {}).items():
        lv = CURRENCY["scores"].get(k)
        if lv and isinstance(v, (int, float)) and not isinstance(v, bool):
            name = lv[max(0, min(len(lv) - 1, round(v)))]
            text = text.replace(f"{k}={v}", f"{k}={v} ({name})", 1)
    return text


def _journal(lines: list) -> str:
    rows = []
    for l in lines:
        fields = _with_levels(fields_text(l.get("fields"), CURRENCY["code"]), l.get("fields"))
        dec = l.get("decision", "")
        what = esc(fields) if dec == "accepted" else ((f'<span class="mono">{esc(fields)}</span> · ' if fields else "") + esc(l.get("reason", "")))
        rows.append(f'<tr class="{esc(dec)}"><td class="mono">{esc(l.get("seq"))}</td><td>{esc(l.get("from"))}</td>'
                    f'<td>{esc(l.get("to") or "")}</td><td>{esc(l.get("kind"))}</td><td><span class="tag">{esc(dec)}</span></td><td>{what}</td></tr>')
    return ('<table><thead><tr><th>#</th><th>From</th><th>To</th><th>Kind</th><th></th><th>Fields or reason</th></tr></thead><tbody>'
            + "".join(rows) + "</tbody></table>")


def _problem(got: dict) -> str:
    probs = got["body"].get("problems") or [got["body"].get("reason") or "no answer"]
    if got["code"] is None:
        return f'<p class="hint">{esc("; ".join(map(str, probs)))}</p>'
    return f'<p class="no">The door said no ({esc(got["code"] or "no connection")}): {esc("; ".join(map(str, probs)))}</p>'


def _came_back(s: dict) -> str:
    got = s.get("got")
    if got is None:
        return ('<div class="back pending"><b>What comes back</b><p class="hint">Deploy the Brane, then run '
                '<code>branex guide … --live</code> to fill this in with your Brane\'s real answer.</p></div>')
    body = got["body"]
    if got["code"] is None:
        return f'<div class="back pending"><b>Not sent</b>{_problem(got)}</div>'
    if got["code"] != 200:
        return f'<div class="back"><b>What came back</b>{_problem(got)}</div>'
    if body.get("decision") == "refused":
        return (f'<div class="back"><b>What came back</b><p>The membrane refused it, and said why:</p>{_journal([body])}'
                '<p class="hint">A refusal is an answer too. It is in the journal, with its reason.</p></div>')
    if "send" in s:
        then = s.get("then", [])
        note = ""
        if any(l.get("decision") == "proposed" for l in then):
            note += '<p class="hint"><b>proposed</b> is the decision model naming what it sees, and how sure it is. A rule decides.</p>'
        if any(l.get("decision") in ("refused", "held") for l in then):
            note += '<p class="hint"><b>refused</b> or <b>held</b> is a rule at work. The reason says which rule, and why.</p>'
        return (f'<div class="back"><b>What came back</b><p>Under the Send button: <span class="ok">#{esc(body.get("seq"))} accepted, to '
                f'<b>{esc(body.get("to"))}</b></span>. In the journal, newest last:</p>{_journal([body] + then)}{note}</div>')
    if "report" in s:
        res = body.get("result", {})
        head = "".join(f"<th>{esc(f)}</th>" for f in res.get("fields", []))
        rows = "".join("<tr>" + "".join(f"<td>{esc(v)}</td>" for v in r) + "</tr>" for r in res.get("rows", []))
        return (f'<div class="back"><b>What came back</b><table><tr>{head}</tr>{rows}</table>'
                f'<p class="hint">{len(res.get("rows", []))} row{"" if len(res.get("rows", [])) == 1 else "s"}, {esc(res.get("ms", 0))} ms, journaled as #{esc(body.get("seq"))}</p></div>')
    mems = body.get("memories", [])
    rows = "".join(f'<tr><td class="mono">{m.get("score", 0):.3f}</td><td>{esc(m["memory"].get("sender"))}</td><td>{esc(m["memory"].get("kind"))}</td>'
                   f'<td>{esc(fields_text(m["memory"].get("fields"), CURRENCY["code"]))}</td></tr>' for m in mems)
    return (f'<div class="back"><b>What came back</b><p>The nearest memories, by meaning, with how near each one is:</p>'
            f'<table>{rows}</table><p class="hint">Journaled as #{esc(body.get("seq"))}</p></div>')


def _panel(spec: Spec, s: dict) -> tuple[str, str]:
    """The page's own panel, with this step's values filled in. Returns (panel, what to do)."""
    if "send" in s:
        kind = s["send"]
        fs = [(f.split(":")[0].strip(), f.split(":")[1].strip())
              for f in split_list(spec.messages[kind].fields.get("fields", "")) if ":" in f]
        vals = s.get("fields", {})
        inputs = "".join(f'<div class="row"><span class="fl">{esc(f)} <i>{esc(t)}</i></span>'
                         f'<input value="{esc(vals.get(f, ""))}" readonly class="{"filled" if f in vals else ""}"></div>' for f, t in fs)
        panel = (f'<section class="card"><h2>Send a message</h2><div class="row"><select disabled class="filled"><option>{esc(kind)}</option></select></div>'
                 f'{inputs or "<div class=hint>No fields.</div>"}<div class="row"><button class="press">Send</button></div></section>')
        todo = [f"In <b>Send as</b>, type <code>{esc(s['as'])}</code>", f"In <b>Send a message</b>, pick <code>{esc(kind)}</code>"]
        if fs:
            todo.append("Fill in " + ", ".join(f"<b>{esc(f)}</b>" for f, _ in fs))
        todo.append("Press <b>Send</b>")
        return panel, "".join(f"<li>{t}</li>" for t in todo)
    if "report" in s:
        chips = "".join(f'<button class="{"press" if r == s["report"] else "ghost"}">{esc(r)}</button>' for r in spec.reports)
        panel = f'<section class="card"><h2>Reports</h2><div class="row chips">{chips}</div></section>'
        return panel, f"<li>In <b>Send as</b>, type <code>{esc(s['as'])}</code></li><li>Under <b>Reports</b>, press <b>{esc(s['report'])}</b></li>"
    opts = "".join(f"<option{' selected' if g == s['recall'] else ''}>{esc(g)}</option>" for g in spec.graphs)
    panel = (f'<section class="card"><h2>Recall from memory</h2><div class="row"><select disabled class="filled">{opts}</select></div>'
             f'<div class="row"><input value="{esc(s.get("question", ""))}" readonly class="filled"><button class="press">Recall</button></div></section>')
    return panel, (f"<li>In <b>Send as</b>, type <code>{esc(s['as'])}</code></li><li>Under <b>Recall from memory</b>, pick "
                   f"<code>{esc(s['recall'])}</code></li><li>Ask: <i>{esc(s.get('question', ''))}</i></li><li>Press <b>Recall</b></li>")


def _style() -> str:
    page = resources.files("branex").joinpath("ui_template.html").read_text(encoding="utf-8")
    css = page[page.index("<style>") + 7:page.index("</style>")].replace("__INSIGHT_CSS__", "")
    return css + """
:root{--prop:#3d5aa8;--prop-soft:#e7ecf8}
@media (prefers-color-scheme:dark){:root{--prop:#9db2ec;--prop-soft:#222a3d}}
.proposed .tag{background:var(--prop-soft);color:var(--prop)}
.wrap{max-width:1040px;margin:0 auto;padding:8px 20px 40px}
.lead{color:var(--muted);max-width:720px}
.step{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:14px;margin:22px 0;padding-top:18px;border-top:1px solid var(--line)}
@media (max-width:860px){.step{grid-template-columns:minmax(0,1fr)}.wrap{padding:8px 16px 32px}}
.step>h3{grid-column:1/-1;margin:0;font-size:17px;display:flex;gap:10px;align-items:baseline}
.n{display:inline-grid;place-items:center;min-width:28px;height:28px;border-radius:99px;background:var(--accent);color:#fff;font-size:14px}
.screen{display:grid;gap:10px;align-content:start}
.screen .who{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px}
.filled{border-color:var(--accent);background:var(--accent-soft)}
button.press{box-shadow:0 0 0 3px var(--card),0 0 0 5px var(--accent)}
.fl{flex:0 0 120px!important;color:var(--muted);font-size:13px}.fl i{font-style:normal;opacity:.7}
.chips button{flex:0 0 auto}
ol.todo{margin:0 0 10px;padding-left:20px;line-height:1.8}
.back{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px;overflow:auto}
.back.pending{border-style:dashed}.back p{margin:6px 0}
.ok{color:var(--accent)}.no{color:var(--refused)}
.map{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;margin:14px 0}
.map div{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 12px}
.map b{display:block;font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin-bottom:4px}
.views{display:flex;gap:8px;flex-wrap:wrap;margin:18px 0 0}.views button.on,.tabs button.on{background:var(--accent-soft);border-color:var(--accent)}
.tabs,.pager{display:none}body.tabbed .tabs{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0 0}body.tabbed .pager{display:flex;gap:10px;align-items:center;justify-content:space-between;margin-top:8px}
.tabs button{display:flex;gap:8px;align-items:center;text-align:left;color:var(--ink);flex:1 1 200px}.tabs .n{min-width:22px;height:22px;font-size:12px}
body.tabbed #steps .step:first-child,body.tabbed #steps .step:not([hidden]){border-top:0}
button:disabled{opacity:.4;cursor:default}
#steps .step[hidden]{display:none}
header{max-width:1040px;margin:0 auto;padding:18px 20px 0}
@media (max-width:860px){header{padding:16px 16px 0}}
.screen select{-webkit-appearance:none;appearance:none;padding-right:28px;background-image:linear-gradient(45deg,transparent 50%,var(--muted) 50%),linear-gradient(135deg,var(--muted) 50%,transparent 50%);background-position:calc(100% - 15px) 50%,calc(100% - 10px) 50%;background-size:5px 5px;background-repeat:no-repeat;opacity:1}
code{font-family:ui-monospace,Menlo,monospace;font-size:12px;background:var(--bg);border:1px solid var(--line);border-radius:5px;padding:0 4px}
"""


def render(spec: Spec, steps: list, host: str, live: bool, file: str = "") -> str:
    title = spec.flow.get("name") or spec.brane_id
    CURRENCY["code"] = (spec.params.get("currency") or "").strip() or None
    from .ui import scores
    CURRENCY["scores"] = scores(spec)
    senders = list(dict.fromkeys([s for _, s, _ in spec.membrane + spec.recall + spec.report_mandate]))
    family = next((x[:-1] for x in senders if x.endswith("*")), "")
    star = (f'A <code>*</code> means any name: <code>{esc(family)}ana</code>, <code>{esc(family)}ben</code>.' if family else "")
    sends = "".join(f"<li><code>{esc(s)}</code> may send {esc(', '.join(k))}</li>" for _, s, k in spec.membrane)
    cards = []
    for i, s in enumerate(steps, 1):
        panel, todo = _panel(spec, s)
        cards.append(f'<section class="step"><h3><span class="n">{i}</span>{esc(s.get("say", ""))}</h3>'
                     f'<div class="screen">{_who(s["as"], host, True)}{panel}</div>'
                     f'<div><ol class="todo">{todo}</ol>{_came_back(s)}</div></section>')
    consts = ""
    if spec.params:
        rows = "".join(f'<tr><td class="mono">{esc(k)}</td><td>{esc(v)}</td></tr>' for k, v in spec.params.items())
        consts = (f'<section class="step"><h3><span class="n">{len(steps) + 1}</span>Change a business number, without a redeploy</h3>'
                  f'<div class="screen"><section class="card"><h2>Constants: yours, as the Builder</h2><table><tr><th>Name</th><th>Value</th></tr>{rows}</table></section></div>'
                  f'<div><ol class="todo"><li>Put your Builder&#39;s <b>Key</b> in the top bar</li><li>Under <b>Constants</b>, pick a name and type a new value</li>'
                  f'<li>Press <b>Set</b>. It is checked against its kind, takes effect at once, and is journaled</li></ol></div></section>')
    how = ("Every answer below is this Brane's own, sent through the one door when this guide was made."
           if live else "The values are filled in from samples.json. Run it again with <code>--live</code> after you deploy, to add your Brane's real answers.")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)} · Guide</title><style>{_style()}</style></head><body>
<header><div><h1>{esc(title)}: how to use its page</h1><p>{esc(spec.flow.get("desc", "").strip())}</p></div></header>
<div class="wrap">
<p class="lead">This guide is for the page <code>branex ui {esc(file or spec.brane_id + '.brane')}</code> writes, <code>{esc(Path(file).stem if file else spec.brane_id)}.html</code>, in the same folder. Everything on it goes through one door, as a message.
The Brane interprets each one by its own rules, and every answer lands in the journal with its reason. {how}</p>
<div class="map">
<div><b>Send as</b>Who is speaking. The membrane decides what each sender may do:<ul>{sends}</ul></div>
<div><b>Send a message</b>Pick a kind, fill in its fields, press Send.</div>
<div><b>Recall · Reports</b>Ask the memory by meaning, or run a report on the kept tables.</div>
<div><b>Journal</b>Every message, accepted, proposed, refused or held, with the reason.</div>
</div>
<p class="hint">Senders on this Brane: {", ".join(f"<code>{esc(s)}</code>" for s in senders)}. {star}</p>
<div class="views" role="tablist" aria-label="View">
<button class="ghost on" data-view="page" role="tab" aria-selected="true">All steps on one page</button>
<button class="ghost" data-view="tabs" role="tab" aria-selected="false">One step at a time</button></div>
<nav class="tabs" aria-label="Steps"></nav>
<div id="steps">{"".join(cards)}{consts}</div>
<div class="pager"><button class="ghost" id="back">Back</button><span class="hint" id="where"></span><button id="next">Next</button></div>
</div>
<script>
(() => {{
  const steps = [...document.querySelectorAll("#steps > .step")], tabs = document.querySelector(".tabs");
  const views = document.querySelectorAll(".views button");
  let view = "page", at = 0;
  try {{ view = localStorage.getItem("branex-guide-view") || "page"; }} catch (e) {{}}
  steps.forEach((st, i) => {{
    const b = document.createElement("button");
    b.className = "ghost"; b.setAttribute("role", "tab");
    b.innerHTML = `<span class="n">${{i + 1}}</span>${{st.querySelector("h3").textContent.replace(/^\\d+/, "")}}`;
    b.onclick = () => {{ at = i; draw(); }};
    tabs.appendChild(b);
  }});
  function draw() {{
    const tabbed = view === "tabs";
    document.body.classList.toggle("tabbed", tabbed);
    views.forEach(v => {{ const on = v.dataset.view === view; v.classList.toggle("on", on); v.setAttribute("aria-selected", on); }});
    steps.forEach((st, i) => st.hidden = tabbed && i !== at);
    [...tabs.children].forEach((t, i) => {{ t.classList.toggle("on", i === at); t.setAttribute("aria-selected", i === at); }});
    document.getElementById("where").textContent = `Step ${{at + 1}} of ${{steps.length}}`;
    document.getElementById("back").disabled = at === 0;
    document.getElementById("next").disabled = at === steps.length - 1;
  }}
  views.forEach(v => v.onclick = () => {{ view = v.dataset.view; try {{ localStorage.setItem("branex-guide-view", view); }} catch (e) {{}} draw(); }});
  document.getElementById("back").onclick = () => {{ at = Math.max(0, at - 1); draw(); }};
  document.getElementById("next").onclick = () => {{ at = Math.min(steps.length - 1, at + 1); draw(); }};
  document.addEventListener("keydown", e => {{
    if (view !== "tabs") return;
    if (e.key === "ArrowRight") document.getElementById("next").click();
    if (e.key === "ArrowLeft") document.getElementById("back").click();
  }});
  draw();
}})();
</script></body></html>"""


def make(spec_path: Path, spec: Spec, samples: str, live: bool, out: str) -> int:
    from . import client
    sp = Path(samples) if samples else spec_path.parent / "samples.json"
    if sp.is_file():
        try:
            steps = json.loads(sp.read_text(encoding="utf-8")).get("steps", [])
        except ValueError as e:
            print(f"{sp}: not JSON ({e})")
            return 1
        made_from = sp.name
    elif samples:
        print(f"branex: no file {samples}")
        return 2
    else:
        steps, made_from = placeholder_steps(spec), "the spec (no samples.json, so the values are made up from the field types)"
    problems = check_steps(spec, steps)
    if problems:
        for p in problems:
            print(f"{sp.name}: {p}")
        return 1
    if live:
        print(f"sending {len(steps)} samples through the door of {spec.brane_id} at {client.host_url()}")
        run_live(spec, steps)
        for i, s in enumerate(steps, 1):
            got, body = s["got"], s["got"]["body"]
            if got["code"] is None:
                what = "; ".join(map(str, body.get("problems", [])))
            elif got["code"] != 200:
                what = f"the door said no ({got['code'] or 'no connection'}): " + "; ".join(map(str, body.get("problems", [])))
            elif body.get("decision") == "refused":
                what = "refused: " + body.get("reason", "")
            elif "report" in s:
                n = len(body.get('result', {}).get('rows', []))
                what = f"{n} row{'' if n == 1 else 's'}"
            elif "recall" in s:
                n = len(body.get('memories', []))
                what = f"{n} {'memory' if n == 1 else 'memories'}"
            else:
                n = len(s.get("then", []))
                what = "accepted" + (f", then {n} line{'s' if n != 1 else ''} more" if n else "")
            print(f"  step {i}: {what}")
    target = Path(out) if out else spec_path.parent / f"{spec.brane_id}-guide.html"
    target.write_text(render(spec, steps, client.host_url(), live, spec_path.name), encoding="utf-8")
    print(f"wrote {target}: {len(steps)} steps from {made_from}{', with real answers' if live else ''}. Open it in your browser")
    return 0
