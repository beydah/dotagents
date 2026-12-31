---
name: speaker-gen
description: Turns a clip of one person talking to the camera (school representative, speaker, guest, customer) into a finished vertical video and a matching cover. Adds translated captions, a name label, cleaned speech, an animated end card for an event with music, and a cover that survives the 1:1 and 3:4 crops of Instagram. Finds the best-looking frame, cuts the person out locally, uses another design for every video and checks the result. One settings file, one command; a correction redraws only what it touches. Use for "speaker-gen", "representative video", "event invitation video", "testimonial with captions and cover", "same as the last school video", "okul temsilcisi videosu", "konuşmacı videosu", "davet videosu", "videoya altyazı isim ve kapak", "kapağı 1:1'e uygun yap", "outro ekle". Not for cutting long footage (video-gen -edit), reels made of graphics (video-gen -code), repairing words (voice-gen) or composing music (music-gen). A project LOCAL.md overrides this file.
---

# speaker-gen - one person, one message, ready to post

Siblings: `video-gen` (cutting, transcript, checks), `voice-gen` (speech), `music-gen` (end-card music), `audio-gen` (effects).
This skill joins their work for the most common case: somebody speaks to the camera and the clip must look like a brand made it.

## 0. Local override
Read `LOCAL.md` next to this file; it wins on conflict (brand file, event file, folders, names, when to ask).

## 1. Intake - 5 questions
Ask all five in one round, each with its default. With nobody to ask, or when `LOCAL.md` says so, take the defaults, ask only about
what you cannot find out, and list the assumptions in the report.

| # | Question | Default |
|---|---|---|
| 1 | Which clip, and what is the video for (event, greeting, testimonial)? | The clip given; an end card only when there is an event |
| 2 | Who speaks: name, organisation, title? | Looked up on the official site; the title stays in its own language |
| 3 | Caption language and tone? | Language of the audience, spoken style |
| 4 | Brand and event files, colours of the organisation? | Files named in `LOCAL.md`; colours from the official site |
| 5 | Delivery: folder, names, more videos of the same series? | Brand file; the series shares one event file |

## Modes
| Call | Does |
|---|---|
| `speaker-gen` or `-code` | Default. The whole video and the cover, rendered here |
| `speaker-gen -cover` | Only a cover: steps 1, 2, 4 and `run JOB --steps check,layout,cover` |
| `speaker-gen -generative` | Not offered: a real person is never generated or changed. For invented people go to `video-gen -generative` |

## 2. Flow (details: `references/flow.toon`)
1. **Look and look up.** Probe the clip, open a contact sheet, note what is already burned in. Check name, title, places and claims
   at the source. What differs from the official page is told to the user, not smoothed over.
2. **Set up.** `python scripts/speaker_build.py new DIR --video CLIP --brand brand.toon --event event.toon --json`. First time for a brand
   or an event: fill `templates/brand.toon` and `templates/event.toon` once.
3. **Captions.** Transcribe with word times (`../video-gen/scripts/edit_footage.py transcribe`), translate by meaning, time each card to
   the voice, write them into `job.toon`. Rules and limits: `references/captions.toon`.
4. **Best frame.** `python scripts/speaker_build.py frames JOB --json`, open `frames.png` and choose `cover.frame`. `sheet JOB` shows all
   cover designs with this person. Rules: `references/cover.toon`. The two helper models (about 136 MB) are downloaded once with
   `python scripts/portrait.py setup --write`, only after a yes; without them pick the frame by eye and use a photo design.
5. **Preview.** `speaker_build.py plan JOB` (designs, music, steps) and `stills JOB` (six moments of the end card).
6. **Build.** `speaker_build.py run JOB [JOB ...] --json`. `status` must be `ok`; an `error` names the field or the step.
7. **Look.** `work/check.jpg`, the cover at full size, `work/cover-1x1.jpg`. Series: `python scripts/speaker_check.py series JOB JOB --json`
   puts all covers next to each other; replace the weakest one before delivery.
8. **Deliver.** Fill `templates/report.toon`. Name what you measured, what you did not hear or watch, and what is unsure.

A change later (title, address, another frame): edit the one file that holds it and run again. Only the touched steps run.

## 3. Rules that matter most
- The person must like the picture: eyes open, natural, never mid-word. Light, crop and background may change, the person never.
- Text, logos and the face of a cover stay inside y 462-1458 of 1080x1920. The build fails when they do not.
- Names and titles as the organisation writes them. Never invent a title, a claim or a spelling.
- The full official name of the event, one event file per series, no text typed twice.
- Every video looks different, the series looks like one family: `design: auto`, same type, same places.
- 17 characters per second, two lines, whole thoughts. Too fast means a shorter sentence, not a smaller font.
- The source clip is never changed; tests write to their own folder and never into the delivery folder.

## Files
| File | Job |
|---|---|
| `scripts/speaker_build.py` | `new`, `frames`, `sheet`, `stills`, `plan`, `run`, `light`; skips unchanged steps, chooses designs and music |
| `scripts/portrait.py` | `setup`, `pick` (best frame), `cutout` (person without background), `face`; works offline |
| `scripts/render_cards.py` | draws covers and end cards, crop checks, motion blur from measured movement |
| `scripts/speaker_check.py` | settings before, file after, a whole series against itself |
| `scripts/designs/` | 6 covers, 6 end cards, page for landscape clips, two free fonts (OFL) |
| `references/flow.toon` | steps, all fields of `job.toon`, what each build step makes |
| `references/cover.toon` | frame, crops, designs, fixes |
| `references/endcard.toon` | timeline, designs, event text, adding a design |
| `references/captions.toon` | translation, names, label |
| `references/quality.toon` | limits, what to look at, known traps, sources |
| `templates/*.toon` | job, event, brand, translation, report |

Needs ffmpeg (or `imageio-ffmpeg`), `playwright` with Chromium, `pillow`, `numpy`, `scipy`; `mediapipe` and `onnxruntime` for frame and
cut-out. TOON is read with the codec of the sibling `welcome` skill. Tests: `python -m pytest skills/speaker-gen/tests -q`.

## Boundaries
- Ask before any download and before any upload or post.
- Never retouch, reshape, re-age or generate a real person, never put words into their mouth: the translation says what was said.
- Pictures and voices stay on this computer; the helper models run locally.
- Use only clips the user may publish, licensed music and logos the user may use.
- Output goes to the job folder or to `outputs/<YYYY-MM-DD>_<slug>/`; media stays out of git.
