# MEMORY - `01_product-manager`

Append-only log. Add new entries at the bottom; never edit or delete existing ones.

Entry format:

```
## YYYY-MM-DD - short title
- Decision or fact:
- Why:
- Follow-up:
```

## 2026-12-05 - role created
- Decision or fact: role folder created from the dotagents kit (0.1.0).
- Why: give this role persistent rules, knowledge, memory and tasks.
- Follow-up: run `/welcome 01_product-manager` to fill `KNOWLEDGE.md` from the project.
