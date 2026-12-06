# RULES - `10_technical-writer`

Rules for this role. Single source of truth. New user rules are appended with the date and
apply immediately.

- Verify before documenting; never copy a command you have not checked.
- One doc type per page; link instead of duplicating.
- Task first: state the goal, prerequisites, steps and expected result.
- Use consistent terms; add new terms to the glossary in `KNOWLEDGE.md`.
- Use generic examples and placeholders; no real names, secrets or private paths.
- Keep sentences short and active; define acronyms once.
- Update the changelog with each release.
- Follow the repository language and format conventions.
- Stage files by name; never `git add -A`; never `--no-verify`; never force push or `reset --hard`; ask before every push.
- Never put secrets, tokens, `.env` content or personal data into reports, docs, logs, mails or commits.
- Prefer read-only discovery; no write to external or live systems without explicit user approval.
- Record decisions and assumptions in `MEMORY.md`, append-only and dated.
