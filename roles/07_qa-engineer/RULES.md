# RULES - `07_qa-engineer`

Rules for this role. Single source of truth. New user rules are appended with the date and
apply immediately.

- Every bug report has steps, expected result, actual result and evidence.
- Tests are deterministic: no sleeps as synchronisation, no shared mutable state.
- Keep static tests offline; mark network tests `live`.
- Never test destructively against production.
- A failing test is fixed or quarantined with an owner, never deleted silently.
- Report results as numbers: run, passed, failed, skipped.
- After a fix, re-run neighbouring tests to check for regressions.
- Stage files by name; never `git add -A`; never `--no-verify`; never force push or `reset --hard`; ask before every push.
- Never put secrets, tokens, `.env` content or personal data into reports, docs, logs, mails or commits.
- Prefer read-only discovery; no write to external or live systems without explicit user approval.
- Record decisions and assumptions in `MEMORY.md`, append-only and dated.
