# Elementor data: writing widgets without overwriting the wrong one

Read when the change lives in `_elementor_data` (page builder JSON) or in a theme-builder template.

## Identify by signature, not by position

The real danger is writing into the wrong widget: a page with three HTML widgets, chosen by index,
can get a script pasted over its styles with no visible error. Identify every widget by its content
signature: `scripts/snippet_tool.py hash` gives `hash32` (DJB2-xor over LF-joined, right-stripped
lines; cross-check vector `"Gżira şehir — test"` -> `e638d8cf`). If the JS and Python versions do not
agree on the vector, stop.

## Two write methods

**Anchored patch (default when live drifted from the repo).** Parse `_elementor_data`, walk the tree,
search the exact anchor string inside the widget setting, count matches. If the count differs from
the expectation, stop. Write, read back, check that the old string is gone and the new one is present.
Raw string patches on the serialized JSON fail: live data carries `\r\n`, `\uXXXX` escapes and escaped
slashes, so a plain search finds nothing. Walk the tree.

**Whole-widget replacement (only with a two-sided signature gate).** Compute the signature of the repo
content in the editor page before writing; if it differs from the expected one, do not call
`setSetting`. After saving, read the live value and compare the signature again. Whichever method is
the project default is a recorded user decision (LOCAL.md); do not assume it.

## Channels, in ladder order

1. REST: `GET /wp-json/wp/v2/pages/<id>?context=edit&_fields=meta` and `POST {"meta": {"_elementor_data": ...}}`
   when the meta key is registered. Change one node by widget id, keep the rest byte-identical.
2. Elementor editor API in the logged-in tab (`/wp-admin/post.php?post=<id>&action=elementor`): walk
   `elementor.elements`, `model.setSetting(...)`, then `$e.run('document/save/update')`. Works for
   theme-builder templates whose post type has no REST route.
3. When the editor hangs on load: fetch the editor HTML for the Elementor AJAX nonce, then
   `POST admin-ajax.php` with `action=elementor_ajax`, `editor_post_id=<id>` and actions
   `get_document_config` (read the tree) and `save_builder` (write). Missing `editor_post_id` is a PHP
   fatal. This creates a revision you can roll back to.

Browser requests may hang yet still save. Before any retry, re-read the document, or the widget is
written twice.

## After writing

1. Elementor's element cache is separate from the page cache: a REST write to `_elementor_data` does
   not invalidate it. Clear it (Elementor > Tools > Clear Files & Data, or `elementor_clear_cache` via
   AJAX with the tools page's `data-nonce`). The editor's `save_builder` path clears it by itself.
2. Regenerating Elementor CSS changes asset URLs: purge the page cache after it.
3. Verify anonymously with a cache buster; check that untouched widgets kept their signatures.

## Report per widget

Document id and type, widget id, anchor count before, signature before and after, read-back result,
cache steps, rollback (backup JSON or the Elementor revision id).
