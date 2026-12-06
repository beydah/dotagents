---
name: artifact-build
description: Builds, verifies and republishes single-file HTML artifacts (interactive dashboards, weekly management reports, slide-style pages) from the repository's own source of truth - database schema, row counts, file inventories and git history - through a repo build script, never by hand-editing the generated HTML. Use for "artifact-build", "rebuild the artifact", "regenerate the dashboard", "update the weekly report page", "republish the artifact". Canonical version; a project-level LOCAL.md supplies the build command and output paths.
version: 2
---

# /artifact-build - Verify and Generate Single-File Artifacts

Generated single-file HTML apps (architecture/data dashboards, weekly reports, slide pages) are
products of a build script. Facts (schema, counts, inventory, git history) are read from the repo
at build time; only narrative text is written by hand inside the build script. Generated files are
never edited by hand: change the source or the script, then rebuild.

## Step 0 - Local override (first thing, every run)

Read `LOCAL.md` next to this `SKILL.md` (or at `.agents/skills/artifact-build/LOCAL.md` in the working
repo). It defines the **build command, entry script, output file names and publish target** for the
project. If it is missing, locate the build entry point yourself (look for `tools/**/build*.py`,
`scripts/build*`, `package.json` scripts) and ask the user to confirm before running anything that
writes outside the outputs folder. Repo-specific facts never go in this canonical file.

## Harness compatibility

| Harness | Skill location | Notes |
|---|---|---|
| Claude Code | `.agents/skills/artifact-build/` or `~/.claude/skills/artifact-build/` | Publishing to a Claude Artifact uses the artifact tools when available |
| Codex | `~/.codex/skills/artifact-build/` or repo `.agents/skills/` | Save HTML locally; publish only if the user asks |
| Antigravity / Gemini | repo `.agents/skills/` or `~/.gemini/antigravity/skills/artifact-build/` | Same local-first rule |

Sub-agent tiers (for visual verification of the rendered page): small = haiku / sol / flash_lite,
medium = sonnet / terra / flash, large = opus / luna / pro (Claude / Codex / Gemini).

## Global install

If this skill is not installed globally for the current harness, copy the repo folder
`.agents/skills/artifact-build/` (without `outputs/`) into `~/.claude/skills/`, `~/.codex/skills/`
or `~/.gemini/antigravity/skills/`, or run `python .agents/tools/skill_sync.py --install-global`
when that tool exists.

## References (read when needed)

| File | Read when |
|---|---|
| [references/build-pipeline.md](references/build-pipeline.md) | Every run: stages from source of truth to publish, determinism, failure causes |
| [references/single-file-html.md](references/single-file-html.md) | Changing the template or render code; size, offline and a11y structure rules |
| [references/data-sources.md](references/data-sources.md) | Adding or checking a fact: schema, row counts, inventories, git history commands |
| [references/verification-checklist.md](references/verification-checklist.md) | After every build, before publishing |
| [references/publishing.md](references/publishing.md) | Publishing, republishing as a new version, keeping the local copy |

## Procedure

1. **Resolve the build** from `LOCAL.md` (command, working directory, inputs, output files).
2. **Check inputs** are current: database/schema reachable, git history available, inventory
   folders present. Fail loudly if a source is missing; do not fabricate numbers.
3. **Run the build** command exactly as documented. It must be deterministic and idempotent.
4. **Verify the output**
   - File exists under `.agents/skills/artifact-build/outputs/` (or the path `LOCAL.md` names),
     is a single self-contained HTML file (inline CSS/JS, no external build step to view).
   - Counts and dates in the page match the source (spot-check at least three facts against the repo).
   - Open it (browser pane or Playwright screenshot) at desktop and mobile widths; no console errors,
     no overflow, no placeholder text.
5. **Save locally in the same step** as any publish: the full HTML stays in the outputs folder even
   when it is also published as a cloud artifact. Republish to the same artifact/URL when one exists
   (new version, not a new artifact); never delete previous published versions.
6. **Report**: files written, source facts checked, publish link (if published), risks.

## Rules

- Never edit generated outputs by hand; change inputs or the build script and rebuild.
- Do not touch other artifacts' files in `outputs/`; each build owns only its declared outputs.
- Narrative text lives in the build script, facts come from the repo. No secrets, tokens or
  credentials in any generated page; redact connection strings and personal data.
- Follow the project's design language (see the repo `AGENTS.md` or `LOCAL.md`) for styling.
- Publishing to external systems is a separate, user-approved step.

## Templates and scripts

Templates (copy and fill, never edit in place):

| File | Use |
|---|---|
| [templates/artifact-shell.html](templates/artifact-shell.html) | Single-file light-theme page shell with inline CSS and JS |
| [templates/dashboard-section.html](templates/dashboard-section.html) | Metric cards and table section to render into the shell |
| [templates/build-config.json](templates/build-config.json) | Build inputs, data sources, size budget and verify settings |
| [templates/verify-checklist.md](templates/verify-checklist.md) | Post-build verification checklist with fact spot-checks |
| [templates/changelog-entry.md](templates/changelog-entry.md) | Per-build changelog entry |

Scripts (stdlib Python; each supports `--json` with a `status` of ok/warn/fail and `--selftest`; read-only unless `--write` is given):

| Script | Use |
|---|---|
| [scripts/build_artifact.py](scripts/build_artifact.py) | Inline local CSS, JS and images into one HTML file (`--write` to save) |
| [scripts/html_size_budget.py](scripts/html_size_budget.py) | Size breakdown and external-request budget check |
| [scripts/link_check.py](scripts/link_check.py) | Anchors, ids and local file references (`--probe-external` for network) |
| [scripts/data_snapshot.py](scripts/data_snapshot.py) | Row counts from SQLite (read-only), CSV and JSON sources |
| [scripts/artifact_diff.py](scripts/artifact_diff.py) | Compare two builds: size, ids, numbers, text diff |
