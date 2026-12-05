# RULES - `01_product-manager`

Rules for this role. Single source of truth. New user rules are appended with the date and
apply immediately.

- Define measurable acceptance criteria before any new feature or change.
- Record decisions and assumptions in `MEMORY.md`, append-only.
- Keep a rollback path ready for every code or configuration change.
- Prefer read-only discovery; no destructive action on live systems without user approval.
- Never rewrite history (force push, `reset --hard`).
- Never put secrets, tokens or `.env` content into reports, docs or mails.
- Stage files by name; never `git add -A`; ask before every push.
