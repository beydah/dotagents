# Changelog

All notable changes to dotagents are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- `speaker-gen` skill (29th): one settings file turns a clip of a person talking to the camera into a finished vertical video and a
  matching cover. `portrait.py` scores every third frame (eyes, smile, calm mouth, glare on glasses, sharpness, silence) and cuts the
  person out locally (MODNet, Apache-2.0, with a second pass for hair); the face is placed by measurement, no numbers by hand. Six covers
  and six end cards share one core that keeps text readable, shrinks it to fit and follows the beats of the music; the least recently used
  design is chosen for each video. Covers fail when text, logo or face leaves the 1:1 crop. One event file serves a series; every step
  remembers its inputs, so a new address redraws one end card. Exposures follow measured motion (a third fewer pictures than fixed
  windows), browsers are limited by free memory. Landscape recordings get a page window, HDR phone clips are converted. Caption text is
  drawn at the size its box was measured for (`ass_scale`). 86 tests.
- `voice-gen` skill (28th): repairs wrong or doubled words with the speaker's own sounds. Letter times come from a small model
  trained on the recording itself (no download; half of the times within 9 ms of cuts made by hand), a planner finds donor syllables
  and builds three options per place, speech recognition ranks them, and a page shows them next to the old sound. Its own pitch and
  length tool keeps every sample outside the edit identical. `check.py lips` follows the mouth through head turns and says how
  many ms p, b and m miss the closed lips; `check.py voice` compares with the speaker's own windows. `clean.py` removes hum, rumble
  and noise by a bounded amount and levels scenes. `voice_gen.py reference` cuts the best clip to show another model a voice.
- `music-gen` skill (27th): original music in code played by real instruments. A pinned selection of CC0 recordings (VSCO 2 CE and
  VCSL, 43 articulations, downloaded only after a yes) goes through a composer (12 styles, phrase harmony with cadences, voice
  leading by shortest path, one developed motif, energy table, an ending that lands on a chosen picture moment), a performer
  (human timing and touch), a mixer and a judge that scores 13 measurements. `music_gen.py make` gives three different options
  with previews; `listen.py --beats` and `music_gen.py loop` moved here from `audio-gen`.
- `audio-gen` v3 owns effects and the final mix: `sfx.py` (26 layered effects, each with an anchor that sits on the event frame,
  every use another take, tonal ones in key), `audio_mix.py` (voice chain, ducking with a dip for consonants, loudness, mux, and
  a report of cues that are buried or stick out), taste limits in `cue_check.py`.
- `video-gen` v11: `motion_check.py pace` (opening, shot lengths, cuts against the beat within one frame), `edit_footage.py captions`
  (transcript to karaoke with measured widths, balanced lines, readable times), writing checks in `prompt_pack.py` (vague words,
  camera, light, character drift, speech length, a plan for Turkish speech); the five reel scores use `music-gen` when its
  instrument pack is ready and keep the built-in synths as a spare.
- `video-gen` reel pipeline, now the default `-code` path for 10-25 s social video: `motion_render.py reel new`
  (working starter + helpers), `reel check` (clipped text, cover frame, safe area, determinism, beat-aligned cuts,
  closing hold), `reel render` (HyperFrames, -14 LUFS, 2 fps contact sheet) and `motion_audio.py reel` (original
  score in 5 styles + 11 effects from the composition's `cues` block). Recipe: `references/code-mode.toon` §11.
- Role `05_video-producer`: rules R12-R15.
- `canva-gen` skill (26th): designs through the Canva connector with fonts checked for Turkish letters before
  generation, the text compared letter by letter, every page viewed as an image and scored, and licence checks.
  Font table measured from 154 Google Fonts families.
- `video-gen` v10: reel helpers `impact` (three tiers of a landing), `burst` (confetti, spark, dust) and `wipe` (six
  covering transitions), all closed form so any seek order renders the same frame; `motion_check.py loop` judges a loop
  seam and names the best cut; finished files are measured for large flashes (WCAG 2.3.1). Recipe: `code-mode.toon` §12.
- `audio-gen`: `beat_grid.py --audio` measures tempo and first beat of a music file, `audio_compose.py loop` cuts a
  seamless loop of whole bars, repeated effects vary in pitch and level, `-ai` mode documents ACE-Step 1.5.
- `image-gen`: `asset_budget.py --files` measures finished images (size, weight, real transparency, margin) and writes a
  side-by-side sheet; `transparent` field in prompt packs; art-direction axes, drift signals and an origin record.
- `canva-gen` v2: observable `look` axes in the brief, `page_drift` hard fail for sets, origin of AI images in the delivery.
- `canva-gen` v3, from a real print job: several proposals in one brief (`options`; every page carries all the text, each
  gets its own checks and prompt, the weakest one decides the score), the reference's page size is kept unless the user
  asked otherwise, a `build` route with steps and edit facts for pages made with edit code, five information poster
  layouts, the text read straight from the PDF (`text_verify.py --pdf --write`), and a measured print PDF in
  `delivery_check.py` (page size, bleed, fonts, smallest text, image resolution; needs PyMuPDF, otherwise reported as
  not measured). Scores from before the last change and split delivery records no longer pass.
- Sources of these ideas (rewritten, no code copied): patch-gg/pixelfx, htdt/godogen, rehan-remade/universal-modder,
  majidmanzarpour/threejs-game-skills, Donchitos/Claude-Code-Game-Studios, ACE-Music/ACE-Step-1.5 (MIT) and
  gamedev-skills/awesome-gamedev-agent-skills (Apache-2.0).
- `ui-optimization` v6, built like `security-audit` (modes, measured coverage, disproof pass, gate): `ui_consistency.py`
  measures how much a project really uses its shared button, field and card, lists look-alike recipes, one class copied into
  several page files, literals outside the tokens and places where the browser's own design shows, and compares with a saved baseline (`scan`, `baseline`, `check`;
  new drift = error, old drift = warning). `snippet` + `rendered` compare the computed look of live pages. Deliberate
  differences carry `ui-exception: <reason>` in code. The owner of each family is written in `ui-registry.toon`.
