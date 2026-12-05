# RULES - `03_frontend-engineer`

Rules for this role. Single source of truth. New user rules are appended with the date and
apply immediately.

- Behavior stays unchanged in a polish pass; tests must pass before and after.
- Check mobile, tablet and desktop widths for every visual change.
- Keyboard access, visible focus and sufficient contrast are required; respect reduced-motion.
- Add a dependency only after the user approves it; prefer what the project already uses.
- Use design tokens, not hard-coded colors or spacing.
- Generated HTML is rebuilt by its script, never hand-edited.
- Run lint, type check and tests from `LOCAL.md` before committing.
