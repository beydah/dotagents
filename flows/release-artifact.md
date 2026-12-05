---
name: release-artifact
description: Rebuild, verify and republish a single-file HTML artifact (dashboard, weekly report, slide page) from repository data.
trigger: The user says "rebuild the artifact", "regenerate the dashboard", or "republish the report page".
---

# release-artifact

## Purpose
Keep generated HTML pages reproducible: built by a script from real data, never hand-edited.

## Trigger
Data changed and a published page must be refreshed, or a new report page is needed.

## Inputs
- Build command and output path from `LOCAL.md`.
- Source data: database schema and row counts, file inventories, git history.
- Publishing target (artifact host), if any, and permission to publish.

## Steps
1. Read `LOCAL.md` for the build command. If missing, ask once and record it.
2. Invoke skill `artifact-build`. Run the build script; never edit the generated HTML by hand.
3. Verify: open the file locally; check numbers against the source (row counts, dates);
   check there are no secrets, tokens or private URLs in the HTML; check it works from
   `file://` as a single file.
4. Save the full HTML locally in the output folder in the same step as any publish.
5. With explicit permission, publish or republish; record version and link in `state/`.
6. Commit the build inputs and the saved HTML by file name.

## Outputs
- `skills/artifact-build/outputs/<name>.html` and a `state/` record of the last publish.

## Done criteria
- Page numbers match the source of truth.
- The HTML is self-contained and secret-free.
- Local copy and published version are identical.
- Publishing happened only after permission.
