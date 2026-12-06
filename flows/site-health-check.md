---
name: site-health-check
description: Recurring SEO, GEO and AEO check of a site, combining the search-audit skill with page-head tooling into a prioritized, comparable fix list.
skills: [search-audit, content-loop]
tools: [site_page_select.py, page_head_check.py]
roles: [04_seo-specialist, 03_frontend-engineer, 02_content-editor]
est_time: "20-45 min per site"
---

# site-health-check

Commands run from the kit root. The whole flow is read-only toward the audited site.

## Purpose
Find technical and content issues that hurt visibility in classic search, AI search and
answer engines, and turn them into a prioritized fix list with an owner per issue.

## When to use / not use
Use:
- A domain or URL with a request about search performance ("audit my site", "check my SEO"),
  or a weekly/monthly routine.

Do not use:
- To fix issues: this flow only reports; fixes go to `content-creation` or
  `ui-polish-pass`.
- For sites you are not allowed to fetch; respect robots rules and use `--delay`.

## Inputs
- Site URL and a list of key pages, or a sitemap to sample from.
- Previous report in `skills/search-audit/outputs/`, for comparison.
- `LOCAL.md` with site list, priority pages and thresholds.

## Flow
```mermaid
flowchart TD
  A[Site URL] --> B["site_page_select: pick pages"]
  B --> C["robots_check + sitemap_check"]
  C --> D["page_head_check on pages"]
  D --> E["fetch_head + jsonld_extract per page"]
  E --> F[search-audit: SEO, GEO, AEO analysis]
  F --> G["findings.json + score_report"]
  G --> H{Previous report?}
  H -- yes --> I[Diff: new, fixed, regressed]
  H -- no --> J[Mark first run]
  I --> K[Top 5 fixes with owner]
  J --> K
```

## Steps
1. Read `LOCAL.md` for the site list and priority pages.
2. Select representative pages:
   `python tools/site_page_select.py <sitemap-url-or-file> --limit 25 --exclude "<regex>" --json`
   (or `--urls-file pages.txt`).
3. Crawl-level checks per site:
   - `python skills/search-audit/scripts/robots_check.py --source <https://site/robots.txt> --json`
     (includes AI crawler rules)
   - `python skills/search-audit/scripts/sitemap_check.py --source <https://site/sitemap.xml> --probe 10 --json`
4. Page-level checks, one JSON per page set:
   - `python tools/page_head_check.py <url> [<url> ...] --delay 1 --json`
   - `python skills/search-audit/scripts/fetch_head.py --source <url> --json`
   - `python skills/search-audit/scripts/jsonld_extract.py --source <url> --json`
5. Invoke skill `search-audit` for the analysis of SEO, GEO (citable facts, entity clarity)
   and AEO (direct answers, FAQ). Record issues in `findings.json`
   (`skills/search-audit/templates/findings.json`), each with severity blocker, major or minor.
6. Score: `python skills/search-audit/scripts/score_report.py --findings <findings.json> --write --json`.
7. Compare with the previous report: new issues, fixed issues, regressions. If none exists,
   write "first run".
8. Write the report to `skills/search-audit/outputs/<domain>-<YYYY-MM-DD>.md` (and `.html` if
   it is published as an artifact), with the raw JSON beside it.
9. Summarize the top five fixes in chat with the owning role: frontend (markup, schema),
   content (copy, FAQ), SEO (strategy, redirects).

## Failure handling
- Fetch errors, timeouts or 403/429: raise `--delay`, lower the page count, never hammer;
  mark the page "unreachable" in the report instead of skipping silently.
- Site blocks bots in `robots_check.py` output: audit only allowed paths and report the block
  as a finding.
- `sitemap_check.py` fails: fall back to `--urls-file` from `LOCAL.md`.
- JSON-LD invalid: report the exact error, do not "repair" in the report.
- Scores differ wildly from the last run with no changes: suspect the page sample; re-run
  with the same pages as last time before drawing conclusions.
- Rate of false positives high: mark them as "needs human check" with evidence.

## Outputs
- `skills/search-audit/outputs/<domain>-<YYYY-MM-DD>.md` plus raw JSON and `findings.json`.
- Top-five fix list in chat with owners.

## Done criteria
- [ ] Every selected page was checked and has a status (ok, issue, unreachable).
- [ ] Each issue has a severity, evidence and a suggested fix.
- [ ] Comparison with the previous run included, or marked "first run".
- [ ] The audit was read-only; nothing on the site was modified.

## Related flows
- `content-creation` - fixing content findings.
- `ui-polish-pass` - fixing markup, performance and accessibility findings.
- `release-artifact` - publishing the report as a page.
