# Gate catalogue

Gates live in `xeno_harness/registry/gates.json` (`schema:
xeno-harness.gates.v1`) and are validated on every load by
`xeno_harness.registry.validate_registry` (unique ids, known repo, non-empty
profiles/cmd, compilable regexes, allowed `needs`/`platforms`, string `env`,
positive timeout).

## Fields

| Field | Meaning |
|---|---|
| `id` | unique gate id, `<repo>.<name>` |
| `repo` | key in `registry/repos.json` |
| `title`, `why` | one-line description and rationale |
| `source` | where the underlying proof lives |
| `cmd` | argv after `{python}`, `{repo}`, `{harness}`, `{tmp}` substitution |
| `cmd_windows` | optional Windows override (used for `bench_repro.ps1`) |
| `env` | optional environment overrides, rendered with the same placeholders |
| `expect.exit` | expected return code (default 0) |
| `expect.output_regex` | regex searched over combined stdout+stderr (MULTILINE) |
| `expect.output_not_regex` | regex that must not match |
| `timeout_s` | per-gate timeout (scaled by `--timeout-scale`) |
| `needs` | tools required before running; missing → `SKIP` |
| `platforms` | optional allow-list of `linux`, `darwin`, `win32` |
| `tags` | free-form labels for `--tag` |
| `profiles` | non-empty subset of `quick`, `offline`, `full` |

## Execution semantics

1. Selection: `--gate ID...` overrides `--profile`; otherwise all gates whose
   `profiles` contain the profile. `--repo`, `--tag` filter further.
2. Readiness: platform mismatch, missing repo checkout, or missing tool →
   `SKIP` with a reason. `network` is never considered present unless
   `--allow-network` is given.
3. Each gate runs with `cwd` = the repo checkout, a private `{tmp}` directory,
   `PYTHONUTF8=1`, and any rendered `env` overrides. `--jobs N` runs up to N
   gates concurrently; results keep selection order.
4. Output is captured; on pass the line matching `output_regex` is stored as
   `matched`. On fail the reason plus a ≤1200-char tail are stored.
5. Receipts store the full combined output SHA-256 and byte count, not the
   full logs.

Statuses per gate: `PASS`, `FAIL` (bad exit code, unmatched/forbidden regex,
timeout), `ERROR` (could not launch), `SKIP` (not runnable). Run verdict:
`FAIL` if any `FAIL`/`ERROR`, else `PASS` if any `PASS`, else `INCOMPLETE`.
`run` exits 0 only on `PASS`.

## Current gates (v0.2.0, 59)

Profiles: `quick` = 7 dependency-free Python gates (~2 s), `offline` = 57,
`full` = 59 (the two heavy gates take minutes under load). Observed on
2026-12-24 on Windows 10 / Python 3.10.4 / MinGW gcc 15.2 / Node 24.13 unless
stated otherwise.

### Core and harness

- `xeno.claims_replay` (`xeno`; quick/offline/full) → `claims_replay: 9/9 checks passed`.
- `xeno.claims_manifests` (`xeno`; quick/offline/full) → `OK: 18 claims verified across 2 manifest(s)`; `claims` cross-checks the same rules.
- `xeno-audit-cli.budget_receipt` (`xeno-audit-cli`; quick/offline/full) → `PASS: xeno_audit.py v0.3.0 Information Budget + SHA-256 receipt verified.` (`pytest` collects 0 tests there; the script is run directly).
- `xeno-lang.verify_codex` (`xeno-lang`; quick/offline/full) → `31/31 checks pass`, no `[FAIL]` line.
- `xeno.bench_repro` (`xeno`; offline/full; gcc) → `ALL 4 SUITES VERIFIED - 0 misses, bit-exact vs oracle` via `bench_repro.sh` / `bench_repro.ps1`; speedups printed but not asserted.
- `xeno-lang.run_bench_rope` (`xeno-lang`; offline/full; gcc, g++) → `parity failures: 0` for `rope_f32`, 1 trial; timings not asserted.

### Papers and `xeno` scripts

