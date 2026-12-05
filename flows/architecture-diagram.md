---
name: architecture-diagram
description: Create a branded architecture, process or data diagram from the repository's real structure.
trigger: The user says "draw the architecture", "diagram this flow", or provides a drawio/Mermaid/Excalidraw source to redraw.
---

# architecture-diagram

## Purpose
Produce an accurate diagram (architecture, sequence, ER, timeline, flow and others) as
standalone HTML/SVG/PNG that reflects the code, not memory.

## Trigger
A request to visualize a system, process or schema.

## Inputs
- The subject and audience (engineers, management, customers).
- Source of truth: code, configs, schema files, or an existing diagram file.
- Brand tokens from `LOCAL.md` (colors, fonts) or a website to extract them from.

## Steps
1. Gather facts from the repository: services, entry points, data stores, integrations.
   Write them as a list of nodes and edges before drawing.
2. Choose the diagram type that answers the audience's question (for example, layer stack
   for architecture, swimlane for process, ER for data).
3. Invoke skill `diagram-design` with the node/edge list, type, size and brand tokens.
4. Review: every node exists in the repo, every edge is real, labels are readable at the
   target size, colors carry meaning and have a legend.
5. Export HTML and SVG (and PNG if asked) to `skills/diagram-design/outputs/<date>_<slug>/`.
6. Save the node/edge list beside it so the diagram can be regenerated.

## Outputs
- Diagram files and the source node/edge list.

## Done criteria
- No node or arrow that cannot be traced to a file or config.
- Accessible: text contrast and a text alternative.
- The user confirmed the level of detail.
