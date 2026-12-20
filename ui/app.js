"use strict";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const safeUrl = (u) => (/^https?:\/\//i.test(u || "") ? u : null);
const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const postedAgo = (iso) => {
  if (!iso) return "";
  const midnight = new Date(); midnight.setHours(0, 0, 0, 0);
  const days = Math.round((midnight - new Date(iso + "T00:00:00")) / 864e5);
  return days <= 0 ? "Posted today" : days === 1 ? "Posted yesterday" : days < 14 ? `Posted ${days} days ago` :
    days < 60 ? `Posted ${Math.round(days / 7)} weeks ago` : `Posted ${Math.round(days / 30)} months ago`;
};
const fmtDate = (iso) => { if (!iso) return ""; const [y, m, d] = iso.split("-"); return `${+d} ${MON[+m - 1]}`; };

const S = { roles: [], data: {}, role: null, show: "todo", sort: "posted", q: "", hideCaution: false, cfg: null };

async function api(path, body) {
  const opt = body === undefined ? {} : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
  const r = await fetch(path, opt);
  const j = await r.json().catch(() => ({ error: `Server answered ${r.status}` }));
  if (!r.ok) throw new Error(j.error || `Server answered ${r.status}`);
  return j;
}

let toastTimer;
function toast(msg, bad = false) {
  const t = $("#toast");
  t.textContent = msg; t.className = "toast" + (bad ? " bad" : ""); t.hidden = false;
  clearTimeout(toastTimer); toastTimer = setTimeout(() => (t.hidden = true), bad ? 6000 : 3000);
}

/* ---------- views ---------- */
const SOURCES = ["refresh", "reports", "boards", "settings"];   // the four pages under the "Sources" tab
function showView(v) {
  document.body.dataset.view = v;
  $$(".view-tab").forEach((b) => b.classList.toggle("active", b.dataset.view === v || (b.dataset.group === "sources" && SOURCES.includes(v))));
  $$(".sub-tab").forEach((b) => b.classList.toggle("on", b.dataset.view === v));
  $$(".view").forEach((s) => (s.hidden = s.id !== `view-${v}`));
  if (v === "reports") loadReports();
  if (v === "boards") loadBoards();
  if (v === "settings") loadSettings();
  if (v === "refresh") pollRefresh();
  if (v === "setup") loadSetup();
}
$$(".view-tab, .sub-tab").forEach((b) => b.addEventListener("click", () => showView(b.dataset.view)));

/* ---------- listings ---------- */
const isTodo = (r) => !r.applied && !["Skipped", "Closed", "Rejected"].includes(r.status);

async function loadListings() {
  try {
    const j = await api("/api/listings");
    S.roles = j.roles; S.data = j.listings;
    if (!S.roles.includes(S.role)) S.role = S.roles[0];
    renderRoles(); renderLedger(); renderHeadline();
    for (const sel of [$("#ap-sheet"), $("#r-role")]) {   // rebuilt each time: the roles change on Setup
      if (!sel) continue;
      const keep = sel.value;
      sel.length = 1;
      S.roles.forEach((r) => sel.add(new Option(r, r)));
      sel.value = S.roles.includes(keep) ? keep : "";
    }
  } catch (e) {
    $("#headline").textContent = e.message;
    $("#ledger").innerHTML = `<p class="empty">${esc(e.message)}</p>`;
  }
}

function renderHeadline() {
  const all = Object.values(S.data).flat();
  const todo = all.filter(isTodo);
  const soon = todo.filter((r) => r.days_left !== null && r.days_left >= 0 && r.days_left <= 7).length;
  const applied = all.filter((r) => r.applied).length;
  $("#chip-todo b").textContent = todo.length;
  $("#chip-soon b").textContent = soon;
  $("#chip-done b").textContent = applied;
}

function renderRoles() {
  $("#roles").innerHTML = S.roles.map((role) => {
    const rows = S.data[role] || [];
    const todo = rows.filter(isTodo).length, applied = rows.filter((r) => r.applied).length;
    const soon = rows.filter((r) => isTodo(r) && r.days_left !== null && r.days_left >= 0 && r.days_left <= 7).length;
    const n = String(S.roles.indexOf(role) + 1).padStart(2, "0");
    return `<button class="role" role="tab" aria-selected="${role === S.role}" data-role="${esc(role)}">
      <span class="num">${n}</span>
      <h3>${esc(role).replace(" ", "<br>")}</h3>
      <span class="tags"><span class="tag">${todo} to apply</span><span class="tag">${applied} applied</span>${soon ? `<span class="tag hot">${soon} closing this week</span>` : ""}</span></button>`;
  }).join("");
  $$(".role").forEach((b) => b.addEventListener("click", () => { S.role = b.dataset.role; renderRoles(); renderLedger(); }));
  const n = S.roles.length;   // 2 or 3 tiles a row; four roles sit 2 by 2
  $("#roles").style.setProperty("--cols", n === 4 ? 2 : Math.min(Math.max(n, 2), 3));
}

function visibleRows() {
  let rows = (S.data[S.role] || []).slice();
  if (S.show === "todo") rows = rows.filter(isTodo);
  if (S.show === "applied") rows = rows.filter((r) => r.applied);
  if (S.show === "other") rows = rows.filter((r) => !r.applied && !isTodo(r));
  if (S.hideCaution) rows = rows.filter((r) => !r.caution);
  if (S.q) {
    const q = S.q.toLowerCase();
    rows = rows.filter((r) => [r.company, r.role, r.notes, r.location, r.source].join(" ").toLowerCase().includes(q));
  }
  const fitRank = { High: 0, Medium: 1, Low: 2 };
  const dl = (r) => (r.days_left === null || r.days_left < 0 ? 9999 : r.days_left);
  const cmp = {
    fit: (a, b) => (fitRank[a.fit] ?? 3) - (fitRank[b.fit] ?? 3) || dl(a) - dl(b),
    deadline: (a, b) => dl(a) - dl(b),
    stipend: (a, b) => (b.max || b.min || 0) - (a.max || a.min || 0),
    company: (a, b) => String(a.company).localeCompare(String(b.company)),
    posted: (a, b) => String(b.posted_on || "").localeCompare(String(a.posted_on || "")) || (fitRank[a.fit] ?? 3) - (fitRank[b.fit] ?? 3),
  }[S.sort];
  if (S.show === "applied") return rows.sort((a, b) => String(b.applied_on).localeCompare(String(a.applied_on)));
  return rows.sort(cmp);
}

function whenText(r) {
  if (r.days_left === null) return { t: "No deadline given", c: "" };
  if (r.days_left < 0) return { t: `Closed ${fmtDate(r.apply_by)}`, c: "" };
  if (r.days_left === 0) return { t: "Closes today", c: "today" };
  if (r.days_left === 1) return { t: "Closes tomorrow", c: "today" };
  if (r.days_left <= 5) return { t: `${r.days_left} days left`, c: "soon" };
  return { t: `Apply by ${fmtDate(r.apply_by)}`, c: "" };
}

function rowHtml(r) {
  const w = whenText(r);
  const live = isTodo(r);
  const edge = live && w.c ? w.c : "";
  let right;
  if (r.applied) right = `<span class="stamp" data-stamp>Applied ${esc(fmtDate(r.applied_on))}</span>`;
  else if (!live) right = `<span class="stamp skip">${esc(r.status || "Skipped")}</span>`;
  else right = `${safeUrl(r.link) ? `<a class="btn small quiet" href="${esc(r.link)}" target="_blank" rel="noopener" data-stop>Open posting</a>` : ""}
      <button class="btn small go" data-act="applied" data-stop>Applied</button>
      <button class="btn small quiet" data-act="skip" data-stop>Skip</button>`;
  return `<div class="row ${edge} ${live ? "" : "done"}" data-idx="${r.idx}" tabindex="0">
    <div><div class="co">${esc(r.company)}</div><div class="ti">${esc(r.role)}${r.location ? `, ${esc(r.location)}` : ""}</div>
      ${r.caution ? `<div class="flag">${/FEE/.test(r.caution) ? "Mentions a fee" : "Flagged company"}</div>` : ""}</div>
    <div class="money">${esc(r.stipend || "")}</div>
    <div class="when ${live ? w.c : ""}">${live ? w.t : esc(r.source || "")}${r.posted_on ? `<div class="age">${postedAgo(r.posted_on)}</div>` : ""}</div>
    <div class="fitcell">${r.fit ? `<span class="fit ${esc(r.fit)}">${esc(r.fit)}</span>` : ""}</div>
    <div class="acts">${right}</div></div>`;
}

function renderLedger() {
  const rows = visibleRows();
  const el = $("#ledger");
  if (!rows.length) {
    const msg = { todo: "Nothing left to apply to here. Run a refresh to look for new listings.", applied: "No applications on this sheet yet.",
      other: "No skipped or closed listings.", all: "This sheet is empty." }[S.show];
    el.innerHTML = `<p class="empty">${S.q ? "No listings match that search." : msg}</p>`;
    return;
  }
  el.innerHTML = rows.map(rowHtml).join("");
}

$("#ledger").addEventListener("click", (e) => {
  const row = e.target.closest(".row"); if (!row) return;
  const r = (S.data[S.role] || []).find((x) => x.idx === +row.dataset.idx); if (!r) return;
  const act = e.target.closest("[data-act]");
  if (act) return act.dataset.act === "applied" ? mark(r, "applied") : mark(r, "status", "Skipped");
  if (e.target.closest("[data-stop]")) return;
  openDrawer(r);
});
$("#ledger").addEventListener("keydown", (e) => {
  if (e.key === "Enter" && e.target.classList.contains("row")) e.target.click();
});
$("#q").addEventListener("input", (e) => { S.q = e.target.value.trim(); renderLedger(); });
$("#sort").addEventListener("change", (e) => { S.sort = e.target.value; renderLedger(); });
$("#hide-caution").addEventListener("change", (e) => { S.hideCaution = e.target.checked; renderLedger(); });
$$("#show button").forEach((b) => b.addEventListener("click", () => {
  S.show = b.dataset.v; $$("#show button").forEach((x) => x.classList.toggle("on", x === b)); renderLedger();
}));

async function mark(r, action, status, note) {
  try {
    const res = await api("/api/mark", { id: r.id, action, status, note });
    const label = action === "applied" ? "Marked as applied" : action === "unapply" ? "Moved back to To apply" : note !== undefined && !status ? "Note saved" : `Marked as ${status}`;
    toast(`${label}: ${res.company}`);
    await loadListings();
    if (action === "applied") {
      const el = $(`.row[data-idx="${r.idx}"] [data-stamp]`); if (el) el.classList.add("pop");
    }
    if (!$("#drawer").hidden) {
      const fresh = (S.data[S.role] || []).find((x) => x.id === r.id);
      fresh ? openDrawer(fresh) : closeDrawer();
      if (fresh && res.reaching) watchReach(fresh, "#d-recruiter");
    }
  } catch (e) { toast(e.message, true); }
}

/* ---------- drawer ---------- */
function openDrawer(r) {
  const STATUSES = ["To apply", "Applied", "Interview", "Offer", "Rejected", "Skipped", "Closed"];
  const fact = (k, v) => (v || v === 0 ? `<dt>${k}</dt><dd>${esc(v)}</dd>` : "");
  const w = whenText(r);
  $("#d-body").innerHTML = `
    <h2 id="d-title">${esc(r.company)}</h2>
    <p class="sub">${esc(r.role)}</p>
    ${r.applied ? `<p><span class="stamp">Applied ${esc(fmtDate(r.applied_on))}</span></p>` : ""}
    ${r.caution ? `<div class="warn">${esc(r.caution)}</div>` : ""}
    ${r.applied ? `<div class="recruiter" id="d-recruiter" aria-live="polite"></div>` : ""}
    <dl class="facts">
      ${fact("Stipend", r.stipend)}${fact("Location", r.location)}${fact("Duration", r.duration)}
      ${fact("Deadline", r.apply_by ? `${fmtDate(r.apply_by)} (${w.t.toLowerCase()})` : "")}
      ${fact("Applicants", r.applicants)}${fact("Posted", r.posted_on ? `${fmtDate(r.posted_on)} (${postedAgo(r.posted_on).toLowerCase().replace("posted ", "")})` : r.posted)}${fact("Added to sheet", r.found)}${fact("Found on", r.source)}${fact("Fit", r.fit)}
    </dl>
    ${r.why ? `<p class="why">${esc(r.why)}</p>` : ""}
    <div class="form-row">
      ${safeUrl(r.link) ? `<a class="btn primary" href="${esc(r.link)}" target="_blank" rel="noopener">Open posting</a>` : ""}
      <button class="btn" id="d-resume">Open ${esc(S.role)} resume</button>
    </div>
    <div class="form-row">
      ${r.applied ? `<button class="btn quiet" id="d-unapply">Undo applied</button>` : `<button class="btn go" id="d-applied">Mark as applied</button>`}
      <label class="sel">Status <select id="d-status">${STATUSES.map((s) => `<option ${s === r.status ? "selected" : ""}>${s}</option>`).join("")}</select></label>
    </div>
    <div class="form-grid"><label class="wide">Notes <textarea id="d-note" rows="4">${esc(r.notes || "")}</textarea></label></div>
    <button class="btn" id="d-save">Save note</button>`;
  $("#drawer").hidden = false; $("#scrim").hidden = false;
  $("#d-close").focus();
  $("#d-resume").onclick = () => openFile({ what: "resume", role: S.role });
  if ($("#d-applied")) $("#d-applied").onclick = () => mark(r, "applied");
  if ($("#d-unapply")) $("#d-unapply").onclick = () => mark(r, "unapply");
  $("#d-status").onchange = (e) => (e.target.value === "Applied" ? mark(r, "applied") : mark(r, "status", e.target.value));
  $("#d-save").onclick = () => mark(r, "note", undefined, $("#d-note").value);
  if (r.applied) renderRecruiter(r, "#d-recruiter");
}

/* ---------- recruiter email ---------- */
const REACH = { timer: null, until: 0 };
async function renderRecruiter(r, sel, check = false) {
  const el = $(sel); if (!el) return;
  const K = sel === "#ap-recruiter" ? `Recruiter email, ${esc(r.company)}` : "Recruiter email";
  let d;
  try { d = await api(`/api/reach${check ? "?check=1" : ""}`); } catch (e) { el.textContent = ""; return; }
  if (!$(sel)) return;                       // the drawer or card moved on meanwhile
  const e = d.store[r.id], running = d.running.includes(r.id);
  const src = e && safeUrl(e.source) ? ` <a href="${esc(e.source)}" target="_blank" rel="noopener">source</a>` : "";
  let html;
  if (running) html = `<span class="k">${K}</span> Looking at the posting and the company's website…`;
  else if (!e) html = `<span class="k">${K}</span> Not looked for yet. <button class="btn small" data-reach>Find recruiter email</button>`;
  else if (e.status === "drafted") html = `<span class="k">${K}</span> <b>${esc(e.email)}</b>${src}. ` +
    (e.where === "gmail" ? "Draft saved in Gmail Drafts. <button class=\"btn small\" data-send>Review and approve</button>" :
      `Draft saved as an email file (${esc(e.warn || "Gmail not set up")}). <button class="btn small" data-open-draft>Open draft</button>`) +
    `${e.warn && e.where === "gmail" ? ` <span class="small">(${esc(e.warn)})</span>` : ""} <button class="btn small quiet" data-sent>I sent it</button>`;
  else if (e.status === "sent") html = `<span class="k">${K}</span> Sent to <b>${esc(e.email)}</b>.`;
  else if (e.status === "approved") html = `<span class="k">${K}</span> <b>${esc(e.email)}</b>: approved, goes out at 9:00 AM.`;
  else if (e.status === "referral asked") html = `<span class="k">${K}</span> No recruiter address; asked <b>${esc(e.referrer)}</b> for a referral` +
    (safeUrl(e.referrer_url) ? ` (<a href="${esc(e.referrer_url)}" target="_blank" rel="noopener">LinkedIn</a>)` : "") + ".";
  else if (e.status === "found") html = `<span class="k">${K}</span> Found <b>${esc(e.email)}</b>${src}, not drafted (${esc(e.why)}).`;
  else html = `<span class="k">${K}</span> None (${esc(e.why)}).` +
    (e.why === "already emailed this company" ? "" : ` <button class="btn small quiet" data-reach>Try again</button>`);
  el.innerHTML = html;
  const b = $("[data-reach]", el);
  if (b) b.onclick = async () => {
    try { await api("/api/reach", { id: r.id }); watchReach(r, sel); } catch (x) { toast(x.message, true); }
  };
  if ($("[data-open-draft]", el)) $("[data-open-draft]", el).onclick = () => openFile({ what: "draft", name: r.id });
  if ($("[data-send]", el)) $("[data-send]", el).onclick = async () => {
    try {
      const v = await api(`/api/reach/preview?id=${encodeURIComponent(r.id)}`);
      const msg = `Approve this email? It goes out from your Gmail at 9:00 AM IST.\n\nTo: ${v.to}\nSubject: ${v.subject}\nAttached: ${v.attachments.join(", ") || "nothing"}\n\n${v.body}`;
      if (!confirm(msg)) return;
      await api("/api/reach/approve", { id: r.id, confirm: true });
      toast("Approved. It goes out at 9:00 AM"); renderRecruiter(r, sel);
    } catch (x) { toast(x.message, true); }
  };
  if ($("[data-sent]", el)) $("[data-sent]", el).onclick = async () => {
    try { await api("/api/reach/sent", { id: r.id }); renderRecruiter(r, sel); } catch (x) { toast(x.message, true); }
  };
  if (running && Date.now() < REACH.until) { clearTimeout(REACH.timer); REACH.timer = setTimeout(() => renderRecruiter(r, sel), 3000); }
}
function watchReach(r, sel) { REACH.until = Date.now() + 90000; renderRecruiter(r, sel); }
function closeDrawer() { $("#drawer").hidden = true; $("#scrim").hidden = true; }
$("#d-close").addEventListener("click", closeDrawer);
$("#scrim").addEventListener("click", closeDrawer);
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !$("#drawer").hidden) closeDrawer(); });

