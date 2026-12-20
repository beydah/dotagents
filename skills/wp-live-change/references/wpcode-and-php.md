# WPCode snippets, one-shot PHP and mu-plugins

Read when the change is PHP, JS or CSS that runs on every request: WPCode snippets, a one-shot
guarded snippet (ladder rung 3) or an mu-plugin handed to the user (rung 4).

## Choosing the lever for a setting

1. Runtime filter in a snippet (`option_*`, `pre_option_*`, `theme_mod_*`): no database write; disabling
   the snippet is the full rollback. Preferred for settings.
2. The plugin's own setting or documented filter, when it exists (cache exclusions, `data-no-lazy`).
3. WP-CLI or REST when the value is registered and the user grants access.
4. Admin UI, with a screenshot or copy of the old value first.

## Review order for global snippets

Snippets run on every public request, so correctness beats speed.

1. Duplicate output: a filter hooked to several hooks may print the same `<style>`/`<script>` N times;
   use a static flag or enqueue once.
2. Network calls while rendering: none without a transient cache.
3. Hard-coded hosts: use `home_url()` and attachment helpers.
4. Early return: every filter returns at once when it has nothing to do (`is_admin()`, `wp_doing_ajax()`,
   `wp_doing_cron()`, `REST_REQUEST`, page conditions). Existing admin/AJAX/REST/feed guards on output
   buffers are never loosened: without them REST responses enter the buffer and automation breaks.
5. Micro-optimizations (merging regex passes) last: smallest gain, biggest regression risk.

Code rules: one project prefix for every global name, guarded with `function_exists`; never define the
same function in two snippets (WPCode evaluates snippets in one namespace - a clash is a fatal error and
WPCode deactivates the snippet); sanitize input (`sanitize_text_field`, `absint`) and escape output
(`esc_html`, `esc_attr`, `esc_url`). Start from `templates/wpcode-snippet.php`.

## Delivery to WPCode

WPCode has no REST route. Delivery is the admin editor (rung 2):

1. Local gate: project tests for the snippet contract, `php -l` if PHP CLI exists (say so if it does
   not), `python scripts/snippet_tool.py clashes src/wpcode/*.php --json` passes.
2. Open the snippet editor, read the live content and back it up
   (`scripts/change_record.py backup --from-file`). Compare hashes:
   `snippet_tool.py hash --file live.php --strip-php-open` vs the repo file. If live drifted from the
   repo's last deployed version, resolve the drift before patching.
3. Small change: build a line patch (`snippet_tool.py patch --base live.php --new repo.php`) and apply
   it in the editor through CodeMirror (`document.querySelector('.CodeMirror').CodeMirror`:
   `getValue()`, apply ops, `setValue()`, `save()`), then press Update. Large change: ask the user
   before pasting whole files. Never smuggle code through media uploads or chunked transfers.
4. Read back: reload the editor page, hash the textarea (`getValue()`), compare with `expected`.
   Confirm the snippet is still active - WPCode switches a snippet off after a PHP error.
5. Purge caches in the right order, then verify the effect anonymously (`references/cache-and-verification.md`).

A commit is not a deployment: repo and live are separate evidence layers and are verified separately.

## One-shot guarded snippet (rung 3)

For a change no REST route or screen reaches.

1. Write the body: read the before-state into `$result['before']`, change, read into `$result['after']`.
2. `python scripts/guarded_snippet.py generate --prefix <p> --body body.php --write --json`, then
   `lint` it; `risky_calls` need an explicit reason in the plan.
3. With approval, add it as a WPCode PHP snippet (or a temporary mu-plugin via the user), open the
   trigger URL once in the logged-in tab, save the JSON result as evidence.
4. Delete the snippet immediately, then prove it is gone: the trigger URL returns the normal page and
   `readback_check.py --absent <token>` passes. Record both in the changelog line.

## mu-plugins (rung 4)

Fill `templates/mu-plugin.php`, one concern per file. The user uploads it to `wp-content/mu-plugins/`
through the panel or FTP after downloading any existing file with the same name. Rollback is deleting
or renaming the file; mu-plugins cannot be deactivated in wp-admin.
