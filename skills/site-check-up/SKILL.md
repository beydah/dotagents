---
name: site-check-up
description: >
  Multi-site health check: crawls N sites x M major pages (default 25 per site, chosen from each
  sitemap) and measures page errors (4xx/5xx, soft 404, empty or unstyled pages, missing assets),
  design problems (horizontal overflow, broken images, visual issues found by cheap reviewer
  sub-agents from screenshots), console/JS errors, performance (TTFB, LCP, CLS, page weight) and
  spelling candidates; produces a per-site HTML report with evidence screenshots and action items.
  Use for "/site-check-up", "check the sites", "site check up", "health check our websites",
  "crawl these sites for errors", "are our sites broken". Not an SEO/GEO/AEO ranking audit of one
  site (use search-audit), not server or container incidents (use ops-triage), not a design
  critique of one interface (use ui-optimization). A project LOCAL.md (site list, dictionaries,
  report title, publish target) overrides this file.
---

# site-check-up

Python measures, cheap sub-agents judge screenshots, the calling model orchestrates and verifies.
Screenshots never enter the orchestrator's context; reviewers return TOON files, not prose.

## Before the first request

- Read `LOCAL.md` (sites, pages per site, dictionaries, report title, publish target); it wins on
  conflict.
- Read `references/safety-and-severity.toon`. Its stop rules apply to every run, because the
  crawl hits production servers.
- Reviewers and verifiers are sub-agents if the environment offers them (cheapest capable
  model); otherwise do those waves yourself, one site at a time.

Paths: `RUN = .agents/skills/site-check-up/outputs/<YYMMDD>/` (one folder per run),
`S = .agents/skills/site-check-up/scripts`.

## Workflow

1. Config: copy `templates/config.toon` to `outputs/config.toon` on first use and ask the
   intake round in `references/crawl-and-selection.toon` (`intake`).
2. Select pages into `RUN/selection.toon` (shape `templates/selection.toon`) and get approval:
   `references/crawl-and-selection.toon` (`selection`).
3. Measure serially with `http_probe.py`, `browser_audit.py` (optional, Playwright) and
   `spell_check.py`; commands and status handling: `references/crawl-and-selection.toon`
   (`measure`, `statuses`). `status: blocked` stops the whole run.
4. Visual review wave: at most 5 parallel reviewers, one per `review_groups` entry, briefed
   with `templates/reviewer-prompt.toon` and checks V1-V5 of
   `references/review-checklists.toon`; each writes `RUN/review-<n>.toon` per
   `templates/review-schema.toon`.
5. Browser verification wave (optional, sequential): checks B1-B5 of
   `references/review-checklists.toon`. No forms, logins or payments.
6. Merge, report, deliver: `findings_merge.py` -> `RUN/findings.toon`, `report_html.py` ->
   `RUN/report.html`; spot-check 3 findings against their screenshots. Details and the chat
   summary: `references/report-format.toon`.
7. Retest after fixes: `references/retest.toon`, recorded with `templates/retest-report.toon`.

## Outputs

Records are TOON (`config`, `selection`, `spell`, `review-*`, `findings`, `retest`); the
crawlers' page streams stay JSON Lines (`probe.jsonl`, `browser.jsonl`) so runs can resume.
The deliverable report stays HTML because it embeds evidence screenshots and is opened or
published for people; save it locally even when publishing.

## Files

| Path | Use |
|---|---|
| `references/safety-and-severity.toon` | stop rules, severity scale, budgets, evidence rules (every run) |
| `references/crawl-and-selection.toon` | config fields, intake, page selection, measure commands, statuses |
| `references/review-checklists.toon` | reviewer and verifier checks, example records |
| `references/report-format.toon` | findings fields, report build, chat summary |
| `references/retest.toon` | retest procedure and example |
| `templates/config.toon` | run config (step 1) |
| `templates/selection.toon` | approved page list (step 2) |
| `templates/reviewer-prompt.toon` | brief for each visual reviewer (step 4) |
| `templates/review-schema.toon` | shape of each reviewer's output (step 4) |
| `templates/retest-report.toon` | retest record (step 7) |
| `scripts/http_probe.py` | stdlib crawl: status, soft 404, empty page, slow HTML, missing home assets, page text |
| `scripts/browser_audit.py` | Playwright: console/JS errors, overflow, broken images, LCP/CLS/TTFB, screenshots, contact sheets |
| `scripts/spell_check.py` | mojibake, repeated words, placeholders, unknown words vs. word lists |
| `scripts/findings_merge.py` | group issues per site, add actions/owners/evidence -> `findings.toon` |
| `scripts/report_html.py` | self-contained HTML report from `findings.toon` (or `.json`) |

Every script supports `--json` (with `status`) and an offline `--selftest`; selection,
review, spelling and findings files may be `.toon` or `.json` (by extension). TOON support
comes from the sibling `welcome` skill (`welcome/scripts/_toon.py`). Tests:
`python -m pytest skills/site-check-up/tests -q` from the kit root.
