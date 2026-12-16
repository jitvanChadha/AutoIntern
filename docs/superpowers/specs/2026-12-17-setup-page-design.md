# Setup page: role preferences for any user

## Why
AutoIntern is going open source. Today its three roles (Software Developer, Data Analyst, Cybersecurity) and
Bengaluru are baked in: Internshala searches are fixed city slugs, business/sales/marketing/HR titles are dropped
globally, `desk.py` only knows swe/da/cyb, and the workbook only has three tabs. A student who clones the repo should
get useful listings for their own city and field within a few minutes, without editing JSON.

## Goals
- A **Setup** tab in the dashboard, opened automatically on first run (config still equals the example).
- Set cities (plus work from home), minimum stipend, and any number of roles.
- Per role: Internshala categories (picked, not typed as page slugs), title words, skills, resume file.
- Add a role from common presets or type your own; remove a role.
- The whole app follows the configured roles: search, classification, `desk.py` shortcuts, dashboard labels, skill.

## Non-goals
- Countries other than India (Internshala and ₹ stay the base). Wellfound/HN/boards keep working as today.
- Editing saved form answers (answers.json) on this page.

## Anti-goals
- Never delete a sheet tab or rows when a role is removed; only stop searching for it.
- Jitvan's current config must load and display exactly as it is (nothing rewritten unless Save is pressed).

## Approach (agreed)
Setup page writes `config.json` through a new `/api/setup` endpoint.
- Internshala searches are generated from `categories × cities`: `<cat>-internship-in-<city>` per city and
  `work-from-home-<cat>-internships` when remote is on. Stored back into `roles[*].internshala` so refresh.py is
  unchanged. Existing hand-written slugs are shown as categories when they parse, kept as-is otherwise.
- Per-role relevance comes from the role's title words (`relevant`, `title_rule`); the global OFF_TOPIC drop in
  refresh.py only applies to a role that doesn't list those words itself.
- Saving adds missing workbook tabs (header row only). `classify_order` follows the page's role order.
- Resume: upload a PDF through the page into `resumes/` (git-ignored); config points at it.
- `desk.py` shortcuts are built from role names (initials and first word), keeping swe/da/cyb for the defaults.
- Dashboard labels that list the three roles are rendered from the config.

Considered and dropped: a CLI wizard (the user asked for a page); editing raw slugs in the page (error-prone for
newcomers).

## Left to the builder
Preset list contents, layout details within the existing dashboard style, validation messages.
