/* Setup tab: where to look, minimum stipend and the roles (each role = one sheet + its own searches).
   Opens by itself the first time, while config.json is still the example's copy. Uses $, $$, esc, api, toast,
   showView and loadListings from app.js. */
"use strict";
const SU = { view: null, dirty: false, uid: 0 };

const chipHtml = (v) => `<span class="chipv" data-v="${esc(v)}">${esc(v)}<button type="button" aria-label="Remove ${esc(v)}">×</button></span>`;
const chipVals = (box) => $$(".chipv", box).map((c) => c.dataset.v);

function addChips(box, text) {
  const have = new Set(chipVals(box).map((v) => v.toLowerCase()));
  text.split(",").map((s) => s.trim().replace(/\s+/g, " ")).filter(Boolean).forEach((v) => {
    if (have.has(v.toLowerCase())) return;
    have.add(v.toLowerCase());
    $("input", box).insertAdjacentHTML("beforebegin", chipHtml(v));
  });
}
function flushChips() {
  $$("#view-setup .chipin input").forEach((i) => { if (i.value.trim()) { addChips(i.parentNode, i.value); i.value = ""; } });
}

function chipField(field, label, values, hint, extra = "") {
  const id = `su-f${++SU.uid}`;
  return `<div class="field wide"><span class="lbl" id="${id}">${label}</span>
    <div class="chipin" data-field="${field}">${values.map(chipHtml).join("")}<input aria-labelledby="${id}" ${extra}
      placeholder="Type and press Enter"></div>
    <span class="hint">${hint}</span></div>`;
}

function roleCard(r, saved) {
  const name = saved
    ? `<h4>${esc(r.name)}</h4>`
    : `<label class="su-name">Role name <input class="su-name-in" maxlength="31" value="${esc(r.name || "")}" placeholder="For example: Product design"></label>`;
  const extra = r.extra && r.extra.length
    ? `<p class="hint">Also keeps ${r.extra.length} custom Internshala ${r.extra.length === 1 ? "search" : "searches"} from config.json.</p>` : "";
  return `<article class="su-role"${saved ? ` data-name="${esc(r.name)}"` : ""} data-extra="${esc(JSON.stringify(r.extra || []))}">
    <header>${name}<button type="button" class="btn quiet small su-remove">Remove</button></header>
    <div class="form-grid">
      ${chipField("categories", "Internshala categories", r.categories || [],
        "The part of an Internshala search address before <code>-internship</code>, like <code>digital-marketing</code>.", 'list="su-cats"')}
      ${chipField("title_words", "Title words", r.title_words || [], "A listing is kept when its title contains one of these.")}
      ${chipField("skills", "Your skills", r.skills || [], "Matched against each posting to rate how well it fits.")}
      <div class="field"><span class="lbl">Resume</span>
        <div class="su-resume"><span class="su-file">${r.has_resume ? esc(r.resume) : "No resume yet"}</span>
          <label class="btn small">Upload PDF<input type="file" accept="application/pdf" class="vh"></label></div></div>
    </div>${extra}
  </article>`;
}

function renderPresets() {
  const have = new Set(roleNames().map((n) => n.toLowerCase()));
  $("#su-preset").innerHTML = `<option value="">Pick a field</option>` +
    SU.view.presets.filter((p) => !have.has(p.name.toLowerCase())).map((p) => `<option>${esc(p.name)}</option>`).join("") +
    `<option value="__own">Something else (name it yourself)</option>`;
}

function renderSetup(v) {
  SU.view = v; SU.dirty = false;
  $("#su-intro").hidden = !v.first_run;
  $$(".chipv", $("#su-cities")).forEach((c) => c.remove());
  addChips($("#su-cities"), v.cities.join(","));
  $("#su-remote").checked = v.remote;
  $("#su-min").value = v.min_stipend;
  $("#su-recruiter").checked = v.recruiter_auto !== false;
  $("#su-roles").innerHTML = v.roles.map((r) => roleCard(r, true)).join("");
  $("#su-cats").innerHTML = [...new Set(v.presets.flatMap((p) => p.categories))].sort().map((c) => `<option value="${esc(c)}">`).join("");
  renderPresets();
}

async function loadSetup() {
  if (SU.dirty) return;   // keep unsaved edits when coming back to the tab
  try { renderSetup(await api("/api/setup")); } catch (e) { toast(e.message, true); }
}

