---
name: motion-loop
description: Produces short vertical or horizontal videos (10-30 s, any requested length) for Instagram, TikTok and YouTube. Writes scenes as HTML/CSS/SVG, renders them frame by frame with Playwright, encodes MP4 with ffmpeg, synthesizes audio in code, uses local or downloaded images and clips, and iterates through a director-judge loop (pass threshold 80/100). Use for "motion-loop", "make a video", "prepare a reel / tiktok / short", "animated video", "motion graphics". Canonical version; a project-level LOCAL.md overrides it.
version: 2
---

# /motion-loop - Director-Judge Video Loop

Produces short videos with code: **scene = HTML**, **time = `window.__seek(t)`**,
**render = Playwright frames piped to bundled ffmpeg (imageio-ffmpeg)**, **audio = numpy**.
It does not generate realistic people or live-action footage; it works with typography,
graphics, SVG, images and ready-made video clips.

## Step 0 - Local override (first thing, every run)

1. If `LOCAL.md` exists next to this `SKILL.md` (or at `.agents/skills/motion-loop/LOCAL.md`
   in the working repo), read it. Its rules override this file; where it is silent, this file applies.
   Typical content: brand tokens, default style, output folder, platform list.
2. Never edit this canonical file for repo-specific facts; put them in `LOCAL.md`
   (the brand-token table in `references/formats-and-styles.md` is meant to be filled per project;
   write `TODO (verify)` for unknown fields).

## Harness compatibility

| Harness | Skill location | Notes |
|---|---|---|
| Claude Code | `.agents/skills/motion-loop/` (repo) or `~/.claude/skills/motion-loop/` | Sub-agents via the Agent tool |
| Codex | `~/.codex/skills/motion-loop/` or repo `.agents/skills/` | Sub-agents only if the user allows delegation |
| Antigravity / Gemini | repo `.agents/skills/` or `~/.gemini/antigravity/skills/motion-loop/` | Use the built-in agent mechanism |

Sub-agent model mapping (visual inspection of `contact.png` is cheap; use the small tier):

| Tier | Claude | Codex | Gemini |
|---|---|---|---|
| small | haiku | sol | flash_lite |
| medium | sonnet | terra | flash |
| large | opus | luna | pro |

## Global install

If this skill is not installed globally for the current harness, copy the repo folder
`.agents/skills/motion-loop/` (without `outputs/`) into `~/.claude/skills/`, `~/.codex/skills/`
or `~/.gemini/antigravity/skills/`, or run `python .agents/tools/skill_sync.py --install-global`
when that tool exists.

## Requirements

Python 3 + `playwright` (Chromium installed) + `imageio-ffmpeg` + `numpy` + `pillow`.
Check: `python scripts/motion_render.py --list-formats --json`.

## References (read when needed)

| File | Read when |
|---|---|
| [references/flow.md](references/flow.md) | Starting a run: roles, project folder, scene contract, judge rounds, duration changes |
| [references/formats-and-styles.md](references/formats-and-styles.md) | Choosing format/safe area, duration template, style preset, or applying a brand |
| [references/motion-rules.md](references/motion-rules.md) | Writing scene animation: duration tokens, easing, choreography, determinism |
| [references/audio.md](references/audio.md) | Building `cues.json`, SFX rules, external or TTS audio |
| [references/judge-rubric.md](references/judge-rubric.md) | Scoring a render (step 9) |

## Loop (summary)

1. **Brief** - platform/format, duration (s), goal, audience, style, brand, audio,
   images/clips to use. Ask for what is missing in one round; duration and format are mandatory.
2. **Storyboard** - split the duration into scenes ([references/formats-and-styles.md](references/formats-and-styles.md)
   section 1, duration templates). First 1 s is the hook, last 2-3 s is the CTA.
3. **Style** - pick one of 5 presets ([references/formats-and-styles.md](references/formats-and-styles.md) section 2);
   **01 brand is the default**. A custom style may be written for a topic (follow the token contract).
4. **Assets** - fetch images/clips with `scripts/motion_assets.py` (videos are converted to
   webm). **Ask the user before downloading from the internet.** Write SVG by hand.
5. **Audio** - `cues.json` -> `scripts/motion_audio.py` (music bed + SFX locked to scene cuts).
   External audio files are mixed via `files`. TTS (`scripts/motion_tts.py`) is
   **experimental; do not use it unless the user explicitly asks.** Details: [references/audio.md](references/audio.md).
6. **Write** - project folder: `spec.json`, `scenes.html`, optional `extra.js`, `cues.json`,
   `assets/`. Template contract: top of `templates/scene.html`; samples in `templates/examples/`; blank `templates/spec.json`, `templates/cues.json` and `templates/judge-report.json` (rubric scorecard) are copy-ready.
7. **Preview** - `motion_render.py <project> --preview-frames 6 --scale 0.5`.
8. **Render** - `motion_render.py <project>`, then `motion_check.py <project>`.
9. **Judge** - score `contact.png` and the check output with
   [references/judge-rubric.md](references/judge-rubric.md). **Below 80**: fix the weakest
   dimension and repeat 7-9 (max 3 rounds). Visual review may be delegated to a small-tier
   sub-agent that returns a text report.
10. **Deliver** - MP4 path, duration, format, score table, remaining risks.

## Rules

- Motion must be functional: each animation reveals information
  ([references/motion-rules.md](references/motion-rules.md)).
- Text stays inside the platform safe area (`.safe`); reading speed is 3 words/s.
- Copyright: only the user's files, appropriately licensed content, or audio/graphics generated
  in code. No imitation of real people or brands.
- Outputs go to `.agents/skills/motion-loop/outputs/<YYYY-MM-DD>_<slug>/`; frames, wav and mp4
  stay out of git (`outputs/.gitignore`). Do not touch other runs' outputs.

## Tools (all support `--json` and emit a mandatory `status`)

| Tool | Job |
| --- | --- |
| `scripts/motion_render.py` | HTML -> frames -> MP4, audio mix, preview frames, format list |
| `scripts/motion_audio.py` | numpy music bed + SFX + external wav mix, ducking |
| `scripts/motion_assets.py` | fetch local/URL image-video-audio; video -> VP9 webm, trimming |
| `scripts/motion_check.py` | resolution/duration/fps/audio validation + contact sheet |
| `scripts/motion_tts.py` | Windows TTS (experimental, only on request) |

Test: `python scripts/motion_check.py --selftest --json` (offline: contract checks + 1 s render smoke test in a temp dir; prints `{"status": "ok"}`, exit 0).
