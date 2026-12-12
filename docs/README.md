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

- A short pickup explainer, rendered from code as an MP4. [video-gen](../skills/video-gen/SKILL.md)
- A single-file HTML pickup guide, rebuilt from project data and checked before release. [artifact-gen](../skills/artifact-gen/SKILL.md)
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
- **Gemini CLI and Antigravity** are included when `~/.gemini` exists or you pass `--all-harnesses`. The targets are `~/.gemini/skills/` and `~/.gemini/antigravity/skills/`. Point the project rules at `.agents/AGENTS.md` as needed. Discovery and invocation depend on the harness version and configuration.
- **Cross-harness fallback** copies to `~/.agents/skills/`. Discovery depends on the harness.

Add `--prune` to remove files a skill no longer ships (never `LOCAL.md`, `outputs/` or `state/`). See the [install guide](INSTALL.md) for manual setup and troubleshooting. See the [onboarding flow](../flows/new-project-onboarding.toon) for syncing and checking parity after a shared skill changes.

Put project-wide facts such as test commands in `.agents/LOCAL.md` and skill-specific settings in `.agents/skills/<name>/LOCAL.md`.

## What's inside

The kit ships fifteen [skills](../skills/), ten [roles](../roles/), ten [flows](../flows/), fifteen [tools](../tools/) and fifteen [test files](../tests/). Every skill has `references/`, `scripts/` and `templates/` with at most five files each; `tools/skill_lint.py` checks it.

| Skills | Purpose |
| --- | --- |
| [`welcome`](../skills/welcome/SKILL.md), [`sup`](../skills/sup/SKILL.md), [`goodbye`](../skills/goodbye/SKILL.md) | Open or resume a session, build a stand-up from Git evidence, and prepare a handoff. |
| [`plan-loop`](../skills/plan-loop/SKILL.md) | Plan, delegate, and verify multi-part work. |
| [`content-loop`](../skills/content-loop/SKILL.md), [`search-audit`](../skills/search-audit/SKILL.md), [`site-check-up`](../skills/site-check-up/SKILL.md) | Bring content to publish quality, audit search readiness, and sweep live sites for errors. |
| [`artifact-gen`](../skills/artifact-gen/SKILL.md), [`diagram-gen`](../skills/diagram-gen/SKILL.md), [`image-gen`](../skills/image-gen/SKILL.md), [`video-gen`](../skills/video-gen/SKILL.md), [`audio-gen`](../skills/audio-gen/SKILL.md) | Generate HTML artifacts, diagrams, images, videos and audio, each from code (`-code`) or as prompt packs for generative models (`-generative`). Every generator starts with five intake questions. |
| [`video-edit`](../skills/video-edit/SKILL.md), [`ui-optimization`](../skills/ui-optimization/SKILL.md), [`ops-triage`](../skills/ops-triage/SKILL.md) | Edit real footage for delivery, polish interfaces, and triage server incidents read-only first. |

- **Roles** use a five-file contract: `AGENT.md` for instructions, plus rules, knowledge, append-only memory and tasks as [TOON](https://toonformat.dev) tables that tools can read and audit. The [daily-cycle flow](../flows/daily-cycle.toon) shows how a handoff updates those files.
- **Flows** are TOON recipes with inputs, typed steps (tool, script, skill, approval), outputs and done criteria; `flow_lint.py` validates them and `flow_run.py` walks them and runs the safe steps. See [plan and delegate](../flows/plan-and-delegate.toon) for an example.
- **Tools and tests** give you read-only audits by default, JSON with a `status` field, and static checks for kit contracts. [CI](../.github/workflows/ci.yml) runs on Linux and Windows.

## How the pieces fit

- [AGENTS.md](https://agents.md/) gives your agent project instructions. [Agent Skills](https://agentskills.io/specification) defines how a skill is packaged. dotagents uses both conventions and adds project roles and repeatable flows.
- [Vercel Skills](https://github.com/vercel-labs/skills) and [Skillshare](https://github.com/runkids/skillshare) handle skill distribution. dotagents pairs a previewable sync with a starter kit you can inspect, including LOCAL.md overrides, role files and offline contract checks.
- [Superpowers](https://github.com/obra/superpowers) and [Spec Kit](https://github.com/github/spec-kit) provide structured development workflows. The [dotagents daily cycle](../flows/daily-cycle.toon) covers opening and closing a project session, with decisions and unfinished work stored in role files.

## FAQ

### What is dotagents?
A folder of skills, flows, roles, tools and tests that you clone into a project as `.agents/`.
Your agent (Claude Code, Codex, Gemini CLI or Antigravity) reads it as shared conventions and
reusable procedures. See [ARCHITECTURE.md](ARCHITECTURE.md).

### How do I install it?
Clone it as `.agents`, then run `python .agents/tools/skill_sync.py --install-global`. Full
steps per OS and harness are in [INSTALL.md](INSTALL.md).

### Do I need Python?
Python 3.9 or newer for the tools and tests, using only the standard library. `pytest` is
needed to run the tests. Playwright and ffmpeg are optional, for `video-gen` and `audio-gen` only.

### A skill does not trigger. What should I check?
The folder name must equal the skill name, `SKILL.md` must start with YAML frontmatter, and
the skill must be copied to the harness's global folder (run `skill_sync` again). Restart the
agent session afterwards. Try naming the skill directly or using `/welcome` where the harness supports that syntax.

### How do I customize a skill for my project without forking?
Create `.agents/LOCAL.md` or `.agents/skills/<name>/LOCAL.md`. The skill reads it first and it
wins on conflict. It is never overwritten by updates. See the LOCAL.md section in
[ARCHITECTURE.md](ARCHITECTURE.md).

### How do I update the kit?
`git -C .agents pull`, then `python .agents/tools/skill_sync.py --install-global`, then run the
static tests. Your `LOCAL.md` files and your outputs are untouched.

### Will skill_sync overwrite or delete my files?
It is a dry run unless you pass `--apply` or `--install-global`. It deletes nothing unless you add
`--prune`, which removes only files the source no longer ships. It never copies `LOCAL.md`, `outputs/`, `state/` or caches, and reports the planned file changes. Applying replaces differing canonical files in targets.

### Where do generated results go?
In the skill's own `outputs/` folder (plural) and resumable progress in `state/`. Both are
gitignored. Keep a local copy of anything you publish elsewhere.

### Can I use it with only one harness?
Yes. `skill_sync` copies to every harness folder it finds; copy by hand to just one if you
prefer (the manual table is in [INSTALL.md](INSTALL.md)). See the per-harness instructions in [INSTALL.md](INSTALL.md) to expose `.agents/AGENTS.md` to your agent.

### How do I add my own skill, tool or role?
Follow the checklists in [CONTRIBUTING.md](CONTRIBUTING.md) and the contracts in
[AGENTS.md](../AGENTS.md), then run `python -m pytest tests -m static`. Keep project-specific
facts in `LOCAL.md`, not in canonical files.

## Documentation

- [Installation](INSTALL.md) and the [FAQ](#faq) above
- [Architecture and project overrides](ARCHITECTURE.md)
- [Contributing](CONTRIBUTING.md), [changelog](CHANGELOG.md), and [releases](https://github.com/beydah/dotagents/releases)
- [MIT License](../LICENSE)

## Contributors

[Beydah Sağlam](https://github.com/beydah) maintains dotagents. OpenAI Codex assisted with the README migration, documentation, and validation.
