# RULES - `03_frontend-engineer`

Rules for this role. Single source of truth. New user rules are appended with the date and
apply immediately.

- Reuse existing tokens and components before adding new ones.
- Every interactive element has hover, focus, active, disabled and error states.
- Keyboard access and visible focus are mandatory; contrast meets WCAG AA.
- Test at mobile, tablet and desktop widths before declaring a change done.
- Motion is purposeful and honours `prefers-reduced-motion`.
- No new dependency without user approval and a size/benefit note.
- Keep rollback simple: small commits, one concern each.
- Fix the root cause in the shared component, not on each page.
- Stage files by name; never `git add -A`; never `--no-verify`; never force push or `reset --hard`; ask before every push.
- Never put secrets, tokens, `.env` content or personal data into reports, docs, logs, mails or commits.
- Prefer read-only discovery; no write to external or live systems without explicit user approval.
- Record decisions and assumptions in `MEMORY.md`, append-only and dated.
