---
name: plan-and-delegate
description: Prepare, plan and execute a multi-part task with at most five sub-agents on a model ladder, then verify their output as the manager.
skills: [plan-loop, welcome]
tools: [tools_audit.py, role_contract_audit.py]
roles: [01_product-manager, 07_qa-engineer, 10_technical-writer]
est_time: "30-90 min plus implementation"
---

# plan-and-delegate

Commands run from the kit root. The model running this flow is the MANAGER, not the
implementer, and it never uses a harness's built-in plan mode.

## Purpose
Handle work too large for one pass: the manager prepares and plans, sub-agents implement
inside fenced scopes, the manager verifies every file.

## When to use / not use
Use:
- A task with several independent parts, or any request carrying `/plan-loop`, or
  "plan this out".

Do not use:
- A single-file fix or a question: just do it.
- Parts that share the same files and cannot be split: serialize them or do them yourself;
  parallel sub-agents on one file cause conflicts.

## Inputs
- The task or feature list.
- The adopted role's `RULES.md`, `KNOWLEDGE.md`, `TASKS.md`.
- User approval of the plan before implementation starts.

## Flow
```mermaid
flowchart TD
  A[Task list] --> B[1 Improve role docs]
  B --> C["2 Five searches: research_log"]
  C --> D[3 Pick 5 skills, 5 tools, 5 tests]
  D --> E[4 Five questions, wait]
  E --> F["5 plan_scaffold + plan_lint"]
  F --> G{plan_lint pass?}
  G -- no --> F
  G -- yes --> H{User approves?}
  H -- no --> E
  H -- yes --> I["6 brief_builder, delegate max 5"]
  I --> J["7 subagent_scope_check, read every file"]
  J --> K{Meets plan?}
  K -- no --> L[Reject and redo, stronger model if needed] --> I
  K -- yes --> M[Tests + closing summary]
```

## Steps
1. Invoke skill `plan-loop` and follow its seven stages.
2. Stage 1: improve the role docs the task touches (`RULES.md`, `KNOWLEDGE.md`); keep
   `MEMORY.md` append-only.
3. Stage 2: five web searches. Log each as it happens:
   `python skills/plan-loop/scripts/research_log.py --file skills/plan-loop/outputs/plan-research-<YYYY-MM-DD>.md --add --query "<q>" --url "<url>" --takeaway "<one line>" --write`
   The log holds exactly five findings.
4. Stage 3: pick or create five skills, five Python tools, five tests the task needs.
5. Stage 4: ask five clarifying questions in one message (`templates/question-set.md`); wait.
6. Stage 5: scaffold and write one plan:
   `python skills/plan-loop/scripts/plan_scaffold.py --title "<topic>" --role <role-folder> --date <YYYY-MM-DD> --out-dir skills/plan-loop/outputs --write`
   then `python skills/plan-loop/scripts/plan_lint.py --file <plan-file> --json`. Fix every
   finding until it passes.
7. Stop and ask the user to approve the plan. Do not start sub-agents before a clear yes.
8. Stage 6: for each part (at most five) build a self-contained brief:
   `python skills/plan-loop/scripts/brief_builder.py --goal "<goal>" --scope <owned/path> --forbid <other/path> --model <tier> --done "<criterion>" --verify "<command>" --write <brief-file>`
   Use the cheapest adequate model tier per part; stronger models for design and review.
   Scopes must not overlap.
9. Stage 7: verify as the manager, never from the sub-agent's report:
   - `python skills/plan-loop/scripts/subagent_scope_check.py --repo . --allowed "<glob>" --forbidden "<glob>" --json`
   - read every produced file; run `python -m pytest tests -m static`,
     `python tools/tools_audit.py --json`, `python tools/role_contract_audit.py --root . --json`.
10. Write the closing summary (`templates/closing-summary.md`): done, deferred, risks.

## Failure handling
- `plan_lint.py` fails: the plan is not ready; fix and re-lint, do not ask for approval yet.
- User rejects or changes the plan: return to stage 4 with the new constraints; record the
  change in the plan file.
- `subagent_scope_check.py` shows files outside scope: revert those files, re-brief with a
  tighter `--forbid`, and re-run the part.
- A sub-agent output is wrong or partial: reject, redo once on a stronger tier; on a second
  failure take the part yourself or defer it and say so.
- Tests fail after merge of parts: bisect by part, fix, never mark done with red tests.
- A search is unreachable: log the attempt, use another source; never invent a finding.

## Outputs
- `skills/plan-loop/outputs/plan-research-<YYYY-MM-DD>.md`
- `skills/plan-loop/outputs/plan-implementation-<YYYY-MM-DD>-<topic>.md`
- Sub-agent briefs, implemented files, verification summary in chat.

## Done criteria
- [ ] The plan was approved before any sub-agent started; lint passed.
- [ ] At most five sub-agents; scopes did not overlap; scope check clean.
- [ ] Every deliverable was read by the manager; static tests pass.
- [ ] The plan file lists what was done and what was deferred.
- [ ] No harness plan mode was used.

## Related flows
- `daily-cycle` - choose the day's tasks, then escalate here.
- `ui-polish-pass`, `content-creation` - typical single-part children.
- `skill-sync` - after the plan added or changed skills.
