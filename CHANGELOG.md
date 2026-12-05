# Changelog

All notable changes to dotagents are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.1.0] - 2026-12-05

### Added
- Ten canonical skills: `plan-loop`, `welcome`, `goodbye`, `sup`, `content-loop`,
  `motion-loop`, `search-audit`, `diagram-design`, `artifact-build`, `ui-optimization`.
- Ten flows in `flows/`: new-project-onboarding, daily-cycle, plan-and-delegate,
  content-creation, site-health-check, ui-polish-pass, short-video-production,
  architecture-diagram, release-artifact, skill-sync.
- Five role folders in `roles/` (product manager, content editor, frontend engineer,
  SEO specialist, video producer), each with `AGENT.md`, `RULES.md`, `KNOWLEDGE.md`,
  `MEMORY.md`, `TASKS.md`.
- Python tools in `tools/` (argparse, `--json`, mandatory `status` field), including
  `skill_sync.py` with `--install-global`, `--apply` and `--json`.
- Contract tests in `tests/` marked `static` or `live`, configured by `pytest.ini`.
- Root docs: `README.md`, `AGENTS.md`, `INSTALL.md`, `CONTRIBUTING.md`, `CHANGELOG.md`, `LICENSE` (MIT).
- Support for Claude Code, Codex and Antigravity/Gemini.
