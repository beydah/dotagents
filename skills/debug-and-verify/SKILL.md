---
name: debug-and-verify
description: Root-cause-first systematic debugging, test-driven bugfixing (Red-Green-Refactor), and strict evidence-before-claims completion verification. Use whenever encountering a bug, failing test, crash, regression, or before claiming a fix or feature is complete and passing. Not for PR critique (code-review) or production server triage (ops-triage).
---

# Debug and Verify

Never guess-patch a symptom and never claim a fix works without fresh execution evidence. Reproduce first, isolate root cause, lock it with a failing test, fix minimally, then verify end-to-end. Read `LOCAL.md` first if present.

## Steps

1. **Reproduce & isolate root cause**: load `references/systematic-debugging.toon` and `references/root-cause-tracing.toon`. Record exact reproduction command, observed output, and hypothesis in `templates/bug-repro.toon`. Check contract with `python scripts/repro_contract.py --file <repro.json> --json`.
2. **Test-first fix (TDD)**: load `references/tdd-discipline.toon`. Write the smallest failing test that reproduces the defect, verify it fails for the right reason, then implement the minimal code change. Audit test pairing and flaky signals:
   - `python scripts/test_ratio_check.py --root . --json`
   - `python scripts/flaky_pattern_scan.py --root . --json`
3. **Trace hypothesis log**: for multi-step bugs (>1 hypothesis), record disproved and confirmed hypotheses in `templates/hypothesis-log.toon` and validate with `python scripts/debug_trace_check.py --file <trace.json> --json`. After 3 failed hypotheses, stop and question architectural assumptions.
4. **Iron Law verification gate**: load `references/verification-gate.toon` and `references/anti-rationalization.toon`. Run the exact full verification command fresh in the final turn, read the full exit code and output, fill `templates/verification-evidence.toon`, and check with `python scripts/evidence_gate.py --file <evidence.json> --json`. Document TDD cycle in `templates/tdd-cycle.toon` or regression summary in `templates/postmortem-note.toon`.

## References

| File | Load when |
| --- | --- |
| `references/systematic-debugging.toon` | starting any bug investigation before editing code |
| `references/root-cause-tracing.toon` | tracing failures backward from symptom to originating boundary |
| `references/tdd-discipline.toon` | writing failing regression tests before implementing fixes |
| `references/verification-gate.toon` | running the mandatory completion check before reporting success |
| `references/anti-rationalization.toon` | catching premature "should work" or partial-check shortcuts |

## Done

- Failing test reproduced the bug before the fix and passes after the fix.
- Fresh full verification command exited 0 in the current turn with raw output inspected.
- No unrelated tests were weakened, skipped, or deleted to force green status.
