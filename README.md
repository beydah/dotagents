<h1><img src="docs/assets/dotagents-logo.svg" width="220" alt="dotagents"></h1>

A versioned `.agents/` kit for Claude Code, Codex, and Antigravity/Gemini.

## Define once, use across agents

Write a skill once. Preview the changes, then sync the canonical files to your agent tools. Local overrides stay in place.

## Start, verify, resume

Start with `welcome`, verify against project rules, then record what changed with `goodbye`. Open the same project in your next session and pick up from its files.

[Quick start](#quick-start) · [What's inside](#whats-inside) · [Documentation](#documentation) · [Project site](https://dotagents.beydahsaglam.com)

**One checkout update, two agents.** A bike shop team shares a review skill, runs its project check, then moves from Claude Code to Codex with an open task ready.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/dotagents-promises.svg">
  <img src="docs/assets/dotagents-motion.gif" width="768" alt="A lime skill branches into three matching copies. A violet decision and task wait at a checkpoint, then continue into the next session.">
</picture>

[View the static illustration](docs/assets/dotagents-promises.svg) · [Replay on the project site](https://dotagents.beydahsaglam.com/#motion)

- **Sync proof.** The [sync test](tests/test_skill_sync.py) updates the canonical skill and checks that the destination keeps its local override.
- **Handoff proof.** The [daily cycle](flows/daily-cycle.md) records decisions and open work. [Welcome](skills/welcome/SKILL.md) reads those files in the next session.


## Quick start

Run these from your project root with Git and Python 3.9 or later installed.

1. **Clone** with `git clone https://github.com/beydah/dotagents .agents`.
2. **Preview** with `python .agents/tools/skill_sync.py --json`.
3. **Install** with `python .agents/tools/skill_sync.py --install-global` after reviewing the planned changes.

The install updates differing copies of canonical files in the target skill folders. Sync skips `LOCAL.md`, generated `outputs/`, and run `state/`.

Point your project instructions at `.agents/AGENTS.md` using the harness notes below. Open the agent in the project and invoke `welcome` by name or with `/welcome` where supported. On a first visit it can check or set up the role files. On later visits it can brief you from the existing files and Git history.

With `pytest` installed, run the offline contract checks from the project root.

```sh
python -m pytest .agents/tests -m static
```

### Global skill locations

- **Claude Code** uses `~/.claude/skills/`. Reference `.agents/AGENTS.md` from the project-root `CLAUDE.md`, for example with `@.agents/AGENTS.md`.
- **Codex** uses `~/.codex/skills/`. Reference `.agents/AGENTS.md` from the project-root `AGENTS.md`.
- **Antigravity/Gemini** is included when `~/.gemini` exists or you pass `--all-harnesses`. The target is `~/.gemini/antigravity/skills/`. Point the project rules at `.agents/AGENTS.md` as needed. Discovery and invocation depend on the harness version and configuration.
- **Cross-harness fallback** copies to `~/.agents/skills/`. Discovery depends on the harness.

See the [install guide](docs/INSTALL.md) for manual setup and troubleshooting. See the [sync flow](flows/skill-sync.md) for checking parity after a shared skill changes.

Put project-wide facts such as test commands in `.agents/LOCAL.md` and skill-specific settings in `.agents/skills/<name>/LOCAL.md`.

## What's inside

The kit ships ten each of [skills](skills/), [roles](roles/), [flows](flows/), [tools](tools/), and [test files](tests/).

| Skills | Purpose |
| --- | --- |
| [`welcome`](skills/welcome/SKILL.md), [`sup`](skills/sup/SKILL.md), [`goodbye`](skills/goodbye/SKILL.md) | Open or resume a session, build a stand-up from Git evidence, and prepare a handoff. |
| [`plan-loop`](skills/plan-loop/SKILL.md) | Plan, delegate, and verify multi-part work. |
| [`content-loop`](skills/content-loop/SKILL.md), [`search-audit`](skills/search-audit/SKILL.md) | Review content before publishing and audit pages for search readiness. |
| [`diagram-design`](skills/diagram-design/SKILL.md), [`artifact-build`](skills/artifact-build/SKILL.md), [`motion-loop`](skills/motion-loop/SKILL.md), [`ui-optimization`](skills/ui-optimization/SKILL.md) | Make diagrams, rebuild HTML artifacts, produce short videos, and polish interfaces. |

- **Roles** use a five-file contract for instructions, rules, knowledge, dated memory, and tasks. The [daily-cycle flow](flows/daily-cycle.md) shows how a handoff updates those files.
- **Flows** name their triggers, inputs, ordered steps, expected outputs, and done criteria. See [plan and delegate](flows/plan-and-delegate.md) for an example.
- **Tools and tests** give you read-only audits by default, JSON with a `status` field, and static checks for kit contracts. [CI](.github/workflows/ci.yml) runs on Linux, macOS, and Windows.

## How the pieces fit

- [AGENTS.md](https://agents.md/) gives your agent project instructions. [Agent Skills](https://agentskills.io/specification) defines how a skill is packaged. dotagents uses both conventions and adds project roles and repeatable flows.
- [Vercel Skills](https://github.com/vercel-labs/skills) and [Skillshare](https://github.com/runkids/skillshare) handle skill distribution. dotagents pairs a previewable sync with a starter kit you can inspect, including LOCAL.md overrides, role files and offline contract checks.
- [Superpowers](https://github.com/obra/superpowers) and [Spec Kit](https://github.com/github/spec-kit) provide structured development workflows. The [dotagents daily cycle](flows/daily-cycle.md) covers opening and closing a project session, with decisions and unfinished work stored in role files.

## Documentation

- [Installation](docs/INSTALL.md) and [FAQ](docs/FAQ.md)
- [Architecture and project overrides](docs/ARCHITECTURE.md)
- [Contributing](docs/CONTRIBUTING.md), [changelog](docs/CHANGELOG.md), and [releases](https://github.com/beydah/dotagents/releases)
- [MIT License](LICENSE)
