# Setup Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Setup tab in the dashboard where any user sets cities, minimum stipend and their own roles, and the whole app follows those roles.

**Architecture:** A new pure module `setup_cfg.py` converts between `config.json` and a simple "setup view" (cities, remote, roles with categories, title words, skills, resume) and validates saves. `server.py` exposes it; `ui/` renders it. Backend spots that assume the three default roles become config-driven.

**Tech Stack:** Python 3.11 standard library + openpyxl, pytest 9 for tests, vanilla JS/CSS dashboard (existing style).

**Spec:** `docs/superpowers/specs/2026-12-17-setup-page-design.md`

## Global Constraints
- India only: Internshala slugs `<cat>-internship-in-<city>` and `work-from-home-<cat>-internships`; stipend in ₹/month, 0 to 5,00,000.
- Removing a role never deletes a workbook tab or rows.
- Loading the page must not change `config.json`; only Save writes it.
- Jitvan's existing roles keep their hand-written regexes (`relevant`, `title_rule`, `exclude`) unless their words are edited.
- Personal files stay git-ignored; uploaded resumes go to `resumes/` (already ignored).
- Writing in UI copy: sentence case, plain verbs, no em dashes.

## Review Focus
1. A legacy slug that doesn't fit the pattern (e.g. `role/r/...` or a custom Internshala path): kept untouched in `extra`, never dropped.
2. A role name with characters unsafe for a sheet tab (`/ \ ? * [ ] :`) or longer than 31: rejected with a clear message.
3. A title word with regex characters typed by a newcomer (`c++`, `.net`): escaped, so the search still runs.
4. Bengaluru/Bangalore and Gurugram/Gurgaon: one city in the page, the Internshala slug spelling in searches, both spellings in `locations`.
5. Saving with zero roles, or two roles with the same name (any case): rejected.

---

### Task 1: `setup_cfg.py`, the config ⇄ setup-view converter

**Files:**
- Create: `setup_cfg.py`
- Test: `tests/test_setup_cfg.py`

**Interfaces:**
- Produces:
  - `CITY_SLUG: dict[str, str]` display-name (lower) → Internshala slug, e.g. `{"bengaluru": "bangalore", "gurugram": "gurgaon"}`
  - `PRESETS: list[dict]` each `{"name", "categories": [str], "title_words": [str], "skills": [str]}`
  - `parse_slugs(slugs: list[str]) -> dict` → `{"categories": [...], "cities": [...], "remote": bool, "extra": [...]}`
  - `build_slugs(categories: list[str], cities: list[str], remote: bool, extra: list[str]) -> list[str]`
  - `words_from_rx(rx: str | None) -> list[str]` (top-level `|` split, respecting parentheses)
  - `rx_from_words(words: list[str], keep_raw: set[str]) -> str` (word in keep_raw stays as-is, else `re.escape`)
  - `setup_view(cfg: dict, first_run: bool) -> dict` → `{"first_run", "cities", "remote", "min_stipend", "roles": [{"name", "categories", "extra", "title_words", "skills", "resume", "has_resume"}], "presets"}`
  - `apply_setup(cfg: dict, payload: dict) -> dict` returns a new config (raises `ValueError(msg)` on bad input)
  - `shortcuts(roles: list[str]) -> dict[str, str]` lower alias → role (swe/da/cyb kept for the defaults; otherwise initials and first word)

- [ ] **Step 1: Write the failing tests** in `tests/test_setup_cfg.py`:
  - `test_parse_slugs_roundtrip`: `parse_slugs(["data-analytics-internship-in-bangalore","work-from-home-data-analytics-internships","role/r/x"])` → categories `["data-analytics"]`, cities `["bangalore"]`, remote `True`, extra `["role/r/x"]`; and `build_slugs(["data-analytics"],["bengaluru"],True,["role/r/x"])` equals the input list in that order (Bengaluru maps to `bangalore`).
  - `test_words_and_regex`: `words_from_rx("full.?stack|(?<!quality )analy|web dev")` == `["full.?stack", "(?<!quality )analy", "web dev"]`; `rx_from_words(["c++", "full.?stack"], {"full.?stack"})` == `r"c\+\+|full.?stack"`.
  - `test_view_of_jitvan_config`: loading `config.example.json` gives 3 roles in config order, cities `["Bangalore"]`, remote True, min stipend 10000, Software Developer title words equal to `words_from_rx` of its `title_rule`.
  - `test_apply_unchanged_view_keeps_config`: `apply_setup(cfg, setup_view(cfg, False))` leaves `roles[*].relevant`, `title_rule`, `exclude`, `internshala`, `wellfound` byte-identical.
  - `test_apply_new_role`: adding `{"name": "Marketing", "categories": ["marketing","digital-marketing"], "title_words": ["marketing","seo"], "skills": ["seo"]}` with cities `["Pune"]`, remote False gives `internshala == ["marketing-internship-in-pune","digital-marketing-internship-in-pune"]`, `relevant == title_rule == "marketing|seo"`, `wellfound == []`, Marketing appended to `classify_order`, `locations` contains `"pune"`.
  - `test_apply_rejects`: zero roles; duplicate names `"Design"`/`"design"`; name `"A/B"`; name of 32 chars; stipend `-1`; each raises `ValueError`.
  - `test_shortcuts`: defaults give `swe`, `da`, `cyb`; `["Product Design"]` gives `pd` and `product`.
