---
name: daily-cycle
description: Start-to-end working day: stand-up, focused work, session close.
trigger: The user starts a day with /sup, or asks "what did we do yesterday and what should we do today".
---

# daily-cycle

## Purpose
Give each working day a consistent beginning and end so decisions, commits and next steps
are never lost between sessions.

## Trigger
`/sup` in the morning; `/goodbye` at the end. The flow can also be run in one session.

## Inputs
- Git history of the repository.
- Previous session logs of the harness (if available).
- The adopted role's `TASKS.md` and `MEMORY.md`.

## Steps
1. Invoke skill `sup`. It reconstructs yesterday (git log, conversation history) and today's
   options (git, code, production if any) and prints two tables with columns
   When / What / Why / How / Net Value, five rows each.
2. Choose the day's tasks from the "today" table; copy them into `roles/<role>/TASKS.md`
   as in progress. For multi-part work, switch to flow `plan-and-delegate`.
3. Work. Commit in small steps, staging files by name. Append decisions to `MEMORY.md`.
4. When the user states a new rule, append it to `roles/<role>/RULES.md` with the date.
5. At the end invoke skill `goodbye`: it improves memory and rules, proposes five tasks for
   tomorrow, and commits remaining changes without asking (never `git add -A`).
6. Ask one line before any push.

## Outputs
- Two stand-up tables in chat.
- Updated `TASKS.md`, `MEMORY.md`, optionally `RULES.md`.
- Commits on the working branch.

## Done criteria
- Working tree is clean or the leftovers are explained.
- Tomorrow's five tasks are written down.
- No push happened without confirmation.
