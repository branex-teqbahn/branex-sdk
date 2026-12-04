# BraneX Builder's Guide

**Write a Brane. Deploy it. It is alive.**

This guide takes you from an idea to a living Brane: what to write, what each part of the spec means, how to talk to your Brane, and what it tells you back. The corner bakery (`branex new "Your Bakery" --from bakery`, or `src/branex/examples/bakery/` in this repository) is used throughout. For a whole learning app to start from, `branex library` lists twelve archetypes. Two companion guides cover [building your own UI](Build-Your-UI.md) on the one door, and [building with a model](Build-With-A-Model.md), from OpenRouter or your own machine. [Why BraneX](Why-BraneX.md) explains the Theorem and the choices behind it.

## 1. What a Brane is

A **Brane** (short for *membrane*) is a dome over the thing you are building. Under the dome live a small set of **agents**, each with a job. Inside, the Brane remembers what it is told (**memory**), keeps its books (**tables**), asks the **decision model** for judgments it can't write as rules, and decides by **rules** you can test. Around it sit the people and systems that send it **messages**.

Every Brane is the Theorem, in two statements:

> **The Actor is its state space.** Each agent owns its state. Nothing is shared, and there is no outside.
>
> **The Message is the boundary.** The only way in or out is a message, through one door, `POST /message`. A message waits at the membrane to be interpreted, and every message is journaled.

And one consequence: **a message never grants authority by its content alone.** The membrane checks who may send what. The receiving agent decides what it may do.

You don't write servers, routes, queues, schemas or databases, and you don't run VMs or containers: no images, no clusters, no pipelines. You write a spec, and deploying it is a message.

## 2. Five minutes to a living Brane

**Step 1: install** (Python 3.9 or newer, on Linux, macOS or Windows):

On macOS or Linux, both lines:

```
python3 -m venv ~/.branex-venv && source ~/.branex-venv/bin/activate
pip install https://github.com/branex-teqbahn/branex-sdk/archive/refs/heads/main.zip
```

On Windows:

```
py -m pip install https://github.com/branex-teqbahn/branex-sdk/archive/refs/heads/main.zip
```

If your shell can't find `branex`, `python -m branex` always works. `branex docs` writes this guide and its companions as pages on your machine, to read without GitHub. `branex` talks to BraneX at `https://door.branex.cloud`; set `BRANEX_HOST` only to point it somewhere else.

**Step 2: make your Builder's key, and ask for early access:**

```
branex key new --name yourname
```

This makes a random key on your machine, in `~/.branex/key`, readable only by you, and prints one line: your name and the key's **fingerprint**. [Open an early-access issue](https://github.com/branex-teqbahn/branex-sdk/issues/new?template=early-access.md) with only that line. The fingerprint is a one-way hash: it can check your key, but can't become it. The key stays on your machine and travels only to BraneX's door, over HTTPS, in the `x-branex-key` header of each call. BraneX keeps only fingerprints, so nothing it holds could be used as your key. `branex key show` prints the fingerprint again.

- **Your key says who is building.** A Brane belongs to the key that first deployed it, and your key reaches only your own Branes: no one else can deploy over them, send to them, read their journal or run their reports.
- **Lost or leaked?** `branex key new --force` makes a new one. Send the new line, and ask for the old one to be removed: it stops working at once.
- **Who is sending is not the key.** With `## MEMBERS`, the people who use your Brane sign in with your own sign-in, and BraneX sets the sender from their token. See `## MEMBERS` below.

**Step 3: while you wait**, start a Brane and check it. Neither needs the key, and nothing is sent:

```
branex new "Ana's Bakery" --from bakery
branex check anas-bakery/anas-bakery.brane
```

`--from bakery` starts you from the working bakery, made yours: its own folder, `brane_id` and name, with its rules. `--from members` starts from the bakery whose people sign in, and `branex library` lists twelve more. Without `--from`, `branex new` writes a one-agent starter to grow from. A `brane_id` is yours once you deploy it, so pick a name that is yours.

**Step 4: once your key is added**, bring it alive, talk to it, and see it:

```
branex deploy anas-bakery/anas-bakery.brane
branex send anas-bakery customer:ana Order order=1 item=sourdough qty=2
branex journal anas-bakery
branex ui anas-bakery/anas-bakery.brane
```

A deploy before your key is added is refused, and says so: nothing breaks.

## 3. The spec, section by section

Edit a spec, and a rule's JSON, in any code editor. On a Mac, TextEdit turns `"` into curly quotes as you type, and a rule written that way won't load: turn off **Edit → Substitutions → Smart Quotes** first, or use a code editor.

A spec is one plain-text file, `<name>.brane`. Sections start with `## NAME`. Inside a section, lines read `key: value`, and `key: |` starts a block of indented lines.

### `## FLOW`: what it is

```
name: Corner Bakery
desc: |
  Takes orders, bakes, delivers, keeps the books, and remembers its customers.
brane_id: corner-bakery
```

`brane_id` is the Brane's permanent name: 3 to 40 characters, lowercase letters, digits and `-`. Leave out `model`, `brane_ip`, `council` and `llm_url`: BraneX assigns those.

### `## POD`: who it is for

```
commissioner: Ana's Bakery
domain: Retail / Food
acceptance_test: |
  An order is baked and delivered. A refund for someone else's order is refused.
```

### `## MEMBRANE`: who may do what

```
customer:*   may send    Order, Refund
supplier     may send    Restock
owner        may send    Menu, Close
owner        may recall  customers, menu
owner        may report  sales-by-item, takings, best-customers
```

A sender is a name (`owner`), a name and an id (`customer:ana`), or a whole family (`customer:*`). Three verbs:

| Verb | Lets the sender |
| --- | --- |
| `may send` | Send these message kinds |
| `may recall` | Ask these memory graphs |
| `may report` | Run these reports |

Anything not granted here is refused at the membrane, by name, and the Brane never reads what the message says.

### `## MESSAGES`: the kinds and their fields

```
message: Order
fields: order: int, item: text, qty: int

message: Close
```

