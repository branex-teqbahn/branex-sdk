"""Read and check a .brane spec.

A .brane file is a valid full BraneX `.brane.spec`, cut down to what a
Builder writes. Sections start with `## NAME`. Inside a section, lines are
`key: value`, and `key: |` opens a block of indented lines. In record
sections (MESSAGES, GRAPHS, AGENTS, NOTES) each record starts with its own
key: `message:`, `graph:`, `agent:`, `note:`.

`check()` returns every problem it finds, each with its line and reason.
Nothing here talks to the network.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

RECORD_KEYS = {"MESSAGES": "message", "GRAPHS": "graph", "AGENTS": "agent",
               "NOTES": "note", "RULES": "rule", "REPORTS": "report", "QUESTIONS": "question", "STAGES": "stage", "TENDRIL": "tool"}
KNOWN = {"FLOW", "POD", "MEMBRANE", "MEMBERS", "MESSAGES", "PARAMS", "CONSTANTS", "GRAPHS", "QUESTIONS", "AGENTS", "RULES", "REPORTS", "NOTES", "PEOPLE"}
# Sections of the full spec. Allowed, so a full spec still reads, and left to the engine.
FULL_ONLY = {"STAGES", "EVAL", "UI", "TENDRIL"}
# Fields BraneX assigns at deploy time. A Builder's spec does not set them.
ASSIGNED = {"brane_ip", "council", "llm_url", "model"}
ROLES = {"worker", "assistant", "supervisor"}
TYPES = {"text", "int", "float", "bool"}
QUESTION_TYPES = {"choice", "score", "noul"}
QUESTION_KEYS = {"type", "about", "instructions", "options"}
SLUG = re.compile(r"^[a-z][a-z0-9-]{2,39}$")
NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_-]*$")
SENDER = re.compile(r"^[a-z][a-z0-9-]*(:\*|:[a-z0-9-]+)?$")
MEMBRANE_LINE = re.compile(r"^(\S+)\s+may\s+send\s+(.+)$")
RECALL_LINE = re.compile(r"^(\S+)\s+may\s+recall\s+(.+)$")
REPORT_LINE = re.compile(r"^(\S+)\s+may\s+report\s+(.+)$")
ROOM_LINE = re.compile(r"^the\s+room\s+is\s+(.+)$")
HELD_LINE = re.compile(r"^(\S+)\s+is\s+held\s+by\s+(.+)$")
TALK_LINE = re.compile(r"^(\S+)\s+may\s+talk\s+with\s+(.+)$")
READS = ("SELECT", "WITH", "FROM", "VALUES", "TABLE", "DESCRIBE", "SUMMARIZE", "SHOW", "EXPLAIN", "PIVOT", "UNPIVOT")


@dataclass
class Problem:
    line: int
    reason: str

    def __str__(self) -> str:
        return f"line {self.line}: {self.reason}" if self.line else self.reason


@dataclass
class Record:
    key: str
    name: str
    line: int
    fields: dict = field(default_factory=dict)
    lines: dict = field(default_factory=dict)


@dataclass
class Spec:
    flow: dict = field(default_factory=dict)
    pod: dict = field(default_factory=dict)
    params: dict = field(default_factory=dict)
    members: dict = field(default_factory=dict)
    membrane: list = field(default_factory=list)      # (line, sender, [kinds])
    recall: list = field(default_factory=list)        # (line, sender, [graphs])
    report_mandate: list = field(default_factory=list)  # (line, sender, [reports])
    messages: dict = field(default_factory=dict)      # name -> Record
    graphs: dict = field(default_factory=dict)
    agents: dict = field(default_factory=dict)
    notes: dict = field(default_factory=dict)
    rules: dict = field(default_factory=dict)
    reports: dict = field(default_factory=dict)
    questions: dict = field(default_factory=dict)     # name -> Record: what the decision model may be asked
    room: list = field(default_factory=list)          # (line, [who]): ## PEOPLE, the room is ...
    held: list = field(default_factory=list)          # (line, agent, [who]): <agent> is held by ...
    talks: list = field(default_factory=list)         # (line, who, [agents or people]): <who> may talk with ...
    other: dict = field(default_factory=dict)         # full-spec sections, kept as text
    line_of: dict = field(default_factory=dict)       # (section, key) -> line

    @property
    def brane_id(self) -> str:
        return self.flow.get("brane_id", "")


def split_list(value: str) -> list:
    return [v.strip() for v in value.split(",") if v.strip()]


def parse(text: str) -> tuple[Spec, list]:
    spec, problems = Spec(), []
    section, record, block_key, block_target, block_line = None, None, None, None, 0
    seen_sections = {}

    def close_block():
        nonlocal block_key, block_target
        if block_key is not None:
            block_target[block_key] = block_target[block_key].rstrip("\n")
        block_key, block_target = None, None

    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if block_key is not None:
            if line.startswith("  ") or not line.strip():
                block_target[block_key] += line[2:] + "\n"
                continue
            close_block()
        if not line.strip() or line.strip() == "---" or (line.startswith("#") and not line.startswith("## ")):
            continue
        if line.startswith("## "):
            section, record = line[3:].strip().upper(), None
            if section in seen_sections:
                problems.append(Problem(n, f"section ## {section} appears twice (first on line {seen_sections[section]})"))
            seen_sections[section] = n
            if section not in KNOWN and section not in FULL_ONLY:
                problems.append(Problem(n, f"unknown section ## {section}"))
            if section in FULL_ONLY:
                spec.other[section] = n
            continue
        if section is None:
            problems.append(Problem(n, "text before the first ## section"))
            continue
        if section in FULL_ONLY or section not in KNOWN:
            continue
        if section == "PEOPLE":
            s = line.strip()
            if m := ROOM_LINE.match(s):
                spec.room.append((n, split_list(m.group(1))))
            elif m := HELD_LINE.match(s):
                spec.held.append((n, m.group(1), split_list(m.group(2))))
            elif m := TALK_LINE.match(s):
                spec.talks.append((n, m.group(1), split_list(m.group(2))))
            else:
                problems.append(Problem(n, "a PEOPLE line reads: the room is <who>, or <agent> is held by <who>, or <who> may talk with <agent or who>"))
            continue
        if section == "MEMBRANE":
            rp = REPORT_LINE.match(line.strip())
            if rp:
                spec.report_mandate.append((n, rp.group(1), split_list(rp.group(2))))
                continue
            r = RECALL_LINE.match(line.strip())
            if r:
                spec.recall.append((n, r.group(1), split_list(r.group(2))))
                continue
            m = MEMBRANE_LINE.match(line.strip())
            if not m:
                problems.append(Problem(n, "a MEMBRANE line reads: <sender> may send <Kind>, <Kind>  or  <sender> may recall <graph>"))
            else:
                spec.membrane.append((n, m.group(1), split_list(m.group(2))))
            continue
        if ":" not in line:
            problems.append(Problem(n, f"expected key: value in ## {section}"))
            continue
        key, value = (s.strip() for s in line.split(":", 1))
        if section in RECORD_KEYS and key == RECORD_KEYS[section]:
            record = Record(key, value, n)
            table = {"MESSAGES": spec.messages, "GRAPHS": spec.graphs, "AGENTS": spec.agents,
                     "NOTES": spec.notes, "RULES": spec.rules, "REPORTS": spec.reports, "QUESTIONS": spec.questions}[section]
            if value in table:
                problems.append(Problem(n, f"{key} '{value}' is declared twice (first on line {table[value].line})"))
            elif not NAME.match(value):
                problems.append(Problem(n, f"{key} name '{value}' should be letters, digits, - or _"))
            table[value] = record
            continue
        if section in RECORD_KEYS:
            if record is None:
                problems.append(Problem(n, f"'{key}' comes before the first {RECORD_KEYS[section]}:"))
                continue
            target = record.fields
            record.lines[key] = n
        else:
            target = {"FLOW": spec.flow, "POD": spec.pod, "PARAMS": spec.params, "CONSTANTS": spec.params, "MEMBERS": spec.members}[section]
            spec.line_of[("CONSTANTS" if section == "PARAMS" else section, key)] = n
        if value == "|":
            block_key, block_target, block_line = key, target, n
            target[key] = ""
        else:
            target[key] = value
    close_block()
    return spec, problems


def check(text: str) -> tuple[Spec, list]:
    spec, problems = parse(text)
    p = problems.append

    # FLOW
    for key in ("name", "brane_id"):
        if key not in spec.flow:
            p(Problem(0, f"## FLOW needs {key}:"))
    if spec.brane_id and not SLUG.match(spec.brane_id):
        p(Problem(spec.line_of.get(("FLOW", "brane_id"), 0),
                  "brane_id is 3 to 40 characters: lowercase letters, digits and -, starting with a letter"))
    for key in ASSIGNED:
        if key in spec.flow:
            p(Problem(spec.line_of[("FLOW", key)], f"{key} is assigned by BraneX at deploy time. Leave it out"))
    for section in ("MEMBRANE", "MESSAGES", "AGENTS"):
        if not {"MEMBRANE": spec.membrane, "MESSAGES": spec.messages, "AGENTS": spec.agents}[section]:
            p(Problem(0, f"## {section} is empty or missing"))

    # MESSAGES
    for m in spec.messages.values():
        for f in split_list(m.fields.get("fields", "")):
            if ":" not in f:
                p(Problem(m.lines.get("fields", m.line), f"field '{f}' of {m.name} reads name: type"))
                continue
            fname, ftype = (s.strip() for s in f.split(":", 1))
            if ftype not in TYPES:
                p(Problem(m.lines.get("fields", m.line),
                          f"field {fname} of {m.name} has type '{ftype}'. Types are {', '.join(sorted(TYPES))}"))

    # AGENTS
    for a in spec.agents.values():
        # an agent's role: (archetype: is its earlier name, still read; the Library's archetypes are whole Branes)
        key = "role" if "role" in a.fields else "archetype"
        arch = a.fields.get(key)
        if not arch:
            p(Problem(a.line, f"agent {a.name} needs a role: ({', '.join(sorted(ROLES))})"))
        elif arch not in ROLES:
            p(Problem(a.lines[key], f"agent {a.name}: role '{arch}' is not one BraneX offers yet ({', '.join(sorted(ROLES))})"))
        for kind in split_list(a.fields.get("accepts", "")):
            if kind not in spec.messages:
                p(Problem(a.lines["accepts"], f"agent {a.name} accepts {kind}, which ## MESSAGES does not declare"))
        for target in split_list(a.fields.get("sends", "")) + split_list(a.fields.get("spawns", "")):
            if target not in spec.agents:
                p(Problem(a.lines.get("sends", a.line), f"agent {a.name} names {target}, which is not an agent"))
        for g in split_list(a.fields.get("writes", "")):
            if g not in spec.graphs:
                p(Problem(a.lines["writes"], f"agent {a.name} writes {g}, which ## GRAPHS does not declare"))
        for key in ASSIGNED & a.fields.keys():
            p(Problem(a.lines[key], f"agent {a.name}: {key} is assigned by BraneX. Leave it out"))

    # AGENTS: wiring (on), gates and figures
    fields_of = {m.name: [f.split(":")[0].strip() for f in split_list(m.fields.get("fields", ""))]
                 for m in spec.messages.values()}
    for a in spec.agents.values():
        accepted = split_list(a.fields.get("accepts", ""))
        sends = split_list(a.fields.get("sends", "")) + split_list(a.fields.get("spawns", ""))
        for key, value in a.fields.items():
            ln = a.lines.get(key, a.line)
            verb, _, arg = key.partition(" ")
            if verb == "on":
                if arg not in accepted:
                    p(Problem(ln, f"agent {a.name}: on {arg}, but it does not accept {arg}"))
                for step in split_list(value):
                    words = step.split()
                    if words[:1] == ["send"] and len(words) == 4 and words[2] == "to":
                        if words[1] not in spec.messages:
                            p(Problem(ln, f"agent {a.name}: send {words[1]}, which ## MESSAGES does not declare"))
                        if words[3] not in sends:
                            p(Problem(ln, f"agent {a.name}: send to {words[3]}, which is not in its sends:"))
                    elif words[:1] == ["remember"] and len(words) == 2:
                        if words[1] not in split_list(a.fields.get("writes", "")):
                            p(Problem(ln, f"agent {a.name}: remember {words[1]}, which is not in its writes:"))
                    elif words[:1] == ["keep"] and len(words) == 4 and words[2] == "by":
                        if words[3] not in fields_of.get(arg, []):
                            p(Problem(ln, f"agent {a.name}: keep {words[1]} by {words[3]}, which {arg} does not carry"))
                    else:
                        p(Problem(ln, f"agent {a.name}: '{step}' is not wiring. Steps are: send <Kind> to <agent>, remember <graph>, keep <name> by <field>. Decisions go in ## RULES"))
            elif verb == "ask":
                if arg not in accepted:
                    p(Problem(ln, f"agent {a.name}: ask {arg}, but it does not accept {arg}"))
                for qn in split_list(value):
                    q = spec.questions.get(qn)
                    if q is None:
                        p(Problem(ln, f"agent {a.name}: ask {qn}, which ## QUESTIONS does not declare"))
                        continue
                    for f in split_list(q.fields.get("about", "")):
                        if f not in fields_of.get(arg, []):
                            p(Problem(q.lines.get("about", q.line), f"question {qn} is about {f}, which {arg} does not carry"))
                    for added in (qn, f"{qn}_p"):
                        if added in fields_of.get(arg, []):
                            p(Problem(ln, f"{arg} already has a field {added}: ask {qn} fills it with the model's answer"))
            elif verb in ("gate", "figure"):
                kind, _, fname = arg.partition(".")
                rule, binds = parse_use(value)
                if verb == "gate" and arg not in accepted:
                    p(Problem(ln, f"agent {a.name}: gate {arg}, but it does not accept {arg}"))
                if verb == "figure" and fname not in fields_of.get(kind, []):
                    p(Problem(ln, f"agent {a.name}: figure {arg}, but {kind} has no field {fname}"))
                if rule not in spec.rules:
                    p(Problem(ln, f"agent {a.name}: {verb} {arg} names rule {rule}, which ## RULES does not declare"))
                kept = kept_tables(a)
                for name, src in binds.items():
                    why = check_source(src, kept, spec.params)
                    if why:
                        p(Problem(ln, f"agent {a.name}: {name} = {src}: {why}"))

    # RULES: each names its file
    for r in spec.rules.values():
        if not r.fields.get("file"):
            p(Problem(r.line, f"rule {r.name} needs file: (its B-rule JSON, beside the spec)"))

    # MEMBRANE: who may send what, and who receives it
    receivers = {}
    for a in spec.agents.values():
        for kind in split_list(a.fields.get("accepts", "")):
            receivers.setdefault(kind, []).append(a.name)
    for n, sender, kinds in spec.membrane:
        if not SENDER.match(sender):
            p(Problem(n, f"sender '{sender}' reads name, name:* or name:id in lowercase"))
        for kind in kinds:
            if kind not in spec.messages:
                p(Problem(n, f"{sender} may send {kind}, which ## MESSAGES does not declare"))
            elif kind not in receivers:
                p(Problem(n, f"{sender} may send {kind}, but no agent accepts it"))
            elif len(receivers[kind]) > 1:
                p(Problem(n, f"{kind} from outside would reach {' and '.join(receivers[kind])}. Exactly one agent may accept it"))

    # PEOPLE: who holds which agent, and who may talk with whom. Chat never decides: no rule reads it
    held = {}
    for n, agent, who in spec.held:
        if agent not in spec.agents:
            p(Problem(n, f"{agent} is held by someone, but {agent} is not an agent"))
        held.setdefault(agent, []).extend(who)
    for n, who in spec.room:
        for w in who:
            if not SENDER.match(w):
                p(Problem(n, f"'{w}' in the room reads name, name:* or name:id in lowercase"))
    for n, who, withs in spec.talks:
        if not SENDER.match(who):
            p(Problem(n, f"sender '{who}' reads name, name:* or name:id in lowercase"))
        for w in withs:
            if w in spec.agents and w not in held:
                p(Problem(n, f"{who} may talk with {w}, but no one holds {w} to answer: add {w} is held by <who>"))
            elif w not in spec.agents and not SENDER.match(w):
                p(Problem(n, f"{who} may talk with {w}: an agent, or a person as owner or staff:*"))

    for n, sender, reports in spec.report_mandate:
        for r in reports:
            if r not in spec.reports:
                p(Problem(n, f"{sender} may report {r}, which ## REPORTS does not declare"))
    for r in spec.reports.values():
        sql = r.fields.get("sql", "").strip()
        first = re.match(r"[A-Za-z]*", sql).group(0).upper()
        if not sql:
            p(Problem(r.line, f"report {r.name} needs sql:"))
        elif first not in READS:
            p(Problem(r.lines.get("sql", r.line), f"report {r.name}: {first or 'this'} is not a read. A report begins with SELECT or WITH"))
        elif ";" in sql.rstrip().rstrip(";"):
            p(Problem(r.lines.get("sql", r.line), f"report {r.name}: one statement only"))
        for h in sorted(set(re.findall(r"\{[^{}]*\}", sql))):
            if h != "{me}":
                p(Problem(r.lines.get("sql", r.line), f"report {r.name}: {h} is not something BraneX fills in. Only {{me}}, the sender asking"))
        if re.search(r"['\"]\{me\}['\"]", sql):
            p(Problem(r.lines.get("sql", r.line), f"report {r.name}: write {{me}} without quotes. BraneX quotes the sender itself"))
    for n, sender, graphs in spec.recall:
        if not SENDER.match(sender):
            p(Problem(n, f"sender '{sender}' reads name, name:* or name:id in lowercase"))
        for g in graphs:
            if g not in spec.graphs:
                p(Problem(n, f"{sender} may recall {g}, which ## GRAPHS does not declare"))

    # MEMBERS: the Builder's own sign-in
    if spec.members:
        m, ln = spec.members, lambda k: spec.line_of.get(("MEMBERS", k), 0)
        for key in ("issuer", "audience", "sender"):
            if not m.get(key):
                p(Problem(0, f"## MEMBERS needs {key}:"))
        if m.get("sender") and not re.match(r"^[a-z][a-z0-9-]*:.*\{sub\}", m["sender"]):
            p(Problem(ln("sender"), "## MEMBERS sender: reads family:{sub}, for example customer:{sub}"))
        jwks, secret = m.get("jwks"), m.get("secret")
        if jwks and secret:
            p(Problem(ln("secret"), "## MEMBERS takes jwks: or secret: registered, not both"))
        elif not jwks and secret != "registered":
            p(Problem(ln("secret") or ln("jwks"), "## MEMBERS needs jwks: <the issuer's keys address> or secret: registered"))
        elif jwks and not jwks.startswith("https://"):
            p(Problem(ln("jwks"), "## MEMBERS jwks: must be an https address"))
        roles = m.get("roles", "")
        if roles and not roles.strip().startswith("claim "):
            p(Problem(ln("roles"), "## MEMBERS roles: names the claim first, for example: claim role, admin -> owner"))
        if m.get("require", "no") not in ("yes", "no"):
            p(Problem(ln("require"), "## MEMBERS require: is yes or no"))
        families = {m["sender"].split(":")[0]} if m.get("sender") else set()
        for part in roles.split(",")[1:]:
            if "->" in part:
                families.add(part.split("->")[1].strip())
        if m.get("require") == "yes":
            for n, sender, _ in spec.membrane + spec.recall + spec.report_mandate:
                if sender in families:
                    p(Problem(n, f"members become {sender}:<their id>, so a bare '{sender}' never matches one. Write {sender}:*"))

    # CONSTANTS: each reads, and money is in the Brane's one currency
    from .constants import check as check_constants
    for name, why in check_constants(spec.params):
        p(Problem(spec.line_of.get(("CONSTANTS", name), 0), why))

    # QUESTIONS: what the decision model may be asked. It proposes; a rule decides
    for q in spec.questions.values():
        for key in q.fields:
            if key not in QUESTION_KEYS:
                p(Problem(q.lines[key], f"question {q.name} takes type, about, instructions and options, not {key}"))
        qt = q.fields.get("type", "")
        opts = split_list(q.fields.get("options", ""))
        labels = [o.split("=", 1)[0].strip() for o in opts]
        ln = q.lines.get("options", q.line)
        if qt not in QUESTION_TYPES:
            p(Problem(q.lines.get("type", q.line), f"question {q.name}: type is choice, score or noul" + (f", not {qt}" if qt else "")))
        elif qt in ("choice", "score") and len(opts) < 2:
            p(Problem(ln, f"question {q.name}: a {qt} needs at least two options, comma-separated"))
        elif qt == "noul" and any(l not in ("true", "false") for l in labels):
            p(Problem(ln, f"question {q.name}: a noul's options are only true = ... and false = ..."))
        if qt == "choice":
            described = False
            for o in opts:
                if "=" in o:
                    described = True
                elif described:
                    p(Problem(ln, f"question {q.name}: the option '{o}' follows one that says what it means, so it must too. "
                                  f"A description can't contain a comma: write 'a or b' or 'a and b'"))
                    break
        if qt == "score" and any("=" in o for o in opts):
            p(Problem(ln, f"question {q.name}: a score's options are levels, lowest first, without ="))
        if not q.fields.get("instructions", "").strip():
            p(Problem(q.line, f"question {q.name} needs instructions: what to judge"))
        dup = {l for l in labels if labels.count(l) > 1}
        if dup:
            p(Problem(ln, f"question {q.name}: the option {sorted(dup)[0]} is there twice"))

    # GRAPHS
    for g in spec.graphs.values():
        if not g.fields.get("description"):
            p(Problem(g.line, f"graph {g.name} needs a description: it tells the memory what it holds"))

    problems.sort(key=lambda x: x.line)
    return spec, problems


OUTPUTS = {"verdict", "number", "number?"}
INPUT_TYPES = {"verdict", "number", "number?"}


def check_rule_file(name: str, data) -> list:
    """The shape of one rule. Its tests then run here (rules.py), and again in the real engine at deploy."""
    out = []
    if not isinstance(data, dict):
        return [f"rule {name}: the file is not a JSON object"]
    for key in ("id", "name", "inputs", "logic", "output"):
        if key not in data:
            out.append(f"rule {name}: the file has no {key}")
    if data.get("id") not in (None, name):
        out.append(f"rule {name}: the file's id is {data.get('id')}, not {name}")
    if data.get("output") not in OUTPUTS | {None}:
        out.append(f"rule {name}: output '{data.get('output')}' is one of {', '.join(sorted(OUTPUTS))}")
    for i in data.get("inputs", []):
        if not isinstance(i, dict) or i.get("type") not in INPUT_TYPES:
            out.append(f"rule {name}: input {i} needs a name and a type ({', '.join(sorted(INPUT_TYPES))})")
    if not data.get("tests"):
        out.append(f"rule {name}: no tests. A rule ships only when its own tests pass")
    return out


SOURCE_TABLE = re.compile(r"^([a-z][a-z0-9_-]*)\[([a-z][a-z0-9_]*)\]\.([a-z][a-z0-9_]*)$")
SOURCE_PARAM = re.compile(r"^(?:constants|params)\.([a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)*)(\[([a-z][a-z0-9_]*)\])?$")


def parse_use(value: str):
    """`rule-id, name = source, name = source` -> (rule-id, {name: source})."""
    parts = split_list(value)
    binds = {}
    for b in parts[1:]:
        name, _, src = b.partition("=")
        binds[name.strip()] = src.strip()
    return (parts[0] if parts else ""), binds


def kept_tables(agent) -> set:
    out = set()
    for key, value in agent.fields.items():
        if key.startswith("on "):
            for step in split_list(value):
                w = step.split()
                if w[:1] == ["keep"] and len(w) == 4:
                    out.add(w[1])
    return out


def cautions(spec: Spec) -> list:
    """Not problems, but worth a look: a kind that a whole family may send, kept in a table by a field the
    sender chooses, with no gate that reads a kept row. Then one sender could replace another's row."""
    out = []
    for _, sender, kinds in spec.membrane:
        if not sender.endswith(":*"):
            continue
        for kind in kinds:
            for name, a in spec.agents.items():
                for step in split_list(a.fields.get(f"on {kind}", "")):
                    w = step.split()
                    if w[:1] != ["keep"] or len(w) != 4:
                        continue
                    table, key = w[1], w[3]
                    if re.search(r"[a-z_][a-z0-9_-]*\[[a-z_][a-z0-9_]*\]\.", a.fields.get(f"gate {kind}", "")):
                        continue
                    out.append(f"anyone in {sender} may send {kind}, and {name} keeps it in {table} by {key}, which the sender chooses: "
                               f"one {sender[:-2]} could replace another's row. If any of them may (a shared count, say), that's as meant. "
                               f"If each row is its sender's own, a gate that reads it keeps it theirs, "
                               f"for example: gate {kind}: <rule>, owner = {table}[{key}].sender")
    return out


def check_source(src: str, kept: set, params: dict) -> str:
    """Where a rule input comes from: a field, the sender, the agent's own table, or a constant."""
    if src == "sender" or re.match(r"^[a-z][a-z0-9_]*$", src):
        return ""
    m = SOURCE_TABLE.match(src)
    if m:
        return "" if m.group(1) in kept else f"the agent keeps no table {m.group(1)}"
    m = SOURCE_PARAM.match(src)
    if m:
        base, by_field = m.group(1), m.group(3)
        if by_field:   # constants.price[item]: one constant per value of the field, price.<item>
            if any(k.startswith(base + ".") for k in params):
                return ""
            return f"## CONSTANTS has no constants named {base}.<{by_field}>"
        if base in params:   # constants.fee.per_day: one constant, by its full name
            return ""
        near = [k for k in params if k.startswith(base + ".")]
        return f"## CONSTANTS has no {base}" + (f". Did you mean {base}[<field>], for {', '.join(near[:3])}?" if near else "")
    return "a source is a field, sender, <table>[<field>].<name>, constants.<name>, or constants.<name>[<field>]"