- `xeno.papers_audit` (`xeno`; quick/offline/full) → `papers audit: PASS (0 problem(s))`: 44 PDFs valid, 7 MD/PDF pairs, 29 notebooks / 232 code cells compile. Duplicate copies that differ (`XENOTRUEPAPER`, `XPv4`) are reported, not failed (top-level originals vs formatted `papers/pdf/`).
- `xeno.heston_pricing` (`xeno`; offline/full; numpy) → `Asian = 2.800928  Barrier = 3.021362  Vanilla = 4.192338` and `HESTON PRICING SANITY GATE: PASS` (1M paths, seed 0).
- `xeno.schrodinger_flow` (`xeno`; offline/full; numpy) → D=16/D=64 tables with `0.250 10511.19 10511.19`; pruned Neff, D*, lnZ and entropy match brute force; timings not asserted.
- `xeno.ds41_jewels` (`xeno`; offline/full; numpy, pytest) → `10 passed` for the DS4.1 jewel unit suite.
- `xeno.certified_gate_demo` (`xeno`; offline/full; numpy) → clear wins certify and `pure noise certificate=UNCERTIFIED`.
- `xeno.mppi_pendulum` (`xeno`; full; numpy) → `closed loop 50 steps: theta +2.350 -> -1.665 rad`; pruned == brute force to float noise; timings not asserted.

### xen0, xeno-bench, browser-bot, showcase, SpearVM

- `xen0.core` (offline/full; node) → `[selftest] PASS`, 0 bound violations.
- `xen0.m2` → `[M2] K=16 exact match ... decode ratio=0.332 ... [M2] PASS`.
- `xen0.m3` → `ratio 5.74 | impact 5.98 | random 7.02` and `[M3] PASS` (LP certificate 2000/2000, greedy never beaten).
- `xen0.m4` → `all lifting certificates PASS`.
- `xen0.m5` → `[M5] PASS` (honest certificate accepted, cheaters rejected).
- `xen0.lab_all` (full; node) → `7 module(s) ran, 0 skipped` (the full lab entry point).
- `xeno-bench.js_codec` (offline/full; node) → `XENO T1 577 KiB ... exact` and `disk: 577 KiB vs 768 KiB (75.1%)`; timings not asserted.
- `browser-bot.units` (offline/full; node) → `pass 10`, `fail 0` from `node --test test/units.test.mjs`.
- `xeno-showcase.validate` (quick/offline/full) → `All required files and local links resolve.` (exact stdlib body of `validate.yml`).
- `SpearVM.encoding` (offline/full; gcc) → `=== TOUS PASS (0 echec(s)) ===` for `tests/test_encoding.c`.

### xeno-codex-v8-repro (5 C re-runs)

All use `tools/cc_run.py`, build in `{tmp}`, and add the MinGW-only
`-Daligned_alloc(a,b)=malloc(b)` shim on Windows (all loads are `loadu`, all
buffers are `free()`d). WSL Ubuntu gcc 13.3 compiled all five without the shim
and reproduced the OT W2 chain.

- `xeno-codex-v8-repro.ot` → `W2_eps=55.5882 ... W2_eps=1.2832`; speedups not asserted.
- `xeno-codex-v8-repro.qubo` → `E_min=-18.832984 (0x103c10)`, `EXACT_MATCH`, `E_min=-38.971696 (0xe132efb87d)`.
- `xeno-codex-v8-repro.schrod` → `I=200904.03`, `I=2.00`, `Interference Visibility V = 0.999980`.
- `xeno-codex-v8-repro.diff` → `Cv=5.533` at step 6 and a positive float error on every `rel_err`.
- `xeno-codex-v8-repro.hyp` → `Top1 Exact=8/8`, `Geodesic Error=1.04e-03`; timings/chunk averages not asserted.

### Companions

