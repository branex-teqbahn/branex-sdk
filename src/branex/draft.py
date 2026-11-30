"""branex draft: a model writes a Brane from your idea, and branex check holds it to the spec.

The model may be any OpenAI-compatible chat endpoint: OpenRouter (the default), or one on your own
machine (Ollama, llama.cpp's server, LM Studio, vLLM). It sees AGENTS.md, one Library archetype as an
example, and your idea. Whatever it writes is checked here; its problems go back to it, line by line,
until the check says ok or the rounds run out. Nothing is deployed: you read the rules, and you decide.

  BRANEX_LLM_URL    https://openrouter.ai/api/v1 (or http://localhost:11434/v1 for Ollama, ...)
  BRANEX_LLM_KEY    your OpenRouter key (OPENROUTER_API_KEY works too); a local server may need none
  BRANEX_LLM_MODEL  the model, as the endpoint names it
"""
import json
import os
import re
import urllib.error
import urllib.request
from importlib import resources
from pathlib import Path

RULES = """Answer with files only. Begin each file with a line of its own:
=== <path>
then its full contents, with no code fences. The spec comes first, as `=== {slug}.brane`, then each rule
as `=== rules/<rule id>.json`. Write every file in full on every answer.

Keep to the grammar in AGENTS.md exactly, and keep these lines:
- The Actor is its state space. The Message is the boundary. Nothing reaches into the Brane but a message.
- brane_id is {slug}. Agents have a role: worker, assistant or supervisor.
- Use ## QUESTIONS for judgments a rule can't make (which team, which kind, does the note mention X).
  The decision model proposes <question> and <question>_p; a gate or figure decides. It names things well
  and judges severity poorly: keep safety in the rule.
- In options, a description follows `=` and never contains a comma: write `water or leaks or drains`.
- Every rule has tests covering a pass, a fail and a missing input (null). Gates answer PASS, FAIL or NOT_STATED.
- Senders in ## MEMBRANE are families with :* for people (customer:*), plain names for staff (owner).
- No identity in fields: no names, emails or passwords. Reports read kept tables named <agent>_<table>.
"""


def _endpoint():
    url = os.environ.get("BRANEX_LLM_URL", "https://openrouter.ai/api/v1").rstrip("/")
    key = os.environ.get("BRANEX_LLM_KEY") or os.environ.get("OPENROUTER_API_KEY") or ""
    model = os.environ.get("BRANEX_LLM_MODEL", "")
    return url, key, model