Field types: `text`, `int`, `float`, `bool`. Every message kind that moves in your Brane is declared here: the ones from outside and the ones agents send each other. A message with a missing field, an extra field or the wrong type is refused at the membrane.

### `## CONSTANTS`: your business numbers

```
currency: USD
price.sourdough: 8.50 USD
price.croissant: 3.75 USD
price.rye: 6.50 USD
```

Your prices, rates and hours, as you would write them. BraneX reads each one by its look:

| Written as | Is | A rule sees |
| --- | --- | --- |
| `currency: USD` | The Brane's one currency, an ISO 4217 code | `USD` |
| `8.50 USD` | Money, in the Brane's currency | Minor units: `850` (cents for USD, yen for JPY) |
| `8.25 %` | A percent | `8.25` |
| `07:00` | A time of day | Minutes after midnight: `420` |
| `10` | A number | `10` |
| anything else | Text | The text |

`branex check` refuses money in another currency, an unknown currency, and more decimal places than the currency has. Money is kept in minor units, so no rule ever rounds.

A message field named `cents`, or ending in `_cents`, holds money the same way. Wherever a Brane is shown, in `branex journal` and `send`, on its page and in its guide, the value comes first, as kept, and then what it means in the Brane's currency: `cents=1500 (15.00 USD)`. When you type one on the page, type the minor units: `850` for 8.50 USD.

**You change them live, without a deploy.** `branex constants my-bakery price.rye=7.00` (a bare amount takes the Brane's currency), or the **Constants** card on your page. BraneX checks the new value has the same kind as the spec's, journals the change as a `Constants` line from `builder:<your key's name>`, and uses it from the next message on. The spec keeps the defaults; `branex constants my-bakery` shows what is current, and `price.rye=default` puts the spec's value back. A live change survives a deploy. Only your Builder's key can change them: never a member. The currency itself changes only in the spec.

`## PARAMS` is the older name, and still reads.

### `## GRAPHS`: the Brane's memory

```
graph: customers
label: Customers
description: |
  One memory for each order a customer places, and for each refund they ask for, with its note. Ask it by meaning, such as "who orders rye?" or "anything squashed?". For every customer, run the best-customers report.
```

Each graph is a semantic memory. Agents write to it (`writes:` and `remember`), and a sender with `may recall` asks it in plain words. Memories are found by meaning, not by keyword.

**What a memory is.** One `remember` writes one memory. When an agent's wiring says `remember customers`, each message it handles that way is stored in `customers`: who sent it, its kind and fields, when, and its *meaning*, as 768 numbers a sentence model works out from its words. `recall` works out a question's meaning the same way and answers with the nearest memories first, so "what does ana order?" finds her sourdough without sharing a keyword with it. The model reads a hundred languages, so a question asked in Hindi, Spanish or Mandarin finds memories written in English, and the other way round. In the bakery, each Order and each Refund the counter accepts is one memory.

**What recall answers, and what it doesn't.** Recall finds what was said, by meaning. It shines on words people wrote, like a refund's note or a ticket's subject. It doesn't count, list, add up or look up a price: a report or your constants answer those exactly, and a question that asks for them is pointed there. Each answer says how close it is in words: **close**, **related** or **distant**. A score alone can't say that, because every Brane's memories look alike in their own way: in a bakery they are all orders, so any order scores fairly high against a question about bread. So BraneX judges each answer by how far it rises above the rest of its graph for the same question. An answer that rises well above is **related**, and so is one whose score is high on its own, as when every memory answers the question; one that rises further and is as near as the best answer is **close**; the rest are **distant**. Distant memories are left out unless you ask for them (`--all`, or "show distant" on your page), and answers are grouped by who said them. A short note stored beside other fields can score lower than its meaning deserves, so when nothing is related but one memory clearly stands out from the rest, it is shown as the best match, though not close. A question that nothing in the graph answers gets "Nothing close to that", not the least distant guess. When BraneX moves to a new memory model, each Brane's memories are read again in the background, a batch at a time, and a recall meanwhile answers from those ready and says how many are (`ready`). In early access a Brane holds up to 300 memories across all its graphs (see "Early access limits").

### `## AGENTS`: who does what

```
agent: counter
role: worker
accepts: Order, Refund, Close
sends: baker, ledger
writes: customers
on Order: keep orders by order, remember customers, send Bake to baker, send Paid to ledger
on Refund: keep refunds by order
gate Refund: refund-own-order, owner = orders[order].sender
figure Paid.cents: order-total, price_cents = constants.price[item]
```

| Line | Means |
| --- | --- |
| `role:` | The kind of agent: `worker`, `assistant` or `supervisor`. (`archetype:`, its earlier name, still reads. In the Library, an *archetype* is a whole Brane) |
| `accepts:` | The kinds it receives. A kind from outside must reach exactly one agent |
| `sends:` | The agents it may message |
| `writes:` | The memory graphs it may write |
| `on <Kind>:` | The **wiring** when that kind arrives (below) |
| `gate <Kind>:` | A rule that must answer PASS before the agent acts. FAIL refuses the message by name |
| `figure <Kind>.<field>:` | A rule that computes a number for a field of a message this agent sends |

**Wiring** moves things. It never decides. Three steps:

| Step | Does |
| --- | --- |
| `send <Kind> to <agent>` | Passes a message on. Fields with the same name are copied |
| `remember <graph>` | Writes the message into a memory graph |
| `keep <table> by <field>` | Records the message in the agent's own table, keyed by a field, with its sender |

Anything that decides belongs in a rule.

**Binding a rule's inputs.** A rule input with the same name as a message field, or named `sender`, is filled automatically. Anything else is bound after the rule's name:

| Source | Example |
| --- | --- |
| A message field | `qty` |
| The sender | `sender` |
| The agent's own table | `owner = orders[order].sender` (the `sender` of the row in `orders` keyed by this message's `order`) |
| A constant | `per_day = constants.fee.per_day` (one constant, by its full name), or `price_cents = constants.price[item]` (`price.sourdough` when the item is `sourdough`). Money comes as minor units |

