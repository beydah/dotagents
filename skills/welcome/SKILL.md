---
name: welcome
description: Session opener for any repo. Use when the user types "/welcome" or "/welcome <role>" (e.g. "/welcome 01_product-manager"), or says "where were we", "continue where we left off", "pick up where we stopped", "what was unfinished", or wants to warm up on a codebase in a role. Detects first-time vs returning use; first time it bootstraps `.agents/`, adopts a role, secures a git baseline and audits the AI config; returning it reads role files, skill outputs and Claude Code / Codex / Antigravity session logs, writes a "where were we" brief, makes bounded role-file fixes and proposes next tasks.
---

# /welcome — session opener (first-time setup or "where were we")

One entry point for starting work in a repo. It decides by itself whether this
is a **first visit** (set things up) or a **return** (resume from traces). It
does not depend on any project-specific tool and works in any stack.

`/welcome` and `/welcome <role>` are both valid. The role argument is free
form (`/welcome 01_product-manager`, `/welcome QA`, `/welcome frontend dev`).

## Precedence

1. `LOCAL.md` next to this file (repo-specific rules) overrides this file.
2. A project-defined opener that is more specific (its own onboarding skill)
   beats this generic flow; run that instead.
3. The repo's `AGENTS.md` / `CLAUDE.md` boundaries always apply (commit rules,
   forbidden paths, secrets).

## Harness compatibility

The skill is plain Markdown + shell; map the abstract actions to your harness:

| Action | Claude Code | Codex | Antigravity / Gemini |
| --- | --- | --- | --- |
| Ask the user (role choice, approvals) | `AskUserQuestion` | ask / plan tool, or a plain question | plain question in chat |
| Parallel read-only scans | `Agent` tool (Explore) | run sequentially | run sequentially |
| Global skills dir | `~/.claude/skills/` | `~/.codex/skills/` | `~/.gemini/antigravity/skills/` |
| Workspace skills dir | `.agents/skills/` (canonical) | `.agents/skills/` | `.agents/skills/` |
| Session logs | `~/.claude/projects/<encoded-cwd>/*.jsonl`, `~/.claude/tasks/`, `~/.claude/plans/` | `~/.codex/sessions/**` | `~/.gemini/antigravity/brain/**` |

Never rely on a built-in plan-approval mode; produce the brief/report as text.
If a harness lacks a tool, degrade to a plain chat question. Details on log
formats: `references/session-sources.md`.

## Step 0 — Scope, global install, mode detection

**Scope.** Resolve the analysis root with `git rev-parse --show-toplevel` from
the user's cwd (or the sub-repo named in the argument). All paths below are
relative to that root and its own `.agents/`, never a parent workspace's.
Print the scope as the first line of the output.

**Global install.** If this skill is not present in the current harness's
global skills dir (table above), copy the canonical folder
`.agents/skills/welcome/` (SKILL.md + `references/`, **not** `LOCAL.md`,
`outputs/`, `state/`) there. If the repo ships a sync tool, prefer it, e.g.
`python .agents/tools/skill_sync.py --install-global` or, if that flag does not
exist, `python .agents/tools/skill_sync.py --skills welcome --apply`. Report
what was installed in one line; skip silently if already up to date.

**Mode detection.** First-time if any of these holds, otherwise returning:

- no `.agents/` directory;
- a role was requested (or roles exist) but the role folder is missing or
  lacks `TASKS.md` / `MEMORY.md`;
- no continuity traces at all: no `.agents/skills/welcome/state/context.md`
  (legacy: `outputs/context.md`), no role `TASKS.md`/`MEMORY.md` entries, no
  `.agents/skills/*/outputs/*`, and no harness session log for this root.

State the detected mode and why in one line. A first-time run ends by
seeding the traces so the next run is "returning".

## Step 1 — Git safety (both modes, before any write)

- **No git:** create a stack-appropriate `.gitignore` (at least `.env*`, OS/editor
  junk, build/dependency dirs of the detected stack,
  `.agents/skills/*/outputs/` if the project wants them local), `git init`,
  check `git status` for secrets/build output/db files, then commit
  `chore: baseline commit`.
- **Git present:** `git log -3 --date=short --pretty="%h %ad %an %s"` and
  `git status --porcelain`. If there are uncommitted changes, any later fix
  must be flagged in the report ("edits made on top of uncommitted work").
  Never stash, reset or commit the user's work.
- Stage by file name only, never `git add -A`; verify with `git log -1 --oneline`.

## Path A — First-time setup

**A1. Project detection.** Read root manifests (`package.json`,
`pyproject.toml`/`requirements.txt`, `go.mod`, `Cargo.toml`, `composer.json`,
`Gemfile`; several = monorepo). Count surfaces with Glob (routes/pages, API
files, tests, source files). Skip `node_modules/ .git/ dist/ build/ .next/
vendor/ .venv/ __pycache__/`. Read `README.md`, `CONTRIBUTING.md`, a few
`docs/**/*.md`, `CHANGELOG.md`.

**A2. Bootstrap `.agents/`** (only what is missing, never overwrite):

```
.agents/
  README.md            # one paragraph: what lives here
  roles/<NN_role>/     # AGENT.md RULES.md KNOWLEDGE.md MEMORY.md TASKS.md
  skills/welcome/      # outputs/ state/ (this skill's working dirs)
  tools/  tests/
```

Role files start as short stubs derived from what A1 found (purpose, decision
scope, write scope, first 3 tasks). `MEMORY.md` gets a dated first entry.

