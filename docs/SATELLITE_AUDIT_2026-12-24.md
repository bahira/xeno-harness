# Satellite, companion and papers audit — 2026-12-24

Deep audit of the non-core XENO repositories and of the paper corpus inside
`xeno`, at the SHAs pinned in `xeno_harness/registry/repos.json` (snapshot
2026-12-24). Every command below was executed on this machine (Windows 10,
Python 3.10.4, MinGW gcc 15.2.0, Node 24.13.0) from a pinned checkout under
`repos/`; build outputs went to `%TEMP%`, never into the checkout.

Rule applied throughout: **only deterministic headlines are asserted** (ratios,
exact matches, counts, `memcmp=OK`, certificates). Throughput, speedups, wall
times and RAM figures are machine-dependent and are never part of a gate
expectation.

## 1. New executable gates (v0.2.0)

53 gates were added on top of the original 6 (59 total; `quick` = 7,
`offline` = 57, `full` = 59). Highlights:

| Family | Gate(s) | What is asserted |
|---|---|---|
| papers | `xeno.papers_audit`, `xeno-papers.audit` | MD/PDF pairing, PDF header/trailer/size, notebook code cells compile (29 notebooks / 232 cells in `xeno`, 1 / 6 in `xeno-papers`) |
| paper algorithms | `xeno.heston_pricing`, `xeno.schrodinger_flow`, `xeno.mppi_pendulum`, `xeno.ds41_jewels`, `xeno.certified_gate_demo` | pinned numeric outputs of Heston pricing, Schrödinger-flow pruning, MPPI closed loop, DS4.1 jewels, pairwise certificate |
| codex re-runs | 5 × `xeno-codex-v8-repro.*` | entropy-OT W2 chain, QUBO optima + exact match, path-integral amplitudes + visibility, diffusion Cv peak, hyperbolic Top-1 + geodesic error |
| exact-search lab | 5 × `xen0.*` + `xen0.lab_all` (full) | core selftest, M2–M5 certificates, full 7-module lab |
| companions | `omega-inference.unittest`, `omega-inference.microbench_reads`, `kernel-forge.pytest`, 3 × `brainlab.*`, 3 × `experiments.*`, `browser-bot.units` | 27 + 31 + 29 + 12 unit tests, read-count regression guard, feed/link/marginal consistency, certified-gate demo |
| satellites | `xeno-dna.trinity`, `xeno-moe.zerocopy`, `xeno-quantum.top20`, `xeno-gwt-swarm-d64.irls`, `xeno-selfspec.unified4k`, `SpearVM.encoding`, 9 × `xeno-prototypes.*`, `xen0.*`, `xeno-bench.js_codec`, `xeno-showcase.validate` | DNA round-trip, MoE Top-2 exactness, 20/20 quantum miracles, IRLS/GWT, Unified-4K ratios, instruction encoding, prototype ratios, node codec ratio |

`quick` stays dependency-free (Python only); node/numpy/pytest/gcc gates are in
`offline`, and gates measured in minutes are in `full`.

## 2. Per-repository findings

### Verified and gated

