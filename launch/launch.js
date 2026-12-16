/* Internship desk launch video. render(t) poses every element for time t, so preview and export match.
   URL options: ?f=45 (1080x1350, default) or ?f=169 (1920x1080), ?style=glass|flat, ?render, ?t=seconds.
   window.seek(t) draws that exact moment. */
(() => {
  "use strict";
  const P = new URLSearchParams(location.search);
  const WIDE = P.get("f") === "169";
  const W = WIDE ? 1920 : 1080, H = WIDE ? 1080 : 1350;
  const STYLE = P.get("style") === "flat" ? "flat" : "glass";
  document.body.classList.add(STYLE);
  const DUR = 42, FPS = 30;
  const B = { hook: 0, found: 4, filled: 9, sent: 17, how: 22, night: 30, end: 35 };

  // layout per format
  const L = WIDE ? {
    fx: 120, fy: 300, fs: 150, ss: 170,
    pc: [1290, 540], winW: 1060,
    prompt: [1250, 540, 1000], tok: [1430, 770],
    card: [1150, 500, 760], checks: [1600, 760, 600], toast: [120, 760],
    orbit: [440, 330], moon: [1650, 230, 460], plane: [[900, 1130], [1500, 1000], [1250, 520], [1600, 300]],
    count: [120, 660, 220], end: [960, 230, 450, 600, 720],
  } : {
    fx: 80, fy: 90, fs: 150, ss: 168,
    pc: [540, 790], winW: 960,
    prompt: [540, 760, 920], tok: [600, 990],
    card: [540, 590, 800], checks: [650, 1110, 640], toast: [305, 1060],
    orbit: [400, 330], moon: [930, 230, 420], plane: [[330, 1380], [1020, 1120], [700, 640], [900, 300]],
    count: [80, 610, 300], end: [540, 380, 640, 780, 900],
  };

  const $ = (s) => document.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const lerp = (a, b, k) => a + (b - a) * k;
  const E = {
    out3: (x) => 1 - Math.pow(1 - x, 3), in3: (x) => x * x * x, out5: (x) => 1 - Math.pow(1 - x, 5),
    outExpo: (x) => (x >= 1 ? 1 : 1 - Math.pow(2, -10 * x)),
    inOut3: (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2),
    inOutQuint: (x) => (x < 0.5 ? 16 * x ** 5 : 1 - Math.pow(-2 * x + 2, 5) / 2),
    lin: (x) => x,
  };
  const prog = (t, a, d, e = E.lin) => e(clamp((t - a) / d));

  /* ---------- stage ---------- */
  const stage = $("#stage");
  Object.assign(stage.style, { width: W + "px", height: H + "px" });
  $("#frame").style.width = W + "px";
  $("#frame").style.height = H + "px";

  /* ---------- built in code ---------- */
  // pixel mascots (same art as ui/mascot.js)
  function pixels(rows, colors, groups = {}) {
    const g = {};
    rows.forEach((row, y) => [...row].forEach((ch, x) => {
      if (ch === "." || !colors[ch]) return;
      const k = groups[ch] || "body";
      (g[k] = g[k] || []).push(`<rect x="${x}" y="${y}" width="1.04" height="1.04" fill="${colors[ch]}"/>`);
    }));
    return `<svg viewBox="0 0 ${rows[0].length} ${rows.length}" shape-rendering="crispEdges">` +
      Object.entries(g).map(([k, v]) => `<g class="px-${k}">${v.join("")}</g>`).join("") + "</svg>";
  }
  const SLEEP = ["...666................", "....6.................", "...666....NNNNN.......", ".555....NnnnnnnnN.....", "..5....NnnnnnnnnnnN...", ".555..WWWWWWWWnnnnnN..", "4....WWWWWWWWWWWnnnnN.", "......ooooooooooooNPPP", ".....ooooooooooooooPPP", ".....ooEEooooooEEoo...", "....oooooooooooooooo..", "....oooooooooooooooo..", ".....oooooooooooooo...", "......oooooooooooo....", "......oo.oo..oo.oo....", "......ss.ss..ss.ss...."];
  const LAPTOP = ["..oooooooooooo..", "..oooooooooooo..", "..ooeooooooeoo..", "..ooeooooooeoo..", "oooooooooooooooo", "oooooooooooooooo", "..oooooooooooo..", "..oo.oo..oo.oo..", "..ss.ss..ss.ss.."];
  const PC = { o: "#E97A4F", s: "#B9552F", E: "#191919", e: "#191919", n: "#7F8FCB", N: "#5A69A6", W: "#F2EEE6", P: "#F2EEE6", 4: "#F3EFA2", 5: "#F3EFA2", 6: "#F3EFA2" };
  $("#mascot").innerHTML = pixels(SLEEP, PC, { 4: "z1", 5: "z2", 6: "z3" });
  $("#clMascot").innerHTML = pixels(LAPTOP, PC);

  // stars (fixed seed)
  let seed = 7;
  const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);
  const stars = Array.from({ length: 34 }, () => {
    const s = document.createElement("i");
    s.className = "a star";
    s.dataset.x = String(rnd() * W);
    s.dataset.y = String(rnd() * H * 0.75);
    s.dataset.p = String(rnd() * 6.28);
    s.dataset.s = String(0.5 + rnd() * 0.9);
    $("#stars").appendChild(s);
    return s;
  });

  // source chips (the hero of the Listings page names these)
  const SOURCES = [["Internshala", "#2FA4E7"], ["Wellfound", "#F2EDE6"], ["Hacker News", "#F0702F"], ["Greenhouse", "#6CC08C"], ["Lever", "#F3EFA2"], ["Ashby", "#A99BF0"]];
  const chips = SOURCES.map(([name, c]) => {
    const d = document.createElement("div");
    d.className = "a chip";
    d.innerHTML = `<i style="background:${c}"></i>${name}`;
    $("#chips").appendChild(d);
    return d;
  });

  // ticks over the real checklist's boxes (positions measured on assets/apply_checks.png)
  const TICK_Y = [0.198, 0.299, 0.396, 0.497, 0.598, 0.699, 0.796];
  const ticks = TICK_Y.map((y) => {
    const d = document.createElement("div");
    d.className = "tick";
    d.innerHTML = `<svg viewBox="0 0 24 24"><path d="M5 12.5l4.5 4.5L19 7.5" fill="none" stroke="#0B0A09" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
    Object.assign(d.style, { left: (0.0735 - 0.017) * 100 + "%", top: `calc(${y * 100}% - 1.7cqw)` });
    $("#ticks").appendChild(d);
    return d;
  });

  const el = {
    grid: $("#grid"), amb: $("#amb"), shpA: $("#shp-a"), shpB: $("#shp-b"), moon: $("#moon"), trail: $("#trail"), trailPath: $("#trailPath"), plane: $("#plane"),
    frags: $$(".frag"), cap: $("#cap-src"), ring: $("#ring"),
    morph: $("#morph"), mLogo: $(".m-logo"), mPill: $(".m-pill"), mWin: $(".m-win"), mPrompt: $(".m-prompt"), mDesk: $(".m-desk"),
    shotL: $("#shot-listings"), shotS: $("#shot-sheets"), shotC: $("#shot-card"),
    typed: $("#typed"), caret: $("#caret"), input: $(".m-prompt .input"), outs: $$("#out p"),
    tok: $("#tok"), checks: $("#checks"), stamp: $("#stamp"), toast: $("#toast"),
    count: $("#count"), countNum: $("#countNum"),
    pulse: $("#pulse"), mascot: $("#mascot"), word: $("#word"), by: $("#by"), cta: $("#cta"),
    cursor: $("#cursor"), ripple: $("#ripple"),
  };
  el.frags.forEach((f, i) => { f.style.fontSize = (i === 4 ? L.ss : L.fs) + "px"; });
  el.count.querySelector("b").style.fontSize = L.count[2] + "px";
  el.word.style.fontSize = (WIDE ? 150 : 122) + "px";
  if (WIDE) Object.assign(el.cap.style, { whiteSpace: "normal", width: "560px", lineHeight: "1.2" });
  el.trail.setAttribute("width", W); el.trail.setAttribute("height", H);
  el.ring.setAttribute("width", W); el.ring.setAttribute("height", H);
  const actors = $$(".a", stage);

  /* ---------- helpers ---------- */
  const shown = new Set();
  function show(n, { x = 0, y = 0, s = 1, sx, sy, r = 0, o = 1 } = {}) {
    n.style.transform = `translate(${x.toFixed(2)}px,${y.toFixed(2)}px) rotate(${r.toFixed(3)}deg) scale(${(sx ?? s).toFixed(4)},${(sy ?? s).toFixed(4)})`;
    n.style.opacity = clamp(o).toFixed(3);
    n.style.visibility = "visible";
    shown.add(n);
  }
  /** place a box by its centre and size */
  function box(n, cx, cy, w, h, { r = 0, s = 1, o = 1, rad } = {}) {
    n.style.width = w.toFixed(1) + "px";
    n.style.height = h.toFixed(1) + "px";
    if (rad !== undefined) n.style.borderRadius = rad.toFixed(1) + "px";
    show(n, { x: cx - w / 2, y: cy - h / 2, r, s, o });
  }
  const size = (n) => [n.offsetWidth, n.offsetHeight];
  function lines(frag, t, tin, tout) {
    if (t < tin || t > tout + 0.6) return;
    $$(".ln > span", frag).forEach((sp, i) => {
      const k = prog(t, tin + i * 0.08, 0.7, E.out5);
      const o = prog(t, tout + i * 0.04, 0.38, E.in3);
      sp.style.transform = `translateY(${((1 - k) * 110 - o * 110).toFixed(2)}%)`;
    });
    show(frag, { x: L.fx, y: L.fy });
  }
  const op = (n, v) => { n.style.opacity = clamp(v).toFixed(3); };

  // rects for the morph object: [cx, cy, w, h, radius]
  const winH = (w, aspect) => w / aspect + 46;
  const R = {
    logo: [L.pc[0], L.pc[1], 250, 250, 64],
    pill: [L.pc[0], L.pc[1], 560, 124, 62],
    win: [L.pc[0], L.pc[1], L.winW, winH(L.winW, 1.6), 30],
    promptS: [L.prompt[0], L.prompt[1] - 175, L.prompt[2], 250, 30],
    promptL: [L.prompt[0], L.prompt[1], L.prompt[2], 600, 30],
    card: [L.card[0], L.card[1], L.card[2], winH(L.card[2], 1380 / 1005), 30],
    desk: [L.pc[0], L.pc[1], 430, 470, 40],
  };
  const mixR = (a, b, k) => a.map((v, i) => lerp(v, b[i], k));

  function cursorAt(t, path) {
    // path: [[time, x, y], ...]
    if (t < path[0][0] || t > path[path.length - 1][0]) return null;
    for (let i = 1; i < path.length; i++) {
      if (t <= path[i][0]) {
        const k = E.inOut3((t - path[i - 1][0]) / (path[i][0] - path[i - 1][0]));
        return [lerp(path[i - 1][1], path[i][1], k), lerp(path[i - 1][2], path[i][2], k)];
      }
    }
    return null;
  }
  function drawCursor(t, path, clickAt) {
    const p = cursorAt(t, path);
    if (!p) return;
    const press = clickAt ? Math.sin(Math.PI * prog(t, clickAt, 0.2)) : 0;
    const fade = Math.min(prog(t, path[0][0], 0.2), 1 - prog(t, path[path.length - 1][0] - 0.2, 0.2));
    show(el.cursor, { x: p[0], y: p[1], s: 1 - 0.14 * press, o: fade });
  }
  function ripple(t, t0, x, y) {
    const k = prog(t, t0, 0.6, E.out3);
    if (t < t0 || k >= 1) return;
    show(el.ripple, { x: x - 60, y: y - 60, s: 0.4 + k * 1.2, o: 1 - k });
  }
  const bez = (p, u) => {
    const m = 1 - u;
    return [0, 1].map((i) => m * m * m * p[0][i] + 3 * m * m * u * p[1][i] + 3 * m * u * u * p[2][i] + u * u * u * p[3][i]);
  };

  /* ---------- the frame ---------- */
  function render(t) {
    t = clamp(t, 0, DUR);
    shown.clear();

    // background
    const night = prog(t, B.night - 0.4, 0.8, E.inOut3) * (1 - prog(t, B.end, 0.6));
    el.grid.style.opacity = (0.55 * (1 - night)).toFixed(3);
    if (STYLE === "glass") {
      const ax = lerp(L.pc[0], L.pc[0] - 120, Math.sin(t * 0.25) * 0.5 + 0.5);
      show(el.amb, { x: ax - 700, y: L.pc[1] - 700 + Math.sin(t * 0.4) * 40, o: 1 - night * 0.8 });
    } else {
      const inA = prog(t, 0.25, 0.8, E.outExpo), outA = prog(t, 8.6, 0.5, E.in3);
      if (inA > 0 && outA < 1) {
        show(el.shpA, { x: L.pc[0] - 380 + Math.sin(t * 0.7) * 10, y: L.pc[1] - 420, s: inA * (1 - outA) });
        show(el.shpB, { x: L.pc[0] + 120, y: L.pc[1] + 230 + Math.sin(t * 0.9) * 8, s: prog(t, 0.45, 0.8, E.outExpo) * (1 - outA) });
      }
    }

    // sentence
    lines(el.frags[0], t, 0.45, 3.65);
    lines(el.frags[1], t, 4.25, 8.65);
    lines(el.frags[2], t, 9.3, 16.65);
    lines(el.frags[3], t, 17.3, 29.4);
    lines(el.frags[4], t, 30.4, 34.4);
    if (t > 22.9 && t < 30) {
      const k = prog(t, 23.0, 0.6, E.out5), o = prog(t, 29.0, 0.4, E.in3);
      const fragH = L.fs * 0.92 + 26;
      show(el.cap, { x: L.fx + 6, y: L.fy + fragH + (1 - k) * 24, o: k * (1 - o) });
    }

    if (t > 0.9 && t < 4.1) {             // name the product in the first seconds
      const k = prog(t, 0.95, 0.7, E.out5), o = prog(t, 3.7, 0.3, E.in3);
      const lb = $("#logoLabel"), [lw] = size(lb);
      show(lb, { x: L.pc[0] - lw / 2, y: L.pc[1] + 125 + 34 + (1 - k) * 20, o: k * (1 - o) });
    }
    sMorph(t);
    if (t >= B.sent && t < B.how + 0.6) sChecks(t);
    if (t >= B.how && t < B.night) sOrbit(t);
    if (t >= B.night - 0.4 && t < B.end + 0.2) sNight(t);
    if (t >= B.end) sEnd(t);

    for (const a of actors) if (!shown.has(a)) a.style.visibility = "hidden";
  }

  function sMorph(t) {
    const m = el.morph;
    let rect = R.logo, rot = 0, sc = 1;
    let oLogo = 0, oPill = 0, oWin = 0, oPrompt = 0, oDesk = 0;

    if (t < B.found) {                                  // 1. logo lands
      const k = prog(t, 0.15, 1.1, E.outExpo);
      sc = lerp(0.35, 1, k);
      rot = lerp(-16, -5, k) * (1 - prog(t, 1.3, 1.0, E.inOut3));
      rect = [...R.logo];
      rect[1] += Math.sin(t * 1.6) * 6;
      oLogo = 1;
      if (t < 0.15) return;
    } else if (t < B.filled) {                          // 2. logo -> pill -> window with the real listings
      const k1 = prog(t, 4.0, 0.6, E.inOutQuint);
      const k2 = prog(t, 5.6, 0.85, E.inOutQuint);
      rect = k2 > 0 ? mixR(R.pill, R.win, k2) : mixR(R.logo, R.pill, k1);
      const press = Math.sin(Math.PI * prog(t, 5.35, 0.2));
      sc = 1 - 0.05 * press;
      oLogo = 1 - prog(t, 4.0, 0.25);
      oPill = prog(t, 4.25, 0.3) * (1 - prog(t, 5.6, 0.2));
      oWin = prog(t, 5.9, 0.35);
      rect[1] += lerp(0, -12, prog(t, 6.4, 2.6));
      // push in on the listings hero, then the real listings table
      const push = prog(t, 6.2, 2.0, E.out3);
      el.shotL.style.transform = `scale(${(1 + 0.12 * push).toFixed(4)})`;
      const swap = prog(t, 7.55, 0.4, E.inOut3);
      op(el.shotL, 1 - swap);
      op(el.shotS, swap);
      op(el.shotC, 0);
      el.shotS.style.transform = `translateY(${(-prog(t, 7.6, 1.6, E.out3) * 70).toFixed(2)}px) scale(1.02)`;
      // cursor clicks "Find new listings"
      const [pcx, pcy] = L.pc;
      drawCursor(t, [[4.5, pcx + 420, pcy + 420], [5.2, pcx + 110, pcy + 18], [5.75, pcx + 110, pcy + 18], [6.3, pcx + 360, pcy + 420]], 5.35);
      ripple(t, 5.4, pcx + 100, pcy + 10);
    } else if (t < B.sent) {                            // 3. window -> Claude prompt, typed live
      const k1 = prog(t, 9.0, 0.7, E.inOutQuint);
      const k2 = prog(t, 11.85, 0.65, E.inOutQuint);
      rect = k2 > 0 ? mixR(R.promptS, R.promptL, k2) : mixR(R.win, R.promptS, k1);
      oWin = 1 - prog(t, 9.0, 0.25);
      oPrompt = prog(t, 9.45, 0.3);
      const text = "next batch, top 3 Internshala";
      const n = Math.round(text.length * prog(t, 9.9, 1.55));
      el.typed.textContent = text.slice(0, n);
      el.caret.style.opacity = t < 11.7 && Math.floor(t * 2.6) % 2 === 0 ? "1" : t < 9.9 ? "1" : "0";
      el.input.classList.toggle("sent", t >= 11.7);
      const outT = [12.3, 12.75, 13.0, 13.25, 14.6];
      el.outs.forEach((p, i) => {
        const k = prog(t, outT[i], 0.45, E.out3);
        op(p, k);
        p.style.transform = `translateY(${((1 - k) * 14).toFixed(2)}px)`;
      });
      if (t >= 13.8) {
        const k = prog(t, 13.8, 0.6, E.outExpo), o = prog(t, 16.4, 0.35, E.in3);
        const [tw] = size(el.tok);
        show(el.tok, { x: L.tok[0] + (1 - k) * 60, y: L.tok[1], r: lerp(6, -3, k), s: lerp(0.8, 1, k) * (1 - 0.2 * o), o: k * (1 - o) });
        void tw;
      }
    } else if (t < B.how) {                             // 4. prompt -> the real apply card
      const k = prog(t, 17.0, 0.7, E.inOutQuint);
      rect = mixR(R.promptL, R.card, k);
      oPrompt = 1 - prog(t, 17.0, 0.2);
      oWin = prog(t, 17.35, 0.35);
      op(el.shotL, 0); op(el.shotS, 0); op(el.shotC, 1);
      el.shotC.style.transform = `scale(${(1 + 0.03 * prog(t, 17.4, 4.6)).toFixed(4)})`;
      rot = lerp(0, -1.5, prog(t, 17.4, 1.5, E.out3));
    } else if (t < B.night) {                           // 5. card -> the desk itself, sources orbit
      const k = prog(t, 22.0, 0.8, E.inOutQuint);
      const out = prog(t, 29.2, 0.7, E.in3);
      rect = mixR(R.card, R.desk, k);
      rot = lerp(-1.5, 0, k);
      oWin = 1 - prog(t, 22.0, 0.22);
      oDesk = prog(t, 22.45, 0.35);
      sc = 1 - out;
      rect[1] += Math.sin(t * 1.4) * 6;
      if (out >= 1) return;
    } else return;

    op(el.mLogo, oLogo); op(el.mPill, oPill); op(el.mWin, oWin); op(el.mPrompt, oPrompt); op(el.mDesk, oDesk);
    box(m, rect[0], rect[1], rect[2], rect[3], { r: rot, s: sc, rad: rect[4] });
  }

  function sChecks(t) {
    const [cx, cy, cw] = L.checks;
    const ch = cw / (980 / 555);
    const k = prog(t, 17.5, 0.75, E.outExpo);
    const o = prog(t, 22.0, 0.35, E.in3);
    const co = prog(t, 20.65, 0.4, E.in3);   // the checklist leaves once every box is ticked
    if (co < 1) box(el.checks, cx, cy + (1 - k) * 260 + co * 220, cw, ch, { r: lerp(5, -2, k) + co * 6, o: prog(t, 17.5, 0.2) * (1 - co), rad: 22 });
    ticks.forEach((d, i) => {
      const kk = prog(t, 18.35 + i * 0.22, 0.32, E.outExpo);
      const sz = cw * 0.034;
      Object.assign(d.style, { width: sz + "px", height: sz + "px", top: `calc(${TICK_Y[i] * 100}% - ${sz / 2}px)`, left: `${cw * 0.0735 - sz / 2}px` });
      d.style.transform = `scale(${kk.toFixed(3)})`;
      d.style.opacity = kk > 0 ? "1" : "0";
    });
    // "I applied" on the real card
    const [kx, ky, kw] = L.card;
    const kh = winH(kw, 1380 / 1005);
    const bx = kx - kw / 2 + 0.109 * kw, by = ky - kh / 2 + 46 + 0.915 * (kh - 46);
    drawCursor(t, [[19.7, bx + 380, by + 200], [20.3, bx + 6, by + 4], [20.85, bx + 6, by + 4], [21.4, bx + 620, by + 60]], 20.4);
    ripple(t, 20.45, bx, by);
    if (t >= 20.5) {
      const kk = prog(t, 20.5, 0.45, E.outExpo);
      const [sw, sh] = size(el.stamp);
      show(el.stamp, { x: bx - sw / 2 + 40, y: by - sh / 2, s: lerp(0.5, 1, kk) * (1 - 0.3 * o), r: lerp(-8, -4, kk), o: kk * (1 - o) });
    }
    if (t >= 20.9) {
      const kk = prog(t, 20.9, 0.6, E.outExpo);
      show(el.toast, { x: L.toast[0], y: L.toast[1] + (1 - kk) * 40, o: kk * (1 - o), r: lerp(3, 0, kk) });
    }
  }

  function sOrbit(t) {
    const [cx, cy] = L.pc;
    const [rx, ry] = L.orbit;
    const ring = prog(t, 22.7, 0.8, E.out3) * (1 - prog(t, 29.1, 0.5));
    // ring with eight run marks, one every three hours
    if (ring > 0) {
      const lit = Math.floor(clamp((t - 23.4) / 0.6, 0, 8));
      let dots = "";
      for (let i = 0; i < 8; i++) {
        const a = -Math.PI / 2 + (i / 8) * Math.PI * 2;
        const on = i < lit;
        dots += `<circle cx="${cx + Math.cos(a) * rx}" cy="${cy + Math.sin(a) * ry}" r="${on ? 11 : 9}" fill="${on ? "#F0702F" : "#3A3430"}"/>`;
      }
      el.ring.innerHTML = `<ellipse cx="${cx}" cy="${cy}" rx="${rx}" ry="${ry}" fill="none" stroke="#4A423C" stroke-width="3" stroke-dasharray="4 12" stroke-linecap="round"/>${dots}`;
      show(el.ring, { o: ring });
    }
    const pull = prog(t, 29.0, 0.75, E.in3);
    chips.forEach((c, i) => {
      const t0 = 23.0 + i * 0.13;
      if (t < t0) return;
      const k = prog(t, t0, 0.9, E.outExpo);
      const a = (i / chips.length) * Math.PI * 2 - Math.PI / 2 + 0.35 + (t - 23) * 0.16;
      const rr = k * (1 - pull);
      const [w, h] = size(c);
      const x = cx + Math.cos(a) * rx * rr * 1.02 - w / 2;
      const y = cy + Math.sin(a) * ry * rr * 1.02 - h / 2;
      show(c, { x, y, s: lerp(0.3, 1, k) * (1 - pull * 0.7), o: clamp(k * 3) * (1 - pull) });
    });
  }

  function sNight(t) {
    // stars
    stars.forEach((s) => {
      const on = prog(t, 30.1 + parseFloat(s.dataset.p) * 0.12, 0.6);
      const off = prog(t, B.end - 0.2, 0.6);
      const tw = 0.45 + 0.55 * Math.abs(Math.sin(t * 1.5 + parseFloat(s.dataset.p)));
      if (on > 0) show(s, { x: +s.dataset.x, y: +s.dataset.y, s: +s.dataset.s, o: on * tw * (1 - off) });
    });
    const [mx, my, ms] = L.moon;
    const mk = prog(t, 30.15, 1.2, E.outExpo), mo = prog(t, 34.4, 0.6, E.in3);
    if (mk > 0) {
      el.moon.style.width = el.moon.style.height = ms + "px";
      show(el.moon, { x: mx - ms / 2 + (1 - mk) * 200 + mo * 260, y: my - ms / 2 - (1 - mk) * 260 - mo * 200, r: lerp(40, 0, mk) });
    }
    // paper plane flies to the moon, leaving a dashed trail
    const u = prog(t, 30.8, 1.9, E.inOut3);
    if (u > 0 && t < 34.6) {
      const pts = [];
      for (let i = 0; i <= 60; i++) pts.push(bez(L.plane, (i / 60) * u));
      el.trailPath.setAttribute("d", "M" + pts.map((p) => p.map((v) => v.toFixed(1)).join(" ")).join(" L"));
      show(el.trail, { o: 1 - prog(t, 33.8, 0.6) });
      const p = bez(L.plane, u), q = bez(L.plane, Math.min(1, u + 0.01));
      const ang = (Math.atan2(q[1] - p[1], q[0] - p[0]) * 180) / Math.PI + 22;
      if (u < 1) show(el.plane, { x: p[0] - 55, y: p[1] - 55, r: ang, s: lerp(1.1, 0.45, u) });
    }
    // the count, from the sheet
    if (t >= 31.6) {
      const k = prog(t, 31.6, 0.7, E.outExpo), o = prog(t, 34.4, 0.45, E.in3);
      el.countNum.textContent = String(Math.round(60 * prog(t, 31.8, 1.8, E.out5)));
      show(el.count, { x: L.count[0], y: L.count[1] + (1 - k) * 40 - o * 30, o: k * (1 - o) });
    }
  }

  function sEnd(t) {
    const [cx, my, wy, byy, cy] = L.end;
    const k = prog(t, 35.1, 0.9, E.outExpo);
    const [mw, mh] = [300, 218];
    show(el.mascot, { x: cx - mw / 2, y: my - mh / 2 + Math.sin(t * 1.5) * 4, s: lerp(0.4, 1, k), o: clamp(k * 2) });
    el.mascot.querySelectorAll(".px-z1, .px-z2, .px-z3").forEach((z, i) => {
      const ph = (t * 0.8 + i * 0.33) % 1;
      z.setAttribute("transform", `translate(${(Math.sin(ph * 6.28) * 0.4).toFixed(2)} ${(-ph * 2.2).toFixed(2)})`);
      z.setAttribute("opacity", Math.sin(ph * Math.PI).toFixed(2));
    });
    // a slow pulse ring, like a heartbeat
    const ph = ((t - 35.5) % 1.6) / 1.6;
    if (t > 35.5) show(el.pulse, { x: cx - 130, y: my - 130 + 6, s: 0.9 + ph * 0.9, o: (1 - ph) * 0.8 });
    const wk = prog(t, 35.55, 0.8, E.out5);
    const [ww] = size(el.word);
    show(el.word, { x: cx - ww / 2, y: wy - 75 + (1 - wk) * 50, o: wk });
    const bk = prog(t, 36.0, 0.7, E.out5);
    const [bw] = size(el.by);
    show(el.by, { x: cx - bw / 2, y: byy - 22 + (1 - bk) * 24, o: bk });
    const ck = prog(t, 36.45, 0.8, E.outExpo);
    const [cw, ch] = size(el.cta);
    show(el.cta, { x: cx - cw / 2, y: cy - ch / 2 + (1 - ck) * 30, s: lerp(0.92, 1, ck), o: ck });
  }

  /* ---------- the 15-second cut ----------
     The full timeline is 42 s. By default the video plays a fast 15 s cut: output time is mapped onto the
     42 s timeline with a smooth curve that squeezes holds and transitions but keeps every key moment.
     Add ?long for the full 42 s version. */
  const SHORT = !P.has("long");
  const MAP = [ // [output s, timeline s]
    [0, 0.6], [1.25, 3.55], [1.35, 4.0], [2.4, 6.4], [3.4, 8.9], [3.5, 9.1], [4.6, 11.7], [5.6, 14.0], [6.1, 16.9],
    [7.0, 19.0], [8.0, 21.3], [8.3, 22.4], [9.3, 26.0], [9.6, 29.9], [11.1, 33.7], [11.4, 35.05], [12.2, 36.6], [15.0, 42.0],
  ];
  // monotone cubic (Fritsch-Carlson) so speed changes are smooth and time never runs backwards
  const mx = MAP.map((m) => m[0]), my = MAP.map((m) => m[1]);
  const dk = mx.slice(1).map((x, i) => (my[i + 1] - my[i]) / (x - mx[i]));
  const mk = mx.map((_, i) => (i === 0 ? dk[0] : i === mx.length - 1 ? dk[i - 1] : dk[i - 1] * dk[i] <= 0 ? 0 : (dk[i - 1] + dk[i]) / 2));
  for (let i = 0; i < dk.length; i++) {
    const a = mk[i] / dk[i], b = mk[i + 1] / dk[i], h = a * a + b * b;
    if (h > 9) { const tt = 3 / Math.sqrt(h); mk[i] = tt * a * dk[i]; mk[i + 1] = tt * b * dk[i]; }
  }
  function remap(x) {
    x = clamp(x, mx[0], mx[mx.length - 1]);
    let i = 0;
    while (i < mx.length - 2 && x > mx[i + 1]) i++;
    const hh = mx[i + 1] - mx[i], u = (x - mx[i]) / hh;
    const h00 = 2 * u ** 3 - 3 * u ** 2 + 1, h10 = u ** 3 - 2 * u ** 2 + u, h01 = -2 * u ** 3 + 3 * u ** 2, h11 = u ** 3 - u ** 2;
    return h00 * my[i] + h10 * hh * mk[i] + h01 * my[i + 1] + h11 * hh * mk[i + 1];
  }
  const OUT = SHORT ? 15 : DUR;
  const draw = (x) => render(SHORT ? remap(x) : x);

  /* ---------- preview / export ---------- */
  window.__DUR = OUT; window.__FPS = FPS; window.__W = W; window.__H = H;
  window.seek = window.__render = draw;
  window.__ready = Promise.all([document.fonts.ready, ...$$("img").map((i) => i.decode().catch(() => 0))])
    .then(() => new Promise((r) => requestAnimationFrame(() => r(true))));

  if (P.has("render")) {
    document.body.classList.add("render");
    draw(parseFloat(P.get("t") || "0"));
    return;
  }
  const frame = $("#frame");
  function fit() {
    const s = Math.min(innerWidth / W, (innerHeight - 64) / H);
    frame.style.transform = `scale(${s})`;
    frame.style.margin = `${(H * (s - 1)) / 2}px ${(W * (s - 1)) / 2}px ${(H * (s - 1)) / 2 + 52}px`;
  }
  addEventListener("resize", fit); fit();
  const scrub = $("#scrub"), tc = $("#tc"), play = $("#play");
  let playing = !P.has("t"), t = parseFloat(P.get("t") || "0"), last = performance.now();
  function tick(now) {
    const dt = (now - last) / 1000; last = now;
    if (playing) { t += dt; if (t > OUT + 0.5) t = 0; }
    draw(Math.min(t, OUT));
    scrub.value = String(Math.round((Math.min(t, OUT) / OUT) * 1000));
    tc.textContent = Math.min(t, OUT).toFixed(2) + "s";
    requestAnimationFrame(tick);
  }
  play.textContent = playing ? "Pause" : "Play";
  play.addEventListener("click", () => { playing = !playing; play.textContent = playing ? "Pause" : "Play"; });
  scrub.addEventListener("input", () => { playing = false; play.textContent = "Play"; t = (scrub.value / 1000) * OUT; });
  addEventListener("keydown", (e) => {
    if (e.code === "Space") { e.preventDefault(); play.click(); }
    if (e.code === "ArrowRight") { playing = false; t = Math.min(OUT, t + 1 / FPS); }
    if (e.code === "ArrowLeft") { playing = false; t = Math.max(0, t - 1 / FPS); }
  });
  window.__ready.then(() => { last = performance.now(); requestAnimationFrame(tick); });
})();