async function openFile(body) {
  try { const r = await api("/api/open", body); toast(`Opened ${r.opened}`); } catch (e) { toast(e.message, true); }
}
$$("[data-open]").forEach((b) => b.addEventListener("click", () => openFile({ what: b.dataset.open })));

/* ---------- add a listing you found yourself ---------- */
function openAddForm() {
  $("#d-body").innerHTML = `
    <h2 id="d-title">Add a listing</h2>
    <p class="sub">For a posting you found yourself, on LinkedIn or anywhere else. It goes into the sheet its role belongs to.</p>
    <div class="form-grid">
      <label class="wide">Link to the posting <input id="a-url" type="url" placeholder="https://www.linkedin.com/jobs/view/..."></label>
      <label>Company <input id="a-company"></label>
      <label>Role <input id="a-role" placeholder="e.g. Cyber Security Intern"></label>
      <label>Sheet <select id="a-sheet"><option value="">Decide from the role</option>${S.roles.map((r) => `<option>${esc(r)}</option>`).join("")}</select></label>
      <label>Location <input id="a-location" placeholder="Bengaluru / Remote"></label>
      <label>Stipend <input id="a-stipend" placeholder="₹ 20,000 /month"></label>
      <label>Apply by <input id="a-applyby" type="date"></label>
      <label>Posted on <input id="a-posted" type="date"></label>
      <label class="wide">Notes, skills mentioned <textarea id="a-note" rows="3"></textarea></label>
    </div>
    <p id="a-hint" class="muted small"></p>
    <button class="btn primary" id="a-save">Add to sheet</button>`;
  $("#drawer").hidden = false; $("#scrim").hidden = false;
  document.documentElement.style.setProperty("--role", "var(--ink)");
  $("#a-url").focus();
  $("#a-role").addEventListener("change", async () => {
    if ($("#a-sheet").value || !$("#a-role").value.trim()) return;
    try {
      const r = await api("/api/classify", { role: $("#a-role").value });
      $("#a-hint").textContent = r.sheet ? `This will go into ${r.sheet}.` : "Pick a sheet: the role doesn't say which one it fits.";
    } catch (e) { /* hint only */ }
  });
  $("#a-save").onclick = async () => {
    try {
      const r = await api("/api/add", { url: $("#a-url").value, company: $("#a-company").value, role: $("#a-role").value,
        sheet: $("#a-sheet").value, location: $("#a-location").value, stipend: $("#a-stipend").value,
        apply_by: $("#a-applyby").value, posted_on: $("#a-posted").value, note: $("#a-note").value });
      toast(`Added to ${r.sheet}: ${r.company}`);
      closeDrawer(); S.role = r.sheet; S.show = "todo";
      $$("#show button").forEach((x) => x.classList.toggle("on", x.dataset.v === "todo"));
      await loadListings(); showView("listings");
    } catch (e) { $("#a-hint").textContent = e.message; toast(e.message, true); }
  };
}
$("#add-open").addEventListener("click", openAddForm);

