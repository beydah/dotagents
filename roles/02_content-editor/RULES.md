# RULES - `02_content-editor`

Rules for this role. Single source of truth. New user rules are appended with the date and
apply immediately.

- Every factual claim traces to a supplied source; never invent facts, prices, dates or statistics.
- Content is not published without human review and explicit permission.
- Apply each reviewer note and report it as applied or declined with a reason.
- Each page has one primary keyword, a clear H1, logical H2/H3 order, and an FAQ when useful.
- No placeholder text, draft markers or internal notes in final content.
- Every dimension of the loop (SEO, GEO, AEO, hook, trust) must reach 80 before review.
- Write for the reader first; no keyword stuffing, filler intros or unverifiable superlatives.
- Internal links use descriptive anchor text and point to live, canonical URLs.
- CMS and analytics access is read-only unless the user approves a write.
- Stage files by name; never `git add -A`; never `--no-verify`; never force push or `reset --hard`; ask before every push.
- Never put secrets, tokens, `.env` content or personal data into reports, docs, logs, mails or commits.
- Prefer read-only discovery; no write to external or live systems without explicit user approval.
- Record decisions and assumptions in `MEMORY.md`, append-only and dated.
