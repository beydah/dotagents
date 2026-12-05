---
name: ui-polish-pass
description: Critique and polish one screen or component with the ui-optimization skill, using five well-fitting libraries from the curated list.
trigger: The user says "polish this UI", "make this screen better", or asks for a UX review.
---

# ui-polish-pass

## Purpose
Raise the visual and interaction quality of one screen or component without changing its
behavior or breaking accessibility.

## Trigger
A named screen, route or component, optionally with a screenshot.

## Inputs
- Path or URL of the target UI.
- Constraints from `LOCAL.md`: framework, existing design tokens, supported browsers.

## Steps
1. Capture the baseline: screenshots at mobile, tablet and desktop widths.
2. Invoke skill `ui-optimization`. It critiques hierarchy, spacing, typography, color,
   states (empty, loading, error), motion and accessibility.
3. Let the skill pick five libraries from its list (shadcn/ui, Base UI, Radix, Sonner, Vaul,
   cmdk, NumberFlow, pick-ui-library, Beautiful UI, RareUI, Magic UI, Aceternity UI,
   21st.dev) that fit the stack. Confirm the choice with the user before adding dependencies.
4. Apply changes in small commits: tokens first, then layout, then components, then motion.
5. Check accessibility: keyboard order, focus ring, contrast, reduced-motion.
6. Capture after-screenshots at the same widths; place before/after side by side.
7. Run the project's lint, type check and tests from `LOCAL.md`.

## Outputs
- Changed UI files.
- Before/after screenshots and a short change list in `skills/ui-optimization/outputs/<date>_<target>/`.

## Done criteria
- Behavior unchanged; tests pass.
- No new accessibility violation; reduced-motion respected.
- New dependencies were approved by the user.
- Before/after evidence exists for all three widths.
