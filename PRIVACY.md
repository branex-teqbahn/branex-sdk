# BraneX privacy notice

*Version 1, 4 December 2026.*

[BraneX](https://branex.cloud/) is made by the [Teqbahn Foundation](https://teqbahn.com/), a 501(c)(3) nonprofit organization (EIN 86-3034752) ("we"). This notice says what BraneX keeps, where, for how long, and what you can ask of us. It is written for two kinds of people: **Builders**, who hold a BraneX key and deploy Branes, and **the people who use a Builder's Brane**, whose messages pass through its door.

We wrote it from what the host actually does. If anything here stops being true, this notice changes first.

## Who decides what

- **Your account as a Builder**: your key's fingerprint, your GitHub login, and the log of calls to the door. We decide what is kept and why. Under India's Digital Personal Data Protection Act 2023 (DPDP Act) we are the *Data Fiduciary* for it; under the GDPR, the *controller*.
- **What is inside your Brane**: the messages your users send, its journal, memory and tables. You decide what your Brane asks for and why, so you are the Data Fiduciary (controller) for it, and we keep it only to run your Brane, as your *Data Processor*. We never use it for anything else.

## What we keep about Builders

| What | Why | How long |
| --- | --- | --- |
| Your key's **fingerprint** (a SHA-256 hash) and its name, which is your GitHub login | To know a call comes from your key | While your key is in use, and until you ask us to remove it |
| Your **early-access issue** on GitHub | To add your key | Once your key is added, BraneX takes your key's line out of the issue and closes it. The closed issue stays on GitHub, without the line, under GitHub's own terms. We delete it if you ask |
| The **door's log**: for each call, when, how long it took, its type, the Brane and message kind, whether it was accepted, why it was refused, your key's name (or for a member only their family, such as `customer`), the IP address and country it came from, and the client and browser it said it was | To keep BraneX safe, to see where Builders get stuck, and for `branex insight` | For as long as BraneX runs: it is the door's security record. The DPDP Rules ask that such logs be kept for at least a year |

We never keep your key itself. It stays on your machine, and reaches only BraneX's door, over HTTPS, with each call. We never log a key, a member's token, or the value of any field in a message.

## What a Brane keeps

Everything your Brane holds lives in its own dataspace, on hardware BraneX runs itself. No Brane can see another's.

- **Its spec and rules**, as you deployed them.
- **Its journal**: every message, accepted or refused, with its sender as your Brane knows them (such as `customer:ana`), its fields, and the reason for each decision, in order.
- **Its kept rows**, **memories** (with the numbers a memory model makes from their words, so they can be found by meaning), **report tables** and **constants**.
- For members, a **SignIn** line when they sign in: the sender your sign-in gave them, the issuer, and when their token ends. Never the token.
- A **retired** Brane is kept on its retired shelf, as it was, until you bring it back or ask us to delete it.

**How long**: as long as your Brane runs or waits on its retired shelf, and until you, or a person it holds, asks for it to be erased.

BraneX holds no one's identity. Your users sign in with your own sign-in; a Brane sees only a sender.

## The models

Two small models run on BraneX's own hardware: the **decision model**, which reads a message and proposes an answer for a rule to decide on, and the **memory model**, which turns words into numbers so memories can be found by meaning. Neither keeps what it is sent: their logs hold only when, how many, how long and whether they answered. While a Brane runs, it remembers a decision model's answer in memory, so the same question costs nothing twice; that is never written down.

Nothing in any Brane trains any model, ours or anyone's.

`branex draft` is different: it asks a model of your choosing, with your own key, from your own machine. That call never reaches BraneX.

## Who else sees it

Calls reach the door through a network provider, which sees the IP address a call comes from. The SDK's code and the early-access issues are on **GitHub**. No one else is given your data, and we say so here before that changes.

## Copies

Every night BraneX copies every Brane's dataspace and the door's log, and keeps the copies, so that a Brane lost to a failed disk can come back. Copies are kept for as long as BraneX runs, and every erasure reaches them, the same night.

## Erasure

A person whose data is in a Brane may ask to have it erased: the DPDP Act gives that right (section 12), so does the GDPR (Article 17), and so do other laws like them.

- **If you use a Builder's Brane**, ask the Builder: only they know which sender is you. They run `branex erase`, and every line you sent, everything that followed from it, your kept rows and memories, and your name in the door's log are erased, in the Brane and in every copy of it on its retired shelf. That night the copies forget you too, before they are sent on. The Brane's journal keeps the place of each erased line, and records that an erasure happened and how much went, never whose. If a Builder doesn't answer you, write to us (below) and we will.
- **If you are a Builder**, write to us and we remove your key, delete your Branes and their retired copies, and your early-access issue. Your lines in the door's log stay, as its security record.

What we can't reach: a journal a Builder took home with `branex export`, and what a Builder keeps in their own systems. Those are theirs to erase.

## Your other rights

- **To see what we hold**: a Builder has `branex export` (a Brane's whole journal and constants) and `branex insight` (the door's log for their own Branes). Anyone may write to us and ask.
- **To correct it**: a Brane's journal records what happened, in order, and is never rewritten, except to erase. A correction is a new message. For your Builder's account, write to us.
- **To withdraw consent**: stop using the key, retire your Branes, and ask us to erase what is left.
- **To complain**: write to us (below) first. In India you may then go to the Data Protection Board of India; in Europe, to your data protection authority.

## Children

Early access to BraneX is for Builders of 18 or older. A Builder whose Brane serves children must have a parent's verifiable consent before it takes a child's data, as section 9 of the DPDP Act requires, and under the GDPR as the law of the child's country asks.

## Security

Keys are kept only as fingerprints. The door fails closed: if it can't read its keys, it refuses every call. Every call comes over HTTPS. Each Brane's dataspace is its own, and a message is checked at the membrane before anything reads it. If personal data we hold is ever exposed, we tell every Builder and person affected without delay, and the Data Protection Board of India, and other authorities where the law asks.

## Contact

Write to **branex@teqbahn.com** about anything in this notice: a question, a request, or a complaint. We answer within 30 days.

## Changes

Each version of this notice is dated, and every change to it is in the SDK's history on GitHub. If a change takes anything further from you, we say so in the README and to every Builder before it applies.
