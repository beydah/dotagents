---
name: browser-qa
description: Runs structured end-to-end browser QA across responsive viewports (375px, 768px, 1440px) with deterministic gates for console errors, failed network requests, keyboard/accessibility focus traces and Core Web Vitals budgets. Use for "browser-qa", "qa this app in browser", "test the UI end to end", "check console and network errors", "verify responsive layout", "smoke test user flows". Not for crawling 25+ pages across many marketing sites (site-check-up), redesigning component aesthetics (ui-optimization) or SEO/GEO/AEO ranking audits (search-audit). A project LOCAL.md overrides this file.
---

# browser-qa

Repeatable browser quality verification for live web apps, dashboards and interactive user flows. Every pass claim requires zero uncaught console errors, zero unexpected 4xx/5xx network failures, clean viewport geometry and verified keyboard reachability.

## Workflow

1. Define critical user journeys and target viewports using `templates/qa-run-plan.toon`; validate the viewport coverage with `scripts/viewport_matrix.py --plan <path> --json`.
2. Execute the user journey across desktop (`1440x900`), tablet (`768x1024`) and mobile (`375x812`), exporting console, network, accessibility and performance traces into `outputs/`.
3. Gate console cleanliness with `scripts/console_gate.py --log <path> --json` (fails on uncaught page errors or `console.error`).
4. Gate API and asset reliability with `scripts/network_gate.py --log <path> --json` (fails on unexpected 4xx/5xx or aborted critical assets).
5. Verify focus order, accessible names and Core Web Vitals budgets using `scripts/a11y_trace_check.py --trace <path> --json` and `scripts/cwv_budget_check.py --metrics <path> --json`.

## File map

- `references/viewport-matrix.toon` — mandatory responsive breakpoints and overflow/clip checks
- `references/console-and-network.toon` — console severity thresholds, network failure rules and allowlist hygiene
- `references/a11y-smoke.toon` — keyboard tab trap checks, focus visibility, ARIA names and landmark rules
- `references/cwv-budgets.toon` — LCP, INP, CLS and TTFB budgets for pass/warn/fail grading
- `references/visual-regression.toon` — deterministic screenshot discipline (fixed viewport, settled fonts, masked clocks)
- `templates/qa-run-plan.toon` — user flows, routes, viewports and expected assertions
- `templates/viewport-report.toon` — per-breakpoint overflow and element visibility log
- `templates/console-log.toon` — structured console and uncaught error export format
- `templates/a11y-findings.toon` — keyboard and ARIA smoke finding template
- `templates/cwv-summary.toon` — Core Web Vitals metric capture template
- `scripts/viewport_matrix.py` — check that a QA plan covers required mobile, tablet and desktop viewports
- `scripts/console_gate.py` — fail on uncaught errors, console errors or hydration warnings in exported logs
- `scripts/network_gate.py` — fail on unexpected HTTP 4xx/5xx responses or failed critical requests
- `scripts/a11y_trace_check.py` — verify keyboard focus reachability, zero tab traps and named controls
- `scripts/cwv_budget_check.py` — evaluate LCP, INP, CLS and TTFB against Core Web Vitals thresholds

## Guardrails

- Never run destructive mutations against production accounts; test against local dev, staging or disposable fixtures.
- Wait for fonts, images and network idle before capturing screenshots or measuring CLS.
- Allowlisted expected errors (such as intentional 401 checks on unauthenticated routes) must name the exact URL and status code.
