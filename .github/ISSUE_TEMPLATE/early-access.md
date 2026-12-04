---
name: Early access
about: Ask for a Builder's key to be added, so you can deploy Branes
title: "Early access"
labels: early-access
---

The line below is your key's fingerprint, a one-way hash. It can check your key, but never become it, and it is needed only until your key is added: then BraneX takes it out of this issue. Never paste the key itself, the file `~/.branex/key`. If you ever do, run `branex key new --force`, post the new line, and say so: the old key stops working once its fingerprint is removed.

**My key's line** (from `branex key new --name <you>` or `branex key show`):

```
<name> <fingerprint>
```

**What I want to build** (one or two sentences):

**Where I'm building from** (country, optional):

---

What happens next: within a minute your key is added, named by your GitHub account, its line is taken out of this issue, and the issue says so and closes. Then `branex deploy` works for you, three Branes at a time. If anything needs a person, a Wright replies here.
