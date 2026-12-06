# Artifact verification: {{artifact_name}}

Build: {{build_id}}  |  Date: {{YYYY-MM-DD}}  |  Verifier: {{role}}

## Structure

- [ ] Output is one self-contained HTML file (no external CSS/JS/fonts required to view)
- [ ] html_size_budget.py status is ok (size within budget, zero external requests)
- [ ] link_check.py status is ok (anchors resolve, no broken local references)
- [ ] No placeholder text left (`{{`, TODO, lorem)

## Facts (check at least three against the source)

| # | Fact on page | Source of truth | Source value | Match |
|---|---|---|---|---|
| 1 | {{fact}} | {{db table / file / git log}} | {{value}} | {{yes/no}} |
| 2 | | | | |
| 3 | | | | |

- [ ] data_snapshot.py counts equal the numbers on the page

## Rendering

- [ ] Desktop width: no overflow, no console errors
- [ ] Mobile width (about 390 px): readable, tables scroll or wrap
- [ ] Headings in order, color contrast acceptable, interactive controls reachable by keyboard

## Safety

- [ ] No secrets, tokens, connection strings or personal data in the HTML
- [ ] artifact_diff.py against the previous build shows only expected changes

## Release

- [ ] Local copy saved in outputs
- [ ] Published as a new version of the existing artifact (if publishing was approved)
