# Styles

`spec.style` selects the `[data-style]` token set in `templates/scene.html`. Every style defines
these tokens: `--bg --card --line --ink --ink2 --mute --accent --accent2 --warn
--font --mono --display --radius`. Define the same tokens when adding a new style.

| # | style | Look | Motion | Fits | Risk |
|---|---|---|---|---|---|
| 01 | `brand` **(default)** | Geist + Geist Mono, light theme #f9fafb, white card, #e5e7eb line, 10px radius, mono uppercase eyebrow, badge | rise/fade, short stagger, counter, line drawing | Reports, product, education, corporate announcements | Very plain, so the hook must be strong |
| 02 | `editorial` | Cream paper, Instrument Serif headline, thin rules, orange accent | Slow wipe, one big number, real-scale comparison | Data stories, news, research | Slow pace can bore in short formats |
| 03 | `kinetic` | Black ground, neon lime accent, giant type, square corners | Fast pop/scale, word by word, beat-locked cuts | TikTok/Reels hooks, campaigns, announcements | Legibility: >= 0.3 s per word |
| 04 | `cinematic` | Navy ground + radial light, serif headline, gold secondary accent | Blur-in, slow Ken Burns, long transitions | Brand film, premium, travel/study abroad | Low-contrast text on dark |
| 05 | `playful` | Warm cream, thick black outline, rounded corners, coral/blue | back/spring easing, pop, bounce | Students, summer school, social content | Loses seriousness for corporate topics |

## Topic-specific custom style
If the topic calls for another language (blueprint, risograph, VHS, 8-bit, map), define a new
`[data-style="x"]` block in the `<style>` at the top of `scenes.html`.
Rules: derive the palette from the style's real source, at most 2 font families, one dominant
accent color, text contrast >= 4.5:1. Mix styles (2) only as one main style plus one texture layer.

## Brand
When a product brand is requested, overlay the tokens from `references/brand.md` (or `LOCAL.md`)
on top of the style (`[data-style="brand"]{--accent:#...}`) and put the logo SVG under `assets/`.
