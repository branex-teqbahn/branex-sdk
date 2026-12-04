# Building a Brane: notes for coding agents

> **The Actor is its state space. The Message is the boundary.**

A Brane is a dome over the system you build. Its one door is `POST /message`, and nothing but a message gets through: it waits at the membrane to be interpreted, and the Brane's rules decide. Build accordingly.

You can build a working Brane without a person in the loop. Everything is plain text, every check answers with a line and a reason, and the Brane answers in JSON. This page is the loop, the grammar and the lines not to cross.

## The loop

| Command | What it does |
| --- | --- |
| `branex library` | Twelve archetypes to start from |
| `branex new "<Name>" --from help-desk` | The nearest archetype, made yours; without `--from`, a one-agent starter |
| `branex check <folder>/<name>.brane` | Checks on this machine; exit code 0 means ok |
| `branex deploy <folder>/<name>.brane` | Needs a Builder's key: `BRANEX_KEY`, or `~/.branex/key` |
| `branex simulate <folder>/<name>.brane` | Plays `dataset.json`: each step, what the Brane did, and why |
| `branex send <brane_id> <sender> <Kind> field=value ...` | One message through the door |
| `branex journal <brane_id>` | What happened; refusals carry their reason |
| `branex insight --days 1` | Hints: what was refused, how often, and the likely fix |
| `branex export <brane_id>` | The whole journal, the system of record, on your machine |

The `<…>` parts are yours to fill in: never type the angle brackets themselves.

1. Write or change the spec.
2. Run `branex check` until it says `ok`. Each problem is `line N: reason`, and every rule's tests run here too. Fix that line; don't guess elsewhere.
3. Deploy. BraneX runs every rule's tests and every report against empty tables. A refused deploy lists each problem. There is nothing to containerise or provision: no Dockerfile, no VM, no cluster, no pipeline. Deploy is a message.
4. Prove it: send the messages the spec's `acceptance_test` describes, then read the journal. A refusal you expected is a pass.
5. Change and redeploy. State, memory and tables are kept.

Early access limits: three Branes per key (`branex retire <brane> --yes` frees a slot, `branex restore <brane>` brings it back), 120 calls a minute, 300 memories, 2,000 kept rows and 60 asks of the decision model an hour per Brane (each question is one ask; an answer given before is free). A 429 says how long to wait. A memory or row past its limit is not written, and the journal says so; read it.

## The spec, in one screen

```
## FLOW          name, desc, brane_id
## POD           commissioner, domain, acceptance_test
## MEMBRANE      <sender>  may send|may recall|may report  <names, comma-separated>
## MESSAGES      message: Kind            fields: name: text|int|float|bool, ...
## CONSTANTS     currency: USD            price.sourdough: 8.50 USD     tax.rate: 8.25 %     hours.open: 07:00
## GRAPHS        graph: name              label, description
## QUESTIONS     question: name           type: choice|score|noul, about: <fields>, instructions, options: a = what it means, b, ...
## AGENTS        agent, role (worker|assistant|supervisor), accepts, sends, writes,
                 ask <Kind>: <questions>   (before gates: adds <question> and <question>_p to the message)
                 on <Kind>: send <Kind> to <agent> | remember <graph> | keep <table> by <field>
                 gate <Kind>: <rule>, <input> = <source>
                 figure <Kind>.<field>: <rule>, <input> = <source>
## RULES         rule: name               file: rules/<name>.json
## REPORTS       report: name             sql: | one read-only SELECT or WITH
## MEMBERS       issuer, audience, jwks: <https url> or secret: registered, sender: customer:{sub}, roles, require
## NOTES         note, text: the rules in plain words
```

A **source** is a field of the message (`qty`), `sender`, the agent's own table (`orders[order].sender`), or a constant (`constants.price[item]`). Money binds in minor units: `8.50 USD` is `850`.

A **rule** is JSON with its own tests:

```json
{"id": "order-total", "name": "What an order costs, in cents", "version": "1.0",
 "inputs": [{"name": "price_cents", "type": "number?"}, {"name": "qty", "type": "number"}],
 "logic": {"op": "*", "l": {"var": "price_cents"}, "r": {"var": "qty"}},
 "output": "number?",
 "tests": [{"in": {"price_cents": 850, "qty": 2}, "out": 1700},
           {"in": {"price_cents": null, "qty": 2}, "out": null}]}
```

Logic nodes: `var`, `const`, `verdict`, `null`, `op` (`== != < <= > >= + - * /`), `min`, `max`, `clamp`, `if`/`then`/`else`, `coalesce`. Verdicts are `PASS`, `FAIL`, `EXCLUDE` and `NOT_STATED`. A gate passes only on `PASS`. A figure that answers `null` holds its message, and BraneX never fills in a number.

## Lines not to cross

- **Decide in rules, never in wiring.** `on <Kind>:` moves, keeps and remembers. Anything that chooses is a gate or a figure, with tests.
- **Keep identity out.** No passwords, emails or profiles in messages, tables or memory. People sign in elsewhere; the Brane gets a sender through `## MEMBERS`.
- **A model may propose; only a rule decides.** BraneX's decision model answers `ask` with a value and its probability; a gate or figure decides on them. If you put your own model in front of a Brane, its output is a message from a named sender, checked by the membrane like any other.
- **Never trust a message's content for authority.** `orders[order].sender` asks the Brane who sent the order; a field that says `owner=ana` proves nothing.
- **Name exactly what each sender may do.** With members, a membrane line names a family: `owner:*`, not `owner`. `branex check` refuses the bare name.
- **One door.** Talk to a Brane only through `POST /message`. A new capability is a new message kind in the spec.

## Reading answers

Every `branex` command exits non-zero on a refusal and prints the reason. Through the door, a refusal is a non-200 status with `{"ok": false, "problems": [...]}`. An accepted message answers with its journal line: `seq`, `from`, `to`, `kind`, `decision` and `reason`. The [Builder's Guide](src/branex/guides/Builders-Guide.md) has every message type, with real requests and answers.

## Reporting back

If something in the SDK or BraneX is wrong, open an issue with what you ran and the reason line it printed. This repository takes no pull requests: the Wrights write and own every change ([Code of Conduct](CODE_OF_CONDUCT.md)).
