## {{YYYY-MM-DD}} - {{artifact_name}} build {{build_id}}

**Trigger:** {{scheduled rebuild | data change | template change | fix}}

### Changed

- {{what changed on the page}}

### Facts refreshed

| Fact | Before | After | Source |
|---|---|---|---|
| {{fact}} | {{old}} | {{new}} | {{source}} |

### Size and checks

- Size: {{before_bytes}} -> {{after_bytes}} bytes (budget {{max_bytes}})
- Verification checklist: {{passed | passed with notes | failed}}
- Diff summary: {{output of artifact_diff.py}}

### Publish

- Local file: {{path}}
- Published version: {{link_or_not_published}}
