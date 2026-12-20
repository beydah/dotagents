---
name: web-research
description: Runs structured, primary-source-first web and multi-platform research with source tier scoring, freshness decay checks, claim-to-citation verification and compact decision briefs. Use for "web-research", "research this topic", "compare tools", "deep research", "verify with primary sources", "market scan", "find latest benchmarks". Not for auditing your own site's SEO/GEO/AEO (search-audit), checking site uptime/errors (site-check-up) or exploring local codebases (codebase-rea). A project LOCAL.md overrides this file.
---

# web-research

Disciplined, source-tiered online research that separates verified primary evidence from rumor and keeps final briefs compact and actionable.

## Workflow

1. Frame the research question, time horizon and decision criteria using `templates/research-plan.toon`.
2. Collect sources across primary docs, specs, changelogs and community benchmarks into `templates/source-ledger.toon`; score source quality with `scripts/source_ledger.py --ledger <path> --json`.
3. Enforce recency limits for fast-moving domains with `scripts/freshness_check.py --ledger <path> --max-age-days <N> --json`.
4. Map every material claim in `templates/claim-matrix.toon` to at least one independent source and check coverage with `scripts/claim_matrix.py --matrix <path> --json`.
5. Validate every markdown/TOON citation link format and deduplication with `scripts/citation_verify.py --doc <path> --json` and enforce executive brief compactness with `scripts/brief_compact.py --doc <path> --json`.

## File map

- `references/source-tiers.toon` — Tier 1 to Tier 4 authority scale and weighting rules
- `references/search-strategy.toon` — query expansion, disconfirming searches and multi-angle triangulation
- `references/verification-rules.toon` — corroboration minimums, contradiction resolution and quote discipline
- `references/freshness-policy.toon` — max age thresholds by topic volatility (AI/security vs stable standards)
- `references/brief-format.toon` — decision-first executive brief structure and word-budget caps
- `templates/research-plan.toon` — scoped question, sub-queries and stopping criteria
- `templates/source-ledger.toon` — normalized source URL, tier, date and key takeaway table
- `templates/claim-matrix.toon` — claim-to-source verification matrix with confidence ratings
- `templates/comparison-table.toon` — structured side-by-side option comparison table
- `templates/research-brief.toon` — final decision-ready brief with cited evidence
- `scripts/source_ledger.py` — score source authority distribution and flag Tier 3/4-only reliance
- `scripts/freshness_check.py` — flag stale sources exceeding topic max-age thresholds
- `scripts/citation_verify.py` — verify every cited source ID resolves and URLs are clean HTTPS links
- `scripts/claim_matrix.py` — fail when high-impact claims lack verified citations or hide contradictions
- `scripts/brief_compact.py` — enforce brief length ceiling and presence of recommendation + caveats

## Guardrails

- Always prefer primary documentation, RFCs, official changelogs and reproducible benchmarks over SEO listicles.
- Run at least one disconfirming query ("<tool> limitations", "<tool> issues", "<claim> criticism") before recommending an option.
- Never fabricate URLs, benchmarks or dates; mark missing evidence `not confirmed` explicitly.
