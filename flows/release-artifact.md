---
name: release-artifact
description: Rebuild, verify and republish a single-file HTML artifact (dashboard, weekly report, slide page) from repository data through a build script, never by hand.
skills: [artifact-build, diagram-design]
tools: [privacy_guard_audit.py, page_head_check.py]
roles: [03_frontend-engineer, 09_data-analyst, 01_product-manager]
est_time: "15-30 min"
---

# release-artifact

Commands run from the kit root.

## Purpose
Keep generated HTML pages reproducible: built by a script from real data, verified against
the source of truth, and published only with permission.

## When to use / not use
Use:
- Data changed and a published page must be refreshed, a new report page is needed, or the
  user says "rebuild the artifact", "regenerate the dashboard", "republish the report".

Do not use:
- To hand-edit generated HTML: change the source or build script and rebuild.
- For diagrams drawn from scratch: use `architecture-diagram`.
- For content pages in a CMS: use `content-creation`.

## Inputs
- Build command and output path from `LOCAL.md`; otherwise `templates/build-config.json`
  of skill `artifact-build`.
- Source data: database (SQLite), CSV or JSON files, file inventory, git history.
- Publishing target and permission to publish (separate from permission to build).

## Flow
```mermaid
flowchart TD
  A[Data changed] --> B[Read LOCAL.md build command]
  B --> C["data_snapshot: counts"]
  C --> D["Build: build_artifact --write"]
  D --> E["html_size_budget + link_check"]
  E --> F{All pass?}
  F -- no --> G[Fix source or script] --> D
  F -- yes --> H["Compare numbers with snapshot"]
  H --> I{Match?}
  I -- no --> G
  I -- yes --> J["privacy audit + artifact_diff"]
  J --> K{Secrets or big regression?}
  K -- yes --> G
  K -- no --> L{Permission to publish?}
  L -- no --> M[Save local, stop]
  L -- yes --> N[Publish, record version in state/]
```

## Steps
1. Read `LOCAL.md` for the build command and output paths. If missing, ask once and record it.
2. Snapshot the source of truth before building:
   `python skills/artifact-build/scripts/data_snapshot.py --sqlite <db> --json`
   (also `--csv <file>`, `--json-file <file>`, `--table <name>`; `--write <path>` saves it).
3. Invoke skill `artifact-build` and run the repository's build script. To inline local
   assets into one self-contained file:
   `python skills/artifact-build/scripts/build_artifact.py --entry <src/index.html> --out skills/artifact-build/outputs/<name>.html --write`
4. Verify the file:
   - `python skills/artifact-build/scripts/html_size_budget.py --file <html> --max-bytes <n> --max-external 0 --json`
   - `python skills/artifact-build/scripts/link_check.py --file <html> --json`
     (`--probe-external` only when network use is allowed)
   - Compare displayed counts and dates with the step 2 snapshot.
   - `python tools/privacy_guard_audit.py --root <output-folder> --json` for tokens and
     private paths; open the file from `file://` to confirm it works as a single file.
5. Compare with the previous build:
   `python skills/artifact-build/scripts/artifact_diff.py --old <previous.html> --new <new.html> --max-size-change <percent> --json`.
   Explain any large change.
6. Save the full HTML locally in the same step as any publish.
7. Decision: publish only with explicit permission. Record version and link in
   `skills/artifact-build/state/`.
8. Commit build inputs and the saved HTML by file name.

## Failure handling
- Build script errors: fix the script or data source; never patch the output HTML.
- Counts differ from the snapshot: the template or query is wrong; stop and fix before any
  publish.
- `html_size_budget.py` fails (too large or external requests): inline or drop assets, or
  split the page.
- `link_check.py` reports dead anchors or ids: fix in source, rebuild.
- Privacy audit finds a secret: remove it from the source, rebuild, and tell the user to
  rotate it if it was ever published.
- Publish fails or version conflict: re-read the live version, rebuild on top of it, retry
  once; otherwise keep the local copy and report.

## Outputs
- `skills/artifact-build/outputs/<name>.html` (full local copy).
- `skills/artifact-build/state/` record: version, link, date, source snapshot.
- Optional changelog entry from `templates/changelog-entry.md`.

## Done criteria
- [ ] Page numbers match the source snapshot.
- [ ] Size budget, link check and privacy audit pass; HTML is self-contained and secret-free.
- [ ] Local copy and published version are identical.
- [ ] Publishing happened only after permission.

## Related flows
- `architecture-diagram` - when the page is a diagram.
- `site-health-check` - its report can be republished with this flow.
- `daily-cycle` - weekly pages are often refreshed on a fixed day.
