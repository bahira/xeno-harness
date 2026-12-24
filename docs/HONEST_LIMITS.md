# Honest limits

Written 2026-12-24, at v0.1.0 publication. These are the known gaps a reader
should weigh before citing anything from this repo.

## Scope of verification

- **Coverage is 6 gates.** They exercise 3 repositories by gate (`xeno`,
  `xeno-audit-cli`, `xeno-lang`; `xeno` twice over in quick). The other 88
  catalogued repos have pinned provenance only, no executable gate. No claim
  is made that the un-gated repos build, pass their tests, or are reproducible.
- **The harness is a control plane, not a proof.** It does not re-derive any
  XENO result: every assertion is a regex/exit-code check on a script that
  already existed in the target repo (or a schema check in `claims.py` that
  mirrors `tests/test_bench_regression.py`). If those scripts are wrong, the
  gates pass wrongly.
- **Timings are not asserted.** The two offline bench gates check bit-exactness
  / parity (`0 misses`, `0 parity failures`) and exit codes. Speedups printed
  in logs are noise to the harness; do not read a gate PASS as a performance
  claim.
- **The four existing bench harnesses were not consolidated.** Prior notes
  (`xeno/docs/ANALYSIS_SWARM_2026-12-16.md`) proposed merging four bench
  harnesses into one; this repo only wraps existing entry points and leaves
  consolidation as deferred work.
- **`full` profile adds nothing over `offline` today.** No network/model gates
  exist yet (e.g. `xeno-llamacpp` PPL needs a GGUF; `xeno-bench/bench_py.py`
  needs `xenocodec` on `PYTHONPATH`; GPU/CUDA gates are out of scope for a
  pure-CPU harness). The `network` requirement mechanism exists and is tested
  in selftest but has no production user yet.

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
- **Local evidence ran against local checkouts, not all at pinned SHAs.**
  `pin_match` is `false` in the committed local receipts for `xeno-audit-cli`
  (local `6e5194547a` vs pin `0a4d83963e`) and `xeno-lang` (local `b86e349bb8`
  vs pin `9a1173f014`); `xeno` matched the pin (`4abebbd9c1`). The committed CI
  receipt `receipts/ci-quick-2026-12-24.json` (Ubuntu, Python 3.12.16) ran the
  four `quick` gates at the pinned SHAs with `pin_match: true` for all three
  repos. The two compiled `offline` gates were only run locally on Windows
  against `xeno` at its pin and the drifted local `xeno-lang`; they have not
  been run at pinned SHAs on Linux. Other local checkouts found by `doctor`
  showed drift and were not investigated.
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
  3.10.4, MinGW gcc 15.2.0, git bash at `C:\WINDOWS\system32\bash.exe`,
  pytest/numpy/torch importable, `gh` authenticated as `bahira`.
- `python -m unittest` ran 14 tests; `selftest` ran 26 checks; both are
  hermetic (no network, no external repos, no compiler required).
- Online registry commands (`tools/refresh_registry.py` without `--snapshot`,
  and `drift --online`) were not exercised end-to-end in this session; the
  snapshot JSON was taken separately and fed via `--snapshot`. Treat online
  mode as untested code until a run is recorded.
- Not verified in this session: macOS, Linux execution of the compiled gates,
  Python 3.13+, and install via `pip install -e .` (the console-script entry
  point is declared but was not exercised locally; `python -m xeno_harness`
  was used). CI covers Ubuntu 26.04 py3.12 and Windows py3.9/py3.12 for
  selftest + unit tests, and Ubuntu 26.04 py3.12 for the `quick` profile.
