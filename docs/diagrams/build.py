"""Five 1080 x 1350 explainer slides for AutoIntern, in the style of a "What is MCP?" carousel, on black.
python build.py            -> slide-1.html .. slide-5.html and autointern-slide-1.png .. -5.png (2x)
"""
import base64
import html
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
N = 5
W, H = 1080, 1350

PAPER, CARD, CARD2, RULE, CABLE = "#0B0A09", "#161412", "#1F1C19", "#2E2A26", "#4A433C"
INK, MUTED, SOFT, ACCENT = "#F2EDE6", "#A8A097", "#6F6861", "#F0702F"
CAT = "data:image/png;base64," + base64.b64encode((HERE / "cat.png").read_bytes()).decode()

FONTS = "".join(f"@font-face{{font-family:'{f}';font-weight:{w};src:url(fonts/{n}.woff2) format('woff2')}}" for f, w, n in [
    ("Fraunces", 700, "Fraunces-700"), ("Fraunces", 800, "Fraunces-800"), ("Inter", 400, "Inter-400"), ("Inter", 500, "Inter-500"),
    ("Inter", 600, "Inter-600"), ("Inter", 700, "Inter-700"), ("Geist Mono", 500, "GeistMono-500")])

# ---------- icons: 24-unit monoline glyphs
ICON = {
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3.2 3 14.8 0 18M12 3c-3 3.2-3 14.8 0 18"/>',
    "sheet": '<rect x="3.5" y="4" width="17" height="16" rx="2"/><path d="M3.5 9h17M3.5 14.5h17M9.5 4v16"/>',
    "dash": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 8.5h18"/><rect x="6" y="11.5" width="5" height="5.5" rx="1"/><path d="M13.5 12h4.5M13.5 15h4.5"/>',
    "doc": '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 15.5h6"/>',
    "spark": '<path d="M12 3v18M3 12h18M5.6 5.6l12.8 12.8M18.4 5.6 5.6 18.4"/>',
    "browser": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 8.5h18"/><circle cx="6.2" cy="6.3" r=".6"/><circle cx="8.6" cy="6.3" r=".6"/><circle cx="12" cy="14.2" r="3"/>',
    "mail": '<rect x="3" y="5.5" width="18" height="13" rx="2"/><path d="m3.5 7 8.5 6 8.5-6"/>',
    "clock": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
    "filter": '<path d="M4 5h16l-6 7.5V19l-4-2v-4.5z"/>',
    "star": '<path d="m12 3.5 2.6 5.4 5.9.8-4.3 4.1 1 5.8L12 16.9l-5.2 2.7 1-5.8L3.5 9.7l5.9-.8z"/>',
    "fetch": '<path d="M12 4v11M7.5 10.5 12 15l4.5-4.5M5 19h14"/>',
    "search": '<circle cx="10.5" cy="10.5" r="6"/><path d="m15 15 5 5"/>',
    "check": '<circle cx="12" cy="12" r="9"/><path d="m7.8 12.4 2.8 2.8 5.6-5.8"/>',
    "user": '<circle cx="12" cy="8.5" r="3.8"/><path d="M4.5 20c.8-4 3.8-6 7.5-6s6.7 2 7.5 6"/>',
    "pen": '<path d="M4 20h4L19.5 8.5l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
    "send": '<path d="M3.5 11.5 20.5 4l-7.5 17-2.2-7.3z"/><path d="m10.8 13.7 9.7-9.7"/>',
    "link": '<rect x="3.5" y="3.5" width="17" height="17" rx="3"/><path d="M8 10.5V16M8 7.8v.2M11.5 16v-3.2c0-1.4 1-2.3 2.2-2.3s2.3.9 2.3 2.3V16"/>',
    "lock": '<rect x="5" y="10.5" width="14" height="10" rx="2"/><path d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/>',
    "repeat": '<path d="M4.5 12a7.5 7.5 0 0 1 13-5.1M19.5 12a7.5 7.5 0 0 1-13 5.1"/><path d="M17.8 3.5v3.6h-3.6M6.2 20.5v-3.6h3.6"/>',
}


