"""The Setup page's model: turns config.json into a simple view (cities, roles, categories, title words, skills,
resume) and a saved view back into config.json. Pure functions, no I/O except checking a resume file exists."""
import copy
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent

# City names people type -> the spelling Internshala uses in its page addresses
CITY_SLUG = {"bengaluru": "bangalore", "gurugram": "gurgaon", "new delhi": "delhi", "navi mumbai": "navi-mumbai",
             "trivandrum": "thiruvananthapuram", "calcutta": "kolkata", "bombay": "mumbai", "madras": "chennai"}
REMOTE_WORDS = ["work from home", "remote"]

# Starting points for "Add a role". Categories are Internshala's own (checked against the live site).
PRESETS = [
    {"name": "Software Developer", "categories": ["software-development", "web-development", "full-stack-development"],
     "title_words": ["software", "developer", "full stack", "front end", "back end", "web dev", "sde", "engineer"],
     "skills": ["python", "javascript", "react", "node", "sql", "git"]},
    {"name": "Data Analyst", "categories": ["data-analytics", "data-science"],
     "title_words": ["data", "analyst", "analytics", "business intelligence", "power bi", "tableau"],
     "skills": ["python", "sql", "excel", "statistics", "power bi", "tableau"]},
    {"name": "Cybersecurity", "categories": ["cyber-security"],
     "title_words": ["security", "cyber", "soc", "threat", "vapt", "penetration"],
     "skills": ["networking", "linux", "python", "siem", "vapt"]},
    {"name": "Machine Learning", "categories": ["machine-learning", "artificial-intelligence-ai"],
     "title_words": ["machine learning", "ml", "ai", "artificial intelligence", "deep learning", "nlp"],
     "skills": ["python", "pytorch", "tensorflow", "scikit-learn", "pandas"]},
    {"name": "Mobile App Development", "categories": ["android-app-development", "flutter-development"],
     "title_words": ["android", "ios", "flutter", "mobile app", "react native"],
     "skills": ["kotlin", "java", "flutter", "dart", "swift"]},
    {"name": "UI UX Design", "categories": ["ui-ux-design"],
     "title_words": ["ui", "ux", "product design", "user experience", "figma"],
     "skills": ["figma", "wireframing", "prototyping", "user research"]},
    {"name": "Graphic Design", "categories": ["graphic-design"],
     "title_words": ["graphic", "visual design", "illustrat", "branding"],
     "skills": ["photoshop", "illustrator", "canva", "figma"]},
    {"name": "Marketing", "categories": ["marketing", "digital-marketing", "social-media-marketing"],
     "title_words": ["marketing", "brand", "social media", "seo", "growth"],
     "skills": ["seo", "social media", "canva", "copywriting", "google analytics"]},
    {"name": "Content Writing", "categories": ["content-writing"],
     "title_words": ["content", "writer", "writing", "copywrit", "editor"],
     "skills": ["writing", "editing", "seo", "research"]},
    {"name": "Finance", "categories": ["finance", "accounts"],
     "title_words": ["finance", "financial", "accounts", "accounting", "investment", "equity research"],
     "skills": ["excel", "accounting", "financial modelling", "tally"]},
    {"name": "Human Resources", "categories": ["human-resources-hr"],
     "title_words": ["hr", "human resource", "talent acquisition", "recruit", "people"],
     "skills": ["recruitment", "communication", "excel"]},
    {"name": "Business Development", "categories": ["business-development-sales"],
     "title_words": ["business development", "sales", "bde", "partnerships"],
     "skills": ["communication", "negotiation", "crm", "excel"]},
]

BAD_NAME = re.compile(r"[\[\]:*?/\\]")
CAT_RX = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
CITY_RX = re.compile(r"^[a-z]+(?:-[a-z]+)*$")
# Short words (ml, ai, ux, soc) only match as whole words, so "ml" doesn't match "HTML"
B0, B1 = r"(?<![a-z0-9])", r"(?![a-z0-9])"


# ---------------------------------------------------------------- slugs
def city_slug(city):
    c = re.sub(r"\s+", " ", city.strip().lower())
    return CITY_SLUG.get(c, c.replace(" ", "-"))


def parse_slugs(slugs):
    out = {"categories": [], "cities": [], "remote": False, "extra": []}
    for s in slugs or []:
        m = re.match(r"^work-from-home-(.+)-internships$", s)
        if m and CAT_RX.match(m.group(1)):
            out["remote"] = True
            cat = m.group(1)
        else:
            m = re.match(r"^(.+)-internship-in-(.+)$", s)
            if not m:
                out["extra"].append(s)
                continue
            cat, city = m.groups()
            if not CITY_RX.match(city) or not CAT_RX.match(cat):  # e.g. ".../stipend-10000": keep as written
                out["extra"].append(s)
                continue
            if city not in out["cities"]:
                out["cities"].append(city)
        if cat not in out["categories"]:
            out["categories"].append(cat)
    return out


