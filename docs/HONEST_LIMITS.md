# Honest limits

Written 2026-12-24, at v0.2.0 publication. These are the known gaps a reader
should weigh before citing anything from this repo.

## Scope of verification

- **Coverage is 59 gates over 22 repositories by gate** (`xeno`,
  `xeno-audit-cli`, `xeno-lang`, `xen0`, `xeno-bench`, `browser-bot-mcp`,
  `xeno-showcase`, `xeno-codex-v8-repro`, `omega-inference`, `kernel-forge`,
  `brainlab`, `experiments`, `xeno-dna`, `xeno-moe`, `xeno-quantum`,
  `xeno-gwt-swarm-d64`, `xeno-selfspec`, `xeno-prototypes`, `SpearVM`,
  `xeno-papers`, `xeno-arch`, `xeno-jepa`). The other 69 catalogued repos have
  pinned provenance only, no executable gate. No claim is made that the
  un-gated repos build, pass their tests, or are reproducible.
- **The harness is a control plane, not a proof.** It does not re-derive any
  XENO result: every assertion is a regex/exit-code check on a script that
  already existed in the target repo (or a schema check in `claims.py` that
  mirrors `tests/test_bench_regression.py`, and a structural papers audit in
  `papers.py` that mirrors the notebook-syntax rule). If those scripts are
  wrong, the gates pass wrongly.
- **Timings are not asserted.** Bench/numeric gates check bit-exactness,
  ratios, exact matches, parity or exit codes. Speedups, GB/s, MiB/s, ms and
  RSS printed in logs are noise to the harness; do not read a gate PASS as a
  performance claim.
- **The four existing bench harnesses were not consolidated.** Prior notes
  (`xeno/docs/ANALYSIS_SWARM_2026-12-16.md`) proposed merging four bench
  harnesses into one; this repo only wraps existing entry points and leaves
  consolidation as deferred work.
- **`full` adds two heavy gates over `offline`** (`xeno.mppi_pendulum`,
  `xen0.lab_all`) that take minutes. No network/model gates exist yet (e.g.
  `xeno-llamacpp` PPL needs a GGUF; `xeno-bench/bench_py.py` needs `xeno_py`
  on `PYTHONPATH`; GPU/CUDA gates are out of scope for a pure-CPU harness).
  The `network` requirement mechanism exists and is tested in selftest but
  has no production user yet.

## Registry limits

- **91 of 268 account repos selected by heuristic.** `tools/refresh_registry.py`
  picks repos whose name matches a prefix regex or whose description/topics
  match `XENO`, `XPv4`, `bit-exact lossless BF16`, `BF16 compression`. The
  `bahira` profile repo is excluded, as is `xeno-harness` itself (a harness
  must not pin itself). A relevant repo with an unrelated name
  and no XENO wording would be missed; a false positive would be included.
  Tiers are a hand-curated judgement in `tools/refresh_registry.py`, not an
  objective property.
- **Pinned SHAs are a snapshot** (default-branch `target.oid` from GitHub
  GraphQL on 2026-12-24), not "latest". Repos pushed after that date will show
  `drift` with `drift --online`. Archived repos (`xeno-kv`, `xeno-u`,
  `xnt-gpu`) are catalogued for provenance only.
- **Local evidence prefers pinned checkouts in v0.2.0.** The v0.2 receipts
  (`local-quick`, `local-offline`, `local-full-heavy`) were produced with
  `--repos-dir repos`, so every gate repo resolves to its pinned checkout
  except `xeno-lang`, which is not fetched there: the local clone is dirty and
  at `b86e349bb8` vs pin `9a1173f014`. `xeno` resolves to local `XENO-2765`,
  which matches the pin (`4abebbd9c1`). The quick receipt is 7/7, the offline
  receipt 57/57 and the heavy receipt 2/2. The older v0.1 receipts remain
  historical: they had `pin_match: false` for `xeno-audit-cli` and
  `xeno-lang`, and the committed CI receipt
  `receipts/ci-quick-2026-12-24.json` (Ubuntu, Python 3.12.16) covered four
  quick gates at pinned SHAs.
- **Linux re-verification (2026-12-24, logs in `docs/verification/2026-12-24/`).**
  All 20 C gates and prototype #8 passed under WSL Ubuntu (gcc 13.3); the full
  offline profile gave 40 PASS, 2 FAIL, 7 SKIP: the skips are the node gates
  (no node in WSL), `run_bench_rope` passed, and the two failures are
  environmental (`bench_repro.sh` needed `--rebuild`, then only its Python
  suite failed for missing torch; `brainlab.gate_demo` needed
  `omega-inference/src` on `PYTHONPATH`). See
  [`REVERIFICATION_2026-12-24.md`](REVERIFICATION_2026-12-24.md). Other local
  checkouts found by `doctor` showed drift and were not investigated.
- **Repo discovery is name-based** (directory name or `local_aliases`, with
  `origin` remote checked). Two clones of the same repo in different roots,
  or a clone under another name without an alias, are handled first-match /
  missed respectively.
- **POSIX `bench_repro.sh` was run on Linux.** With `--rebuild` the three C
  suites PASS with 0 misses; the Python suite needs `torch`, which WSL lacks.
  On Windows `bench_repro.ps1` passes all four suites, and all four `quick`
  gates ran on Windows and Ubuntu. Linux CI covers the `quick` profile only.
- **`xeno-lang.run_bench_rope` portability** was verified on Windows and on
  WSL Linux (168.57 s, `parity failures: 0`); it still depends on the sibling
  `REPO` checkout layout that `run_bench.py` expects.
