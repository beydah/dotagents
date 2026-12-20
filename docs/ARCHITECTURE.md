# Architecture

dotagents is a plain folder of Markdown, TOON data files and small Python scripts. It has no runtime and no
server. The repository root is the `.agents/` folder itself, so every path below is relative
to that folder.

## The five building blocks

| Block | Where | What it is |
|---|---|---|
| Skill | `skills/<name>/SKILL.md` | A reusable procedure the agent loads when its trigger phrases match |
| Flow | `flows/<name>.toon` | A recipe that chains skills and tools: order, output paths, approval gates |
| Role | `roles/NN_kebab-name/` | A persistent persona with rules, knowledge, memory and a task queue |
| Tool | `tools/<name>.py` | An `argparse` script that prints JSON with a `status` field; read-only by default |
| Test | `tests/test_<name>.py` | A pytest contract check, marked `static` or `live` |

Real logic lives in skills and tools. Flows only hold order and gates. Roles hold the state
that should survive between sessions. Tests keep all of it honest.

## How they fit together

```mermaid
flowchart TD
    U[User request] --> H[Harness: Claude Code / Codex / Antigravity]
    H -->|reads| A[AGENTS.md conventions]
    H -->|adopts| R[Role: RULES, KNOWLEDGE, MEMORY, TASKS]
    H -->|matches description| S[Skill: SKILL.md]
    F[Flow recipe] -->|orders| S
    F -->|calls| T[Tools: tools/*.py]
    S -->|runs| SC[skill scripts/]
    S -->|reads| REF[references/ and templates/]
    S -->|writes| O[outputs/]
    STE[skill tests/] -.->|verify| SC
    L[LOCAL.md overrides] -.->|wins on conflict| S
    T --> J[JSON with status]
    TE[tests/ contract tests] -.->|verify| S
    TE -.->|verify| T
    SYNC[tools/skill_sync.py] -->|copies skills| G1[~/.claude/skills]
    SYNC --> G2[~/.codex/skills]
    SYNC --> G3[~/.gemini/antigravity/skills]
    SYNC --> G4[~/.agents/skills]
```

## Skill anatomy

Every skill folder has the same shape, so tools and tests can check it mechanically:

```
skills/<name>/
  SKILL.md        frontmatter (name, description) + the procedure
  references/     5 files, one extension (.toon): background loaded only when SKILL.md says "read when"
  templates/      5 files, one extension: files the skill copies or fills in
  scripts/        5 helpers: stdlib Python (argparse, --json, --selftest)
  tests/          5 pytest files, test_<script>.py, marked static
  outputs/        results, progress and caches; always plural, never output/; gitignored
```

- `name` equals the folder name. `description` carries the trigger phrases because harnesses
  match against it, and it must stay within the 1024-character frontmatter limit.
- `SKILL.md` stays short and links each reference with a "read when" hint (progressive
  disclosure), so the agent loads detail only when it needs it.
- `SKILL.md` is harness-neutral; only `tools/skill_sync.py` knows harness folders.
- Output format priority where there is a choice: `.toon` > `.md` > `.html` > `.pdf` > `.docx` > skill-specific.
- Generated results never sit next to the canonical `SKILL.md`. There is no `state/` folder.

## LOCAL.md overrides

Canonical files describe generic behavior. Project facts (build commands, URLs, brand tokens,
output paths, approval contacts) go in `.agents/LOCAL.md`, or in `skills/<name>/LOCAL.md` for
a single skill. A skill reads its `LOCAL.md` first and `LOCAL.md` wins on conflict. These
files are gitignored in this repo and never copied by `skill_sync`, so `git pull` can update
the kit without touching your project facts.

## Distribution with skill_sync

Harnesses load skills from global folders, not from `.agents/skills/`. `tools/skill_sync.py`
copies the canonical skills there:

| Harness | Target |
|---|---|
| Claude Code | `~/.claude/skills/` |
| Codex | `~/.codex/skills/` |
| Antigravity/Gemini | `~/.gemini/antigravity/skills/` (when `~/.gemini` exists) |
| Cross-harness fallback | `~/.agents/skills/` |

The default is a dry run. Either `--install-global` or `--apply` writes. It deletes only with `--prune`, never
copies `LOCAL.md`, `outputs/` or caches, and reports planned changes with an overall status. Applying replaces differing canonical files. Configure project instructions to reference `.agents/AGENTS.md` as described in [INSTALL.md](INSTALL.md).

## Contracts and audits

The static tests enforce the layout: `agents_layout_audit.py` (folder shape), `tools_audit.py`
(tool contract), `role_contract_audit.py`, `skill_parity_check.py` (the five-by-five skill
shape) and `privacy_guard_audit.py` (no private names, paths or secrets). CI runs the same
suite on Linux, Windows and macOS.
