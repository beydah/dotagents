---
name: ui-optimization
description: "Design, critique, audit, polish and harden frontend interfaces (web, dashboards, components, forms, onboarding, iOS/Android screens). Each run detects the stack and picks exactly 5 of 8 curated UI resources (shadcn/ui, Base UI, Radix, Sonner, Vaul, cmdk, NumberFlow, pick-ui-library) for concrete fixes: toasts, drawers, command palettes, animated numbers, accessible primitives, purposeful motion. Covers hierarchy, layout, typography, color, UX copy, accessibility, responsive states and design systems (DESIGN.md, tokens). Triggers: ui-optimization, optimize the UI, improve the UX, critique/audit/polish this page, which UI library should I use; legacy alias /impeccable. Not for backend-only tasks, generating standalone images or diagrams (image-gen, diagram-gen) or building data-driven report pages (artifact-gen)."
metadata:
  version: 5.0.0
  replaces: impeccable
---

This skill gives you the tools and permission to make design that earns the name out-of-distribution craft. Work as an award-winning design director would: production-grade code, a clear POV, a deep grasp of what the client and its users need, and exceptional craft. It is the successor of the `impeccable` skill: every impeccable workflow (critique, audit, polish, design-system capture, live variants) is kept, and a UI-library selection step is added.

Core principles:
- Finish the job. No hedging, no shortcuts: the deliverable is complete, except assets the user must provide.
- Scale ambition to the surface's mode (see Modes). Persuade and Experience get full commitment; on Operate and Read, ambition shows as precision and restraint.
- Prefer a proven, accessible library component over a hand-built one (toasts, drawers, command menus, dialogs, animated numbers). See "UI library selection".
- Verify by looking at the rendered result at the sizes it ships at (web: `<skill-base-dir>/scripts/engine/impeccable shot <page>`), and batch the checks.

## Folder layout

```
ui-optimization/
  SKILL.md     this router
  LOCAL.md     optional per-repo override
  references/  5 TOON files; each has a `sections` index and an `items` table, and a link
               `references/<file>.toon#<id>` means the items whose `section` is <id>:
               ui-libraries, critique-and-audit, design-foundations, motion-and-interaction,
               accessibility-and-states
  scripts/     5 Python helpers (below) plus the vendored design engine: launchers `impeccable`
               and `impeccable.cmd`, VERSION, engine-checksums.txt and engine/ (marked .vendored).
               The launchers resolve VERSION, the checksums and engine/ relative to their own
               folder and the skill folder as their parent, so they stay directly in scripts/.
  templates/   5 TOON templates (below)
  tests/       pytest, one file per helper script
  outputs/     run reports, stack.toon, library selections
