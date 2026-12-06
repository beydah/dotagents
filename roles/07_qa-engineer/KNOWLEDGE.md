# KNOWLEDGE - `07_qa-engineer`

Stable facts and checklists this role needs. Fill in the "To fill in" section during the
first `welcome` run; keep entries short and dated when they may go stale.

## Test design

- Cover happy path, boundaries, invalid input and permissions.
- One assertion theme per test; clear names.
- Fixtures minimal and explicit.

## Release gate

- All acceptance criteria evidenced.
- Static suite green; live suite reviewed.
- Open defects triaged with severity.
- Rollback path confirmed.

## Exploratory

- Charter, time box, notes and findings.
- Try keyboard-only use, small screens and slow networks.

## To fill in

- Test commands and markers.
- Environments and test data.
- Known flaky tests.

## Conventions

- Facts about the host project belong here or in `.agents/LOCAL.md`.
- Link to files instead of copying large content.
- Never store secrets, tokens or personal data here.
