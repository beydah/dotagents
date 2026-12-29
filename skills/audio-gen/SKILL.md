---
name: audio-gen
description: Makes sound effects in code and builds the final sound of a video - 26 layered effects (whoosh, riser, impact, tock, click, typing, page, bell, chime, success and more), each placed on the exact frame, never twice the same, in the key of the music. Cleans and levels speech, lowers the music under it, checks that every effect can be heard, sets the loudness (-14 LUFS for social video) and adds the sound to an MP4 without re-encoding the picture. Use for "audio-gen", "audiogen", "sound effects", "SFX", "ses efekti", "geçiş sesi", "seslendirme altına müzik", "ducking", "fix the sound mix", "ses karıştır", "ses seviyesini ayarla", or the sound step of video-gen. Not for composing music, jingles or beds, finding a bpm or cutting music loops (music-gen), repairing wrong words or cleaning a noisy voice (voice-gen), nor for picture or footage editing (video-gen). A project LOCAL.md overrides this file.
---

# audio-gen - sound effects and the final mix

Siblings: `music-gen` (all music; also holds the shared loudness meter, keep it installed next to this skill), `voice-gen` (wrong words,
noisy speech, voice reference: go there first, then mix here) and `video-gen` (picture).

## 0. Local override
Read `LOCAL.md` next to this file; it wins on conflict (loudness, output folder, sounds the owner dislikes).

## 1. Intake - 5 questions
Ask all five in one round, each with its default (`references/judge-rubric.toon`, `intake`). If no one can answer, take the defaults
and list them as assumptions. Record the answers in `templates/audio-brief.toon`.

| # | Question | Default |
|---|---|---|
| 1 | Which video, how long, where does it run? | The finished cut, Instagram Reels |
| 2 | How present should the effects be? | Subtle: felt, not noticed |
| 3 | Which moments matter (cuts, title, numbers, logo)? | Read from the video project, not by ear |
| 4 | Is there speech, and is there music already? | Speech on top; music from `music-gen`, three options |
| 5 | How loud, how delivered, anything to avoid? | -14 LUFS, a new MP4; no pops, no trailer booms |

## Modes
| Call | Does |
|---|---|
| `audio-gen` | Default: effects in code, mix, mux |
| `audio-gen -stock` | Recorded effects from a free library. Ask before downloading; write source and licence into the report |
| music of any kind | Go to `music-gen` (compose, AI prompts, bpm, loops) and come back with the wav |

## 2. Flow
1. **Events first.** List what happens on screen and when in `templates/cue-sheet.toon`; decide which events deserve a sound.
   `references/sound-design.toon` (`by_event`) suggests the kind. Leave some moments silent.
2. **Spec.** Copy `templates/spec.toon` to the run folder; fields are explained in `references/mix-standards.toon`. `t` is the moment of
   the event: the script moves the effect so that its peak, end or first sample lands there.
3. **Check.** `python scripts/cue_check.py --input spec.toon --json`: `result` must be empty; read the `warnings`.
4. **Render.** `python scripts/audio_mix.py spec.toon --out mix.wav --mux out.mp4 --json`. Every cue reports its frame and `over_mix_db`;
   fix the ones marked buried or sticking out.
5. **Judge.** `references/judge-rubric.toon`, pass 80 of 100, at most 3 rounds, one change per round; `feedback_map` turns the user's words
   into a change. You cannot listen: describe the sound by timestamps and say that it was measured, not heard.
6. **Deliver.** MP4, wav, spec and report together. Never overwrite the source or replace a live file without a yes.

Single effect: `python scripts/sfx.py make whoosh --out whoosh.wav --variants 3 --json`. List: `sfx.py list --json`.

## Files
| File | Job |
|---|---|
| `scripts/sfx.py` | effect engine: `list`, `make` |
| `scripts/audio_mix.py` | spec -> placed effects, voice chain, ducking, loudness, mux, audibility report |
| `scripts/cue_check.py` | cue list: outside the clip, density, brightness, repetition, off the cuts |
| `scripts/mix_headroom.py` | worst-case summed peak of simultaneous sources |
| `scripts/pcm_budget.py` | uncompressed size of a wav |
| `references/effects.toon` | the 26 effects with anchor, length and level (read by the scripts) |
| `references/sound-design.toon` | which sound for which event, lessons, feedback to change, sources |
| `references/mix-standards.toon` | mix rules, spec fields, checks |
| `references/judge-rubric.toon` | intake and scoring |
| `references/worked-examples.toon` | two short worked jobs |
| `templates/*.toon` | audio-brief, cue-sheet, spec, spec-example-promo-50s, mix-report |

Needs numpy, scipy, pedalboard, imageio-ffmpeg; selftests run without them. Tests: `python -m pytest skills/audio-gen/tests -q`.

## Outputs
Everything goes to `outputs/<YYYY-MM-DD>_<slug>/` unless `LOCAL.md` names a place: records as `.toon`, media as wav/mp4 (not in git).