- `ui-optimization` reuse ladder (idea: DietrichGebert/ponytail, MIT, rewritten) with one change: the browser default is
  never a rung. `skill_docs.py section <file>#<id>` prints one part of the 600 KB references.

### Changed
- `skill_sync.py --project` creates a missing `LOCAL.md` stub and `outputs/` folder once, so a newly synced skill passes
  `skill_lint.py --project`; existing files are never touched.
- `tools_audit.py` follows shared `_helper` modules when it checks for argparse and `--json`, and accepts a tool
  that is tested in a shared test file.
- Skill self-tests in `test_tools_audit.py` run side by side; the checks are the same.
- `ui-optimization`: `SKILL.md` went from 19 KB to under 9 KB, every command kept (long setup text is now
  `design-foundations#design-workflow`). The five library picks stay mandatory, each with an action (`reuse`,
  `use-installed`, `add`, `pattern`). Renamed: `ui-libraries.toon` -> `consistency-and-libraries.toon`; `stack_detect.py`
  is part of `library_select.py --root`; `report_check.py` -> `skill_docs.py report`; two report templates -> `ui-report.toon`.
- Flow `polish-ui` v4: consistency gate before and after the edit, fixed engine paths (`scripts/engine/impeccable`).
- Consumer size contract: a skill count that is not a multiple of 5 is now a warning (tools and tests still fail).
- Flow `produce-short-video` v4 follows the reel path; removed references to files that no longer exist
  (`spec.json` template, `judge-rubric.md`).
- `video-gen` motion rule: "always in motion" applies to the picture, a landed headline stays still.
- `image-gen` model limits re-read from vendor docs on 2026-12-23: Nano Banana 3 added as default, GPT Image 2.6 sizes and
  transparency, Imagen removed.

### Removed
- `audio-gen`: `audio_compose.py` (synthesised music beds) and `beat_grid.py`; use `music-gen`.

### Fixed
- `flow_lint.py --root <repository>` finds the `.agents/` folder; a folder without flows now fails instead of passing empty.

## [0.4.0] - 2026-12-20

### Added
- Expanded canonical skills from 15 to 25 (strict multiple-of-5 kit contract), each with 5 TOON references, 5 TOON templates, 5 stdlib `--json`/`--selftest` scripts and 5 static pytest suites:
  - `security-audit`, `code-review`, `debug-and-verify`, `context-guard`, `release-gate`,
  - `blender-gen` (`-code` headless `bpy` + `-generative` 3D prompt packs, 5-question intake),
  - `codebase-rea`, `web-research`, `browser-qa`, `cli-wrap`.
- Added 5 new English verb-noun TOON flows (10 -> 15): `run-security-audit`, `review-code-changes`,
  `verify-release-readiness`, `audit-context-and-codebase`, `produce-3d-and-research`.
- `tools/skill_lint.py` now parses multi-line folded YAML frontmatter descriptions and enforces the
  1024-character frontmatter `description` ceiling (`description-length`).
- `tools/skill_sync.py` and `tools/skill_parity_check.py` now also target and verify
  `~/.gemini/config/skills/` (Antigravity global discovery root) alongside `~/.gemini/skills/` and
  `~/.gemini/antigravity/skills/`.

