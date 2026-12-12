# FAQ

### 1. What is dotagents?
A folder of skills, flows, roles, tools and tests that you clone into a project as `.agents/`.
Your agent (Claude Code, Codex or Antigravity/Gemini) reads it as shared conventions and
reusable procedures. See [ARCHITECTURE.md](ARCHITECTURE.md).

### 2. How do I install it?
Clone it as `.agents`, then run `python .agents/tools/skill_sync.py --install-global`. Full
steps per OS and harness are in [INSTALL.md](INSTALL.md).

### 3. Do I need Python?
Python 3.9 or newer for the tools and tests, using only the standard library. `pytest` is
needed to run the tests. Playwright and ffmpeg are optional, for `videogen` and `audiogen` only.

### 4. A skill does not trigger. What should I check?
The folder name must equal the skill name, `SKILL.md` must start with YAML frontmatter, and
the skill must be copied to the harness's global folder (run `skill_sync` again). Restart the
agent session afterwards. Try naming the skill directly or using `/welcome` where the harness supports that syntax.

### 5. How do I customize a skill for my project without forking?
Create `.agents/LOCAL.md` or `.agents/skills/<name>/LOCAL.md`. The skill reads it first and it
wins on conflict. It is never overwritten by updates. See the LOCAL.md section in
[ARCHITECTURE.md](ARCHITECTURE.md).

### 6. How do I update the kit?
`git -C .agents pull`, then `python .agents/tools/skill_sync.py --install-global`, then run the
static tests. Your `LOCAL.md` files and your outputs are untouched.

### 7. Will skill_sync overwrite or delete my files?
It is a dry run unless you pass `--apply` or `--install-global`. It never deletes anything,
never copies `LOCAL.md`, `outputs/`, `state/` or caches, and reports the planned file changes. Applying replaces differing canonical files in targets.

### 8. Where do generated results go?
In the skill's own `outputs/` folder (plural) and resumable progress in `state/`. Both are
gitignored. Keep a local copy of anything you publish elsewhere.

### 9. Can I use it with only one harness?
Yes. `skill_sync` copies to every harness folder it finds; copy by hand to just one if you
prefer (the manual table is in [INSTALL.md](INSTALL.md)). See the per-harness instructions in [INSTALL.md](INSTALL.md) to expose `.agents/AGENTS.md` to your agent.

### 10. How do I add my own skill, tool or role?
Follow the checklists in [CONTRIBUTING.md](CONTRIBUTING.md) and the contracts in
[AGENTS.md](../AGENTS.md), then run `python -m pytest tests -m static`. Keep project-specific
facts in `LOCAL.md`, not in canonical files.