def build_slugs(categories, cities, remote, extra):
    out = []
    for cat in categories:
        out += [f"{cat}-internship-in-{city_slug(c)}" for c in cities]
        if remote:
            out.append(f"work-from-home-{cat}-internships")
    return out + [e for e in extra if e not in out]


# ---------------------------------------------------------------- title words <-> regex
def words_from_rx(rx):
    """Split a regex on its top-level '|' (not inside (), [] or after a backslash)."""
    if not rx:
        return []
    words, cur, depth, i = [], "", 0, 0
    while i < len(rx):
        ch = rx[i]
        if ch == "\\" and i + 1 < len(rx):
            cur += rx[i:i + 2]
            i += 2
            continue
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        if ch == "|" and depth == 0:
            words.append(cur)
            cur = ""
        else:
            cur += ch
        i += 1
    words.append(cur)
    return [w for w in words if w]


def _escape(w):
    return re.escape(w).replace("\\ ", " ")


def literal(w):
    e = _escape(w)
    return f"{B0}{e}{B1}" if len(w) <= 3 else e


def display_word(piece):
    """How a regex piece is shown on the page: typed words come back as typed, hand-written regex stays as is."""
    inner = piece[len(B0):-len(B1)] if piece.startswith(B0) and piece.endswith(B1) else piece
    plain = re.sub(r"\\(.)", r"\1", inner)
    return plain if _escape(plain) == inner else piece


def rx_from_words(words, raw):
    """raw maps a shown word to the regex piece it came from; those stay as they were, new words match literally."""
    return "|".join(raw.get(w) or literal(w) for w in words)


# ---------------------------------------------------------------- view
def _resume_exists(p):
    if not p:
        return False
    q = Path(p)
    return (q if q.is_absolute() else HERE / q).exists()


def _geo(cfg):
    cities, remote = [], False
    for rc in cfg["roles"].values():
        p = parse_slugs(rc.get("internshala"))
        remote = remote or p["remote"]
        cities += [c for c in p["cities"] if c not in cities]
    if not cities:  # no Internshala searches yet: fall back to the locations filter
        cities = [c for c in cfg.get("locations", []) if c not in REMOTE_WORDS]
    remote = remote or any(w in cfg.get("locations", []) for w in REMOTE_WORDS)
    return [c.replace("-", " ").title() for c in cities], remote


def recruiter_settings(cfg):
    """Recruiter-email switches with their defaults filled in."""
    return {"enabled": True, "auto_on_apply": True, **(cfg.get("recruiter_email") or {})}


def setup_view(cfg, first_run):
    cities, remote = _geo(cfg)
    roles = []
    for name, rc in cfg["roles"].items():
        p = parse_slugs(rc.get("internshala"))
        resume = cfg.get("resumes", {}).get(name, "")
        roles.append({"name": name, "categories": p["categories"], "extra": p["extra"],
                      "title_words": [display_word(p) for p in words_from_rx(rc.get("title_rule") or rc.get("relevant"))],
                      "skills": list(rc.get("skills", [])),
                      "resume": Path(resume).name if resume else "", "has_resume": _resume_exists(resume)})
    return {"first_run": bool(first_run), "cities": cities, "remote": remote,
            "min_stipend": cfg.get("min_stipend_per_month", 0), "roles": roles, "presets": PRESETS,
            "recruiter_auto": bool(recruiter_settings(cfg)["auto_on_apply"])}


# ---------------------------------------------------------------- save
def _str_list(v, what, limit=60, size=80):
    if v is None:
        return []
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise ValueError(f"{what} should be a list of words.")
    out = []
    for x in v:
        x = re.sub(r"\s+", " ", x.strip())
        if x and x not in out:
            out.append(x[:size])
    if len(out) > limit:
        raise ValueError(f"Too many {what.lower()} (at most {limit}).")
    return out


def resume_path(name):
    return f"resumes/{re.sub(r'[^A-Za-z0-9]+', '_', name).strip('_')}.pdf"