def _chat(url, key, model, messages):
    body = json.dumps({"model": model, "messages": messages, "temperature": 0.2}).encode()
    headers = {"content-type": "application/json", "X-OpenRouter-Title": "BraneX SDK", "HTTP-Referer": "https://github.com/branex-teqbahn/branex-sdk"}
    if key:
        headers["authorization"] = f"Bearer {key}"
    req = urllib.request.Request(f"{url}/chat/completions", data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            out = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        why = e.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"the model's endpoint said {e.code}: {why}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"the model's endpoint {url} is not reachable: {e.reason}")
    try:
        return out["choices"][0]["message"]["content"] or ""
    except (KeyError, IndexError, TypeError):
        raise RuntimeError(f"the model's answer had no message: {str(out)[:300]}")


def split_files(text: str) -> dict:
    files, cur, buf = {}, None, []
    for line in text.splitlines():
        m = re.match(r"^===\s+(\S+)\s*$", line.strip())
        if m:
            if cur:
                files[cur] = "\n".join(buf).strip() + "\n"
            cur, buf = m.group(1), []
        elif cur is not None and not line.strip().startswith("```"):
            buf.append(line)
    if cur:
        files[cur] = "\n".join(buf).strip() + "\n"
    return files


def _example(start: str) -> str:
    lib = resources.files("branex").joinpath("library", start)
    if not lib.is_dir():
        lib = resources.files("branex").joinpath("examples", start)
    if not lib.is_dir():
        raise RuntimeError(f"there is no archetype {start}. See them with: branex library")
    parts = []
    for f in sorted(lib.iterdir(), key=lambda f: (not f.name.endswith(".brane"), f.name)):
        if f.name.endswith(".brane"):
            parts.append(f"=== example.brane\n{f.read_text(encoding='utf-8')}")
    rules = lib.joinpath("rules")
    if rules.is_dir():
        for f in sorted(rules.iterdir(), key=lambda f: f.name):
            parts.append(f"=== rules/{f.name}\n{f.read_text(encoding='utf-8')}")
    return "\n".join(parts)


def draft(idea: str, slug: str, start: str, rounds: int) -> int:
    from .cli import load
    url, key, model = _endpoint()
    if not model:
        print("branex: say which model drafts, for example:")
        print("  BRANEX_LLM_MODEL=<a model from openrouter.ai/models>  with  BRANEX_LLM_KEY=<your OpenRouter key>")
        print("  BRANEX_LLM_URL=http://localhost:11434/v1 BRANEX_LLM_MODEL=<a model you pulled>   (Ollama on your machine)")
        return 2
    if "openrouter.ai" in url and not key:
        print("branex: OpenRouter needs your key in BRANEX_LLM_KEY (or OPENROUTER_API_KEY)")
        return 2
    folder = Path(slug)
    if folder.exists():
        print(f"branex: {folder}/ already exists; draft into a new name, or move it aside")
        return 2
    agents = resources.files("branex").joinpath("guides", "AGENTS.md").read_text(encoding="utf-8")
    messages = [
        {"role": "system", "content": "You write BraneX specs. Here is the whole grammar and its rules.\n\n" + agents},
        {"role": "user", "content": f"An example Brane, the Library's {start}, with its rules:\n\n{_example(start)}\n\n"
                                    f"Now write a new Brane for this idea:\n{idea}\n\n{RULES.format(slug=slug)}"},
    ]
    print(f"drafting {slug} with {model} at {url} (from {start}); your idea goes to that endpoint, and nothing else does")
    for n in range(1, rounds + 1):
        try:
            answer = _chat(url, key, model, messages)
        except RuntimeError as e:
            print(f"branex: {e}")
            return 1
        files = split_files(answer)
        spec_name = f"{slug}.brane"
        if spec_name not in files:
            problems = [f"there was no `=== {spec_name}` file in the answer"]
        else:
            folder.mkdir(exist_ok=True)
            for old in folder.rglob("*"):
                if old.is_file():
                    old.unlink()
            for path, text in files.items():
                rel = Path(path)
                if rel.is_absolute() or ".." in rel.parts or not (path == spec_name or (rel.parts[0] == "rules" and rel.suffix == ".json")):
                    continue
                (folder / rel).parent.mkdir(parents=True, exist_ok=True)
                (folder / rel).write_text(text, encoding="utf-8")
            _, found = load(folder / spec_name)
            problems = [str(p) for p in found]
        if not problems:
            print(f"round {n}: branex check says ok")
            print(f"\n{folder}/{slug}.brane is ready. Read it, and every rule's tests, before you deploy:")
            print(f"  branex check {folder}/{slug}.brane")
            print(f"  branex deploy {folder}/{slug}.brane")
            print("A model proposed this Brane. You decide whether it goes live.")
            return 0
        print(f"round {n}: {len(problems)} problem{'s' if len(problems) != 1 else ''}; asking the model to fix them")
        for p in problems[:8]:
            print(f"  {p}")
        messages += [{"role": "assistant", "content": answer},
                     {"role": "user", "content": "branex check found these problems. Fix each one, and answer with every file in full again:\n"
                                                 + "\n".join(problems)}]
    print(f"\nAfter {rounds} rounds the draft still has problems. It is in {folder}/: branex check names each one, by line.")
    return 1