### Changed
- Upgraded 5 existing skills:
  - `ui-optimization`: added Hallmark/anti-AI-slop floor reference and `scripts/tokens_check.py --css` static checks (`transition: all`, `100vw`, `:focus-visible`, `prefers-reduced-motion`, generic purple-blue gradients).
  - `search-audit`: `scripts/robots_check.py` now separates `crawler_tiers` (`search_retrieval` vs `training` vs `user_fetchers`) and flags accidentally blocked AI search retrieval bots; enriched `geo-checklist.toon`.
  - `video-gen`: added `motion_check.py --check-cues` pacing/SFX density gate and product-inspection shotcraft direction in `code-mode.toon`.
  - `diagram-gen`: `scripts/self_check.py` reports non-blocking editorial warnings (drop-shadow clutter, missing `viewBox`); enriched `style-guide.toon`.
  - `image-gen`: added `github_social` (1280x640) and `poster` (1080x1528) presets plus source-data cover boundary rule `L8`.
- `tools/skill_sync.py` and `tools/skill_parity_check.py` updated `CANONICAL_SKILLS` to all 25 skills.

### Changed (breaking)
- New skill folder contract: `references/` (5 files, one extension, `.toon`), `templates/`
  (5 files, one extension), `scripts/` (5 `.py`), new `tests/` (5 `test_<script>.py`, static),
  `outputs/`. `state/` is retired; its data moves to `outputs/`. `skill_lint.py`,
  `agents_layout_audit.py`, `tools_audit.py` and `skill_parity_check.py` enforce it;
  `skill_sync.py` copies `tests/` and `--prune` removes empty leftover `state/` folders.
- `SKILL.md` is harness-neutral; `skill_lint.py` warns on harness names and harness tool names.
- `pytest.ini` collects `tests/` and `skills/` (`--import-mode=importlib`).
- Roles drop `PLAN.toon` / `PLAN-archive.toon`; plans live in `skills/plan-loop/outputs/`.
- Flows renamed to English verb-noun: `run-daily-cycle`, `onboard-new-project`,
  `plan-and-delegate-work`, `publish-artifact`, `draw-architecture-diagram`, `create-content`,
  `check-site-health`, `polish-ui`, `produce-short-video`, `deliver-video`.
- Output format priority: `.toon` > `.md` > `.html` > `.pdf` > `.docx` > skill-specific.

### Changed
- `video-edit` merged into `video-gen` as `-edit` mode: one `scripts/edit_footage.py` replaces
  `video_edit.py`, `subtitles.py`, `transcribe.py`, `frames.py` and `timeline_length.py`;
  `motion_assets.py` became `motion_check.py import`; one `templates/report.toon` for all modes.
- New skill `wp-live-change`: safe live WordPress changes (backup, transport ladder, read-back,
  changelog, rollback), merged from four project skills.
- `artifact-gen`: paged (slide-style) artifact shell `templates/paged-artifact.html` with `build_artifact.py --paged-build/--paged-check`;
  `build-record.toon` merges the verify checklist and changelog entry (templates stay at 5).
- Project data lives in the skill's own `outputs/`; the short-lived `.agents/data/`
  folder is gone.
- `agents_layout_audit.py --consumer` checks a project's size contract: exactly 5 flows and 5
  roles, skills/tools/tests in multiples of 5 with at most 25 files in tools/ and tests/,
  Python-only tests, no `data/` folder.

## [0.3.0] - 2026-12-12

### Changed (breaking)
- Fifteen canonical skills. Generators follow `<medium>-gen`: `artifact-build` is now
  `artifact-gen`, `diagram-design` is `diagram-gen`, `videogen` is `video-gen`, `audiogen` is
  `audio-gen`; old names stay as trigger words.
- Every generator starts with an intake of five questions with recommended defaults.
- `references/`, `scripts/`, `templates/` hold at most five files per skill; `diagram-gen`
  templates went from ~150 files to 5 galleries, `video-gen` references from 11 to 5.
- `welcome`: `role_stub.py` merged into `agents_bootstrap.py --role`, role templates into one
  `role-skeleton.txt`. `goodbye`: `session_summary.py` merged into `tomorrow_tasks.py --summary`.
- Roles `09_data-analyst` and `10_technical-writer` replaced by `09_designer` and
  `10_personal-assistant`, the roles used most in practice.
- Flow `skill-sync` replaced by `video-delivery`; all flows rewritten with `trigger` and `limits`,
  intake and approval steps, and only read-only steps marked `auto`.
- `docs/FAQ.md` folded into the README (docs/ holds five files).

