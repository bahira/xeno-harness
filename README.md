# xeno-harness

[![CI](https://github.com/bahira/xeno-harness/actions/workflows/ci.yml/badge.svg)](https://github.com/bahira/xeno-harness/actions/workflows/ci.yml)

<p align="center">
  <img src="docs/assets/xeno-harness-hero.svg" alt="xeno-harness pipeline: pinned registry to gate runner to SHA-256 receipt" width="100%">
</p>

Deterministic, pure-CPU control plane for the XENO ecosystem: every relevant
`bahira` repository is pinned to a commit, every executable gate maps to an
existing proof script (the harness never re-implements a proof), and every run
writes a canonical SHA-256 receipt you can verify offline.

- **Python stdlib only** (3.9+), no runtime dependencies, no network by default.
- **93 pinned repos** in `xeno_harness/registry/repos.json` (snapshot 2026-12-24).
- **59 executable gates** in `xeno_harness/registry/gates.json` over 22 repos:
  `quick` 7, `offline` 57, `full` 59.
- **Receipts** use canonical JSON (sorted keys, compact) + SHA-256, the same
  convention as `bahira/xeno-audit-cli`.

## Quick start

```bash
# from a checkout of this repo (no install needed)
python -m xeno_harness selftest                     # 29 hermetic checks
python -m xeno_harness repos --tier core            # registry table
python -m xeno_harness gates --profile quick        # gate catalogue
python -m xeno_harness doctor                       # tools, local checkouts, readiness

# run gates against local XENO checkouts and sign a receipt
python -m xeno_harness run --profile quick --repos-dir /path/to/xeno/repos --jobs 4
python -m xeno_harness run --profile offline --repos-dir /path/to/xeno/repos --jobs 2 \
  --receipt receipts/local-offline.json

# structural audit of a papers corpus (pairs, PDF sanity, notebook syntax)
python -m xeno_harness papers xeno --repos-dir /path/to/xeno/repos

# verify any receipt offline
python -m xeno_harness verify receipts/local-quick-v0.2-2026-12-24.json --require-pass
```

Optional editable install: `pip install -e .` exposes `xeno-harness`.

`doctor`/`run` discover repos by directory name in this order: `--repos-dir`
(repeatable), `$XENO_REPOS_DIR`, the parent directory of this checkout (so
sibling clones are picked up automatically), `<this repo>/repos`, and the
current directory. A directory is accepted only if its `origin` remote points
at a GitHub URL whose final path segment equals the registry repo name
(`XENO-2765` is accepted as a local alias of `xeno`).

## Profiles and gates

| Profile | Gates | What runs |
|---|---|---|
| `quick` | 7 | dependency-free Python checks: claims replay + manifests, audit receipt, codex arithmetic, papers audit, showcase links, Plato bridge selftest (~2 s) |
| `offline` | 57 | quick + compiled C, numeric NumPy, Node, pytest and satellite gates |
| `full` | 59 | offline + the two heaviest gates (`xeno.mppi_pendulum`, `xen0.lab_all`) |

Gate families:

- **provenance and claims** — pinned registry, `claims_replay`,
  `claims_manifests`, audit-CLI SHA-256 receipt, `xeno-lang` codex arithmetic.
- **papers** — structural corpus audit (`xeno`, `xeno-papers`) plus executable
  Heston pricing, Schrödinger flow, MPPI, DS4.1 jewels and certified-gate scripts.
- **exact-search and codecs** — `xen0` dual-bound modules, `xeno-bench` Node
  codec, `xeno-codex-v8-repro` C re-runs, `xeno-prototypes` feature kernels.
- **companions** — `omega-inference`, `kernel-forge`, `brainlab`, `experiments`,
  `browser-bot-mcp`.
- **architecture and world models** — `xeno-arch` Plato bridge (stdlib selftest
  + pure pytest) and `xeno-jepa` native JEPA, XPv4 world memory, Lie transport,
  certified rollout and Procrustes invariance.
- **satellites** — `xeno-dna`, `xeno-moe`, `xeno-quantum`,
  `xeno-gwt-swarm-d64`, `xeno-selfspec`, `SpearVM`, `xeno-showcase`.

Every gate declares its repo pin, command, expected exit code/output regex,
required tools and profile. A gate whose repo or tool is missing is `SKIP`ped
with a reason, never failed. Full catalogue: [docs/GATES.md](docs/GATES.md);
per-repo evidence: [docs/SATELLITE_AUDIT_2026-12-24.md](docs/SATELLITE_AUDIT_2026-12-24.md).

## Run and verify

<p align="center">
  <img src="docs/assets/xeno-harness-terminal.svg" alt="Animated terminal excerpt of the quick profile and receipt verification" width="100%">
</p>

```bash
# CI-style: fetch the repos needed by a profile at their pinned SHAs, then run
python tools/checkout_pinned.py --profile quick --dest repos
python tools/checkout_pinned.py --repo xeno-showcase --dest repos   # or a single repo
python -m xeno_harness run --profile quick --repos-dir repos --jobs 4 \
  --receipt receipts/ci-quick.json
python -m xeno_harness verify receipts/ci-quick.json --require-pass
```

Other commands:

```bash
python -m xeno_harness drift [--online] [--fail-on-drift] [--json]   # pin vs local HEAD / live GitHub HEAD
python -m xeno_harness claims --repos-dir ... [--json]               # validate docs/data/claims_*.json in local checkouts
python -m xeno_harness papers [repo] --repos-dir ... [--json]        # papers corpus audit
python tools/xeno_mini_cpu.py MODEL.xeno --tokens 1 --steps 20 --decode  # CPU decoder for XENOV1 checkpoints
python tools/xeno_mini_cpu.py MODEL.xeno --tokens 1 --steps 40 --xvm-rr 8  # CPU emulation of the XVM round-robin pool
python tools/refresh_registry.py --date YYYY-MM-DD                   # re-snapshot the registry via `gh` GraphQL
```

Exit codes: `run` returns 0 only if no gate failed/errored and at least one
passed (`PASS`); `verify` returns 1 on a bad hash (and on non-PASS verdict with
`--require-pass`); `claims`/`papers` return 1 when a problem is found.

## Evidence (2026-12-24)

<p align="center">
  <img src="docs/assets/xeno-harness-dashboard.svg" alt="xeno-harness verified gate dashboard" width="100%">
</p>

Local runs — Windows 10, Python 3.10.4, MinGW gcc 15.2.0, Node 24.13.0,
against pinned checkouts under `repos/` where available (see receipts for each
repo's `head`/`pin_match`/`dirty`):

| Evidence | Result |
|---|---|
| `python -m unittest discover -s tests` | 20 tests OK |
| `python -m xeno_harness selftest` | 29/29 checks passed |
| `run --profile quick --repos-dir repos --jobs 4` → `receipts/local-quick-v0.2-2026-12-24.json` | PASS 7/7 in 8.76 s, hash valid |
| `run --profile offline --repos-dir repos --jobs 2` → `receipts/local-offline-v0.2-2026-12-24.json` | PASS 57/57 in 371.41 s, hash valid |
| heavy gates (`xeno.mppi_pendulum`, `xen0.lab_all`) → `receipts/local-full-heavy-v0.2-2026-12-24.json` | PASS 2/2 in 110.10 s, hash valid |
| CI quick-pinned (Ubuntu py3.12, run `51605642918`, 6-gate predecessor) → `receipts/ci-quick-v0.2-2026-12-24.json` | PASS 6/6 in 0.356 s; all 4 repos `pin_match: true` |

CI runs the hermetic selftest + unit tests on Ubuntu py3.12 and Windows
py3.9/py3.12, and the pinned `quick` profile on Ubuntu on every push (badge
above). The v0.1.0 receipts (`local-quick-2026-12-24.json`,
`local-offline-2026-12-24.json`, `ci-quick-2026-12-24.json`) remain as
historical evidence for the 6-gate release.

## Repository layout

```
xeno_harness/            stdlib-only package (CLI, registry, runner, receipts, claims, drift, papers, selftest)
xeno_harness/registry/   repos.json (pinned inventory) + gates.json (executable gates)
tools/                   refresh_registry.py, checkout_pinned.py, cc_run.py, xeno_mini_cpu.py (XENOV1 CPU decoder), plato_hub.py (multi-donor Plato bridge)
tests/                   stdlib unittest suite
receipts/                signed receipts kept as evidence
docs/                    ecosystem analysis, satellite audit, gate catalogue, receipt format, honest limits
.github/workflows/ci.yml selftest matrix (Ubuntu/Windows) + pinned quick-profile run
```

## Scope and honest limits

This is a thin verification control plane, not a new benchmark, not a
performance claim, and not a consolidation of the existing bench scripts. 59
gates exist today over 22 repositories; 93 repos are catalogued but the other
70 have pinned provenance only, no executable gate. Gates assert deterministic
outputs (exact matches, ratios, counts, certificates), never speedups or
timings. Read [docs/HONEST_LIMITS.md](docs/HONEST_LIMITS.md) and the ecosystem
analysis [docs/ECOSYSTEM_ANALYSIS_2026-12-24.md](docs/ECOSYSTEM_ANALYSIS_2026-12-24.md).
The 2026-12-24 re-verification pass and its raw logs are indexed in
[docs/REVERIFICATION_2026-12-24.md](docs/REVERIFICATION_2026-12-24.md).

## License

MIT — see [LICENSE](LICENSE). If you use this harness, cite it via
[CITATION.cff](CITATION.cff).