def icon(name, x, y, s=26, color=INK, box=True):
    g = f'<g transform="translate({x + (11 if box else 0)},{y + (11 if box else 0)}) scale({s / 24})" fill="none" stroke="{color}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">{ICON[name]}</g>'
    return (f'<rect x="{x}" y="{y}" width="{s + 22}" height="{s + 22}" rx="8" fill="{CARD2}" stroke="{RULE}"/>' if box else "") + g


def esc(s):
    return html.escape(s, quote=False)


def card(x, y, w, h, name, sub="", ic=None, accent=False, sub2=""):
    """A node: opaque card, optional icon tile, name in Inter 600, sublabel in Geist Mono."""
    fill = "#1E1510" if accent else CARD
    stroke = ACCENT if accent else RULE
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="{2 if accent else 1.5}"/>']
    tx = x + 20
    lines = 1 + bool(sub) + bool(sub2)
    ty = y + h / 2 - (lines - 1) * 13
    if ic:
        out.append(icon(ic, x + 18, y + h / 2 - 24, color=ACCENT if accent else INK))
        tx = x + 84
    out.append(f'<text x="{tx}" y="{ty + 8}" font-family="Inter" font-weight="600" font-size="23" fill="{INK}">{esc(name)}</text>')
    if sub:
        out.append(f'<text x="{tx}" y="{ty + 35}" font-family="Geist Mono" font-weight="500" font-size="15" fill="{MUTED}">{esc(sub)}</text>')
    if sub2:
        out.append(f'<text x="{tx}" y="{ty + 57}" font-family="Geist Mono" font-weight="500" font-size="15" fill="{MUTED}">{esc(sub2)}</text>')
    return "".join(out)


def path(pts, r=8):
    """Orthogonal polyline with rounded elbows."""
    d = f"M{pts[0][0]},{pts[0][1]}"
    for i in range(1, len(pts) - 1):
        (x0, y0), (x1, y1), (x2, y2) = pts[i - 1], pts[i], pts[i + 1]
        dx0, dy0 = (x1 > x0) - (x1 < x0), (y1 > y0) - (y1 < y0)
        dx1, dy1 = (x2 > x1) - (x2 < x1), (y2 > y1) - (y2 < y1)
        d += f" L{x1 - dx0 * r},{y1 - dy0 * r} Q{x1},{y1} {x1 + dx1 * r},{y1 + dy1 * r}"
    d += f" L{pts[-1][0]},{pts[-1][1]}"
    return d


def cable(pts, accent=False, plugs=True):
    """The reference's cable: a thick wire with a plug at each end."""
    col = ACCENT if accent else CABLE
    out = [f'<path d="{path(pts)}" fill="none" stroke="{col}" stroke-width="3.5" stroke-linecap="round"/>']
    if plugs:
        for (x, y), (px, py) in ((pts[0], pts[1]), (pts[-1], pts[-2])):
            horiz = py == y
            pw, ph = (16, 12) if horiz else (12, 16)
            sx = x - pw / 2 + (pw / 2 * (1 if px > x else -1) if horiz else 0)
            sy = y - ph / 2 + (ph / 2 * (1 if py > y else -1) if not horiz else 0)
            out.append(f'<rect x="{sx}" y="{sy}" width="{pw}" height="{ph}" rx="2.5" fill="#2A2521" stroke="{col}" stroke-width="1.5"/>')
    return "".join(out)


