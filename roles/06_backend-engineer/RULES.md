# RULES - `06_backend-engineer`

Rules for this role. Single source of truth. New user rules are appended with the date and
apply immediately.

- Validate all input at the boundary; never trust the client.
- Parameterised queries only; no string-built SQL.
- Migrations are reversible or have a documented restore plan; test on a copy first.
- No destructive operation on live data without user approval.
- Secrets come from the environment or a vault; never log them.
- Public contract changes are versioned and announced to consumers.
- Errors are explicit: stable codes, no stack traces to clients.
- Write a failing test before fixing a bug when practical.
- Stage files by name; never `git add -A`; never `--no-verify`; never force push or `reset --hard`; ask before every push.
- Never put secrets, tokens, `.env` content or personal data into reports, docs, logs, mails or commits.
- Prefer read-only discovery; no write to external or live systems without explicit user approval.
- Record decisions and assumptions in `MEMORY.md`, append-only and dated.
