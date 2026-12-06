# Schema Markup (JSON-LD)

Reference for the "Structured Data" signals. Prefer JSON-LD in `<head>` or
`<body>`; Google recommends it. Markup must describe content that is visible on
the page; never mark up hidden or false data.

## Types by page

| Page | Types | Key properties |
| --- | --- | --- |
| Whole site (home) | `Organization` or `LocalBusiness`, `WebSite` | name, url, logo, `sameAs`, contactPoint; `WebSite` with `name` and optional `potentialAction` (SearchAction) |
| About / team | `Organization`, `Person` | founder, employee, jobTitle, `sameAs` |
| Article / blog | `Article` or `BlogPosting`, `Person` author | headline, datePublished, dateModified, author (with url), image, publisher |
| Product | `Product`, `Offer`, `AggregateRating`, `Review` | name, image, brand, sku, offers.price, priceCurrency, availability |
| Local business | `LocalBusiness` (specific subtype) | address, geo, telephone, openingHoursSpecification, areaServed |
| Service | `Service` | provider, areaServed, serviceType |
| FAQ | `FAQPage` | mainEntity: Question with acceptedAnswer |
| How-to | `HowTo` | step list (optional; no Google rich result) |
| Navigation | `BreadcrumbList` | itemListElement with position, name, item |
| Video | `VideoObject` | name, description, thumbnailUrl, uploadDate, duration |
| Event | `Event` | name, startDate, location, offers |
| Course | `Course` | name, description, provider |
| Job | `JobPosting` | title, datePosted, hiringOrganization, jobLocation |

Entity linking: give important nodes an `@id` (for example `https://example.com/#organization`)
and reference them from other nodes (`publisher: {"@id": ...}`) to build one
connected graph with `@graph`.

## Minimal examples

```json
{
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "Organization",
      "@id": "https://example.com/#organization",
      "name": "Example Co",
      "url": "https://example.com/",
      "logo": "https://example.com/logo.png",
      "sameAs": ["https://www.linkedin.com/company/example"]
    },
    {
      "@type": "Article",
      "headline": "How long does X take?",
      "datePublished": "2026-01-10",
      "dateModified": "2026-03-02",
      "author": {"@type": "Person", "name": "Jane Doe", "url": "https://example.com/team/jane"},
      "publisher": {"@id": "https://example.com/#organization"}
    }
  ]
}
```

## Rich result reality check (verify against current Google documentation)

- FAQ rich results: limited to well-known government and health sites.
- HowTo rich results: no longer shown.
- Review snippets: need genuine, visible reviews; self-serving reviews of the
  organization on its own site are not eligible for some types.
- Product, Article, BreadcrumbList, Organization, LocalBusiness, VideoObject,
  JobPosting, Event, Course info: still supported.
- Even where no rich result exists, valid markup helps machines understand
  entities, and non-Google engines use it.

## Audit checks

1. Presence: which types are on which pages (detect `application/ld+json`,
   `itemscope` microdata, RDFa).
2. Validity: parses as JSON, correct `@context`, required and recommended
   properties filled, correct types (dates ISO 8601, absolute URLs, numbers as
   numbers).
3. Match with visible content: price, rating, author, dates agree with the page.
4. No duplicates from several plugins emitting conflicting graphs.
5. Consistent entity: same name, logo, `sameAs` everywhere.
6. Coverage gaps: articles without author/dates, products without offers,
   missing BreadcrumbList on deep pages, local business without address.

## Validation tools (name them; you cannot run them via HTML fetch)

- Google Rich Results Test (eligibility for rich results).
- Schema Markup Validator at validator.schema.org (generic validity).
- Search Console Enhancements reports (live errors and coverage).

## Common errors

Trailing commas or smart quotes breaking JSON; relative URLs; wrong `@type`
casing; missing `dateModified`; price with currency symbol inside the number;
marking up content not on the page; multiple `Organization` nodes with
different names.
