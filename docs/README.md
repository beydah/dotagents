<img src="./assets/banner.svg" alt="dotagents — Portable .agents/ Layer" width="100%" />

# dotagents

Keep project conventions, open tasks and reusable skills in one `.agents/` folder. A new coding session can read the same handoff even when you switch from Claude Code to Codex or Gemini.

[Quick start](#quick-start) · [Interactive example](https://dotagents.beydahsaglam.com/#motion) · [Token benchmark](#token-benchmark) · [Documentation](#documentation)

## What happens when you switch tools?

A real example from a chat UI fix. The API returned HTTP 200, yet the reply never appeared. Here is one way to carry that investigation across sessions.

| Step | Project evidence | Next action |
| --- | --- | --- |
| Capture | The server sends `delta`. The UI expects `chunk`. | Record the mismatch and browser acceptance check in the role’s `TASKS.toon`. |
| Resume | [welcome](../skills/welcome/SKILL.md) reads the open task and Git changes. | Ask the next agent to handle the event the server actually sends. |
| Verify | A browser fixture replays a `delta` event. | Confirm the answer is visible, then record the result with [goodbye](../skills/goodbye/SKILL.md). |

You choose what to record. Keep private session history local. See the [daily cycle](../flows/run-daily-cycle.toon) and [project conventions](../AGENTS.md).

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

The sync updates differing canonical files in the target skill folders. It copies `SKILL.md`, `references/`, `scripts/`, `templates/` and `tests/`, and skips `LOCAL.md` and `outputs/`.

Run the offline kit checks with `python -m pytest -m static` from `.agents/` after installing `pytest`; it collects the kit tests and every skill's own `tests/`.


### Global skill locations

- **Claude Code** uses `~/.claude/skills/`. Reference `.agents/AGENTS.md` from the project-root `CLAUDE.md`, for example with `@.agents/AGENTS.md`.
- **Codex** uses `~/.codex/skills/`. Reference `.agents/AGENTS.md` from the project-root `AGENTS.md`.
- **Gemini CLI and Antigravity** are included when `~/.gemini` exists or you pass `--all-harnesses`. The targets are `~/.gemini/skills/`, `~/.gemini/config/skills/` (Antigravity global discovery), and `~/.gemini/antigravity/skills/`. Point the project rules at `.agents/AGENTS.md` as needed. Discovery and invocation depend on the harness version and configuration.
- **Cross-harness fallback** copies to `~/.agents/skills/`. Discovery depends on the harness.

Add `--prune` to remove files a skill no longer ships (never `LOCAL.md` or `outputs/`; a leftover empty `state/` from older versions is removed, one with data is reported). See the [install guide](INSTALL.md) for manual setup and troubleshooting. See the [onboarding flow](../flows/onboard-new-project.toon) for syncing and checking parity after a shared skill changes.

Put project-wide facts such as test commands in `.agents/LOCAL.md` and skill-specific settings in `.agents/skills/<name>/LOCAL.md`.

## Token benchmark

### Five formats, one table

<img src="assets/format-study.svg" width="100%" alt="CSV 2659, DOCX extracted text 2712, TOON 2944, Markdown 3276, compact JSON 3703 tokens.">

We took 109 public rules from ten roles at [14d9c1a](https://github.com/beydah/dotagents/tree/14d9c1a/roles). All five decoders restored every field in order. CSV used the fewest tokens on this flat table. TOON used 20.5% fewer tokens than compact JSON.

| Format | Input tokens | Bytes | Encode ms | Decode ms | Round trip |
| --- | ---: | ---: | ---: | ---: | --- |
| TOON | 2,944 | 11,701 | 5.109 | 10.361 | 109/109 |
| Compact JSON | 3,703 | 15,182 | 0.313 | 0.138 | 109/109 |
| Markdown table | 3,276 | 12,282 | 0.184 | 0.290 | 109/109 |
| CSV | 2,659 | 11,250 | 0.591 | 0.406 | 109/109 |
| DOCX table | 2,712 | 38,877 | 245.866 | 115.031 | 109/109 |

DOCX tokens count tab-separated text extracted from the table. Bytes count the saved file. Times are medians of 21 in-memory runs on Windows AMD64 with Python 3.14.6. They depend on the library and hardware. The benchmark uses o200k_base.

### How much role context does one QA task need?

We kept a 27-token browser regression request fixed and varied only the role files. This simulation measures input size. It does not measure answer quality or assume a tool loads every file by default.

| Context supplied | Files | Total input tokens |
| --- | ---: | ---: |
| Request only | 0 | 27 |
| QA rules | 1 | 300 |
| QA role | 5 | 1,456 |
| All ten roles | 50 | 14,321 |

[Explore both experiments](https://dotagents.beydahsaglam.com/#tokens) · [Read the benchmark code](assets/src/format-study.py)

Run from a full clone using Python 3.11+ in a virtual environment.

```sh
python -m pip install tiktoken==0.14.0 python-docx==1.2.0
python docs/assets/src/format-study.py
```

### Earlier study with rules and flows

<img src="assets/dotagents-promises.svg" width="100%" alt="TOON 15,811 input tokens, compact JSON 16,946, two-space JSON 22,096.">

We decoded ten role rule files and ten flows at `ae4865b`, verified data equivalence and counted each file separately with tiktoken 0.14.0 (`o200k_base`). The savings depend on data shape. These counts measure prompt size only.

| Dataset | TOON | Compact JSON | Two-space JSON |
| --- | ---: | ---: | ---: |
| Role rules | 2,733 | 3,211 | 4,650 |
| Flows | 13,078 | 13,735 | 17,446 |

[Run the comparison](assets/src/benchmark.py) · [Explore the chart](https://dotagents.beydahsaglam.com/#tokens)

## What's inside

Each of the 29 shared skills has five templates, five references, five script entries and five static test files. A vendored engine counts as one entry. Use TOON for structured handoffs and reports. Runnable configs, media and tool entry points keep their native format. [Browse the five welcome templates](../skills/welcome/templates/).


The kit ships twenty-nine [skills](../skills/), ten [roles](../roles/), fifteen [flows](../flows/), fifteen [tools](../tools/) and fifteen [test files](../tests/). Every skill has `references/`, `scripts/`, `templates/` and `tests/` with five items each; `tools/skill_lint.py` checks it.

| Skills | Purpose |
| --- | --- |
| [`welcome`](../skills/welcome/SKILL.md), [`sup`](../skills/sup/SKILL.md), [`goodbye`](../skills/goodbye/SKILL.md) | Open or resume a session, build a stand-up from Git evidence, and prepare a handoff. |
| [`plan-loop`](../skills/plan-loop/SKILL.md), [`context-guard`](../skills/context-guard/SKILL.md) | Plan, delegate and verify multi-part work while keeping startup tokens, prompt bloat and trigger overlaps bounded. |
| [`security-audit`](../skills/security-audit/SKILL.md), [`code-review`](../skills/code-review/SKILL.md), [`debug-and-verify`](../skills/debug-and-verify/SKILL.md), [`release-gate`](../skills/release-gate/SKILL.md) | Run adversarial security audits, independent multi-lens code reviews, root-cause debugging under the Iron Law, and web/mobile pre-ship gates. |
| [`codebase-rea`](../skills/codebase-rea/SKILL.md), [`web-research`](../skills/web-research/SKILL.md), [`browser-qa`](../skills/browser-qa/SKILL.md), [`cli-wrap`](../skills/cli-wrap/SKILL.md) | Reverse-engineer codebases with line citations, run primary-source research, gate live browser viewports/CWV, and wrap workflows into JSON-first CLIs. |
| [`content-loop`](../skills/content-loop/SKILL.md), [`search-audit`](../skills/search-audit/SKILL.md), [`site-check-up`](../skills/site-check-up/SKILL.md) | Bring content to publish quality, audit SEO/GEO/AEO readiness, and sweep live sites for errors. |
| [`artifact-gen`](../skills/artifact-gen/SKILL.md), [`diagram-gen`](../skills/diagram-gen/SKILL.md), [`image-gen`](../skills/image-gen/SKILL.md), [`video-gen`](../skills/video-gen/SKILL.md), [`audio-gen`](../skills/audio-gen/SKILL.md), [`music-gen`](../skills/music-gen/SKILL.md), [`voice-gen`](../skills/voice-gen/SKILL.md), [`speaker-gen`](../skills/speaker-gen/SKILL.md), [`blender-gen`](../skills/blender-gen/SKILL.md), [`canva-gen`](../skills/canva-gen/SKILL.md) | Generate HTML artifacts, diagrams, images, videos, sound effects, music played by real instruments, repaired and cleaned speech, finished speaker videos with captions, label, end card and cover, and 3D Blender scenes (`-code` or `-generative`), and design in Canva with font, text and page checks. Every generator starts with five intake questions. |
| [`wp-live-change`](../skills/wp-live-change/SKILL.md), [`ui-optimization`](../skills/ui-optimization/SKILL.md), [`ops-triage`](../skills/ops-triage/SKILL.md) | Change live WordPress sites with backup, read-back and rollback, keep one button, field and color standard across a project and polish its interfaces, and triage server incidents read-only first. |

- **Roles** use a five-file contract: `AGENT.md` for instructions, plus rules, knowledge, append-only memory and tasks as [TOON](https://toonformat.dev) tables that tools can read and audit. The [run-daily-cycle flow](../flows/run-daily-cycle.toon) shows how a handoff updates those files.
- **Flows** are TOON recipes with inputs, typed steps (tool, script, skill, approval), outputs and done criteria; `flow_lint.py` validates them and `flow_run.py` walks them and runs the safe steps. See [plan and delegate](../flows/plan-and-delegate-work.toon) for an example.
- **Tools and tests** give you read-only audits by default, JSON with a `status` field, and static checks for kit contracts. [CI](../.github/workflows/ci.yml) runs on Linux and Windows.

## How the pieces fit

- [AGENTS.md](https://agents.md/) gives your agent project instructions. [Agent Skills](https://agentskills.io/specification) defines how a skill is packaged. dotagents uses both conventions and adds project roles and repeatable flows.
- [Vercel Skills](https://github.com/vercel-labs/skills) and [Skillshare](https://github.com/runkids/skillshare) handle skill distribution. dotagents pairs a previewable sync with a starter kit you can inspect, including LOCAL.md overrides, role files and offline contract checks.
- [Superpowers](https://github.com/obra/superpowers) and [Spec Kit](https://github.com/github/spec-kit) provide structured development workflows. The [dotagents daily cycle](../flows/run-daily-cycle.toon) covers opening and closing a project session, with decisions and unfinished work stored in role files.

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
needed to run the tests. Playwright and ffmpeg are optional, for `video-gen`, `audio-gen`, `music-gen`, `voice-gen` and `speaker-gen` only.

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
`--prune`, which removes only files the source no longer ships. It never copies `LOCAL.md`, `outputs/` or caches, and reports the planned file changes. Applying replaces differing canonical files in targets.

### Where do generated results go?
In the skill's own `outputs/` folder (plural), together with resumable progress and caches. It is
gitignored. Where the skill has a choice the format priority is `.toon` > `.md` > `.html` > `.pdf` > `.docx` > a skill-specific format. Keep a local copy of anything you publish elsewhere.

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
