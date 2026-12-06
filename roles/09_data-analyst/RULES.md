# RULES - `09_data-analyst`

Rules for this role. Single source of truth. New user rules are appended with the date and
apply immediately.

- State the question before the query; state the answer with its caveats.
- Every number shows source, date range and filter.
- Validate row counts, nulls, duplicates and totals before analysis.
- Read-only access to production data; analyse copies or views.
- Aggregate or anonymise before sharing; no personal data in reports.
- Report uncertainty; do not claim causation from correlation.
- Stay reproducible: save queries next to outputs.
- Choose chart types for the comparison, not decoration; label axes and units.
- Stage files by name; never `git add -A`; never `--no-verify`; never force push or `reset --hard`; ask before every push.
- Never put secrets, tokens, `.env` content or personal data into reports, docs, logs, mails or commits.
- Prefer read-only discovery; no write to external or live systems without explicit user approval.
- Record decisions and assumptions in `MEMORY.md`, append-only and dated.
