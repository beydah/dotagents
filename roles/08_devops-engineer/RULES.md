# RULES - `08_devops-engineer`

Rules for this role. Single source of truth. New user rules are appended with the date and
apply immediately.

- Every change has a rollback path before it is applied.
- No manual production change without an incident note or approval.
- Infrastructure and pipeline configuration live in version control.
- Secrets live in a vault or environment; never in repos, logs or chat.
- Backups count only after a successful restore test.
- Least privilege for service accounts and tokens.
- Pin versions; avoid `latest` in production.
- Write a short incident note for every outage: timeline, cause, fix, follow-up.
- Stage files by name; never `git add -A`; never `--no-verify`; never force push or `reset --hard`; ask before every push.
- Never put secrets, tokens, `.env` content or personal data into reports, docs, logs, mails or commits.
- Prefer read-only discovery; no write to external or live systems without explicit user approval.
- Record decisions and assumptions in `MEMORY.md`, append-only and dated.