| Repo | Pin | Command (cwd = repo) | Observed deterministic headline |
|---|---|---|---|
| `xeno` | `4abebbd` | `scripts/xeno_heston_pricing.py` | `Asian = 2.800928  Barrier = 3.021362  Vanilla = 4.192338`, `HESTON PRICING SANITY GATE: PASS` |
| `xeno` | `4abebbd` | `scripts/xeno_schrodinger_flow.py` | `N=65536 D=16 chunks=4096`, `0.250 10511.19 10511.19`, same at D=64 |
| `xeno` | `4abebbd` | `scripts/xeno_mppi_pendulum.py` | `closed loop 50 steps: theta +2.350 -> -1.665 rad`; pruned == brute to ~1e-15 |
| `xeno` | `4abebbd` | `-m pytest -q tests/test_ds41_jewels.py` | `10 passed` |
| `xeno` | `4abebbd` | `scripts/certified_gate.py --demo` | `pure noise certificate=UNCERTIFIED` |
| `xeno` | `4abebbd` | `-m xeno_harness papers` equivalent | 44 PDFs valid, 7 MD/PDF pairs, 29 notebooks, 232 code cells, 0 problems |
| `xeno-papers` | `ef66b95` | papers audit | 4 top-level Markdown, 1 notebook, 6 code cells, 0 problems |
| `xeno-codex-v8-repro` | `c8466e1` | 5 C programs (see `tools/cc_run.py`) | `W2_eps=55.5882 … 1.2832`; `E_min=-18.832984 (0x103c10) EXACT_MATCH … -38.971696 (0xe132efb87d)`; `I=200904.03 … I=2.00 … V=0.999980`; `Cv=5.533`; `Top1 Exact=8/8 … Geodesic Error=1.04e-03` |
| `xen0` | `beea574` | `node xpv4-core.js`, `xen0-lab/{m2,m3,m4,m5}.js` | `[selftest] PASS`, M2/M3/M4/M5 `PASS` |
| `xeno-bench` | `08cd8b1` | `node bench_js.mjs` | `XENO T1 577 KiB … exact`, `disk: 577 KiB vs 768 KiB (75.1%)` |
| `browser-bot-mcp` | `f3da097` | `node --test test/units.test.mjs` | `pass 10`, `fail 0` |
| `xeno-showcase` | `5976713` | validator body from `validate.yml` | `All required files and local links resolve.` |
| `omega-inference` | `ecfa825` | `PYTHONPATH=src python -m unittest discover -s tests` | `Ran 27 tests … OK` |
| `omega-inference` | `ecfa825` | `core_microbench.py --baseline … --check` | `vs baseline:` with no `REGRESSED` |
| `kernel-forge` | `b637ce8` | `python -m pytest -q` | `31 passed` (README badges are stale: 20/20, 22/22) |
| `brainlab` | `0313831` | `gate.py --demo`, `tests_xpv4.py`, 3 gate test files | `UNCERTIFIED` for noise, `ALL CHECKS PASS`, `29 passed` |
| `experiments` | `8995b7c` (pinned; the local clone is `d495a7b`, dirty) | `docs/check_feed.py`, `docs/marginals.py`, `-m pytest -q tests` | `feed ok: 114 experiments, 10 domains, 3 agents`, `all marginals consistent over 114`, `12 passed` |
| `xeno-dna` | `658b631` | `trinity.c` | `40/40 mutations healed`, `ALL WORLDS PASSED … (RC=0)` (21 s) |
| `xeno-moe` | `11f50cd` | `zerocopy_moe.c` | `Top2_Match=2/2 EXACT`; the printed speedup is not asserted (0.73–0.79× in these runs, a loss) |
| `xeno-quantum` | `8a3aa5d` | `top20.c` | `20/20 MIRACLES COMPLETE … EXIT RC = 0` |
| `xeno-gwt-swarm-d64` | `57701fb` | `xp_gwt_swarm.c` | `cos(R, R_true)=0.99997`, `workspace(4 loops)=0.7626`, `RESULT: PASS` |
| `xeno-selfspec` | `f5ecd59` | `unified4k_selfspec.c` | `Ratio=66.66% … Ratio=43.23% … memcmp=OK` |
| `xeno-prototypes` | `78b2431` | 9 of 10 `features/*.c` | ratios 75.05 %, 31.34 %, 93.8 %, 60.53 %, 10/10 recall, 73.00 %, 38.09 %, … (`#8` is POSIX-only) |
| `SpearVM` | `606e29d` | `gcc -O2 -mavx2 -static tests/test_encoding.c` | `=== TOUS PASS (0 echec(s)) ===` |
| `xeno-arch` | `ea8c652` | `tools/plato_donor_bridge.py --selftest`; pure pytest | `"top1_pct": 100.0` both directions, tamper rejected; `7 passed` |
| `xeno-jepa` | `e7bf726` | 6 CPU gates (C scalar/AVX2/world, dispatch, Lie/rollout, Procrustes) | JEPA oracle PASS, `99.61%` pruning exact, `97.7%`/`21.3%` rollout savings, invariance receipt |

### Inspected, not gated (with reason)

