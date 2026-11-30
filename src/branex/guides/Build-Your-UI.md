# Build your own UI on the one door

> **The Actor is its state space. The Message is the boundary.**

A Brane is a dome over the system you built. It has exactly one door: `POST /message` at `https://door.branex.cloud/message`. Your UI never reaches inside. It sends messages through that door, and reads what the Brane chose to answer. Nothing but a message gets through, and a message waits at the membrane to be interpreted by the Brane's own rules.

That makes your UI simple. There are no routes to learn, no schema to mirror, and no business logic to copy into the frontend. Every page you will ever build for a Brane is made of the same six calls.

`branex ui <file>.brane` writes a complete page for any Brane, which is the fastest start. This guide is for when you want your own: React, Svelte, plain HTML, a mobile app, or anything else that can make an HTTPS request. The examples use the Library's `help-desk`. Start one with `branex new "Your Desk" --from help-desk`.

## 1. Two kinds of page

| Page | Who uses it | How it proves who's speaking |
| --- | --- | --- |
| **Your page** (a console, a dashboard, a tool for staff) | You, while you build and run the Brane | Your Builder's key, in the `x-branex-key` header. **Keep it on your machine.** Never put it in a page others can load |
| **A public page** (customers, members, the people the Brane serves) | Anyone | A token from *your* sign-in (Auth0, Clerk, Cognito or your own), checked by the Brane's `## MEMBERS`. The Brane gets a sender, such as `customer:ana`, and never a password |

Identity stays outside the dome. The door checks a key or a token, and the Brane only ever sees a sender.

## 2. The six calls

Every call is a `POST` of JSON to the one door. Its `type` says what it is.

| `type` | Does | Your page | A public page |
| --- | --- | --- | --- |
| `session` | Binds a sender once, and gets a `session_id` | ✓ (key + sender) | ✓ (token) |
| `message` | Sends one message of a kind your spec declares | ✓ | ✓ |
| `recall` | Asks a memory graph, by meaning | ✓ | ✓ |
| `report` | Runs a report from the spec | ✓ | ✓ |
| `journal` | Reads every line since a number | ✓ | |
| `constants` | Reads or changes your business numbers | ✓ | |

A sender rides only in the session, never in a message. A message that claims `sender=owner` in its fields proves nothing, and the membrane ignores it.

### `session`

With your key:

```json
{"type": "session", "brane": "your-desk", "sender": "customer:ana"}
```

With a member's token, and no key:

```json
{"type": "session", "brane": "your-desk", "token": "<the token from your sign-in>"}
```

```json
{"ok": true, "brane": "your-desk", "session_id": "s-7f3a…", "sender": "customer:ana"}
```

### `message`

```json
{"type": "message", "brane": "your-desk", "session_id": "s-7f3a…", "kind": "Ticket",
 "fields": {"id": 1, "subject": "Refund not received", "body": "I cancelled two weeks ago and …"}}
```

The answer is the message's own journal line:

```json
{"seq": 1, "from": "customer:ana", "to": "desk", "kind": "Ticket", "decision": "accepted",
 "reason": "", "fields": {"id": 1, "subject": "Refund not received", "body": "…"}, "asking": true}
```

`decision` is `accepted` or `refused`, and `reason` says why. `"asking": true` means the agent that received it asks the decision model first, so what follows, the `PROPOSED` line and the rules' decisions, arrives a moment later. On your page, read it with `journal`.

### `journal`

```json
{"type": "journal", "brane": "your-desk", "since": 1}
```

```json
{"brane": "your-desk", "journal": [
  {"seq": 2, "from": "desk", "to": null, "kind": "Ask", "decision": "proposed",
   "fields": {"department": "billing", "department_p": 0.9554, "urgency": 1.3886, "urgency_p": 0.4962},
   "reason": "the decision model proposes, for Ticket from 'customer:ana': … A rule decides"},
  {"seq": 3, "from": "desk", "to": "router", "kind": "Route", "decision": "accepted",
   "fields": {"id": 1, "department": "billing", "urgency": 1.3886, "priority": 2}, "reason": ""}]}
```

Read from the last `seq` you've seen. Every `decision` is one of `accepted`, `proposed`, `refused` or `held`, and every line but `accepted` carries its reason. Show the reason as it is: it was written to be read.

### `recall`

```json
{"type": "recall", "brane": "your-desk", "session_id": "s-…", "graph": "tickets",
 "question": "who has asked about refunds?", "k": 3}
```

```json
{"seq": 4, "memories": [{"score": 0.61, "memory": {"sender": "customer:ana", "kind": "Ticket", "fields": {…}}}]}
```

The sender must be one the membrane lets recall that graph: `owner may recall tickets`.

### `report`

```json
{"type": "report", "brane": "your-desk", "session_id": "s-…", "report": "open-tickets"}
```

```json
{"seq": 5, "decision": "accepted", "report": "open-tickets",
 "result": {"fields": ["department", "tickets", "urgency"], "rows": [["billing", 1, 1.39]], "more": false, "ms": 6}}
```

`fields` names the columns and `rows` holds the values, so any table component can show it.

### `constants`

```json
{"type": "constants", "brane": "your-desk"}
{"type": "constants", "brane": "your-desk", "set": {"limit.approval": "750.00 USD"}}
```

A change is checked against its kind, takes effect at once, and is journaled.

## 3. When the door says no

A refusal is never silent. It is a non-200 status with the reasons:

```json
{"ok": false, "problems": ["your-desk is waking up after a restart: try again in a few seconds"]}
```

