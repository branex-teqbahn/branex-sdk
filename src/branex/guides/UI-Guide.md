# BraneX UI Guide

`branex ui` writes one HTML page for your Brane. It shows your Brane as a picture, lets you send it messages, ask its memory and run its reports, and shows every message as it happens. The page is yours: plain HTML and JavaScript, no build step, and it talks to your Brane only through its one door. This guide, and the Builder's Guide, are inside the page too, under its **Guide** button.

## Make the page

```
branex ui corner-bakery.brane
```

That writes the page next to your spec, named after your `brane_id`, and opens it in your browser with your Builder's key already in it. There is nothing to paste. `branex ui` opens a one-time page, readable only by you and deleted half a minute later, that hands your key to the Brane's page after `#` in its address. A browser never sends that part anywhere, and the page takes it out of the address at once and keeps it in this browser for every Brane's page.

At the top, the **BraneX** address and your **Key** are shown, not typed: the address is the one `branex ui` wrote in, and the key is locked once the page has it. **Use another key**, beside it, is for the rare time you need a different one. If the canvas ever gets lost, **Reset view** (or a double-click on its background) fits the whole Brane again.

The page is made from your spec, so run `branex ui` again after you change the spec, or after you upgrade `branex`, and reload the page.

To write the page without opening it, use `branex ui corner-bakery.brane --no-open`, then open it yourself (`open` on a Mac, `start` on Windows, `xdg-open` on Linux) and put your key in the **Key** box. Your key is in `~/.branex/key`, it starts with `bxk_`, and on a Mac `pbcopy < ~/.branex/key` copies it without showing it. The line `branex key show` prints is its fingerprint, the part you share, and the page never sends that.

## The top of the page

| Field | What it does |
| --- | --- |
| **Send as** | Who you are when you send, recall or report: `customer:ana`, `owner`, `supplier`, or anyone. The list suggests senders from your spec, and `stranger`. Change it to see the membrane at work |
| **BraneX** | The address of the BraneX host. It starts as `BRANEX_HOST` and is remembered in this browser |
| **Member token** | Only for a Brane with `## MEMBERS`: a token from your sign-in (or `branex member-token` while testing). When it is set, "Send as" shows the sender BraneX gave the token, and can't be changed. On any other Brane, leave it empty |
| **Key** | Your Builder's key (from `~/.branex/key`). It is remembered in this browser, and sent with every message as `x-branex-key`. On a computer you share, clear it when you are done |

## The picture: your Brane, its agents and its flows

| Shape | Is |
| --- | --- |
| The large rounded box | The **membrane**. Everything inside belongs to your Brane |
| Green boxes inside | Your **agents**, each with its role |
| Dashed boxes inside | Your **memory graphs** |
| Ovals outside | The **senders** from your `## MEMBRANE` |

| Line | Is |
| --- | --- |
| Green arrow, from outside | A message kind crossing the membrane to the agent that accepts it |
| Grey arrow | A message from one agent to another, from your `on` wiring |
| Dashed arrow | An agent remembering into a graph |

The picture is live. When a message passes, its arrow lights up. When a message is refused, the sender or the agent flashes red. Drag to move around, scroll or pinch to zoom.

## Send a message

1. Choose the kind, in the first box: every kind your membrane lets in from outside. The fields below it change with the kind.
2. Fill in its fields. Numbers for `int` and `float`, `true` or `false` for `bool`.
3. Send.

Two kinds of field fill themselves. **A field a rule looks up in your constants** (the bakery's `item`, read as `constants.price[item]`) is a list of the names your constants hold: `croissant`, `rye`, `sourdough`. Nothing to type, nothing to misspell. **A number your Brane counts** (the bakery's `order`, which its gate keeps for whoever used it first) is filled in with the next free one, and can't be changed here.

Under the button you see what the membrane decided: **"#7 accepted, to counter"**, or a **line in red**, which is a refusal, with its reason. Sending the same thing again gets the same answer, and the journal keeps each try. Then watch the journal: one message from outside can set off several inside.

## Recall from memory

Choose a graph, ask in plain words ("what does ana usually order?"), and press Recall. You get the nearest memories first, each with a score from -1 to 1, and who it came from. Only senders your spec lets recall get an answer. Everyone else is refused at the membrane, in red.

## Reports

One button per report in your spec. The answer is a table, with its row count and how long it took. Only senders your spec lets report get an answer; anyone else gets the refusal, in red. Its **Copy** button copies the table as rows.

## The journal

Every message, newest first: its number, who sent it, who received it, its kind, the decision, and its fields or the reason it was refused or held. It refreshes on its own: every second or so while things happen, every few seconds when it is quiet, and not at all while the page is hidden. It catches up the moment you look again. Its **Copy** button copies it as rows, ready to paste into a spreadsheet or a note; each report's table has one too.