An input nobody can answer is NOT_STATED. A gate that cannot answer refuses. A figure that cannot answer holds its message, and the journal says why. BraneX never guesses a number.

### `## QUESTIONS`: asking the decision model

Some judgments are hard to write as a rule: which team a ticket belongs to, how urgent it sounds, whether a customer is about to leave. A Brane can ask BraneX's **decision model** for these. It is a small model that never writes text. It reads the fields you name, answers each typed question, and says how sure it is. It runs on BraneX's own hardware, sees only those fields, and keeps nothing.

Its answer is a **proposal**. A rule decides what to do with it.

The decision model is good at naming things: which team, which kind of visit, which hazard, whether a student mentions an exam. It is weaker at absolute judgments of how severe or how dangerous. Let your rules lean on what it names, and keep safety in the rule: in the Library's `field-inspections`, an electrical hazard is fixed today whatever severity the model proposes.

```
## QUESTIONS
question: department
type: choice
about: subject, body
instructions: Which team should handle this ticket?
options: billing = payments and refunds, support = product help and bugs, sales = new purchases and upgrades

question: urgency
type: score
about: subject, body
instructions: How urgent is this ticket?
options: not urgent, somewhat urgent, urgent, critical
```

| Key | Means |
| --- | --- |
| `type` | `choice` picks one option. `score` gives a level on your scale, lowest first, as a number from 0 (`1.39` is between the second and third level). `noul` gives the chance a statement is true, from 0 to 1 |
| `about` | The message's fields the model reads, in that order. Leave it out to send every field |
| `instructions` | What to judge, in a sentence |
| `options` | Comma-separated. A choice may say what each option means: `billing = payments and refunds`. Once one option says what it means, every option after it must too, and a description can't contain a comma: write `water or leaks or drains`. A noul may say what true and false mean: `true = they will cancel, false = they stay` |

An agent asks with `ask <Kind>: <questions>`. The ask comes **before** the agent's gate and wiring. Each answer rides on the message as two fields, the answer and how sure the model is:

```
agent: desk
accepts: Ticket
ask Ticket: department, urgency
gate Ticket: sure-enough, p = department_p
on Ticket: keep tickets by id, send Route to router
figure Route.priority: priority-from-urgency, level = urgency
```

For a refund ticket, `department` is `billing` and `department_p` is `0.9554`: 96% sure. The gate `sure-enough` lets the ticket through only at 70% or more, and the figure turns `urgency` into a priority. Both are ordinary rules, with their own tests. To carry an answer on to another agent, declare it on that kind, as `Route` declares `department` and `urgency`.

The journal shows every ask as a `PROPOSED` line, with each answer and its probability, and then what the rules did. From the help-desk example:

```
#01  customer:ana   -> desk         Ticket     body=I cancelled my subscription two weeks ago and ..., id=1, subject=Refund not received
#02  desk           ->              Ask        PROPOSED (department=billing, department_p=0.9554, urgency=1.3886, urgency_p=0.4962): the decision model proposes, for Ticket from 'customer:ana': department billing (p 0.9554), urgency 1.3886 (p 0.4962). A rule decides
#03  desk           -> router       Route      department=billing, id=1, priority=2, urgency=1.3886
#04  customer:ben   -> desk         Ticket     body=I have a question., id=2, subject=Hello
#05  desk           ->              Ask        PROPOSED (department=support, department_p=0.4859, urgency=0.723, urgency_p=0.4567): ...
#06  desk           ->              Ticket     REFUSED (...): refused by desk: An id not used before, and the model is sure enough of the team to go on without a person (rule sure-enough answered FAIL for 'customer:ben')
```

The model was 96% sure the refund belongs to billing, so the gate let it through. It was only 49% sure about "I have a question.", so the gate refused it, and a person routes it.

If the model can't answer, the message is held, with the reason. Nothing is guessed. The same question about the same fields is answered once per Brane, so asking again costs nothing. `branex new "<name>" --from help-desk` starts from this example.

#### Ask it to name, not to judge

The decision model is good at naming what it reads, and weak at judging how serious it is. Asked
the yes-or-no "could this hurt someone?", it gave sparks from a socket 9% and a stiff door lock 76%.
Asked to name the risk, it said `gas` 99% for a smell of gas, and `electrical` 97% for the sparks.
So when safety matters, ask it to name, and let your rule decide what the name means:

```
question: risk
type: choice
about: problem
instructions: Could this hurt someone or damage the building soon? Name the risk, or none.
options: gas = a smell of gas, electrical = sparks or burning or a hot switch, ..., none = an ordinary repair that cannot hurt anyone
```

Then, in the rule: any named risk gets the fast answer; `none` counts only when the model is sure
of it; and no answer at all takes the safe side. The model then errs towards caution: a person sees
too many urgent jobs, never too few. `property-care`, `pet-clinic`, `field-inspections`,
`event-bookings`, `invoice-approvals`, `lending-library` and `inventory-reorder` all work this way.

How sure is sure belongs to the question, not to the model. Asked to name a risk, it was 99% sure of
`none` for an ordinary booking; asked for an invoice's warning sign, it spread its sureness across
four names and was 29 to 56% sure of `none` for every ordinary bill. So `property-care` asks 80%, and
`invoice-approvals` asks only that `none` beats an even guess (25%). Set yours from your own
simulation (`branex simulate`), never from another Brane's.

The same goes for what the model can see. It answers what the words say, not what the sender claims:
a return's days since the sale come from the shop's till, never from the customer's message.

### `## RULES`: decisions you can test

```
rule: refund-own-order
file: rules/refund-own-order.json
```

A rule is JSON beside your spec, evaluated by the BraneX rules engine:

```json
{
  "id": "refund-own-order",
  "name": "A refund is for the sender's own order",
  "inputs": [{"name": "sender", "type": "verdict"}, {"name": "owner", "type": "verdict"}],
  "logic": {"op": "==", "l": {"var": "sender"}, "r": {"var": "owner"}},
  "output": "verdict",
  "tests": [
    {"in": {"sender": "ana", "owner": "ana"}, "out": "PASS"},
    {"in": {"sender": "ana", "owner": "ben"}, "out": "FAIL"}
  ]
}
```

