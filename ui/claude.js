/* "Use Claude" page: entrance, scroll-driven story on desktop, small helpers. */
(() => {
  "use strict";
  const body = document.body;
  const view = document.getElementById("view-claude");
  if (!view) return;
  const poster = view.querySelector(".poster");
  const story = view.querySelector(".story");
  const stage = view.querySelector(".stage");
  const steps = [...view.querySelectorAll(".st")];
  const scenes = [...view.querySelectorAll(".scene")];
  const rail = view.querySelector(".rail");
  const num = document.getElementById("cl-n");
  const tok = document.getElementById("cl-tok");
  const title = view.querySelector(".wt");
  const N = steps.length;
  const desktop = matchMedia("(min-width: 960px) and (prefers-reduced-motion: no-preference)");
  let current = -1;

  view.querySelectorAll(".oc").forEach((c, i) => c.style.setProperty("--i", i));

  steps.forEach((s, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.setAttribute("aria-label", `Step ${i + 1}: ${s.querySelector("h3").textContent}`);
    b.addEventListener("click", () => scrollToStep(i));
    rail.appendChild(b);
  });
  const dots = [...rail.children];

  function setStep(i) {
    if (i === current) return;
    current = i;
    const mark = (els) => els.forEach((el, k) => { el.classList.toggle("on", k === i); el.classList.toggle("past", k < i); });
    mark(steps); mark(scenes); mark(dots);
    stage.dataset.step = i;
    num.textContent = String(i + 1).padStart(2, "0");
    const sc = scenes[i];
    tok.textContent = Number(sc.dataset.tok).toLocaleString("en-IN");
    title.textContent = sc.dataset.title;
  }

  function onScroll() {
    if (!desktop.matches || body.dataset.view !== "claude") return;
    const r = story.getBoundingClientRect();
    const total = r.height - innerHeight;
    const p = Math.min(1, Math.max(0, -r.top / total));
    stage.style.setProperty("--p", p.toFixed(4));
    setStep(Math.min(N - 1, Math.floor(p * N)));
  }

  function scrollToStep(i) {
    const top = story.getBoundingClientRect().top + scrollY;
    const total = story.offsetHeight - innerHeight;
    scrollTo({ top: top + ((i + 0.5) / N) * total, behavior: "smooth" });
  }

  let ticking = false;
  addEventListener("scroll", () => {
    if (ticking) return;
    ticking = true;
    requestAnimationFrame(() => { ticking = false; onScroll(); });
  }, { passive: true });
  addEventListener("resize", onScroll);
  desktop.addEventListener("change", () => { current = -1; onScroll(); });

  function liveNumbers() {
    const applied = parseInt(document.querySelector("#chip-done b")?.textContent, 10);
    if (Number.isFinite(applied)) {
      view.querySelector('[data-live="applied"]').textContent = applied;
      view.querySelector('[data-live="applied1"]').textContent = applied + 1;
    }
  }

  // play the poster entrance each time the tab is opened
  new MutationObserver(() => {
    if (body.dataset.view !== "claude") return;
    poster.classList.remove("play");
    void poster.offsetWidth;
    poster.classList.add("play");
    liveNumbers();
    current = -1;
    onScroll();
  }).observe(body, { attributes: true, attributeFilter: ["data-view"] });

  document.getElementById("cl-story").addEventListener("click", () => {
    if (desktop.matches) scrollToStep(0);
    else story.scrollIntoView({ behavior: "smooth" });
  });
  view.querySelectorAll("[data-goto]").forEach((b) => b.addEventListener("click", () => {
    document.querySelector(`.view-tab[data-view="${b.dataset.goto}"]`).click();
    scrollTo({ top: 0 });
  }));
  document.getElementById("cl-copy").addEventListener("click", async (e) => {
    try {
      await navigator.clipboard.writeText(document.getElementById("cl-say").textContent);
      e.target.textContent = "Copied";
      setTimeout(() => (e.target.textContent = "Copy"), 1200);
    } catch { /* clipboard blocked: the text is visible to select */ }
  });
})();
