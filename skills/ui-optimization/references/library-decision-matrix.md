# Library decision matrix

Use with SKILL.md "UI library selection". Score = stack fit (0-3) + need fit (0-3) + a11y (0-2) + weight/consistency (0-2), +1 if already installed. Pick exactly 5.

## Need × library (3 = primary fit, 2 = good, 1 = pattern reference only, - = no)

| Need | shadcn | Base UI | Radix | Sonner | Vaul | cmdk | NumberFlow | pick-ui-lib | Beautiful UI | RareUI | Magic UI | Aceternity | 21st.dev |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Accessible primitives (dialog, menu, select) | 2 | 3 | 3 | - | 1 | 1 | - | 2 | - | - | - | - | 1 |
| Styled, themeable component set | 3 | 1 | 1 | - | - | - | - | 2 | 1 | 1 | 1 | 1 | 2 |
| Toasts / feedback | 2 | 1 | 1 | 3 | - | - | - | 2 | - | - | - | - | 1 |
| Drawer / bottom sheet / mobile panels | 2 | 1 | 1 | - | 3 | - | - | 2 | - | - | - | - | 1 |
| Command palette / search-everything | 2 | 1 | - | - | - | 3 | - | 2 | - | - | - | - | 1 |
| Animated numbers / KPIs / pricing | 1 | - | - | - | - | - | 3 | 1 | - | 1 | 2 | - | 1 |
| Motion / hero / background effects | - | - | - | - | - | - | 1 | 1 | - | 3 | 3 | 3 | 2 |
| AI chat / agent / approval UI | 1 | 1 | 1 | 2 | - | 1 | - | 1 | 3 | - | 1 | - | 2 |
| Unsure which library to adopt | 2 | 2 | 2 | - | - | - | - | 3 | - | - | - | - | 1 |
| Specific community block (pricing, upload) | 2 | - | - | - | - | - | - | 1 | 1 | 1 | 2 | 2 | 3 |

## Stack gates

| Stack | Installable | Use as pattern reference only |
|---|---|---|
| React + Tailwind (Next, Vite, Remix/React Router, Astro islands) | all 13 | - |
| React without Tailwind | Base UI, Radix, Sonner, Vaul, cmdk, NumberFlow | shadcn/Magic/Aceternity/21st/RareUI (or add Tailwind with user approval) |
| Vue / Svelte | NumberFlow ports | everything else (study ARIA/behavior, use local equivalents) |
| Plain HTML / CMS theme / server templates | NumberFlow web component | everything else |
| Native iOS / Android | none | interaction patterns only (sheets, toasts, command search) |

## Mode guard

- Operate / Read: max 1 effects library (Magic UI, Aceternity, RareUI); prefer primitives + widgets.
- Persuade / Experience: up to 2 effects libraries, still exactly 5 total.

## Default fives (starting points, then adjust by score)

- React + Tailwind SaaS dashboard: shadcn/ui, Radix (or Base UI), Sonner, cmdk, NumberFlow.
- React + Tailwind landing page: shadcn/ui, Magic UI, Aceternity UI, NumberFlow, 21st.dev.
- Mobile-heavy React app: shadcn/ui, Base UI, Vaul, Sonner, NumberFlow.
- AI/agent product UI: shadcn/ui, Beautiful UI, Sonner, cmdk, 21st.dev.
- Non-React site (pattern mode): Radix (ARIA patterns), Sonner (feedback timing), Vaul (sheet behavior), NumberFlow (installable web component), pick-ui-library (adoption advice).
