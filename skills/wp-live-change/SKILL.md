---
name: wp-live-change
description: Changes a live WordPress site safely without staging - WPCode snippets, Elementor page data, REST writes (posts, meta, ACF), plugin and theme settings (LiteSpeed, SEO, page builder), mu-plugins handed to the owner and cache purges. Every change follows discover -> before-copy -> one change -> independent anonymous read-back -> changelog line -> rollback ready, and reaches the site through a transport ladder (REST/GraphQL/cookie+nonce -> admin UI in the browser -> one-shot guarded PHP snippet removed afterwards -> ask the user for panel/FTP). Use for "change this setting on the live site", "add this to WPCode", "update the snippet", "deploy to WordPress", "push the Elementor package", "write this ACF field", "purge the cache", "fix the JS/CSS error on the site", "why does my filter do nothing", or any production WordPress write. Not for writing or judging content (content-loop) or read-only audits (search-audit, site-check-up). A project-level LOCAL.md holds site URLs, IDs and tools and overrides this file.
version: 1
---

# wp-live-change

Live WordPress, one copy, real visitors. Every change is designed to be reversible before it is
made, and is not done until an independent anonymous read-back shows it.

## When to use

- Settings of plugins or the theme (cache/optimizer, SEO, page builder), WPCode snippets (PHP/JS/CSS),
  Elementor widgets and theme-builder templates, REST fields (post meta, ACF, status), media
  replacements, cache purges, mu-plugins and `.htaccess` blocks prepared for the owner.
- Debugging a live effect: script-order errors after optimization, a filter that "does nothing",
  stale or device-dependent cached HTML.

Not for: writing or scoring content (`content-loop`), read-only SEO or health audits (`search-audit`,
`site-check-up`), server or hosting incidents (`ops-triage`).

## Local override

Read `LOCAL.md` next to this file first; it wins on conflict. It holds what this file never names: site
URLs and admin path, document/snippet IDs and names, project tools that replace the generic scripts,
measured transport state (which rung works today), cache stack and settings decisions, changelog path,
role memory to update, and site-specific traps.

## Inputs

- The request and the target (site, object kind, id or name, field).
- Access the user provides: an application password in env vars (names only), a logged-in wp-admin
  tab, or the user's own hands for panel/FTP work.
- The repo source of truth when there is one (`src/wpcode/`, `src/elementor/`).

## Workflow

1. **Discover.** See the current state with evidence (anonymous HTML, REST read, editor content), never
   from memory: `python scripts/wp_surface.py --site <origin> --json`. Note dependencies on other
   settings; a dependency is reported as its own decision, not resolved mid-chain.
2. **Plan one change.** Fill `templates/change-plan.toon`: target, channel and why, expected signature,
   rollback. One setting, snippet or widget per run, so a regression has one cause. Get the user's
   approval for this write; an earlier approval does not cover the next one.
3. **Before-copy.** `python scripts/change_record.py backup ... --write` (or the editor copy). No
   before-copy, no write. Read `references/rollback-and-records.toon`.
4. **Reach the target** through the transport ladder, highest working rung first, recording
   `transport` and `transport_reason`. Read `references/transport-ladder.toon`. Snippets, one-shot PHP and
   mu-plugins: `references/wpcode-and-php.toon`. Elementor data: `references/elementor-data.toon`.
5. **Purge and read back.** Purge in order (optimizer CSS/JS -> UCSS/CCSS -> page cache), warm, then
   verify anonymously: `python scripts/readback_check.py --url <page> --expect '<signature>' --assets
   --mobile --json`. Visual changes: mobile, tablet, desktop. Read `references/cache-and-verification.toon`.
6. **Decide.** Read-back passes -> record. Read-back fails or a critical flow breaks -> roll back at
   once with the before-copy, verify the rollback, report. Do not retry the same write blindly.
7. **Record.** One changelog line (`change_record.py log ... --write`), plus the role memory line if
   the project keeps one. Fill `templates/verification-report.toon` when the record is reused.

