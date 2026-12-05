---
name: sup
description: >
  Daily stand-up tour. Triggers on "/sup", "stand-up", "daily status", "what did
  we do yesterday and what should we do today". Reconstructs what was done yesterday (git history +
  conversation history) and what can be done today (git + conversation + current
  code + production if any), then prints two short tables in chat, both with the
  columns "When / What / Why / How / Net Value", exactly 5 rows each (major items
  win over minor ones when there are more than 5 changes). Finally commits any
  uncommitted changes without asking (never `git add -A`) and asks one line only
  before push. Copies itself into a repo that uses `.agents/skills/` but lacks
  `sup`. A 5-10 minute tour: it does NOT produce deep audits, full test runs or
  large refactor proposals; use `/welcome`, `/plan-loop` or `/goodbye` for those.
---

# /sup — Daily Stand-Up Tour

Just a stand-up: **what happened yesterday, what to do today, then commit.**
Target time **5-10 minutes**. The most common mistake with this skill is going
too deep; the budgets below are rules, not suggestions.

## Harness compatibility

| Harness | Conversation history | Ask tool | Sub-agents |
| --- | --- | --- | --- |
| Claude Code | `~/.claude/projects/<encoded-cwd>/*.jsonl` | `AskUserQuestion` | `Agent` (`haiku` / `sonnet` / `opus`) |
| Codex | its local session files (tail only) | its ask tool | `sol` / `terra` / `luna` |
| Antigravity / Gemini | its local session/brain files (tail only) | its ask tool | `flash_lite` / `flash` / `pro` |

This tour almost never needs sub-agents; if any, at most 5.

## Precedence and LOCAL.md

If the project has its own full `.agents/skills/sup/SKILL.md` defining a
different flow, that project-specific flow is **more specific and wins**.

If `LOCAL.md` exists in this skill folder, read it too; on conflict LOCAL.md
wins. The canonical `SKILL.md` is copied verbatim into every repo; repo-specific
rules live only in `LOCAL.md`, never in a hand-customised `SKILL.md`.

## Budgets (do not exceed)

| Step | Limit |
| --- | --- |
| Git history | One-day window + `--shortstat`. `git show` per commit only for 1-2 commits whose meaning is unclear. |
| Conversation history | Tail (`tail`) of the newest session `.jsonl`, not the whole file. |
| Code review | At most ~5 files, targeted reads. No full directory scan. |
| Production check | At most 2-3 light requests (status code, counter, home page). No full-site crawl, Lighthouse or load test. |
| Tests | **Do not run any.** This skill never runs tests. |

If evidence for an item is not found within 30 seconds, drop it and move on. A
missing row beats a late stand-up.

Sibling ceilings: `/sup` 5-10 min, `/goodbye` 15-20 min, `/plan-loop` 25-30 min.

---

## Step 0 — Global install and copy into the working repo

1. **Global install.** If `sup` is not installed in the current harness's
   global dir (`~/.claude/skills`, `~/.codex/skills`,
   `~/.gemini/antigravity/skills`, `~/.agents/skills`), copy
   `.agents/skills/sup/` from the repo (never `outputs/` or `state/`), or run
   `python .agents/tools/skill_sync.py --install-global` if that tool supports
   it.
