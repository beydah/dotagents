# GEO Checklist (Generative Engine Optimization)

GEO means being retrievable, understandable and citable by AI answer systems
(Google AI Overviews and AI Mode, ChatGPT search, Perplexity, Gemini, Copilot).
There is no guaranteed ranking lever; these are evidence-based readiness
signals. Do not promise citations.

## 1. Access for AI crawlers

- `robots.txt` policy is deliberate per bot. Distinguish search/retrieval bots
  from training bots: for example OAI-SearchBot and ChatGPT-User (OpenAI),
  PerplexityBot and Perplexity-User, Claude-SearchBot and Claude-User
  (Anthropic), Googlebot and the Google-Extended control token, Bingbot,
  Applebot. Blocking a retrieval bot removes the site from that engine's
  citations. Verify current bot names in each vendor's documentation.
- Key content is in the initial HTML response; many AI crawlers do not execute
  JavaScript.
- No blanket WAF or bot-challenge that blocks legitimate crawlers; pages return
  200 without login or interstitial.
- Fast, stable responses; no heavy pop-ups hiding main content.

## 2. `llms.txt` (optional, low confidence)

A Markdown file at `/llms.txt` proposing a curated map of important pages for
LLMs (H1 site name, short blockquote summary, sections of links with one-line
descriptions; optional `/llms-full.txt`). Adoption is a proposal; major search
engines have not confirmed using it for ranking or citation. Treat as a
low-cost extra, never a priority fix, and say so in the report.

## 3. Entity clarity

- Organization (and Person for authors) named consistently across pages.
- `Organization` schema: name, url, logo, `sameAs` to official profiles
  (LinkedIn, Wikipedia/Wikidata when they exist, social).
- About page explains who runs the site, history, location, credentials.
- Consistent NAP (name, address, phone) wherever shown.
- Brand mentions on third-party sites (reviews, press, directories) corroborate
  the entity; note it as an off-site item to check.

## 4. E-E-A-T evidence

| Signal | Check |
| --- | --- |
| Experience | First-hand detail: photos, case data, "we tested" |
| Expertise | Named authors with credentials and bio pages |
| Authoritativeness | Citations by others, awards, certifications, press |
| Trust | Contact details, policies, HTTPS, transparent ownership, corrections policy |

## 5. Citable content patterns

- Direct claim or answer in the first one to two sentences of a section.
- Specific facts: numbers, dates, named sources, definitions, comparisons;
  statistics with a cited origin.
- Self-contained passages: each section makes sense lifted out of context
  (engines retrieve passages, not pages).
- Descriptive headings that mirror real questions.
- Tables and lists for comparisons and steps.
- Original data, quotes from named experts, unique frameworks: what a generic
  summary cannot replicate.
- Outbound citations to authoritative sources.
- Visible "last updated" date and genuine updates.
- Consistency: one fact stated one way across the site.

## 6. Technical GEO

- Structured data matches visible content (see `schema-markup.md`).
- Clean canonical URLs so citations point to the right address.
- Sitemap with accurate lastmod; IndexNow or similar for fast Bing-family
  discovery where relevant.
- Multimedia with transcripts or captions; images with alt text.
- Main content not behind tabs that require interaction to load.

## 7. Measurement (name tools, do not guess)

- Referral traffic from AI engines in analytics (referrer domains of the engines).
- Manual prompt tests: ask the engines target questions and record whether the
  site is cited; repeat monthly.
- Third-party AI-visibility trackers where available.
- Search Console for AI feature impressions (reported within Web search totals).

## Scoring hints

1-3: AI bots blocked or content only in JavaScript, no entity signals. 4-5:
reachable but vague, no authors, no facts. 6-7: clear entity, some citable
facts. 8-9: strong E-E-A-T, passage-level clarity, structured data. 10: model
source engines would quote.
