# UI libraries: the 13 curated resources

Read during "UI library selection" in SKILL.md. Facts were checked against each project's own site in December 2026; where a site did not state something (often the license), the entry says "verify". Snippets are illustrative, written for this skill; check the live docs for current APIs before installing.

Quick legend: **Kind** = primitives (unstyled, accessible behavior) · system (styled, copy-in components) · widget (one job done well) · effects (motion/marketing visuals) · registry (marketplace of copy-in components) · agent skill.

---

## 1. shadcn/ui — https://ui.shadcn.com
- **What:** Open-code component system. A CLI copies component source into your repo (`components/ui/`), styled with Tailwind and built on accessible primitives (Radix by default; Base UI variants exist). Also a registry protocol other libraries (Magic UI, Aceternity, 21st.dev, RareUI) plug into.
- **Pick when:** React project needs a coherent, themeable component set you own; dashboards/admin/forms; when `components.json` already exists.
- **Install:** `npx shadcn@latest init` (new projects: `npx shadcn@latest init -t <framework>`), then `npx shadcn@latest add button dialog sonner`.
- **Requires:** React + Tailwind CSS. Documented for Next.js, Vite, React Router, Astro, TanStack Start, Laravel (Inertia), manual setups.
- **A11y:** Inherits primitive behavior (focus trap, ARIA roles, keyboard). Your edits can break it: keep the primitive parts and labels.
- **License:** MIT (per GitHub repo; site page did not restate it).
- **Usage:**
  ```tsx
  // after: npx shadcn@latest add dialog button
  <Dialog>
    <DialogTrigger asChild><Button variant="outline">Edit profile</Button></DialogTrigger>
    <DialogContent><DialogTitle>Edit profile</DialogTitle>{/* form */}</DialogContent>
  </Dialog>
  ```
  Theming: change CSS variables (`--primary`, `--radius`) once instead of per-component classes.

## 2. Base UI — https://base-ui.com
- **What:** Unstyled React primitives from the teams behind Radix, Floating UI and Material UI; single package, tree-shaken.
- **Pick when:** You need accessible primitives with full styling control and a modern, actively developed API; new projects choosing a primitive layer; components Radix lacks (e.g. number field, combobox variants).
- **Install:** `npm i @base-ui/react`
- **Requires:** React. Any styling: Tailwind, CSS Modules, CSS-in-JS, plain CSS.
- **A11y:** Built-in ARIA and keyboard handling; has a dedicated accessibility guide (labels remain your job).
- **License:** MIT per its repository (verify; quick-start page did not state it).
- **Usage:**
  ```tsx
  import { Popover } from '@base-ui/react/popover';
  <Popover.Root>
    <Popover.Trigger className="btn">Filters</Popover.Trigger>
    <Popover.Portal><Popover.Positioner sideOffset={8}>
      <Popover.Popup className="panel">...</Popover.Popup>
    </Popover.Positioner></Popover.Portal>
  </Popover.Root>
  ```

## 3. Radix Primitives — https://www.radix-ui.com
- **What:** Mature unstyled accessible React primitives (dialog, dropdown, popover, tabs, tooltip, select...), plus Radix Themes (styled) and Colors.
- **Pick when:** React project already on Radix (or shadcn default style); need battle-tested WAI-ARIA patterns.
- **Install:** `npm i radix-ui` (single package; per-primitive `@radix-ui/react-*` packages also exist).
- **Requires:** React. Styling is yours.
- **A11y:** Follows WAI-ARIA authoring practices; focus management, dismissal, layering handled.
- **License:** MIT (per repo; verify).
- **Usage:**
  ```tsx
  import { DropdownMenu } from 'radix-ui';
  <DropdownMenu.Root>
    <DropdownMenu.Trigger aria-label="Row actions">⋯</DropdownMenu.Trigger>
    <DropdownMenu.Portal><DropdownMenu.Content sideOffset={4}>
      <DropdownMenu.Item onSelect={rename}>Rename</DropdownMenu.Item>
    </DropdownMenu.Content></DropdownMenu.Portal>
  </DropdownMenu.Root>
  ```

## 4. Sonner — https://sonner.emilkowal.ski
- **What:** Opinionated toast component for React; stacked, swipe-dismissable toasts with promise states.
- **Pick when:** Any React app showing feedback (saved, copied, failed, undo). Replace hand-rolled or `alert()` feedback.
- **Install:** `npm i sonner` (or `npx shadcn@latest add sonner`).
- **Requires:** React. No Tailwind needed.
- **A11y:** Uses a live region so toasts are announced; keep messages short, never put the only path to an action in a toast.
- **License:** MIT (per repo; verify).
- **Usage:**
  ```tsx
  // once, at the app root
  <Toaster richColors position="bottom-right" />
  // anywhere
  toast.promise(save(), { loading: 'Saving…', success: 'Saved', error: 'Could not save' });
  ```