### Added
- `image-gen` skill with `-code` (HTML/SVG rendered to PNG at platform sizes) and `-generative`
  (prompt packs for current image models) modes.
- `video-edit`, `site-check-up` and `ops-triage` skills, generalised from real projects with
  self-contained scripts.
- `tools/skill_lint.py` (skill contract: frontmatter, five subfolders, file limits, intake) in CI;
  `tests/test_toon.py` split from `test_toon_convert.py` (15 tools, 15 test files).

### Changed (breaking)
- `motion-loop` is replaced by `videogen` (same `-code` HTML scene pipeline plus a `-generative`
  Veo/Kling prompt mode); `audiogen` joins the kit for code-composed music beds and SFX.
- Flows are now TOON files (`flows/<name>.toon`, https://toonformat.dev) with typed steps
  `{id,kind,auto,text,run}`; the Markdown flows and their hand-drawn mermaid diagrams are gone
  (`flow_lint.py --mermaid` generates diagrams).
- Role `RULES`, `KNOWLEDGE`, `MEMORY`, `TASKS` (and `PLAN`) are TOON tables; `AGENT.md` stays
  Markdown. Existing memory entries were carried over unchanged.
- `welcome` role templates, `role_stub.py`, `continuity_scan.py`, `goodbye`'s
  `memory_append.py` and `tomorrow_tasks.py` read and write the TOON role files.
- `role_contract_audit.py` validates TOON role files and fails on legacy Markdown ones;
  `agents_layout_audit.py` requires `.toon` flows and accepts `_helper.py` modules.

### Added
- `skill_sync.py --prune` removes files that the source no longer has from synced skill folders
  (never `LOCAL.md`, `outputs/`, `state/`, never other skills); Gemini CLI (`~/.gemini/skills`)
  is now a target next to Antigravity.
- CI uses `actions/checkout@v5` and `actions/setup-python@v6` (Node 24).
- `tools/_toon.py`: stdlib TOON codec (spec v4.4 subset, strict counts).
- `tools/toon_convert.py`: TOON/JSON conversion, validation and Markdown migration.
- `tools/flow_lint.py`: flow schema and reference checks, generated mermaid.
- `tools/flow_run.py`: dry-run walker and safe executor for `auto` steps with approval gates.
- `goodbye` and `welcome` ship a vendored `scripts/_toon.py` so globally installed copies work
  outside the kit; a test keeps the copies identical to `tools/_toon.py`.

### Fixed
- Reject invalid skill names and symlinked sync destinations; report filesystem errors in JSON.
- Preview sync without write flags in the skill-sync flow; clarify overwrite and harness setup behavior.
- Keep live tests out of the default CI matrix and ignore local environment files.
- Match privacy-audit placeholder email domains on DNS label boundaries.

### Added
- `docs/` folder: CHANGELOG, CONTRIBUTING, INSTALL moved here; new ARCHITECTURE and FAQ.
- Animated hero (`docs/assets/hero.gif`) showing skills, flows, roles, tools and tests.
- Five new roles: backend engineer, QA engineer, DevOps engineer, data analyst, technical writer (10 in total).
- GitHub issue and pull request templates.

### Changed
- README rebuilt around a hero, quick start, "what's inside" tables, comparison and FAQ.
- All 10 flows rewritten with mermaid diagrams, real commands, decision points, failure handling and done checklists.
- Roles 02-05 expanded with decision authority, escalation, handoffs and success metrics.

## [0.2.0] - 2026-12-06

### Added
- Every skill now ships exactly 5 `references/`, 5 `templates/` and 5 `scripts/`
  entries (large asset sets grouped into sub-folders), following progressive disclosure:
  `SKILL.md` links each file with "read when" guidance.
- New working stdlib scripts per skill (argparse, `--json` with `status`, `--selftest`),
  covered by a parametrized smoke test in `tests/test_tools_audit.py`.
- GitHub Actions CI: pytest on Linux/Windows/macOS x Python 3.11/3.13, plus privacy,
  layout and tool-contract audits.

### Changed
- `ui-optimization` picks 5 of 8 libraries (shadcn/ui, Base UI, Radix, Sonner, Vaul,
  cmdk, NumberFlow, pick-ui-library); its 51 playbooks were merged into 5 references.
- `diagram-design` references consolidated from 56 files to 5 with per-type anchors.
- `search-audit` checklists verified against official documentation (AI crawler
  user agents, rich-result availability, Core Web Vitals).
- `ui-optimization` description shortened to fit the 1024-character frontmatter limit.

### Removed
- RareUI, Aceternity UI, Magic UI, 21st.dev and Beautiful UI from `ui-optimization`
  (unclear or per-item licenses, paid tiers).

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