/* ---------- apply mode (manual) ---------- */
const AP = { queue: [], i: 0, answers: null };
async function loadAnswers() { if (!AP.answers) AP.answers = await api("/api/answers"); return AP.answers; }
function apQueue() {
  const sheet = $("#ap-sheet").value, order = $("#ap-order").value, flagged = $("#ap-flagged").checked;
  let rows = Object.values(S.data).flat().filter((r) => r.todo && (!sheet || r.sheet === sheet));
  if (!flagged) rows = rows.filter((r) => !(r.caution && /Mass-posted/.test(r.caution)));
  const fitRank = { High: 0, Medium: 1, Low: 2 };
  const dl = (r) => (r.days_left === null || r.days_left < 0 ? 9999 : r.days_left);
  const cmp = { deadline: (a, b) => dl(a) - dl(b) || (fitRank[a.fit] ?? 3) - (fitRank[b.fit] ?? 3),
    posted: (a, b) => String(b.posted_on || "").localeCompare(String(a.posted_on || "")),
    fit: (a, b) => (fitRank[a.fit] ?? 3) - (fitRank[b.fit] ?? 3) || dl(a) - dl(b) }[order];
  return rows.sort(cmp);
}
async function apStart() {
  await loadListings();
  AP.queue = apQueue(); AP.i = 0;
  await loadAnswers();
  apShow();
}
function apShow() {
  const el = $("#ap-card");
  if (!AP.queue.length) { el.innerHTML = `<p class="empty">Nothing to apply to with these filters.</p>`; return; }
  if (AP.i >= AP.queue.length) {
    el.innerHTML = `<p class="empty">That's the whole list (${AP.queue.length}). Start again to pick up anything you left for later.</p>`; return;
  }
  const r = AP.queue[AP.i], w = whenText(r), a = AP.answers;
  document.documentElement.style.setProperty("--role", "var(--accent)");
  el.innerHTML = `<div class="ap-grid">
    <div class="ap-main">
      ${AP.last ? `<div class="recruiter" id="ap-recruiter" aria-live="polite"></div>` : ""}
      <div class="ap-progress">${AP.i + 1} of ${AP.queue.length}, ${esc(r.sheet)}</div>
      <h2>${esc(r.company)}</h2>
      <p class="sub">${esc(r.role)}${r.location ? `, ${esc(r.location)}` : ""}</p>
      ${r.caution ? `<div class="warn">${esc(r.caution)}</div>` : ""}
      <dl class="facts">
        <dt>Stipend</dt><dd>${esc(r.stipend || "Not stated")}</dd>
        <dt>Deadline</dt><dd class="${w.c}">${esc(w.t)}</dd>
        ${r.posted_on ? `<dt>Posted</dt><dd>${esc(postedAgo(r.posted_on))}</dd>` : ""}
        <dt>Fit</dt><dd>${esc(r.fit || "-")}${r.why ? `: ${esc(r.why)}` : ""}</dd>
        <dt>Found on</dt><dd>${esc(r.source || "")}</dd>
      </dl>
      <div class="form-row">
        ${safeUrl(r.link) ? `<a class="btn primary" href="${esc(r.link)}" target="_blank" rel="noopener">Open posting</a>` : ""}
        <button class="btn" id="ap-resume">Open ${esc(r.sheet)} resume</button>
        <button class="btn" id="ap-brief">Show key points</button>
      </div>
      <div id="ap-brief-out" class="brief"></div>
      <div class="form-grid"><label class="wide">Notes (saved with the listing) <textarea id="ap-note" rows="2" placeholder="e.g. applied with cover note, asked about CTC"></textarea></label></div>
      <div class="ap-actions">
        <button class="btn go" id="ap-applied">I applied</button>
        <button class="btn" id="ap-skip">Skip it</button>
        <button class="btn quiet" id="ap-later">Later</button>
        ${AP.i > 0 ? `<button class="btn quiet" id="ap-back">Back</button>` : ""}
      </div>
    </div>
    <div class="ap-side">
      <div class="panel"><h3>Before you send</h3>
        ${a.checklist.map((c, i) => `<label class="chk"><input type="checkbox" id="ck${i}"> <span>${esc(c)}</span></label>`).join("")}
      </div>
      <div class="panel"><h3>Your saved answers</h3>
        ${a.answers.map((x, i) => `<div class="ans"><span class="k">${esc(x.label)}</span><span class="v">${esc(x.answer)}</span>
          <button class="btn small quiet" data-copy="${i}">Copy</button></div>`).join("")}
      </div>
      <div class="panel"><h3>Decide yourself, every time</h3><ul class="small">${a.always_ask.map((x) => `<li>${esc(x)}</li>`).join("")}</ul></div>
    </div></div>`;
  if (AP.last) renderRecruiter(AP.last, "#ap-recruiter");
  $("#ap-resume").onclick = () => openFile({ what: "resume", role: r.sheet });
  $("#ap-brief").onclick = () => apBrief(r);
  $$("[data-copy]").forEach((b) => b.addEventListener("click", async () => {
    const txt = a.answers[+b.dataset.copy].answer;
    try { await navigator.clipboard.writeText(txt); b.textContent = "Copied"; setTimeout(() => (b.textContent = "Copy"), 1200); }
    catch { toast("Couldn't copy. Select the text and press Ctrl+C.", true); }
  }));
  const done = async (action, status) => {
    try {
      const note = $("#ap-note").value.trim();
      const res = await api("/api/mark", { id: r.id, action, status, note: note || undefined });
      toast(action === "applied" ? `Marked as applied: ${r.company}` : `Skipped: ${r.company}`);
      if (action === "applied") { AP.last = { ...r, applied: true }; REACH.until = Date.now() + 90000; }
      AP.i++; apShow(); loadListings();
    } catch (e) { toast(e.message, true); }
  };
  $("#ap-applied").onclick = () => done("applied");
  $("#ap-skip").onclick = () => { if (!$("#ap-note").value.trim()) { toast("Add a short reason in Notes first, so you remember why.", true); $("#ap-note").focus(); return; } done("status", "Skipped"); };
  $("#ap-later").onclick = () => { AP.i++; apShow(); };
  if ($("#ap-back")) $("#ap-back").onclick = () => { AP.i--; apShow(); };
  window.scrollTo({ top: 0, behavior: "smooth" });
}
async function apBrief(r) {
  const out = $("#ap-brief-out"), btn = $("#ap-brief");
  btn.disabled = true; btn.textContent = "Reading the posting…";
  try {
    const b = await api(`/api/brief?id=${encodeURIComponent(r.id)}`);
    const list = (xs) => `<ul>${xs.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`;
    if (b.note) out.innerHTML = `<p class="muted">${esc(b.note)}</p>`;
    else if (b.open === false) out.innerHTML = `<div class="warn">Closed: ${esc(b.why || "")} Skip it.</div>`;
    else out.innerHTML = [
      b.fee ? `<div class="warn">The posting mentions a fee. Don't pay anything; skip it.</div>` : "",
      b.pro_only ? `<div class="warn">Only Internshala PRO members can apply. Skip it.</div>` : "",
      b.start_window || b.duration ? `<h4>When</h4><p>${b.start_window ? `Start between ${esc(b.start_window)}. ` : ""}${b.duration ? `Duration ${esc(b.duration)}.` : ""}${b.openings ? ` ${esc(b.openings)} opening(s).` : ""}${b.applicants ? ` ${esc(b.applicants)} applicants.` : ""}</p>` : "",
      b.skills_asked && b.skills_asked.length ? `<h4>Skills asked</h4><p>${b.skills_you_have.map((x) => `<span class="pill have">${esc(x)}</span>`).join("")}${b.skills_missing.map((x) => `<span class="pill miss">${esc(x)}</span>`).join("")}</p>` : "",
      b.work && b.work.length ? `<h4>The work</h4>${list(b.work)}` : "",
      b.requirements && b.requirements.length ? `<h4>They also want</h4>${list(b.requirements)}` : "",
      b.required_questions && b.required_questions.length ? `<h4>The form asks</h4>${list(b.required_questions)}` : (b.questions ? `<p class="muted">The form has extra questions.</p>` : ""),
    ].join("");
  } catch (e) { out.innerHTML = `<p class="muted">${esc(e.message)}</p>`; }
  btn.disabled = false; btn.textContent = "Show key points";
}
$("#ap-start").addEventListener("click", apStart);

