# Changelog

## 0.2.0 — 2026-12-11

- Route prune (breaking): removed `lock_re_audit` (POST /v1/re-audit,
  hidden from sale and discovery). Five priced routes remain: audit,
  approval-check, contract-check, contract-watch, approval-watch.
- Schemas regenerated verbatim from the service discovery module for
  all five routes.
