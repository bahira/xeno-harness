# Gate catalogue

Gates live in `xeno_harness/registry/gates.json` (`schema:
xeno-harness.gates.v1`) and are validated on every load by
`xeno_harness.registry.validate_registry` (unique ids, known repo, non-empty
profiles/cmd, compilable regexes, allowed `needs`/`platforms`, positive
timeout). A gate is a declarative wrapper around an existing script — the
harness itself contains no proof logic.

## Fields

| Field | Meaning |
|---|---|
| `id` | unique gate id, `<repo>.<name>` |
| `repo` | key in `registry/repos.json` |
| `title`, `why` | one-line description and rationale |
| `source` | where the underlying proof lives |
| `cmd` | argv after `{python}`, `{repo}`, `{harness}`, `{tmp}` substitution |
| `cmd_windows` | optional Windows override (used for `bench_repro.ps1`) |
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
   and `PYTHONUTF8=1`. Output is captured; on pass the line matching
   `output_regex` is stored as `matched`. On fail the reason plus a ≤1200-char
   tail are stored.
4. Receipts store the full combined output SHA-256 and byte count, not the
   full logs.

Statuses per gate: `PASS`, `FAIL` (bad exit code, unmatched/forbidden regex,
timeout), `ERROR` (could not launch), `SKIP` (not runnable). Run verdict:
`FAIL` if any `FAIL`/`ERROR`, else `PASS` if any `PASS`, else `INCOMPLETE`.
`run` exits 0 only on `PASS`.

## Current gates

### `xeno.claims_replay` — `xeno` — profiles: quick, offline, full

- Command: `{python} scripts/claims_replay.py`
- Expect: exit 0, output `claims_replay: \d+/\d+ checks passed`
- Observed (2026-12-24): `claims_replay: 9/9 checks passed`

### `xeno.claims_manifests` — `xeno` — profiles: quick, offline, full

- Command: `{python} tests/test_bench_regression.py`
- Expect: exit 0, output `OK: \d+ claims verified across \d+ manifest`
- Observed: `OK: 18 claims verified across 2 manifest(s)`
- Independent cross-check: `xeno-harness claims --repos-dir ...` re-validates
  the same schema/range/uniqueness rules and counts 18 entries in 2 files.

### `xeno-audit-cli.budget_receipt` — `xeno-audit-cli` — profiles: quick, offline, full

- Command: `{python} tests/test_audit_budget.py`
- Note: `pytest` collects 0 tests from this file (script-style `main()`), so
  the gate runs the file directly.
- Expect: exit 0, output `PASS: xeno_audit.py .*SHA-256 receipt verified`
- Observed: `PASS: xeno_audit.py v0.3.0 Information Budget + SHA-256 receipt verified.`

### `xeno-lang.verify_codex` — `xeno-lang` — profiles: quick, offline, full

- Command: `{python} bench/verify_codex.py`
- Expect: exit 0, output `\d+/\d+ checks pass`, and no line starting `[FAIL]`
- Observed: `31/31 checks pass`

### `xeno.bench_repro` — `xeno` — profiles: offline, full — needs: gcc

- Command (POSIX): `bash bench_repro.sh`
- Command (Windows): `powershell -NoProfile -ExecutionPolicy Bypass -File bench_repro.ps1`
- Expect: exit 0, output `ALL (?:4 )?SUITES VERIFIED - 0 misses, bit-exact vs oracle`,
  and not `NOT VERIFIED|BUILD-FAIL`
- Observed (Windows, 26.7 s wall via the harness): `ALL 4 SUITES VERIFIED - 0 misses, bit-exact vs oracle`.
  Suites: XPv4 CPU in-RAM, XPv4 mmap 1M/2M, Vocab Horizon LM-head, `xeno_py`
  XPv4 Python test. Headline speedups are printed by the script but **not**
  asserted by this gate.

### `xeno-lang.run_bench_rope` — `xeno-lang` — profiles: offline, full — needs: gcc, g++

- Command: `{python} bench/run_bench.py --trials 1 --rounds 1 --no-native --kernel rope_f32 --report {tmp}/xeno_lang_results_50.md`
- Expect: exit 0, output `parity failures: 0`, not `parity failures: [1-9]`
- Observed: `parity failures: 0` (compiles XL, C base and equal-flags C
  variants; 31.7 s wall via the harness). Timings are not asserted. The script
  expects its parent directory to look like a XENO repo for `REPO` discovery;
  it ran with the local checkout layout and may need a root override on other
  machines — this is an untested portability caveat.

## Adding a gate

1. Confirm the proof script exists in the repo at the pinned SHA and runs
   offline (or declare `needs: ["network"]` and put it in `full`).
2. Add an entry to `xeno_harness/registry/gates.json`.
3. `python -m xeno_harness selftest` and `python -m unittest discover -s tests`
   (schema validation runs on load).
4. Run the gate: `python -m xeno_harness run --gate <id> --repos-dir ... -v`.
5. Update this file, the README table, and `CHANGELOG.md`.
