---
name: content-creation
description: Bring new or revised CMS content to publish-ready quality through the writer-judge loop, then hand off to human review.
trigger: The user says "write this content", "revise according to the notes", or gives content ids to run through content-loop.
---

# content-creation

## Purpose
Produce (or revise) pages, posts or records that score at least 80 on SEO, GEO, AEO, hook
and trust, and that follow the content quality rules.

## Trigger
New content brief, or revision notes from a reviewer for existing items.

## Inputs
- Item ids or a brief (topic, audience, primary keyword, sources).
- For revisions: the reviewer's notes, verbatim.
- Read access to the CMS or the local content source; write access only when approved.
- `LOCAL.md` with brand voice and URL patterns.

## Steps
1. Read `LOCAL.md` and the content quality rules in skill `content-loop`.
2. Collect sources. Every claim must trace to a source given in the brief; no invented facts.
3. Invoke skill `content-loop`. The writer drafts (or revises, applying each reviewer note
   as a checklist item); the judge scores SEO, GEO, AEO, hook and trust.
4. Loop until every dimension is at least 80, or stop after the loop limit and list blockers.
5. Check the rule list: keyword model, heading structure, FAQ block, internal links, no
   leaked drafts or placeholder text, schema present.
6. Save the final text and the score table under `skills/content-loop/outputs/<date>_<slug>/`.
7. Present the result for human review. Do not publish.
8. After the reviewer approves, publish through the CMS only on explicit permission, then
   re-fetch the live page and confirm it matches.

## Outputs
- Final content file and `scores` table in the output folder.
- A revision log mapping each reviewer note to the change made.

## Done criteria
- All five dimensions at least 80.
- Every revision note is marked applied or declined with a reason.
- Nothing was written to the live system without approval.
