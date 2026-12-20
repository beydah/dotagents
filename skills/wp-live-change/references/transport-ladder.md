# Transport ladder: how to reach a live value

Read before the first read or write of a run. Pick the highest rung that can do the job, try rungs
in order, and record `transport` and `transport_reason` (rung tried, HTTP status, why it failed) in
the report. The choice is made per run: when a block disappears, the ladder floats back up on its own.
Never hard-code "always use rung 3".

## Rungs

| # | Rung | Reaches | Limits |
|---|---|---|---|
| 1a | REST + application password (`Authorization: Basic`) from a script | Posts, pages, CPTs, registered meta (`_elementor_data` when registered), ACF via `acf` key, media | Only options registered with `register_setting`; theme options, cache plugin settings and WPCode snippets are not in REST. A WAF may reject the `Basic` header or script user agents |
| 1b | GraphQL (`POST /graphql`) | Public reads anonymously; title/status/slug/taxonomies with auth | Cannot write ACF; if the WAF blocks `Basic`, GraphQL auth fails the same way |
| 1c | REST + cookie + `X-WP-Nonce` from the user's logged-in browser tab | Everything REST exposes, ACF included | Needs the user's session; no password is typed by the agent |
| 2 | Admin UI in the browser (WPCode editor, Elementor editor, plugin settings) | Anything an admin screen can save | Slow; SPA screens can show a value that never reached the server (see verification) |
| 3 | One-shot guarded PHP snippet (`scripts/guarded_snippet.py`), deleted after the run | Options and meta no screen exposes, bulk fixes inside WordPress | Highest blast radius; needs approval, a backup and immediate removal |
| 4 | Ask the user: hosting panel, file manager, FTP, WP-CLI on the server | Files (`mu-plugins/`, `.htaccess`), database, server cache | The user performs it; the agent prepares the file and the steps |

GraphQL is a sidestep for public reads and simple fields, not a cure for a blocked `Basic` header.

## Rules

1. Do not skip rungs. Try 1a before 1b/1c, and 1c before 2. Record each failed attempt once; do
   not hammer a rung (repeated failures can get the office IP blocked).
2. Rungs 1c, 2 and 4 need the user: in an unattended run, stop with `needs_review` and one sentence
   saying what the user must do ("open a wp-admin tab and log in").
3. Never type passwords, scrape login forms or read browser password stores. An application password
   only works for REST; it does not open wp-admin.
4. Missing data stays missing: if no rung can read a field, mark it empty, never estimate it.
5. Requests to a live site are serial, at least 1 s apart, with a browser-like User-Agent where the
   host filters script agents. Stop on 403/406/429 and report it.

## Discover first

`python scripts/wp_surface.py --site <origin> --graphql --json` (anonymous) shows the REST
namespaces (which plugins expose routes), cache headers and optimizer fingerprints. Do not assume a
route exists; `rest_no_route` (404) on a custom post type means rung 2 for that object, not a bug.

## Rung 1c procedure (cookie + nonce)

1. List open tabs; reuse the user's wp-admin tab instead of opening a new one.
2. Read the nonce in the page: `window.wpApiSettings && wpApiSettings.nonce`; if undefined, open a
   screen that loads the REST script (`post-new.php`) or fetch `admin-ajax.php?action=rest-nonce`.
   The nonce is a credential: never log, store or show it.
3. Read before: `fetch('/wp-json/wp/v2/<type>/<id>?context=edit&_fields=id,slug,status,acf,meta',
   {credentials: 'same-origin', headers: {'X-WP-Nonce': nonce}})`; save the before-copy.
4. Write only the changed field: `POST` with `Content-Type: application/json`, the same headers and
   `credentials: 'same-origin'`. Send `status` only when publishing is the approved change. ACF goes
   inside `{"acf": {...}}` unless the site registers top-level REST fields.
5. Read again with a fresh GET and compare byte for byte. A 200 on the write is not proof: REST can
   accept a field and silently drop it.
6. Bulk work: one record end to end first (steps 3-5), then the rest.

## Rung 4 handoff

Prepare the file (`templates/mu-plugin.php`, `.htaccess` block, SQL) in `outputs/`, give the user the
exact destination path, the before-copy instruction ("download the current file first") and the
read-back the agent will run afterwards.
