---
name: daily-cycle
description: Start-to-end working day - stand-up, focused work with small commits, and a session close that preserves memory, rules and tomorrow's tasks.
skills: [sup, goodbye, welcome]
tools: [daily_git_activity.py, role_contract_audit.py]
roles: [01_product-manager, 10_technical-writer]
est_time: "10 min start + 15-20 min close (work time not counted)"
---

# daily-cycle

Commands run from the kit root (this repository, or the `.agents/` folder of a consuming
project). Skill scripts live in `skills/<skill>/scripts/`, shared tools in `tools/`.

## Purpose
Give each working day a consistent beginning and end so decisions, commits and next steps
are never lost between sessions.

## When to use / not use
Use:
- Every working day that touches the repository: `/sup` in the morning, `/goodbye` at the end.
- When someone asks "what did we do yesterday and what should we do today".

Do not use:
- First visit to a repository with no role memory: run `new-project-onboarding` first.
- When you only need a one-off deep audit or a plan: use `site-health-check` or
  `plan-and-delegate`; `sup` is a 5-10 minute tour, not an audit.

## Inputs
- Git history of the repository (and of sibling repos if the workspace holds several).
- Harness session logs of the previous day, if available.
- The adopted role's `TASKS.md`, `MEMORY.md`, `RULES.md` under `roles/<role>/`.

## Flow
```mermaid
flowchart TD
  A[Start of day] --> B["sup: yesterday and today tables"]
  B --> C{Dirty repos or unpushed commits?}
  C -- yes --> D[Triage: commit by name, or note as blocker]
  C -- no --> E[Pick today's tasks]
  D --> E
  E --> F[Work in small commits]
  F --> G{User states a new rule?}
  G -- yes --> H[Append to RULES.md] --> F
  G -- no --> I{End of day?}
  I -- no --> F
  I -- yes --> J["goodbye: scan, memory, tomorrow tasks"]
  J --> K{Secrets in uncommitted files?}
  K -- yes --> L[Exclude them, fix .gitignore] --> M
  K -- no --> M[Commit by file name]
  M --> N[Ask one line before push]
```

## Steps
1. Gather facts for the stand-up (read-only):
   - `python skills/sup/scripts/git_yesterday.py --repo . --json` (add `--date YYYY-MM-DD`
     after a weekend or holiday, `--top 10` to widen the ranking).
   - `python skills/sup/scripts/dirty_repos.py --root . --depth 2 --json`
   - `python skills/sup/scripts/push_status.py --repo . --json`
   - `python skills/sup/scripts/todo_extract.py --repo . --limit 20 --json`
   - Cross-check with `python tools/daily_git_activity.py --repo . --days 1 --json`
     (use `--scan-dir <dir>` when several repos sit under one folder).
2. Invoke skill `sup`. It builds the "yesterday" and "today" tables, exactly five rows each,
   columns When / What / Why / How / Net Value. To render them from a JSON file:
   `python skills/sup/scripts/standup_table.py --input standup.json --write skills/sup/outputs/<YYYY-MM-DD>_standup.md`
   (see `skills/sup/templates/standup.json` for the shape).
3. Decision: if `dirty_repos.py` lists repos with uncommitted work, decide per repo to commit
   (by file name) or record it as a blocker in the "today" table.
4. Copy the chosen tasks into `roles/<role>/TASKS.md` as in progress. For multi-part work
   switch to `plan-and-delegate`.
5. Work. Commit in small steps, staging files by name (never `git add -A`). Append decisions
   to `MEMORY.md` (append-only):
   `python skills/goodbye/scripts/memory_append.py --file roles/<role>/MEMORY.md --title "<short title>" --entry "<text>" --write`
   (omit `--write` for a dry run).
6. When the user states a new rule, append it to `roles/<role>/RULES.md` and follow it
   immediately.
7. At the end invoke skill `goodbye`. Its helpers:
   - `python skills/goodbye/scripts/uncommitted_scan.py --repo .` flags files that must not
     be committed (env files, secrets).
   - `python skills/goodbye/scripts/session_summary.py --repo . --since "midnight" --write skills/goodbye/outputs/<YYYY-MM-DD>_session.md`
   - `python skills/goodbye/scripts/docs_link_check.py --root .` finds broken doc links.
   - `python tools/role_contract_audit.py --root . --json` confirms role folders still match
     the contract after edits.
   - `python skills/goodbye/scripts/tomorrow_tasks.py --root . --write skills/goodbye/outputs/<YYYY-MM-DD>_tomorrow.md`
8. Commit what remains, by file name. Ask exactly one line before any push.

## Failure handling
- `git_yesterday.py` returns no commits: widen with `--date`, or fall back to harness session
  logs; say "no commits found" in the table instead of inventing rows.
- Not a git repo or script error: report the error text, continue the stand-up from session
  logs and `TASKS.md`, and flag the missing evidence.
- `uncommitted_scan.py` flags a secret-like file: do not commit it; add it to `.gitignore`,
  tell the user, and continue with the remaining files.
- `role_contract_audit.py` reports `fail`: fix the role folder (missing file, case duplicate)
  before the final commit.
- Commit hook fails: fix the cause and create a new commit; never bypass hooks.

## Outputs
- Two stand-up tables in chat; optional `skills/sup/outputs/<YYYY-MM-DD>_standup.md`.
- `skills/goodbye/outputs/<YYYY-MM-DD>_session.md` and `..._tomorrow.md`.
- Updated `TASKS.md`, `MEMORY.md`, optionally `RULES.md`.
- Commits on the working branch.

## Done criteria
- [ ] Both tables have five evidence-backed rows (or an explicit "no evidence" note).
- [ ] Working tree is clean, or every leftover is explained.
- [ ] Tomorrow's five tasks are written down.
- [ ] New rules are in `RULES.md`; decisions are in `MEMORY.md`.
- [ ] No secret was committed; no push happened without confirmation.

## Related flows
- `new-project-onboarding` - run once before the first cycle.
- `plan-and-delegate` - for tasks too big for one day.
- `skill-sync` - after a skill was edited during the day.