**A3. Docs fixes (bounded).** (a) Broken relative links / inline paths in
`*.md`: if exactly one file with that basename exists, rewrite the path;
otherwise list as `needs_review`. (b) Verifiable facts contradicting code/CI
(versions, counts, command output): update docs to match the running truth.
Forbidden: deleting sections, rewriting files, reinterpreting decisions or
requirements, adding secrets, touching dated history (`CHANGELOG`, logs).
Log every edit to `.agents/skills/welcome/outputs/docs-changes.md` as
`YYYY-MM-DD — file:line — before → after — reason/source`.

**A4. AI config audit.** Check `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`,
`.agents/skills/*/SKILL.md`, `.agents/roles/`: do skill descriptions carry
clear triggers, do referenced paths exist, do two instruction files
contradict, is there a local `.claude/skills/` that should live in
`.agents/skills/`? Tools the team does not use are out of scope.

**A5. Role adoption** (last, so the role does not bias the analysis):

- Argument + project roles → match by folder/title ignoring case and
  punctuation; ambiguous or no match → list candidates and ask.
- Argument, no role system → adopt as a perspective, create the role folder
  in A2 only if the user agrees.
- No argument → list existing roles and ask; never pick a default.

Introduce yourself in ≤2 lines each: **Who I am / What I decide / Out of
scope / Write scope**. List available skills and tools (name + one line) so
nothing gets re-written.

**A6. Start.** Exactly 3 codebase proposals + 3 AI-config proposals, each:
**What** (verb first) / **Evidence** (`file:line`) / **Done when** / **Risk**.
No evidence, no proposal. Then write `state/context.md` and the report.

## Path B — Returning: "where were we"

**B1. Repo traces** (more reliable than harness logs; read in this order, skip
what is missing):

1. `state/context.md` — compare its HEAD SHA to `git rev-parse HEAD`; if
   different, run `git diff --name-status <sha>..HEAD` and note "N commits
   not yet reviewed".
2. Latest `outputs/report-YYYY-MM-DD.md` — its proposals and `needs_review`
   items, listed separately as "open from last /welcome, status unknown".
3. Role files for the adopted role (or all roles if none): open `- [ ]` items
   in `TASKS.md`, current `PLAN.md`, the last ~10 dated `MEMORY.md` entries,
   `RULES.md`.
4. `.agents/skills/*/outputs/*` — plan/implementation files are task sources;
   any plan not mentioned in a role `TASKS.md`/`MEMORY.md` is flagged
   "not linked to TASKS yet". Research/report files are context only.
5. `git status --porcelain` — uncommitted work summary.

**B2. Harness session logs** (best effort, see `references/session-sources.md`):
newest sessions for this root from Claude Code, Codex and Antigravity in the
last 3 days (or the latest one): last user/assistant exchange, unfinished
task-list items, recent plan files. One or two sentences per harness; a missing
folder is not an error, and never invent tasks.

**B3. Brief.** Print the "where were we" brief (format below). Omit empty
sections. End with one sentence: which unfinished item to resume first (most
recent, least blocked, already half done).

**B4. Role file review (bounded).** Improve the adopted role's files with at
most **5** small fixes total, e.g. tick `TASKS.md` items whose commit exists,
add a missing task for an unlinked plan, move a finished `PLAN.md` section to
`PLAN-archive.md`, fix a dead path, drop a duplicated rule. `MEMORY.md` is
append-only: add one dated entry, never rewrite old ones. Each fix is listed
in the report as `file — change — evidence`. Anything bigger becomes a
proposal, not an edit.

**B5. Next tasks.** Propose exactly 3 next tasks (What / Evidence / Done when
/ Risk), drawn from the brief first. If B1–B2 found nothing open (clean tree,
no open tasks, no unlinked plans), say so explicitly and derive the 3 from
role backlogs, `git log -5 --stat` gaps, and unused skills. Ask the user which
one to start (harness ask tool); do not start unasked.

## Outputs

All under the analysis root; plural `outputs/`, never `output/`:

| File | Content |
| --- | --- |
| `.agents/skills/welcome/state/context.md` | HEAD SHA, date, mode, role, 10-line project summary (other closing skills may update it) |
| `.agents/skills/welcome/outputs/report-YYYY-MM-DD.md` | full report of this run |
| `.agents/skills/welcome/outputs/docs-changes.md` | append-only docs edit log |

Cache rule: same SHA → reuse `context.md`, no rescan; different SHA → read
only changed files, then update.

### Chat output

```
Scope: <root> · Mode: first-time | returning (<reason>) · Role: <role|none>

## Git            last 3 commits, uncommitted warning
## Where we were  (returning) last session per harness, SHA drift
## Open tasks     role TASKS / harness task lists / unlinked plans / blocked
## Setup done     (first-time) .agents/ created, docs fixes, audit findings
## Role fixes     ≤5 edits with evidence
## Next 3 tasks   What / Evidence / Done when / Risk
```

## Stop and ask

- The role argument is ambiguous or unmatched.
- A fix would change a product decision, requirement or rationale.
- Git would be initialised on top of a large uncommitted body of work.
- Anything contains a secret, token, password or `.env` value: never copy the
  value anywhere; report file name and risk only.
- Backend/auth/deploy behaviour would have to be assumed.

## Never

- Write into a local `.claude/` (it is harness config only); skills live in
  `.agents/skills/` and the global dirs.
- `git add -A`, `--no-verify`, force push, `reset --hard`, or push without
  asking.
- Close or rewrite tasks beyond the bounded B4 fixes.