| Repo | Reason |
|---|---|
| `superspear` | no `node_modules`; test/verify scripts are TypeScript and need `tsx`/dependencies; the C99 exporter also needs `tsx`. Nothing runnable offline at the pin. |
| `SpearVM` (Python suite) | `spur_math` needs native `spur_kernels` + JIT DLLs; the kernel DLL builds, but the JIT DLL did not load in this checkout. Only the standalone C encoding test is gated. |
| `penspear` | `lab/full_audit.py` expects sibling `SpearVM` and `superspear` clones inside the repo plus scikit-learn; CI-only setup. |
| `pomerado` | needs `npm install`, Chromium and an OpenAI API key for browser/live tests. |
| `omarchy-xeno` | QML/Arch packaging and MCP launcher; no executable test in the pin. |
| `xeno-gpu` | CUDA/WebGPU kernels need a GPU; the CPU SIMT program needs a header from the `xeno` checkout, and the JS decoder has no fixture here. |
| `xeno-papers` (beyond audit) | its notebook cells need CUDA/Hugging Face downloads; only notebook syntax is gated. |
| `xeno-monetization-hub` | static HTML showcase; deployment needs a network token. |
| `TensorFold` | not fetched (185 MB); Apple Silicon/MLX or NVIDIA GPU, model downloads; its `bench-cpu` compiles AVX-512, which this i7-7660U does not support. |

## 3. Papers corpus inside `xeno`

- `papers/` at `4abebbd`: 10 top-level Markdown, 7 top-level PDF, 44 PDFs in
  total, 7 MD/PDF pairs, 3 Markdown-only whitepapers (`XENO_2765_WHITEPAPER_2026`,
  `XENO_SPEAR_v6`, `XENO_UNIFIED_THEORY_CODEX`), 29 notebooks with 232 code cells.
- Two basenames exist twice with **different bytes** (`XENOTRUEPAPER`, `XPv4`):
  the top-level copies are the larger originals, `papers/pdf/` holds the
  formatted versions. The formatting audit
  (`docs/PAPERS_FORMATTING_AUDIT_2026-12-20.md`) explicitly excluded those 7
  papers as already clean; the difference is intentional, so it is reported,
  not failed.
- Prior audits already in `xeno`: `PAPERS_MATH_JEWELS_AUDIT.md` (227 lines,
  Tier-1 jewels), `PAPERS_PDF_42_JEWELS_AUDIT.md` (42 PDFs + TOP10),
  `PAPERS_FORMATTING_AUDIT_2026-12-20.md` (21 flagged, 19 fixed, 19/19 verified
  no prose lost), `XENO_PAPERS_GAP_ANALYSIS.md` (per-paper A–E status and public
  repo map), `DOI_RECONCILIATION_2026-12-20.md` (three Zenodo values reconciled
  as concept/version records).
- Paper scripts that are now gates: Heston pricing, Schrödinger flow, MPPI,
  DS4.1 jewels, certified pairwise gate. The MPPI re-run rationale and the
  corrigendum context are in `docs/research/MPPI_RE-RUN_2026-12-20.md` and
  `papers/pdf/CORRIGENDUM-UPLOAD-2026-12-20.md`.

## 4. Honest limits

- Executed on Windows; the full offline profile was also run on WSL Ubuntu
  (40 PASS, 2 environment failures, 7 node skips in 570.23 s). At that point all
  20 C gates and prototype #8 passed on Linux, as did `run_bench_rope`.
  `bench_repro.sh` needed `--rebuild`; its three C suites then passed and only
  the Python suite failed (no torch in WSL). `brainlab.gate_demo` needs
  `omega-inference/src` on `PYTHONPATH` in WSL. Node gates were not run on Linux.
- `xen0.lab_all` and `xeno.mppi_pendulum` are full-profile gates because they
  are the heaviest (minutes under load); their results are recorded in the
  heavy receipt, not re-run on every change.
- OpenMP reductions make a few printed float diagnostics vary
  (`amp_err`, `rel_err`, speedups). Gates pin only values that were stable
  across runs.
- No claim in a paper was treated as true because it is in a paper: this audit
  gates scripts that recompute numbers, and lists paper-only claims as
  unverified.
