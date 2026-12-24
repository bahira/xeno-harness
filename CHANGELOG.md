# Changelog

All notable changes to `xeno-harness` are documented here.

## 0.1.0 — 2026-12-24

Initial public release.

- Registry of 91 XENO-relevant `bahira` repos with tier, pinned default-branch
  SHA, archived flag, language, size and description (snapshot 2026-12-24);
  `tools/refresh_registry.py` rebuilds it from a GraphQL snapshot or via `gh`.
- 6 executable gates over existing proof scripts (`xeno`, `xeno-audit-cli`,
  `xeno-lang`) in `quick` / `offline` / `full` profiles; missing repos/tools
  skip with a reason; `network` gates require `--allow-network`.
- Canonical JSON SHA-256 receipts, `verify [--require-pass]`.
- CLI: `repos`, `gates`, `doctor`, `run`, `verify`, `drift [--online]`,
  `claims`, `selftest`.
- `tools/checkout_pinned.py` fetches profile repos at pinned SHAs.
- 14 stdlib unit tests, 26 hermetic selftest checks, GitHub Actions CI
  (selftest + unit tests on Ubuntu py3.12 and Windows py3.9/py3.12; pinned
  quick-profile run on Ubuntu; run 51585264009 green).
- Evidence receipts: `receipts/local-quick-2026-12-24.json` (4/4 PASS),
  `receipts/local-offline-2026-12-24.json` (6/6 PASS) and
  `receipts/ci-quick-2026-12-24.json` (CI artifact, Linux, quick at pinned
  SHAs, 4/4 PASS).
