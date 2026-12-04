"""branex ui: a local frontend generated from the spec. Plain HTML and JavaScript,
no build step. It works the Brane through messages only, and draws the Brane:
its membrane, its agents, its memory, and every wired flow between them."""
from __future__ import annotations

import html
import json
import re
from importlib import resources

from .constants import DIGITS
from .spec import Spec, split_list


def choices(spec: Spec) -> dict:
    """A field a rule looks up in the constants (constants.price[item]) can only take the names the
    constants list (price.sourdough, price.rye...): the page offers those, and nothing to type."""
    out = {}
    for a in spec.agents.values():
        for key, value in a.fields.items():
            if key.split(" ")[0] in ("gate", "figure"):
                for base, field in re.findall(r"constants\.([\w.-]+)\[(\w+)\]", value):
                    names = sorted(k[len(base) + 1:] for k in spec.params if k.startswith(base + "."))
                    if names:
                        out[field] = sorted(set(out.get(field, [])) | set(names))
    return out


def counters(spec: Spec) -> dict:
    """A kind gated on who first used its own key (gate Order: ..., owner = orders[order].sender, with
    on Order: keep orders by order) takes a new number each time: the page fills in the next one."""
    out = {}
    for a in spec.agents.values():
        for key, value in a.fields.items():
            if key.startswith("gate "):
                kind = key[5:]
                for table, field in re.findall(r"([\w-]+)\[(\w+)\]\.sender", value):
                    # a number the Brane's own senders make up (id, order), not one from elsewhere (a sale's order_no)
                    if field in ("id", "order") and re.search(rf"keep {re.escape(table)} by {re.escape(field)}\b", a.fields.get(f"on {kind}", "")):
                        out[kind] = field
    return out


def scores(spec: Spec) -> dict:
    """Each score question's levels, in order: a score of 2.06 reads as the level nearest it."""
    return {n: [o.strip() for o in q.fields.get("options", "").split(",") if o.strip()]
            for n, q in spec.questions.items() if q.fields.get("type") == "score"}


def _currency(spec: Spec):
    cur = (spec.params.get("currency") or "").strip()
    return cur if cur in DIGITS else None


def model(spec: Spec) -> dict:
    receivers = {}
    for a in spec.agents.values():
        for k in split_list(a.fields.get("accepts", "")):
            receivers.setdefault(k, a.name)
    senders, outside = [], []
    for _, sender, kinds in spec.membrane:
        senders.append(sender)
        for k in kinds:
            outside.append({"sender": sender, "kind": k, "to": receivers.get(k)})
    for _, sender, _ in spec.recall + spec.report_mandate:
        senders.append(sender)
    # ## PEOPLE: the room, who holds which agent, and who may talk with whom
    people = {"room": [w for _, who in spec.room for w in who], "held": {}, "talks": []}
    for _, agent, who in spec.held:
        people["held"].setdefault(agent, []).extend(who)
    for _, who, withs in spec.talks:
        people["talks"].append([who, withs])
    senders += people["room"] + [w for ws in people["held"].values() for w in ws] + [w for w, _ in people["talks"]]
    agents = []
    for a in spec.agents.values():
        wiring = []
        for key, value in a.fields.items():
            if key.startswith("on "):
                for step in split_list(value):
                    w = step.split()
                    if w[:1] == ["send"] and len(w) == 4:
                        wiring.append({"on": key[3:], "kind": w[1], "to": w[3]})
        agents.append({"name": a.name, "archetype": a.fields.get("role", a.fields.get("archetype", "")),
                       "accepts": split_list(a.fields.get("accepts", "")),
                       "writes": split_list(a.fields.get("writes", "")), "wiring": wiring})
    return {
        "brane": spec.brane_id, "name": spec.flow.get("name", ""), "desc": spec.flow.get("desc", ""),
        "senders": list(dict.fromkeys(senders)), "outside": outside, "agents": agents,
        "graphs": list(spec.graphs), "reports": list(spec.reports), "constants": list(spec.params),
        "members": bool(spec.members), "people": people,
        "currency": _currency(spec), "digits": DIGITS.get(_currency(spec) or "", 2), "scores": scores(spec),
        "choices": choices(spec),
        "counters": counters(spec),
        "messages": {m.name: [[f.split(":")[0].strip(), f.split(":")[1].strip()]
                              for f in split_list(m.fields.get("fields", "")) if ":" in f]
                     for m in spec.messages.values()},
    }


