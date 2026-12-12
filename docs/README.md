<h1><img src="assets/dotagents-logo.svg" width="220" alt="dotagents"></h1>

**Carry project context between coding sessions.** Sync one canonical skill set to Claude Code, Codex, or Antigravity/Gemini. Use the same project files to plan, delegate, produce, and verify the work.

[Quick start](#quick-start) · [Five scenes](#one-project-five-scenes) · [What's inside](#whats-inside) · [Documentation](#documentation)

## One project, five scenes

A fictional bike shop is improving checkout for customers who collect their bikes in person. The team has already decided when to show pickup instructions. Checking how those instructions read on a phone is still open. Follow that decision from one agent session through a plan, three deliverables, and a handoff.

<picture>
  <source media="(prefers-reduced-motion: reduce)" srcset="assets/dotagents-story-poster.png">
  <img src="assets/dotagents-motion.gif" width="768" alt="Five scenes follow a bike shop checkout update from recovered context through coordinated work, a reviewed plan, three deliverables, and results ready to review.">
</picture>

[View the static poster](assets/dotagents-story-poster.png) · [Explore the scenes on the project site](https://dotagents.beydahsaglam.com/#motion) · [Film source](assets/src/dotagents-film.py)

### 1. Local memory

The next session reads the pickup decision from the role's `MEMORY.toon` and finds the mobile check in `TASKS.toon`. Those files live with the project, so a session in a different configured agent can read the same context when it opens that project. [See how welcome resumes work](../skills/welcome/SKILL.md) · [Follow the daily handoff](../flows/daily-cycle.toon)

### 2. Orchestration

With the decision recovered, the agent reads the project's `AGENTS.md` and active role. A flow puts the relevant skills and tools in order and defines what each step hands to the next one. The team can reuse that flow the next time it changes checkout. [Read the project conventions](../AGENTS.md) · [Explore the flow recipes](../flows/)

### 3. Planning

Before changing checkout, `plan-loop` researches the options, clarifies scope, and writes down how the team will verify the work. The team approves the plan before implementation. Independent pieces can go to different agents, with the coordinator checking the results against the plan. [Read the planning and verification steps](../skills/plan-loop/SKILL.md)

### 4. Production

The approved plan leads to three different outputs for the same checkout update.

- A short pickup explainer, rendered from code as an MP4. [videogen](../skills/videogen/SKILL.md)
- A single-file HTML pickup guide, rebuilt from project data and checked before release. [artifact-build](../skills/artifact-build/SKILL.md)
- Help-center copy grounded in the shop's policy and prepared for human review. [content-loop](../skills/content-loop/SKILL.md)

### 5. Tools and tests

The team runs the project's mobile check and records the result for the next session. dotagents' Python tools and pytest suite also run from the shell, independent of the agent. The role audit checks the handoff file contract, and the static tests check kit behavior such as keeping local overrides during skill sync. The project check belongs to the shop's checkout. The kit checks cover the scaffolding that makes the work repeatable. [Role audit](../tools/role_contract_audit.py) · [Sync tests](../tests/test_skill_sync.py) · [CI workflow](../.github/workflows/ci.yml)

## Quick start

From your project root, with Git and Python 3.9 or later:

```sh
git clone https://github.com/beydah/dotagents .agents
python .agents/tools/skill_sync.py --json
```

The second command previews the copies. Review the list, then run:

```sh
python .agents/tools/skill_sync.py --install-global
```

Point the agent at `.agents/AGENTS.md` using the notes below. Open the project and invoke `welcome`. It can set up the role files on a first visit and brief you from them on a later visit.

The sync updates differing canonical files in the target skill folders. It skips `LOCAL.md`, generated `outputs/`, and run `state/`.

Run the offline kit checks with `python -m pytest .agents/tests -m static` after installing `pytest`.


### Global skill locations

- **Claude Code** uses `~/.claude/skills/`. Reference `.agents/AGENTS.md` from the project-root `CLAUDE.md`, for example with `@.agents/AGENTS.md`.
- **Codex** uses `~/.codex/skills/`. Reference `.agents/AGENTS.md` from the project-root `AGENTS.md`.
- **Antigravity/Gemini** is included when `~/.gemini` exists or you pass `--all-harnesses`. The target is `~/.gemini/antigravity/skills/`. Point the project rules at `.agents/AGENTS.md` as needed. Discovery and invocation depend on the harness version and configuration.
- **Cross-harness fallback** copies to `~/.agents/skills/`. Discovery depends on the harness.

See the [install guide](INSTALL.md) for manual setup and troubleshooting. See the [sync flow](../flows/skill-sync.toon) for checking parity after a shared skill changes.

Put project-wide facts such as test commands in `.agents/LOCAL.md` and skill-specific settings in `.agents/skills/<name>/LOCAL.md`.

## What's inside

The kit ships ten [skills](../skills/), ten [roles](../roles/), ten [flows](../flows/), thirteen [tools](../tools/) and their [test files](../tests/).

| Skills | Purpose |
| --- | --- |
| [`welcome`](../skills/welcome/SKILL.md), [`sup`](../skills/sup/SKILL.md), [`goodbye`](../skills/goodbye/SKILL.md) | Open or resume a session, build a stand-up from Git evidence, and prepare a handoff. |
| [`plan-loop`](../skills/plan-loop/SKILL.md) | Plan, delegate, and verify multi-part work. |
| [`content-loop`](../skills/content-loop/SKILL.md), [`search-audit`](../skills/search-audit/SKILL.md) | Review content before publishing and audit pages for search readiness. |
| [`diagram-design`](../skills/diagram-design/SKILL.md), [`artifact-build`](../skills/artifact-build/SKILL.md), [`videogen`](../skills/videogen/SKILL.md), [`audiogen`](../skills/audiogen/SKILL.md), [`ui-optimization`](../skills/ui-optimization/SKILL.md) | Make diagrams, rebuild HTML artifacts, produce short videos, and polish interfaces. |

- **Roles** use a five-file contract: `AGENT.md` for instructions, plus rules, knowledge, append-only memory and tasks as [TOON](https://toonformat.dev) tables that tools can read and audit. The [daily-cycle flow](../flows/daily-cycle.toon) shows how a handoff updates those files.
- **Flows** are TOON recipes with inputs, typed steps (tool, script, skill, approval), outputs and done criteria; `flow_lint.py` validates them and `flow_run.py` walks them and runs the safe steps. See [plan and delegate](../flows/plan-and-delegate.toon) for an example.
- **Tools and tests** give you read-only audits by default, JSON with a `status` field, and static checks for kit contracts. [CI](../.github/workflows/ci.yml) runs on Linux and Windows.

## How the pieces fit

- [AGENTS.md](https://agents.md/) gives your agent project instructions. [Agent Skills](https://agentskills.io/specification) defines how a skill is packaged. dotagents uses both conventions and adds project roles and repeatable flows.
- [Vercel Skills](https://github.com/vercel-labs/skills) and [Skillshare](https://github.com/runkids/skillshare) handle skill distribution. dotagents pairs a previewable sync with a starter kit you can inspect, including LOCAL.md overrides, role files and offline contract checks.
- [Superpowers](https://github.com/obra/superpowers) and [Spec Kit](https://github.com/github/spec-kit) provide structured development workflows. The [dotagents daily cycle](../flows/daily-cycle.toon) covers opening and closing a project session, with decisions and unfinished work stored in role files.

## Documentation

- [Installation](INSTALL.md) and [FAQ](FAQ.md)
- [Architecture and project overrides](ARCHITECTURE.md)
- [Contributing](CONTRIBUTING.md), [changelog](CHANGELOG.md), and [releases](https://github.com/beydah/dotagents/releases)
- [MIT License](../LICENSE)

## Contributors

[Beydah Sağlam](https://github.com/beydah) maintains dotagents. OpenAI Codex assisted with the README migration, documentation, and validation.
