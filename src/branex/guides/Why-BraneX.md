# Why BraneX

The README says what BraneX is in a few minutes. This page says why it is built the way it is: the Theorem, the five concerns it keeps apart, what you build and what BraneX keeps, and the ideas underneath.

## Built for Presence

The cloud was built for compute. A virtual machine doesn't know what it holds, and a tenant belongs to whoever holds it. Your data, and your community's, ends up as someone else's asset.

BraneX is built for **Presence**. A **Brane** (short for *membrane*) is a dome over one thing you are building: a bakery, a clinic, a tool library, a street's volunteers. Everything that thing is lives under the dome: its agents, its rules, its memory, its records. Its agents share nothing, speak only in messages, and decide by rules you can test. Inside, it works like a cell: its actors, agents, decision model and rules do what the Brane needs, and nothing else. There are no LLMs inside.

> *If you didn't build it and can't fix it, don't use it.*

Not everything needs to be generated again all the time. The system of record shouldn't be. You write one file, the Brane. BraneX keeps it running.

## An interior that grows

![Three moments of one Brane: a first spec with a few actors; new versions adding agents while messages fill its memory; in time a galaxy of actors and agents, each owning its state. Underneath, the journal grows with every message.](../../../docs/img/galaxy.svg)

A Brane doesn't stay as you first wrote it. It grows two ways, and neither takes code:

- **By the spec.** Each new version adds actors, agents, rules, questions, reports. `branex deploy` brings it alive again with its state, memory and journal kept, so the interior grows without starting over.
- **By the messages.** Every message that crosses the door leaves something behind: a memory recalled by meaning, a row in an agent's books, a line in the journal. The ontology's observed layer shows the interior as it is being used.

Over time the interior becomes a galaxy of actors and agents, each owning its state, all speaking only in messages. Today the galaxy grows by your spec; agents that bring new agents into being, within what the spec allows, are what comes next.

## The Theorem, in four steps

> **The Actor is its state space.** There is no outside: what an actor is, and everything it knows, lives in its own interior.
>
> **The Message is the boundary.** Nothing crosses into an interior but a message, and the interior decides what that message means.

Everything in BraneX follows from those two statements. A Brane is the Actor's sovereign execution interior. `POST /message` is its only door. BraneX builds the Theorem in four steps: shape, sovereignty, Presence, inflection.

**Without shape, there is no sovereignty.** A thing with no boundary of its own is a tenant, and a tenant belongs to whoever holds it.

**Without sovereignty, there is no Presence.** If anything can reach in, the interior isn't the thing's own. It's a copy kept somewhere else.

**Without Presence, there is no notion of inflection.** Systems that matter rarely fail at a threshold. Their parts begin to move differently, together, before any one number says so. You can only see that turn from the inside, where each part keeps its own state.

The SDK is where you start: shape (a spec), sovereignty (a membrane), Presence (actors, memory, a journal). Inflection is what the interior makes visible: in every Brane, each rule that turns a flow is named in the journal, and `branex insight` reads where your Brane turns.

## Security that follows from the Theorem

Security in a Brane isn't a layer added afterwards. Each guarantee is the Theorem, applied:

- **One door.** A Brane has exactly one way in, `POST /message`. A new capability is a new message kind in the spec, never a new endpoint, so there are no endpoints to forget.
- **Refused unread.** `## MEMBRANE` says who may send, recall and report what. A sender without that mandate is refused at the membrane, by name, and the Brane never reads what the message says.
- **Content grants nothing.** A message can't make itself an owner. An order number belongs to whoever used it first; a return's days since the sale come from the shop's till, not the customer; a price comes from your constants, which only your key changes. In the Library, every kind a whole family of senders may send is gated on who holds the row it would change, and a test checks it.
- **No identities held.** Your users sign in with your own sign-in. The Brane checks a token and gets a sender, `customer:ana`: never a name, an email or a password.
- **A model may propose. Only a rule decides.** The decision model answers with a value and how sure it is; a rule, with its own tests, decides what that means. Ask it to name what it reads, not to judge how serious it is, and keep safety in the rule.
- **A record that doesn't change.** Every message, accepted or refused, goes into the journal, in order, for good, with its reason. Tables and memory are made from it.
- **Fail closed.** If BraneX can't read its Builder's keys, the door closes for everyone, and says why.

## Five concerns, kept apart

Under the dome, the Actor is its state space. At its edge, the Message is the boundary. Everything else stays outside and speaks through the one door.

![Outside the Brane: identity in your own sign-in, your UI hosted anywhere, and models at the edge, all reaching the Brane through one door. Inside: the membrane, actors and agents, rules, and Presence: journal, memory, tables and constants.](../../../docs/img/architecture.svg)

