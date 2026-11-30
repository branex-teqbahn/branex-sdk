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
