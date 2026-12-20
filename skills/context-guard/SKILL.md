---
name: context-guard
description: Context-window hygiene, progressive disclosure auditing, skill trigger-overlap detection, and tool/log output compaction for AI coding workspaces. Use for "context-guard", "audit token budget", "compact logs", "check skill trigger overlap", "reduce context bloat", or "progressive disclosure audit". Not for general repo orientation (welcome) or daily stand-up (sup).
---

# Context Guard

Protect the model's context window from noisy command logs, oversized instruction files, and colliding skill triggers. Load detail on demand and prefer compact TOON summaries over raw dumps. Read `LOCAL.md` first if present.

## Steps

1. **Measure instruction & skill token budget**: load `references/token-budgets.toon` and `references/progressive-disclosure.toon`. Run:
   - `python scripts/context_budget.py --root . --json`
   - `python scripts/disclosure_audit.py --skills-dir skills --json`
   Record baseline figures in `templates/budget-report.toon`.
2. **Detect routing & trigger overlap**: load `references/trigger-hygiene.toon`. Run `python scripts/trigger_overlap.py --skills-dir skills --json` and record colliding pairs in `templates/overlap-matrix.toon`.
3. **Audit prompt & doc bloat**: load `references/icm-workspace.toon`. Run `python scripts/prompt_bloat_check.py --root . --json` and plan file splits with `templates/trim-plan.toon`.
4. **Compact noisy tool outputs**: load `references/output-compaction.toon`. Pipe or inspect large logs with `python scripts/log_compact.py --file <logfile> --json`, saving structured digests in `templates/compact-digest.toon` and workspace audits in `templates/workspace-hygiene.toon`.

## References

| File | Load when |
| --- | --- |
| `references/token-budgets.toon` | setting hard ceilings on startup instruction and skill metadata tokens |
| `references/progressive-disclosure.toon` | enforcing 3-layer loading (frontmatter -> SKILL.md -> references/scripts) |
| `references/trigger-hygiene.toon` | fixing skill description overlap, missing negative scope, or over-length triggers |
| `references/output-compaction.toon` | keeping verbose CLI, build, and test logs out of conversation history |
| `references/icm-workspace.toon` | organizing folders as explicit agent context boundaries |

## Done

- Startup context budget and skill frontmatter descriptions stay within limits (`<= 1024` chars each).
- High-overlap skill trigger pairs are resolved with explicit `"Not for <sibling>"` clauses.
- Noisy logs are summarized to failure lines and counts before being quoted.
