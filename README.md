<h1><img src="docs/assets/dotagents-logo.svg" width="220" alt="dotagents"></h1>

A versioned `.agents/` kit for Claude Code, Codex, and Antigravity/Gemini. Keep project context in files that a later session can read. Define a skill once and sync it to your configured agent tools, then use the same project workflows to plan, make, and verify the work.

[Quick start](#quick-start) · [Five scenes](#one-project-five-scenes) · [What's inside](#whats-inside) · [Documentation](#documentation)

## One project, five scenes

A fictional bike shop is improving checkout for customers who collect their bikes in person. The team has already decided when to show pickup instructions. Checking how those instructions read on a phone is still open. Follow that decision from one agent session through a plan, three deliverables, and a handoff.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/dotagents-story-poster.png">
  <img src="docs/assets/dotagents-motion.gif" width="768" alt="Five scenes follow a bike shop checkout update from recovered context through coordinated work, a reviewed plan, three deliverables, and results ready to review.">
</picture>

[View the static poster](docs/assets/dotagents-story-poster.png) · [Explore the scenes on the project site](https://dotagents.beydahsaglam.com/#motion) · [Film source](docs/assets/src/dotagents-film.py)

### 1. Local memory

The next session reads the pickup decision from the role's `MEMORY.md` and finds the mobile check in `TASKS.md`. Those files live with the project, so a session in a different configured agent can read the same context when it opens that project. [See how welcome resumes work](skills/welcome/SKILL.md) · [Follow the daily handoff](flows/daily-cycle.md)

### 2. Orchestration

With the decision recovered, the agent reads the project's `AGENTS.md` and active role. A flow puts the relevant skills and tools in order and defines what each step hands to the next one. The team can reuse that flow the next time it changes checkout. [Read the project conventions](AGENTS.md) · [Explore the flow recipes](flows/)

### 3. Planning

Before changing checkout, `plan-loop` researches the options, clarifies scope, and writes down how the team will verify the work. The team approves the plan before implementation. Independent pieces can go to different agents, with the coordinator checking the results against the plan. [Read the planning and verification steps](skills/plan-loop/SKILL.md)

### 4. Production

The approved plan leads to three different outputs for the same checkout update.

- A short pickup explainer, rendered from code as an MP4. [motion-loop](skills/motion-loop/SKILL.md)
- A single-file HTML pickup guide, rebuilt from project data and checked before release. [artifact-build](skills/artifact-build/SKILL.md)
- Help-center copy grounded in the shop's policy and prepared for human review. [content-loop](skills/content-loop/SKILL.md)

### 5. Tools and tests

The team runs the project's mobile check and records the result for the next session. dotagents' Python tools and pytest suite also run from the shell, independent of the agent. The role audit checks the handoff file contract, and the static tests check kit behavior such as keeping local overrides during skill sync. The project check belongs to the shop's checkout. The kit checks cover the scaffolding that makes the work repeatable. [Role audit](tools/role_contract_audit.py) · [Sync tests](tests/test_skill_sync.py) · [CI workflow](.github/workflows/ci.yml)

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
