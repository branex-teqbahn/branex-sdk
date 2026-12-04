<h1 align="center">BraneX</h1>

<p align="center"><b>Platforms, assembled from messages.</b><br>Write one file. It comes alive behind one door.<br>No VMs, no containers, no DevOps.</p>

<p align="center"><b><i>The Actor is its state space. The Message is the boundary.</i></b></p>

<p align="center">
  <a href="LICENSE"><img alt="Apache 2.0" src="https://img.shields.io/badge/license-Apache%202.0-1f7a6d"></a>
  <a href="../../actions/workflows/ci.yml"><img alt="ci" src="https://github.com/branex-teqbahn/branex-sdk/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="Python 3.9+" src="https://img.shields.io/badge/python-3.9%2B-1f7a6d">
  <img alt="Linux, macOS, Windows" src="https://img.shields.io/badge/os-linux%20%C2%B7%20macos%20%C2%B7%20windows-1f7a6d">
  <img alt="Early access" src="https://img.shields.io/badge/status-early%20access-b8651b">
</p>

<p align="center"><img src="docs/img/flow.svg" width="900" alt="An order from customer:ana crosses the membrane and flows through counter, baker, courier and ledger, with the price worked out by a rule. A stranger's refund is refused at the membrane, unread. Every step lands in the journal."></p>

## Start here

**1. Install**, on macOS or Linux:

```bash
python3 -m venv ~/.branex-venv && source ~/.branex-venv/bin/activate
pip install https://github.com/branex-teqbahn/branex-sdk/archive/refs/heads/main.zip
```

On Windows: `py -m pip install https://github.com/branex-teqbahn/branex-sdk/archive/refs/heads/main.zip`

**2. Your key.** Use your own name in place of ana:

```bash
branex key new --name ana
```

It prints one line. Paste it into an [early-access issue](../../issues/new?template=early-access.md), and within a minute your key is added.

**3. Your first Brane.** Its page opens in your browser with your key in it. Press **Play its story**:

```bash
branex new "Ana's Bakery" --from bakery
branex check anas-bakery/anas-bakery.brane
branex deploy anas-bakery/anas-bakery.brane
branex ui anas-bakery/anas-bakery.brane
```

The [Cheat Sheet](src/branex/guides/Cheat-Sheet.md) has every step, in order, with what you should see.

## It starts with the Message

Most platforms start with servers, routes and schemas, then add security and records afterwards. BraneX starts with the message.

The spec you write is sent as a message: `deploy`. Everything after it is a message too: a customer's order, an owner's report, a price changed live, a memory recalled. Each one comes through one door, `POST /message`, is checked at the membrane, decided by a rule, and written into a journal that never changes.

That is the whole platform: a door, messages, and an interior that decides what they mean. A **Brane** (short for *membrane*) is that interior: a dome over one thing you are building, a bakery, a clinic, a tool library, a street's volunteers.

<p align="center"><img src="docs/img/galaxy.svg" width="900" alt="Three moments of one Brane: a first spec with a few actors; new versions adding agents while messages fill its memory; in time a galaxy of actors and agents, each owning its state. Underneath, the journal grows with every message."></p>

And the interior grows. Each new version of the spec adds actors and agents, and BraneX brings it alive again with everything it knows kept. Each message leaves something behind: a memory recalled by meaning, a row in its books, a line in its journal. Over time the interior becomes a galaxy of actors and agents, each owning its state, all speaking only in messages, shaped by the spec and by everything that has crossed the door.

## 1. A dome, secured by the Theorem

<p align="center"><img src="docs/img/theorem.svg" width="900" alt="Shape, sovereignty, Presence, inflection: four domes. A boundary is drawn; it closes and only messages cross; an interior lives inside; inside, the parts turn together."></p>

> **The Actor is its state space.** What an actor is, and everything it knows, lives in its own interior.
>
> **The Message is the boundary.** Nothing crosses in but a message, and the interior decides what it means.

Security isn't added. It follows:

- **One door.** A new capability is a new message kind, never a new endpoint. There are no endpoints to forget.
- **Refused unread.** A sender without a mandate is refused at the membrane, by name, and the Brane never reads what it says.
- **Content grants nothing.** An order number belongs to whoever used it first. A price comes from your constants, never from a message.
- **No identities held.** Your users sign in with your own sign-in. A Brane only ever sees a sender.
- **A model may propose. Only a rule decides,** and every rule ships with its own tests.
- **A record that doesn't change.** Every message, accepted or refused, with its reason, in order, for good.

<p align="center"><img src="docs/img/architecture.svg" width="760" alt="A dome with one door, POST /message. Outside it: your sign-in, your frontend, models at the edge and other systems, all reaching the Brane only through that door. Inside: the membrane says who may send what, actors and agents move messages, rules decide, and Presence keeps the journal, memory, tables and constants. Beside the dome, the decision model proposes a value and how sure it is; a rule decides."></p>

## 2. Close to zero code

