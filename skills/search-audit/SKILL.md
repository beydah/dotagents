---
name: search-audit
description: >
  Audits a website for SEO, GEO (visibility in AI search such as ChatGPT Search, Perplexity,
  Gemini) and AEO (featured snippets, voice answers): crawls the site, scores each dimension
  1-10 with evidence, gives a short chat summary and a .toon report (DOCX, PDF, HTML or Markdown only on request). Use when the
  user gives a URL or domain and asks "audit my site", "check my SEO", "why isn't my site
  ranking", "optimize for AI search", or asks about meta tags, schema markup, llms.txt, AI
  crawler access or answer-engine readiness. Not for page errors, broken layouts, console
  errors or speed across many sites (use site-check-up), and not for writing or revising the
  content itself (use content-loop). A project LOCAL.md overrides this file.
version: 4
---

# Search Audit (SEO / GEO / AEO)

Fetch a site, analyse it as a search and AI-visibility analyst, give a brief verdict in chat
and deliver a polished downloadable report.

## Local override

Read `LOCAL.md` next to this file (or `.agents/skills/search-audit/LOCAL.md`) first; it wins on
conflict (site list, output folder, report language, brand colours). Keep repo facts out of this
canonical file. Use whatever web-fetch tool the environment offers; if you delegate page fetching
to a sub-agent, pick the cheapest capable model.

## Inputs

- A URL or domain (required).
- Scope: ask "Quick Audit (top issues and scores, 1-2 min) or Full Audit (all dimensions,
  5-10 min)?" before fetching anything, unless the message already states the choice.
  Quick = homepage + up to 6 high-signal pages; Full = every meaningful page.

## Workflow

1. Confirm scope (above), then wait for the answer.
2. Crawl: homepage, `robots.txt`, `sitemap.xml`, then key pages in parallel. Crawl order,
   skip list and what to do when pages fail: `references/seo-checklist.toon` (section `crawl-procedure`).
3. Analyse every signal as Good / Needs Attention / Missing from pages actually fetched, using
   the checklists:
   - SEO: `references/seo-checklist.toon`
   - GEO: `references/geo-checklist.toon`
   - AEO: `references/aeo-checklist.toon`
   - Structured data: `references/schema-markup.toon`
4. Score each dimension 1-10 (1-3 critical, 4-5 below average, 6-7 decent, 8-9 strong, 10
   exemplary) and build the priority matrix: `references/scoring-and-report.toon`.
5. Post the short chat summary (format below), then generate the report without asking.
6. Offer next steps: go deeper on one area, audit more pages, compare with a competitor, or
   re-run after fixes.

## Output contract

Chat summary, kept brief; the detail belongs in the document:

```
## [Site] - [Quick/Full] SEO/GEO/AEO Audit
Pages reviewed: [count + list]   Audit date: [date]
| Dimension | Score | Status |   (SEO / GEO / AEO, X/10, Needs Work / On Track / Strong)
Top 3 priorities: one specific sentence each.
Biggest strength: one sentence.
```

Files, written to the session output directory if one is given, else this skill's `outputs/`.
**Default format is `.toon` for every output** (audits, panel/webmaster checks, analyses, notes),
unless the user asks for another format. DOCX, PDF, HTML and Markdown are produced only on request.

- `search-audit-<domain>-<YYYY-MM-DD>.findings.toon` - machine-readable findings and scores
  (from `templates/findings.toon`, scored by `scripts/score_report.py --write`). Always written.
- `search-audit-<domain>-<YYYY-MM-DD>.toon` - run record from `templates/audit-report.toon`.
  Ad-hoc checks (GSC/Bing/Yandex panel reads, trend notes) are also `.toon`:
  `<topic>-<YYYY-MM-DD>.toon`.
- On request only: `search-audit-<domain>-<YYYY-MM-DD>.docx` plus the same-named `.pdf` - the
  branded client report. Build steps: `references/scoring-and-report.toon` (section
  `docx-pdf-build`). If PDF conversion is unavailable, deliver the DOCX and say so.
- On request only: HTML or Markdown; if published as an artifact, save its full HTML next to
  the other outputs in the same step.

## Principles

- Audit the whole site. Flag something as missing only after checking the crawl; if a Team page
  exists at `/team`, evaluate it instead of recommending one.
- Be specific: name the page, quote the title, cite what you saw. No boilerplate advice.
- Be honest about limits. Core Web Vitals, backlinks, JS rendering and mobile rendering need
  other tools; report them as "not assessed, tool needed" and name the tool (e.g.
  pagespeed.web.dev), never guess.
- Calibrate tone: say so when a site is in good shape; convey urgency without alarm.
- Explain GEO and AEO in a sentence or two if the reader seems unfamiliar.
- The report should read like a paid agency deliverable, not a printout of the chat.

## References

All `.toon`; each has a `sections` index and an `items` table. Load only what the step needs.

| File | Load when |
|---|---|
| `references/seo-checklist.toon` | crawling (section `crawl-procedure`) and SEO analysis |
| `references/geo-checklist.toon` | GEO analysis, AI crawler access, llms.txt |
| `references/aeo-checklist.toon` | AEO analysis: questions, answers, FAQ, voice |
| `references/schema-markup.toon` | any structured-data finding |
| `references/scoring-and-report.toon` | scoring, priority matrix, chat recap, DOCX/PDF build |

## Templates

Copy and fill; never edit in place. All `.toon`.

| File | Use when |
|---|---|
| `templates/findings.toon` | always: one row per finding, input for `score_report.py` |
| `templates/audit-report.toon` | always: the run record (scope, pages, scores, priorities, report files) |
| `templates/schema-snippets.toon` | recommending JSON-LD: copy a `jsonld` field, replace example values with verified facts |
| `templates/robots-ai-bots.toon` | recommending a robots.txt AI-crawler policy: its `body` is the proposed file |
| `templates/llms-txt.toon` | the client wants an llms.txt (low priority): its `body` is the proposed file |

## Scripts

Stdlib Python, `--json` with `status` ok/warn/fail, `--selftest`, read-only unless `--write`.
Tests: `python -m pytest skills/search-audit/tests -q` (from the kit root).

| Script | Use |
|---|---|
| `scripts/fetch_head.py --source URL-or-file [--baseline before.json] [--links]` | title, meta, canonical, hreflang, Open Graph, H1; what drifted since an earlier run; `--links` finds redirected, broken and refused links of the page |
| `scripts/robots_check.py --source URL-or-file` | robots.txt groups, sitemaps, AI bot allow/block |
| `scripts/sitemap_check.py --source URL-or-file [--probe N] [--thin N]` | sitemap validity, duplicates, lastmod; sections full of empty or thin pages |
| `scripts/jsonld_extract.py --source URL-or-file [--visible]` | extract and sanity-check JSON-LD; `--visible` compares it with the page: second FAQPage, FAQ text or update date a reader does not see |
| `scripts/score_report.py --findings F.toon [--base old.toon] [--write]` | scores from a findings file (`.toon`, `.json` accepted); regression against an earlier audit; `--queries before.csv after.csv` lists pages that lost clicks and queries shared by several pages |

TOON support comes from the sibling `welcome` skill (`welcome/scripts/_toon.py`); keep it synced.
