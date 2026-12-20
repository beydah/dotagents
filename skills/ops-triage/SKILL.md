---
name: ops-triage
description: >
  Server and incident triage from symptom to closed incident note: read-only evidence first
  (endpoint, TLS and port checks, a generated read-only command pack), log redaction before any
  quoting, 1-3 hypotheses with distinguishing checks, then safe next actions behind explicit
  approval gates, verification and a written incident record. Use when the user reports an
  infrastructure problem: "site is down", "502", "deploy failed", "disk full", "SSL error",
  "certificate expired", "workflow/cron not running", "server slow", "is this port open",
  "/ops-triage". Not for page-level site quality crawls (site-check-up) or SEO audits
  (search-audit). Hosts, providers, runbook paths and service names live in LOCAL.md.
---

# ops-triage

Read `LOCAL.md` first: host names, service list, log locations, runbook and inventory paths,
incident folder, which tools may run where. Nothing host-specific belongs in this file.

`S = .agents/skills/ops-triage/scripts`. Every script is read-only unless given `--write`.

## Workflow

Stages and the record each one fills are in `references/incident-lifecycle.toon`;
`references/worked-example.toon` shows the level of detail expected.

1. Symptom. One sentence: what is broken, since when, what changed, who is affected.
2. Open the record: `python $S/incident_new.py "<title>" --system <system> --dir <incident dir> --write --json`
   (default dir `docs/incidents/`, template `templates/incident.toon`, output `YYMMDD_<slug>.toon`).
3. Evidence, read-only, following `references/triage-checklist.toon`:
   - `python $S/endpoint_check.py --url <url> --json` (status, latency, TLS validity, days to expiry).
   - `python $S/port_exposure_check.py --host <own host> --ports <list> --json` (only hosts the user owns).
   - `python $S/evidence_commands.py --since <UTC> --until <UTC> --profile base,docker,web,ssh --json`
     prints commands for the server; the user or an approved read-only session runs them.
   - Before reading or quoting a log: `python $S/log_redact.py <log> --out <log>.redacted --write --json`
     (rules in `references/redaction-rules.toon`).
   Record events in `templates/timeline.toon` and impact in `templates/impact-summary.toon`.
4. Runbook. Look for a matching recipe in the project runbook named in LOCAL.md; compare versions
   and ports with the inventory if one exists.
5. Hypotheses. At most three likely causes, each with one check that tells them apart. Run the checks.
6. Propose the fix in `templates/recovery-plan.toon`: command, target, expected effect, rollback, risk.
   Anything that writes, restarts or deletes waits for an explicit yes from the user
   (`references/approval-gates.toon`); write-capable tools run dry first.
7. Verify. Re-run the check that showed the symptom and paste the result into the record.
8. Close. Fill `templates/postmortem.toon` (root cause, fix, prevention), set status `resolved`,
   add a runbook entry if it can recur, append one line to the role's MEMORY (append-only).

## Boundaries

- Read-only until the user says yes: restarts, deploys, deletes, DNS and firewall changes are
  production writes and cannot always be undone.
- Never write secret values into notes, logs or chat, and never ask for tokens or passwords;
  name `.env` keys instead. Quote logs only after redaction.
- Never delete or overwrite backups; restore only on approval.

## File map

| Path | Purpose |
|---|---|
| `scripts/incident_new.py` | create `YYMMDD_<slug>.toon` from the incident template (never overwrites) |
| `scripts/log_redact.py` | mask keys, tokens, credentials, JWTs, e-mails, IPs |
| `scripts/evidence_commands.py` | read-only command pack for an incident window, unsafe-command guard |
| `scripts/endpoint_check.py` | HTTP + TLS reachability and certificate expiry |
| `scripts/port_exposure_check.py` | open-port check with a misleading-network guard |
| `references/*.toon` | triage checklist, approval gates, secrets and redaction, incident lifecycle, worked example |
| `templates/*.toon` | incident, timeline, impact-summary, recovery-plan, postmortem records |
| `tests/test_<script>.py` | static pytest per script (`python -m pytest skills/ops-triage/tests -q`) |
| `outputs/` | scratch output when no incident folder is configured |

Every script supports `--json` (with `status`) and an offline `--selftest --json`.
