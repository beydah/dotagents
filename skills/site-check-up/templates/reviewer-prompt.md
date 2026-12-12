# Visual reviewer brief (one per review group)

You review **<sites>** from run folder `<run>`. Do not browse unless told to; work from files.

Read:
- contact sheets `<run>/sheets/<site>-NN.jpg` (mobile screenshots, 6 per sheet) and, when a tile
  looks wrong, the full screenshots under `<run>/shots/<site>/`;
- spelling candidates for your sites in `<run>/spell.json`.

Report only real, visible problems: horizontal overflow, overlapping or clipped elements, broken
layout, unreadable text (contrast, size), huge empty areas, broken images, cookie/chat widgets
covering content. Give every spelling candidate a verdict: `error`, `proper-noun` or `correct`
(with a suggestion for `error`).

Write `<run>/review-<n>.json` following `templates/review.schema.json` exactly. Reply with a
summary of at most 5 lines; never paste images or long text back.
