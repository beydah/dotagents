---
name: short-video-production
description: Produce a 10-30 second vertical or horizontal video from HTML scenes with the motion-loop skill.
trigger: The user says "make a video", "prepare a reel", "short", or "animated promo".
---

# short-video-production

## Purpose
Turn a message and some assets into a finished MP4 for Instagram, TikTok or YouTube Shorts.

## Trigger
A request for a short video with a topic and a target platform.

## Inputs
- Message and call to action, length (default 15-30 s), aspect ratio (9:16 or 16:9).
- Brand tokens and assets (logo, fonts, images, clips) from `LOCAL.md`.
- Tools: Playwright and ffmpeg available on the machine.

## Steps
1. Check tools: `ffmpeg -version`, and Playwright import works. Report missing pieces.
2. Write a one-paragraph brief and a scene list (time, visual, text, audio).
3. Invoke skill `motion-loop`. The director writes scenes as HTML/CSS/SVG.
4. Render frames with Playwright, encode with ffmpeg, synthesize audio in code.
5. The judge scores the result out of 100 (hook in first 2 seconds, legibility on mobile,
   pacing, brand fit, audio balance). Below 80, revise and re-render.
6. Export the final MP4 plus a poster frame to `skills/motion-loop/outputs/<date>_<slug>/`.
7. Show the user the result; keep the scene HTML so edits are cheap.

## Outputs
- `final.mp4`, poster image, scene sources, score notes.

## Done criteria
- Score at least 80 and the length and ratio match the request.
- Text stays inside platform safe areas.
- Only assets the user supplied or that are licensed for use appear.
- Nothing was uploaded to a platform.
