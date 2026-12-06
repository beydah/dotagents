---
name: architecture-diagram
description: Create a branded architecture, process, sequence or data diagram from the repository's real structure, or redraw a drawio/Mermaid/Excalidraw source.
skills: [diagram-design]
tools: [privacy_guard_audit.py]
roles: [03_frontend-engineer, 06_backend-engineer, 10_technical-writer]
est_time: "20-40 min"
---

# architecture-diagram

Commands run from the kit root.

## Purpose
Produce an accurate diagram as standalone HTML/SVG/PNG that reflects the code and configs,
not memory.

## When to use / not use
Use:
- "Draw the architecture", "diagram this flow", or a `.drawio`, `.mmd` or `.excalidraw`
  source to restyle.

Do not use:
- A throwaway sketch inside a README: use a Mermaid block in the doc instead.
- Diagrams of things that are not yet decided: write the decision first, draw afterwards.

## Inputs
- Subject and audience (engineers, management, customers).
- Source of truth: code, configs, schema files, or an existing diagram file.
- Brand tokens from `LOCAL.md`, or a website to extract them from.

## Flow
```mermaid
flowchart TD
  A[Request] --> B{Existing source file?}
  B -- yes --> C["mermaid_extract / drawio_extract / excalidraw_extract"]
  B -- no --> D[Collect nodes and edges from repo]
  C --> E[Node and edge list]
  D --> E
  E --> F[Pick diagram type]
  F --> G["diagram-design: template_index, draw"]
  G --> H["self_check"]
  H --> I{Pass and traceable?}
  I -- no --> J[Fix labels, edges, contrast] --> G
  I -- yes --> K{User confirms detail level?}
  K -- no --> F
  K -- yes --> L[Export HTML, SVG, PNG]
```

## Steps
1. Gather facts. From an existing file, extract the intermediate representation:
   - `python skills/diagram-design/scripts/mermaid_extract.py <file.mmd> --json` (`--diagram N`
     for multi-diagram files)
   - `python skills/diagram-design/scripts/drawio_extract.py <file.drawio> --json` (`--page N`)
   - `python skills/diagram-design/scripts/excalidraw_extract.py <file.excalidraw> --json`
   Each takes `--out <path>` to save the result. From the repository, list services, entry
   points, data stores and integrations as nodes and edges, each with a file reference.
2. Choose the type that answers the audience's question: layer stack or architecture for
   systems, swimlane or flowchart for processes, ER for data, sequence for interactions,
   Gantt or timeline for plans. List what is available:
   `python skills/diagram-design/scripts/template_index.py --json` (`--group <folder>`).
3. Invoke skill `diagram-design` with the node/edge list, type, size and brand tokens.
4. Self-check the generated file:
   `python skills/diagram-design/scripts/self_check.py <diagram.html>`.
5. Manual review: every node exists in the repo, every edge is real, labels are readable at
   the target size, colors carry meaning and have a legend, text alternative present.
6. Check for leaks: `python tools/privacy_guard_audit.py --root <output-folder> --json`
   (internal hostnames, private paths, keys).
7. Export HTML and SVG (PNG if asked) to
   `skills/diagram-design/outputs/<YYYY-MM-DD>_<slug>/` and save the node/edge list beside
   them so the diagram can be regenerated.

## Failure handling
- Extractor cannot parse the source: report the line, ask for a fixed file or fall back to
  collecting nodes by hand from the repo.
- A node or edge cannot be traced to a file or config: remove it or mark it "assumed" and
  ask the user.
- `self_check.py` reports overlap or contrast issues: reduce detail, split into two
  diagrams, or enlarge the canvas; do not shrink fonts below legibility.
- Too many nodes (more than about 25): propose a high-level view plus drill-down diagrams.
- Brand tokens missing: use the skill's neutral default and say so.

## Outputs
- Diagram HTML, SVG, optional PNG, plus `nodes-edges` source file in
  `skills/diagram-design/outputs/<YYYY-MM-DD>_<slug>/`.

## Done criteria
- [ ] No node or arrow that cannot be traced to a file, config or user statement.
- [ ] `self_check.py` passes; accessible contrast and a text alternative.
- [ ] No private data in labels (privacy audit clean).
- [ ] The user confirmed the level of detail.

## Related flows
- `release-artifact` - to publish the diagram page.
- `new-project-onboarding` - a first architecture diagram is a good onboarding output.
- `plan-and-delegate` - plans often include a diagram.