def arrow(pts, accent=False, dashed=False, label=None, lx=None, ly=None):
    col = ACCENT if accent else MUTED
    dash = 'stroke-dasharray="5,4"' if dashed else ""
    mk = "aa" if accent else "am"
    out = [f'<path d="{path(pts)}" fill="none" stroke="{col}" stroke-width="2.2" {dash} marker-end="url(#{mk})"/>']
    if label:
        w = len(label) * 9.6 + 16
        out.append(f'<rect x="{lx - w / 2}" y="{ly - 13}" width="{w}" height="26" rx="3" fill="{PAPER}"/>'
                   f'<text x="{lx}" y="{ly + 5}" text-anchor="middle" font-family="Geist Mono" font-weight="500" font-size="14" letter-spacing=".06em" fill="{ACCENT if accent else MUTED}">{esc(label)}</text>')
    return "".join(out)


MARKERS = (f'<defs><marker id="am" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
           f'<path d="M0,0 L10,5 L0,10 z" fill="{MUTED}"/></marker>'
           f'<marker id="aa" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
           f'<path d="M0,0 L10,5 L0,10 z" fill="{ACCENT}"/></marker></defs>')

# ---------- the app's pixel mascot (from ui/mascot.js), with a heart bubble as in the reference
MASCOT = ["................", "..oooooooooooo..", "..oooooooooooo..", "..ooeooooooeoo..", "..ooeooooooeoo..",
          "oooooooooooooooo", "oooooooooooooooo", "..hhoooooooHHoo.", ".gggggggggHHooo.", ".kkkkkkkkkgsooo.", ".kkkwwkkkkgs.ss.",
          ".kkkkkwkkkg.....", ".dddddddddddd..."]
MCOL = {"o": "#E97A4F", "s": "#B9552F", "e": "#191919", "h": "#F38D5F", "H": "#F38D5F", "k": "#232326", "g": "#3D3D43", "w": "#DADADA", "d": "#121214"}
HEART = ["..rr.rr..", ".rrrrrrr.", ".rrrrrrr.", "..rrrrr..", "...rrr...", "....r...."]


def pixels(rows, cols, px, x0, y0):
    return "".join(f'<rect x="{x0 + c * px}" y="{y0 + r * px}" width="{px + .3}" height="{px + .3}" fill="{cols[ch]}"/>'
                   for r, row in enumerate(rows) for c, ch in enumerate(row) if ch in cols)


def mascot(x, y, px=11):
    bub = (f'<rect x="{x + 96}" y="{y - 118}" width="104" height="84" rx="8" fill="{CARD}" stroke="{INK}" stroke-width="2.5"/>'
           f'<path d="M{x + 116} {y - 35} l-8 22 l26 -22" fill="{CARD}" stroke="{INK}" stroke-width="2.5" stroke-linejoin="round"/>'
           f'<rect x="{x + 112}" y="{y - 37}" width="22" height="5" fill="{CARD}"/>')
    return (bub + pixels(HEART, {"r": ACCENT}, 8, x + 112, y - 100) + pixels(MASCOT, MCOL, px, x, y)
            + f'<ellipse cx="{x + 8 * px}" cy="{y + 13.6 * px}" rx="{8.5 * px}" ry="9" fill="#000" opacity=".55"/>'
            + f'<path d="M{x - 26} {y - 40} l6 -14 l6 14 l14 6 l-14 6 l-6 14 l-6 -14 l-14 -6z" fill="{INK}"/>'
            + f'<path d="M{x - 2} {y - 82} l3 -8 l3 8 l8 3 l-8 3 l-3 8 l-3 -8 l-8 -3z" fill="{SOFT}"/>')