| Status | Means | Your UI |
| --- | --- | --- |
| 400 | The call isn't well formed | Show the problem; it names the field |
| 401 | Unknown key, or a refused sign-in | Ask for a new token |
| 403 | Not allowed: not your Brane, or past a limit | Show the reason |
| 404 | No such Brane | Show the reason |
| 429 | Too many calls a minute | Wait the seconds it names, then retry |
| 503 | The Brane is waking up | Retry after a second or two |

A message the membrane refuses still answers `200`: the refusal *is* the answer, with `decision: "refused"` and its reason.

## 4. A client in thirty lines

This is everything a page needs. It ships with the SDK as [`brane.js`](brane.js), next to this guide.

```js
// brane.js: one door, six calls
export function brane(id, { door = "https://door.branex.cloud/message", key = null } = {}) {
  if (/^http:\/\//i.test(door) && !/^http:\/\/(localhost|127\.|10\.|192\.168\.)/i.test(door))
    throw new Error("BraneX answers only over HTTPS: use https://, so a key never travels unencrypted");
  let session = null;
  async function call(body) {
    for (let attempt = 0; attempt < 5; attempt++) {
      const headers = { "content-type": "application/json" };
      if (key) headers["x-branex-key"] = key;
      const r = await fetch(door, { method: "POST", headers, body: JSON.stringify({ brane: id, ...body }) });
      const out = await r.json().catch(() => ({}));
      if (r.status === 503) { await new Promise(s => setTimeout(s, 1500)); continue; }   // waking up
      if (!r.ok) throw new Error((out.problems || [r.statusText]).join("; "));
      return out;
    }
    throw new Error(`${id} did not wake up`);
  }
  return {
    async signIn({ sender, token }) { session = (await call(token ? { type: "session", token } : { type: "session", sender })).session_id; },
    send: (kind, fields) => call({ type: "message", session_id: session, kind, fields }),
    recall: (graph, question, k = 5) => call({ type: "recall", session_id: session, graph, question, k }),
    report: (report) => call({ type: "report", session_id: session, report }),
    journal: (since = 0) => call({ type: "journal", since }),
    constants: (set) => call(set ? { type: "constants", set } : { type: "constants" }),
  };
}
```

## 5. A whole page

A ticket form for the help desk that shows what the Brane did with each ticket. It is a page for *you*, so it asks for your key and keeps it only in memory, never in the page's source.

```html
<!doctype html>
<meta charset="utf-8"><title>Your Desk</title>
<input id="key" type="password" autocomplete="new-password" placeholder="your Builder's key">
<input id="subject" placeholder="subject"> <textarea id="body" placeholder="what happened?"></textarea>
<button id="send">Send ticket</button>
<pre id="out"></pre>
<script type="module">
import { brane } from "./brane.js";
const $ = id => document.getElementById(id);
let desk, seen = 0, next = 1;
$("send").onclick = async () => {
  desk ??= brane("your-desk", { key: $("key").value });
  await desk.signIn({ sender: "customer:ana" });
  const line = await desk.send("Ticket", { id: next++, subject: $("subject").value, body: $("body").value });
  show(line); seen = line.seq;
  if (line.asking) await follow();
};
async function follow() {            // read what follows until the Brane has been quiet a moment
  for (let quiet = 0; quiet < 6; ) {
    const { journal } = await desk.journal(seen);
    journal.forEach(show); if (journal.length) { seen = journal.at(-1).seq; quiet = 0; } else quiet++;
    await new Promise(s => setTimeout(s, 400));
  }
}
function show(l) {
  const what = Object.entries(l.fields || {}).map(([k, v]) => `${k}=${v}`).join(", ");
  $("out").textContent += `#${l.seq} ${l.from} -> ${l.to ?? ""} ${l.kind} ${l.decision.toUpperCase()} ${what}${l.reason ? "\n    " + l.reason : ""}\n`;
}
</script>
```

Open it, send "Refund not received", and the page shows three lines: the ticket, the decision model's `PROPOSED` line (billing, 96% sure), and the `Route` the rules sent to the router with priority 2.

## 6. A public page, with your own sign-in

For the people your Brane serves, add `## MEMBERS` to the spec (the [Builder's Guide](Builders-Guide.md) has it in full). Then your page signs a person in with *your* provider, and passes the token:

```js
const desk = brane("your-desk");                          // no key on a public page
await desk.signIn({ token: await yourAuth.getToken() });  // Auth0, Clerk, Cognito, your own
const line = await desk.send("Ticket", { id: 7, subject, body });
// line.decision: accepted or refused, with line.reason
```

The Brane sets the sender from the token, as `customer:<their id>`. A member can send, recall and report as the membrane allows. Reading the journal and changing constants stay with your key.

## 7. In React, or anything else

The client is plain `fetch`, so it fits any framework. In React:

```jsx
function useReport(desk, name) {
  const [rows, setRows] = useState(null);
  useEffect(() => { desk.report(name).then(r => setRows(r.result)); }, [desk, name]);
  return rows;   // { fields: [...], rows: [[...]] }
}
```

A mobile app, a spreadsheet script, a Slack bot or a cron job is the same: one `POST`, one door.

## 8. Lines a UI doesn't cross

- **No decisions in the page.** If the UI is about to choose (approve, route, price), that choice belongs in a rule, where it has tests and lands in the journal.
- **No identity in fields.** Never send who someone is as a field. The session carries the sender; the membrane checks it.
- **One door.** If your page needs something the Brane can't answer, add a message kind or a report to the spec, never a new endpoint.
- **Your key stays home.** A page others can load uses members' tokens, never your Builder's key.
- **Show the reason.** Every refusal and hold says why, in words written for people.
