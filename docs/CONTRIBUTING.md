# Contributing to dotagents

Thanks for helping. dotagents is a plain folder of Markdown and small Python scripts, so
contributing is mostly writing clear files and keeping the contracts green.

## Ground rules

- Read [AGENTS.md](../AGENTS.md) first. It defines the conventions every skill, tool, test, flow
  and role must follow.
- Keep everything generic. No private project names, personal names, local absolute paths,
  private domains, e-mail addresses, keys or tokens in any file.
- Prefer editing an existing file to adding a new one. Do not add root-level Markdown files
  beyond README and AGENTS; long-form docs live in `docs/` (INSTALL, CONTRIBUTING, CHANGELOG,
  ARCHITECTURE). See [ARCHITECTURE.md](ARCHITECTURE.md) for how the pieces fit.
- Everything is written in English.

## What you can contribute

| Area | Where | Requirements |
|---|---|---|
| Skill | `skills/<name>/SKILL.md` | YAML frontmatter with `name` and `description`; harness-neutral; `references/` (5, one extension, `.toon`), `templates/` (5, one extension), `scripts/` (5 `.py`), `tests/` (5 `test_<script>.py`), `outputs/` |
| Tool | `tools/<name>.py` | `argparse`, `--json`, mandatory `status` field, read-only by default |
| Test | `tests/test_<name>.py` | pytest, marked `static` or `live` |
| Flow | `flows/<name>.toon` | English, verb-noun kebab-case name; purpose, trigger, inputs, steps, outputs, done criteria |
| Role | `roles/NN_kebab-name/` | `AGENT.md`, `RULES.toon`, `KNOWLEDGE.toon`, `MEMORY.toon`, `TASKS.toon` (no plan file; plans go to `skills/plan-loop/outputs/`) |

## Workflow

1. Fork the repository and create a branch (`feat/<topic>`, `fix/<topic>`, `docs/<topic>`).
2. Make the change. Add or update a test when you touch a tool or a contract.
3. Run the static suite: `python -m pytest .agents/tests -m static` (from the project that
   hosts the clone) or `python -m pytest -m static` (from the repository root; collects `tests/` and `skills/*/tests/`).
4. Commit by file name. Never use `git add -A`, `--no-verify`, `git reset --hard` or a force push.
5. Open a pull request describing what changed and why. Link the issue if there is one.

## Commit messages

Short imperative subject with a conventional prefix: `feat:`, `fix:`, `docs:`, `refactor:`,
`test:`, `chore:`. Example: `feat: add dry-run flag to skill_sync`.

## Skill quality checklist

- The `description` states when to trigger the skill, including natural-language triggers.
- Steps are numbered and each one names the tool or file it uses.
- Outputs, progress and caches go to the skill's own `outputs/` folder (plural); there is no `state/`.
- Output format priority where there is a choice: `.toon` > `.md` > `.html` > `.pdf` > `.docx` > skill-specific.
- `SKILL.md` names no harness, harness tool or compatibility table; harness details live in `tools/skill_sync.py`.
- Each script has a `tests/test_<script>.py`; `python tools/skill_lint.py` passes.
- Project-specific behavior lives in a `LOCAL.md` in the host project, never in the canonical file.
- No network call happens in a `static` test.

## Reporting issues

Include the harness (Claude Code, Codex or Antigravity/Gemini), OS, the command you ran, and
the full output. Remove any secrets first.

## License

By contributing you agree that your contribution is licensed under the MIT License.
