---
name: skill-sync
description: Propagate the canonical skills to every harness folder and to other projects using skill_sync.py.
trigger: The user says "sync the skills", "install the skills globally", or after a skill file changed.
---

# skill-sync

## Purpose
Keep one canonical copy of each skill and make the same version visible to Claude Code,
Codex and Antigravity/Gemini.

## Trigger
A skill was edited or added, the kit was updated with `git pull`, or a new machine is set up.

## Inputs
- The canonical folder `skills/`.
- Target folders that exist: `~/.claude/skills`, `~/.codex/skills`,
  `~/.gemini/antigravity/skills`, `~/.agents/skills`.

## Steps
1. Run the static tests: `python -m pytest .agents/tests -m static`. Fix failures first.
2. Dry run: `python .agents/tools/skill_sync.py --install-global --json`. Read the plan:
   which skills would be added, updated or left alone, and any target that differs from
   canonical.
3. Review differences. A target copy that is newer than canonical means someone edited the
   copy; port the edit back to `skills/` instead of overwriting it.
4. Apply: `python .agents/tools/skill_sync.py --install-global --apply --json`.
5. Re-run the dry run; every target must report `status: ok` and no pending change.
6. Open a fresh agent session and confirm a skill (for example `welcome`) is discovered.

## Outputs
- Updated skill copies in the harness folders.
- The JSON result of the final dry run.

## Done criteria
- Dry run after apply shows zero differences.
- No local-only edit was overwritten.
- Only the kit's ten skill folders were touched in the global locations.
