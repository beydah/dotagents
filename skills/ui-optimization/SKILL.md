---
name: ui-optimization
description: "Keeps one visual standard across a project and improves its interfaces. Finds pages with different buttons, fields, colors or corner radii, moves them to shared components, tokens and global CSS, and stops new drift with a baseline check. Also designs, critiques, audits and polishes pages, dashboards, forms, onboarding and iOS/Android screens: hierarchy, layout, typography, color, UX copy, accessibility, motion, responsive states. Use for any UI edit and for \"ui-optimization\", \"UI/UX\", \"every page has a different button\", \"make the design consistent\", \"design system\", \"DESIGN.md\", \"tokens\", \"global CSS\", \"improve the UX\", \"critique/audit/polish this page\", \"which UI library\", \"butonlar farklı\", \"tasarım tutarlılığı\", \"arayüzü düzelt\"; legacy alias /impeccable. Not for backend work, images or diagrams (image-gen, diagram-gen), report pages (artifact-gen) or crawling many sites for errors (site-check-up)."
metadata:
  version: 6.0.0
  replaces: impeccable
---

# UI optimization

One project, one look. A page should be built from what the project already owns, and a difference
should be a decision someone wrote down. On that base, do the design work with full craft.

Read `LOCAL.md` first if it exists next to this file or at
`.agents/skills/ui-optimization/LOCAL.md` in the working repo; it wins on conflict (brand tokens,
banned or required libraries, output folders). Paths below are relative to this folder.

## Operating modes

- **Guidance (default for questions)**: answer or review one spot; write no files.
- **Build**: any change to a page, component or style. The gate in step 5 applies.
- **Diff review**: read-only check of a branch, commit or PR for new drift.
- **Full audit**: inventory and ranked merge proposal for the whole project; changes no UI code.

## Steps

1. **Measure.** `python scripts/ui_consistency.py check --root <project> --json`. No baseline yet:
   `baseline --root <project> --write`. While `outputs/ui-registry.toon` says `status: draft`,
   confirm each owner first (rows marked CONFIRM or CHOOSE list the candidates), then save again
   with `--accept "registry confirmed"`. A project without its own copy of this skill needs
   `--out <folder>`; in read-only modes point `--out` at a scratch folder.
2. **Climb the reuse ladder** for every element you are about to write
   (`consistency-and-libraries#reuse-ladder`): not needed, shared component, global class or token,
   new variant at the source, library pick, new shared component. Take the first rung that works.
3. **Pick exactly 5 libraries**, every run:
   `python scripts/library_select.py --root <project> --needs <words> --surface operate --json`
   (needs: toast, dialog, select, date, menu, drawer, command, number, form, button, motion, ai).
   Each pick has an action. `reuse`: the project owns that component, use it and install nothing.
   `add`: a proposal that needs the user's yes. `pattern`: read for behavior only.
4. **Design.** Load `design-foundations#workflow-setup` once per session, then the section of the
   command that fits (table below), and `design-foundations#craft-floor` right before editing.
5. **Gate.** Run `check` again. In build mode `new_errors` must be 0: move the element to a lower
   rung, or mark a deliberate difference with `ui-exception: <reason>`. Old drift stays a warning;
   list it, do not fix it unasked. Then look at the page in its shipping sizes, use the keyboard,
   check contrast.
6. **Disproof and report.** Clear false alarms with `consistency-and-libraries#disproof`. Fill
   `templates/ui-report.toon`, save it as `outputs/ui-report-YYYY-MM-DD.toon` and run
   `python scripts/skill_docs.py report <file> --json`. In guidance mode answer in chat instead.

For sites styled by a theme, page builder or database, add the rendered inventory
(`consistency-and-libraries#rendered-inventory`): static files do not show the final look.

## Fixed rules

- An existing shared component beats every library pick; an existing token or global class beats
  every new value.
- The browser's own design never reaches the user: no unstyled controls, no `alert`, `confirm` or
  `prompt`, no native select, date, color, range or file face. Keep the semantic element underneath
  (`consistency-and-libraries#never-default`).
- The look of a button, field, card or badge is written in its owner, never in a page file.
- Never raise a baseline to pass the gate. `--accept` carries a decision the user made.