/* ---------- refresh ---------- */
let pollTimer = null, wasRunning = false;
async function pollRefresh() {
  clearTimeout(pollTimer);
  try {
    const s = await api("/api/refresh");
    const log = $("#r-log");
    if (s.log.length) {
      const atBottom = log.scrollTop + log.clientHeight >= log.scrollHeight - 30;
      log.textContent = s.log.join("\n");
      if (atBottom) log.scrollTop = log.scrollHeight;
    }
    $("#r-start").disabled = s.running; $("#r-stop").disabled = !s.running;
    $("#quick-refresh").disabled = s.running;
    $("#quick-refresh").textContent = s.running ? "Refresh running…" : "Find new listings";
    $("#r-state").textContent = s.running ? `Running since ${s.started.slice(11, 16)}` :
      s.ended ? `Finished at ${s.ended.slice(11, 16)}${s.code ? ` with errors (code ${s.code})` : ""}` : "";
    if (wasRunning && !s.running) {
      toast(s.code ? "Refresh stopped before finishing. Check the output." : "Refresh finished. Sheet and report updated.", !!s.code);
      loadListings();
    }
    wasRunning = s.running;
    pollTimer = setTimeout(pollRefresh, s.running ? 1500 : 15000);
  } catch (e) { $("#r-state").textContent = e.message; }
}
async function startRefresh(body) {
  try {
    await api("/api/refresh", body);
    $("#r-log").textContent = "Starting…";
    wasRunning = true; pollRefresh();
  } catch (e) { toast(e.message, true); }
}
$("#r-start").addEventListener("click", () => startRefresh({ role: $("#r-role").value, dry_run: $("#r-dry").checked, no_recheck: $("#r-norecheck").checked }));
$("#r-stop").addEventListener("click", async () => { await api("/api/refresh/stop", {}); toast("Stopping the refresh"); pollRefresh(); });
$("#quick-refresh").addEventListener("click", () => { showView("refresh"); startRefresh({}); });
$("#hero-apply").addEventListener("click", () => { showView("apply"); apStart(); });

