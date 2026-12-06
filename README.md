<div align="center">

<img src="docs/assets/hero.gif" alt="dotagents demo: clone the kit into .agents, run skill_sync, then type /welcome in Claude Code, Codex or Gemini" width="760">

# dotagents

**One `.agents/` folder. Ten skills, ten roles, ten flows. Shared workflows for Claude Code, Codex and Gemini.**

[![CI](https://github.com/beydah/dotagents/actions/workflows/ci.yml/badge.svg)](https://github.com/beydah/dotagents/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/beydah/dotagents)](https://github.com/beydah/dotagents/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.13-3776AB?logo=python&logoColor=white)](.github/workflows/ci.yml)
[![Works with](https://img.shields.io/badge/works%20with-Claude%20Code%20%7C%20Codex%20%7C%20Gemini-111827)](#harness-matrix)

[Quick start](#quick-start) ·
[What's inside](#whats-inside) ·
[Usage](#usage-examples) ·
[Architecture](#architecture) ·
[FAQ](#faq) ·
[Install guide](docs/INSTALL.md) ·
[Changelog](docs/CHANGELOG.md)

</div>

---

## Why dotagents

Most teams end up with the same prompt copied into three harness folders, each slightly different, none reviewed.
dotagents replaces that with a single convention and a starter kit you clone once.

- **One source of truth.** Skills are written once and synced to every harness you use.
- **Behavior in files, not in chat.** Rules, roles and recipes are Markdown you can review, diff and version.
- **Safe updates.** Project facts live in `LOCAL.md`, so `git pull` never overwrites your setup.
- **Memory between sessions.** Roles keep rules, knowledge and a task queue; decisions are written down once.
- **Tested.** Contract tests keep skills, roles and tools consistent, and CI runs on Linux, Windows and macOS.

## Quick start

```bash
# from your project root
git clone https://github.com/beydah/dotagents .agents
python .agents/tools/skill_sync.py --json             # preview changes (no writes)
python .agents/tools/skill_sync.py --install-global   # install/update global copies
python -m pytest .agents/tests -m static              # optional: verify the kit
```

Then open your agent in the project and invoke **`welcome`** (for example `/welcome` where supported). First run bootstraps the role files and a git
baseline; later runs print a short "where were we" brief. Preview without writing anything:
`python .agents/tools/skill_sync.py --json`. Per-harness and per-OS steps: [docs/INSTALL.md](docs/INSTALL.md).

## What's inside

### Skills (10)

| Skill | What it does |
|---|---|
| `welcome` | Session opener: bootstrap on first use, "where were we" brief afterwards |
| `goodbye` | Session closer: improves memory and rules, proposes tomorrow's tasks, commits |
| `sup` | Five-minute stand-up: yesterday and today as two five-row tables |
| `plan-loop` | Seven-stage plan, delegate and verify loop for multi-part tasks |
| `content-loop` | Writer-judge loop scoring SEO, GEO, AEO, hook and trust (each at least 80) |
| `search-audit` | SEO, GEO and AEO audit of a URL, including AI-crawler rules |
| `diagram-design` | Branded architecture, flow, sequence and ER diagrams as HTML/SVG/PNG |
| `artifact-build` | Rebuild single-file HTML artifacts from the repo's own data |
| `motion-loop` | Short videos from HTML/CSS/SVG scenes via Playwright and ffmpeg |
| `ui-optimization` | UI/UX critique and polish with five fitting libraries picked per run |

### Flows (10), Roles (10), Tools (10), Tests (10)

| Layer | Items |
|---|---|
| [Flows](flows/) | `new-project-onboarding` · `daily-cycle` · `plan-and-delegate` · `content-creation` · `site-health-check` · `ui-polish-pass` · `short-video-production` · `architecture-diagram` · `release-artifact` · `skill-sync` |
| [Roles](roles/) | `01_product-manager` · `02_content-editor` · `03_frontend-engineer` · `04_seo-specialist` · `05_video-producer` · `06_backend-engineer` · `07_qa-engineer` · `08_devops-engineer` · `09_data-analyst` · `10_technical-writer` |
| [Tools](tools/) | `skill_sync` · `skill_parity_check` · `agents_layout_audit` · `role_contract_audit` · `tools_audit` · `privacy_guard_audit` · `content_quality_check` · `page_head_check` · `site_page_select` · `daily_git_activity` |
| [Tests](tests/) | One pytest contract test per tool, marked `static` (offline) or `live` (network) |

Flows are Markdown recipes that chain skills and tools. Every role has `AGENT.md`, `RULES.md`, `KNOWLEDGE.md`,
`MEMORY.md` (append-only) and `TASKS.md`. Every tool is `argparse`, read-only by default, and prints JSON with a `status` field.

### Skill anatomy

Every skill is a self-contained folder:

```
skills/<name>/
  SKILL.md        frontmatter (name, description) + instructions
  references/     5 reference notes the skill reads on demand
  templates/      5 starting points to copy
  scripts/        5 stdlib Python helpers (JSON out, --selftest)
  outputs/        generated files (never synced)
  state/          run state (never synced)
```

## Usage examples

Scripts are stdlib Python, print JSON with a `status` field, stay read-only unless you pass `--write`, and offer `--selftest`.

```bash
# Plan a feature: scaffold the plan file, then lint it
python .agents/skills/plan-loop/scripts/plan_scaffold.py --title "Checkout redesign" --write
python .agents/skills/plan-loop/scripts/plan_lint.py --file .agents/skills/plan-loop/outputs/<plan>.md --json

# Daily stand-up: yesterday's commits rendered as the 5-row table
python .agents/skills/sup/scripts/git_yesterday.py --repo . --json > yesterday.json
python .agents/skills/sup/scripts/standup_table.py --input yesterday.json --json

# SEO / GEO check of a page and its robots.txt (AI crawler rules included)
python .agents/skills/search-audit/scripts/fetch_head.py --source https://example.com --json
python .agents/skills/search-audit/scripts/robots_check.py --source https://example.com --json

# Content quality gate before publishing
python .agents/skills/content-loop/scripts/readability_score.py --file draft.md --json
python .agents/skills/content-loop/scripts/leak_check.py --file draft.md --json

# Build and verify a single-file HTML artifact
python .agents/skills/artifact-build/scripts/build_artifact.py --entry page.html --out dist/page.html --write
python .agents/skills/artifact-build/scripts/html_size_budget.py --file dist/page.html --json

# Prove any script works on your machine
python .agents/skills/<skill>/scripts/<script>.py --selftest --json
```

## Harness matrix

| Harness | Reads `AGENTS.md` | Global skills folder | Notes |
|---|---|---|---|
| Claude Code | via project instructions | `~/.claude/skills/` | Slash triggers such as `/welcome`; no project `.claude/skills/` |
| Codex | yes (native) | `~/.codex/skills/` | Reads `.agents/` content through `AGENTS.md` |
| Antigravity / Gemini | via configured instructions | `~/.gemini/antigravity/skills/` | Skills discovered from its global folder |
| Any other | harness-dependent | `~/.agents/skills/` | Cross-harness fallback |

`skill_sync.py` creates the Claude, Codex and generic global skill folders as needed; the Antigravity target is included when `~/.gemini` exists or `--all-harnesses` is passed. It never deletes files. Skill discovery and invocation depend on the harness version.

## Architecture

```mermaid
flowchart LR
    Repo[".agents/ (this repo)"] --> Sync["tools/skill_sync.py"]
    Sync --> CC["~/.claude/skills"]
    Sync --> CX["~/.codex/skills"]
    Sync --> GM["~/.gemini/antigravity/skills"]
    Sync --> AG["~/.agents/skills"]
    Repo --> Roles["roles/ (rules, memory, tasks)"]
    Repo --> Flows["flows/ (recipes)"]
    Local["LOCAL.md (project facts)"] -. overrides .-> Repo
    Tests["tests/ + CI"] -. guard .-> Repo
    CC & CX & GM & AG --> Agent["Your agent: /welcome, /plan-loop, /sup ..."]
    Roles --> Agent
    Flows --> Agent
```

Deep dive: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## How it compares

| | Ad-hoc prompts | Single-harness skill pack | **dotagents** |
|---|---|---|---|
| Works across Claude Code, Codex, Gemini | copy and paste | no | **yes, one sync command** |
| Reviewable and versioned | no | partly | **yes, plain files** |
| Persistent roles, rules and memory | no | rarely | **yes** |
| Deterministic helper scripts with JSON output | no | varies | **yes, 5 scripts per skill (stdlib, `--json`, `--selftest`)** |
| Project overrides that survive updates | no | no | **yes (`LOCAL.md`)** |
| Contract tests and CI | no | rarely | **yes, 3 OS x 2 Pythons** |

## FAQ

**Does it replace my harness?** No. It is files that Claude Code, Codex and Gemini already know how to read.

**Will syncing overwrite my changes?** Applying a sync replaces differing canonical files in the target folders. Preview first and preserve edits you want to keep. `LOCAL.md` is never copied or overwritten; `outputs/` and `state/` are skipped.

**What do I need installed?** Python and `git`; `pytest` for the tests. `motion-loop` also needs Playwright and ffmpeg.

**How do I add a skill or role?** Follow the contract in [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md); the contract tests tell you what is missing.

More answers: [docs/FAQ.md](docs/FAQ.md).

## Customizing

Put project facts (build commands, site URLs, brand tokens, output paths) in `.agents/LOCAL.md` or `skills/<name>/LOCAL.md`.
Skills read `LOCAL.md` first and it wins on conflict. Never edit a canonical `SKILL.md` for one project.

## Contributing, changelog, license

- Contributions are welcome: [docs/CONTRIBUTING.md](docs/CONTRIBUTING.md)
- What changed and when: [docs/CHANGELOG.md](docs/CHANGELOG.md)
- Released under the MIT License: [LICENSE](LICENSE)

If dotagents saves you time, a star helps others find it.
