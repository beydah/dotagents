---
name: code-review
description: Adversarial fresh-context code and design review combining multi-lens critique, YAGNI anti-overengineering checks, and technical rigor when receiving or giving PR feedback. Use for "code-review", "review this PR/diff", "critique this design", "simplify this code", or "check review comments". Not for deep vulnerability audits (security-audit) or debugging failing tests (debug-and-verify).
---

# Code Review

Review code changes with zero assumed history ("fresh-context" pass) and minimum-necessary complexity: the best code is code you did not need to write. Never rubber-stamp or agree performatively with unverified feedback. Read `LOCAL.md` first if present.

## Steps

1. **Measure diff blast radius**: load `references/review-lenses.toon` and `references/yagni-simplicity.toon`. Run deterministic triage scripts:
   - `python scripts/diff_risk_scan.py --root . --json`
   - `python scripts/complexity_budget.py --root . --json`
   - `python scripts/dead_code_scan.py --root . --json`
2. **Fresh-context multi-lens review**: load `references/goldfish-critique.toon`. Inspect the diff across correctness, architecture/YAGNI, readability/comprehension, and test coverage — citing exact `file:line` evidence for every finding. Record structured issues in `templates/review-finding.toon`.
3. **Receiving review feedback**: when acting on someone else's review comments, load `references/receiving-feedback.toon`. Verify every suggestion against the real codebase before changing code; push back with technical evidence when a suggestion breaks an invariant or adds needless abstraction.
4. **Prioritize & gate verdict**: load `references/verdict-rubric.toon`. Classify findings (`blocking`, `important`, `nit`), validate the review ledger and final report:
   - `python scripts/review_ledger.py --file <findings.json> --json`
   - `python scripts/review_report_check.py --file <report.json> --json`
   Fill `templates/pr-review.toon`, `templates/design-critique.toon`, `templates/feedback-response.toon`, or `templates/simplification-plan.toon`.

## References

| File | Load when |
| --- | --- |
| `references/review-lenses.toon` | ordering review priorities from correctness to style |
| `references/yagni-simplicity.toon` | spotting premature abstraction, dead wrappers, and bloat |
| `references/goldfish-critique.toon` | running zero-assumed-context adversarial design reviews |
| `references/receiving-feedback.toon` | evaluating external review comments rigorously before editing |
| `references/verdict-rubric.toon` | deciding approve, request-changes, or comment verdicts |

## Done

- Every blocking or important finding cites concrete `file:line` behavior and a minimal fix.
- No speculative abstraction or unverified review suggestion was applied blindly.
- Complexity and dead-code scripts ran with `status` reported.
