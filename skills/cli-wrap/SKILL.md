---
name: cli-wrap
description: Turns GUI tools, APIs and manual scripts into agent-ready deterministic CLIs with --json structured output, non-interactive flags, dry-run defaults, explicit exit codes, scoped env auth and static smoke tests. Use for "cli-wrap", "make this tool agent-ready", "wrap this API as a CLI", "build a CLI wrapper", "add --json contract", "cli-anything". Not for triaging production server incidents (ops-triage), reverse-engineering an unknown repo first (codebase-rea) or auditing security vulnerabilities (security-audit). A project LOCAL.md overrides this file.
---

# cli-wrap

Standardizes wrapping APIs, GUI tools or ad-hoc automation scripts into reliable, machine-parseable CLIs that humans and agents can invoke safely without fragile screen scraping.

## Workflow

1. Specify subcommands, inputs, side-effect boundaries and JSON outputs in `templates/cli-spec.toon` and `templates/command-matrix.toon`.
2. Audit any candidate Python CLI script with `scripts/cli_contract_check.py --script <path> --json` to verify `--json`, `--help`, non-interactive safety and dry-run/apply discipline.
3. Extract a machine-readable command and flag schema using `scripts/schema_extract.py --script <path> --json`.
4. Audit exit-code hygiene (distinct 0 success, 1 runtime error, 2 usage/validation error) with `scripts/exit_code_audit.py --script <path> --json`.
5. Audit credential and auth scoping (env-var driven, zero hardcoded secrets, zero secret echo) with `scripts/auth_scope_check.py --script <path> --json` and verify complete wrapper scaffolding with `scripts/wrapper_scaffold_check.py --dir <wrapper_dir> --json`.

## File map

- `references/cli-design-rules.toon` — verb-noun subcommands, dry-run by default and idempotency rules
- `references/json-contract.toon` — mandatory status envelope, stdout/stderr separation and pagination rules
- `references/exit-codes.toon` — canonical exit codes for scripts and CI automation
- `references/auth-scoping.toon` — env-var authentication, token redaction and least-privilege scopes
- `references/packaging-checklist.toon` — entrypoints, smoke tests, README usage and version pinning
- `templates/cli-spec.toon` — high-level CLI wrapper specification
- `templates/command-matrix.toon` — subcommand, side-effect and idempotency table
- `templates/exit-code-map.toon` — exit code contract documentation
- `templates/auth-profile.toon` — required env vars and least-privilege scopes
- `templates/wrapper-manifest.toon` — wrapper directory layout and test inventory
- `scripts/cli_contract_check.py` — check a Python CLI for argparse/--help, --json, status key and non-interactive safety
- `scripts/schema_extract.py` — statically extract argparse flags and defaults from a Python CLI into JSON
- `scripts/exit_code_audit.py` — verify consistent sys.exit / return code usage without silent swallowed exceptions
- `scripts/auth_scope_check.py` — detect hardcoded tokens, interactive getpass prompts or secret logging risks
- `scripts/wrapper_scaffold_check.py` — verify wrapper package contains CLI entrypoint, docs, manifest and tests

## Guardrails

- Always keep stdout pure JSON when `--json` is passed; send human progress or diagnostics to stderr.
- Default mutating commands to dry-run (`--apply` or `--yes` required to mutate) and forbid interactive `input()` prompts when `--non-interactive` or `--json` is active.
- Read credentials only from environment variables or OS keychains; never pass secrets as CLI arguments (visible in process listings).
