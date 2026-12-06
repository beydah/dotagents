---
name: short-video-production
description: Produce a 10-30 second vertical or horizontal video from HTML scenes with the motion-loop skill, scored by a director-judge loop (threshold 80).
skills: [motion-loop]
tools: [privacy_guard_audit.py]
roles: [05_video-producer, 02_content-editor, 01_product-manager]
est_time: "45-90 min"
---

# short-video-production

Commands run from the kit root. A project folder is
`skills/motion-loop/outputs/<YYYY-MM-DD>_<slug>/` and holds `spec.json`, `scenes.html`,
optional `extra.js`, `assets/`, `cues.json`.

## Purpose
Turn a message and some assets into a finished MP4 for Instagram, TikTok or YouTube Shorts.

## When to use / not use
Use:
- "Make a video", "prepare a reel", "short", "animated promo" with a topic and platform.

Do not use:
- Live-action or realistic people: the skill makes typography, graphics, SVG, images and
  ready-made clips only.
- Videos longer than a few minutes, or editing an existing footage timeline.
- Uploading: this flow never posts to a platform.

## Inputs
- Message, call to action, length (default 15-30 s), aspect ratio (9:16 or 16:9).
- Brand tokens and assets (logo, fonts, images, clips) from `LOCAL.md`.
- Machine requirements: Python with Playwright (Chromium) and numpy; ffmpeg is bundled via
  imageio-ffmpeg.

## Flow
```mermaid
flowchart TD
  A[Brief] --> B[Check tools]
  B --> C{Playwright and ffmpeg ok?}
  C -- no --> X[Report missing, stop]
  C -- yes --> D[spec.json + scene list]
  D --> E["motion_assets: bring images and clips"]
  E --> F[Director writes scenes.html]
  F --> G["motion_audio: cues.json to wav"]
  G --> H["motion_render --preview-frames"]
  H --> I{Frames look right?}
  I -- no --> F
  I -- yes --> J["motion_render full + motion_check"]
  J --> K{Judge score >= 80 and checks pass?}
  K -- no --> F
  K -- yes --> L[Export mp4 + poster]
```

## Steps
1. Check tools: `python skills/motion-loop/scripts/motion_check.py --selftest --json`
   (offline contract and a one-second render smoke test). Report missing pieces.
2. Write a one-paragraph brief and a scene list (time, visual, text, audio). Create the
   project folder and `spec.json` from `skills/motion-loop/templates/spec.json`
   (`python skills/motion-loop/scripts/motion_render.py --list-formats` lists valid formats).
3. Bring assets in. Get the user's OK before any download:
   `python skills/motion-loop/scripts/motion_assets.py <src> --project <dir> --name <clip> --start 0 --dur 4 --width 1080 --json`
   (videos become silent VP9 WebM; `--audio-only` extracts WAV).
4. Invoke skill `motion-loop`. The director writes `scenes.html` (and `extra.js`) using
   `window.__seek(t)` timing.
5. Audio: edit `cues.json` (template in `templates/cues.json`) and run
   `python skills/motion-loop/scripts/motion_audio.py <dir>/cues.json --out <dir>/audio.wav --json`.
   For narration (experimental, Windows only):
   `python skills/motion-loop/scripts/motion_tts.py "<text>" --out <dir>/voice.wav --rate 0` then list it
   under `files` in `cues.json`.
6. Preview cheaply:
   `python skills/motion-loop/scripts/motion_render.py <dir> --preview-frames 6 --scale 0.5`.
7. Full render: `python skills/motion-loop/scripts/motion_render.py <dir> --json`.
8. Verify: `python skills/motion-loop/scripts/motion_check.py <dir> --frames 8 --json`; it checks
   resolution, duration (+-0.15 s), fps, audio stream, size, and writes `contact.png`.
9. The judge scores out of 100 using `references/judge-rubric.md` (hook in the first two
   seconds, legibility on mobile, pacing, brand fit, audio balance). Below 80, revise the
   named weakness and re-render.
10. Export final MP4 and a poster frame; keep scene HTML so edits stay cheap. Optionally run
    `python tools/privacy_guard_audit.py --root <dir> --json` on the project folder.

## Failure handling
- Playwright or Chromium missing: install per the skill's setup notes; if the user declines,
  stop and report.
- Clip will not decode: transcode with `motion_assets.py` (H.264 MP4 is unsupported by the
  bundled Chromium); never reference raw MP4 in scenes.
- `motion_check.py` duration or resolution mismatch: fix `spec.json` and re-render, not the
  scene timing.
- No audio stream although the spec requires one: regenerate `audio.wav` and confirm the
  `audio` key in `spec.json`.
- Score stuck below 80 after three rounds: simplify (fewer scenes, bigger type) or ask the
  user which criterion to relax.
- Text outside safe areas: move it inside the platform margins in `scenes.html`.
- TTS unavailable (non-Windows): use on-screen text and music only.

## Outputs
- In `skills/motion-loop/outputs/<YYYY-MM-DD>_<slug>/`: final MP4, `contact.png`, poster
  frame, `scenes.html`, `spec.json`, `cues.json`, judge report (`templates/judge-report.json`).
- Frames, WAV and intermediate MP4 are gitignored by the skill.

## Done criteria
- [ ] Score at least 80; `motion_check.py` reports no failure.
- [ ] Length and aspect ratio match the request; text inside platform safe areas.
- [ ] Only assets supplied by the user or licensed for use appear.
- [ ] Nothing was uploaded to a platform.

## Related flows
- `content-creation` - script and copy for the video.
- `architecture-diagram` - diagrams can be reused as scenes.
- `release-artifact` - to present the video page to stakeholders.