| `logic` node | Means |
| --- | --- |
| `{"var": "x"}` | An input |
| `{"const": 850}` | A number |
| `{"verdict": "PASS"}` | A verdict or a piece of text |
| `{"null": null}` | Nothing |
| `{"op": "<=", "l": .., "r": ..}` | `<= < >= > == != + - * /` |
| `{"min": [..]}`, `{"max": [..]}` | The smallest or largest |
| `{"clamp": .., "lo": .., "hi": ..}` | Held between two bounds |
| `{"if": .., "then": .., "else": ..}` | A choice |
| `{"coalesce": .., "default": 0}` | A fallback when an input is absent |

Input types: `number`, `number?` (may be absent), `verdict`. Output: `verdict`, `number` or `number?`.

**A rule ships only when its own tests pass.** BraneX runs every rule's tests at deploy, and refuses the deploy if one fails.

### `## REPORTS`: questions for your tables

```
report: takings
sql: |
  SELECT count(*) AS payments, sum(p.cents) / any_value(c.scale) AS amount, any_value(c.unit) AS currency
  FROM "Paid" p CROSS JOIN (SELECT scale, unit FROM constants WHERE name = 'currency') c
```

Your Brane keeps its books as tables, made from the spec. You write no schema:

| Table | Holds |
| --- | --- |
| `messages` | Every message: `seq`, `at`, `sender`, `receiver`, `kind`, `decision`, `reason`, `fields` (JSON), and on a refusal or a hold, `about`: the `seq` of the message it is about |
| `"Order"`, `"Paid"`, … | One per message kind: the ones your Brane took on, with `seq`, `at`, `sender` and one typed column per field. A message a gate refused, or held because the decision model gave no answer, is left out. Quote the name |
| `counter_orders`, … | One per kept table (`<agent>_<table>`), as it stands now: its fields and `sender`. A table that two kinds keep has both kinds' fields; each row holds the fields of the message that last wrote it |
| `constants` | Your constants as they stand now: `name`, `value`, `kind`, `amount`, `minor`, `unit`, and `scale` (100 for USD) to turn minor units into amounts |

`at` is a full timestamp; `strftime("at", '%Y-%m-%d %H:%M')` shows it to the minute. A report is one read-only statement (`SELECT` or `WITH`). BraneX runs every report against your empty tables at deploy, and refuses the deploy if one fails. Rows are capped.

**A report about the one asking.** Write `{me}` where the sender asking belongs, and the report answers only about them:

```
customer:*   may report  my-orders

report: my-orders
sql: |
  SELECT "order", item, qty FROM counter_orders WHERE sender = {me} ORDER BY "order"
```

BraneX puts in the sender of the session: for a member, the one their sign-in token made; with your key, the sender you name. Nothing sent can change it, so Sam's `my-orders` is only ever Sam's. Write `{me}` without quotes, since BraneX quotes it. A sender holding characters a sender name may not, such as a quote, is refused for a `{me}` report, and the refusal is journaled. This is how a Business's Customers see their own orders, visits or tickets without seeing anyone else's.

### `## NOTES`: the rules in plain words

```
note: owner_is_sender
text: An order belongs to whoever sent it, never to what a message claims.
```

### `## MEMBERS`: the people who use your Brane

Your users sign in with whatever you already use: Auth0, Clerk, Supabase, Firebase, Cognito, Keycloak, or your own login. That sign-in gives your app a token (a JWT). Your app opens a session with it, and BraneX sets the sender from the token. BraneX holds no accounts, no passwords and no email, and never stores the token.

With a sign-in service, name it and where it publishes its keys:

```
## MEMBERS
issuer: https://your-tenant.us.auth0.com/
jwks: https://your-tenant.us.auth0.com/.well-known/jwks.json
audience: corner-bakery
sender: customer:{sub}
roles: claim https://bakery.example.com/role, admin -> owner
require: yes
```

Without one, use a shared secret, and make tokens in your own small backend (or with `branex member-token` while testing):

```
## MEMBERS
issuer: https://bakery.example.com
audience: corner-bakery
secret: registered
sender: customer:{sub}
roles: claim role, staff -> owner
require: yes
```

