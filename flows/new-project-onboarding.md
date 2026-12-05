---
name: new-project-onboarding
description: First-time setup of the kit in a repository: bootstrap .agents/, adopt a role, secure a git baseline, audit agent config.
trigger: The user runs /welcome in a repo with no role memory yet, or says "set this project up for agents".
---

# new-project-onboarding

## Purpose
Turn a bare repository into one an agent can work in safely: roles adopted, rules written
down, git baseline recorded, agent configuration audited.

## Trigger
First `/welcome` in a repository, or an explicit request to onboard the project.

## Inputs
- A repository with `git` initialized (or permission to run `git init`).
- The role to adopt (default `01_product-manager`).
- Optional: build/test commands and site URLs for `LOCAL.md`.

## Steps
1. Run `python .agents/tools/skill_sync.py --json` to confirm the kit and skills are intact.
2. Invoke skill `welcome` (first-time mode). It detects that no role memory exists.
3. Let `welcome` adopt the chosen role: read `roles/<role>/AGENT.md`, `RULES.md`,
   `KNOWLEDGE.md`, fill the gaps in `KNOWLEDGE.md` from the repository (stack, entry points,
   commands).
4. Record the git baseline: `git status --porcelain`, current branch, last commits. Note them
   in the role's `MEMORY.md` as the first dated entry.
5. Audit agent configuration: `AGENTS.md` present, `.gitignore` covers `.env*` and secrets
   folders, no secrets in tracked files.
6. Create `.agents/LOCAL.md` with project facts found in step 3 (commands, URLs, paths).
7. Run `python -m pytest .agents/tests -m static`.
8. Propose three first tasks and write them to `roles/<role>/TASKS.md`.

## Outputs
- Updated `roles/<role>/KNOWLEDGE.md`, `MEMORY.md`, `TASKS.md`.
- `.agents/LOCAL.md`.
- A short onboarding brief in chat (stack, risks, first tasks).

## Done criteria
- Role files contain real project facts, not template text.
- `MEMORY.md` has a dated baseline entry.
- Static tests pass; no secret is tracked.
- The user has seen the proposed first tasks. Nothing was committed to a remote.
