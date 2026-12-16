/* Tool posters on the "Use Claude" page. Each poster plays once when it scrolls into view, and again each time
   the tab is reopened:
   #1 types the long "reads it all" text slowly and the desk.py answer fast, with token counters running alongside;
   #2 rolls real to-apply listings through a film strip, draws wires into the three sheets and counts them. */
(() => {
  "use strict";
  const tools = [...document.querySelectorAll(".tool")];
  if (!tools.length) return;
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  const fmt = (n) => n.toLocaleString("en-IN");
  const SHORT = { "Software Developer": "SWE", "Data Analyst": "DA", "Cybersecurity": "CYB" };
  const short = (sheet) => SHORT[sheet] || sheet.split(/\s+/).map((w) => w[0]).join("").toUpperCase();
  let timeouts = [], frames = [];

  // run fn(p) with p going 0 → 1 over ms milliseconds
  function tween(ms, fn, delay = 0) {
    if (still.matches) { fn(1); return; }
    const t = setTimeout(() => {
      const t0 = performance.now();
      const step = (now) => {
        const p = Math.min(1, (now - t0) / ms);
        fn(p);
        if (p < 1) frames.push(requestAnimationFrame(step));
      };
      frames.push(requestAnimationFrame(step));
    }, delay);
    timeouts.push(t);
  }

  /* ---------- #1: the token comparison ---------- */
  function playDesk(tool) {
    tool.querySelectorAll(".cell").forEach((cell, i) => {
      const txt = cell.querySelector(".txt"), num = cell.querySelector("[data-count]");
      const full = txt.dataset.type, target = +num.dataset.count;
      const slow = cell.classList.contains("slow");
      const ms = slow ? 3600 : 650;               // same pace per token: the long one keeps going
      const delay = 500 + (i > 1 ? 900 : 0);
      cell.classList.remove("done");
      txt.textContent = ""; num.textContent = "0";
      txt.classList.add("typing");
      tween(ms, (p) => {
        txt.textContent = full.slice(0, Math.round(p * full.length));
        num.textContent = fmt(Math.round(p * target));
        if (p === 1) { txt.classList.remove("typing"); cell.classList.add("done"); }
      }, delay);
    });
  }

  /* ---------- #2: the refresh pipeline ---------- */
  async function listings() {
    try {
      if (typeof S !== "undefined" && S.data && Object.keys(S.data).length) return S.data;
      const r = await fetch("/api/listings");
      return (await r.json()).listings || {};
    } catch { return {}; }
  }
  const todo = (r) => !r.applied && (r.status || "To apply") === "To apply";

  function frame(r, sheet) {
    const el = document.createElement("div");
    el.className = "frm";
    const tag = document.createElement("small"), co = document.createElement("b"), role = document.createElement("span");
    tag.textContent = `${short(sheet)} · ${r.source || "Board"}`;
    co.textContent = r.company || "";
    role.textContent = r.role || "";
    el.append(tag, co, role);
    return el;
  }

  function wires(svg) {
    const g = svg.querySelector(".lines");
    g.replaceChildren();
    const NS = "http://www.w3.org/2000/svg";
    // aim each wire at the middle of a sheet box, measured in layout (untransformed) pixels
    const scr = svg.closest(".scr"), w = scr.clientWidth || 1;
    const targets = [...scr.querySelectorAll(".sheets span")].map((b) => ((b.offsetLeft + b.offsetWidth / 2) / w) * 600);
    if (!targets.length) targets.push(300);
    for (let i = 0; i < 9; i++) {
      const x = 40 + i * 65, tx = targets[i % targets.length];
      const path = document.createElementNS(NS, "path");
      path.setAttribute("d", `M${x} 0 C ${x} 70, ${tx} 70, ${tx} 150`);
      path.setAttribute("stroke", i % 3 === 1 ? "#F7905C" : "#F0702F");
      path.setAttribute("stroke-opacity", (0.35 + (i % 4) * 0.15).toFixed(2));
      g.append(path);
      path.style.setProperty("--len", Math.ceil(path.getTotalLength()));
      path.style.setProperty("--d", `${0.3 + i * 0.08}s`);
    }
  }

  async function playRefresh(tool) {
    const data = await listings();
    const track = tool.querySelector(".film-track");
    const picks = [];
    Object.entries(data).forEach(([sheet, rows]) => rows.filter(todo).slice(0, 6).forEach((r) => picks.push([r, sheet])));
    picks.sort(() => 0.5 - Math.random());
    track.replaceChildren();
    const list = picks.length ? picks.slice(0, 12) : [[{ company: "New listings", role: "appear here after a refresh" }, "Sheet"]];
    for (let k = 0; k < 2; k++) list.forEach(([r, s]) => track.append(frame(r, s)));   // twice, for a seamless loop
    // one box per sheet (up to four), named by the role's first word
    const names = (typeof S !== "undefined" && S.roles && S.roles.length ? S.roles : Object.keys(data)).slice(0, 4);
    tool.querySelector(".sheets").replaceChildren(...names.map((name) => {
      const box = document.createElement("span"), b = document.createElement("b");
      b.dataset.sheet = name; b.textContent = "–";
      box.append(b, name.split(/\s+/)[0]);
      return box;
    }));
    wires(tool.querySelector(".flow"));
    tool.querySelectorAll("[data-sheet]").forEach((b, i) => {
      const n = (data[b.dataset.sheet] || []).filter(todo).length;
      b.textContent = "0";
      tween(1100, (p) => { b.textContent = Math.round(p * n); }, 1300 + i * 150);
    });
  }

  /* ---------- play when seen, replay when the tab reopens ---------- */
  const play = { "tool-desk": playDesk, "tool-refresh": playRefresh };
  const io = new IntersectionObserver((entries) => entries.forEach((e) => {
    if (!e.isIntersecting || e.target.classList.contains("in")) return;
    e.target.classList.add("in");
    play[e.target.id]?.(e.target);
  }), { threshold: 0.3 });

  function reset() {
    timeouts.forEach(clearTimeout); frames.forEach(cancelAnimationFrame);
    timeouts = []; frames = [];
    tools.forEach((t) => { t.classList.remove("in"); io.unobserve(t); io.observe(t); });
  }
  new MutationObserver(() => { if (document.body.dataset.view === "claude") reset(); })
    .observe(document.body, { attributes: true, attributeFilter: ["data-view"] });
  tools.forEach((t) => io.observe(t));
})();
