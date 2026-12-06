---
name: ui-polish-pass
description: Critique and polish one screen or component with the ui-optimization skill, using the five best-fitting libraries from its curated list, with before/after evidence.
skills: [ui-optimization]
tools: [page_head_check.py, privacy_guard_audit.py]
roles: [03_frontend-engineer, 07_qa-engineer, 01_product-manager]
est_time: "45-90 min"
---

# ui-polish-pass

Commands run from the kit root. `<skill-base-dir>` is `skills/ui-optimization` (or its
installed path). The bundled engine is a shell launcher: `sh <skill-base-dir>/scripts/impeccable`,
or `scripts/impeccable.cmd` on Windows shells without `sh`.

## Purpose
Raise the visual and interaction quality of one screen or component without changing its
behavior or breaking accessibility.

## When to use / not use
Use:
- A named screen, route or component with "polish this UI", "make this screen better" or a
  UX review request, optionally with a screenshot.

Do not use:
- Backend-only work.
- A full redesign or new product surface: use `plan-and-delegate` and let the skill's
  design flow (context, init, new-work) lead.
- When adding dependencies is forbidden and the stack is plain static HTML: ask the user
  whether native alternatives are acceptable.

## Inputs
- Path or URL of the target UI.
- Constraints from `LOCAL.md`: framework, tokens, supported browsers, lint/test commands.
- Permission to add dependencies (asked in step 4).

## Flow
```mermaid
flowchart TD
  A[Target screen] --> B["impeccable context"]
  B --> C[Baseline screenshots x3 widths]
  C --> D["impeccable detect: anti-patterns"]
  D --> E[Critique: hierarchy, states, a11y]
  E --> F[Pick 5 libraries, detected stack]
  F --> G{User approves dependencies?}
  G -- no --> H[Use native or existing] --> I
  G -- yes --> I[Apply changes in small commits]
  I --> J[Lint, types, tests]
  J --> K{Pass and a11y ok?}
  K -- no --> I
  K -- yes --> L[After screenshots, side by side]
```

## Steps
1. Load design context once per session:
   `sh <skill-base-dir>/scripts/impeccable context` from the user's project; pass
   `--target <path>` for a named file or route.
2. Capture the baseline: screenshots at mobile, tablet and desktop widths
   (`sh <skill-base-dir>/scripts/impeccable shot <page>` for web pages).
3. Scan for anti-patterns: `sh <skill-base-dir>/scripts/impeccable detect <file-dir-or-url>`.
4. Invoke skill `ui-optimization`. It detects the stack, critiques hierarchy, spacing,
   typography, color, copy, states (empty, loading, error), motion and accessibility, and
   picks exactly five of its eight libraries (shadcn/ui, Base UI, Radix, Sonner, Vaul, cmdk,
   NumberFlow, pick-ui-library). It writes `outputs/library-selection-<YYYY-MM-DD>.md` and
   `state/last-selection.json`. Ask the user before adding any dependency.
5. Apply changes in small commits, staged by name: tokens, then layout, then components,
   then motion. Do not change behavior.
6. Check accessibility: keyboard order, visible focus, contrast, reduced-motion, labels.
7. Capture after-screenshots at the same widths; place before/after side by side.
8. Run the project's lint, type check and tests from `LOCAL.md`; for static pages also
   `python tools/page_head_check.py <page.html> --json` to confirm the head did not regress,
   and `python tools/privacy_guard_audit.py --root <project> --json` before committing assets.

## Failure handling
- Engine launcher cannot download or verify its binary (offline, checksum mismatch): do not
  bypass verification; continue with a manual critique and say the automated scan was skipped.
- `detect` reports false positives: record an ignore rule only with the user's agreement
  (`impeccable ignores`).
- Library conflicts with the stack (for example React-only package in static HTML): drop it,
  take the next-best fit, and update the selection report.
- Tests or lint fail after a change: revert that commit, fix, re-apply; behavior must not
  change.
- Screenshots differ at only one width: fix responsive rules there before polishing others.
- User declines dependencies: finish with native CSS/HTML solutions and note the trade-off.

## Outputs
- Changed UI files (small commits).
- `skills/ui-optimization/outputs/<YYYY-MM-DD>_<target>/`: before/after screenshots, change
  list, `library-selection-<YYYY-MM-DD>.md`.
- `skills/ui-optimization/state/` with detected stack and last selection.

## Done criteria
- [ ] Behavior unchanged; lint, types and tests pass.
- [ ] No new accessibility violation; reduced-motion respected.
- [ ] New dependencies were approved by the user; exactly five libraries evaluated.
- [ ] Before/after evidence exists for all three widths.

## Related flows
- `site-health-check` - produces UI-facing findings to polish.
- `plan-and-delegate` - for multi-screen redesigns.
- `release-artifact` - when the polished page is a published artifact.
