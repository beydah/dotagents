# Installing dotagents

Requirements: `git`, Python 3.9 or newer, and `pytest` if you want to run the tests
(`python -m pip install pytest`). Optional: Playwright and ffmpeg for `video-gen`, `audio-gen`, `music-gen`, `voice-gen` and `speaker-gen`.
`music-gen` asks before it downloads its free instrument recordings (about 540 MB), `voice-gen` before its two small models (about 60 MB),
`speaker-gen` before its two picture models with MediaPipe (about 136 MB, kept in `~/.cache/speaker-gen`).

## 1. Clone into your project

The repository root is the `.agents` folder itself, so clone it under that name.

```bash
cd your-project
git clone https://github.com/beydah/dotagents .agents
```

To keep it as a tracked part of your repository instead of a nested clone, remove the inner
history after cloning (`rm -rf .agents/.git` on macOS/Linux, `Remove-Item -Recurse -Force .agents\.git`
in PowerShell) and commit the folder. Or add it as a submodule:
`git submodule add https://github.com/beydah/dotagents .agents`.

Verify:

```bash
python .agents/tools/skill_sync.py --json
cd .agents && python -m pytest -m static
```

## 2. Install the skills for your harness

### Automatic (recommended)

```bash
python .agents/tools/skill_sync.py --json                      # dry run: shows what would be copied
python .agents/tools/skill_sync.py --install-global            # creates/updates global skill folders
```

Both `--install-global` and `--apply` write files. With neither flag, the command is a dry run. Review the list before applying: differing canonical files in target folders are replaced.

### Manual copy

Copy each folder from `.agents/skills/` into the global skills folder of your harness.

| Harness | Global skills folder |
|---|---|
| Claude Code | `~/.claude/skills/` |
| Codex | `~/.codex/skills/` |
| Antigravity/Gemini | `~/.gemini/config/skills/`, `~/.gemini/skills/`, `~/.gemini/antigravity/skills/` |
| Cross-harness fallback | `~/.agents/skills/` |

macOS and Linux:

```bash
mkdir -p ~/.claude/skills
cp -R .agents/skills/* ~/.claude/skills/
```

Windows (PowerShell; `~` is your user profile):

```powershell
New-Item -ItemType Directory -Force "$HOME\.claude\skills" | Out-Null
Copy-Item -Recurse -Force .agents\skills\* "$HOME\.claude\skills\"
```

Repeat with `.codex\skills`, `.gemini\antigravity\skills` or `.agents\skills` as needed.

## 3. Per harness notes

- **Claude Code**: start `claude` in the project. add a project-root `CLAUDE.md` referencing `.agents/AGENTS.md` (for example `@.agents/AGENTS.md`) if it is not already included by your project instructions.
  Invoke skills with `/welcome`, `/sup`, `/goodbye`, `/plan-loop`, or by describing the task.
- **Codex**: run `codex` in the project. Add a reference to `.agents/AGENTS.md` in the project-root `AGENTS.md`; the nested clone is not the project root. The sync tool installs skills in
  `~/.codex/skills/`.
- **Antigravity/Gemini**: open the project; skills are discovered from
  `~/.gemini/antigravity/skills/`. Point its project rules or instructions at `.agents/AGENTS.md` if needed. Discovery and invocation vary by harness version.

## 4. First run

Open your agent in the project and say `/welcome`. It detects a first-time setup, creates or
checks the role files, secures a git baseline and audits your agent configuration. Pick a role
from `.agents/roles/` (for example `01_product-manager`) when asked.

## 5. Project overrides

Create `.agents/LOCAL.md` (and optionally `.agents/skills/<name>/LOCAL.md`) for project facts:
build commands, URLs, brand tokens, output paths. It is never overwritten by updates.

## Updating

```bash
git -C .agents pull
python .agents/tools/skill_sync.py --install-global
cd .agents && python -m pytest -m static
```

## Uninstalling

Delete the `.agents/` folder and remove the copied skill folders from the global locations
listed above (the twenty-nine canonical names from this kit: `plan-loop`, `welcome`, `goodbye`,
`sup`, `content-loop`, `search-audit`, `site-check-up`, `ui-optimization`, `artifact-gen`,
`diagram-gen`, `image-gen`, `video-gen`, `audio-gen`, `music-gen`, `voice-gen`, `speaker-gen`, `ops-triage`, `wp-live-change`,
`security-audit`, `code-review`, `debug-and-verify`, `context-guard`, `release-gate`,
`blender-gen`, `codebase-rea`, `web-research`, `browser-qa`, `cli-wrap`, `canva-gen`).

## Troubleshooting

- `python` not found on Windows: use `py -3` instead, or install Python and tick "Add to PATH".
- A skill does not trigger: confirm the folder name is exactly the skill name and that
  `SKILL.md` starts with the YAML frontmatter; restart the harness session.
- Permission denied copying to `~/.claude/skills`: create the folder first, then rerun.
