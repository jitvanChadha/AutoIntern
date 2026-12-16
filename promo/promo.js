/* Internship desk promo. One deterministic timeline: render(t) poses every element for time t,
   so the browser preview and the exported video frames are identical.
   Preview: open index.html. Export: python render.py (calls window.__render(t) frame by frame). */
(() => {
  "use strict";

  const FPS = 30;
  // scene start times (seconds)
  const T = { intro: 0, list: 1.4, apply: 3.8, sheets: 5.8, find: 6.8, fill: 9.0, night: 11.9, end: 14.3 };
  const DUR = 16.9;

  const $ = (s) => document.querySelector(s);
  const $$ = (s, root = document) => [...root.querySelectorAll(s)];
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, k) => a + (b - a) * k;

  const E = {
    lin: (x) => x,
    in3: (x) => x * x * x,
    out3: (x) => 1 - Math.pow(1 - x, 3),
    out5: (x) => 1 - Math.pow(1 - x, 5),
    outExpo: (x) => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * x)),
    inOut3: (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2),
    inOutQuint: (x) => (x < 0.5 ? 16 * x ** 5 : 1 - Math.pow(-2 * x + 2, 5) / 2),
    outBack: (x) => { const c1 = 2.1, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); },
    outBackSoft: (x) => { const c1 = 1.25, c3 = c1 + 1; return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2); },
  };
  /** eased progress of t through [a, a+d] */
  const prog = (t, a, d, e = E.lin) => e(clamp((t - a) / d));
  /** keyframes: [[time, value, easeIntoThisKey?], ...] */
  function kf(t, keys) {
    if (t <= keys[0][0]) return keys[0][1];
    for (let i = 1; i < keys.length; i++) {
      const [t1, v1, e] = keys[i];
      const [t0, v0] = keys[i - 1];
      if (t <= t1) return lerp(v0, v1, (e || E.inOut3)((t - t0) / (t1 - t0)));
    }
    return keys[keys.length - 1][1];
  }

  /* ---------------- build the parts made in code ---------------- */
  const stage = $("#stage");

  // letters for the intro word and the wordmark
  function letters(el, text) {
    el.innerHTML = "";
    return [...text].map((c) => {
      const s = document.createElement("span");
      s.className = "ch";
      s.textContent = c;
      el.appendChild(s);
      return s;
    });
  }
  const introChars = letters($("#intro"), "Introducing");
  const markChars = letters($("#wordmark"), "internship desk");

  // source chips
  const CHIPS = [
    ["Internshala", "#FBF7F0", "#0B0A09", 36, 590, -7],
    ["LinkedIn", "#F6E36B", "#0B0A09", 660, 560, 6],
    ["Greenhouse", "#6CC08C", "#0B0A09", 24, 790, 5],
    ["Lever", "#0B0A09", "#FBF7F0", 744, 770, -6],
    ["Ashby", "#F0702F", "#0B0A09", 70, 1000, -4],
    ["Hacker News", "#FBF7F0", "#0B0A09", 612, 990, 7],
  ];
  const chipEls = CHIPS.map(([label, bg, fg, x, y]) => {
    const c = document.createElement("div");
    c.className = "a chip";
    c.innerHTML = `<i></i>${label}`;
    Object.assign(c.style, { left: x + "px", top: y + "px", background: bg, color: fg });
    if (bg === "#0B0A09") c.querySelector("i").style.background = "#F0702F";
    if (label === "Hacker News") c.querySelector("i").style.background = "#F0702F";
    $("#chips").appendChild(c);
    return c;
  });

  // sparkles: a pool reused every frame
  const SPARK_PATH = "M50 0 C54 34 66 46 100 50 C66 54 54 66 50 100 C46 66 34 54 0 50 C34 46 46 34 50 0Z";
  const sparks = Array.from({ length: 18 }, () => {
    const s = document.createElement("div");
    s.className = "a spark";
    s.innerHTML = `<svg viewBox="0 0 100 100"><path d="${SPARK_PATH}"/></svg>`;
    $("#sparks").appendChild(s);
    return s;
  });

  // the sleeping mascot, same pixel art as the app's ui/mascot.js
  const MASCOT_ROWS = [
    "...666................",
    "....6.................",
    "...666....NNNNN.......",
    ".555....NnnnnnnnN.....",
    "..5....NnnnnnnnnnnN...",
    ".555..WWWWWWWWnnnnnN..",
    "4....WWWWWWWWWWWnnnnN.",
    "......ooooooooooooNPPP",
    ".....ooooooooooooooPPP",
    ".....ooEEooooooEEoo...",
    "....oooooooooooooooo..",
    "....oooooooooooooooo..",
    ".....oooooooooooooo...",
    "......oooooooooooo....",
    "......oo.oo..oo.oo....",
    "......ss.ss..ss.ss....",
  ];
  const MCOL = { o: "#E97A4F", s: "#B9552F", E: "#191919", n: "#7F8FCB", N: "#5A69A6", W: "#F2EEE6", P: "#F2EEE6", 4: "#F6E36B", 5: "#F6E36B", 6: "#F6E36B" };
  (function buildMascot() {
    const groups = { body: [], z1: [], z2: [], z3: [] };
    MASCOT_ROWS.forEach((row, y) => [...row].forEach((ch, x) => {
      if (ch === ".") return;
      const g = ch === "4" ? "z1" : ch === "5" ? "z2" : ch === "6" ? "z3" : "body";
      groups[g].push(`<rect x="${x}" y="${y}" width="1.04" height="1.04" fill="${MCOL[ch]}"/>`);
    }));
    $("#mascot").innerHTML = `<svg viewBox="0 0 22 16" shape-rendering="crispEdges">` +
      `<g id="m-body">${groups.body.join("")}</g>` +
      `<g id="m-z1">${groups.z1.join("")}</g><g id="m-z2">${groups.z2.join("")}</g><g id="m-z3">${groups.z3.join("")}</g></svg>`;
  })();

  const actors = $$(".a", stage);
  const el = {
    bg: $("#bg"), wipe: $("#wipe"), panel: $("#panel"), intro: $("#intro"),
    phone: $("#phone"), mascot: $("#mascot"), moon: $("#moon"),
    shapes: ["#sh-circle", "#sh-half", "#sh-star", "#sh-squig", "#sh-ring"].map($),
    hFind: $("#h-find"), hFill: $("#h-fill"), hSleep: $("#h-sleep"),
    sheets: [0, 1, 2].map((i) => $("#sheet-" + i)),
    toast: $("#c-toast"), count: $("#c-count"), countNum: $("#countNum"), pdf: $("#c-pdf"),
    ok: $("#c-ok"), tok: $("#c-tok"), morning: $("#c-morning"),
    logo: $("#logo"), logoTabs: $$("#logo .t"), wordmark: $("#wordmark"), tag: $("#tag"), credit: $("#credit"),
    scr: { list: $("#scr-list"), apply: $("#scr-apply"), src: $("#scr-src"), form: $("#scr-form"), night: $("#scr-night") },
    resumeVal: $("#resumeVal"), typeVal: $("#typeVal"), btnApply: $("#btn-apply"), btnForm: $("#btn-form"),
    mz: ["#m-z1", "#m-z2", "#m-z3"].map($),
  };
  const rowsOf = (scr, sel) => $$(sel, scr);
  const listRows = rowsOf(el.scr.list, ".row");
  const listHead = rowsOf(el.scr.list, ".ttl, .tabs");
  const applyHead = rowsOf(el.scr.apply, ".ttl, .job");
  const applyChecks = rowsOf(el.scr.apply, ".checks .ck");
  const srcRows = rowsOf(el.scr.src, ".srow");
  const srcChecks = rowsOf(el.scr.src, ".ck");
  const nightRows = rowsOf(el.scr.night, ".nrow");
  const nightChecks = rowsOf(el.scr.night, ".ck");
  const formFields = rowsOf(el.scr.form, ".f");
  const resumeField = formFields[1], tallField = formFields[2];
  const TYPE_TEXT = "I would say that my React and FastAPI projects fit this role well, since I have built and shipped both on my own.";

  // chip geometry, measured once (visibility:hidden still lays out)
  const chipGeo = chipEls.map((c) => ({ w: c.offsetWidth, h: c.offsetHeight, x: parseFloat(c.style.left), y: parseFloat(c.style.top) }));

  /* ---------------- frame helpers ---------------- */
  const shown = new Set();
  function show(node, { x = 0, y = 0, s = 1, sx, sy, r = 0, o = 1 } = {}) {
    node.style.transform = `translate3d(${x.toFixed(2)}px,${y.toFixed(2)}px,0) rotate(${r.toFixed(3)}deg) scale(${(sx ?? s).toFixed(4)},${(sy ?? s).toFixed(4)})`;
    node.style.opacity = clamp(o).toFixed(3);
    node.style.visibility = "visible";
    shown.add(node);
  }
  /** pop a card out from an offset point, overshooting into place */
  function popFrom(node, t, t0, { dx = 0, dy = 0, s0 = 0.3, r0 = 0, r1 = 0, dur = 0.6, x = 0, y = 0 } = {}) {
    if (t < t0) return false;
    const k = clamp((t - t0) / dur);
    const e = E.outBack(k), m = E.out5(k);
    show(node, { x: x + dx * (1 - m), y: y + dy * (1 - m), s: lerp(s0, 1, e), r: lerp(r0, r1, e), o: clamp(k * 5) });
    return true;
  }
  let sparkIdx = 0;
  function spark(t, t0, x, y, size, color, life = 1.6) {
    const s = sparks[sparkIdx++];
    if (!s || t < t0) return;
    const k = t - t0;
    let sc = k < 0.4 ? E.outBack(k / 0.4) : 1;
    if (k > life) sc = Math.max(0, 1 - (k - life) / 0.25);
    if (sc <= 0) return;
    s.style.width = s.style.height = size + "px";
    s.firstChild.firstChild.setAttribute("fill", color);
    show(s, { x: x - size / 2, y: y - size / 2, s: sc, r: k * 70 });
  }
  function twinkle(t, i, x, y, size, color) {
    const s = sparks[sparkIdx++];
    const a = 0.35 + 0.65 * Math.abs(Math.sin(t * 2.2 + i * 1.7));
    s.style.width = s.style.height = size + "px";
    s.firstChild.firstChild.setAttribute("fill", color);
    show(s, { x: x - size / 2, y: y - size / 2, s: 0.7 + 0.3 * a, o: a, r: i * 20 });
  }
  function headline(node, t, t0, { out = null } = {}) {
    const spans = $$(".ln > span", node);
    spans.forEach((sp, i) => {
      const k = prog(t, t0 + i * 0.09, 0.6, E.out5);
      let y = (1 - k) * 112;
      if (out !== null) y -= prog(t, out + i * 0.04, 0.3, E.in3) * 112;
      sp.style.transform = `translateY(${y.toFixed(2)}%)`;
    });
    show(node);
  }
  function stagger(nodes, t, t0, step, dur = 0.45, dist = 40) {
    nodes.forEach((n, i) => {
      const k = prog(t, t0 + i * step, dur, E.out3);
      n.style.transform = `translateY(${((1 - k) * dist).toFixed(2)}px)`;
      n.style.opacity = k.toFixed(3);
    });
  }
  function ticks(checks, t, t0, step) {
    checks.forEach((c, i) => {
      const k = prog(t, t0 + i * step, 0.35, E.outBack);
      c.style.setProperty("--tick", k.toFixed(3));
      c.classList.toggle("on", t >= t0 + i * step);
      c.style.transform = `scale(${(1 + 0.25 * Math.sin(Math.PI * clamp((t - t0 - i * step) / 0.3))).toFixed(3)})`;
    });
  }
  function screen(name) {
    for (const [k, node] of Object.entries(el.scr)) node.style.opacity = k === name ? "1" : "0";
  }
  function bg(color) { el.bg.style.background = color; }
  const C = { ember: "#F0702F", butter: "#F6E36B", cobalt: "#2F4BFF", night: "#0B0A09", paper: "#FBF7F0", mint: "#6CC08C" };
  // phone centre in stage coordinates (base left 290, top 300, 500 x 1040)
  const PCX = 540, PCY = 820;

  /* ---------------- scenes ---------------- */
  function sIntro(t) {
    bg(C.night);
    introChars.forEach((c, i) => {
      const k = prog(t, 0.12 + i * 0.035, 0.55, E.outBack);
      const out = prog(t, 1.12 + i * 0.012, 0.26, E.in3);
      c.style.transform = `translateY(${((1 - k) * 70 - out * 60).toFixed(2)}px) rotate(${((1 - k) * 8).toFixed(2)}deg)`;
      c.style.opacity = (clamp(k * 1.4) * (1 - out)).toFixed(3);
    });
    show(el.intro);
  }

  function sList(t) {
    bg(C.ember);
    const sh = el.shapes;
    const drift = (i) => Math.sin(t * 1.3 + i) * 8;
    [[0.02, -10], [0.1, 0], [0.16, 0], [0.22, 0], [0.3, 0]].forEach(([t0, r0], i) => {
      const k = prog(t, t0, 0.55, E.outBack);
      if (k <= 0) return;
      const rot = i === 2 ? t * 30 : i === 3 ? Math.sin(t * 2) * 6 : r0;
      show(sh[i], { s: k, y: drift(i) - t * 10, r: rot });
    });

    const py = kf(t, [[0, 1150], [0.75, 0, E.outBackSoft]]) + (t > 0.75 ? Math.sin((t - 0.75) * 2.2) * 7 : 0);
    const pr = kf(t, [[0, -16], [0.75, -4, E.out3]]);
    screen("list");
    stagger(listHead, t, 0.4, 0.06);
    stagger(listRows, t, 0.55, 0.065);
    show(el.phone, { y: py, r: pr });

    popFrom(el.toast, t, 1.1, { dx: 300, dy: 170, s0: 0.3, r0: 6, r1: -6, y: Math.sin(t * 2) * 4 });
    spark(t, 1.42, 612, 626, 58, C.butter);
    spark(t, 1.52, 92, 628, 40, C.paper);
    spark(t, 1.6, 590, 796, 30, C.night);
  }

  function sApply(t) {
    bg(C.paper);
    const px = kf(t, [[0, 320], [0.5, 240, E.out5]]);
    const py = kf(t, [[0, 130], [0.5, 60, E.out5]]) + Math.sin(t * 2) * 5;
    const pr = kf(t, [[0, 14], [0.5, 6, E.out5]]);
    screen("apply");
    stagger(applyHead, t, 0.05, 0.05, 0.35, 24);
    ticks(applyChecks, t, 0.4, 0.15);
    const press = Math.sin(Math.PI * prog(t, 1.45, 0.22));
    el.btnApply.style.transform = `scale(${(1 - 0.06 * press).toFixed(3)})`;
    const sent = t >= 1.56;
    el.btnApply.textContent = sent ? "Submitted" : "Submit application";
    el.btnApply.style.background = sent ? C.mint : C.ember;
    show(el.phone, { x: px, y: py, r: pr });

    popFrom(el.count, t, 0.22, { dx: 330, dy: 140, s0: 0.3, r0: 8, r1: -5 });
    el.countNum.textContent = String(Math.round(60 * prog(t, 0.42, 1.35, E.out5)));
    spark(t, 1.7, 100, 300, 72, C.ember);
    spark(t, 1.78, 590, 230, 44, C.cobalt);
    spark(t, 1.84, 540, 900, 32, C.ember);
  }

  function sSheets(t) {
    bg(C.paper);
    // phone falls away, still showing the finished form
    screen("apply");
    applyChecks.forEach((c) => { c.style.setProperty("--tick", "1"); c.classList.add("on"); c.style.transform = ""; });
    applyHead.forEach((n) => { n.style.opacity = "1"; n.style.transform = ""; });
    el.btnApply.textContent = "Submitted";
    el.btnApply.style.background = C.mint;
    el.btnApply.style.transform = "";
    const fall = prog(t, 0, 0.42, E.in3);
    if (fall < 1) show(el.phone, { x: 240 + fall * 60, y: 60 + fall * 1450, r: 6 + fall * 22 });
    const cs = 1 - prog(t, 0, 0.24, E.in3);
    if (cs > 0) { el.countNum.textContent = "60"; show(el.count, { s: cs, r: -5 - (1 - cs) * 14 }); }

    const fanX = [-196, 0, 196], fanR = [-14, 0, 14];
    el.sheets.forEach((s, i) => {
      const t0 = 0.12 + i * 0.06;
      if (t < t0) return;
      const k = prog(t, t0, 0.5, E.outBack);
      const f = prog(t, t0 + 0.12, 0.5, E.outBack);
      show(s, { x: fanX[i] * f, y: lerp(560, 0, k), r: fanR[i] * f, s: lerp(0.55, 1, k) });
    });
    spark(t, 0.48, 322, 438, 66, C.ember);
    spark(t, 0.54, 800, 470, 46, C.cobalt);
    spark(t, 0.6, 196, 860, 38, C.mint);
    spark(t, 0.64, 900, 830, 30, C.ember);

    const w = prog(t, 0.7, 0.3, E.in3);
    if (w > 0) { el.wipe.style.background = C.cobalt; show(el.wipe, { x: 540 - 1200, y: 660 - 1200, s: w }); }
  }

  function sFind(t) {
    bg(C.cobalt);
    headline(el.hFind, t, 0.04);
    const py = kf(t, [[0, 1150], [0.62, 330, E.outBackSoft]]) + (t > 0.62 ? Math.sin((t - 0.62) * 2) * 5 : 0);
    const pr = kf(t, [[0, 7], [0.62, 0, E.out3]]);
    screen("src");
    stagger(rowsOf(el.scr.src, ".ttl"), t, 0.45, 0);
    stagger(srcRows, t, 0.5, 0.06);
    ticks(srcChecks, t, 0.85, 0.09);
    show(el.phone, { y: py, r: pr });

    // chips burst out of the top of the phone
    const ox = PCX, oy = 300 + 330 + 150;
    chipEls.forEach((c, i) => {
      const g = chipGeo[i];
      const dx = ox - (g.x + g.w / 2), dy = oy - (g.y + g.h / 2);
      const t0 = 0.85 + i * 0.085;
      popFrom(c, t, t0, { dx, dy, s0: 0.15, r0: 0, r1: CHIPS[i][5], dur: 0.62, y: t > t0 + 0.6 ? Math.sin((t - t0) * 2.4 + i) * 5 : 0 });
    });
    spark(t, 1.5, 986, 520, 52, C.butter);
    spark(t, 1.58, 46, 560, 40, C.butter);
    spark(t, 1.66, 1010, 1150, 34, C.paper);
  }

  function sFill(t) {
    bg(C.butter);
    headline(el.hFill, t, 0.0);
    screen("form");
    stagger(rowsOf(el.scr.form, ".ttl"), t, -1, 0);
    stagger(formFields, t, 0.05, 0.05, 0.35, 24);
    const pr = kf(t, [[0, 0], [0.45, -3, E.outBack]]);
    const py = 330 + Math.sin(t * 2) * 4;

    // the resume flies in, lands, then drops into the resume field
    const into = prog(t, 1.0, 0.32, E.in3);
    if (t >= 0.25 && into < 1) {
      const k = clamp((t - 0.25) / 0.58);
      const e = E.outBack(k), m = E.out5(k);
      show(el.pdf, {
        x: lerp(-250 + 640, -250, m) + into * 130,
        y: lerp(70 - 60, 70, m) + into * 70,
        s: lerp(0.8, 1, e) * (1 - into * 0.7),
        r: lerp(18, -4, e) + into * 4,
        o: clamp(k * 5) * (1 - into),
      });
    }
    const hasFile = t >= 1.28;
    el.resumeVal.innerHTML = hasFile ? "Software_Developer.pdf" : '<em class="ph">Attach a file</em>';
    resumeField.classList.toggle("hot", t >= 1.2 && t < 1.6);

    const n = Math.floor(TYPE_TEXT.length * prog(t, 1.4, 0.75));
    const caret = t >= 1.35 && t < 2.3 && Math.floor(t * 3) % 2 === 0;
    el.typeVal.innerHTML = TYPE_TEXT.slice(0, n) + (caret ? '<i class="caret"></i>' : "");
    tallField.classList.toggle("hot", t >= 1.35 && t < 2.2);

    const press = Math.sin(Math.PI * prog(t, 2.05, 0.2));
    el.btnForm.style.transform = `scale(${(1 - 0.06 * press).toFixed(3)})`;
    el.btnForm.style.background = t >= 2.14 ? C.mint : C.ember;
    el.btnForm.textContent = t >= 2.14 ? "Submitted" : "Submit";
    show(el.phone, { y: py, r: pr });

    popFrom(el.ok, t, 2.12, { dx: -160, dy: 180, s0: 0.3, r0: -4, r1: 5 });
    popFrom(el.tok, t, 1.55, { dx: -560, dy: 40, s0: 0.85, r0: -16, r1: -5, dur: 0.65 });
    spark(t, 2.3, 1000, 548, 52, C.paper);
    spark(t, 2.36, 500, 690, 34, C.night);
    spark(t, 1.95, 520, 1022, 40, C.ember);

    const pnl = prog(t, 2.68, 0.22, E.in3);
    if (pnl > 0) show(el.panel, { y: lerp(-1350, 0, pnl) });
  }

  function sNight(t) {
    bg(C.night);
    headline(el.hSleep, t, 0.08);
    if (t >= 0.2) show(el.moon, { s: prog(t, 0.2, 0.6, E.outBack), r: lerp(-40, 0, prog(t, 0.2, 0.6, E.out5)) + Math.sin(t) * 3 });
    [[740, 250, 30], [1020, 200, 22], [960, 520, 18], [60, 600, 22], [700, 470, 16]].forEach(([x, y, s], i) => {
      if (t >= 0.3 + i * 0.07) twinkle(t, i, x, y, s, C.butter);
    });

    const py = kf(t, [[0, 1150], [0.62, 340, E.outBackSoft]]) + (t > 0.62 ? Math.sin((t - 0.62) * 1.6) * 4 : 0);
    screen("night");
    stagger(rowsOf(el.scr.night, ".ttl, .lede"), t, 0.45, 0.05);
    stagger(nightRows, t, 0.55, 0.06);
    ticks(nightChecks, t, 0.85, 0.17);
    show(el.phone, { y: py });

    // mascot rides on top of the phone, breathing, with rising z's
    const ms = prog(t, 0.55, 0.5, E.outBack);
    if (ms > 0) {
      const breathe = 1 + Math.sin(t * 3) * 0.018;
      show(el.mascot, { y: 300 + py - 224 + 34, sx: ms, sy: ms * breathe });
      el.mascot.style.transformOrigin = "50% 100%";
      el.mz.forEach((z, i) => {
        const ph = (t * 0.9 + i * 0.33) % 1;
        z.setAttribute("transform", `translate(${(Math.sin(ph * 6.28) * 0.4).toFixed(2)} ${(-ph * 2.4).toFixed(2)})`);
        z.setAttribute("opacity", (Math.sin(ph * Math.PI)).toFixed(2));
      });
    }
    popFrom(el.morning, t, 1.62, { dy: 160, s0: 0.6, r0: 3, r1: -2 });

    const w = prog(t, 2.1, 0.3, E.in3);
    if (w > 0) { el.wipe.style.background = C.ember; show(el.wipe, { x: 540 - 1200, y: 560 - 1200, s: w }); }
  }

  function sEnd(t) {
    bg(C.ember);
    const k = prog(t, 0.05, 0.65, E.outBack);
    if (k > 0) show(el.logo, { s: k, r: lerp(-28, 0, prog(t, 0.05, 0.65, E.out5)) + Math.sin(t * 1.8) * 2.5, y: Math.sin(t * 1.8 + 1) * 7 });
    el.logoTabs.forEach((tab, i) => {
      const kk = prog(t, 0.28 + i * 0.08, 0.5, E.outBack);
      tab.style.transform = `translateY(${((1 - kk) * 150).toFixed(2)}px)`;
    });
    markChars.forEach((c, i) => {
      const kk = prog(t, 0.36 + i * 0.026, 0.55, E.outBack);
      c.style.transform = `translateY(${((1 - kk) * 90).toFixed(2)}px)`;
      c.style.opacity = clamp(kk * 1.5).toFixed(3);
    });
    show(el.wordmark);
    const tg = prog(t, 0.9, 0.6, E.out5);
    show(el.tag, { y: (1 - tg) * 30, o: tg });
    const cr = prog(t, 1.15, 0.6, E.out5);
    show(el.credit, { y: (1 - cr) * 24, o: cr });
    spark(t, 0.55, 402, 296, 56, C.paper, 9);
    spark(t, 0.62, 686, 548, 40, C.night, 9);
    spark(t, 0.7, 700, 286, 30, C.butter, 9);
  }

  /* ---------------- render ---------------- */
  function render(t) {
    t = clamp(t, 0, DUR);
    shown.clear();
    sparkIdx = 0;
    if (t < T.list) sIntro(t - T.intro);
    else if (t < T.apply) sList(t - T.list);
    else if (t < T.sheets) sApply(t - T.apply);
    else if (t < T.find) sSheets(t - T.sheets);
    else if (t < T.fill) sFind(t - T.find);
    else if (t < T.night) sFill(t - T.fill);
    else if (t < T.end) sNight(t - T.night);
    else sEnd(t - T.end);
    for (const a of actors) if (!shown.has(a)) a.style.visibility = "hidden";
  }

  /* ---------------- preview / export ---------------- */
  const params = new URLSearchParams(location.search);
  const renderMode = params.has("render");
  window.__DUR = DUR;
  window.__FPS = FPS;
  window.__render = render;
  window.__ready = document.fonts.ready.then(() => new Promise((r) => requestAnimationFrame(() => r(true))));

  if (renderMode) {
    document.body.classList.add("render");
    render(parseFloat(params.get("t") || "0"));
    return;
  }

  const frame = $("#frame");
  function fit() {
    const s = Math.min(innerWidth / 1080, (innerHeight - 64) / 1350);
    frame.style.transform = `scale(${s})`;
    frame.style.margin = `${(1350 * (s - 1)) / 2}px ${(1080 * (s - 1)) / 2}px`;
    frame.style.marginBottom = `${(1350 * (s - 1)) / 2 + 52}px`;
  }
  addEventListener("resize", fit);
  fit();

  const scrub = $("#scrub"), tc = $("#tc"), play = $("#play");
  let playing = !params.has("t");
  let t = parseFloat(params.get("t") || "0");
  let last = performance.now();
  function tick(now) {
    const dt = (now - last) / 1000;
    last = now;
    if (playing) {
      t += dt;
      if (t > DUR + 0.8) t = 0;
    }
    render(Math.min(t, DUR));
    scrub.value = String(Math.round((Math.min(t, DUR) / DUR) * 1000));
    tc.textContent = Math.min(t, DUR).toFixed(2) + "s";
    requestAnimationFrame(tick);
  }
  play.addEventListener("click", () => { playing = !playing; play.textContent = playing ? "Pause" : "Play"; });
  play.textContent = playing ? "Pause" : "Play";
  scrub.addEventListener("input", () => { playing = false; play.textContent = "Play"; t = (scrub.value / 1000) * DUR; });
  addEventListener("keydown", (e) => {
    if (e.code === "Space") { e.preventDefault(); play.click(); }
    if (e.code === "ArrowRight") { playing = false; t = Math.min(DUR, t + 1 / FPS); }
    if (e.code === "ArrowLeft") { playing = false; t = Math.max(0, t - 1 / FPS); }
  });
  window.__ready.then(() => { last = performance.now(); requestAnimationFrame(tick); });
})();