## 5. Vaul — https://vaul.emilkowal.ski
- **What:** Drawer / bottom-sheet component for React with drag-to-dismiss and snap points; dialog semantics.
- **Pick when:** Mobile-first flows, filters or detail panels on small screens, replacing a desktop modal on phones.
- **Install:** `npm i vaul` (or `npx shadcn@latest add drawer`).
- **Requires:** React.
- **A11y:** Dialog semantics (focus trap, Escape, title). Always render a `Drawer.Title`. Check the repo for current maintenance status before adopting in new long-lived code (verify).
- **License:** MIT (per repo; verify).
- **Usage:**
  ```tsx
  import { Drawer } from 'vaul';
  <Drawer.Root>
    <Drawer.Trigger>Filters</Drawer.Trigger>
    <Drawer.Portal><Drawer.Overlay className="fixed inset-0 bg-black/40" />
      <Drawer.Content className="fixed bottom-0 inset-x-0 rounded-t-xl bg-white">
        <Drawer.Title>Filters</Drawer.Title>...
      </Drawer.Content></Drawer.Portal>
  </Drawer.Root>
  ```

## 6. cmdk — https://cmdk.paco.me (redirects to github.com/dip/cmdk)
- **What:** Unstyled, composable command menu (⌘K palette / filterable list) for React with built-in fuzzy filtering and sorting.
- **Pick when:** Power-user navigation, search-everything, action launchers, large comboboxes.
- **Install:** `npm i cmdk` (or `npx shadcn@latest add command`).
- **Requires:** React. `Command.Dialog` composes Radix Dialog.
- **A11y:** Labels, ARIA and DOM order tested with VoiceOver per its docs; supply a visible or `label` prop.
- **License:** MIT.
- **Usage:**
  ```tsx
  <Command.Dialog open={open} onOpenChange={setOpen} label="Command menu">
    <Command.Input placeholder="Search…" />
    <Command.List>
      <Command.Empty>No results.</Command.Empty>
      <Command.Group heading="Pages"><Command.Item onSelect={() => go('/billing')}>Billing</Command.Item></Command.Group>
    </Command.List>
  </Command.Dialog>
  ```

## 7. NumberFlow — https://number-flow.barvian.me
- **What:** Dependency-free animated number transitions (digits roll), formatting via `Intl.NumberFormat`.
- **Pick when:** KPIs, prices, counters, pricing toggles (monthly/yearly), live stats.
- **Install:** React `npm i @number-flow/react`; Vue `@number-flow/vue`; Svelte `@number-flow/svelte`; vanilla web component `number-flow` (verify package names on the site per framework).
- **Requires:** None beyond the framework port.
- **A11y:** `respectMotionPreference` defaults to true (honors reduced motion); the value stays readable as text.
- **License:** MIT per repo (verify; site page did not state it).
- **Usage:**
  ```tsx
  <NumberFlow value={price} format={{ style: 'currency', currency: 'USD' }} />
  ```

## 8. pick-ui-library (agent skill) — https://github.com/emilkowalski/skills
- **What:** An agent skill in a design-engineering skills collection (also animation, gestures, review skills). It guides an agent to choose a trusted, maintained library instead of hand-building components.
- **Pick when:** The team is undecided what to adopt, or the request is "which library should we use?". Use as a second opinion to this skill's matrix, not a runtime dependency.
- **Install:** `npx skills@latest add emilkowalski/skills`, or in Claude Code `/plugin marketplace add emilkowalski/skills` then `/plugin install emil@emilkowalski`.
- **Requires:** An agent harness that loads skills.
- **A11y:** n/a (advisory).
- **License:** MIT.
- **Usage:** Run it with the detected stack and needs list; reconcile its picks with your 5 and note disagreements in the selection report.

## 9. Beautiful UI — https://beautifului.dev
- **What:** Copy-paste gallery of UI primitives for AI-native interfaces (loaders, chat panels, approval cards, tables).
- **Pick when:** Chat/agent/streaming interfaces; human-in-the-loop approval flows.
- **Install:** Copy-paste; no CLI shown on the site (verify).
- **Requires:** Not stated on the landing page (verify; likely React + Tailwind).
- **A11y:** Not documented; audit each copied component (live regions for streaming, focus on approval actions).
- **License:** Footer links an MIT license (verify).
- **Usage:** Use its approval-card pattern: clear action summary, primary approve, secondary reject, details collapsed; port to your system's tokens.

