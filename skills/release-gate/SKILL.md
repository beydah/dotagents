---
name: release-gate
description: Pre-release and store-submission compliance guard for Web, API, iOS App Store, and Google Play releases. Checks privacy declarations, permissions, lockfile/env hygiene, release metadata, and produces an explicit BLOCKED or CLEAR verdict with limitations. Use for "release-gate", "app store compliance", "pre-submission check", "ready to ship", or "release checklist". Not for security penetration audits (security-audit) or live WordPress snippet pushes (wp-live-change).
---

# Release Gate

Catch avoidable release and store-review rejections before shipping. State clearly what deterministic scans prove and what still requires manual reviewer verification. Read `LOCAL.md` first if present.

## Steps

1. **Identify release target**: load `references/release-targets.toon`. Determine whether the ship targets Web/SaaS, API/CLI package, iOS App Store, or Google Play (or multiple). Fill `templates/release-brief.toon`.
2. **Mobile store compliance (if iOS/Android/Expo)**: load `references/mobile-store-rules.toon` and `references/privacy-and-permissions.toon`. Run `python scripts/mobile_manifest_check.py --root . --json` and fill `templates/store-checklist.toon`.
3. **Web / package / lockfile checks**: load `references/web-and-package-rules.toon`. Run:
   - `python scripts/web_release_check.py --root . --json`
   - `python scripts/lockfile_hygiene.py --root . --json`
   - `python scripts/privacy_claim_check.py --root . --json`
   Fill `templates/web-checklist.toon` and `templates/rollback-plan.toon`.
4. **Emit readiness verdict**: load `references/verdict-contract.toon`. Combine check outputs in `templates/readiness-report.toon` and validate with `python scripts/readiness_verdict.py --file <report.json> --json` (`BLOCKED` if any critical risk stands, `CLEAR` only with explicit manual-check disclaimers).

## References

| File | Load when |
| --- | --- |
| `references/release-targets.toon` | mapping release channels to mandatory pre-flight checks |
| `references/mobile-store-rules.toon` | preparing iOS App Store or Google Play submissions and demo accounts |
| `references/privacy-and-permissions.toon` | checking Info.plist purpose strings, PrivacyInfo.xcprivacy, and Android permissions |
| `references/web-and-package-rules.toon` | verifying lockfiles, env templates, semver, CI workflows, and security headers |
| `references/verdict-contract.toon` | issuing BLOCKED vs CLEAR verdicts and declaring scan limitations |

## Done

- Applicable manifest, lockfile, web, and privacy scripts ran with zero unresolved `BLOCKED` findings.
- Rollback steps and manual reviewer items (demo account, screenshots, store listing) are explicitly listed.
- No production deployment or store upload ran without explicit user approval.