- **License/consent.** The target repos are the same author's public repos;
  nothing is vendored here, only URLs, SHAs and short descriptions.
  Third-party citations inside those repos are out of scope for this harness.

## v0.2.0 expansion limits

- **Executed on Windows and Linux.** All new gates ran on Windows 10 with
  Python 3.10.4, MinGW gcc 15.2.0 and Node 24.13.0; the C gates, the numeric
  gates and `run_bench_rope` were re-run under WSL Ubuntu (gcc 13.3, Python
  3.12.3). Node gates could not run in WSL (no node), and macOS was not tested.
- **OpenMP reductions are not bit-stable.** Some printed float diagnostics
  (`amp_err`, `rel_err`, speedups) varied between runs; gates pin only values
  observed stable across runs (ratios, counts, exact matches, `memcmp=OK`).
- **9 of 10 prototypes are gated.** `xeno-prototypes` #8 is POSIX-only; it was
  verified on WSL Linux (`Accessed=200/2048 pages`, `memcmp=OK`) but has no
  Windows gate.
- **SpearVM is only partially gated.** `tests/test_encoding.c` passes. The full
  Python suite reached 540 passed / 9 skipped / 3 failed once the DLL directory
  was provided; the remaining failures are a subprocess without that directory
  and the absent external `qwen4_xnt` module.
- **Not gated, with re-verification status:** `penspear` (lab gauntlet PASS in
  a temp copy with sibling clones), `superspear` (`demo-compose` PASS; full TS
  suite needs npm), `pomerado` (2 offline TS checks PASS; browser/live tests
  need npm + Chromium + OpenAI key), `omarchy-xeno` (plugin validator PASS on
  Linux with jq), `xeno-gpu` (CPU SIMT + Node decoder PASS; CUDA/WebGPU needs a
  GPU), `xeno-monetization-hub` (static site), `TensorFold` (185 MB, Apple
  Silicon/NVIDIA, AVX-512 CPU path unsupported by this CPU).
- **`xeno-arch` / `xeno-jepa` are only partly verifiable here.**
  `xeno-jepa`'s six CPU gates pass on Windows through the harness (its own CI
  covers Ubuntu), and `xeno-arch`'s Plato selftest plus two pure pytest files
  pass. The wider `xeno-arch` suite needs AVX-512 and sibling packages; the XVM
  engine in the README image is CUDA-only.
- **Heavy gates are machine-load dependent.** `xen0.lab_all` and
  `xeno.mppi_pendulum` took 20 s and 32 s on an idle 2C/4T laptop but several
  minutes under concurrent load; their timeouts are deliberately generous.
- **XVM RR on CPU is a semantic emulation.** `--xvm-rr 8` shares one
  read-only weight bank across 8 streams with per-worker KV caches and reports
  `all_match=1`, but on CPU it has no VRAM saving and its aggregate throughput
  (21.42 tok/s) is below a single stream (33.14 tok/s); the GPU
  `2,519.9 agg tok/s` result is not comparable.
- **Plato cross-model retrieval is donor-pair specific.** A single
  rectangular Procrustes key from `xeno_mini` (640D) to Jeeves-95M (576D),
  Qwen2.5-0.5B (896D) and LFM2-350M (1024D) gives held-out Top-10 of
  `1.951%`, `3.537%` and `3.171%` respectively (raw controls `0.0-0.244%`);
  shared-bank Top-10 is `0.244-0.732%`. The README's `95.1%` Jeeves↔LFM3
  figure does not transfer to these pairs. Keys are CRC-checked and
  tamper-rejected, but they are not a substitute for running the donor model.
- **The papers audit is structural.** It checks PDF headers/trailers/sizes,
  Markdown/PDF pairing, duplicate-copy hashes and notebook syntax; it does not
  check that a paper's mathematics is correct.

## Receipt integrity

- SHA-256 receipts are tamper-evident, **not authenticated**: no signing keys,
  no transparency log, no trusted timestamp. Regenerating a receipt after
  changing its content yields a new valid-looking hash. Trust comes from
  publication channel and independent re-execution.
- A receipt records only output hashes, not full logs; a failed run's tail is
  truncated to 1200 chars.
- `dirty: true` means tracked files were modified in the target repo; results
  then apply to the working tree, not the pinned commit.

## Environment notes

- Local verification environment: Windows 10 (`Windows-10-10.0.19045`), Python
  3.10.4, MinGW gcc 15.2.0, Node 24.13.0, git bash at
  `C:\WINDOWS\system32\bash.exe`, pytest/numpy/torch importable, `gh`
  authenticated as `bahira`.
- `python -m unittest` ran 20 tests; `selftest` ran 29 checks; both are
  hermetic (no network, no external repos, no compiler required).
- Online registry commands were exercised end-to-end on 2026-12-24:
  `refresh_registry.py` (online GraphQL, 16.2 s) found 92 repos including
  `xeno-harness` itself; the harness is excluded so the registry remains at 91.
  `drift --online` reported 89 match / 2 drift (`xeno-arch`, `xeno-jepa`,
  since refreshed). Refresh the registry deliberately when pins should move.
- Not verified: macOS, GPU/CUDA execution, `TensorFold`, the full `SpearVM`
  suite, and node gates on Linux. Python 3.13 (20 tests OK, selftest 29/29)
  and `pip install -e .` were verified; the 3.14 launcher points to a missing
  interpreter. CI covers Ubuntu 26.04 py3.12 and Windows py3.9/py3.12 for
  selftest + unit tests, and Ubuntu 26.04 py3.12 for the `quick` profile.
