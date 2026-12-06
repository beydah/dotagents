---
name: new-project-onboarding
description: First-time setup of the kit in a repository - bootstrap .agents/, adopt a role, record a git baseline, audit agent configuration and privacy.
skills: [welcome, plan-loop]
tools: [skill_sync.py, agents_layout_audit.py, role_contract_audit.py, privacy_guard_audit.py, tools_audit.py]
roles: [01_product-manager, 08_devops-engineer, 10_technical-writer]
est_time: "20-30 min"
---

# new-project-onboarding

Commands run from the kit root. In a consuming project the kit lives in `.agents/`; pass
`--root <project>` or `--root <project>/.agents` as each tool documents.

## Purpose
Turn a bare repository into one an agent can work in safely: roles adopted, rules written
down, git baseline recorded, agent configuration and privacy audited.

## When to use / not use
Use:
- First `/welcome` in a repository (the skill detects no role memory), or an explicit
  "set this project up for agents".

Do not use:
- The repository already has role memory and skill outputs: run `/welcome` in returning mode
  (it writes the "where were we" brief) or start `daily-cycle`.
- Read-only exploration of someone else's repository: onboarding writes files.

## Inputs
- A repository with git initialized (or permission to run `git init`).
- The role to adopt (default `01_product-manager`; see `roles/`).
- Optional: build/test commands and site URLs for `LOCAL.md`.

## Flow
```mermaid
flowchart TD
  A[/welcome] --> B["first_time_detect"]
  B --> C{First time?}
  C -- no --> R[Returning brief, stop this flow]
  C -- yes --> D[Git baseline]
  D --> E["agents_bootstrap dry run"]
  E --> F{Conflicts with existing files?}
  F -- yes --> G[Ask user, merge by hand] --> H
  F -- no --> H["agents_bootstrap --write + role_stub --write"]
  H --> I[Adopt role, fill KNOWLEDGE.md]
  I --> J["ai_config_audit + privacy_guard_audit"]
  J --> K{Secrets or private paths?}
  K -- yes --> L[Fix .gitignore, untrack, rotate if leaked] --> J
  K -- no --> M[Contract tests]
  M --> N[Propose 3 first tasks]
```

## Steps
1. Confirm the kit is intact: `python tools/skill_sync.py --json` (dry run) and
   `python tools/agents_layout_audit.py --root . --json`.
2. Decide the mode: `python skills/welcome/scripts/first_time_detect.py --root <project> --json`.
   If it says returning, stop and follow the returning path of skill `welcome`.
3. Record the git baseline: `git status --porcelain`, current branch, last five commits.
   If the tree is dirty, ask whether to commit or stash before touching anything.
4. Bootstrap the surface: `python skills/welcome/scripts/agents_bootstrap.py --root <project> --json`
   (dry run), review, then add `--write`.
5. Create the role skeleton if the role is missing:
   `python skills/welcome/scripts/role_stub.py --root <project> --role 01_product-manager --write`.
6. Invoke skill `welcome` (first-time mode). Adopt the role: read `AGENT.md`, `RULES.md`,
   `KNOWLEDGE.md`; fill `KNOWLEDGE.md` from the repository (stack, entry points, commands).
   Write the baseline as the first dated entry of `MEMORY.md`.
7. Audit configuration and privacy:
   - `python skills/welcome/scripts/ai_config_audit.py --root <project> --json`
   - `python tools/privacy_guard_audit.py --root <project> --json` (add `--deny-term <word>`
     for each private name that must never appear).
   - `python tools/role_contract_audit.py --root <project>/.agents --json`
8. Create `LOCAL.md` (project facts: commands, URLs, paths) from what step 6 found.
9. Run `python -m pytest tests -m static` (in the kit) and the project's own tests if known.
10. Propose three first tasks and write them to `roles/<role>/TASKS.md`. For larger goals
    hand over to `plan-and-delegate`.

## Failure handling
- `agents_bootstrap.py` would overwrite an existing file: never force; show the diff and ask.
- Not a git repo: ask before `git init`; without consent, onboard with a "no baseline" note.
- `privacy_guard_audit.py` returns `fail` (secret, private path, tracked `.env`): untrack with
  `git rm --cached <file>`, add to `.gitignore`, and tell the user to rotate any credential
  that was ever committed. Do not print the secret value in chat or logs.
- `role_contract_audit.py` fails (missing role file, case duplicate): create the file from
  `role_stub.py` or rename; re-run before continuing.
- Tests fail: report which, do not hide them; onboarding is not done with red tests.

## Outputs
- `roles/<role>/KNOWLEDGE.md`, `MEMORY.md`, `TASKS.md` with real project facts.
- `LOCAL.md` and the `.agents/` surface.
- Onboarding brief in chat: stack, risks, audit status, first tasks.
- `skills/welcome/state/context.md` (written by the skill).

## Done criteria
- [ ] Role files contain project facts, not template text.
- [ ] `MEMORY.md` has a dated baseline entry.
- [ ] `ai_config_audit` and `privacy_guard_audit` have no `fail`; no secret is tracked.
- [ ] Static tests pass.
- [ ] The user saw the three proposed tasks; nothing was pushed to a remote.

## Related flows
- `skill-sync` - installs skills globally; step 1 reuses it.
- `daily-cycle` - the normal rhythm after onboarding.
- `plan-and-delegate` - for the first large task.
