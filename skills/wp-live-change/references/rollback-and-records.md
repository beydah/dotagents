# Backups, changelog and rollback

Read before the first write and when closing a run.

## Before-copy per channel

| Channel | What to save | How |
|---|---|---|
| REST resource | `GET ...?context=edit` JSON of the record | `change_record.py backup --url ... --auth-env USER_VAR:PASS_VAR --label <x> --write` |
| WPCode snippet | live editor content (not the repo copy - they drift) | copy from the editor, `change_record.py backup --from-file` |
| Elementor document | `_elementor_data` JSON or the revision id the save creates | REST GET or `get_document_config` result |
| Plugin/theme setting | old value as text or a screenshot | in `change-plan.toon` `before` |
| One-shot snippet | `$result['before']` in its JSON output | save the response |
| Server file (rung 4) | the current file downloaded by the user | ask before the upload |

Backups go to the skill's `state/backups/<date>/` (git-ignored) or the project's backup folder named in
LOCAL.md. They may contain personal data: never commit them, never quote them in full. Never delete or
overwrite an existing backup.

## Changelog line

Every live write gets one line in the project's changelog or delivery log (path in LOCAL.md), newest
first: `change_record.py log --target ... --channel ... --change ... --before <sha> --after <sha>
--evidence ... --rollback ... --file <log> --write`. A role memory line, if the project keeps one,
points at it.

## Rollback

Rollback is putting the before-copy back through the same channel, then the same read-back:

- Runtime filter snippet: deactivate the snippet.
- REST field: POST the saved value, re-read.
- WPCode: paste the saved live content, hash check, purge.
- Elementor: restore the revision or POST the saved `_elementor_data`, clear the element cache.
- Setting: set the old value, full navigation away and back, anonymous check.
- mu-plugin/server file: the user deletes or restores the file.

Roll back at once when read-back does not show the expected value, a critical flow (menu, form,
search, checkout, slider) breaks, or broken assets appear. Do not try the same write a second time;
find the cause first. Partially working optimizations are harder to diagnose than none.

## Final report

Four separate parts: what changed (target, channel, transport and reason), evidence (before/after
hashes, read-back output, breakpoints, cache steps), open items (anything not run or not verified,
stated plainly), rollback (one exact line). Fill `templates/verification-report.toon` for reusable
records.

## Evidence discipline

- A reason written in a code comment is a hypothesis until measured.
- "It does not show" has at least three causes (not written, cached, not rendered); design the check
  to tell them apart (cache headers, signature in raw HTML, REST value).
- Source verified and live verified are different claims; report them separately.
