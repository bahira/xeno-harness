# Changelog

All notable changes to `xeno-harness` are documented here.

## Unreleased

- `tools/xeno_mini_cpu.py`: NumPy CPU reader/decoder for `XENOV1`
  checkpoints from `xeno-arch`'s CUDA inference engine (B243 ternary GEMV,
  INT8 activation quantization, KV attention, B9 GELU, tied LM head),
  with `--selftest` and optional GPT-2 detokenization. Verified on the
  user-provided `xeno_mini.xeno` (coherent TinyStories-style generation);
  it is not claimed bit-identical to the CUDA engine.
- `docs/REVERIFICATION_2026-12-24.md` + `docs/verification/2026-12-24/`:
  re-checks of previously unverified items with persisted raw logs (Linux C
  gates, POSIX bench harness, SpearVM suite, penspear gauntlet, pomerado,
  superspear, omarchy-xeno, xeno-gpu, editable install, Python 3.13, online
  registry/drift, XENOV1 integrity).
- Archived the v0.2.0 CI quick receipt (`receipts/ci-quick-v0.2-2026-12-24.json`,
  Ubuntu run 51605642918: 6/6 PASS in 0.356 s, all repos pinned).

## 0.2.0 - 2026-12-24

Satellite, companion and paper-corpus expansion.

- 45 new executable gates (51 total; `quick` 6, `offline` 49, `full` 51):
  papers corpus audit (`xeno`, `xeno-papers`), Heston pricing, Schroedinger
  flow, MPPI pendulum, DS4.1 jewels, certified pairwise gate, 6 xen0 modules,
  xeno-bench Node codec, browser-bot units, showcase link validator, 5
  xeno-codex-v8-repro C re-runs, omega-inference tests + read-count guard,
  kernel-forge, 3 brainlab gates, 3 experiments gates, xeno-dna, xeno-moe,
  xeno-quantum, xeno-gwt-swarm-d64, xeno-selfspec, SpearVM encoding and 9
  xeno-prototypes feature gates.
- `run --jobs N` runs selected gates concurrently; results keep selection
  order and the receipt records `jobs`.
- Per-gate `env` overrides, rendered with the same `{python}`/`{repo}`/
  `{harness}`/`{tmp}` templates as commands, and recorded in the result.
- `tools/cc_run.py`: compile-and-run helper for standalone C gate sources
  (builds in a private temp dir, adds Windows-only flags when needed).
- `papers` CLI command and `xeno_harness/papers.py`: MD/PDF pairing, PDF
  header/trailer/size sanity, duplicate-copy SHA-256 comparison and notebook
  code-cell compilation.
- `node` is detected as a tool; `tools/checkout_pinned.py --repo NAME` fetches
  or checks named repos.
- Animated/static SVG assets (`docs/assets/xeno-harness-{hero,dashboard,terminal}.svg`)
  embedded in the README: pipeline hero, verified dashboard, terminal excerpt.
- 20 stdlib unit tests and 29 hermetic selftest checks.
- Evidence receipts regenerated for v0.2.0: `local-quick` (6/6),
  `local-offline` (49/49, `--jobs 2`) and `local-full-heavy` (2/2); all
  SHA-256 hashes verify. The v0.1.0 receipts remain as historical evidence.

## 0.1.0 - 2026-12-24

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