| Tag | Means |
| --- | --- |
| accepted | Passed the membrane, or moved between agents |
| refused | Refused at the membrane, or by an agent's rule |
| held | A rule could not answer, so a message was not sent |

## Play its story

Every Brane in the Library comes with a story, its `dataset.json`: a few dozen messages, reports and recalls from the people it serves. Under the diagram, **Play its story** sends them through the door one at a time, about every two and a half seconds, each as the sender it names. The line beside the button says who is speaking and what they say, and the diagram lights each message as it crosses the membrane and moves between agents. **Pause** stops after the current message; **Resume** goes on from there. At the end it counts what the journal gained: its lines, and how many were refused or held. A message is accepted at the membrane first; an agent's gate may still refuse it, or a figure hold it, a moment later, as a line of its own. Every one is in the journal, with its reason.

Play it again and the story's own numbers come back: an order or a ticket number that's already used is refused, because it belongs to whoever used it first. That's the Brane working, not the story failing.

It needs your Builder's key. A Brane that signs its members in by token plays its story from a terminal instead, where test tokens are made: run `branex simulate`, and keep the page open to watch each message arrive. `branex simulate` also ends with a summary and the observed layer of the ontology, which the page's Ontology button then shows.

## Constants

Your business numbers: the currency, prices, rates and hours from `## CONSTANTS`. The card lists each one with its kind, and shows the spec's default beside any you have changed. Pick one, type a new value and press **Set**: a bare amount such as `7.00` takes the Brane's currency. It needs your Builder's key, and is used from the next message on.

## Ontology

The **Ontology** button opens what your Brane's world is made of: the actors outside, the messages at the boundary, the agents inside and their state, what the decision model may answer, and which rules decide. `branex ui` writes it from your spec, beside the page, the first time. After `branex simulate` or `branex ontology`, the same button shows how the Brane has been used too: who sent what, what the model proposed and how sure it was, what each rule refused or held. **Refresh** reloads it; **Open in its own tab** gives it the whole window.

## Insight

The **Insight** button opens your Brane against its early-access limits (memories and kept rows, each as a bar), then who, where, when and what across all your Branes, not just this one: calls by country and client, by day and hour, deploys, and what was refused and why. It starts with **What to look at**: refusal patterns read as advice, such as a membrane line that may be missing. It needs your Builder's key, and shows only the Branes your key deployed.

## Try this with the bakery

1. **Send as `customer:ben`**, an Order for `croissant`, quantity 6. Watch counter, baker, courier and ledger light up in turn.
2. **Send as `stranger`**, a Refund. It flashes red at the membrane. The journal says why.
3. **Send as `customer:ana`**, a Refund for Ben's order. The membrane lets it in, and the counter's rule refuses it.
4. **Send as `owner`**: run `takings`, and recall "what does ana usually order?".
5. **Try something not on the price list.** The page offers only what your constants price, so send it from the command line: `branex send <brane> customer:ana Order order=99 item=baguette qty=2`. Nothing is baked: `Bake` is held, because the price rule could not answer, and BraneX does not guess. Your page is one client; the Brane keeps its rules for every client.
6. **Send as `owner`**, a Menu: `rye`, with a note such as "dark rye, baked on Fridays". menu-keeper remembers it. A Menu describes; it never sets a price. Prices live in Constants (step 8), where only your key changes them.
7. **In Recall from memory**, as `owner`: choose `menu`, ask "is there rye bread?", and press Recall. The Menu you just sent comes back.
8. **In Constants**, set `price.rye` to `7.00`. The change is journaled as a `Constants` line from `builder:<you>`. Order rye as Ana: `Paid` now says `cents=700 (7.00 USD)` per loaf.
9. **Try to take over an order.** From the command line, reuse Ana's order number as Ben: `branex send <brane> customer:ben Order order=1 item=rye qty=1`. The counter's `new-order` rule refuses it: an order number belongs to whoever used it first, so no one can take over another's order, or refund it.

## Make it yours

The page is a starting point. Change its look, remove what you don't need, put it anywhere: on your own site, in an app, behind your own sign-in. Whatever you build talks to your Brane the same way, through `POST /message`. The Builder's Guide lists every message type.

Your frontend can also hand what your Brane says to a language model of your choice, through that model's own API. Your Brane neither needs nor provides one: it holds the memory, the rules and the books, and your frontend decides how to present them.

The diagram uses Cytoscape.js, loaded from cdnjs. If you need the page to work offline, save that one file next to the page and point the `<script>` tag at it.
