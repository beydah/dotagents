---
name: site-health-check
description: Recurring SEO, GEO and AEO check of a site, combining the search-audit skill with page-head tools.
trigger: The user asks to "audit my site", "check my SEO", or schedules a weekly site check.
---

# site-health-check

## Purpose
Find technical and content issues that hurt visibility in classic search, AI search and
answer engines, and turn them into a prioritized fix list.

## Trigger
Domain or URL given with a request about search performance; or a weekly routine.

## Inputs
- Site URL and a list of key pages (default: home plus the main sections).
- Previous report from `skills/search-audit/outputs/`, if any, for comparison.

## Steps
1. Read `LOCAL.md` for the site list and priority pages.
2. Run the page-head tools from `tools/` on each key page (run `python .agents/tools/<name>.py --help`
   to list options): title, meta description, canonical, robots, Open Graph, structured data,
   hreflang. Collect the JSON output.
3. Invoke skill `search-audit` for each site: crawlability, on-page SEO, schema, GEO signals
   (citable facts, entity clarity) and AEO signals (direct answers, FAQ).
4. Merge tool findings and audit findings; deduplicate; assign severity (blocker, major, minor).
5. Compare with the previous report: new issues, fixed issues, regressions.
6. Write the report to `skills/search-audit/outputs/<date>_<site>.md` and keep the page-head
   JSON beside it.
7. Summarize the top five fixes in chat with the owning role (frontend, content, SEO).

## Outputs
- Report markdown and raw JSON in the output folder.
- Top-five fix list.

## Done criteria
- Every key page was checked and has a status.
- Each issue has a severity and a suggested fix.
- The comparison with the previous run is included, or marked "first run".
- The audit was read-only; no site was modified.