| Line | Means |
| --- | --- |
| `issuer` | The only issuer accepted (the token's `iss`) |
| `jwks` | Where the issuer publishes its public keys (RS256, ES256 and the like). Fetched and cached |
| `secret: registered` | Tokens are HS256, signed with your Brane's member secret. The first `branex deploy` makes it, in `~/.branex/<brane_id>.member-secret`, and registers it. Keep it on your server, never in a page |
| `audience` | The only audience accepted (`aud`). A token meant for another app is refused |
| `sender` | The sender a member becomes. `customer:{sub}` makes `customer:auth0\|64ab…`. `{sub}` is your sign-in's own permanent id for the person, so it is the user: no user table needed |
| `roles` | Optional. The claim that names a role, and the sender family each role becomes: `staff -> owner` makes `owner:<their id>`, so the membrane names `owner:*`. Unlisted roles keep `sender` |
| `require` | `yes`: every session needs a member token. `no`: your Builder's key may still name senders, for testing |

Your app opens a member's session with the token:

```
{"type": "session", "brane": "corner-bakery", "token": "<the JWT from your sign-in>"}
```

and gets back the `session_id` and the `sender` BraneX set. The session ends when the token does.

**What a sender name may hold.** Any script: `customer:josé`, `customer:कृष्ण` and `customer:王小明` all sign in. In plain ASCII, only letters, digits and `_ . : @ | + -`, so ids like `auth0|64ab…`, `user_2abc` and email addresses work as they are. A token whose sender would hold a quote, a backslash, a semicolon, a backtick or a space is refused at sign-in, and the refusal is journaled. The same rule holds wherever BraneX puts a sender, including `{me}` in a report. A member session reaches only its own Brane, and may send, recall and report as the membrane allows. It never deploys or reads the journal.

**Never put your Builder's key in a public page.** A member's page carries only that member's token.

To try it from the command line:

```
export BRANEX_MEMBER_TOKEN=$(branex member-token corner-bakery.brane --sub ana)
branex send corner-bakery - Order order=1 item=sourdough qty=2
```

With `BRANEX_MEMBER_TOKEN` set, the sender argument is ignored: the token decides.

## 4. The commands

| Command | Does |
| --- | --- |
| `branex library` | Lists the Library's twelve archetypes, by domain |
| `branex docs [--out <folder>]` | Writes this guide, the UI Guide, Why BraneX and the two companions as pages on your machine |
| `branex new "<Name>" [--from <archetype>]` | Writes a starter spec, or an archetype (or the examples `bakery` and `members`) made yours |
| `branex draft "<Name>" "<idea>" [--from <archetype>]` | A model drafts a Brane from your idea, held to `branex check`. Never deploys. See [Building with a model](Build-With-A-Model.md) |
| `branex check <spec>` | Checks the spec on your machine. Names the line and the reason for every problem. Sends nothing. It also says what's worth a look: a kind a whole family may send, kept by a field the sender chooses, with no gate that reads the row, so one sender could replace another's |
| `branex deploy <spec>` | Brings the Brane alive, or updates it. State and memory are kept |
| `branex send <brane> <sender> <Kind> field=value ..` | Sends one message, as one sender |
| `branex journal <brane> [--since N]` | Every message, accepted or refused, with the reason |
| `branex export <brane> [--to <folder>]` | Takes the Brane's system of record home: the whole journal, and your constants |
| `branex retire <brane> --yes` | Stops your Brane and keeps it on BraneX's retired shelf, so your key may deploy another |
| `branex retired` | Lists the Branes your key has retired, newest first, with how many messages each one's journal holds |
| `branex restore <brane> [--kept <kept as>]` | Brings a retired Brane back under its name, as it was: journal, memory, tables and constants |
| `branex say <brane> <sender> <to> <words...> [--as <agent>]` | Says something in a Brane's chat: to `room`, an agent, a person as `owner`, or on someone's own line. See [Chat](#chat) |
| `branex chat <brane> <sender> [--with <who>]` | Reads the chat a sender may see: their own lines, the agents they hold, and the room if they are in it |
| `branex erase <brane> <sender> [--mentions <word>] [--yes]` | Erases a person from your Brane when they ask you to: shows what would go first, and `--yes` erases. See [Erasing a person](#erasing-a-person) |
| `branex constants <brane> [name=value ..]` | Lists your business constants, or changes some, live |
| `branex insight [--days N]` | Who, where, when and what, across your Branes, with hints. `--page insight.html` writes it as a page |
| `branex recall <brane> <sender> <graph> "<question>" [-k N]` | Asks the memory |
| `branex report <brane> <sender> <report>` | Runs a report |
| `branex ui <spec>` | Writes a frontend for your Brane. See the UI Guide |
| `branex simulate <spec> [--dataset <file>]` | Plays the `dataset.json` beside the spec through the door: each step, what the Brane did with it, then a summary and the ontology |
| `branex ontology <spec> [--export <folder>] [--declared]` | Writes what your Brane's world is made of, from the spec, and how it has been used, from its journal: a page, `ontology.json` and `ontology.jsonl` |
| `branex guide <spec> [--live] [--samples <file>]` | Writes a visual step-by-step guide to the page, from the spec and the `samples.json` beside it. `--live` sends the samples through the door and shows what really came back |
| `branex member-token <spec> --sub <id> [--role <r>]` | Makes an HS256 member token, for a Brane with `secret: registered` |
| `branex key new` / `branex key show` | Makes your Builder's key, or prints its fingerprint |

### A guide to your page, made by you

`branex guide` writes one HTML page: every step a person takes on your Brane's page, drawn with the values filled in, what to press, and what came back. It reads `samples.json` beside the spec. Every archetype in the Library ships one, and `branex new --from` copies it:

```json
{"steps": [
  {"say": "A customer writes in: her refund never came", "as": "customer:ana", "send": "Ticket",
   "fields": {"id": 1, "subject": "Refund not received", "body": "I cancelled two weeks ago and ..."}},
  {"say": "The owner sees the open tickets", "as": "owner", "report": "open-tickets"},
  {"say": "The owner asks the memory about refunds", "as": "owner", "recall": "tickets", "question": "who has asked about refunds?"}
]}
```

Each step sends, reports or recalls, as a sender your membrane names. Without `samples.json`, the guide makes one step for everything the membrane allows, with values made up from the field types. With `--live`, every sample goes through the one door with your key, and the guide shows your Brane's real answers: the journal lines, what the decision model proposed, what a rule refused or held, the report's rows and the nearest memories. Run it on a fresh deploy for the cleanest guide, because the samples become real messages in your journal.

### A simulation, with a dataset

Every archetype in the Library ships a `dataset.json` beside its spec, and `branex new --from` copies it. It has the same shape as `samples.json`, with an `about` line and a longer story: twenty-odd messages from invented people, then the reports and recalls someone running the Brane would ask for.

```bash
branex simulate riverside-repairs/riverside-repairs.brane
```

It plays every step through the door with your key, and prints one line for each: what the decision model proposed and how sure it was, which rule refused or held it, what was sent on, and what the memory recalled. Then it sums up what the journal shows, and writes the ontology with its observed layer.

A dataset is yours to change. Write the story your Brane is for, and play it before anyone else uses it. Two things to keep in mind:

- **Each question the decision model answers is one ask**, and a Brane has 60 an hour. A message whose agent asks two questions uses two, so keep a dataset to about 25 such messages. An answer given before is free, so playing the same dataset again in the same hour costs nothing.
- **The messages are real.** They go into your Brane's journal, memory and tables, as any message would. Simulate on a Brane you deployed to try things, and retire it when you're done.

On a Brane whose members sign in, the simulation signs each member in with a test token made on your machine, as `branex guide --live` does. A sender that can't sign in as a member is skipped, and the line says why.

### Your Brane's ontology

`branex ontology` shows what your Brane's world is made of, and how it has been used. It is a view of the spec, made on your machine: to change the ontology, change the spec, and it follows. It has two layers:

| Layer | Read from | What it holds |
| --- | --- | --- |
| Declared | Your spec | The actors outside; the messages at the boundary and inside; the agents and what each does; the state space (memory, tables, constants); what the decision model may answer; which rules decide what, and the reports and what they read |
| Observed | The Brane's journal, read through the door with your key, or from `branex export` with `--export` | What each actor sent and what became of it; what the decision model proposed, how often and how sure; what each rule refused or held; and what reached a limit |

The observed layer counts by actor and kind, such as `customer:*` and `Ticket`, never by person: the ontology names no one. It writes three files into `<brane>-ontology/`: `ontology.html` to read, `ontology.json` with the whole of it, and `ontology.jsonl` with one concept or relation a line, for your own tools and models. `--declared` leaves the journal out.

## 5. The one door

Your Brane has one endpoint, `POST /message`. Every call is a message, and its `type` says what it is.

| `type` | Send | Get back |
| --- | --- | --- |
| `deploy` | `spec`, `rules` | The Brane, its agents, each rule's tests |
| `session` | `brane`, and `sender` (with your key) or `token` (a member) | A `session_id`, and the `sender` |
| `message` | `brane`, `session_id`, `kind`, `fields` | The journal line: `seq`, `to`, `decision`, `reason` |
| `recall` | `brane`, `session_id`, `graph`, `question`, `k` | `memories`, nearest first, each with its `score`, its `lift` (how far it rises above its graph) and its `closeness` (`close`, `related`, `best` or `distant`); the `rule` they were judged by; `memory_model`; and `ready` while the memory is still being read |
| `report` | `brane`, `session_id`, `report`, `cap` | `result`: `fields`, `rows`, `more`, `ms` |
| `journal` | `brane`, `since` | `journal`: every line after `since` |
| `constants` | `brane`, and `set` to change some | `constants`: each one's `value`, `kind` and spec `default`, and the `seq` of the change |
| `retire` | `brane` | `retired`, and where it is kept |
| `retired` | nothing more | `retired`: each Brane your key has retired, when, and its journal's length |
| `restore` | `brane`, and `kept` to choose one | `restored`, and where it came from |
| `say` | `session_id`, `to`, `text`, and `as` | the chat line, journaled as a `Say` |
| `chat` | `session_id`, and `with`, `since` | `chat`: the lines this sender may read |
| `erase` | `brane`, `sender`, and `mentions`, `apply` | `branes`: what each copy of the Brane holds of them (`lines`, `rows`, `memories`, the lines only a mention found), and with `apply`, the erasure's own `receipt` line |
| `insight` | `scope` (`mine`), `days` | `insight`: who, where, when and what across your Branes, and `hints` |

```
curl -X POST $BRANEX_HOST/message -H 'Content-Type: application/json' -H "x-branex-key: $(cat ~/.branex/key)" \
  -d '{"type":"session","brane":"corner-bakery","sender":"customer:ana"}'

curl -X POST $BRANEX_HOST/message -H 'Content-Type: application/json' -H "x-branex-key: $(cat ~/.branex/key)" \
  -d '{"type":"message","brane":"corner-bakery","session_id":"s-...","kind":"Order",
       "fields":{"order":1,"item":"sourdough","qty":2}}'
```

The sender is bound once, in the session, and never carried in a later message. A new capability is a new message kind in your spec, never a new endpoint.

### Every message, by example

These are real runs against the bakery example, deployed as `my-bakery`. Your key can play every sender while you build. Once real people use it, they sign in (`## MEMBERS`) and BraneX sets the sender.

**The five kinds from outside, each from the right sender**

```
branex send my-bakery customer:ana Order order=2 item=croissant qty=4
branex send my-bakery customer:ana Refund order=2 note="one was burnt"
branex send my-bakery customer:ben Refund order=2 note="not mine, trying anyway"
branex send my-bakery supplier Restock flour_kg=25
branex send my-bakery owner Menu item=rye note="dark rye, baked on Fridays"
branex send my-bakery owner Close
```

```
#07  customer:ana   -> counter      Order      item=croissant, order=2, qty=4
#12  customer:ana   -> counter      Refund     note=one was burnt, order=2
#13  customer:ben   -> counter      Refund     note=not mine, trying anyway, order=2
#15  supplier       -> baker        Restock    flour_kg=25
#16  owner          -> menu-keeper  Menu       item=rye, note=dark rye, baked on Fridays
#17  owner          -> counter      Close
```

Each answer is the line the membrane wrote, then (as `then` lines) what the agents did next: their sends, and any gate that refused or figure that held. `branex send` exits non-zero when one did. The journal has it all, in order:

```
#08  counter        -> baker        Bake       item=croissant, order=2, price_cents=375 (3.75 USD), qty=4
#09  counter        -> ledger       Paid       cents=1500 (15.00 USD), order=2
#10  baker          -> courier      Baked      order=2
#11  courier        -> ledger       Delivered  order=2
#14  counter        ->              Refund     REFUSED (order=2, note=not mine, trying anyway): refused by counter: A refund is for the sender's own order (rule refund-own-order answered FAIL for 'customer:ben')
```

| # | Shows |
| --- | --- |
| #07–#11 | One order, through four agents. `cents=1500` is the `order-total` figure: 4 × `price.croissant` (3.75 USD, so 375 cents) |
| #12 | A gate that passes: Ana refunds her own order |
| #13, #14 | A gate that fails: Ben is let in by the membrane, then refused by counter's rule, by name |
| #15–#17 | A second outside sender, the owner's kinds, and a kind with no fields |

**Refused at the membrane, unread**

```
branex send my-bakery customer:ana Menu item=free-bread note="free for everyone"
branex send my-bakery customer:ana Order order=3 item=sourdough qty=two
branex send my-bakery customer:ana Pizza size=large
```

```
#18  customer:ana   ->   Menu    REFUSED: refused at the membrane: 'customer:ana' holds no mandate for Menu. The Brane never reads what it says
#19  customer:ana   ->   Order   REFUSED: refused at the membrane: Order.qty should be int
#20  customer:ana   ->   Pizza   REFUSED: refused at the membrane: Pizza is not a kind this Brane declares in ## MESSAGES
```

**Memory and reports, through the same membrane**

```
branex recall my-bakery owner customers "what does ana order?"
branex recall my-bakery owner customers "anything burnt?"
branex recall my-bakery customer:ana customers "what does ben order?"
branex report my-bakery owner takings
```

```
customer:ana  2 memories, related
  related  0.621  Order    item=sourdough, order=1, qty=2
  related  0.616  Order    item=croissant, order=2, qty=4

2 memories from customers, closest in meaning first (journaled as #21)
customer:ana  1 memory, close
  close    0.494  Refund   note=one was burnt, order=2

1 memory from customers, closest in meaning first, 2 distant left out (--all shows them) (journaled as #22)
#23  customer:ana   ->              Recall     REFUSED (graph=customers, question=what does ben order?): refused at the membrane: 'customer:ana' holds no mandate to recall customers
payments  amount  currency
--------  ------  --------
2         32.00   USD

1 row, 11 ms (journaled as #24)
```

All three of ana's memories answer "what does ana order?", so none rises above the others. Her two orders score high enough on their own to count; her refund doesn't. Asked about something burnt, her refund rises well above the orders and is close.

**Your constants, changed live**

```
branex constants my-bakery price.rye=7.00
```

```
changed, journaled as #25. Used from the next message on

  name             value     kind      default
  currency         USD       currency
  price.croissant  3.75 USD  money
  price.rye        7.00 USD  money     6.50 USD
  price.sourdough  8.50 USD  money
```

**The same, through the door by hand.** Every call is `POST /message` with your key, and its `type` says what it is:

```
K=$(cat ~/.branex/key); H=$BRANEX_HOST/message
curl -s $H -H 'Content-Type: application/json' -H "x-branex-key: $K" -d '{"type":"session","brane":"my-bakery","sender":"customer:ana"}'
```

| `type` | Body | Answer (abridged) |
| --- | --- | --- |
| `deploy` | `{"type":"deploy","spec":"<the .brane text>","rules":{"order-total":{…},"refund-own-order":{…}}}` | `{"ok":true,"brane":"my-bakery","redeploy":true,"agents":[…],"rules":["order-total: 3 tests pass",…]}` |
| `session` | `{"type":"session","brane":"my-bakery","sender":"customer:ana"}` | `{"ok":true,"session_id":"s-011d2ec4…","sender":"customer:ana"}` |
| `message` | `{"type":"message","brane":"my-bakery","session_id":"s-…","kind":"Order","fields":{"order":4,"item":"sourdough","qty":1}}` | `{"seq":28,"from":"customer:ana","to":"counter","kind":"Order","decision":"accepted","reason":"",…}` |
| `recall` | `{"type":"recall","brane":"my-bakery","session_id":"s-…","graph":"customers","question":"who likes croissants?","k":2}` | `{"decision":"accepted","seq":33,"memories":[{"score":0.511,"memory":{"sender":"customer:ana","kind":"Order","fields":{…}}},…]}` |
| `report` | `{"type":"report","brane":"my-bakery","session_id":"s-…","report":"takings"}` | `{"decision":"accepted","seq":34,"result":{"fields":["payments","amount","currency"],"rows":[[3,40.5,"USD"]],"more":false,"ms":2}}` |
| `journal` | `{"type":"journal","brane":"my-bakery","since":27}` | `{"journal":[{"seq":28,…},{"seq":29,…},…]}` |
| `constants` | `{"type":"constants","brane":"my-bakery","set":{"price.rye":"7.00 USD"}}` | `{"ok":true,"currency":"USD","seq":35,"constants":[{"name":"price.rye","value":"7.00 USD","kind":"money","default":"6.50 USD","changed":true},…]}` |
| `insight` | `{"type":"insight","scope":"mine","days":1}` | `{"scope":"mine","insight":{"hints":[…],"who_branes":[…],…,"columns":{…}}}` |

A `session` opened with a member's `token` instead of a `sender` works only on a Brane with `## MEMBERS`. Elsewhere it answers `my-bakery takes no members: its spec has no ## MEMBERS`.

## 6. Reading the journal

| Decision | Means |
| --- | --- |
| `accepted` | The message passed the membrane, or moved between agents |
| `refused` at the membrane | The sender holds no mandate for that kind, or a field is wrong. The content was not read |
| `refused` by an agent | A gate's rule answered FAIL or could not answer. The reason says why in the rule's own words, its `name`, then which rule answered what for whom. The line carries the refused message's fields |
| `held` | A figure's rule could not answer, so the message it belonged to was not sent |
| `erased` | The person this line was about asked to be erased. Its number, time, kind and receiver stay; who and what are gone. `erased_by` names the erasure's own line |

Every member sign-in is journaled too, as a `SignIn` line: the sender BraneX set, the issuer, and when the token ends. A refused sign-in shows the reason (expired, wrong audience, bad signature).

## 7. Where your data lives

The [privacy notice](https://github.com/branex-teqbahn/branex-sdk/blob/main/PRIVACY.md) says it whole: what BraneX keeps, why, for how long, and what you and your users can ask of us.

Your spec, journal, agents' state, memory and tables live on BraneX's own hardware, in your Brane's own folder. No Brane can see another's.

The **journal is the system of record**. Every message, and what happened to it, is added in order and never changed, except to erase a person who asks (below). Tables and memory are made from it. `branex export <brane>` writes the whole journal, and your constants, to your machine, whenever you like. Nothing in your Brane trains any model: the decision model and the embedding model answer and keep nothing. And BraneX doesn't hold your users' identities, and never will: they live in your sign-in, and a Brane only ever sees a sender.

BraneX also logs every call to the door, except a page asking for the journal and getting nothing new: your key's name (or, for a member, only the sender family, such as `customer`), the IP address and country it came from, the client, the message type, the Brane, how long it took, and why it was refused. Never your key, a token or a field value. This is what `branex insight` reads, and what BraneX uses to see where Builders get stuck.

### Chat

A Brane's people can talk through its door. `## PEOPLE` says who:

```
## PEOPLE
the room is   owner, staff:*
counter     is held by     owner, staff:*
baker       is held by     owner, staff:*
customer:*  may talk with  owner, counter
supplier    may talk with  baker
```

- **The room** is the Brane's own: the people it names talk about the day's work. Never members, never strangers.
- **An agent is held by** the people who speak as it, and read what is said to it. Priya holds the baker: `branex say corner-bakery staff:priya supplier "rye by Friday?" --as baker`.
- **May talk with** gives each such sender their own private line with an agent or a person. Ana asks the owner: `branex say corner-bakery customer:ana owner "can I collect at 6?"`, and the owner answers on her line: `branex say corner-bakery owner customer:ana "yes, see you at 6"`.

Each line crosses the membrane, and a stranger is refused unread, as for any message. The journal keeps each as a `Say`. A chat line never reaches an agent, and no rule ever reads one: chat sits beside the business, it doesn't run it. `branex chat <brane> <sender>` reads what that sender may see, and nothing else: Ben never reads Ana's line. On the Brane's page, the **Chat** panel does the same for whoever is in the Send as box, with the agents they hold to speak as. A story's step can chat too: `{"say": "...", "as": "staff:priya", "chat": "Friday works", "to": "supplier", "speak_as": "baker"}`. The bakery's story has six. Erasing Ana takes her chat too, what she said and what was said to her on her own line.

### Erasing a person

People have a right to have their data erased: India's Digital Personal Data Protection Act 2023 gives it, and so does the GDPR's Article 17 for anyone in Europe, and other laws like them. Your Brane holds what your users send it, so when one of them asks, you answer, with one command.

BraneX doesn't know who your users are: only you do. Find the sender your Brane knows them by, as `customer:ana`, and look first:

```bash
branex erase anas-bakery customer:ana
```

It shows what would go, in your running Brane and in every copy of it on your retired shelf, and changes nothing. Then:

```bash
branex erase anas-bakery customer:ana --yes
```

What goes:

- **The journal**: every line they sent, everything that followed from those lines (the counter passing their order to the baker, the ledger's payment), every refusal of theirs, and every reason that names them. Each line becomes a tombstone: its number, time, kind and receiver stay, so the journal stays whole and in order, and who and what go.
- **Kept rows** they sent, or that followed from what they sent.
- **Memories** they made, with their vectors in every memory model.
- **Report tables**, which are made again from what is left, at the next report.
- **The door's log**, where a refusal named them: the name becomes `(erased)`.

Other people's words can name them too: Cy writes "Ana said I could have hers". `--mentions Ana` finds those as well, and the look first lists each such line, so you see what a word would take before anything goes.

The erasure is journaled, as the last line: when, by your key, and how much went. Never whose. An erasure can't happen unseen, and can't rewrite the record quietly.

Two things it can't reach: a journal you took home with `branex export` (erase them there too, or delete that copy), and anything your own systems keep about them. Your Brane's journal remembers what followed from what since your Brane first woke on this host version; for older lines the look first says so, and `--mentions` finds the rest.

## 8. Early access limits

Early access gives every Builder the same room, so thousands can learn on BraneX at once:

| Limit | In early access | When you reach it |
| --- | --- | --- |
| Branes per key | 3, from the Library or your own | A fourth deploy is refused, naming the Branes your key runs. `branex retire <brane> --yes` stops it, and BraneX keeps it, journal and all, on its retired shelf: its `brane_id` is free again and your key may deploy another. `branex restore <brane>` brings it back as it was, while the name is free and your key has room |
| Calls a minute, per key | 120 (deploy, message, recall, report, constants, retire). Opening a session, reading the journal and insight are free | Refused with 429, saying how many seconds until the next minute |
| Memories per Brane | 300, across all its graphs | The message is still accepted and the rest of its wiring still runs. Only the memory isn't written, and the journal says so: `customers is full: 300 memories per Brane in early access` |
| Kept rows per Brane | 2,000, across all its agents' tables. Updating a row you already keep never counts | The same: the row isn't kept, and the journal says why |
| Asks of the decision model, per Brane | 60 an hour. Each question counts, so a message whose agent asks two questions (help-desk's `department` and `urgency`) uses two. The same question about the same fields, answered before, is free | The message is held, and the journal says so: `60 asks an hour per Brane in early access` |
| Reports | Sixteen run at a time across BraneX; yours waits its turn. A report reuses its tables until something in your Brane changes | Never refused. At worst, a moment's wait |

`branex insight` shows your Brane against each limit, under "Each Brane, against its limits". After BraneX restarts, a Brane may answer "waking up" for a few seconds; `branex` waits and asks again on its own.

## 9. Insight

`branex insight` reads the door log and your journals, and answers four questions about your own Branes: who (your Branes, and how many members signed in), where (countries and clients), when (by day and hour), and what (message types, kinds, deploys). It ends with what to look at:

| Section | Tells you |
| --- | --- |
| What to look at | Refusal patterns, read as advice. For example: `Refund from customer:* was refused 14 times: no mandate. If they should send it, add to ## MEMBRANE: customer:* may send Refund` |
| Never reached | Kinds no message has carried, and agents no message has reached |
| Stumbles | Refused deploys and calls by problem, and refused or held messages by reason |
| Time to alive | Minutes from your first deploy to the first accepted message |
| Slow | Your slowest reports and recalls |

The page has the same view, under its **Insight** button.

## 10. What is coming

- Archetypes are recorded today. Agents act through wiring, gates and figures. An `assistant` answering with a model, from its `system:` prompt, is next.
- More room than early access gives, once Builders need it.
- Rules over a report's rows, for calculations on your books.
