// BraneX Insight: who, where, when and what. Renders an insight message's answer.
const INSIGHT_SECTIONS = [
  ["host", "The host", "Admin only: BraneX's own memory against the budget it plans for, and the early-access limits in force."],
  ["usage", "Each Brane, against its limits", "Memories and kept rows, against the early-access limits. Messages counts what changed the Brane's tables."],
  ["hints", "What to look at", "Refusal patterns in the journals, read as advice."],
  ["never_reached", "Never reached", "Kinds no message has carried, and agents no message has reached, in this window."],
  ["who_builders", "Who: Builders", "Each Builder's key, by its name."],
  ["who_branes", "Who: Branes", "Messages, refusals and signed-in members per Brane. Members are counted, never listed."],
  ["where_countries", "Where: countries", "From Cloudflare, for calls through the tunnel. LAN is a call from inside."],
  ["where_clients", "Where: clients", "The SDK, a page in a browser, curl, or other."],
  ["where_ips", "Where: addresses", "Admin only."],
  ["when_days", "When: by day", "UTC."],
  ["when_hours", "When: by hour of day", "UTC."],
  ["what_types", "What: message types", "Calls to the door, by type, with how long they took."],
  ["what_kinds", "What: kinds in the journals", "Accepted, refused and held, per Brane and kind."],
  ["deploys", "Deploys", "How often each Brane was deployed, and how often a deploy was refused."],
  ["time_to_alive", "Time to alive", "Minutes from the first deploy to the first accepted message. Empty: no message yet."],
  ["stumbles_door", "Stumbles at the door", "Refused calls, by problem. For deploys, each spec problem counts once."],
  ["stumbles_journal", "Stumbles in the journals", "Refused and held messages, by reason. Senders are shown by family."],
  ["slow", "Slow reports and recalls", "The slowest first."],
];
const INSIGHT_BARS = { when_days: "calls", when_hours: "calls", where_countries: "calls", where_clients: "calls", who_builders: "calls", what_types: "calls" };
function insightEsc(s) { return String(s ?? "").replace(/[&<>"]/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c])); }
function insightCell(v) { return Array.isArray(v) ? v.join(", ") : (v === null || v === undefined ? "" : v); }
function renderInsight(el, r) {
  if (!r || r.ok === false) {
    let why = (r && (r.problems || []).join("; ")) || "No answer";
    if (/needs a (developer|Builder's) key/.test(why)) why = "Enter your Builder's key above, then Refresh.";
    el.innerHTML = `<p class="ins-err">${insightEsc(why)}</p>`; return;
  }
  const ins = r.insight || {};
  let html = `<p class="ins-sub">Scope: <b>${insightEsc(r.scope)}</b> · last ${r.days} day${r.days === 1 ? "" : "s"}</p>`;
  for (const [key, title, note] of INSIGHT_SECTIONS) {
    const rows = ins[key];
    if (!Array.isArray(rows)) continue;
    html += `<section class="ins-sec"><h3>${insightEsc(title)}</h3><p class="ins-note">${insightEsc(note)}</p>`;
    if (!rows.length) { html += `<p class="ins-empty">Nothing yet.</p></section>`; continue; }
    if (key === "hints") {
      html += `<ul class="ins-hints">${rows.map(h => `<li><span class="ins-brane">${insightEsc(h.brane)}</span> ${insightEsc(h.hint)}</li>`).join("")}</ul></section>`;
      continue;
    }
    const cols = (ins.columns && ins.columns[key]) || Object.keys(rows[0]);
    if (key === "usage") {
      const meter = (n, lim) => lim === "none" ? `<span class="ins-num">${n} · no limit</span>` : `<span class="ins-num"><span class="ins-bar" style="width:${Math.round(80 * Math.min(1, n / Math.max(1, lim)))}px${n >= lim ? ";background:var(--refused)" : ""}"></span>${n} of ${lim}</span>`;
      html += `<div class="ins-wrap"><table><thead><tr><th>brane</th><th>builder</th><th>memories</th><th>kept rows</th><th>messages</th></tr></thead><tbody>${rows.map(r =>
        `<tr><td>${insightEsc(r.brane)}</td><td>${insightEsc(r.builder)}</td><td>${meter(r.memories, r.memories_limit)}</td><td>${meter(r.kept_rows, r.rows_limit)}</td><td>${insightEsc(r.messages)}</td></tr>`).join("")}</tbody></table></div></section>`;
      continue;
    }
    const bar = INSIGHT_BARS[key];
    const max = bar ? Math.max(1, ...rows.map(x => +x[bar] || 0)) : 0;
    html += `<div class="ins-wrap"><table><thead><tr>${cols.map(c => `<th>${insightEsc(c.replace(/_/g, " "))}</th>`).join("")}</tr></thead><tbody>`;
    for (const row of rows) {
      html += `<tr>${cols.map(c => {
        const v = insightEsc(insightCell(row[c]));
        return c === bar ? `<td class="ins-num"><span class="ins-bar" style="width:${Math.round(80 * (+row[c] || 0) / max)}px"></span>${v}</td>` : `<td>${v}</td>`;
      }).join("")}</tr>`;
    }
    html += `</tbody></table></div></section>`;
  }
  el.innerHTML = html;
}