def _inline(s: str) -> str:
    s = html.escape(s, quote=False)
    codes = []   # code is kept as written: no bold or italics inside it (customer:* stays customer:*)
    s = re.sub(r"`([^`]+)`", lambda m: codes.append(m.group(1)) or f"\x00{len(codes) - 1}\x00", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<![*\w])\*([^*]+)\*(?![*\w])", r"<i>\1</i>", s)
    s = re.sub(r"\x00(\d+)\x00", lambda m: f"<code>{codes[int(m.group(1))]}</code>", s)
    def link(m):
        text, url = m.group(1), m.group(2)
        if url.endswith("UI-Guide.md"):
            return f'<a href="#" data-guide="ui">{text}</a>'
        if url.endswith("Builders-Guide.md"):
            return f'<a href="#" data-guide="dev">{text}</a>'
        if url.startswith("http"):
            return f'<a href="{url}" target="_blank" rel="noopener">{text}</a>'
        if re.match(r"^[\w-]+\.html(#[\w-]*)?$", url):
            return f'<a href="{url}">{text}</a>'
        return text
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", link, s)


def guide_html(md: str) -> str:
    """Just enough Markdown for the guides: headings, paragraphs, lists, tables, code."""
    out, lines, i = [], md.splitlines(), 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append("<pre><code>" + html.escape("\n".join(lines[i + 1:j]), quote=False) + "</code></pre>")
            i = j + 1
            continue
        if line.startswith("!["):   # a picture for GitHub's view of the guide; the page and the docs go on without it
            i += 1
            continue
        if line.startswith(">"):
            quote, para = [], []
            while i < len(lines) and lines[i].startswith(">"):
                bit = lines[i][1:].strip()
                if bit:
                    para.append(bit)
                elif para:
                    quote.append(para); para = []
                i += 1
            if para:
                quote.append(para)
            out.append("<blockquote>" + "".join(f"<p>{_inline(' '.join(q))}</p>" for q in quote) + "</blockquote>")
            continue
        m = re.match(r"^(#{1,4}) (.*)$", line)
        if m:
            n = len(m.group(1)) + 1
            out.append(f"<h{n}>{_inline(m.group(2))}</h{n}>")
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", lines[i].strip().strip("|"))]
                if not all(re.match(r"^:?-{3,}:?$", c) for c in cells):
                    rows.append(cells)
                i += 1
            head, body = rows[0], rows[1:]
            out.append("<table><tr>" + "".join(f"<th>{_inline(c)}</th>" for c in head) + "</tr>" +
                       "".join("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>" for r in body) + "</table>")
            continue
        elif re.match(r"^(- |\d+\. )", line):
            tag = "ol" if line[0].isdigit() else "ul"
            items = []
            while i < len(lines) and re.match(r"^(- |\d+\. )", lines[i]):
                items.append(re.sub(r"^(- |\d+\. )", "", lines[i]))
                i += 1
            out.append(f"<{tag}>" + "".join(f"<li>{_inline(x)}</li>" for x in items) + f"</{tag}>")
            continue
        elif line.strip():
            para = [line]
            while i + 1 < len(lines) and lines[i + 1].strip() and not re.match(r"^(#|\||- |\d+\. |```|>)", lines[i + 1]):
                i += 1
                para.append(lines[i])
            out.append("<p>" + _inline(" ".join(para)) + "</p>")
        i += 1
    return "\n".join(out)


def guides() -> dict:
    g = resources.files("branex").joinpath("guides")
    return {"ui": guide_html(g.joinpath("UI-Guide.md").read_text(encoding="utf-8")),
            "dev": guide_html(g.joinpath("Builders-Guide.md").read_text(encoding="utf-8"))}


def _part(name: str) -> str:
    return resources.files("branex").joinpath(name).read_text(encoding="utf-8")


def render_insight(host: str) -> str:
    """The operator's page: insight across every Brane with an admin key, or your own with any key."""
    page = _part("insight_template.html")
    page = page.replace("__INSIGHT_CSS__", _part("insight.css")).replace("__INSIGHT_JS__", _part("insight.js"))
    return page.replace("__HOST__", host.rstrip("/"))


def render(spec: Spec, host: str, ontology: str = "", story: dict | None = None) -> str:
    page = resources.files("branex").joinpath("ui_template.html").read_text(encoding="utf-8")
    data = json.dumps(model(spec)).replace("</", "<\\/")
    title = (spec.flow.get("name") or spec.brane_id).replace("<", "").replace("&", "and")
    gdata = json.dumps(guides()).replace("</", "<\\/")
    page = page.replace("__INSIGHT_CSS__", _part("insight.css")).replace("__INSIGHT_JS__", _part("insight.js"))
    page = page.replace("__ONTOLOGY__", json.dumps(ontology).replace("</", "<\\/"))
    page = page.replace("__STORY__", json.dumps(story).replace("</", "<\\/"))
    return page.replace("__GUIDES__", gdata).replace("__SPEC__", data).replace("__HOST__", host.rstrip("/")).replace("__TITLE__", title)
