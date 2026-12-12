# AGENTS.md - conventions for agents

This file is read first by every agent working inside a repository that contains this kit
(cloned as `.agents/`). It is also the single source of truth for how the kit itself is built.
Keep it harness-neutral and link to it from the host project's instruction file as needed (see docs/INSTALL.md).

If the host project has its own `AGENTS.md`, the file closest to the file you are editing wins.
A `LOCAL.md` (see below) overrides the canonical kit files for that project.

## Layout

```
.agents/
  AGENTS.md  LICENSE
  docs/                       README (with FAQ), INSTALL, CONTRIBUTING, CHANGELOG, ARCHITECTURE (max 5)
  skills/<name>/SKILL.md      canonical skills
  tools/<name>.py             argparse tools, JSON output (tools/_<name>.py = internal helper)
  tests/test_<name>.py        pytest contract tests
  flows/<name>.toon           machine-readable recipes chaining skills and tools (TOON)
  roles/NN_kebab-name/        AGENT.md + RULES, KNOWLEDGE, MEMORY, TASKS (.toon)
  pytest.ini                  defines the static and live markers
  LOCAL.md                    optional, project-specific overrides
```

## TOON data files

Structured kit state is written in [TOON](https://toonformat.dev) (Token-Oriented Object
Notation, spec v4.4): indentation-based objects, `key[N]: a,b` inline arrays and
`key[N]{f1,f2}:` tables with one row per line. It decodes to the JSON data model, so tools can
read, validate and run it, while it stays compact and readable for models and people.

- Read and write it with the stdlib codec `tools/_toon.py` (`loads`, `dumps`, `load`, `dump`);
  never hand-roll a parser. `python tools/toon_convert.py check <files>` validates files;
  `to-json` / `to-toon` convert; `md-flow` / `md-role` migrate legacy Markdown.
- Keep the declared counts (`[N]`) equal to the rows. Quote a value that contains a comma,
  colon, quote or bracket, starts with `-` or `#`, or looks like a number/boolean/null.
- Prose stays Markdown: `AGENT.md`, `SKILL.md`, `docs/`. Lists, tables and logs are TOON.

## Skills

- A skill is `skills/<name>/SKILL.md` with YAML frontmatter containing `name` (equal to the
  folder name) and `description` (what it does and when to trigger it).
- Each skill folder has exactly five subfolders; their contents vary per skill:
  - `references/` read-only background the skill loads on demand (Markdown, data);
  - `scripts/` Python helpers (stdlib, `--json` with `status`, `--selftest`, read-only unless
    `--write`); a vendored non-Python engine may live in a sub-folder when documented;
  - `templates/` files copied or filled in (any format the skill produces);
  - `outputs/` generated results, git-ignored (always plural, never `output/`);
  - `state/` resumable progress and caches, git-ignored.
- Generated results never go next to the canonical `SKILL.md`; no other files at skill root
  except an optional `LOCAL.md`.
- The `description` is what harnesses match against, so it must carry the trigger phrases.
- `references/`, `scripts/` and `templates/` hold exactly five entries each (a vendored engine
  folder marked with a `.vendored` file counts as one). Merge before adding a sixth.
- Generator skills are named `<medium>-gen` (`artifact-gen`, `diagram-gen`, `image-gen`,
  `video-gen`, `audio-gen`). They start with an intake of exactly five questions, each with a
  recommended default; with no user channel they take the defaults and list them as assumptions.
  Where a medium can be made either way, the skill offers `-code` (rendered from code) and
  `-generative` (prompt packs for generative models) modes.
- Project data a skill reads or writes (keyword lists, site configs, rubrics, outputs) stays
  inside the skill: `state/` for inputs and memory, `outputs/` for results. `skill_sync` never
  copies or prunes those two folders, so the data survives every sync. No `.agents/data/`.
- A consumer project's `.agents/` keeps exactly 5 flows and 5 roles, and its skills, tools and
  tests each a multiple of 5 (tests in Python only); `tools/` and `tests/` hold at most 25 files
  each, helpers and `conftest.py` included. Check with
  `python tools/agents_layout_audit.py --root <project> --consumer`.
- `python tools/skill_lint.py` checks all of the above; `--project` checks a project's copies
  (outputs allowed, `LOCAL.md` required).

## Tools

- A tool is `tools/<name>.py`, built on `argparse`. Keep the number of tools and of test files
  a multiple of five: merge or split rather than leave a stray one.
