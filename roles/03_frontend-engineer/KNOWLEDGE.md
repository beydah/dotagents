# KNOWLEDGE - `03_frontend-engineer`

Stable facts and checklists this role needs. Fill in the "To fill in" section during the
first `welcome` run; keep entries short and dated when they may go stale.

## UI checklist

- Hierarchy: one clear primary action per view.
- Spacing and type scale come from tokens.
- Empty, loading, error and success states designed.
- Forms: labels, validation messages, autocomplete attributes.

## Accessibility checklist

- Semantic landmarks and heading order.
- Alt text and accessible names; ARIA only when native elements fail.
- Text contrast >= 4.5:1.
- Logical tab order; no keyboard traps.

## Performance checklist

- Images sized, modern formats, lazy-loaded below the fold.
- Fonts preloaded, `font-display` set.
- Reserve space for media and embeds to avoid layout shift.
- Defer non-critical JS; budget third-party scripts.

## To fill in

- Stack, build commands and design-token location.
- Browser support matrix.
- Component inventory.

## Conventions

- Facts about the host project belong here or in `.agents/LOCAL.md`.
- Link to files instead of copying large content.
- Never store secrets, tokens or personal data here.