/* ---------- reports ---------- */
function md(text) {
  const inline = (s) => esc(s)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(https?:\/\/[^\s<]+)/g, '<a href="$1" target="_blank" rel="noopener">open</a>');
  let html = "", inList = false;
  for (const line of text.split("\n")) {
    const li = line.match(/^\s*-\s+(.*)/);
    if (li) { if (!inList) { html += "<ul>"; inList = true; } html += `<li>${inline(li[1])}</li>`; continue; }
    if (inList) { html += "</ul>"; inList = false; }
    const h = line.match(/^(#{1,3})\s+(.*)/);
    if (h) html += `<h${h[1].length}>${inline(h[2])}</h${h[1].length}>`;
    else if (line.trim()) html += `<p>${inline(line)}</p>`;
  }
  return html + (inList ? "</ul>" : "");
}
async function loadReports() {
  try {
    const { reports } = await api("/api/reports");
    const ul = $("#report-list");
    if (!reports.length) { ul.innerHTML = ""; $("#report").innerHTML = `<p class="muted">No reports yet. Each refresh writes one.</p>`; return; }
    const label = (n) => {
      const extra = n.slice(11).replace(/-/g, " ").replace("preview", "(preview)").trim();
      return `${fmtDate(n.slice(0, 10))} ${n.slice(0, 4)}${extra ? `<br><span class="small">${esc(extra.replace(/^\w/, (c) => c.toUpperCase()))}</span>` : ""}`;
    };
    ul.innerHTML = reports.map((n) => `<li><button data-name="${esc(n)}">${label(n)}</button></li>`).join("");
    $$("button", ul).forEach((b) => b.addEventListener("click", () => showReport(b.dataset.name)));
    showReport(reports[0]);
  } catch (e) { toast(e.message, true); }
}
async function showReport(name) {
  $$("#report-list button").forEach((b) => b.classList.toggle("on", b.dataset.name === name));
  try {
    const r = await api(`/api/report?name=${encodeURIComponent(name)}`);
    $("#report").innerHTML = md(r.text) + `<p><button class="btn small" id="rep-open">Open file</button></p>`;
    $("#rep-open").onclick = () => openFile({ what: "report", name });
  } catch (e) { $("#report").innerHTML = `<p class="muted">${esc(e.message)}</p>`; }
}

/* ---------- company boards ---------- */
async function loadBoards() {
  S.cfg = await api("/api/config");
  const boards = S.cfg.company_boards || [];
  $("#boards").innerHTML = boards.length ? `<table class="plain"><thead><tr><th>Company</th><th>Hiring system</th><th>Sheets and title patterns</th><th></th></tr></thead><tbody>
    ${boards.map((b) => `<tr><td><strong>${esc(b.company)}</strong></td><td>${esc(b.ats)}<br><code>${esc(b.board)}</code></td>
      <td>${Object.entries(b.roles).map(([k, v]) => `${esc(k)}: <code>${esc(v)}</code>`).join("<br>")}</td>
      <td><button class="btn small quiet" data-rm="${esc(b.company)}">Stop watching</button></td></tr>`).join("")}</tbody></table>`
    : `<p class="muted">No companies yet. Add one below.</p>`;
  $$("[data-rm]").forEach((b) => b.addEventListener("click", async () => {
    try { await api("/api/config/board", { company: b.dataset.rm, remove: true }); toast(`Stopped watching ${b.dataset.rm}`); loadBoards(); }
    catch (e) { toast(e.message, true); }
  }));
  const pat = $("#b-patterns");
  if (!pat.children.length) {
    const defaults = { "Software Developer": "software|developer|engineer|sde", "Data Analyst": "data|analyst|analytics", "Cybersecurity": "secur|cyber|threat|soc" };
    pat.innerHTML = Object.keys(S.cfg.roles).map((r) => `<label>${esc(r)} <input data-pat="${esc(r)}" value="${esc(defaults[r] || S.cfg.roles[r].title_rule || "")}"></label>`).join("");
  }
}
function boardForm() {
  const roles = {};
  $$("[data-pat]").forEach((i) => { if (i.value.trim()) roles[i.dataset.pat] = i.value.trim(); });
  return { company: $("#b-company").value.trim(), ats: $("#b-ats").value, board: $("#b-board").value.trim(), roles };
}
$("#b-detect").addEventListener("click", async (e) => {
  const url = $("#b-url").value.trim(); if (!url) return toast("Paste a careers page link first.", true);
  e.target.disabled = true; e.target.textContent = "Detecting…";
  try {
    const r = await api("/api/ats/detect", { url });
    if (!r.ats) { $("#b-result").innerHTML = `<p class="warn">No Greenhouse, Lever, Ashby or Workday board found on that page. Try a link to one of its job postings.</p>`; }
    else {
      $("#b-ats").value = r.ats; $("#b-board").value = r.board;
      if (!$("#b-company").value) $("#b-company").value = r.board.split("|")[0].split(".")[0].replace(/^\w/, (c) => c.toUpperCase());
      $("#b-result").innerHTML = `<p>Found a <strong>${esc(r.ats)}</strong> board: <code>${esc(r.board)}</code>. Test it, then start watching.</p>`;
    }
  } catch (err) { toast(err.message, true); }
  e.target.disabled = false; e.target.textContent = "Detect";
});
$("#b-test").addEventListener("click", async (e) => {
  const f = boardForm(); if (!f.board) return toast("Fill in the board id first, or use Detect.", true);
  e.target.disabled = true; e.target.textContent = "Testing…";
  try {
    const r = await api("/api/ats/test", { ats: f.ats, board: f.board });
    $("#b-result").innerHTML = `<p>${r.total} jobs on the board, <strong>${r.internships.length}</strong> internships in India or remote.</p>` +
      (r.internships.length ? `<table class="plain"><tbody>${r.internships.map((j) => `<tr><td>${esc(j.title)}</td><td>${esc(j.location)}</td>
        <td>${safeUrl(j.url) ? `<a href="${esc(j.url)}" target="_blank" rel="noopener">Open</a>` : ""}</td></tr>`).join("")}</tbody></table>` : "");
  } catch (err) { $("#b-result").innerHTML = `<p class="warn">${esc(err.message)}</p>`; }
  e.target.disabled = false; e.target.textContent = "Test this board";
});
$("#b-add").addEventListener("click", async () => {
  const f = boardForm();
  if (!f.company || !f.board) return toast("Company name and board id are both needed.", true);
  try { await api("/api/config/board", f); toast(`Now watching ${f.company}`); $("#b-result").innerHTML = ""; loadBoards(); }
  catch (e) { toast(e.message, true); }
});

/* ---------- settings ---------- */
const TASK_RESULT = { 0: "finished fine", 267011: "hasn't run yet", 267009: "running now", 3221225786: "was interrupted", 2147946720: "didn't start (network unavailable)" };
async function loadSettings() {
  try {
    S.cfg = await api("/api/config");
    $("#s-min").value = S.cfg.min_stipend_per_month;
    $("#s-remove").checked = !!S.cfg.remove_closed_unapplied;
    $("#s-caution").value = (S.cfg.caution_companies || []).join("\n");
    $("#files").innerHTML = `<button class="btn" data-o="sheet">Open Internships.xlsx</button>` +
      Object.keys(S.cfg.resumes).map((r) => `<button class="btn" data-o="resume" data-r="${esc(r)}">${esc(r)} resume</button>`).join("") +
      `<button class="btn quiet" data-o="folder">Open automation folder</button>`;
    $$("[data-o]").forEach((b) => b.addEventListener("click", () => openFile({ what: b.dataset.o, role: b.dataset.r })));
    renderSched(await api("/api/schedule"));
    const li = await api("/api/linkedin");
    $("#li-status").innerHTML = li.configured
      ? `<p>Connected. Each refresh reads LinkedIn's job alert emails from the last 3 days in your Gmail (read-only) and adds the internships.</p>`
      : `<p class="muted">Not set up. LinkedIn blocks automated tools from its job pages, so postings come in through LinkedIn's own job alert emails instead:</p>
         <ol class="small">
           <li>On LinkedIn, search each role (e.g. "cybersecurity intern", location Bengaluru, then again with Remote) and turn on <strong>Set alert</strong>, daily.</li>
           <li>Turn on 2-Step Verification in your Google account, then create an app password at <a href="https://myaccount.google.com/apppasswords" target="_blank" rel="noopener">myaccount.google.com/apppasswords</a>.</li>
           <li>In the automation folder, copy <code>secrets.example.env</code> to <code>secrets.env</code> and put your Gmail address and that app password in it.</li>
         </ol>
         <p class="muted small">For a posting you spot yourself, use <strong>Add a listing</strong> at the top.</p>`;
  } catch (e) { toast(e.message, true); }
}
const oftenSelect = (h) => `<select id="t-every">${[[3, "Every 3 hours"], [6, "Every 6 hours"], [12, "Every 12 hours"], [24, "Once a day"]]
  .map(([v, l]) => `<option value="${v}" ${v === h ? "selected" : ""}>${l}</option>`).join("")}</select>`;
function renderSched(s) {
  const el = $("#sched");
  if (!s.installed) {
    el.innerHTML = `<p class="muted">The automatic refresh isn't set up on this computer.</p>
      <div class="form-row"><label class="sel">How often ${oftenSelect(3)}</label><label class="sel">Starting at <input type="time" id="t-time" value="09:00"></label>
      <button class="btn primary" id="t-install">Set up automatic refresh</button></div>`;
  } else {
    const last = s.last && !s.last.startsWith("1999") ? `${fmtDate(s.last.slice(0, 10))} at ${s.last.slice(11, 16)}, ${TASK_RESULT[s.result] || `ended with code ${s.result}`}` : "not yet";
    const often = s.every_hours < 24 ? `Every ${s.every_hours} hours from ${esc(s.time)}` : `Every day at ${esc(s.time)}`;
    el.innerHTML = `<dl class="facts"><dt>Runs</dt><dd>${often}${s.state === "Running" ? " (running now)" : ""}</dd>
      <dt>Next run</dt><dd>${s.next && !s.next.startsWith("1999") ? `${esc(fmtDate(s.next.slice(0, 10)))} at ${esc(s.next.slice(11, 16))}` : "Not scheduled"}</dd><dt>Last run</dt><dd>${esc(last)}</dd></dl>
      <p class="muted small">Each run looks for new listings. Old listings are re-checked for closing only on the first run of the day.</p>
      <div class="form-row"><label class="sel">How often ${oftenSelect(s.every_hours)}</label>
      <label class="sel">Starting at <input type="time" id="t-time" value="${esc(s.time)}"></label>
      <button class="btn" id="t-install">Save schedule</button><button class="btn" id="t-run">Run it now</button>
      <button class="btn quiet" id="t-remove">Turn off automatic refresh</button></div>
      ${s.log && s.log.length ? `<pre class="log">${esc(s.log.join("\n"))}</pre>` : ""}`;
  }
  const act = async (action, extra = {}) => {
    try { renderSched(await api("/api/schedule", { action, ...extra })); toast({ install: "Schedule saved", run: "Refresh started in the background", remove: "Automatic refresh turned off" }[action]); }
    catch (e) { toast(e.message, true); }
  };
  $("#t-install").onclick = () => act("install", { time: $("#t-time").value, every_hours: +$("#t-every").value });
  if ($("#t-run")) $("#t-run").onclick = () => act("run");
  if ($("#t-remove")) $("#t-remove").onclick = () => { if (confirm("Turn off the automatic refresh? You can set it up again here any time.")) act("remove"); };
}
$("#s-save").addEventListener("click", async () => {
  try {
    await api("/api/config/settings", { min_stipend_per_month: +$("#s-min").value, remove_closed_unapplied: $("#s-remove").checked,
      caution_companies: $("#s-caution").value.split(/[\n,]/) });
    toast("Settings saved. The next refresh uses them.");
  } catch (e) { toast(e.message, true); }
});

loadListings();
pollRefresh();
