# Formats and duration templates

| spec.format | Size | Ratio | Safe area (left/right/top/bottom) | Platform |
|---|---|---|---|---|
| reel | 1080x1920 | 9:16 | 7/12/11/20 % | Instagram Reels |
| tiktok | 1080x1920 | 9:16 | 7/14/9/22 % | TikTok (right icon column, bottom caption) |
| shorts | 1080x1920 | 9:16 | 7/12/9/18 % | YouTube Shorts |
| story | 1080x1920 | 9:16 | 6/6/13/16 % | Instagram Story |
| feed45 | 1080x1350 | 4:5 | 6/6/6/8 % | Instagram feed |
| square | 1080x1080 | 1:1 | 6/6/6/8 % | Square post |
| youtube | 1920x1080 | 16:9 | 6/6/8/12 % | YouTube landscape |
| youtube4k | 3840x2160 | 16:9 | 6/6/8/12 % | YouTube 4K (slow render) |

FPS: 30 by default. For an "on twos" feel in paper/pixel styles, quantize `t` in `extra.js`
with `Math.floor(t*12)/12`. Render time is about 3-4x the video duration (1080p).

## Duration templates (scene boundaries, seconds)
| Duration | Hook | Body | CTA |
|---|---|---|---|
| 10 | 0-2.5 | 2.5-7.5 (1-2 scenes) | 7.5-10 |
| 15 | 0-3 | 3-11 (2 scenes) | 11-15 |
| 20 | 0-3 | 3-16 (3 scenes) | 16-20 |
| 25 | 0-3.5 | 3.5-21 (3-4 scenes) | 21-25 |
| 30 | 0-3.5 | 3.5-26 (4 scenes) | 26-30 |
Other durations: hook 15-20 %, CTA 15-20 %, split the body into equal scenes (3-5 s each).
For a looping video, make the last frame match the first.
