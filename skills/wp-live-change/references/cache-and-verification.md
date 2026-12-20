# Cache purge and verification

Read before purging caches or declaring a change done. Most "it did not work" reports on these
stacks are cache or verification mistakes, not code mistakes.

## Purge order (LiteSpeed and similar optimizers)

1. CSS/JS optimizer files, 2. unique/critical CSS (UCSS/CCSS), 3. page cache, 4. front page and
other listed pages if "purge all" skips them.

The reverse order caches HTML that points at combined files which are deleted a moment later: every
visitor gets 404 on CSS/JS and the site renders unstyled or throws `X is not defined`. "Purge All"
alone does not clear critical/unique CSS. Elementor's regenerate-CSS has the same trap.

After the purge, wait ~10 s, then warm the critical pages serially (the project's warm command or
`readback_check.py` over the key URLs). Warming before the purge finishes re-caches stale HTML. An edge
cache in front of the host (headers such as `x-gws-cache`, `cf-cache-status`) may not be purgeable from
WordPress: expect stale HTML for up to its `s-maxage` and say so.

## Anonymous read-back

Verify through a channel other than the one you wrote with, and as a visitor:

- `python scripts/readback_check.py --url <page> --expect '<signature>' --assets --mobile --json`.
  `--assets` catches the purge-order 404s; `--mobile` catches a separate mobile cache copy.
- A logged-in session bypasses page cache, guest mode and optimization, so it shows a misleadingly
  clean page. It is never the only evidence.
- Every filter or snippet leaves one searchable mark (an id, attribute or meta tag); a change without a
  mark cannot be verified. Removal is verified the same way (`--absent`).
- SPA settings screens (React admin pages): after Save, navigate away fully and come back before
  reading the value; the DOM can show a value that was never stored.
- WordPress `confirm()` dialogs can be dismissed silently by browser tools: treat the action as not
  done until a reload shows it.
- Browser measurements (`getComputedStyle`, `getBoundingClientRect`) are stale when the pane is not
  painting. Prove painting first with a `requestAnimationFrame` heartbeat; style-sheet inventories, DOM
  classes and fetch status codes do not depend on painting.
- Visual changes: check mobile (375), tablet (768) and desktop; reset viewport emulation afterwards.

## Optimizer traps

- **JS combine and script order.** When combining breaks dependency order (`elementorFrontendConfig`,
  `wp`, `elementorModules is not defined`), per-file excludes only move the break to the next pair. The
  durable fix is switching JS combine off (minify can stay). `wp_surface.py` reports
  `script_order_risk` when combined JS is served.
- **Guest mode** is a separate cache path for first-time visitors that ignores page-optimization
  excludes; check it when a script-order error survives the excludes.
- **HTML filters that silently do nothing.** An output-buffer filter can be correct and still match
  nothing, because the optimizer rewrites the HTML after the buffer flushes (`data-src`,
  `data-lazyloaded`, `type="litespeed/javascript"` appear later). Separate the three failures: never ran,
  ran but matched nothing, ran and was overwritten. Prefer the plugin's own lever (exclude lists,
  `data-no-lazy`) over racing it with regex.
- **Device-dependent PHP output.** Code that returns early on `wp_is_mobile()` bakes whichever device
  came first into the shared page cache. Print the markup always and switch visibility with CSS.
- **Deferred scripts.** With defer, `DOMContentLoaded` may already have fired; check
  `document.readyState` before adding the listener.
- **Date-bound output** (offers, deadlines) is filtered at render time and the cache TTL is shortened
  to the deadline, or stale HTML keeps advertising expired offers.
- **SEO plugin scores** do not update on REST writes; they recalculate in the editor.

## Done means

Read-back passed from an anonymous channel, no broken assets, breakpoints checked for visual changes,
caches purged in order and warmed, and the report says what was not checked.
