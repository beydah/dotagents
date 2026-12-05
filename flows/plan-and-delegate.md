---
name: plan-and-delegate
description: Prepare, plan and execute a multi-part task with at most five sub-agents, then verify their output.
trigger: The user appends /plan-loop to a request, or asks to "plan this out" for a feature list.
---

# plan-and-delegate

## Purpose
Handle work too large for one pass: the manager model plans, sub-agents implement, the
manager verifies.

## Trigger
A task with several independent parts, or any request carrying `/plan-loop`.

## Inputs
- The task or feature list.
- The adopted role files.
- Approval from the user before implementation starts.

## Steps
1. Invoke skill `plan-loop` and follow its seven stages.
2. Stage 1: improve the role docs that the task touches (`RULES.md`, `KNOWLEDGE.md`).
3. Stage 2: run five web searches; keep the findings brief.
4. Stage 3: pick or create five skills, five Python tools and five tests the task needs.
5. Stage 4: ask five clarifying questions in one message; wait for the answers.
6. Stage 5: write one plan file to `skills/plan-loop/outputs/plan-<topic>-<date>.md`.
7. Stop. Ask the user to approve the plan.
8. Stage 6 (after approval): delegate to at most five sub-agents on a model ladder
   (smaller models for mechanical parts, stronger for design and review).
9. Stage 7: read every produced file yourself; run `python -m pytest .agents/tests -m static`;
   reject and redo what does not meet the plan.

## Outputs
- The plan file in `skills/plan-loop/outputs/`.
- Implemented files, a verification summary in chat.

## Done criteria
- The plan was approved before any sub-agent started.
- Every deliverable was checked by the manager, not trusted from the sub-agent's report.
- Static tests pass; the plan file lists what was done and what was deferred.
- The harness's own plan mode was not used.