# ---------- the slide frame
def slide(n, title_html, sub, body, diagram_svg, diagram_title, diagram_sub, desc, foot=None, mascot_on=False, body_h=300, h1=96, dy=0):
    tabs = "".join(f'<div class="tab t{i}"></div>' for i in range(3))
    bodyp = "".join(f"<p>{b}</p>" for b in body)
    svg = (f'<svg class="dia" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-labelledby="slide-{n}-title slide-{n}-desc">'
           f'<title id="slide-{n}-title">{esc(diagram_title)}</title><desc id="slide-{n}-desc">{esc(desc)}</desc>{MARKERS}'
           f'{mascot(852, 402) if mascot_on else ""}<g transform="translate(0,{dy})">{diagram_svg}</g></svg>')
    footer = f'<div class="foot">{foot}</div>' if foot else ""
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>AutoIntern, slide {n} of {N}</title>
<style>{FONTS}
*{{box-sizing:border-box;margin:0}} html,body{{background:{PAPER};width:{W}px;height:{H}px;overflow:hidden}}
body{{position:relative;font-family:Inter,sans-serif;color:{INK};-webkit-font-smoothing:antialiased}}
.frame{{position:absolute;left:28px;right:28px;top:70px;bottom:28px;border:2px solid {RULE};border-radius:22px;background:#0E0D0C}}
.tabwrap{{position:absolute;left:52px;top:26px;display:flex;align-items:flex-end;gap:0}}
.tab0{{}} .lab{{height:48px;padding:0 26px;border:2px solid {ACCENT};border-bottom:none;border-radius:12px 12px 0 0;background:{ACCENT};
 color:#140A05;font:700 19px/48px Inter;letter-spacing:.04em}}
.tab{{width:34px;height:40px;border:2px solid {RULE};border-bottom:none;border-radius:10px 10px 0 0;margin-left:-6px}}
.t0{{background:#3A2A20}} .t1{{background:#2A2621}} .t2{{background:#1E1B18}}
.dots{{position:absolute;right:62px;top:100px;display:flex;gap:9px}} .dots i{{width:17px;height:17px;border-radius:50%;border:2px solid {INK}}}
.dots i.on{{background:{ACCENT};border-color:{ACCENT}}}
h1{{position:absolute;left:64px;top:{128 + (96 - h1) * .6}px;font:800 {h1}px/1 Fraunces,serif;letter-spacing:-.02em;color:{INK};white-space:nowrap}}
h1 em{{font-style:normal;color:{ACCENT}}}
.sub{{position:absolute;left:66px;top:244px;font:500 27px/1.2 Inter;color:{MUTED}}}
.body{{position:absolute;left:66px;top:306px;width:{690 if mascot_on else 950}px;font:400 21px/1.45 Inter;color:{INK}}}
.body p{{margin-bottom:14px}} .body b{{font-weight:700}} .body .o{{color:{ACCENT};font-weight:700}}
.rule{{position:absolute;left:62px;right:62px;top:{306 + body_h}px;border-top:2px dashed {RULE}}}
.dt{{position:absolute;left:0;right:0;top:{330 + body_h}px;text-align:center;font:700 34px/1.1 Inter;letter-spacing:-.01em}}
.ds{{position:absolute;left:0;right:0;top:{376 + body_h}px;text-align:center;font:400 20px/1.35 Inter;color:{MUTED}}}
.dia{{position:absolute;left:0;top:0}}
.foot{{position:absolute;left:62px;right:62px;bottom:52px;font:500 17px/1.4 'Geist Mono';color:{MUTED};text-align:center}}
.foot b{{color:{ACCENT};font-weight:500}}
</style></head><body>
<div class="frame"></div>
<div class="tabwrap"><div class="lab">SLIDE {n} / {N}</div>{tabs}</div>
<div class="dots">{''.join(f'<i class="{"on" if i == 3 else ""}"></i>' for i in range(4))}</div>
<h1>{title_html}</h1><div class="sub">{sub}</div><div class="body">{bodyp}</div>
<div class="rule"></div><div class="dt">{diagram_title}</div><div class="ds">{diagram_sub}</div>
{svg}{footer}
</body></html>"""


# =============== slide 1: what is AutoIntern, and the hub of connections
def s1():
    d = []
    hx, hy, hw, hh = 395, 905, 290, 306          # the hub
    L, R, CW, CH = 62, 723, 295, 86
    rows = [905, 1015, 1125]
    top, bot = (540 - 160, 780), (540 - 160, 1200)
    left = [("Excel sheet", "one tab per role", "sheet"), ("Dashboard", "Listings, Apply, Setup", "dash"), ("Your files", "resumes + answers", "doc")]
    right = [("Claude", "applies with your OK", "spark"), ("Chrome", "your own logins", "browser"), ("Gmail", "drafts, 9 AM send", "mail")]
    # cables first, so they sit behind the cards
    d.append(cable([(540, 780 + 84), (540, hy)], accent=True))
    for i, y in enumerate(rows):
        cy = y + CH / 2
        d.append(cable([(L + CW, cy), (hx, cy)]))
        d.append(cable([(hx + hw, cy), (R, cy)], accent=(i == 0)))
    d.append(cable([(540, hy + hh), (540, 1250)]))
    d.append(card(top[0], 780, 320, 84, "Job sources", "30 sites and portals", "globe"))
    for (n, s, ic), y in zip(left, rows):
        d.append(card(L, y, CW, CH, n, s, ic))
    for (n, s, ic), y in zip(right, rows):
        d.append(card(R, y, CW, CH, n, s, ic))
    d.append(card(bot[0], 1250, 320, 84, "Task Scheduler", "runs it while you sleep", "clock"))
    # hub
    d.append(f'<rect x="{hx}" y="{hy}" width="{hw}" height="{hh}" rx="10" fill="#1E1510" stroke="{ACCENT}" stroke-width="2.5"/>'
             f'<image href="{CAT}" x="{540 - 44}" y="{hy + 54}" width="88" height="88" preserveAspectRatio="xMidYMid slice" clip-path="inset(0 round 20px)"/>'
             f'<text x="540" y="{hy + 186}" text-anchor="middle" font-family="Fraunces" font-weight="800" font-size="40" fill="{INK}">AutoIntern</text>'
             f'<text x="540" y="{hy + 218}" text-anchor="middle" font-family="Geist Mono" font-weight="500" font-size="15" fill="{ACCENT}">YOUR INTERNSHIP DESK</text>'
             f'<rect x="{540 - 34}" y="{hy + 238}" width="68" height="18" rx="9" fill="none" stroke="{SOFT}" stroke-width="2"/>'
             f'<rect x="{540 - 22}" y="{hy + 244}" width="44" height="6" rx="3" fill="{SOFT}"/>')
    body = ["<b>Think of it like a job desk that never sleeps.</b>",
            "<b>Before AutoIntern:</b> ten tabs, five job sites, a spreadsheet you forget to update, and roles that close before you see them.",
            "<b>After AutoIntern:</b> every source feeds one sheet, Claude applies with your OK, and recruiter emails go out at 9 AM.",
            "<span class='o'>30 sources, 184 listings, 96 applications</span> in its first week. Here is how the parts connect."]
    return slide(1, "What is <em>AutoIntern</em>?", "AutoIntern = internships on autopilot", body, "".join(d),
                 "One desk. Every connection.", "Each part does one job and hands its result to the next.",
                 "AutoIntern in the centre, wired to job sources, the Excel sheet, the dashboard, your files, Claude, Chrome, Gmail and Task Scheduler.",
                 mascot_on=True, body_h=318, dy=-52)


# =============== slide 2: where the listings come from
def s2():
    d = []
    # sources box with six tags
    bx, by, bw, bh = 90, 560, 900, 212
    tags = ["Internshala", "LinkedIn", "Wellfound", "Hacker News", "3 remote boards", "23 career portals"]
    steps = [("Fetch", "robots.txt checked, polite pauses", "fetch", 812, False),
             ("Filter", "paid, your city or remote, right role", "filter", 924, False),
             ("Score fit", "posting skills vs your resume", "star", 1036, False),
             ("Excel sheet", "one tab per role, newest first", "sheet", 1148, True)]
    for (_, _, _, y, _), nxt in zip(steps, steps[1:]):
        d.append(arrow([(540, y + 92), (540, nxt[3])], accent=nxt[4]))
    d.append(arrow([(540, by + bh), (540, 812)]))
    # re-check loop: sheet back to fetch on the right
    d.append(arrow([(780, 1194), (880, 1194), (880, 858), (780, 858)], dashed=True, label="DAILY RE-CHECK", lx=880, ly=1026))
    # left notes: what filter drops
    d.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" rx="10" fill="{CARD}" stroke="{RULE}" stroke-width="1.5"/>')
    d.append(icon("globe", bx + 22, by + 20))
    d.append(f'<text x="{bx + 88}" y="{by + 52}" font-family="Inter" font-weight="600" font-size="23" fill="{INK}">Job sources</text>'
             f'<text x="{bx + 88}" y="{by + 79}" font-family="Geist Mono" font-weight="500" font-size="15" fill="{MUTED}">checked every 3 hours, day and night</text>')
    tx, ty = bx + 24, by + 108
    for t in tags:
        w = len(t) * 10.6 + 34
        if tx + w > bx + bw - 20:
            tx, ty = bx + 24, ty + 48
        d.append(f'<rect x="{tx}" y="{ty}" width="{w}" height="38" rx="6" fill="{CARD2}" stroke="{RULE}"/>'
                 f'<text x="{tx + w / 2}" y="{ty + 25}" text-anchor="middle" font-family="Inter" font-weight="500" font-size="17" fill="{INK}">{t}</text>')
        tx += w + 12
    for n, s, ic, y, acc in steps:
        d.append(card(300, y, 480, 92, n, s, ic, accent=acc))
    d.append(f'<text x="96" y="950" font-family="Geist Mono" font-weight="500" font-size="15" fill="{MUTED}">DROPPED</text>'
             + "".join(f'<text x="96" y="{977 + i * 24}" font-family="Inter" font-weight="500" font-size="17" fill="{SOFT}">{t}</text>'
                       for i, t in enumerate(["fees", "PRO-only", "closed", "duplicates", "re-posts"])))
    body = ["<b>Every 3 hours, by itself.</b> AutoIntern reads each source, keeps only the internships worth your time and files them into one sheet per role.",
            "<b>Nothing is scraped rudely:</b> every site's robots.txt is respected, and LinkedIn is only read through your own browser or its alert emails."]
    return slide(2, "Where <em>listings</em> come from", "Find it once, never miss it", body, "".join(d),
                 "From 30 sources to one sheet.", "", "Job sources feed a fetch, filter and fit-score pipeline into the Excel sheet, re-checked daily.",
                 foot="Week one: <b>66 listings added</b>, <b>34 expired removed</b>, <b>27 flagged</b> for fees or mass posting", body_h=196, h1=80, dy=22)


# =============== slide 3: how applying works
def s3():
    d = []
    sheet = (390, 590, 300, 84)
    lx, rx, cw = 80, 600, 400
    d.append(arrow([(470, 674), (470, 706), (280, 706), (280, 740)]))
    d.append(arrow([(610, 674), (610, 706), (800, 706), (800, 740)]))
    d.append(arrow([(280, 832), (280, 960)]))
    d.append(arrow([(800, 832), (800, 884)], accent=True))
    d.append(arrow([(800, 976), (800, 1028)], accent=True))
    d.append(arrow([(280, 1052), (280, 1190), (420, 1190)]))
    d.append(arrow([(800, 1120), (800, 1190), (660, 1190)]))
    d.append(card(*sheet, "Excel sheet", "best fit, closing soon", "sheet"))
    d.append(f'<text x="280" y="726" text-anchor="middle" font-family="Geist Mono" font-size="14" fill="{MUTED}" letter-spacing=".06em"> </text>')
    d.append(card(lx, 740, cw, 92, "Dashboard: Apply", "key points, resume, answers", "dash"))
    d.append(card(lx, 960, cw, 92, "You apply on the site", "with a before-you-send checklist", "user"))
    d.append(card(rx, 740, cw, 92, "Claude: \u201cnext batch\u201d", "proposes 5 to 8, best first", "spark"))
    d.append(card(rx, 884, cw, 92, "Your OK", "on the batch and every answer", "check", accent=True))
    d.append(card(rx, 1028, cw, 92, "Chrome fills the form", "uploads resume, saved answers", "browser"))
    d.append(card(420, 1144, 240, 92, "Applied", "marked in the sheet", None))
    for x, t in ((lx + cw / 2, "BY HAND"), (rx + cw / 2, "WITH CLAUDE")):
        w = len(t) * 9.6 + 18
        d.append(f'<rect x="{x - w / 2}" y="{706 - 13}" width="{w}" height="26" rx="3" fill="{PAPER}"/>'
                 f'<text x="{x}" y="{706 + 5}" text-anchor="middle" font-family="Geist Mono" font-weight="500" font-size="14" letter-spacing=".06em" fill="{ACCENT if "CLAUDE" in t else MUTED}">{t}</text>')
    body = ["<b>Two ways in, one rule:</b> nothing is submitted until you have seen it and said yes.",
            "<b>By hand</b>, the dashboard gives you one listing at a time with the right resume and your saved answers to copy. <b>With Claude</b>, it does the clicking in your Chrome, one application at a time, and never pays, types passwords or invents experience."]
    return slide(3, "How <em>applying</em> works", "Claude does the clicking, you make the calls", body, "".join(d),
                 "Two ways in. One rule.", "Both end with the listing marked applied in your sheet.", "From the sheet, applications go by hand through the dashboard or with Claude in Chrome after your OK, and end marked applied.",
                 foot="<b>96 applications</b> in week one, <b>13 skipped</b> on purpose", body_h=170, dy=24)


# =============== slide 4: how outreach works
def s4():
    d = []
    cw = 420
    d.append(arrow([(540, 652), (540, 690)]))
    d.append(arrow([(470, 782), (470, 812), (290, 812), (290, 846)], label="FOUND", lx=380, ly=812))
    d.append(arrow([(610, 782), (610, 812), (790, 812), (790, 846)], label="NONE", lx=700, ly=812))
    for x in (290, 790):
        d.append(arrow([(x, 938), (x, 968)]))
        d.append(arrow([(x, 1060), (x, 1090)], accent=True))
    d.append(card(390, 568, 300, 84, "Marked applied", "the trigger", "check"))
    d.append(card(330, 690, 420, 92, "Find a public address", "posting, then company site", "search"))
    d.append(card(80, 846, cw, 92, "Draft the email", "2 real wins + role resume", "pen"))
    d.append(card(80, 968, cw, 92, "Saved in Gmail Drafts", "edit it there if you like", "mail"))
    d.append(card(80, 1090, cw, 92, "You approve", "it goes out at 9:00 AM IST", "send", accent=True))
    d.append(card(580, 846, cw, 92, "Pick one employee", "on LinkedIn, alumni first", "link"))
    d.append(card(580, 968, cw, 92, "Write a referral note", "200 characters, your resume after", "pen"))
    d.append(card(580, 1090, cw, 92, "You OK the request", "sent from your Chrome", "user", accent=True))
    body = ["<b>After every application</b>, AutoIntern looks for a public hiring address on the posting and the company's own website, and writes a short email from your real projects.",
            "<b>No address?</b> It asks one employee for a referral instead. It never guesses emails, and never messages more than one person per company."]
    return slide(4, "How <em>outreach</em> works", "From applications to connections", body, "".join(d),
                 "One message per company.", "Found an address? An email. No address? A referral.", "After an application, a public recruiter address leads to an approved 9 AM email; no address leads to one LinkedIn referral request after your OK.",
                 foot="Every message is shown to you first. <b>9 recruiter emails</b> sent in week one", body_h=170, dy=44)


# =============== slide 5: how it keeps running
def s5():
    d = []
    A, B, C, D, E = (80, 640), (700, 640), (700, 820), (700, 1000), (80, 1000)
    cw, ch = 300, 92
    d.append(arrow([(380, 686), (700, 686)], accent=True))
    d.append(arrow([(850, 732), (850, 820)]))
    d.append(arrow([(850, 912), (850, 1000)]))
    d.append(arrow([(700, 1046), (380, 1046)]))
    d.append(arrow([(230, 1000), (230, 732)], dashed=True, label="NEXT DAY", lx=230, ly=866))
    d.append(card(*A, cw, ch, "Refresh", "every 3 hours from 9 AM", "repeat", accent=True))
    d.append(card(*B, cw, ch, "Sheet updated", "new in, closed out", "sheet"))
    d.append(card(*C, cw, ch, "You apply", "dashboard or Claude", "user"))
    d.append(card(*D, cw, ch, "Drafts approved", "emails queued", "pen"))
    d.append(card(*E, cw, ch, "Mail at 9 AM", "approved emails sent", "mail"))
    d.append(f'<rect x="420" y="790" width="240" height="150" rx="10" fill="{CARD}" stroke="{RULE}" stroke-width="1.5" stroke-dasharray="5,4"/>')
    d.append(icon("clock", 516, 806))
    d.append(f'<text x="540" y="890" text-anchor="middle" font-family="Inter" font-weight="600" font-size="21" fill="{INK}">Task Scheduler</text>'
             f'<text x="540" y="916" text-anchor="middle" font-family="Geist Mono" font-weight="500" font-size="14" fill="{MUTED}">3 tasks, no window</text>')
    # privacy strip
    d.append(f'<rect x="80" y="1140" width="920" height="96" rx="10" fill="{CARD}" stroke="{RULE}" stroke-width="1.5"/>')
    d.append(icon("lock", 100, 1164))
    d.append(f'<text x="166" y="1182" font-family="Inter" font-weight="600" font-size="21" fill="{INK}">Stays on your computer</text>'
             f'<text x="166" y="1210" font-family="Geist Mono" font-weight="500" font-size="15" fill="{MUTED}">sheet, answers, Gmail login and drafts never leave it</text>')
    body = ["<b>Three Windows tasks keep it alive:</b> the refresh every 3 hours, the mail run at 9 AM India time, and the dashboard at login, restarted if it stops.",
            "<b>It catches up</b> after sleep or a dead battery, re-checks every open listing once a day, and is backed by 81 automated tests."]
    return slide(5, "How it <em>keeps going</em>", "Set it up once, it runs every day", body, "".join(d),
                 "A loop that runs every day.", "Task Scheduler starts each step on time.", "A daily loop: refresh, sheet updated, you apply, drafts approved, mail at 9 AM, run by Task Scheduler, with all data kept locally.",
                 foot="github.com/jitvanChadha/AutoIntern", body_h=170, dy=10)


if __name__ == "__main__":
    import sys
    from playwright.sync_api import sync_playwright
    pages = [s1(), s2(), s3(), s4(), s5()]
    for i, h in enumerate(pages, 1):
        (HERE / f"slide-{i}.html").write_text(h, encoding="utf-8")
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome")
        pg = b.new_page(viewport={"width": W, "height": H}, device_scale_factor=float(sys.argv[1]) if len(sys.argv) > 1 else 2)
        for i in range(1, N + 1):
            pg.goto((HERE / f"slide-{i}.html").as_uri())
            pg.evaluate("document.fonts.ready")
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(HERE / f"autointern-slide-{i}.png"))
            print("wrote", f"autointern-slide-{i}.png")
        b.close()