- [ ] **Step 2: Run** `python -m pytest tests/test_setup_cfg.py -q` → fails (module missing).
- [ ] **Step 3: Implement `setup_cfg.py`.** `apply_setup` rules: cities list → per-city slug via `CITY_SLUG` (else lower, spaces to `-`); `locations` = every city's display and slug spelling (lower) plus `"work from home","remote"` when remote; roles dict rebuilt in payload order, keeping each legacy role's untouched keys (`exclude`, `wellfound`, unknown keys); title words changed → both `relevant` and `title_rule` regenerated, unchanged → both kept; `resumes[name]` kept, or `resumes/<Name_With_Underscores>.pdf` for a new role; `classify_order` = old order filtered + new roles appended. Presets: Software Developer, Data Analyst, Cybersecurity (Jitvan's), plus Marketing, Graphic design, UI/UX design, Content writing, Finance, Human resources, Business development, Machine learning, Mobile app development (categories verified in Task 5).
- [ ] **Step 4: Run** the tests → all pass.
- [ ] **Step 5: Commit** `setup_cfg.py tests/test_setup_cfg.py`.

### Task 2: Backend follows the configured roles

**Files:**
- Modify: `refresh.py` (OFF_TOPIC per role, `rc.get("wellfound", [])`), `common.py` (`ensure_sheet` adds missing tabs), `desk.py` (shortcuts from `setup_cfg.shortcuts`, ABBR from initials)
- Test: `tests/test_backend_roles.py`

**Interfaces:**
- Consumes: `setup_cfg.shortcuts`
- Produces: `refresh.off_topic_for(relevant_rx: str) -> re.Pattern`; `common.ensure_sheet()` now also adds a header-only tab for every role missing from an existing workbook.

- [ ] **Step 1: Failing tests:** `test_off_topic_respects_role` (`off_topic_for("marketing|seo")` doesn't match "Marketing Intern", still matches "Sales Intern"; `off_topic_for("software")` matches "Marketing Intern"); `test_ensure_sheet_adds_tabs` (DESK_SHEET env to a tmp workbook with tab "Software Developer", CFG roles patched to add "Marketing", call `ensure_sheet()`, tabs now include Marketing with header row, existing rows untouched).
- [ ] **Step 2: Run** → fail.
- [ ] **Step 3: Implement.** `OFF_TOPIC_TERMS` list of (regex, sample word); a term is dropped for a role when the role's `relevant` regex matches the sample word. `desk.py` error message lists the real shortcuts.
- [ ] **Step 4: Run** all tests → pass; `python desk.py status` on the real config still prints the 3 sheets.
- [ ] **Step 5: Commit.**

### Task 3: Server endpoints

**Files:**
- Modify: `server.py`

**Interfaces:**
- Consumes: `setup_cfg.setup_view`, `setup_cfg.apply_setup`, `common.ensure_sheet`
- Produces: `GET /api/setup` → setup view (`first_run` true when `config.json` text equals `config.example.json`); `POST /api/setup` body = view shape → saves via `save_cfg`, runs `ensure_sheet()`, returns the new view; `POST /api/setup/resume?role=<name>` raw PDF body (≤ 5 MB, must start with `%PDF`) → writes `resumes/<Name_With_Underscores>.pdf`, returns `{"resume": path}`.

- [ ] **Step 1:** Implement the three routes, reusing `_guard`, `_send`, and `ValueError` → 400 handling. The resume route reads the body itself before the 200 KB JSON cap.
- [ ] **Step 2: Verify** in a temp clone (`git checkout-index` into the scratchpad): `curl /api/setup` shows `first_run: true`; POST a Marketing/Pune setup → 200, workbook gains a Marketing tab; POST a bad name → 400 with the message; POST a 10-byte non-PDF to the resume route → 400.
- [ ] **Step 3: Commit.**

### Task 4: Setup tab UI

**Files:**
- Modify: `ui/index.html` (nav button "Setup", `section#view-setup`), `ui/app.js` (load, render, save, first-run redirect), `ui/style.css`
- Also: generic copy for "Three sheets" headings and "All three" options → "Your sheets" / "All sheets".

**Interfaces:**
- Consumes: the three routes from Task 3.

- [ ] **Step 1:** Build the section matching the agreed sketch: Where (city chips + remote toggle + minimum stipend), Roles (one card each: name, Internshala categories as chips with a suggestion list from presets, title words, skills, resume upload showing the current file name, remove), "Add a role" (preset picker or custom name), Save setup. On load, if `first_run`, open Setup instead of Listings. Visible focus, labels for every input, keyboard-usable chips.
- [ ] **Step 2: Verify** in the browser pane on the temp clone: first run opens Setup; add Marketing in Pune, upload a PDF, Save; Listings shows a Marketing tab; Refresh's role select lists Marketing. On the real dashboard: Setup shows Jitvan's three roles and Bangalore with nothing saved.
- [ ] **Step 3: Commit.**

### Task 5: Presets check, docs, end-to-end

**Files:**
- Modify: `setup_cfg.py` (presets), `README.md`, `.claude/skills/next-batch/SKILL.md` (shortcut wording)

- [ ] **Step 1:** Check each preset category slug on Internshala with one polite fetch per slug through `common.fetch` (city: bangalore); drop or fix any that 404.
- [ ] **Step 2:** End-to-end in the temp clone with `fetch_tool` pointing at the real ai-job-search: `python refresh.py --dry-run --role Marketing` lists marketing internships (not dropped as off-topic).
- [ ] **Step 3:** README Quick start: "open the dashboard, the Setup tab opens on first run"; SKILL.md: shortcuts come from role names. Run all tests.
- [ ] **Step 4: Commit and push** (push only after Jitvan's OK on the finished feature).
