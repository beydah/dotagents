# AGENTS.md - conventions for agents

This file is read first by every agent working inside a repository that contains this kit
(cloned as `.agents/`). It is also the single source of truth for how the kit itself is built.
Keep it harness-neutral and link to it from the host project's instruction file as needed (see docs/INSTALL.md).

If the host project has its own `AGENTS.md`, the file closest to the file you are editing wins.
A `LOCAL.md` (see below) overrides the canonical kit files for that project.

## Layout

```
.agents/
  README.md  AGENTS.md  LICENSE
  docs/                       INSTALL, CONTRIBUTING, CHANGELOG, ARCHITECTURE, FAQ
  skills/<name>/SKILL.md      canonical skills
  tools/<name>.py             argparse tools, JSON output
  tests/test_<name>.py        pytest contract tests
  flows/<name>.md             recipes chaining skills and tools
  roles/NN_kebab-name/        role folders (AGENT, RULES, KNOWLEDGE, MEMORY, TASKS)
  pytest.ini                  defines the static and live markers
  LOCAL.md                    optional, project-specific overrides
```

## Skills

- A skill is `skills/<name>/SKILL.md` with YAML frontmatter containing `name` (equal to the
  folder name) and `description` (what it does and when to trigger it).
- Each skill folder has five subfolders: `references/` (read-only background), `scripts/`
  (helpers the skill runs), `templates/` (files copied or filled in), `outputs/` (generated
  results; always plural, never `output/`), `state/` (resumable progress and caches).
- Generated results never go next to the canonical `SKILL.md`.
- The `description` is what harnesses match against, so it must carry the trigger phrases.

## Tools

- A tool is `tools/<name>.py`, built on `argparse`.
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

- A flow is `flows/<name>.md`: a recipe that chains skills and tools.
- Required sections: Purpose, Trigger, Inputs, Steps (with the skill or tool call in each
  step), Outputs, Done criteria. Real logic stays in skills and tools; flows hold only order,
  output paths, verification and approval gates.

## Roles

- A role is `roles/NN_kebab-name/` with `AGENT.md`, `RULES.md`, `KNOWLEDGE.md`, `MEMORY.md`,
  `TASKS.md`; optionally `PLAN.md` (finished sections move to `PLAN-archive.md`).
- `RULES.md` is a bullet list. When the user states a new rule during work, append it there
  with the date and follow it from that turn on.
- `MEMORY.md` is append-only: dated entries are never rewritten.
- `TASKS.md` is the live queue: open, in progress, done.

## LOCAL.md overrides

Canonical skills describe generic behavior. Project facts (build commands, output paths, brand
tokens, site URLs, approval contacts) go in `.agents/LOCAL.md`, or in
`skills/<name>/LOCAL.md` for one skill. When a skill runs it reads its `LOCAL.md` first; on
conflict, `LOCAL.md` wins. Do not edit canonical files to hold project facts, so the kit can be
updated by `git pull`.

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