## Output contract

The final message has four separate parts:

1. **Changed** - target, channel, transport and reason.
2. **Evidence** - before/after hashes or values, read-back output, breakpoints, cache steps.
3. **Open** - anything not run or not verified, said plainly (a command you could not run is not
   reported as passed).
4. **Rollback** - one exact line.

## Boundaries

- Each live write needs the user's explicit approval for that write; without it, stop after the dry run
  and report what would be done.
- The agent never types passwords, never logs in for the user and never prints or stores tokens,
  nonces, application passwords or `.env` values; it names variables only.
- No write without a before-copy; no "done" without an anonymous read-back.
- Guards that keep admin, AJAX, REST and cron requests out of output buffers are never loosened.
- One-shot PHP snippets are deleted right after their single run and their absence is verified.
- Stop on WAF responses (403/406/429): no retry loops, tell the user.

## Environment

- Browser rungs (1c, 2) use whatever browser control the environment offers, in the user's
  logged-in tab; with none, hand those rungs to the user.
- Sub-agents, if the environment offers them, may read pages, screenshots and diffs (cheapest
  capable model). Writes stay in the main agent.

## Files

| File | Job |
|---|---|
| `references/transport-ladder.toon` | Rungs, rules, discovery, cookie+nonce procedure, panel/FTP handoff |
| `references/wpcode-and-php.toon` | Lever choice, snippet review order, WPCode delivery with line patch, one-shot snippet, mu-plugins |
| `references/elementor-data.toon` | Signature identity, anchored patch vs gated replacement, editor and AJAX paths, element cache |
| `references/cache-and-verification.toon` | Purge order, warming, anonymous read-back, optimizer traps, done criteria |
| `references/rollback-and-records.toon` | Before-copy per channel, changelog line, rollback per channel, report, evidence discipline |
| `scripts/wp_surface.py` | Anonymous discovery: REST namespaces, cache headers, optimizer fingerprints, GraphQL probe |
| `scripts/change_record.py` | `backup` (REST or editor copy -> `outputs/backups/`), `log` (changelog line) |
| `scripts/readback_check.py` | Anonymous cache-busted read-back: expected/absent marks, broken assets, mobile copy |
| `scripts/snippet_tool.py` | `hash` (sha256/sha1/hash32), `patch`/`apply` line patches, `clashes` across PHP snippets |
| `scripts/guarded_snippet.py` | `generate` and `lint` the one-shot guarded PHP snippet; `render` the WPCode and mu-plugin templates |
| `templates/change-plan.toon` | Plan for one change: target, channel, before-copy, approval, rollback |
| `templates/verification-report.toon` | Evidence record: read-back, breakpoints, cache, changelog line, rollback |
| `templates/wpcode-snippet.toon` | New WPCode snippet: prefixed, guarded skeleton with a read-back signature (`render wpcode-snippet`) |
| `templates/guarded-snippet.toon` | Rung 3 only: one-shot wrapper (token, expiry, capability, run-once), filled by `generate` |
| `templates/mu-plugin.toon` | Rung 4 only: mu-plugin skeleton the owner uploads (`render mu-plugin`) |

All templates are TOON. The three PHP skeletons keep their code in a `php` field next to the
placeholders, delivery channel and rollback, so one record says how the file is used and undone;
`guarded_snippet.py` writes the filled `.php` into `outputs/`.

Selftests (offline, stdlib): each script with `--selftest --json` prints `{"status": "ok"}`; `tests/`
holds one pytest file per script. Scripts read only; they write local files only with `--write`
(to `outputs/`) and never write to the site. TOON templates are read through the sibling `welcome`
skill's codec; install both together.

## Outputs

`outputs/` holds TOON records first (filled change plan and verification report), before-copies in
`outputs/backups/` (git-ignored; may hold personal data) and generated `.php` files, which must stay
PHP because WordPress runs them.
