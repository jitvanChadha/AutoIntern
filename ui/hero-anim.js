/* Hero animation: a 10-second loop inside the Listings hero frame (PC only). The frame becomes a browser window,
   a search finds internship cards, the cursor clicks one and applies, and the title comes back.
   Every frame is worked out from the time alone: heroAnim.seek(seconds) draws that moment.
   ?heroSeek=4.5 in the URL freezes it there. See docs/hero-animation-brief.md. */
(() => {
  const LOOP = 10;
  const stage = document.getElementById("hero-stage");
  const copy = document.getElementById("frame-copy");
  const chipDone = document.getElementById("chip-done");
  if (!stage || !copy) return;

  const C = { ink: "#F2EDE6", butter: "#F3EFA2", stamp: "#6CC08C", risk: "#F0685A", accent: "#F0702F",
              deep: "#F7905C", due: "#E3A33B" };
  const QUERY = "intern · Bengaluru · remote";
  // [title, source, colour, centre x, centre y] as fractions of the frame; index 5 is the one the cursor picks
  const CARDS = [
    ["Frontend Intern", "Greenhouse", C.accent, .22, .37], ["Data Analyst Intern", "LinkedIn", C.butter, .46, .37],
    ["Security Engineer Intern", "Lever", C.stamp, .70, .37],
    ["ML Intern", "Hacker News", C.deep, .20, .61], ["Software Developer Intern", "Internshala", C.accent, .43, .61],
    ["SOC Analyst Trainee", "Himalayas", C.risk, .66, .61], ["Full Stack Intern", "Wellfound", C.butter, .88, .61],
    ["Data Science Intern", "LinkedIn", C.stamp, .30, .85], ["Cloud Intern", "Ashby", C.deep, .54, .85],
    ["GRC Intern", "Jobicy", C.due, .78, .85]];
  const TARGET = 4;
  const POP_ORDER = [4, 2, 8, 0, 6, 3, 9, 1, 5, 7];               // scattered, like the reference's eyes
  const TRAIL = [C.ink, C.butter, C.stamp, C.risk, C.accent, C.deep]; // front to back
  const ARROW = "M0 0 L0 22 L5.6 17 L9.4 26.2 L13 24.6 L9.3 15.6 L16.6 15.6 Z";

  // ---------- build the pieces once
  const el = (cls, html = "") => { const d = document.createElement("div"); d.className = cls; d.innerHTML = html; stage.appendChild(d); return d; };
  const dots = el("ha-dots", `<i style="background:${C.accent}"></i><i style="background:${C.butter}"></i><i style="background:${C.stamp}"></i>`);
  const search = el("ha-search", `<svg viewBox="0 0 16 16"><circle cx="7" cy="7" r="5"/><path d="M11 11l3.5 3.5"/></svg><span></span><i class="ha-caret"></i>`);
  const typed = search.querySelector("span"), caret = search.querySelector(".ha-caret");
  const cards = CARDS.map(([t, s, c]) => { const d = el("ha-card", `<b>${t}</b><span>${s}</span>`); d.style.setProperty("--c", c); return d; });
  const detail = el("ha-detail", `<b>Software Developer Intern</b><span class="meta">Bengaluru · Hybrid · via Internshala</span>
    <span class="tags"><i>Python</i><i>React</i><i>SQL</i></span><span class="ha-apply">Apply</span>`);
  const apply = detail.querySelector(".ha-apply");
  const ripple = el("ha-ripple");
  const cursor = el("ha-cursor", TRAIL.slice().reverse().map(c => `<svg viewBox="0 0 17 27"><path d="${ARROW}" fill="${c}"/></svg>`).join(""));
  const arrows = [...cursor.querySelectorAll("svg")].reverse();     // arrows[0] is the front one

  // ---------- helpers
  const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
  const seg = (t, a, b) => clamp((t - a) / (b - a));
  const ease = p => p < .5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2;   // in-out cubic
  const out = p => 1 - Math.pow(1 - p, 3);                                       // ease-out cubic
  const lerp = (a, b, p) => a + (b - a) * p;
  const pulse = (t, a, len) => { const p = seg(t, a, a + len); return p > 0 && p < 1 ? Math.sin(Math.PI * p) : 0; };
  const put = (node, x, y, o, s = 1) => {
    node.style.opacity = o;
    node.style.transform = `translate(${x}px, ${y}px) scale(${s})`;
  };

  let W = 0, H = 0, CW = 150, CH = 46, CHS = [], sized = false;
  const box = stage.parentElement;                 // the frame: measurable even while the stage is hidden
  const measure = () => { W = box.clientWidth; H = box.clientHeight; sized = false; };
  const sizeCards = () => {                        // card size needs the stage shown, so read it on first use
    if (sized || !stage.classList.contains("on")) return;
    CW = cards[0].offsetWidth || 150; CHS = cards.map(c => c.offsetHeight || 46); CH = CHS[TARGET]; sized = true;
  };

  // the detail card's resting box, and the Apply button's centre (in frame pixels)
  const DW = 320, DH = 150;
  const detailBox = () => ({ x: W * .5 - DW / 2, y: Math.max(52, H * .6 - DH / 2) });
  const applyAt = () => { const d = detailBox(); return { x: d.x + DW - 16 - 52, y: d.y + DH - 16 - 16 }; };
  const cardAt = i => ({ x: W * CARDS[i][3], y: H * CARDS[i][4] });

  // cursor path: [time, x, y] keyframes, eased between each pair; tip position in frame pixels
  const path = () => {
    const tc = cardAt(TARGET), ap = applyAt();
    return [[2.9, W * 1.06, H * 1.12], [3.8, W * .78, H * .74], [4.35, tc.x + 8, tc.y + 6], [4.6, tc.x + 8, tc.y + 6],
            [5.15, W * .5 + 4, H * .6 + 8], [5.65, ap.x + 6, ap.y + 4], [6.1, ap.x + 6, ap.y + 4],
            [7.2, ap.x + 30, ap.y + 22], [7.85, W * 1.08, H * 1.18]];
  };
  const tipAt = (t, P) => {
    if (t <= P[0][0]) return { x: P[0][1], y: P[0][2] };
    for (let i = 1; i < P.length; i++) {
      if (t <= P[i][0]) { const p = ease(seg(t, P[i - 1][0], P[i][0])); return { x: lerp(P[i - 1][1], P[i][1], p), y: lerp(P[i - 1][2], P[i][2], p) }; }
    }
    const L = P[P.length - 1]; return { x: L[1], y: L[2] };
  };

  // ---------- draw one moment
  function seek(time) {
    const t = ((time % LOOP) + LOOP) % LOOP;
    if (!W) measure();
    const active = t > 1.95 && t < 8.5;
    stage.classList.toggle("on", active);
    sizeCards();

    // title and headline: out 2.0-2.45, back 8.0-8.45
    const gone = ease(seg(t, 2.0, 2.45)) * (1 - ease(seg(t, 8.0, 8.45)));
    copy.style.opacity = 1 - gone;
    copy.style.transform = `translateY(${-14 * gone}px)`;
    copy.style.visibility = gone > .99 ? "hidden" : "";

    // window chrome: dots and the search pill
    const chrome = out(seg(t, 2.25, 2.55)) * (1 - ease(seg(t, 7.5, 7.8)));
    put(dots, 16, 16, chrome);
    const sw = search.offsetWidth || 240;
    put(search, W / 2 - sw / 2, 12 + 6 * (1 - chrome), chrome);
    const n = Math.round(QUERY.length * seg(t, 2.55, 3.25));
    if (typed.textContent.length !== n) typed.textContent = QUERY.slice(0, n);
    caret.style.opacity = (t > 3.25 && Math.floor(t * 2.4) % 2) ? 0 : 1;

    // cards pop in 3.2-4.3, the others fade as the picked one grows 4.6-5.1
    const fadeOthers = 1 - ease(seg(t, 4.6, 5.1));
    const leaveAll = 1 - ease(seg(t, 7.2, 7.6));
    const hot = t > 4.35 && t < 4.75;
    cards.forEach((card, i) => {
      const k = POP_ORDER.indexOf(i), p = out(seg(t, 3.2 + k * .09, 3.2 + k * .09 + .26));
      const c = cardAt(i);
      let o = p, s = .72 + .28 * p;
      if (i === TARGET) { o *= t < 4.62 ? 1 : 0; s *= 1 + .04 * seg(t, 4.3, 4.45) * (1 - seg(t, 4.5, 4.6)); }
      else { o *= fadeOthers * (t > 4.3 && t < 4.7 ? lerp(1, .55, seg(t, 4.3, 4.45)) : 1); s *= lerp(1, .94, 1 - fadeOthers); }
      card.classList.toggle("hot", i === TARGET && hot);
      put(card, c.x - CW / 2, c.y - (CHS[i] || CH) / 2, o * leaveAll, s);
    });

    // detail card: grows from the picked card 4.6-5.2, holds, leaves 7.2-7.6
    const grow = ease(seg(t, 4.6, 5.2)), tc = cardAt(TARGET), d = detailBox();
    const sx = lerp(CW / DW, 1, grow), x = lerp(tc.x - CW / 2, d.x, grow), y = lerp(tc.y - CH / 2, d.y, grow);
    const leave = ease(seg(t, 7.2, 7.6));
    detail.style.opacity = t < 4.6 ? 0 : (1 - leave);
    detail.style.transform = `translate(${x}px, ${y + 10 * leave}px) scale(${sx * (1 - .06 * leave)})`;
    const applied = t >= 5.8;
    if (apply.classList.contains("done") !== applied) {
      apply.classList.toggle("done", applied);
      apply.textContent = applied ? "Applied ✓" : "Apply";
    }

    // the real "applied" chip outside the frame answers once
    if (chipDone) chipDone.style.transform = `scale(${1 + .08 * pulse(t, 5.9, .5)})`;

    // clicks: ripples at 4.5 (card) and 5.75 (Apply)
    const tcp = path(), ap = applyAt();
    const r1 = seg(t, 4.5, 4.95), r2 = seg(t, 5.75, 6.2);
    if (r1 > 0 && r1 < 1) put(ripple, tc.x, tc.y, .9 * (1 - r1), .3 + .9 * out(r1));
    else if (r2 > 0 && r2 < 1) put(ripple, ap.x, ap.y, .9 * (1 - r2), .3 + .9 * out(r2));
    else ripple.style.opacity = 0;

    // cursor with its stacked colour trail: each copy lags a little and sits a little further down-right
    const press = 1 - .12 * (pulse(t, 4.45, .2) + pulse(t, 5.7, .2));
    const shown = t > 2.9 && t < 7.9 ? 1 : 0;
    cursor.style.opacity = shown;
    arrows.forEach((a, i) => {
      const p = tipAt(t - i * .035, tcp);
      a.style.transform = `translate(${p.x + i * 6}px, ${p.y + i * 7.5}px) scale(${press})`;
      a.style.transformOrigin = "0 0";
    });
    cursor.style.transform = "none";
  }

  // ---------- play only on wide screens, with motion allowed, while the Listings hero is showing
  const still = new URLSearchParams(location.search).get("heroSeek");
  const reduce = matchMedia("(prefers-reduced-motion: reduce)");
  const wide = matchMedia("(min-width: 1000px)");
  let raf = 0, t0 = 0;
  const visible = () => stage.offsetParent !== null || document.body.dataset.view === "listings";
  const frame = now => {
    raf = requestAnimationFrame(frame);
    if (!visible()) return;
    if (!t0) t0 = now;
    seek((now - t0) / 1000);
  };
  const reset = () => { cancelAnimationFrame(raf); raf = 0; t0 = 0; seek(0); stage.classList.remove("on"); if (chipDone) chipDone.style.transform = ""; };
  const decide = () => {
    measure();
    if (still !== null) { cancelAnimationFrame(raf); raf = 0; seek(parseFloat(still) || 0); return; }
    if (reduce.matches || !wide.matches) { reset(); return; }
    if (!raf) raf = requestAnimationFrame(frame);
  };
  new ResizeObserver(measure).observe(box);
  reduce.addEventListener("change", decide);
  wide.addEventListener("change", decide);
  window.heroAnim = { seek: s => { cancelAnimationFrame(raf); raf = 0; measure(); seek(s); }, play: () => { t0 = 0; decide(); }, LOOP };
  (document.fonts ? document.fonts.ready : Promise.resolve()).then(decide);
})();
