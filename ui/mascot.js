/* The mascot, drawn in code: pixel grids turned into SVG rects, animated with CSS (see claude.css, "mascot").
   Use: <span class="mascot" data-kind="laptop"></span> or data-kind="music". */
(() => {
  "use strict";
  const COLORS = {
    o: "#E97A4F", s: "#B9552F", e: "#191919", E: "#191919",
    h: "#F38D5F", H: "#F38D5F",
    k: "#232326", g: "#3D3D43", w: "#DADADA", d: "#121214",
    b: "#1C3A7C", L: "#E6E1D8", c: "#3B6DC4",
    1: "#F2C94C", 2: "#F2C94C", 3: "#F2C94C",
    n: "#7F8FCB", N: "#5A69A6", W: "#F2EEE6", P: "#F2EEE6",
    4: "#9AA0D8", 5: "#9AA0D8", 6: "#9AA0D8",
  };
  // which characters animate on their own
  const GROUP = { e: "m-eyes", h: "m-hl", H: "m-hr", w: "m-logo", 1: "m-note n1", 2: "m-note n2", 3: "m-note n3",
                  4: "m-z z1", 5: "m-z z2", 6: "m-z z3", n: "m-cap", N: "m-cap", W: "m-cap", P: "m-cap" };

  const ART = {
    sleep: {
      top: 0,
      rows: [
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
      ],
    },
    laptop: {
      top: 0,
      rows: [
        "................",
        "..oooooooooooo..",
        "..oooooooooooo..",
        "..ooeooooooeoo..",
        "..ooeooooooeoo..",
        "oooooooooooooooo",
        "oooooooooooooooo",
        "..hhoooooooHHoo.",
        ".gggggggggHHooo.",
        ".kkkkkkkkkgsooo.",
        ".kkkwwkkkkgs.ss.",
        ".kkkkkwkkkg.....",
        ".dddddddddddd...",
      ],
    },
    music: {
      top: -4,
      rows: [
        "......11........",
        "......1.1....2..",
        ".....11.........",
        ".....11....3....",
        "...bbbbbbbbbb...",
        "..bLLLLLLLLLLb..",
        ".bbooooooooooob.",
        ".ccoooooooooocc.",
        ".ccooEEooEEoocc.",
        ".ccoooooooooocc.",
        "occoooooooooocco",
        "oooooooooooooooo",
        ".oooooooooooooo.",
        "..oooooooooooo..",
        "..oo.oo..oo.oo..",
        "..ss.ss..ss.ss..",
      ],
    },
  };

  function svg(kind) {
    const art = ART[kind] || ART.laptop;
    const w = art.rows[0].length, h = art.rows.length;
    const groups = {};
    art.rows.forEach((row, y) => {
      let x = 0;
      while (x < row.length) {
        const ch = row[x];
        if (ch === ".") { x++; continue; }
        let run = 1;
        while (row[x + run] === ch) run++;
        const g = GROUP[ch] || "m-base";
        (groups[g] = groups[g] || []).push(`<rect x="${x}" y="${y + art.top}" width="${run}" height="1" fill="${COLORS[ch]}"/>`);
        x += run;
      }
    });
    const order = ["m-base", ...Object.keys(groups).filter((g) => g !== "m-base")];
    const body = order.filter((g) => groups[g]).map((g) => `<g class="${g}">${groups[g].join("")}</g>`).join("");
    return `<svg viewBox="0 ${art.top} ${w} ${h}" xmlns="http://www.w3.org/2000/svg" shape-rendering="crispEdges" aria-hidden="true" focusable="false">${body}</svg>`;
  }

  document.querySelectorAll(".mascot[data-kind]").forEach((el) => { el.innerHTML = svg(el.dataset.kind); });
  window.drawMascot = svg;
})();
