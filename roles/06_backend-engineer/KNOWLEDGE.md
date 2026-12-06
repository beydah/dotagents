# KNOWLEDGE - `06_backend-engineer`

Stable facts and checklists this role needs. Fill in the "To fill in" section during the
first `welcome` run; keep entries short and dated when they may go stale.

## API design

- Resource-oriented names; consistent status codes.
- Pagination, filtering and rate limits defined.
- Idempotency keys for retried writes.
- Versioning policy written down.

## Data

- Indexes match query patterns; check query plans.
- Constraints in the database, not only in code.
- Backups verified by restore, not by existence.

## Security

- Least privilege for service accounts.
- Authorisation checked per object, not per route only.
- Dependency audit on each release.

## To fill in

- Stack, runtime and framework versions.
- Environments and data stores.
- Service and integration inventory.

## Conventions

- Facts about the host project belong here or in `.agents/LOCAL.md`.
- Link to files instead of copying large content.
- Never store secrets, tokens or personal data here.
