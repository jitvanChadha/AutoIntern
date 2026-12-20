# Hero animation brief

**Summary.** A 10-second loop plays inside the orange-cornered frame on the Listings hero, on PC only. It follows the
reference (a browser window, a cursor with a stacked colour trail, things popping in around it), retold as the app.
The title holds, the frame becomes a browser window, a search finds internship cards, the cursor clicks one, applies,
and the title comes back. It uses the app's own colours and fonts and shows no numbers.

```
Build a 10-second looping animation inside the hero's .frame box of the AutoIntern dashboard (ui/index.html,
ui/style.css), as ui/hero-anim.js plus a CSS section. PC only: at widths under 1000px, or with reduced motion,
it does not run and the static hero shows (the held frame = the title).

Size: the frame box as laid out (about 736 x 330 px at a 1536 px window). Everything is placed from the box's
measured width and height, so it scales with the box.

States (seconds, loop of 10):
- Start / hold, 0-2.0: the hero exactly as now (title, headline, chips).
- Change, 2.0-8.0:
  2.0-2.45 title and headline move up 14px and fade. 2.25 window dots (accent, butter, green) and a glass
  search pill appear at the top. 2.55-3.25 the pill types "intern · Bengaluru · remote" (the only typing).
  3.2-4.3 ten glass internship cards, placed clear of the chips, pop in across the box, staggered. 3.0-4.35 the cursor, with a stacked
  six-colour trail, comes in from the bottom right and settles on one card. 4.5 click, ripple; 4.6-5.2 that
  card grows into a detail card in the centre while the others fade. 5.15-5.65 the cursor moves to Apply;
  5.75 click; the button turns green and reads "Applied ✓"; 5.9-6.4 the real "applied" chip pulses once.
  7.2-7.8 detail card, cursor, pill and dots leave.
- Return, 8.0-8.45: the title and headline come back down. Hold to 10.0. The last frame matches the first.

Fixed text: card titles and sources (Frontend Intern · Greenhouse, Data Analyst Intern · LinkedIn,
Security Engineer Intern · Lever, ML Intern · Hacker News,
Software Developer Intern · Internshala, SOC Analyst Trainee · Himalayas, Full Stack Intern · Wellfound,
Data Science Intern · LinkedIn, Cloud Intern · Ashby, GRC Intern · Jobicy); detail card "Software Developer
Intern", "Bengaluru · Hybrid · via Internshala", tags Python / React / SQL, button "Apply" then "Applied ✓".
No numbers anywhere in the animation (the chips keep the real counts).

Colours and type (from ui/style.css): paper #0B0A09, raise #1C1917, ink #F2EDE6, ink-soft #A8A097,
rule #2A2622, accent #F0702F, accent-deep #F7905C, butter #F3EFA2, stamp #6CC08C, due #E3A33B, risk #F0685A.
Instrument Sans / Instrument Serif, as the page already loads. Cursor trail colours, front to back: ink, butter,
stamp, risk, accent, accent-deep (the reference's cream-then-rainbow stack, in the app's palette).

Banned: glow, bouncing, gradients on text inside the animation, typing anywhere but the search pill, invented numbers.

Build rules: every frame is worked out from the time alone; heroAnim.seek(seconds) draws that moment;
?heroSeek=4.5 in the URL freezes it there for checking. It pauses when the Listings view is hidden.
After the build: capture frames at 1, 2.3, 3.0, 4.0, 4.5, 5.0, 5.8, 6.5, 7.5, 8.3 and 9.5 s and check for
overlap, cut-off text, collisions with the chips, and any word not in this brief. Fix what is real.
No installs, no publishing.
```
