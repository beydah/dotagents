---
name: voice-gen
description: Repairs, cleans and checks speech in videos and recordings. Fixes wrong, garbled or doubled words with the speaker's own sounds taken from the same recording, without touching the picture or the length, and offers three ranked options next to the old sound. Picks the best donor syllables and matches pitch, level and room sound. Measures the lips so words fit the mouth, softens background noise only as much as needed, levels scenes, checks that it is still the same voice and that nothing else changed. Also cuts the best voice reference clip for a video or speech model. Use for "voice-gen", "voicegen", "fix the voice", "wrong pronunciation", "clean the audio", "voice clone", "voice reference", "lip sync is off", "ses onar", "ses temizle", "ses klonla", "telaffuz düzelt", "yanlış kelimeyi düzelt", "ağıza oturmuyor", "ses referansı", "konuşmayı düzelt". Not for sound effects or the final mix (audio-gen), music (music-gen), cutting footage or captions (video-gen). A project LOCAL.md overrides this file.
---

# voice-gen - speech that says the right words

Siblings: `audio-gen` (effects, final mix), `music-gen` (music; holds the shared loudness meter), `video-gen` (picture). This skill owns the voice itself.

## 0. Local override
Read `LOCAL.md` next to this file; it wins on conflict (whose voices, folders, labels, where the speech model lives).

## 1. Intake - 5 questions
Ask all five in one round, each with its default. If no one can answer, take the defaults and list them as assumptions.
Record the answers in `templates/brief.toon`, copied to the run folder.

| # | Question | Default |
|---|---|---|
| 1 | Which recording, and what is wrong in it? | The finished video; every word the check marks |
| 2 | Which exact words must be heard? | The approved script |
| 3 | Whose voice is it, and may its words be changed? | Own invented characters: yes. Real people: only with written permission; cleaning is always fine |
| 4 | How clean should it sound? | `natural`: the place stays audible |
| 5 | How is it delivered? | Three options per place, then one MP4 at -14 LUFS |

## Modes
| Call | Does |
|---|---|
| `voice-gen` or `-repair` | Default: wrong words, in the speaker's own sounds |
| `voice-gen -clean` | Noise, hum, scene levels, loudness |
| `voice-gen -reference` | Best clip and text to show another model this voice; `references/voice-reference.toon` |
| `voice-gen -check` | Words, lips, identity, unchanged rest. No edits |

A new sentence that was never recorded needs a speech or video model. Which one is the user's decision; this skill prepares clip, text and checks.

## 2. Flow - repair
1. **Listen by transcript.** `python scripts/check.py words in.mp4 --out words.json --json` (faster-whisper; `--pkg-dir` when it lives outside Python).
   Read `doubtful` and every word that is written twice. Transcribe the scene of a doubtful word alone (`--span`) before calling it wrong: in a long file
   the model slips on names. Compare with the script and with what the user hears; the user's ear wins.
2. **Write what must be said.** Correct `words.json` (merge doubled words, keep the times). Foreign words get a spelling as heard with `--say`.
3. **Find the letters.** `python scripts/letters.py align in.mp4 words.json --out letters.json --skip 10.59-10.69 --json`. `--skip` marks only the wrong
   sounds, never the whole word: right sounds in their own place are left untouched and the edit shrinks around the error. `odd` in the output lists
   letters that are far too long or short; that is often where a sound was dragged or doubled. It works for languages that are written as they are spoken.
4. **Build options.** Fill `templates/brief.toon`, then `python scripts/voice_gen.py fix brief.toon --out run --listen --json`. Three options per place from
   different source sounds, transcribed again, ranked, with `compare.html`. By hand instead: `templates/repair-spec.toon` and `scripts/splice.py repair`.
5. **Lips, when the face is close.** `python scripts/check.py lips in.mp4 --mouth x,y --face 330 --span 37.7-41.3 --letters new-letters.json --sheet mouths.png --json`
   (mouth position read from the first frame of the span). First measure the scene's own delay with the original sound, then give it with `--lag`.
6. **The user chooses.** Send `compare.html` or short clips. Say plainly that the options were measured, not heard. Never pick for the user.
7. **Apply.** `python scripts/voice_gen.py apply run --pick word1=2 --out final.wav --mux final.mp4 --json`. With an approved file add `--base approved.wav`:
   only the chosen spans change, everything else stays sample for sample.
8. **Prove it.** `check.py same old.mp4 new.mp4 --except 37.7-40.9`, `check.py voice new.wav --known in.mp4`, words once more on the delivered file.

**Clean:** `python scripts/clean.py measure in.mp4 --json`, read `todo`, then `clean.py run in.mp4 --out clean.wav --mode natural --lufs -14 --mux out.mp4`.
It changes only what the numbers show. Repair first, clean afterwards, transcribe again.

**Reference:** `python scripts/voice_gen.py reference in.mp4 --words words.json --out ref.wav --skip <repaired spans> --json` writes the clip and its text; fill `templates/voice-card.toon`.

**Small kit, once per computer:** `python scripts/voice_gen.py setup --json` shows what is missing (noise model, same-voice model, their runtime: about 60 MB,
sources and licences included). Ask, then `setup --write`. Without it cleaning uses a simpler filter and the voice check is skipped.

## 3. Rules that matter most
- The length never changes and the picture is copied, not encoded. A repair touches the shortest span that holds the error.
- A better donor beats better processing. Right sounds of the wrong word come first, then the same neighbours, then the same scene.
- Vowels carry the stretch (0.6-1.6), consonants stay close to their own length; pitch moves at most 5 semitones.
- Joins sit on bursts and hisses, never between two vowels. Gaps are filled with the room of that scene.
- Approved places are never rendered again.
- A deleted word leaves a mouth that moves in silence: replace it. If the lips clearly say something else, tell the user that the scene needs a new take.
- Every change goes back through recognition. One recognition process at a time; it needs about 2 GB of memory.
- Full rules with numbers and origins: `references/repair-rules.toon`, `references/clean-rules.toon`, `references/check-limits.toon`.
  The user's words to one change: `references/lessons.toon`.

## Files
| File | Job |
|---|---|
| `scripts/voice_gen.py` | `setup`, `fix` (options, ranking, page), `apply`, `reference` |
| `scripts/letters.py` | letter times without a model, donor finder |
| `scripts/splice.py` | length and pitch, joins, room sound, `repair`, `patch` |
| `scripts/clean.py` | `measure`, `run`: hum, rumble, background, scene levels, loudness |
| `scripts/check.py` | `words`, `lips`, `voice`, `same` |
| `references/*.toon` | repair-rules, clean-rules, check-limits, voice-reference, lessons |
| `templates/*.toon` | brief, repair-spec, clean-report, voice-card, report |

Needs numpy, scipy, librosa, soundfile, soxr, imageio-ffmpeg; faster-whisper for the word checks; `praat-parselmouth` (GPL) is used when present, never
required. Every script has `--json` and `--selftest`; `setup --write` is the only command that downloads. Tests: `python -m pytest skills/voice-gen/tests -q`.

## Boundaries
- No voice of a real person without written permission (who, what use, date) in the job folder; never a famous or unknown voice.
- Changing what a real person said is allowed only for the wording they approved. Cleaning never changes words.
- Ask before any download. Keys, accounts and payments of paid voice services stay with the user.
- Generated speech is labelled where law or platform asks; watermarks stay in.
- Never overwrite a source or an approved file.
- Run output goes to `outputs/<YYYY-MM-DD>_<slug>/` unless `LOCAL.md` names a place; wav and mp4 stay out of git.
