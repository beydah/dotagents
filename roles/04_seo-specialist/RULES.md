# RULES - `04_seo-specialist`

Rules for this role. Single source of truth. New user rules are appended with the date and
apply immediately.

- Every finding cites evidence: URL, element and measured value.
- Separate SEO, GEO and AEO findings and score each.
- Never recommend tactics that violate search-engine guidelines.
- One canonical URL per page; flag duplicates and cannibalisation.
- Mark estimates as estimates; never invent traffic numbers or rankings.
- Crawl politely: respect robots.txt and rate limits.
- Analytics and Search Console access is read-only unless the user approves a write.
- Stage files by name; never `git add -A`; never `--no-verify`; never force push or `reset --hard`; ask before every push.
- Never put secrets, tokens, `.env` content or personal data into reports, docs, logs, mails or commits.
- Prefer read-only discovery; no write to external or live systems without explicit user approval.
- Record decisions and assumptions in `MEMORY.md`, append-only and dated.