| Thought | What to do |
|---|---|
| "The select has our class, so it is styled" | Its popup is still the browser's. Use or build the shared select. |
| "This page is a one-off, a local style is faster" | Every drifted page started this way. Use the owner, or mark it with a reason. |
| "The old pages do the same" | Old drift is a warning, copying it is a new error. |
| "The shared button lacks this size" | Add the size to the owner if two screens need it. |
| "The demo is in 20 minutes" | Reuse is the fast path; the check takes seconds. |

## Reading the references

The references hold about 600 KB. Read single sections:
`python scripts/skill_docs.py section <file>#<id>`; without `#<id>` it lists the ids. A link such as
`references/<file>.toon#<id>` inside a section means the same thing.

| Reference | Commands and sections |
|---|---|
| `references/consistency-and-libraries.toon` | reuse-ladder, one-standard, global-css, never-default, exceptions, drift-gate, disproof, audit-procedure, rendered-inventory; libraries, decision-matrix, selection-procedure |
| `references/design-foundations.toon` | workflow-setup, workflow-how-to-design, workflow-modes, workflow-routing, craft-floor; new-work, new-work-world, new-work-comp, shape, init, document, extract, bolder, quieter, distill, colorize, typeset, layout, operate, foundations; craft (old alias of new-work) |
| `references/critique-and-audit.toon` | routing, workflow-questions, critique, critique-rubric, audit, audit-native, polish, hooks, doctor |
| `references/accessibility-and-states.toon` | harden, onboard, clarify, adapt, adapt-native |
| `references/motion-and-interaction.toon` | animate, delight, overdrive, optimize, live, generate |

Command choice: an explicit or clearly implied command loads its section. No argument: read
`critique-and-audit#routing` and offer its menu, never auto-run. A new surface or a new visual world:
`design-foundations#new-work`. `extract` is the command for moving repeated styles into the system;
combine it with `audit-procedure`. Native apps use the `-native` variant.

Kind of page (`--surface`, also sets how bold the design may be): persuade (landing, pricing), operate
(app, dashboard, admin), read (docs, articles), experience (portfolio). Details:
`design-foundations#workflow-modes`.

## Files

| Script (`--json`, `--selftest`; read-only unless `--write`) | Use |
|---|---|
| `scripts/ui_consistency.py` | `scan`, `baseline`, `check`, `snippet`, `rendered` |
| `scripts/library_select.py` | stack, existing components and the 5 picks |
| `scripts/tokens_check.py` | WCAG contrast of a token file; `--css <dir>` for CSS floor checks |
| `scripts/skill_docs.py` | print one reference section; validate a filled report |
| `scripts/engine/engine_check.py` | the bundled design engine is complete |

The design engine keeps its upstream name: launchers `scripts/engine/impeccable` and, on a Windows
shell without `sh`, `scripts/engine/impeccable.cmd`; project folder `.impeccable/`. It downloads its
binary once on first run. If it is unavailable, say so once and continue with the steps above.

| Template | Use |
|---|---|
| `templates/ui-report.toon` | result of a build, diff review or full audit |
| `templates/ui-registry.toon` | shape of `outputs/ui-registry.toon`, the owner of each family |
| `templates/design-tokens.toon` | starting tokens for a project that has none |
| `templates/design-md-skeleton.toon` | outline of a project DESIGN.md (stays Markdown, the engine reads it) |
| `templates/sub-agent-prompts.toon` | prompts for reviewer and producer roles; without sub-agents do the role inline |

`outputs/ui-baseline.toon` and `outputs/ui-registry.toon` belong to the project and are committed
with it. Reports are TOON.

## Boundaries

- Keep behavior, copy and everything outside the request as it is. Ask before changing factual copy.
- Adding a variant or size to a shared owner is fine when every other page stays the same. A new
  dependency, a change to how existing pages look, or fixing old drift needs the user's yes.
- Live CMS pages change only through the project's live-change skill.

## Done

- `check` reports 0 new errors, or the mode was read-only and every error is in the report.
- Every new element names its rung; exactly 5 picks are listed with an action.
- Every confirmed finding has file, line and evidence; what was not checked is written down.