const roleName = (card) => card.dataset.name || ($(".su-name-in", card)?.value || "").trim();
const roleNames = () => $$(".su-role").map(roleName).filter(Boolean);

function collect() {
  return {
    cities: chipVals($("#su-cities")), remote: $("#su-remote").checked, min_stipend: +$("#su-min").value || 0,
    recruiter_auto: $("#su-recruiter").checked,
    roles: $$(".su-role").map((card) => ({
      name: roleName(card), extra: JSON.parse(card.dataset.extra || "[]"),
      categories: chipVals($('[data-field="categories"]', card)),
      title_words: chipVals($('[data-field="title_words"]', card)),
      skills: chipVals($('[data-field="skills"]', card)),
    })),
  };
}

async function uploadResume(input) {
  const card = input.closest(".su-role"), name = roleName(card), file = input.files[0];
  input.value = "";
  if (!file) return;
  if (!name) return toast("Name the role before adding its resume.", true);
  if (file.size > 5e6) return toast("Resumes should be a PDF under 5 MB.", true);
  try {
    const r = await fetch(`/api/setup/resume?role=${encodeURIComponent(name)}`, { method: "POST", headers: { "Content-Type": "application/pdf" }, body: file });
    const j = await r.json().catch(() => ({ error: `Server answered ${r.status}` }));
    if (!r.ok) throw new Error(j.error);
    $(".su-file", card).textContent = j.resume;
    toast(`Resume saved for ${name}`);
  } catch (e) { toast(e.message, true); }
}

/* ---------- events ---------- */
const setupEl = $("#view-setup");
setupEl.addEventListener("input", () => (SU.dirty = true));
setupEl.addEventListener("keydown", (e) => {
  const inp = e.target;
  if (!inp.matches(".chipin input")) return;
  if (e.key === "Enter" || e.key === ",") {
    e.preventDefault();
    addChips(inp.parentNode, inp.value); inp.value = ""; SU.dirty = true;
  } else if (e.key === "Backspace" && !inp.value) {
    const last = $$(".chipv", inp.parentNode).pop();
    if (last) { last.remove(); SU.dirty = true; }
  }
});
setupEl.addEventListener("focusout", (e) => {
  if (e.target.matches(".chipin input") && e.target.value.trim()) { addChips(e.target.parentNode, e.target.value); e.target.value = ""; }
});
setupEl.addEventListener("click", (e) => {
  const x = e.target.closest(".chipv button");
  if (x) { const box = x.closest(".chipin"); x.parentNode.remove(); $("input", box).focus(); SU.dirty = true; return; }
  if (e.target.matches(".chipin")) { $("input", e.target).focus(); return; }
  const rm = e.target.closest(".su-remove");
  if (rm) {
    const card = rm.closest(".su-role"), name = roleName(card);
    if (card.dataset.name && !confirm(`Stop searching for ${name}? Its sheet tab and rows stay in the workbook.`)) return;
    card.remove(); SU.dirty = true; renderPresets();
  }
});
setupEl.addEventListener("change", (e) => { if (e.target.matches('.su-role input[type="file"]')) uploadResume(e.target); });

$("#su-add").addEventListener("click", () => {
  const pick = $("#su-preset").value;
  if (!pick) return $("#su-preset").focus();
  const preset = SU.view.presets.find((p) => p.name === pick);
  $("#su-roles").insertAdjacentHTML("beforeend", roleCard(preset || { name: "" }, false));
  const card = $$(".su-role").pop();
  SU.dirty = true; renderPresets();
  (preset ? $(".chipin input", card) : $(".su-name-in", card)).focus();
});

$("#su-save").addEventListener("click", async () => {
  flushChips();
  const btn = $("#su-save");
  btn.disabled = true;
  try {
    const v = await api("/api/setup", collect());
    const firstTime = SU.view && SU.view.first_run;
    renderSetup(v);
    toast(v.warning || (firstTime ? "Setup saved. Run a refresh from Sources to fill your sheets." : "Setup saved. The next refresh uses it."), !!v.warning);
    loadListings();
  } catch (e) { toast(e.message, true); }
  finally { btn.disabled = false; }
});

// First run: open Setup instead of an empty Listings page
api("/api/setup").then((v) => { if (v.first_run) { showView("setup"); } }).catch(() => {});
