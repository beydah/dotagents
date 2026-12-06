---
name: content-creation
description: Bring new or revised CMS content to publish-ready quality through the writer-judge loop (SEO, GEO, AEO, hook, trust), then hand off to human review.
skills: [content-loop, search-audit]
tools: [content_quality_check.py, page_head_check.py]
roles: [02_content-editor, 04_seo-specialist, 01_product-manager]
est_time: "30-60 min per item"
---

# content-creation

Commands run from the kit root.

## Purpose
Produce or revise pages, posts or records that score at least 80 on SEO, GEO, AEO, hook
(FISHING) and TRUST, follow the content quality rules, and reach a human reviewer in a
clean state.

## When to use / not use
Use:
- New content brief, reviewer revision notes for existing items, or "run these ids through
  content-loop".

Do not use:
- Pure site-level technical audits: use `site-health-check`.
- Writing without sources: if the brief has no sources for a claim, ask for them first.
- Publishing: this flow stops at human review; publishing needs explicit permission.

## Inputs
- Item ids or a brief (topic, audience, primary keyword, sources).
- For revisions: the reviewer's notes, verbatim.
- Read access to the CMS or local content source; write access only when approved.
- `LOCAL.md` with brand voice, URL patterns and thresholds.

## Flow
```mermaid
flowchart TD
  A[Brief or notes] --> B["brief_builder"]
  B --> C[Writer drafts or revises]
  C --> D["Static checks: leak, keyword, readability, quality"]
  D --> E[Judge scores 5 dimensions]
  E --> F{All >= 80?}
  F -- yes --> G["revision_diff regression check"]
  F -- no --> H{Loop limit reached?}
  H -- no --> C
  H -- yes --> I[List blockers, ask user]
  G --> J{Regression or leak?}
  J -- yes --> C
  J -- no --> K[Hand to human review]
  K --> L{Approved and permitted?}
  L -- yes --> M[Publish, re-fetch, compare]
```

## Steps
1. Read `LOCAL.md` and the quality rules in skill `content-loop`.
2. Build the brief:
   `python skills/content-loop/scripts/brief_builder.py --title "<title>" --keyword "<primary keyword>" --source "<url or file>" --write skills/content-loop/outputs/<YYYY-MM-DD>_<slug>/brief.md`
   (`--source` is repeatable). Every claim must trace to a listed source.
3. Invoke skill `content-loop`. The writer drafts, or revises by turning each reviewer note
   into a checklist item (`templates/revision-note.md`).
4. Run the static checks on the draft file:
   - `python skills/content-loop/scripts/leak_check.py --file <draft> --json`
   - `python skills/content-loop/scripts/keyword_density.py --file <draft> --keyword "<kw>" --min 0.3 --max 2.5 --json`
   - `python skills/content-loop/scripts/readability_score.py --file <draft> --json`
     (tune with `--max-sentence`, `--min-flesch`)
   - `python tools/content_quality_check.py <draft> --keyword "<kw>" --min-score 80 --json`
     (`--strict` to make warnings fail)
5. The judge scores SEO, GEO, AEO, FISHING and TRUST (`templates/judge-report.json`).
   Loop until every dimension is at least 80 or the loop limit from `LOCAL.md` is reached.
6. For revisions, check no regression:
   `python skills/content-loop/scripts/revision_diff.py --old <before> --new <after> --min-similarity <0-1> --json`
   (a very low similarity means the revision rewrote more than the notes asked).
7. If the item has a live URL, check its head signals:
   `python tools/page_head_check.py <url-or-html> --json`; for deep issues escalate to skill
   `search-audit`.
8. Save the final text, score table and a revision log under
   `skills/content-loop/outputs/<YYYY-MM-DD>_<slug>/`. Present for human review; do not publish.
9. After approval and with explicit permission, publish through the CMS, re-fetch the live
   page and confirm it matches the approved text.

## Failure handling
- `leak_check.py` finds a placeholder, draft marker or internal URL: remove it and re-run
  all checks; no item goes to review with a leak.
- A dimension stays below 80 after the loop limit: stop, show the score table and blockers
  (missing sources, thin topic, conflicting notes) and ask the user.
- Reviewer note conflicts with a quality rule or source: do not apply silently; mark it
  "declined with reason" and ask.
- `revision_diff.py` shows lost sections: restore them or justify the removal in the log.
- CMS write or re-fetch mismatch: roll back to the previous revision if the CMS supports it
  and report; never retry blindly.

## Outputs
- Final content file, score table and revision log in
  `skills/content-loop/outputs/<YYYY-MM-DD>_<slug>/`.
- Brief and check JSON beside them.

## Done criteria
- [ ] All five dimensions at least 80; static checks pass.
- [ ] Every revision note is marked applied or declined with a reason.
- [ ] Keyword model, heading structure, FAQ, internal links and schema checked.
- [ ] Nothing was written to the live system without approval; live page re-fetched if published.

## Related flows
- `site-health-check` - finds the pages that need content work.
- `plan-and-delegate` - for batches of many items.
- `release-artifact` - for report pages summarizing content results.
