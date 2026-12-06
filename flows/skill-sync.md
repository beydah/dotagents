---
name: skill-sync
description: Propagate the canonical skills to every harness folder (and optionally to a project) with skill_sync.py, and prove parity with skill_parity_check.py.
skills: [welcome]
tools: [skill_sync.py, skill_parity_check.py, tools_audit.py, agents_layout_audit.py]
roles: [08_devops-engineer, 10_technical-writer]
est_time: "5-10 min"
---

# skill-sync

Commands run from the kit root. `skills/` is the single source of truth.

## Purpose
Keep one canonical copy of each skill and make the same version visible to Claude Code,
Codex, the generic agents folder and Antigravity/Gemini, while preserving designated local override files. Canonical files at the destination are replaced on apply.

## When to use / not use
Use:
- A skill was edited or added, the kit was updated with `git pull`, or a new machine is set up.
- A harness reports a stale or missing skill.

Do not use:
- To distribute project-specific overrides: put those in the skill's `LOCAL.md`, which is
  never copied or overwritten.
- To delete a skill from targets: the tool never deletes; remove old copies by hand after
  confirming with the user.

## Inputs
- Canonical folder `skills/` (default `--source`).
- Existing target folders: `~/.claude/skills`, `~/.codex/skills`, `~/.agents/skills`,
  `~/.gemini/antigravity/skills` (only when `~/.gemini` exists, or with `--all-harnesses`).
- Optional project: `--project DIR` adds `DIR/.agents/skills` when that folder exists.

## Flow
```mermaid
flowchart TD
  A[Skill changed] --> B["pytest static + tools_audit"]
  B --> C{Pass?}
  C -- no --> D[Fix first] --> B
  C -- yes --> E["skill_sync dry run"]
  E --> F{Target newer than canonical?}
  F -- yes --> G[Port edit back to skills/, rerun] --> E
  F -- no --> H{Changes look right?}
  H -- no --> I[Stop, ask user]
  H -- yes --> J["skill_sync --install-global --apply"]
  J --> K["skill_parity_check"]
  K --> L{pass?}
  L -- no --> M[Investigate drifted copy] --> E
  L -- yes --> N[Fresh session discovery test]
```

## Steps
1. Run the contract tests and static audits:
   - `python -m pytest tests -m static`
   - `python tools/tools_audit.py --json`
   - `python tools/agents_layout_audit.py --root . --json`
   Fix failures first; syncing a broken skill spreads the breakage.
2. Dry run (default, writes nothing):
   `python tools/skill_sync.py --json`. Add `--skills welcome,sup` to limit,
   `--all-harnesses` to include Antigravity, `--project <dir>` to include a project.
   Read the JSON: `status` is `pass` (already in sync) or `changes` (pending), with the list
   of changed files.
3. Decision: for any target file that is newer than canonical, someone edited the copy.
   Port the edit back into `skills/<name>/` and re-run step 2; do not overwrite it.
4. Apply: `python tools/skill_sync.py --install-global --json` (or `--apply --project DIR` for project targets). Expect `status: applied`.
   `outputs/` and `state/` folders are never copied.
5. Verify parity: `python tools/skill_parity_check.py --require-all --json`
   (`--skill <name>` to limit). Every canonical skill must report identical md5 to each
   installed copy.
6. Re-run step 2; it must now report `pass` with no pending file.
7. Open a fresh agent session and confirm one skill (for example `welcome`) is discovered.

## Failure handling
- `status: fail` from `skill_sync.py`: read the error (bad `--source`, unreadable target),
  fix the path, re-run the dry run before applying.
- `skill_parity_check.py` reports a drifted copy: diff it against canonical; if the copy has
  wanted edits port them back, then re-apply.
- A skill is reported as "extra" (installed but not canonical): warning only; ask the user
  whether to remove it manually. Never delete automatically.
- A legacy skill with an overlapping trigger is still installed (for example an older
  UI skill): remove it by hand after approval so two skills do not both trigger.
- Permission error on a harness folder: skip that target, report it, apply the rest.

## Outputs
- Updated skill copies in the harness folders.
- JSON of the final dry run and of the parity check (paste the `status` lines in chat; save
  to `skills/welcome/outputs/<YYYY-MM-DD>_skill-sync.json` if a record is wanted).

## Done criteria
- [ ] Static tests and audits pass before and after.
- [ ] Final dry run shows `pass`; parity check shows `pass`.
- [ ] No local-only edit was overwritten; `LOCAL.md` files untouched.
- [ ] Only canonical skill folders were touched in global locations.

## Related flows
- `new-project-onboarding` - uses this flow as its first step.
- `daily-cycle` - run after a skill edit during the day.