2. **Repo copy.** If the working directory has `.agents/skills/` but no `sup/`
   under it, copy the global `sup/SKILL.md` to `.agents/skills/sup/SKILL.md`
   (the canonical source, if no global copy exists, is the main workspace's
   `.agents/skills/sup/SKILL.md`). Say it in one line ("`sup` skill added to
   this repo").

If `.agents/skills/` does not exist at all, **do not create the folder
structure**: that repo does not use the pattern; skip silently.

## Step 1 — What was done yesterday

### Sources

1. **Git history (primary).** For the working repo and any sub-project repos,
   a one-day window:
   `git log --since="<yesterday> 00:00" --until="<today> 00:00" --pretty=format:'%h | %ad | %s' --date=format:'%H:%M' --shortstat`
2. **Conversation history (secondary).** Tail of the newest `.jsonl` (see
   Harness compatibility). Catch work that never became a commit (research,
   changes on the live site, decisions) here.

### Definition of "yesterday"

The previous calendar day. If there was no activity that day, go back to **the
latest day with activity** and state which date you used in the output
("no activity yesterday; Sept 1 used as baseline").

### Major vs minor

If there are more than 5 changes, pick the **major** ones:

| Counts as major | Counts as minor |
| --- | --- |
| Visitor/user-visible behaviour change | Refactor, folder layout, renaming |
| New feature, new content, new publication | Comment/docs-only change |
| Fix of a production bug | Test-only change |
| Data-accuracy or performance fix | Formatting, dependency bump |

Do not copy commit messages verbatim; write **what changed**. Several commits
of the same work merge into one row. The yesterday table also has a **Net
Value** column: write the outcome the work delivered ("discount info became
reliable"), not which file changed.

## Step 2 — What can be done today

In addition to Step 1's sources:

3. **Current code.** Work left half-done yesterday, `TODO`/`FIXME`, obvious gaps.
4. **Production (if any).** Any error, gap, defect, performance issue or
   upcoming problem, within the budget.

Every row needs an answer to **why today**: left half-done yesterday, failing
in production, blocking the next job. No answer means it is not a row.

**Cross-check an apparently open task/TASKS item before suggesting it.** Its
text may be stale (e.g. a "meta description missing" item looked open though it
had been closed weeks earlier). `grep` `MEMORY.md` and `docs/CHANGELOG.md` (if
any) for the same topic; if a closure record exists, do not suggest it; note
the staleness in one line.

Aim for **5 major rows**. If fewer than 5 major exist, fill with minor rows and
mark them as minor in the table. **Write no row without evidence**: an invented
suggestion is worse than a short table.

## Step 3 — Commit and push

0. **Continuity cache (only if `.agents/skills/welcome/` exists).** Before
   committing, **overwrite** `.agents/skills/welcome/outputs/context.md` in the
   `/goodbye` Step 4b format (HEAD SHA + yesterday/today summary + open items);
   `/welcome` reads continuity from this file. Never write secrets; the file is
   part of the commit. Skip if the folder does not exist.
1. If `git status --porcelain` is non-empty, **commit directly without
   asking.** The message describes the work done (see the repo's
   `AGENTS.md`/`CLAUDE.md` for message rules). A commit is local and
   reversible; waiting for approval only slows the tour. Stage files by name;
   never `git add -A`.
2. If `git remote -v` is non-empty, **ask one line only for the push**; push if
   approved. If not approved, the commit stays; that is fine.
3. Sub-project repos (nested repos such as `~/projects/<repo>`) are handled in their own git
   separately; push approval is asked separately for each that has a remote.

Push is the outward-facing action that changes shared state; only it needs
approval. The commit is always automatic.

---

## Output

Print **only two tables + at most three lines of text** in chat. No long
paragraphs, no bullet-by-bullet explanations: anything outside the tables
defeats the purpose. Keep cells short (about 10 words max) or the table becomes
unreadable in a terminal.

```
## Yesterday (<date>)

| When | What | Why | How | Net Value |
| --- | --- | --- | --- | --- |
| 5 rows |

## Today

| When | What | Why | How | Net Value |
| --- | --- | --- | --- | --- |
| 5 rows |
```

- **When** (yesterday): a time, or "afternoon".
- **When** (today): suggested order/duration, e.g. "1st, ~2 h".
- **Net Value** (both tables): business outcome, not technical outcome
  ("discount info became/will become reliable", "page load got/will get
  faster"). Past tense in the yesterday table, future/expectation in today's.

Below the tables, at most three lines: the date used (if yesterday was
shifted), the Step 0 note if the skill was copied, and the commit/push result.

## Stop conditions

- Not a git repo: skip Step 3, still produce the tables.
- No activity yesterday and no earlier day to fall back to: do not leave the
  "Yesterday" table empty; write one line "no record found" and go straight to
  "Today".
- If 5 real rows do not exist, do not invent; say in one line how many were found.
- Content that looks like a secret/token/password: never write the value into any output.
- This skill is **not an audit tool**: for a broad docs/code/AI-config audit
  use `/welcome`, for session closing `/goodbye`, for a multi-step plan
  `/plan-loop`. Do not duplicate their work here.

**Never `git add -A`.** In a shared repo another session may have staged files
at the same time; `git commit` takes the whole index, while `git add <file>`
does not set scope. Read `git status --porcelain` before committing and stage
only your own files by name. After committing, confirm it landed with
`git log -1 --oneline`; do not trust command output (git maintenance errors
like `fatal: renaming pack` do not break the commit but look as if they did).