- Every tool supports `--json`. The JSON object always has a `status` field;
  consult each tool's documented values. Failure (`error` or `fail`) returns a non-zero exit code.
- Tools are read-only by default. Anything that writes needs an explicit flag such as `--apply`.
- No secrets in output. Never print token values; print only whether they are set.
- Only the Python standard library unless a tool documents an optional dependency.

## Tests

- A test is `tests/test_<name>.py`, written for pytest.
- Mark every test `@pytest.mark.static` (no network, no external state) or
  `@pytest.mark.live` (hits real servers). The markers are declared in `pytest.ini`.
- Run `python -m pytest .agents/tests -m static` before every commit that touches the kit.

## Flows

- A flow is `flows/<name>.toon`, a recipe that chains skills and tools. Keys: `name` (= file
  stem), `version`, `description`, `est_time`, `skills[N]`, `tools[N]`, `roles[N]`, `note`,
  `purpose`, `use_when`, `avoid_when`, `inputs`, `steps`, `failure`, `outputs`, `done`,
  `related{flow,why}`.
- `steps[N]{id,kind,auto,text,run}`: `id` is `s1`, `s2`, `s3a`...; `kind` is `tool`, `script`,
  `skill`, `command`, `manual` or `approval`; `auto: true` only for read-only tool/script calls;
  `run` is the exact command with `<placeholders>`, or `""`.
- Real logic stays in skills and tools; flows hold only order, output paths, verification and
  approval gates.
- `python tools/flow_lint.py` validates every flow (references, ids, kinds, write-safety;
  `--mermaid` prints a diagram). `python tools/flow_run.py <name>` walks a flow; with
  `--apply --var key=value` it runs the `auto` steps and stops at the first `approval` gate.

## Roles

- A role is `roles/NN_kebab-name/` with `AGENT.md` (Markdown: mission, scope, authority) and
  four TOON files; optionally `PLAN.toon` (finished sections move to `PLAN-archive.toon`):
  - `RULES.toon`: `rules[N]{id,added,rule}`. When the user states a new rule during work, append a
    row with the date and follow it from that turn on.
  - `KNOWLEDGE.toon`: `to_fill[N]` and `facts[N]{topic,fact,updated}`.
  - `MEMORY.toon`: append-only `entries[N]{date,title,fact,why,follow_up}`; existing rows are
    never rewritten (`skills/goodbye/scripts/memory_append.py --write` appends safely).
  - `TASKS.toon`: the live queue, `tasks[N]{id,status,title,done_at}` with status `open`, `doing`,
    `done` or `dropped`.
- `python tools/role_contract_audit.py` checks the contract.

## LOCAL.md overrides

Canonical skills describe generic behavior. Project facts (build commands, output paths, brand
tokens, site URLs, approval contacts) go in `.agents/LOCAL.md`, or in
`skills/<name>/LOCAL.md` for one skill. When a skill runs it reads its `LOCAL.md` first; on
conflict, `LOCAL.md` wins. Do not edit canonical files to hold project facts, so the kit can be
updated by `git pull`.

Every skill copied into a consumer project (`<project>/.agents/skills/<name>/`) carries a
`LOCAL.md`, even if it only says "no local overrides", so an agent can tell a synced copy from
a hand-edited one. `skill_sync.py` never copies or overwrites `LOCAL.md`.

## Commit rules

Always:
- Stage files by name; read `git status --porcelain` before committing.
- Use short imperative messages with a prefix: `feat:`, `fix:`, `docs:`, `refactor:`, `test:`.
- Save the full text of any published artifact locally in the same step.

Ask first:
- Writing to external systems (CMS, mail, cloud drives). Default is read-only.
- Pushing to any remote.

Never:
- `git add -A` or `git add .`
- `--no-verify`, force push, `git reset --hard`.
- Commit `.env`, `.env.*` (except `.env.example`) or anything holding secrets.
- Write secrets, tokens or passwords into reports, mails, logs or commits.

## Harness notes

- Claude Code: skills load from `~/.claude/skills/` (global) or are read directly from
  `.agents/skills/`. Do not create a project-local `.claude/skills/`.
- Codex: skills load from `~/.codex/skills/`; `AGENTS.md` is read natively.
- Antigravity/Gemini: skills load from `~/.gemini/antigravity/skills/`.
- Cross-harness fallback: `~/.agents/skills/`.
- `python .agents/tools/skill_sync.py --install-global` copies the skills to every location
  above that exists. See [docs/INSTALL.md](docs/INSTALL.md).