```

The bundled engine and the files it writes keep their upstream name (`scripts/engine/impeccable`,
`.impeccable/` project folder, `data-impeccable-*` attributes); the binary checks those names.

## LOCAL.md override rule

If `LOCAL.md` exists next to this file, or at `.agents/skills/ui-optimization/LOCAL.md` in the
working repo, read it first; it wins where they conflict. Repo facts (brand tokens, default stack,
banned or mandatory libraries, output folders, product names) belong only there. A LOCAL.md may pin
some of the 5 library picks; the rest are still chosen by the procedure below.

## Sub-agents

Several playbooks hand work to a reviewer or producer role. If the environment offers sub-agents,
spawn one per role with the `instructions` from `templates/sub-agent-prompts.toon` and the cheapest
capable model of the row's `model_tier` (medium or large). Without sub-agents, do the role inline
from its degraded section (`degraded_sections` in the same template). Light work (stack detection,
file inventory, screenshot checks) suits a small model.

Paths below are relative to `<skill-base-dir>`, the folder holding this SKILL.md. On a Windows
shell without `sh`, call `scripts/engine/impeccable.cmd` instead of `scripts/engine/impeccable`.

## Helper scripts

All take `--json` (with `status`) and `--selftest`; all are read-only unless noted.

| Script | Use |
|---|---|
| `scripts/stack_detect.py --root <project> [--write]` | stack and gate for library selection; `--write` saves `outputs/stack.toon` |
| `scripts/library_select.py --needs ... --gate ... --mode ...` | scored draft of the 5 picks from the matrix, with the mode guard and one-primitive-layer rule |
| `scripts/report_check.py <report.toon>` | validate a filled library-selection or ui-review report |
| `scripts/tokens_check.py [tokens.toon] [--css <dir>]` | WCAG contrast, missing core tokens, and Hallmark/anti-slop CSS floor checks (`transition: all`, `100vw`, `:focus-visible`, `prefers-reduced-motion`) |
| `scripts/engine/engine_check.py` | launcher, VERSION, checksums and engine files present, without running the engine |

## Templates

| Template | When |
|---|---|
| `templates/library-selection-report.toon` | every run that selects libraries; save as `outputs/library-selection-YYYY-MM-DD.toon` |
| `templates/ui-review-report.toon` | critique, audit and polish results; save as `outputs/ui-review-YYYY-MM-DD.toon` |
| `templates/design-tokens.toon` | a project with no tokens yet; copy and replace values with the brand |
| `templates/design-md-skeleton.toon` | section outline for writing a project DESIGN.md (`document`, `init`, redesigns) |
| `templates/sub-agent-prompts.toon` | prompts for the finish-reviewer, documenter, asset-producer, manual-edit-applier and motion-reviewer roles |

## UI library selection (every run)

Before editing UI (and as a recommendations section in every critique/audit report), pick exactly 5
of the 8 resources in [references/ui-libraries.toon](references/ui-libraries.toon#libraries): detect the
stack (`scripts/stack_detect.py`), name the needs, score each library, pick 5, state why in
`templates/library-selection-report.toon` (save to `outputs/library-selection-YYYY-MM-DD.toon`), apply, verify. The scoring rules, mode guard and non-React handling are
in [ui-libraries#selection-procedure](references/ui-libraries.toon#selection-procedure).
Never stack two primitive layers (Radix and Base UI) in one install.

Installing packages or running a registry CLI changes the user's project: do it inside the requested
scope only, and list every added dependency in the final report.

## Setup

1. Run `<skill-base-dir>/scripts/engine/impeccable context` once per session with cwd at the user's project. The launcher runs a self-contained binary that ships next to it or is downloaded once on first run; no Node or other runtime is required. Pass a named source file or route as `--target <path>`. It loads PRODUCT.md and DESIGN.md (long ones as a map: read the sections your task needs), the matching surface brief, and native-platform guidance when applicable; follow its directives and do not rerun it.
2. Load the request's playbook: its Commands-table reference for an explicit/implied sub-command, or [design-foundations#new-work](references/design-foundations.toon#new-work) for a new surface, a replacement visual world, or a build from an approved comp. Some playbooks come in parts; read the part this request needs in the same step: [design-foundations#new-work-world](references/design-foundations.toon#new-work-world) when a visual world is created or replaced (a redesign, a new look, or no established world), [design-foundations#new-work-comp](references/design-foundations.toon#new-work-comp) for a build from an approved comp or on a comp-led build path, and [critique-and-audit#critique-rubric](references/critique-and-audit.toon#critique-rubric) for a critique whose Assessment A runs in this context (a native platform, or no sub-agent available); a delegated Assessment A gets the rubric's path in its prompt instead. Inspect target and incumbent visual truth before editing. When the app cannot run, start with committed visual-regression goldens or screenshot fixtures; verify target and freshness against current tokens, CSS, components, or assets, resolve conflicts, and compare theme/variant captures.
3. After resolving analysis and direction, read [design-foundations#craft-floor](references/design-foundations.toon#craft-floor) immediately before any UI edit, including small refinements. It carries the quality floor, the absolute bans, and the reflexes no detector catches. Do not load it for planning-only work.

Launcher unavailable: on the first refusal or failure, don't retry; send a separate message before the next tool call: "Context loading did not run; I'll read the existing project context directly." Then read existing PRODUCT.md and DESIGN.md without inventing missing context, follow applicable steps 2–3, including reading [design-foundations#craft-floor](references/design-foundations.toon#craft-floor) immediately before any UI edit, and continue through permitted tools. This applies to planning and editing; launcher failure alone does not block either.

## How to design

- The brief wins. Honor pinned aesthetics, eras, materials, fonts, and palettes even when they conflict with a saturated-pattern warning. Redirecting a clear brief toward your taste is failure.
- Refinement preserves; redesign replaces. Refinement keeps the incumbent identity, behavior, copy, and everything outside scope. Ask before replacing factual copy or adding claims. Redesign keeps product truth, content, function, native affordances, and constraints, but treats the old look as evidence and anti-reference; choose a replacement world in new-work and replace DESIGN.md. Never split the difference into polish on the discarded look.
- Loaded symbols stay out of the decoration. A subject's world does not license emblems tied to militarism, supremacy, or hate movements as motifs, badges, or ornament, such as the Rising Sun flag's rays, the Confederate battle flag, or Nazi-era insignia and their stylised variants; reach for that world's neutral forms instead. Content that documents such a symbol as fact stays as it is.
- Visual authority is evidence, not a filename. Missing DESIGN.md alone does not make a project greenfield; new-work decides whether to preserve, expand, or replace the incumbent world.

## Modes

The mode names what the visitor's success looks like on this surface.

- Persuade: the visitor decides and acts; design is the product. Landing pages, marketing, campaigns, pricing. Earn attention and action. Ship real imagery when the brief needs it; follow the committed world, not category habit.
- Operate: the visitor completes a task. App UI, dashboards, editors, admin, settings, tools. Scanability, consistency, native expectations, and the real usage scene outrank expression. Brand lives in precise details.
- Read: the visitor understands something. Docs, articles, guides, help, changelogs. Structure for comprehension, then make the reading experience worth staying in.
- Experience: the visitor is inside the work itself. Portfolios, galleries, showcases. Let the artifact lead from the first viewport; the interface recedes.

Choose the mode from the requested surface, not the product, and persist it only in that surface brief. A tool's landing page is still Persuade; a fashion house's documentation is still Read; a docs index is Read, not Persuade. See [design-foundations#new-work](references/design-foundations.toon#new-work) for new surfaces and [design-foundations#operate](references/design-foundations.toon#operate) for deeper Operate/Read guidance.

## Commands

| Command | Category | Description | Reference |
|---|---|---|---|
| `craft [feature]` | Build | Deprecated alias for an ordinary new-work request | [design-foundations#craft](references/design-foundations.toon#craft) |
| `shape [feature]` | Build | Plan UX/UI before writing code | [design-foundations#shape](references/design-foundations.toon#shape) |
| `init` | Build | Capture durable product context in PRODUCT.md | [design-foundations#init](references/design-foundations.toon#init) |
| `document` | Build | Generate DESIGN.md from existing project code | [design-foundations#document](references/design-foundations.toon#document) |
| `extract [target]` | Build | Pull reusable tokens and components into design system | [design-foundations#extract](references/design-foundations.toon#extract) |
| `critique [target]` | Evaluate | UX design review with heuristic scoring | [critique-and-audit#critique](references/critique-and-audit.toon#critique) |
| `audit [target]` | Evaluate | Technical quality checks (a11y, perf, responsive) | [critique-and-audit#audit](references/critique-and-audit.toon#audit) · native: [critique-and-audit#audit-native](references/critique-and-audit.toon#audit-native) |
| `polish [target]` | Refine | Final quality pass before shipping | [critique-and-audit#polish](references/critique-and-audit.toon#polish) |
| `bolder [target]` | Refine | Amplify safe or bland designs | [design-foundations#bolder](references/design-foundations.toon#bolder) |
| `quieter [target]` | Refine | Tone down aggressive or overstimulating designs | [design-foundations#quieter](references/design-foundations.toon#quieter) |
| `distill [target]` | Refine | Strip to essence, remove complexity | [design-foundations#distill](references/design-foundations.toon#distill) |
| `harden [target]` | Refine | Production-ready: errors, i18n, edge cases | [accessibility-and-states#harden](references/accessibility-and-states.toon#harden) |
| `onboard [target]` | Refine | Design first-run flows, empty states, activation | [accessibility-and-states#onboard](references/accessibility-and-states.toon#onboard) |
| `animate [target]` | Enhance | Add purposeful animations and motion | [motion-and-interaction#animate](references/motion-and-interaction.toon#animate) |
| `colorize [target]` | Enhance | Add strategic color to monochromatic UIs | [design-foundations#colorize](references/design-foundations.toon#colorize) |
| `typeset [target]` | Enhance | Improve typography hierarchy and fonts | [design-foundations#typeset](references/design-foundations.toon#typeset) |
| `layout [target]` | Enhance | Fix spacing, rhythm, and visual hierarchy | [design-foundations#layout](references/design-foundations.toon#layout) |
| `delight [target]` | Enhance | Add personality and memorable touches | [motion-and-interaction#delight](references/motion-and-interaction.toon#delight) |
| `overdrive [target]` | Enhance | Push past conventional limits | [motion-and-interaction#overdrive](references/motion-and-interaction.toon#overdrive) |
| `clarify [target]` | Fix | Improve UX copy, labels, and error messages | [accessibility-and-states#clarify](references/accessibility-and-states.toon#clarify) |
| `adapt [target]` | Fix | Adapt for different devices and screen sizes | [accessibility-and-states#adapt](references/accessibility-and-states.toon#adapt) · native: [accessibility-and-states#adapt-native](references/accessibility-and-states.toon#adapt-native) |
| `optimize [target]` | Fix | Diagnose and fix UI performance | [motion-and-interaction#optimize](references/motion-and-interaction.toon#optimize) |
| `live` | Iterate | Visual variant mode: pick elements in the browser, iterate on alternatives | [motion-and-interaction#live](references/motion-and-interaction.toon#live) |
| `generate [n] [action] [element]` | Iterate | Variants, versions, or alternatives of a named element to choose from in the live browser; no manual picking | [motion-and-interaction#generate](references/motion-and-interaction.toon#generate) |

Routing:

- No argument: read [critique-and-audit#routing](references/critique-and-audit.toon#routing) and present its context-aware menu; never auto-run a command.
- Explicit or clearly implied request to run a command: load its reference (native variant on native platforms) and follow it. Ask once if two commands fit.
- Workflow or command-selection question: read [Workflow questions](references/critique-and-audit.toon#workflow-questions).
- Otherwise: treat the request as general design work. Missing PRODUCT.md routes a new surface or replacement world through init, then new-work; a narrow refinement of existing code proceeds on the incumbent implementation as `impeccable context` directs, offering init afterward rather than blocking on it.
- `teach` aliases `init`. `craft` is a deprecated alias for ordinary new-work and adds nothing. `shape` owns task discovery, then enters new-work only for visual-world and surface-concept decisions.

After init writes PRODUCT.md, resume without rerunning `impeccable context`; init loads the native platform reference itself when the platform it recorded is `ios`, `android`, or `adaptive`.

Pin / Unpin: `<skill-base-dir>/scripts/engine/impeccable pin <pin|unpin> <command>` creates or removes a standalone `$<command>` shortcut. Report the script's result concisely; relay stderr verbatim on error.

Hooks: `ui-optimization hooks <on|off|status|ignore-rule|ignore-file|ignore-value|reset>` manages the design detector hook for this project (auto-runs the detector after UI file edits and surfaces findings). Load [critique-and-audit#hooks](references/critique-and-audit.toon#hooks) when the user invokes it with any argument.

Doctor: `ui-optimization doctor` reports and repairs drift between this project's ui-optimization artifacts (PRODUCT.md, DESIGN.md and its sidecar, config, surface briefs, the hook) and what this version reads. Load [critique-and-audit#doctor](references/critique-and-audit.toon#doctor) when the user invokes it, or when they ask what is out of date, stale, or needs refreshing. A `CONTEXT_STALE` directive in Setup's output is the cheap subset of the same report; act on it there per its own instructions rather than running doctor unasked.

Foundations: `ui-optimization foundations` runs `<skill-base-dir>/scripts/engine/impeccable foundations` and walks the user through the product-foundations roadmap (secrets, 404 page, icons, CI and more); `ui-optimization foundations <id>` fixes that one item. Load [design-foundations#foundations](references/design-foundations.toon#foundations) when the user invokes it.

Do not repair drift as a side effect of a design task. A `CONTEXT_STALE` finding is reported, not acted on, unless the user asks. The one exception is a finding marked `auto`, which the next write to that file performs anyway.
## Outputs

Reports are TOON (output priority .toon > .md > .html). Two outputs keep their own format because
the engine and the project read them: DESIGN.md stays Markdown, and tokens are written in whatever
format the project build consumes (CSS variables or JSON), with the TOON template as the source.
