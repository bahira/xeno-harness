# xeno-harness

[![CI](https://github.com/bahira/xeno-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/bahira/xeno-harness/actions/workflows/ci.yml)

Deterministic, pure-CPU control plane for the XENO ecosystem: every relevant
`bahira` repository is pinned to a commit, every executable gate maps to an
existing proof script (the harness never re-implements a proof), and every run
writes a canonical SHA-256 receipt you can verify offline.

- **Python stdlib only** (3.9+), no runtime dependencies, no network by default.
- **91 pinned repos** in `xeno_harness/registry/repos.json` (snapshot 2026-12-24).
- **6 gates** in `xeno_harness/registry/gates.json` across `quick`, `offline`, `full`.
- **Receipts** use canonical JSON (sorted keys, compact) + SHA-256, the same
  convention as `bahira/xeno-audit-cli`.

## Quick start

```bash
# from a checkout of this repo (no install needed)
python -m xeno_harness selftest                     # 26 hermetic checks
python -m xeno_harness repos --tier core            # registry table
python -m xeno_harness gates --profile quick        # gate catalogue
python -m xeno_harness doctor                       # tools, local checkouts, readiness

# run the hermetic gates against local XENO checkouts and sign a receipt
python -m xeno_harness run --profile quick --repos-dir /path/to/xeno/repos

# verify any receipt offline
python -m xeno_harness verify receipts/local-quick-2026-12-24.json --require-pass
```

Optional editable install: `pip install -e .` exposes `xeno-harness`.

`doctor`/`run` discover repos by directory name in this order: `--repos-dir`
(repeatable), `$XENO_REPOS_DIR`, the parent directory of this checkout (so
sibling clones are picked up automatically), `<this repo>/repos`, and the
current directory. A directory is accepted only if its `origin` remote points
at a GitHub URL whose final path segment equals the registry repo name
(`XENO-2765` is accepted as a local alias of `xeno`).

## Profiles and gates

| Gate | Repo | Profile(s) | Needs | Asserts |
|---|---|---|---|---|
| `xeno.claims_replay` | `xeno` | quick, offline, full | python | `claims_replay: 9/9 checks passed`, exit 0 |
| `xeno.claims_manifests` | `xeno` | quick, offline, full | python | `OK: 18 claims verified across 2 manifest(s)`, exit 0 |
| `xeno-audit-cli.budget_receipt` | `xeno-audit-cli` | quick, offline, full | python | `PASS: xeno_audit.py ... SHA-256 receipt verified` |
| `xeno-lang.verify_codex` | `xeno-lang` | quick, offline, full | python | `31/31 checks pass`, no `[FAIL]` line |
| `xeno.bench_repro` | `xeno` | offline, full | gcc | `ALL 4 SUITES VERIFIED - 0 misses, bit-exact vs oracle` |
| `xeno-lang.run_bench_rope` | `xeno-lang` | offline, full | gcc, g++ | `parity failures: 0` (timings not asserted) |

`quick` = 4 hermetic Python gates (~1 s). `offline` = quick + compiled
benchmarks (~1 min on the reference laptop). `full` = offline (reserved for
future network/model gates; gates needing `network` are skipped unless
`--allow-network` is passed). A gate whose repo or tool is missing is
`SKIP`ped with a reason, never failed.

Details: [docs/GATES.md](docs/GATES.md) · [docs/RECEIPTS.md](docs/RECEIPTS.md).

## Run and verify

```bash
# CI-style: fetch the repos needed by a profile at their pinned SHAs, then run
python tools/checkout_pinned.py --profile quick --dest repos
python -m xeno_harness run --profile quick --repos-dir repos --receipt receipts/ci-quick.json
python -m xeno_harness verify receipts/ci-quick.json --require-pass
```

Other commands:

```bash
python -m xeno_harness drift [--online] [--fail-on-drift] [--json]   # pin vs local HEAD / live GitHub HEAD
python -m xeno_harness claims --repos-dir ... [--json]               # validate docs/data/claims_*.json in local checkouts
python tools/refresh_registry.py --date YYYY-MM-DD                   # re-snapshot the registry via `gh` GraphQL
```

Exit codes: `run` returns 0 only if no gate failed/errored and at least one
passed (`PASS`); `verify` returns 1 on a bad hash (and on non-PASS verdict with
`--require-pass`); `claims` returns 1 when a manifest is out of range.

## Evidence (2026-12-24)

Local run — Windows 10, Python 3.10.4, MinGW gcc 15.2.0, against local
checkouts in `C:\Users\Yuri\Documents`:

| Evidence | Result |
|---|---|
| `python -m unittest discover -s tests` | 14 tests OK |
| `python -m xeno_harness selftest` | 26/26 checks passed |
| `run --profile quick` → `receipts/local-quick-2026-12-24.json` | PASS 4/4 in 1.12 s, hash valid |
| `run --profile offline` → `receipts/local-offline-2026-12-24.json` | PASS 6/6 in 59.33 s, hash valid |
| `verify` on both local receipts | `receipt sha256 valid` |

CI — [workflow run 51585264009](https://github.com/bahira/xeno-harness/actions/runs/51585264009)
on commit `22c719e`:

| Job | Result |
|---|---|
| `selftest` matrix: ubuntu-latest py3.12, windows-latest py3.9, windows-latest py3.12 | all green (selftest + 14 unit tests) |
| `quick-pinned` (ubuntu, py3.12): fetched the 3 repos at pinned SHAs, ran `quick`, verified receipt | PASS 4/4 in 0.33 s; archived as `receipts/ci-quick-2026-12-24.json`; all `pin_match: true` |

Caveat recorded in the local receipts: `xeno-audit-cli` and `xeno-lang`
local checkouts were older than the pinned snapshot SHAs, so `pin_match` is
`false` for them (`xeno` matched the pin). The CI receipt closes that gap for
the `quick` profile on Linux at the pinned SHAs; the `offline` compiled gates
were only verified locally on Windows.

## Repository layout

```
xeno_harness/            stdlib-only package (CLI, registry, runner, receipts, claims, drift, selftest)
xeno_harness/registry/   repos.json (pinned inventory) + gates.json (executable gates)
tools/                   refresh_registry.py (GraphQL snapshot) + checkout_pinned.py (fetch by pinned SHA)
tests/                   stdlib unittest suite
receipts/                signed receipts kept as evidence
docs/                    ecosystem analysis, gate catalogue, receipt format, honest limits
.github/workflows/ci.yml selftest matrix (Ubuntu/Windows) + pinned quick-profile run
```

## Scope and honest limits

This is a thin verification control plane, not a new benchmark, not a
performance claim, and not a consolidation of the existing bench scripts. Only
6 gates exist today; 91 repos are catalogued but most have no executable gate
yet. Read [docs/HONEST_LIMITS.md](docs/HONEST_LIMITS.md) and the ecosystem
analysis [docs/ECOSYSTEM_ANALYSIS_2026-12-24.md](docs/ECOSYSTEM_ANALYSIS_2026-12-24.md).

## License

MIT — see [LICENSE](LICENSE). If you use this harness, cite it via
[CITATION.cff](CITATION.cff).
