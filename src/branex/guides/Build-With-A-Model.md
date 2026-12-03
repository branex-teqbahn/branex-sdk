# Building with a model: OpenRouter, or your own machine

> **The Actor is its state space. The Message is the boundary.**
>
> **A model may propose. Only a rule decides.**

A Brane is a dome with one door, `POST /message`. A language model never gets inside it. It can help you write the spec, and it can sit at the edge of your app and propose messages. But everything it writes is held to the spec by `branex check`, and everything it sends waits at the membrane to be interpreted by your rules.

That's what makes models safe to build with here: they're fast and generous with ideas, and the Brane is strict.

## 1. Three places a model helps

| Where | What it does | Who decides |
| --- | --- | --- |
| **While you build** | Drafts a spec and its rules from your idea: `branex draft`, or a coding agent reading `AGENTS.md` | `branex check`, the rules' own tests, then you |
| **Inside the Brane** | BraneX's own decision model answers `## QUESTIONS` with a value and how sure it is. It's local, runs on BraneX's hardware, and keeps nothing | The gates and figures you wrote |
| **At the edge of your app** | Your model reads something messy (an email, a photo caption, a chat) and proposes a message | The membrane, then your rules |

You choose the model for the first and third. BraneX provides the second.

## 2. Point the SDK at a model

`branex draft` talks to any OpenAI-compatible chat endpoint. Three settings choose it:

| Setting | Means |
| --- | --- |
| `BRANEX_LLM_URL` | The endpoint. Default: `https://openrouter.ai/api/v1` |
| `BRANEX_LLM_KEY` | Your key for it. `OPENROUTER_API_KEY` works too. A model on your machine usually needs none |
| `BRANEX_LLM_MODEL` | The model, named as that endpoint names it |

### OpenRouter

[OpenRouter](https://openrouter.ai) puts hundreds of models behind one key and one endpoint. Make a key, choose a model from [openrouter.ai/models](https://openrouter.ai/models), and:

```bash
export BRANEX_LLM_KEY=<your OpenRouter key>
export BRANEX_LLM_MODEL=<a model's id from openrouter.ai/models>
```

Your idea, AGENTS.md and the example archetype go to OpenRouter and the model's provider. Your Builder's key and your Brane's data never do.

### A model on your own machine

Nothing leaves your machine. Any server that speaks the OpenAI chat API works. These are the usual addresses:

| Server | Start it | `BRANEX_LLM_URL` |
| --- | --- | --- |
| [Ollama](https://ollama.com) | `ollama pull <model>`, then it's running | `http://localhost:11434/v1` |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | `llama-server -m <model>.gguf --port 8080` | `http://localhost:8080/v1` |
| [LM Studio](https://lmstudio.ai) | Load a model, start its server | `http://localhost:1234/v1` |

```bash
export BRANEX_LLM_URL=http://localhost:11434/v1
export BRANEX_LLM_MODEL=<the model you pulled>
```

A bigger model writes a cleaner spec in fewer rounds, but `branex check` holds any model to the same standard.

## 3. `branex draft`: from an idea to a checked Brane

```bash
branex draft "Riverside Dog Walking" "Owners book walks for their dogs and say anything we should know. \
Sort each booking by how much care the dog needs, remember every dog's notes, and charge more for \
dogs that need two walkers." --from pet-clinic
```

What happens:

1. The model gets `AGENTS.md` (the whole grammar and the lines not to cross), the archetype you name as a worked example, and your idea.
2. It answers with files: `riverside-dog-walking.brane`, and `rules/*.json`, each with its own tests.
3. `branex check` reads them and runs every rule's tests on your machine. Each problem goes back to the model as `line N: reason`.
4. It repeats until the check says `ok`, or for three rounds (`--rounds` sets that).

A run looks like this (the problems will be your model's own):

```
drafting riverside-dog-walking with <model> at https://openrouter.ai/api/v1 (from pet-clinic); your idea goes to that endpoint, and nothing else does
round 1: 2 problems; asking the model to fix them
  line 31: question care: the option 'two walkers' follows one that says what it means, so it must too. ...
  line 77: rule walk-price: test 2 (walkers=null) gives 0, its test expects null
round 2: branex check says ok

riverside-dog-walking/riverside-dog-walking.brane is ready. Read it, and every rule's tests, before you deploy:
```

**`branex draft` never deploys.** A model proposed this Brane. Read the rules and their tests, because those are what will decide things for your users. Then deploy it yourself.

Pick the archetype nearest your idea with `branex library`. The model learns the shape from it: where the questions go, how gates hold what's uncertain, and how reports read the kept tables.

## 4. A coding agent in the same loop

Claude Code, Cursor, Codex, Aider and the rest can build a Brane without you in the loop. Point them at [`AGENTS.md`](AGENTS.md), and give them this loop:

| Step | Command | What comes back |
| --- | --- | --- |
| 1 | `branex library` | The archetypes; pick the nearest |
| 2 | `branex new "<Name>" --from <archetype>` | A working Brane, made yours |
| 3 | `branex check <folder>/<name>.brane` | Until ok: each problem is `line N: reason`, and failing rule tests are named |
| 4 | `branex deploy <folder>/<name>.brane` | Alive, with every rule's tests run again |
| 5 | `branex send <brane> <sender> <Kind> field=value ...` | The acceptance test, message by message |
| 6 | `branex journal <brane>` | Every proposal, decision and refusal, with its reason |

Everything the agent needs comes back as text with a reason. Nothing in the loop needs a browser or a person to read a screen.

## 5. A model at the edge of your app

Say customers email your help desk, and you want those emails to become tickets. Your model reads the email and proposes a `Ticket`. Give it a sender of its own, so the membrane knows exactly what it may do:

```
## MEMBRANE
customer:*   may send    Ticket
assistant:*  may send    Ticket
```

Then, on **your server** (never in a browser, where your keys would show):

```js
import { brane } from "./brane.js";                 // from the UI guide

const ask = async (email) => {
  const r = await fetch(`${process.env.BRANEX_LLM_URL}/chat/completions`, {
    method: "POST",
    headers: { "content-type": "application/json", authorization: `Bearer ${process.env.BRANEX_LLM_KEY}` },
    body: JSON.stringify({ model: process.env.BRANEX_LLM_MODEL, messages: [
      { role: "system", content: 'Turn the email into JSON: {"subject": "...", "body": "..."}. Nothing else.' },
      { role: "user", content: email } ] }) });
  return JSON.parse((await r.json()).choices[0].message.content);
};

const desk = brane("your-desk", { key: process.env.BRANEX_KEY });
await desk.signIn({ sender: "assistant:mail" });
const { subject, body } = await ask(incomingEmail);
const line = await desk.send("Ticket", { id: nextId(), subject, body });   // waits at the membrane
```

From there the Brane treats it like any ticket. The decision model proposes a team, `sure-enough` decides, and the journal records that `assistant:mail` sent it. If your model produces something the spec doesn't allow, the membrane refuses it and says why. Your model proposed a message. Your rules decided what it meant.

## 6. Lines a model doesn't cross

- **It never deploys.** A person, or a pipeline you wrote, reads the draft and runs `branex deploy`.
- **It never decides.** A choice that matters is a gate or a figure, with tests, in the spec.
- **It has its own sender.** A model in your app sends as `assistant:<name>`, and the membrane names exactly what it may send.
- **Keys stay on servers.** Your OpenRouter key and your BraneX key never go into a page others can load.
- **What leaves your machine is yours to choose.** With OpenRouter, your idea and the example go to the provider. With a local model, nothing leaves.