| Concern | Where it lives | What it may never do |
| --- | --- | --- |
| **Identity** | Outside, in *your* sign-in: Auth0, Clerk, Cognito, or your own. The Brane checks a token and gets a sender, `customer:ana` | Live in the Brane. No passwords, no emails, no profiles: only who is speaking, set by BraneX, never by the message |
| **UI** | Yours. `branex ui` generates a page from your spec, with the Brane's diagram drawn live. Change it, or throw it away, and host it anywhere | Reach inside. A frontend talks only in messages, through one door |
| **Actors and agents** | Inside. Each has a role, owns its state, and accepts only the kinds it declares | Decide. Wiring moves messages, keeps tables and remembers. It never chooses |
| **Inflections** | Inside, as rules: a *gate* that must pass before an actor acts, a *figure* that works out a number. Each ships with its own tests | Guess. A rule that can't answer refuses or holds its message, and the journal says why |
| **Models** | At the edge: in your frontend, or in agents that build. On BraneX's own hardware, a small embedding model gives memory its meaning, and a decision model answers a spec's `## QUESTIONS` with a value and how sure it is | Decide. A model may propose. Only a rule decides. A model's suggestion from outside is a message, and crosses the membrane like anything else |

## Close to zero code

You write one spec, plain text, and a few rules with their tests. From that file, the same core gives every Brane the rest: the living Brane behind its door, its page, its simulation, its ontology, its record, its guides, its pause and return. Nothing is generated for you to maintain, and nothing runs as a machine of yours: no VMs, no containers, no images to build, no clusters or pipelines to keep up. A Brane lives inside BraneX, and deploying it is a message.

The fourteen starts in the Library are fourteen spec files, and not one line of new engine code. The rule that keeps it that way: **when the same thing is needed in a second Brane, it moves down a level.** Archetype, then SDK, then BraneX: each level down, it is written once and every Brane above it has it. Code doesn't grow with the domains. The core gets better, and every Brane inherits it.

| You'd usually build | In a Brane |
| --- | --- |
| Routes, controllers, an API gateway | One door, `POST /message`. A new capability is a new message kind, never a new endpoint |
| Auth middleware, roles, permission checks | `## MEMBRANE`: who may send, recall and report what. Checked before anything is read |
| Queues and workers | Actors that share nothing and pass messages |
| Business logic spread through code | **Rules** with their own tests. BraneX runs them at every deploy, and refuses a deploy whose tests fail |
| Audit logs | The **journal**: every message, accepted or refused, with the reason |
| A database schema, then reports | Tables made from your messages. Reports are read-only SQL in the spec |
| A vector store, wired by hand | `## GRAPHS`: semantic memory the Brane writes and recalls by meaning |
| Config files and redeploys for a price change | `## CONSTANTS`, changed live by you, and journaled |

## What you build, and what BraneX keeps

| You build, and you can fix | BraneX keeps, under the dome |
| --- | --- |
| The spec: one plain-text file, and your rules with their tests | The engine that runs it: actors, the membrane, rules, memory, tables |
| Your UI and UX, in any framework, with any model's help ([Build your own UI](Build-Your-UI.md)) | The one door, and every check at it |
| Your sign-in, and your users' identities | The journal: the record that doesn't change |
| Which model helps you build, from OpenRouter or your own machine ([Building with a model](Build-With-A-Model.md)) | The decision model and the embedding model, which answer and keep nothing |

And what that means for your data:

- **Your users stay yours.** BraneX doesn't hold user identity, and never will.
- **Your data stays in your Brane.** Each Brane has its own folder on BraneX's hardware. No Brane can see another's. Your key reaches only the Branes it deployed.
- **Your record leaves with you.** `branex export <brane>` writes the whole journal and your constants to your machine, in plain JSON lines.
- **The door keeps a log of calls, not contents.** Each call is logged with your key's name, the IP address and country, the type, and why a call was refused, so the places Builders get stuck can be fixed. Never your key, a token or a field value. `branex insight` shows you the same, for your own Branes.
- **The SDK is open.** Apache 2.0. The engine that runs Branes is BraneX's own.

## Under the skin

None of this is new in isolation, and we say so gladly.

- **Plan 9** taught that everything can be one kind of thing, reached one way. Every Brane is addressed, and reached, the same way.
- **The actor model** taught that computation can be many interiors that share nothing and speak only in messages.
- **Rust** made it possible to hold an interior's ownership exactly, with nothing between the Brane and the machine.

A Brane is those three ideas taken all the way down. The skin isn't a product added on top. It's what the substrate already is.

## Status

| When | What |
| --- | --- |
| **Today** | The Library: twelve learning apps and two examples to start from; the spec and `branex check`; deploy with state kept; actors, gates and figures with tests run at deploy; semantic memory; tables and reports; business constants in any ISO 4217 currency; bring-your-own sign-in (JWKS or a registered secret); questions answered by a local decision model, with the probability your rules decide on; the journal; insight; the generated page with its guide and ontology; simulation with datasets; retire and restore; early-access limits that say so when reached |
| **Next** | Agents that bring new agents into being, within what the spec allows; assistant agents backed by a model, whose proposals still cross the membrane; room beyond early access's limits |
| **Not yet** | Running the engine yourself |
