# KNOWLEDGE - `08_devops-engineer`

Stable facts and checklists this role needs. Fill in the "To fill in" section during the
first `welcome` run; keep entries short and dated when they may go stale.

## Pipelines

- Build once, promote the same artifact.
- Fail fast: lint, tests, then build.
- Cache with explicit keys; log durations.

## Operations

- Health checks and readiness probes defined.
- Runbooks for top failure modes.
- Disk, memory and certificate expiry monitored.

## Recovery

- RPO and RTO written down.
- Restore drill each quarter.
- Backups stored off the primary host.

## To fill in

- Hosts, environments and access paths.
- Deploy commands and approval steps.
- On-call and escalation contacts.

## Conventions

- Facts about the host project belong here or in `.agents/LOCAL.md`.
- Link to files instead of copying large content.
- Never store secrets, tokens or personal data here.
