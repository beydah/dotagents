---
name: codebase-rea
description: Reverse-engineers and maps unfamiliar codebases into evidence-backed architecture specs, entrypoint call graphs, wire/protocol surfaces and clean-room parity matrices before modifying or re-implementing a system. Use for "codebase-rea", "reverse engineer this repo", "map this codebase", "trace entrypoints", "architecture audit", "extract protocol spec", "build parity matrix". Not for reviewing a PR diff (code-review), auditing vulnerabilities (security-audit) or debugging one failing test (debug-and-verify). A project LOCAL.md overrides this file.
---

# codebase-rea

Evidence-first codebase reconnaissance and architecture mapping. Every architectural claim must cite a verified file path and line range before design or refactor decisions begin.

## Workflow

1. Run `scripts/entrypoint_scan.py --root <repo> --json` to locate executable entrypoints, CLI commands, HTTP servers and background jobs.
2. Run `scripts/dependency_graph.py --root <repo> --json` to extract module import edges and detect cyclic or hub dependencies.
3. Run `scripts/protocol_surface.py --root <repo> --json` to inventory HTTP routes, RPC/WebSocket handlers, env variables and external API boundaries.
4. Record every architectural assertion in `templates/evidence-ledger.toon` and validate citations with `scripts/evidence_ledger.py --ledger <path> --root <repo> --json`.
5. When porting or verifying parity against a reference implementation, maintain `templates/parity-matrix.toon` and gate completion with `scripts/parity_matrix_check.py --matrix <path> --json`.

## File map

- `references/recon-workflow.toon` — five-phase bounded reconnaissance sequence from tree to runtime boundary
- `references/architecture-map.toon` — layer classification, data flow boundaries and hub-coupling thresholds
- `references/protocol-extraction.toon` — extracting HTTP, CLI, IPC, env and storage contracts from source
- `references/parity-verification.toon` — clean-room parity status definitions and divergence triage
- `references/evidence-rules.toon` — citation format, no-guessing policy and contradiction handling
- `templates/rea-brief.toon` — top-level codebase brief
- `templates/component-map.toon` — module ownership and dependency boundary table
- `templates/protocol-spec.toon` — extracted wire, route and env interface inventory
- `templates/parity-matrix.toon` — feature-by-feature parity verification tracker
- `templates/evidence-ledger.toon` — claim-to-file-line verification ledger
- `scripts/entrypoint_scan.py` — detect repo entrypoints, manifests, CLIs and server bootstraps
- `scripts/dependency_graph.py` — build static import adjacency and detect cycles in Python/JS/TS repos
- `scripts/protocol_surface.py` — scan source files for route decorators, env keys and external endpoints
- `scripts/evidence_ledger.py` — verify every file path and line number cited in an evidence ledger exists
- `scripts/parity_matrix_check.py` — compute parity score and block completion on open P0 divergences

## Guardrails

- Never summarize architecture from folder names or README alone; verify against real entrypoints and imports.
- Label unverified behavior explicitly as `unverified` rather than guessing hidden runtime state.
- Stay read-only during reconnaissance; write findings only into `outputs/` or an explicitly requested doc path.
