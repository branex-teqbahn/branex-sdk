# BraneX cheat sheet

Every step a new Builder takes, in order, and what you should see. Each one was run end to end on a fresh machine, by someone with nothing but this page.

## 1. Install

macOS and Linux:

```bash
python3 -m venv ~/.branex-venv && source ~/.branex-venv/bin/activate
pip install https://github.com/branex-teqbahn/branex-sdk/archive/refs/heads/main.zip
```

Windows: `py -m pip install https://github.com/branex-teqbahn/branex-sdk/archive/refs/heads/main.zip`

Pip may say it is an old version and should be upgraded. That warning is harmless, and BraneX installs either way. `branex --help` shows every command; the ones you need first are below, in order.

## 2. Your key

```bash
branex key new --name ana
```

```
Your key is in ~/.branex/key, readable only by you. Keep it there.
To ask for early access, open an issue with only this line in it:

  ana 0ea9ea229349659199a299deeae6ab01ab2282b61ed0f2838b494aa9a3372825
```

The line is your key's fingerprint, a one-way hash. It can check your key, never become it, and it stays in your issue only until your key is added: then BraneX takes it out. The key itself stays in `~/.branex/key` and goes only to BraneX's door, over HTTPS.

## 3. Early access

Open an [early-access issue](https://github.com/branex-teqbahn/branex-sdk/issues/new?template=early-access.md) and paste that one line. You need a GitHub account. Within a minute your key is added, named after your GitHub account, its line is taken out of the issue, and the issue says so and closes.

## 4. Your first Brane

```bash
branex new "Ana's Bakery" --from bakery
branex check anas-bakery/anas-bakery.brane
branex deploy anas-bakery/anas-bakery.brane
```

`check` runs on your machine and says what is inside: agents, messages, memory, and every rule with its tests. `deploy` sends the spec as a message: no image to build, no container, no VM. BraneX runs every rule's tests again before the Brane comes alive:

```
anas-bakery is alive. Its one door: https://door.branex.cloud/message
  rule    new-order: 2 tests pass
  rule    order-total: 3 tests pass
```

## 5. Send messages, read the journal

```bash
branex send anas-bakery customer:ana Order order=1 item=sourdough qty=2
branex send anas-bakery stranger Refund order=1 note="give me money"
branex journal anas-bakery
```

```
#01  customer:ana   -> counter      Order      item=sourdough, order=1, qty=2
#02  counter        -> baker        Bake       item=sourdough, order=1, price_cents=850 (8.50 USD), qty=2
#03  counter        -> ledger       Paid       cents=1700 (17.00 USD), order=1
#06  stranger       ->              Refund     REFUSED: refused at the membrane: 'stranger' holds no mandate for Refund
```

Customers write in as `customer:` and a name. A sender the membrane doesn't name is refused, unread, and the refusal is kept with its reason.

## 6. Its page

```bash
branex ui anas-bakery/anas-bakery.brane
```

The page opens in your browser with your key already in it, shown locked. Press **Play its story** to watch a morning at the bakery go through the door, step by step. If the drawing of the Brane ever gets lost, **Reset view** brings it back. The [UI Guide](UI-Guide.md) walks through the whole page.

## 7. Change it

The spec is one plain-text file. Add a baguette to the price list, under `## CONSTANTS`:

```
price.baguette: 4.25 USD
```

Then check and deploy again:

```
anas-bakery is alive (updated, state kept).
```

Everything the Brane already knows is kept. An order for something with no price is held, not guessed: once the price is there, the same order goes through.

## 8. Prices, live

```bash
branex constants anas-bakery
branex constants anas-bakery price.baguette=4.50
```

The change is journaled under your key and used from the next message on. A live change survives your next deploy, and `branex constants` shows the spec's value beside it as the default. To go back to the spec's price, use `price.baguette=default`.

## 9. Ask it

**For a count, a list or a total, run a report.** It answers exactly:

```bash
branex report anas-bakery owner best-customers
branex report anas-bakery owner takings
```

**To find what was said, recall it, by meaning.** First give it more to remember: `simulate` plays the story that came with the bakery, a morning of orders and refunds from ten customers (step 10 says more).

```bash
branex simulate anas-bakery/anas-bakery.brane
branex recall anas-bakery owner customers "who orders baguettes?"
branex recall anas-bakery owner customers "anything squashed?"
branex recall anas-bakery owner customers "who mentioned their dog?"
```

```
customer:eli  1 memory, related
  related  0.568  Order    item=baguette, order=5, qty=2

1 memory from customers, closest in meaning first, 4 distant left out (--all shows them) (journaled as #82)
```

```
Nothing close to that in customers, but one memory stands out from the rest:
customer:ben  1 memory, the best match, though not close
  best     0.390  Refund   note=Two were squashed in the box., order=2

1 memory from customers, closest in meaning first, 4 distant left out (--all shows them) (journaled as #83)
```

```
Nothing close to that in customers. Try other words, or ask about someone by name.

0 memories from customers, closest in meaning first, 5 distant left out (--all shows them) (journaled as #84)
```

Each answer is judged against the rest of its memory and says how close it is: **close**, **related** or **distant**. Every memory in a bakery is an order, so being an order isn't enough to count: the croissant orders are left out of the baguette question. Distant ones are left out (`--all` shows them). If nothing is related but one answer clearly stands out, it is shown as the best match, and a question nothing answers gets "Nothing close to that".

Ask in your own language. The memories are in English; the question needn't be:

```bash
branex recall anas-bakery owner customers "¿quién pidió que le devolvieran el dinero?"
```

```
customer:ben  1 memory, related
  related  0.312  Refund   note=Two were squashed in the box., order=2

1 memory from customers, closest in meaning first, 4 distant left out (--all shows them) (journaled as #86)
```

Recall doesn't count, list, add up or look up prices, and it says so when you ask it to.

## 10. From the Library

```bash
branex library
branex new "My Clinic" --from pet-clinic
branex deploy my-clinic/my-clinic.brane
branex simulate my-clinic/my-clinic.brane
```

`simulate` plays the Brane's whole story and says, for each step, what the decision model proposed and how sure it was, and what the rules did with it:

```
  8  client:hal   VisitRequest   let in; proposed visit=injury 92%, soon=within a few days (1.78) 46%, ... Book to scheduler
 13  client:otto  VisitRequest   let in; proposed visit=illness 29%, ... then REFUSED by sure-of-visit
```

The model only proposes. A rule decides: here it refused to guess when the model was only 29% sure.

## 11. Your room

Each key runs three Branes at a time. A fourth deploy is refused, naming the three and the way out:

To free a slot, retire a Brane. It is kept on BraneX's shelf, journal and all:

```bash
branex retire anas-bakery --yes
```

To see what's on the shelf, and to bring one back once a slot is free:

```bash
branex retired
branex restore anas-bakery
```

Every Builder also gets 120 calls a minute and, per Brane, 300 memories, 2,000 kept rows and 60 decision-model asks an hour. Every limit says so in the journal when you reach it.

## 12. Take it home, and look back

```bash
branex export anas-bakery
branex insight --days 1
```

`export` writes the Brane's whole journal and its constants to your machine: its system of record, yours. `insight` shows each Brane against its limits, what was refused and how often, and what to look at.

## When something goes wrong

| You see | It means | Do this |
| --- | --- | --- |
| `holds no mandate for …` | The membrane doesn't let that sender send it | Add a line to `## MEMBRANE`, if they should |
| `rule … answered FAIL` | A rule refused, on purpose | Nothing, if that's right. If not, look at the rule's tests |
| `held … could not answer (NOT_STATED)` | A rule had nothing to work with, like a missing price | Add the missing constant, and deploy |
| `your key already runs … 3 Branes` | Your room is full | `branex retire <brane> --yes` |
| `… is not your Brane` on the page | The page has another key | Run `branex ui` again on the machine you deployed from |
| `429` | Too many calls in a minute | Wait the seconds it says |
| `key is not known here` | Your key isn't added yet | Open the early-access issue in step 3 |

Questions and findings are welcome as [issues](https://github.com/branex-teqbahn/branex-sdk/issues). The [Builder's Guide](Builders-Guide.md) has every part of a spec, every command and every message.
