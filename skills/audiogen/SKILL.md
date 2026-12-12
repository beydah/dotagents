---
name: audiogen
description: Composes music beds and sound effects for videos, reels, promos and apps entirely in code (numpy + scipy + pedalboard + bundled ffmpeg), so there is no licence or download question. Writes a JSON spec (duration, bpm, key, chord progression, section times, SFX cues), renders a warm advert-style mix, loudness-normalises it and can mux it into an existing MP4 without re-encoding the picture. Use for "audiogen", "müzik yap", "efekt sesi", "videoya müzik", "jingle", "background music", "sound effects", "sesi iyileştir", or the audio step of videogen. Canonical version; a project-level LOCAL.md overrides it.
---

# /audiogen - Music and SFX in Code

Sibling of `videogen` (picture) and `video-edit` (real footage). This skill owns the sound.

## Step 0 - Local override
Read `LOCAL.md` next to this file or at `.agents/skills/audiogen/LOCAL.md` in the repo; it wins on conflict
(brand sound, default LUFS, output folder).

## Modes
| Call | Does |
|---|---|
| `/audiogen` | Code composition (default): spec -> `scripts/audiogen_compose.py` -> wav (+ mp4 mux) |
| `/audiogen -stock` | Licensed library track (Mixkit / Pixabay). **Ask before downloading**; save a `LISANS.md` with source URLs |
| `/audiogen -ai` | MusicGen/AudioGen or ElevenLabs. Needs GPU or a paid key; **ask first**, never type keys |

## Flow (code mode)
1. **Brief** - duration, picture events (cuts, arrivals, logo frame) in seconds, mood words, loudness wish.
   If a video exists, take event times from its source (scene tokens), not by ear.
2. **Spec** - copy `templates/spec.json`; set bpm, `key_root` (MIDI, 48 = C3), `progression` (roman numerals,
   major scale), `groove_from` (first cut), `break` [start, end], `logo`, `melody` window, `sfx` cues
   (`bell` uses scale `degree`/`octave`, `tock` uses `freq`, `whoosh` uses `len`). Example: `templates/example-promo-50s.json`.
3. **Render** - `python scripts/audiogen_compose.py spec.json --out mix.wav --video in.mp4 --mux out.mp4 --lufs -22 --json`.
   Picture stream is copied; audio AAC 160k; output reports `lufs` and `peak_dbfs`.
4. **Check** - LUFS within +-0.5 of target, peak <= -1 dBFS, duration equals video. Say plainly that you
   cannot listen; describe the arrangement by timestamps so the owner can judge.
5. **Iterate** - change one axis per round from feedback (tempo, key, palette, level, SFX density).
   Record each round in the project's notes; `references/sound-design.md` holds the first case study.
6. **Deliver** - send the MP4 in chat, keep spec + wav next to it; never replace a live asset without the owner's yes.

## Sound rules
- Warm, not chiptune: no raw bright saws/squares/plucks in the foreground; lowpass pads ~850 Hz, master ~9.5 kHz.
- SFX are in key, sparse, 18-24 dB under the music peak: bells for arrivals, wooden tocks for UI rows/numbers,
  air for transitions. No cartoon pops, no trailer whooshes.
- Structure: sparse intro -> groove on the first cut -> optional melody -> breakdown -> final chord on the logo.
- Web promo without voice-over: -20..-23 LUFS integrated (quiet bed); with voice-over duck music 6-9 dB.

## References
| File | Read when |
|---|---|
| `references/audio-toolbox.md` | Choosing skills, tools, libraries (researched list of 5+5+5) |
| `references/sound-design.md` | Mapping owner feedback to concrete changes |

## Tools
| Tool | Job |
|---|---|
| `scripts/audiogen_compose.py` | spec -> warm music + SFX wav, loudness, optional mux; `--selftest --json` |

Test: `python scripts/audiogen_compose.py --selftest --json` -> `{"status": "ok"}`.
Requirements: numpy, scipy, pedalboard, imageio-ffmpeg.
