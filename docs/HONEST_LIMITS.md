# Honest limits

Written 2026-12-24, at v0.2.0 publication. These are the known gaps a reader
should weigh before citing anything from this repo.

## Scope of verification

- **Coverage is 51 gates over 20 repositories by gate** (`xeno`,
  `xeno-audit-cli`, `xeno-lang`, `xen0`, `xeno-bench`, `browser-bot-mcp`,
  `xeno-showcase`, `xeno-codex-v8-repro`, `omega-inference`, `kernel-forge`,
  `brainlab`, `experiments`, `xeno-dna`, `xeno-moe`, `xeno-quantum`,
  `xeno-gwt-swarm-d64`, `xeno-selfspec`, `xeno-prototypes`, `SpearVM`,
  `xeno-papers`). The other 71 catalogued repos have pinned provenance only,
  no executable gate. No claim is made that the un-gated repos build, pass
  their tests, or are reproducible.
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
  `bahira` profile repo is excluded. A relevant repo with an unrelated name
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
  which matches the pin (`4abebbd9c1`). The quick receipt is 6/6, the offline
  receipt 49/49 and the heavy receipt 2/2. The older v0.1 receipts remain
  historical: they had `pin_match: false` for `xeno-audit-cli` and
  `xeno-lang`, and the committed CI receipt
  `receipts/ci-quick-2026-12-24.json` (Ubuntu, Python 3.12.16) covered four
  quick gates at pinned SHAs.
- **The offline gates were not run on Linux.** They ran locally on Windows;
  a WSL gcc 13.3 cross-check compiled the five codex C programs only. Other
  local checkouts found by `doctor` showed drift and were not investigated.
- **Repo discovery is name-based** (directory name or `local_aliases`, with
  `origin` remote checked). Two clones of the same repo in different roots,
  or a clone under another name without an alias, are handled first-match /
  missed respectively.
- **Windows-first caveat.** The `xeno.bench_repro` gate was verified locally
  on Windows via `bench_repro.ps1` (26.7 s) and all four `quick` gates ran on
  Windows and Ubuntu. The POSIX branch (`bash bench_repro.sh`) was not run in
  this session; Linux CI covers the `quick` profile only.
- **`xeno-lang.run_bench_rope` portability is unverified** beyond the local
  Windows checkout layout; `run_bench.py` resolves a sibling `REPO` path and
  may need adjustment on other layouts.
- **License/consent.** The target repos are the same author's public repos;
  nothing is vendored here, only URLs, SHAs and short descriptions.
  Third-party citations inside those repos are out of scope for this harness.

## v0.2.0 expansion limits

- **Executed on Windows only.** All new gates ran on Windows 10 with Python
  3.10.4, MinGW gcc 15.2.0 and Node 24.13.0. A WSL Ubuntu gcc 13.3 cross-check
  compiled all five `xeno-codex-v8-repro` C programs without the Windows shim
  and reproduced the OT W2 chain, but no other Linux execution was recorded.
- **OpenMP reductions are not bit-stable.** Some printed float diagnostics
  (`amp_err`, `rel_err`, speedups) varied between runs; gates pin only values
  observed stable across runs (ratios, counts, exact matches, `memcmp=OK`).
- **9 of 10 prototypes.** `xeno-prototypes` #8 needs POSIX `mmap` and is not
  gated on Windows; the other nine are gated on their deterministic ratios.
- **SpearVM is only partially gated.** `tests/test_encoding.c` passes, but the
  Python suite needs native `spur_kernels` and JIT DLLs; the JIT DLL did not
  load from the pinned checkout.
- **Not gated, with reasons:** `penspear` (needs sibling SpearVM/superspear
  clones plus scikit-learn), `superspear` (TypeScript tests need `tsx` and npm
  dependencies), `pomerado` (npm install, Chromium, OpenAI key), `omarchy-xeno`
  (QML/Arch packaging), `xeno-gpu` (GPU; CPU SIMT needs a cross-repo header),
  `xeno-monetization-hub` (static site), `TensorFold` (185 MB, Apple
  Silicon/NVIDIA, AVX-512 CPU path unsupported by this CPU).
- **Heavy gates are machine-load dependent.** `xen0.lab_all` and
  `xeno.mppi_pendulum` took 20 s and 32 s on an idle 2C/4T laptop but several
  minutes under concurrent load; their timeouts are deliberately generous.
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
- Online registry commands (`tools/refresh_registry.py` without `--snapshot`,
  and `drift --online`) were not exercised end-to-end in this session; the
  snapshot JSON was taken separately and fed via `--snapshot`. Treat online
  mode as untested code until a run is recorded.
- Not verified in this session: macOS, Linux execution of the compiled/node
  gates (only the WSL compile cross-check above), Python 3.13+, and install via
  `pip install -e .` (the console-script entry point is declared but was not
  exercised locally; `python -m xeno_harness` was used). CI covers Ubuntu
  26.04 py3.12 and Windows py3.9/py3.12 for selftest + unit tests, and Ubuntu
  26.04 py3.12 for the `quick` profile.