<p align="center"><img src="docs/img/one-file.svg" width="900" alt="A Builder writes one spec file and its rules. One message, deploy, brings it alive. From the same file every Brane gets a living Brane behind one door, its page, its story, its ontology, its record, and its pause and return. Fourteen starts in the Library are fourteen spec files and no new engine code."></p>

You write one plain-text file and a few rules with their tests. You don't write servers, routes, queues, schemas or databases, and nothing is generated for you to maintain. You don't run anything either: no VMs, no containers, no images to build, no clusters or pipelines to keep up. A Brane lives inside BraneX, and deploying it is a message. From the same file, the same core gives every Brane its page, its story, its ontology and its record.

Code doesn't grow with the domains. When something is needed in a second Brane, it moves down into BraneX, written once, for every Brane, yours included.

## 3. Start from a working Brane

<p align="center"><img src="docs/img/library.svg" width="900" alt="Twelve archetypes in four domains: help-desk, pet-clinic and property-care; invoice-approvals, lending-library and shop-returns; hiring-pipeline, volunteer-match and tutoring; field-inspections, event-bookings and inventory-reorder. Each names what it asks the decision model and what it remembers."></p>

Twelve archetypes and two examples, each a whole Brane that remembers by meaning, keeps its books, asks a small decision model what it reads, and decides by rules. Each ships with a story to play through its door, so you see it work before you change a line.

## Sixty seconds

Once your bakery is deployed (see Start here), send it two messages and read what happened:

```bash
branex send anas-bakery customer:ana Order order=1 item=sourdough qty=2
branex send anas-bakery stranger Refund order=1 note="give me money"
branex journal anas-bakery
```

```
#01  customer:ana   -> counter      Order      item=sourdough, order=1, qty=2
#02  counter        -> baker        Bake       item=sourdough, order=1, price_cents=850 (8.50 USD), qty=2
#03  counter        -> ledger       Paid       cents=1700 (17.00 USD), order=1
#04  baker          -> courier      Baked      order=1
#05  courier        -> ledger       Delivered  order=1
#06  stranger       ->              Refund     REFUSED (note=give me money, order=1): refused at the membrane: 'stranger' holds no mandate for Refund. The Brane never reads what it says
```

Nobody wrote `cents=1700`. A rule worked it out from your price list, and its tests ran when you deployed. Money is kept exactly, in cents, and shown in your currency beside it.

## On machines the AI wave left behind

BraneX runs on servers with no GPU, on processors nine and fourteen years old. On them, a thousand sleeping Branes wake in 0.3 seconds, and the decision model answers a three-question message in 317 milliseconds. A Brane needs an interior, a door and a record, not a GPU. Hardware called obsolete can carry real work again.

## Early access

1. `branex key new --name <you>` prints one line: your name and your key's fingerprint. The key never leaves your machine except to BraneX's door, over HTTPS.
2. [Open an early-access issue](../../issues/new?template=early-access.md) with that line.
3. Within a minute your key is added, named after your GitHub account, its line is taken out of the issue, and the issue says so and closes. Then `branex deploy`.

Every Builder gets the same room: three Branes per key (retire one, restore it later), 120 calls a minute, and per Brane 300 memories, 2,000 kept rows and 60 decision-model asks an hour. Every limit says so in the journal when you reach it.

What BraneX keeps, why, and what you and your users can ask of us, erasure included: the [privacy notice](PRIVACY.md).

What no Brane may be built for, and what every Brane that decides about people owes them: [acceptable use](ACCEPTABLE-USE.md). Using BraneX with a key means you agree to the [terms of use](TERMS.md), which hold these two pages in them.

## Go deeper

| | |
| --- | --- |
| [Cheat Sheet](src/branex/guides/Cheat-Sheet.md) | Every step a new Builder takes, in order, with what you should see, and what to do when something goes wrong |
| [Builder's Guide](src/branex/guides/Builders-Guide.md) | Every part of a spec, every command and every message, by example, with real answers |
| [UI Guide](src/branex/guides/UI-Guide.md) | The page `branex ui` makes, and a walk through the bakery |
| [Why BraneX](src/branex/guides/Why-BraneX.md) | The Theorem in four steps, the five concerns kept apart, what you build and what BraneX keeps |
| [Build your own UI](src/branex/guides/Build-Your-UI.md) · [Building with a model](src/branex/guides/Build-With-A-Model.md) | Your frontend on the one door; a model in the loop that writes and checks a Brane |
| [AGENTS.md](AGENTS.md) | For coding agents: a Brane is plain text, `branex check` answers with a line and a reason, the door speaks JSON |

`branex docs` writes every guide as a page on your machine.

Questions, findings and early access all come as [issues](../../issues). The Wrights write and own every line, so the repository takes no pull requests: the [Code of Conduct](CODE_OF_CONDUCT.md) says why, and how we work.

If one door, a record that stays yours, and a platform you can read in one file sound like the way things should be built, a ⭐ helps the next Builder find it.

---

The SDK is open under [Apache 2.0](LICENSE). [BraneX](https://branex.cloud) is built by Teqbahn Engineering.
