# dotagents

A portable `.agents/` folder for AI coding agents. Clone it into your project and get a
shared set of skills, flows, roles, tools and tests that work the same way in
**Claude Code**, **Codex** and **Antigravity/Gemini**.

## What it is

dotagents is a convention plus a starter kit:

- **Skills**: ten canonical, harness-neutral skills (`SKILL.md` with frontmatter).
- **Flows**: ten Markdown recipes that chain skills and tools into repeatable procedures.
- **Roles**: five role folders with rules, knowledge, memory and a task queue.
- **Tools**: small argparse Python scripts that emit JSON with a `status` field.
- **Tests**: pytest contract tests (`static` offline, `live` online) that keep the kit consistent.

## Why

- One source of truth instead of three copies of the same prompt in three harness folders.
- Agent behavior lives in files you can review, diff and version, not in chat history.
- Project-specific facts stay in `LOCAL.md`, so you can `git pull` kit updates safely.
- Roles keep memory and rules between sessions: decisions are written down, not re-explained.

## Quick start

```bash
# from your project root
git clone https://github.com/dotagents/dotagents .agents
python .agents/tools/skill_sync.py --json                       # preview (dry run, writes nothing)
python .agents/tools/skill_sync.py --install-global            # copy skills to your harnesses
python -m pytest .agents/tests -m static                        # verify the kit
```

Then open your agent in the project and say `/welcome` (or "where were we"). On first use it
bootstraps the role files and a git baseline; later it writes a short "where were we" brief.
Full steps per harness and OS: [INSTALL.md](INSTALL.md).

## Layout

```
.agents/
  README.md  AGENTS.md  INSTALL.md  CONTRIBUTING.md  CHANGELOG.md  LICENSE
  pytest.ini
  skills/
    plan-loop/  welcome/  goodbye/  sup/  content-loop/
    motion-loop/  search-audit/  diagram-design/  artifact-build/  ui-optimization/
      (each: SKILL.md, references/, scripts/, templates/, outputs/, state/)
  flows/
    new-project-onboarding.md  daily-cycle.md  plan-and-delegate.md
    content-creation.md  site-health-check.md  ui-polish-pass.md
    short-video-production.md  architecture-diagram.md  release-artifact.md  skill-sync.md
  roles/
    01_product-manager/  02_content-editor/  03_frontend-engineer/
    04_seo-specialist/   05_video-producer/
      (each: AGENT.md, RULES.md, KNOWLEDGE.md, MEMORY.md, TASKS.md)
  tools/      argparse tools, JSON output, includes skill_sync.py
  tests/      pytest contract tests
```

## Skills

| Skill | What it does | Typical trigger |
|---|---|---|
| `plan-loop` | Seven-stage prepare-and-execute loop: improve role docs, research, pick skills/tools/tests, ask questions, write one plan, delegate to sub-agents, verify | "plan this out", `/plan-loop` |
| `welcome` | Session opener. First time: bootstrap `.agents/`, adopt a role, git baseline. Returning: "where were we" brief and next tasks | `/welcome`, "where were we" |
| `goodbye` | Session closer: improves memory and rules, suggests skills and tasks, commits (never asks before commit, asks before push) | `/goodbye`, "wrap up" |
| `sup` | Five-minute stand-up: yesterday and today as two five-row tables, then commit | `/sup`, "daily status" |
| `content-loop` | Writer-judge loop scoring SEO, GEO, AEO, hook and trust (each at least 80), then human review; includes content quality rules | "write/revise this content" |
| `motion-loop` | HTML/CSS/SVG scenes rendered with Playwright and ffmpeg into short vertical or horizontal videos; director-judge loop | "make a video", "reel" |
| `search-audit` | SEO, GEO and AEO audit of a URL or site | "audit my site", "check my SEO" |
| `diagram-design` | Branded diagrams (architecture, flow, sequence, ER, timeline and many more) as standalone HTML/SVG/PNG | "draw a diagram" |
| `artifact-build` | Builds and republishes single-file HTML artifacts from the repo's own data through a build script | "rebuild the dashboard" |
| `ui-optimization` | UI/UX critique and polish; picks five fitting libraries from a curated list (shadcn/ui, Base UI, Radix, Sonner, Vaul, cmdk, NumberFlow, pick-ui-library, Beautiful UI, RareUI, Magic UI, Aceternity UI, 21st.dev) | "polish this UI" |

## Flows

| Flow | Chains | Use it for |
|---|---|---|
| `new-project-onboarding` | welcome | First time a repo gets the kit |
| `daily-cycle` | sup, work, goodbye | Start-to-end working day |
| `plan-and-delegate` | plan-loop | Multi-part task with sub-agents |
| `content-creation` | content-loop | New or revised content to publish-ready |
| `site-health-check` | search-audit, page-head tools | Recurring SEO/GEO/AEO check |
| `ui-polish-pass` | ui-optimization | Critique and polish one screen or component |
| `short-video-production` | motion-loop | Reel, short or promo clip |
| `architecture-diagram` | diagram-design | System or process diagram |
| `release-artifact` | artifact-build | Rebuild and republish a report page |
| `skill-sync` | skill_sync.py | Propagate skills to harnesses and projects |

## Harness matrix

| Harness | Reads `AGENTS.md` | Global skills folder | Notes |
|---|---|---|---|
| Claude Code | yes (as project instructions) | `~/.claude/skills/` | Slash-style triggers (`/welcome`); do not create a project `.claude/skills/` |
| Codex | yes (native) | `~/.codex/skills/` | Reads `.agents/` content through `AGENTS.md` |
| Antigravity/Gemini | yes | `~/.gemini/antigravity/skills/` | Skills discovered from its global folder |
| Any other | yes | `~/.agents/skills/` | Cross-harness fallback location |

`skill_sync.py` copies the same canonical skills to every location that exists on your machine.

## Customizing

Put project facts (build commands, site URLs, brand tokens, output paths) in `.agents/LOCAL.md`
or `skills/<name>/LOCAL.md`. Skills read `LOCAL.md` first and it wins on conflict. Never edit the
canonical `SKILL.md` for a single project.

## Requirements

Python 3.9+ and `git`. `pytest` for the tests. Some skills need optional tools: Playwright and
ffmpeg for `motion-loop`, a browser for `search-audit`.

## Contributing and license

See [CONTRIBUTING.md](CONTRIBUTING.md). Released under the MIT License ([LICENSE](LICENSE)).
