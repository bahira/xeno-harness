# Changelog

All notable changes to `xeno-harness` are documented here.

## Unreleased

- Registry refreshed from GitHub on 2026-12-24 (93 repos: `xeno-olap-wasm`
  added; 7 pins moved to their default-branch heads) and the three local
  receipts (`quick` 7/7, `offline` 57/57, `full-heavy` 2/2) regenerated and
  re-verified against it. `drift --online` can still report movement right
  after: the registry is a snapshot, not a claim of latest.

- Registry pins refreshed from GitHub on 2026-12-24 (`xeno-arch` `ea8c652`,
  `xeno-jepa` `e7bf726`, then `experiments` `c3c48f2` and the new satellite
  `xeno-codex`); `xeno-harness` itself is excluded from the registry so the
  harness never pins itself.
- 8 new gates (59 total; `quick` 7, `offline` 57, `full` 59): 6 `xeno-jepa`
  CPU gates (native JEPA scalar/AVX2, XPv4 world memory, native dispatch,
  Lie transport/rollout, Procrustes invariance) and 2 `xeno-arch` gates
  (Plato's Key selftest, pure pytest). `quick` now includes the stdlib Plato
  selftest.
- `tools/cc_run.py` accepts several C sources (for `core/xeno_jepa.c` +
  `tests/test_jepa_native.c`).
- Cross-model Plato experiment on the real `xeno_mini.xeno` embeddings vs the
  cached `Qwen2.5-0.5B-Instruct` donor: `.plato` v1 CRC/tamper OK, Top-10
  `3.171%` vs raw control `0.244%` (the `95.1%` Jeeves↔LFM3 figure does not
  transfer to this pair).
- `tools/plato_hub.py`: multi-donor Plato bridge hub. Fits one rectangular
  Procrustes key from a source embedding space to every donor, saves `.plato`
  v1 keys and evaluates adjoint retrieval in each donor bank from one command;
  donors are read from the local Hugging Face cache.
- `tools/xeno_mini_cpu.py`: NumPy CPU reader/decoder for `XENOV1`
  checkpoints from `xeno-arch`'s CUDA inference engine (B243 ternary GEMV,
  INT8 activation quantization, KV attention, B9 GELU, tied LM head),
  with `--selftest` and optional GPT-2 detokenization. `--xvm-rr K` emulates
  the XVM round-robin pool on CPU: K streams share one read-only weight bank
  with per-worker KV caches, and it reports aggregate/per-worker tok/s and
  `all_match` (no VRAM claim on CPU). Verified on the user-provided
  `xeno_mini.xeno` (coherent TinyStories-style generation); it is not claimed
  bit-identical to the CUDA engine.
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
