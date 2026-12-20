---
name: security-audit
description: Defensive source-first security review and vulnerability audit for codebases, APIs, auth flows, CLI tools, and diffs. Uses trust-boundary mapping, coverage ledgers, independent disproof validation, and machine-readable findings. Use for "security-audit", "security review", "threat model", "check vulnerabilities", "audit this PR/diff", or "pentest prep". Not for general code quality/style (code-review) or server incident response (ops-triage).
---

# Security Audit

Find vulnerabilities that cross a real trust boundary and deliver source-backed evidence, severity, and the smallest effective fix. A candidate without an affected principal, resource, and concrete security outcome is never reported as confirmed. Read `LOCAL.md` first if present.

## Operating modes

- **Guidance (default)**: focused security answers or targeted review; writes no audit files.
- **Diff review**: bounded read-only review of one branch, PR, or commit against trust boundaries.
- **Full audit**: explicit codebase audit producing `outputs/findings.toon` and `outputs/report.toon`.

## Steps

1. **Map attack surface**: load `references/operating-modes.toon` and `references/trust-boundaries.toon`. Run `python scripts/surface_map.py --root . --json` and fill `templates/threat-model.toon` when no threat model exists.
2. **Static pre-checks (read-only)**: run deterministic scans before manual hunting:
   - `python scripts/secret_scan.py --root . --json`
   - `python scripts/sink_scan.py --root . --json`
3. **Coverage-led hunting**: load `references/attack-classes.toon` and track inspected units in `templates/coverage-ledger.toon`. Record each candidate with file, line, source, sink, and missing control in `templates/finding-record.toon`.
4. **Adversarial disproof gate**: load `references/disproof-gate.toon`. Re-examine every candidate from a skeptical perspective (or delegate to a fresh reviewer) trying to disprove exploitability. Promote only verified items to `confirmed`; mark unexecuted/runtime-dependent items `needs_validation` and false positives `rejected`.
5. **Validate ledger & report**: load `references/execution-safety.toon`. Verify findings and final report structure with:
   - `python scripts/finding_ledger.py --file <findings.json> --json`
   - `python scripts/report_gate.py --file <report.json> --json`
   Use `templates/diff-review.toon` for single-change reviews or `templates/audit-report.toon` for full audits.

## References

| File | Load when |
| --- | --- |
| `references/operating-modes.toon` | selecting guidance, diff review, unit review, or full audit |
| `references/trust-boundaries.toon` | mapping principals, auth boundaries, and data entrypoints |
| `references/attack-classes.toon` | checking authz, injection, SSRF, crypto, lifecycle, and parser bugs |
| `references/disproof-gate.toon` | verifying or disproving candidate findings before reporting |
| `references/execution-safety.toon` | enforcing offline/read-only safety and never touching live targets |

## Done

- Every reported finding names file/line evidence, trust boundary violated, and smallest fix.
- No candidate is marked `confirmed` without passing the disproof gate.
- No live endpoints, credentials, or external services were probed.