## 10. RareUI — https://rareui.in (now redirects to a renamed site)
- **What:** Polished animated React components; site has been renamed (the domain 301-redirects). Ships its own CLI and a shadcn registry.
- **Pick when:** Persuade/Experience surfaces needing distinctive micro-interactions not found in the bigger effect libraries.
- **Install:** Via its CLI or `npx shadcn@latest add <registry-url>` (exact command: verify on site).
- **Requires:** React (Tailwind and Motion likely; verify).
- **A11y:** Not documented; check reduced motion and focus states on every import.
- **License:** Not stated; sponsorship tiers exist (verify before commercial use).
- **Usage:** Treat as a single-component source; restyle to existing tokens.

## 11. Magic UI — https://magicui.design
- **What:** 150+ free animated components and effects (marquee, globe, bento grid, number ticker, shimmer button) distributed through the shadcn registry; paid Pro templates.
- **Pick when:** Landing pages and marketing sections on React + Tailwind; adding one tasteful effect.
- **Install:** `npx shadcn@latest add @magicui/marquee` (after `shadcn init`).
- **Requires:** React, Tailwind, Motion (`motion` package) for animated pieces; Next.js-friendly.
- **A11y:** Decorative effects: add `aria-hidden` to pure decoration, gate loops behind `prefers-reduced-motion`.
- **License:** Free components MIT per repo (verify); Pro is a one-time purchase.
- **Usage:**
  ```tsx
  <Marquee pauseOnHover className="[--duration:30s]">{logos.map(l => <Logo key={l.id} {...l} />)}</Marquee>
  ```

## 12. Aceternity UI — https://ui.aceternity.com
- **What:** Copy-paste animated components and blocks (spotlight, 3D cards, background beams, hero sections); free set plus paid All-Access.
- **Pick when:** High-impact Persuade/Experience pages; one signature effect per page.
- **Install:** shadcn CLI registry or copy-paste (exact command per component on site).
- **Requires:** React, Next.js-oriented, Tailwind CSS, Motion.
- **A11y:** Heavy effects: provide reduced-motion fallbacks, keep text contrast over animated backgrounds, avoid motion on Operate surfaces.
- **License:** Own license page; read it before commercial use (verify).
- **Usage:** Wrap a hero headline in a spotlight/background effect, keep the CTA a plain, high-contrast button.

## 13. 21st.dev — https://21st.dev
- **What:** Community registry of React + Tailwind + shadcn components, blocks, templates and themes; MCP/CLI for coding agents.
- **Pick when:** You need a specific community component (pricing table, file upload, timeline) fast in a shadcn project.
- **Install:** Per-component `npx shadcn@latest add <component-url>`; agent setup `npx @21st-dev/cli@latest init`.
- **Requires:** React, Tailwind, shadcn conventions.
- **A11y:** Varies by author; audit every import.
- **License:** Varies per component/author; copied code lives in your repo (verify per item).
- **Usage:** Search by need, inspect source before adding, then normalize to your tokens.

---

## Summary table

| # | Resource | Kind | Stack | Install | License |
|---|---|---|---|---|---|
| 1 | shadcn/ui | system + registry | React + Tailwind | `npx shadcn@latest init` | MIT |
| 2 | Base UI | primitives | React | `npm i @base-ui/react` | MIT (verify) |
| 3 | Radix | primitives | React | `npm i radix-ui` | MIT (verify) |
| 4 | Sonner | widget: toast | React | `npm i sonner` | MIT (verify) |
| 5 | Vaul | widget: drawer | React | `npm i vaul` | MIT (verify) |
| 6 | cmdk | widget: command menu | React | `npm i cmdk` | MIT |
| 7 | NumberFlow | widget: animated number | React/Vue/Svelte/vanilla | `npm i @number-flow/react` | MIT (verify) |
| 8 | pick-ui-library | agent skill | any harness | `npx skills@latest add emilkowalski/skills` | MIT |
| 9 | Beautiful UI | AI-interface patterns | copy-paste (verify) | copy-paste | MIT (verify) |
| 10 | RareUI | effects | React | own CLI / shadcn registry | unstated |
| 11 | Magic UI | effects | React + Tailwind + Motion | `npx shadcn@latest add @magicui/<c>` | MIT free / paid Pro |
| 12 | Aceternity UI | effects + blocks | React/Next + Tailwind + Motion | shadcn CLI / copy | own license, paid tier |
| 13 | 21st.dev | community registry | React + Tailwind + shadcn | `npx shadcn@latest add <url>` | per component |