- `omega-inference.unittest` (offline/full; `env PYTHONPATH=src`) → `Ran 27 tests ... OK` against the pinned source tree, not an installed copy.
- `omega-inference.microbench_reads` (offline/full; numpy, same env) → `vs baseline:` with no `REGRESSED` read count.
- `kernel-forge.pytest` (offline/full; pytest, numpy) → `31 passed` (README badges 20/20 and 22/22 are stale).
- `brainlab.gate_demo` (offline/full; numpy) → `pure noise certificate=UNCERTIFIED`.
- `brainlab.xpv4` (offline/full; numpy) → `ALL CHECKS PASS`.
- `brainlab.pytest_gates` (offline/full; pytest, numpy) → `29 passed` for acceptance, data-hygiene and loop-retrofit gates.
- `experiments.feed` (offline/full) → `feed ok: 114 experiments, 10 domains, 3 agents, all reports and README links resolve`.
- `experiments.marginals` (offline/full) → `all marginals consistent over 114 experiments`.
- `experiments.pytest` (offline/full; pytest) → `12 passed`.

### Architecture and world models

- `xeno-arch.plato_selftest` (quick/offline/full) → JSON with `"top1_pct": 100.0` in both 16→24 and 24→16 directions and `"tamper_rejected": true`; `.plato` v1 CRC32C verified.
- `xeno-arch.pytest_pure` (offline/full; pytest) → `7 passed` for the Plato bridge and agentic dataset tests (no AVX-512 or sibling native libraries).
- `xeno-jepa.native_scalar`, `xeno-jepa.native_avx2` (offline/full; gcc) → `PASS: native projection, two-layer JEPA forward and SIGReg vs scalar oracle`; AVX2 and scalar must agree with the oracle.
- `xeno-jepa.world_xpv4` (offline/full; gcc) → `pruning 99.61%` with `PASS: XPv4 D=128 world model exact rollout on 5 distributions` and 0 bound violations.
- `xeno-jepa.native_dispatch` (offline/full; numpy, torch, gcc) → `PASS: native dispatch + codec + world memory`.
- `xeno-jepa.lie_rollout` (offline/full; numpy, torch) → `PASS S5 clustered: used=48/2048 (97.7% saved)` and `PASS S5 flat: used=1612/2048 (21.3% saved) exact=True`.
- `xeno-jepa.procrustes_invariance` (offline/full; numpy) → `"top1_invariance": 1.0` and `"xpv4_bounds_preserved": true`.

### Satellites

- `xeno-dna.trinity` (offline/full; gcc) → `40/40 mutations healed` and `ALL WORLDS PASSED ... (RC=0)`; ~21–54 s.
- `xeno-moe.zerocopy` (offline/full; gcc) → `Top2_Match=2/2 EXACT`; the printed speedup is not asserted (0.73–0.79× here, a loss).
- `xeno-quantum.top20` (offline/full; gcc) → `20/20 MIRACLES COMPLETE ... EXIT RC = 0`.
- `xeno-gwt-swarm-d64.irls` (offline/full; gcc) → `cos(R, R_true)=0.99997`, `workspace(4 loops)=0.7626`, `RESULT: PASS`.
- `xeno-selfspec.unified4k` (offline/full; gcc) → `Ratio=66.66%`, `Ratio=43.23%`, `memcmp=OK`; throughput not asserted.
- `xeno-prototypes.p01_encoder` … `p10_subbotin` (9 gates; offline/full; gcc) → the pinned ratio/exactness lines (`memcmp=OK`, 75.05 %, 31.34 %, 93.8 %, 60.53 %, 10/10 recall, 73.00 %, 38.09 %, ...). `#8` is POSIX-only and is not gated; throughput and speedups are not asserted.

## Adding a gate

1. Confirm the proof script exists in the repo at the pinned SHA and runs
   offline (or declare `needs: ["network"]` and put it in `full`).
2. Add an entry to `xeno_harness/registry/gates.json`.
3. `python -m xeno_harness selftest` and `python -m unittest discover -s tests`
   (schema validation runs on load).
4. Run the gate: `python -m xeno_harness run --gate <id> --repos-dir ... -v`.
5. Update this file, `docs/SATELLITE_AUDIT_2026-12-24.md`, the README counts and
   `CHANGELOG.md`.