def apply_setup(cfg, payload):
    """Return a new config from a saved Setup view. Raises ValueError with a message for the page."""
    if not isinstance(payload, dict):
        raise ValueError("Bad setup data.")
    try:
        stipend = int(payload.get("min_stipend", 0))
    except (TypeError, ValueError):
        raise ValueError("Minimum stipend should be a number.")
    if not 0 <= stipend <= 500000:
        raise ValueError("Minimum stipend should be between 0 and 5,00,000.")
    cities = _str_list(payload.get("cities"), "Cities", 20, 40)
    if any(not re.fullmatch(r"[A-Za-z][A-Za-z .-]*", c) for c in cities):
        raise ValueError("City names can only use letters, spaces, dots and hyphens.")
    remote = bool(payload.get("remote"))
    if not cities and not remote:
        raise ValueError("Add at least one city, or turn on work from home.")

    roles_in = payload.get("roles")
    if not isinstance(roles_in, list) or not roles_in:
        raise ValueError("Add at least one role.")
    if len(roles_in) > 12:
        raise ValueError("Twelve roles at most.")

    old_view = setup_view(cfg, False)
    old_roles = {r["name"]: r for r in old_view["roles"]}
    geo_same = ([city_slug(c) for c in cities] == [city_slug(c) for c in old_view["cities"]]
                and remote == old_view["remote"])

    new = copy.deepcopy(cfg)
    new["min_stipend_per_month"] = stipend
    new.setdefault("resumes", {})
    roles, seen = {}, set()
    for r in roles_in:
        if not isinstance(r, dict) or not isinstance(r.get("name"), str):
            raise ValueError("Every role needs a name.")
        name = re.sub(r"\s+", " ", r["name"].strip())
        if not name:
            raise ValueError("Every role needs a name.")
        if len(name) > 31 or BAD_NAME.search(name):
            raise ValueError(f"The role name {name[:40]} can't be a sheet name: keep it under 32 characters, without [ ] : * ? / \\")
        if name.lower() in seen:
            raise ValueError(f"There are two roles called '{name}'.")
        seen.add(name.lower())

        cats = [re.sub(r"[\s_]+", "-", c.lower()) for c in _str_list(r.get("categories"), "Categories", 20)]
        if any(not CAT_RX.match(c) for c in cats):
            raise ValueError(f"{name}: Internshala categories use lowercase letters, numbers and hyphens.")
        extra = [e for e in _str_list(r.get("extra"), "Extra searches", 30, 200)]
        words = _str_list(r.get("title_words"), "Title words")
        if not words:
            raise ValueError(f"{name}: add at least one title word, so the search knows which listings fit.")
        skills = [s.lower() for s in _str_list(r.get("skills"), "Skills")]

        rc = copy.deepcopy(cfg["roles"].get(name, {}))
        old = old_roles.get(name)
        if not (old and geo_same and cats == old["categories"] and extra == old["extra"]):
            rc["internshala"] = build_slugs(cats, cities, remote, extra)
        if not (old and words == old["title_words"]):
            raw = {display_word(p): p for p in words_from_rx(rc.get("relevant")) + words_from_rx(rc.get("title_rule"))}
            rx = rx_from_words(words, raw)
            try:
                re.compile(rx)
            except re.error:
                raise ValueError(f"{name}: one of the title words can't be searched for.")
            rc["relevant"] = rc["title_rule"] = rx
        rc["skills"] = skills
        rc.setdefault("wellfound", [])
        roles[name] = rc
        if not new["resumes"].get(name):
            new["resumes"][name] = resume_path(name)
    new["roles"] = roles
    new["setup_done"] = True  # ends first run even if the defaults were kept
    if "recruiter_auto" in payload:
        new["recruiter_email"] = {**recruiter_settings(cfg), "auto_on_apply": bool(payload["recruiter_auto"])}

    if not geo_same:
        locs = []
        for c in cities:
            s = city_slug(c)
            for a in [c.lower(), s, s.replace("-", " ")] + [k for k, v in CITY_SLUG.items() if v == s]:
                if a not in locs:
                    locs.append(a)
        new["locations"] = locs + (REMOTE_WORDS if remote else [])
    old_order = cfg.get("classify_order", list(cfg["roles"]))
    new["classify_order"] = [r for r in old_order if r in roles] + [r for r in roles if r not in old_order]
    return new


# ---------------------------------------------------------------- desk.py shortcuts
DEFAULT_SHORT = {"Software Developer": ["swe", "sd", "dev"], "Data Analyst": ["da", "data"],
                 "Cybersecurity": ["cyb", "cyber", "sec"]}


def shortcuts(roles):
    out = {}
    for role in roles:
        for a in DEFAULT_SHORT.get(role, []):
            out.setdefault(a, role)
    for role in roles:
        words = re.findall(r"[a-z0-9]+", role.lower())
        cands = [role.lower(), words[0] if words else role.lower()]
        if len(words) > 1:
            cands.append("".join(w[0] for w in words))
        for a in cands:
            out.setdefault(a, role)
    return out
