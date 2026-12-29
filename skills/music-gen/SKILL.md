---
name: music-gen
description: Composes original music for videos, reels, adverts, films and end cards in code, played by real recorded instruments (free CC0 samples) plus synths. Takes a short brief, writes harmony, melody and arrangement by rules, lands the final chord on a chosen picture moment, plays it with human timing, mixes it, measures it out of 100 and gives three different options with previews. Twelve styles - warm, playful, lofi, electronic, cinematic, advert, film, funk, jazz, house, trap, ambient. Also measures the beat of any track, cuts seamless loops, adds music to a video, and writes prompts for AI music models. Use for "music-gen", "make music", "compose a soundtrack", "background music", "jingle", "outro music", "music for this video", "müzik yap", "müzik üret", "videoya müzik", "fon müziği", "kapanış müziği", "find the bpm". Not for sound effects, voice levels or the final sound mix (audio-gen), and not for picture or footage (video-gen). A project LOCAL.md overrides this file.
---

# music-gen - original music in code, real instruments

Siblings: `audio-gen` (sound effects, final mix), `voice-gen` (speech) and `video-gen` (picture). This skill owns the music.

## 0. Local override
Read `LOCAL.md` next to this file; it wins on conflict (brand sound, loudness, output folder, approved sources).

## 1. Intake - 5 questions
Ask all five in one round, each with its default. If no one can answer, take the defaults and list them as assumptions.
Record the answers in `templates/brief.toon`, copied to the run folder.

| # | Question | Default |
|---|---|---|
| 1 | Where is it used and how long is it? | The video's length; an end card is 6-10 s |
| 2 | What should people feel, and which style is closest? | `warm` for schools and people, `advert` for a brand, `lofi` for information |
| 3 | Which moment must the music land on (logo, last cut), and when are the cuts? | Read the times from the video project, not by ear |
| 4 | Is there speech over it, any track you like, anything to avoid? | No speech over the peak; no trailer booms, no chiptune |
| 5 | How is it delivered? | Three options to choose from, then the chosen one mixed into the video at -14 LUFS |

## Modes
| Call | Does |
|---|---|
| `music-gen` or `-code` | Default. Composes and renders here, no licence question |
| `music-gen -generative` | Prompt package for an AI music model; `references/ai-music.toon`. No API call, no key, ask before any download |

## 2. Flow
1. **Instruments, once per computer.** `python scripts/samples.py status --json`. If the pack is missing, tell the user the size and
   sources (`samples.py plan --json`, about 540 MB to download, about 100 MB kept in `~/.cache/music-gen`) and wait for a yes before `samples.py build --write`.
2. **Brief.** Pick the style (`references/styles.toon`), length, `hit` (second of the final chord) and `cuts`. The tempo is chosen so
   the hit falls on a beat and the cuts sit close to beats.
3. **Make.** `python scripts/music_gen.py make --style warm --seconds 8.5 --hit 5.6 --out <run> --json`. Add `--video in.mp4 --at 40.5` for
   previews over the picture. Three options differ in melody instrument, accompaniment, harmony and key. Weak ones are composed again, up to 3 rounds.
4. **Check.** `verdict` must be PASS (80 of 100, hit and clean sound required). Read `problems`; `references/mix-standards.toon` (`user_words`, `failed_checks`) turns a problem or
   the user's words into one change. Look at the picture (`--pictures`) for holes, a flat shape or an ending that does not let go.
5. **Let the user choose.** Send the options with their `words` line (key, tempo, instruments, chords). Say plainly that the music was
   measured, not heard. Never pick for the user.
6. **Deliver.** `python scripts/music_gen.py mux --video in.mp4 --music option-2.wav --at 40.5 --out out.mp4 --json` (add `--under-speech` when
   someone talks). For effects and a full mix go to `audio-gen`. Keep wav, score, report and credits together.

Other jobs: `listen.py --beats track.mp3` (bpm, first beat, bar length), `music_gen.py loop track.wav --bpm 120 --start 0.4 --bars 8 --out loop.wav`
(`seam_ok: false` means a click: move the start by a bar), `render.py score.json --stems DIR` (separate parts).

## 3. Rules that matter most
- One motif, stated, answered and developed; one high point near two thirds; the last note is home and lands on the hit.
- Real instruments for anything exposed (melody, piano, strings). Synths only for kick, bass, pads and plucks.
- Nothing is exactly on the grid except the hit. Melody slightly early, backbeat slightly late, soft notes also darker.
- Something changes at least every 8 bars; drums rest once before the climax.
- The melody sits within -4.5 to +6 LU of everything under it. A phone must still play the bass line's harmonics.
- Full rules with numbers: `references/composition.toon`, `references/mix-standards.toon`.

## Files
| File | Job |
|---|---|
| `scripts/music_gen.py` | `make` options, `mux`, `loop`, `styles` |
| `scripts/compose.py` | brief -> score (notes as data), rule check |
| `scripts/render.py` | score -> human performance, sampler, synths, room, mix, master, stems |
| `scripts/listen.py` | measures and scores a piece, draws it, finds the beat of any file |
| `scripts/samples.py` | instrument pack: status, plan, build, credits |
| `references/styles.toon` | 12 styles: tempo, harmony, rhythms, grooves (data read by the composer) |
| `references/instruments.toon` | instrument list, pinned sources, licences (data read by the pack builder) |
| `references/composition.toon` | melody, harmony, form and performance rules |
| `references/mix-standards.toon` | loudness, balance and pass limits with their origin; the user's words or a failed check -> what to change |
| `references/ai-music.toon` | `-generative` mode: models, prompt blocks, rights |
| `templates/*.toon` | brief, brief-endcard, cue-plan, ai-prompt, report |

Needs numpy, scipy, soundfile, soxr, pedalboard, imageio-ffmpeg (matplotlib for pictures). Every script has `--json` and `--selftest`;
`samples.py build` is the only one that downloads. Tests: `python -m pytest skills/music-gen/tests -q`.

## Boundaries
- Ask before the first instrument download and before any other download.
- Do not copy a known tune or imitate a named artist; a reference track gives tempo, mood and instruments only.
- The pack holds CC0 recordings only. Do not add a source without checking its licence at the source; credits are written to the report.
- Never overwrite a source video or a published file.
- Run output goes to `outputs/<YYYY-MM-DD>_<slug>/` unless `LOCAL.md` names a place; wav and mp4 stay out of git.
