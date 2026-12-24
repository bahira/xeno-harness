# XENO ecosystem analysis — snapshot 2026-12-24

This is the survey that drove `xeno-harness` v0.1.0. Facts come from the GitHub
GraphQL snapshot of `bahira`'s repositories taken 2026-12-24 (268 repos, fields:
name, description, pushedAt, stars, archived, language, diskUsage, topics,
defaultBranchRef.name and target.oid), from local checkouts under
`C:\Users\Yuri\Documents`, and from prior notes in the ecosystem
(`bahira/ITEM1-HARNESS-AUDIT-2026-12-22.md`,
`xeno/docs/ANALYSIS_SWARM_2026-12-16.md`). Nothing here was re-verified beyond
what the "Verified" column in the gate table states.

## 1. What already existed

The 2026-12-22 audit of `bahira`'s own repo found the harness *already exists,
bigger than planned*: `xeno` carries a one-command CPU benchmark harness
(`bench_repro.sh` / `.ps1`, 4 suites), claims manifests plus a schema test
(`docs/data/claims_*.json`, `tests/test_bench_regression.py`), a docs-claim
replay (`scripts/claims_replay.py`), regression and shard scripts,
attestations and ~38 workflows. `xeno-lang` has its own 50-kernel benchmark
and an exact arithmetic verifier (`bench/verify_codex.py`). `xeno-audit-cli`
is a standalone stdlib CLI with canonical SHA-256 receipts and a budget test.
`xeno-showcase` holds a claims table with commands; `xeno-bench` has runners
that need `xenocodec` on `PYTHONPATH`.

Two conclusions from those notes shaped this repo:

1. Do **not** write another benchmark/proof engine. The proofs live in the
   target repos; the missing piece is a thin, deterministic control plane:
   pinned provenance for the whole ecosystem, one gate registry, one receipt
   format, one `verify`.
2. Prior analysis also proposed consolidating four bench harnesses into one
   (`xeno/docs/ANALYSIS_SWARM_2026-12-16.md`). That work is **not done here**;
   it is larger than a control plane and would touch the target repos.

`deepseek-ai/deepseek-harness` (a local `deepseek-harness` directory and
public upstream) is not part of this ecosystem; `bahira/pomerado` is catalogued
as a companion (MCP integration harness) though it is not XENO-specific.

## 2. Selection and tiers

Selection (`tools/refresh_registry.py`): repo name matches
`^(xeno|xpv4|xen0|xenocodec|xenocc|omega-inference|kernel-forge|superspear|spearvm|tensorfold|pomerado|penspear|brainlab|experiments|browser-bot)`
(case-insensitive) **or** name/description/topics match `XENO`, `XPv4`,
`bit-exact lossless BF16` or `BF16 compression`. The `bahira` profile repo is
excluded. Result: **91 of 268** repos, all with a non-empty default-branch SHA
and non-empty description in the snapshot. Tier assignment is a curated map in
the same script; archived repos are always `archive`.

> Later refresh note (2026-12-24): the registry now has **92** repos
> (`xeno-codex` was added as a satellite) and `xeno-harness` is excluded from
> selection. The table below is the v0.1.0 snapshot and is kept as the survey
> that drove the first release.

| Tier | Count | Repos |
|---|---|---|
| core | 17 | xeno, xeno-arch, xeno-browser, xeno-cli, xeno-db, xeno-exact-numerics, xeno-jepa, xeno-kernel, xeno-lang, xeno-llamacpp, xeno-osfs, xeno-photon, xeno-unified4k, xeno-video, xeno-zcomp, xenocc, xenocodec |
| harness | 7 | xen0, xeno-audit-cli, xeno-bench, xeno-codex-v8-repro, xeno-monetization-hub, xeno-papers, xeno-showcase |
| companion | 10 | brainlab, browser-bot-mcp, experiments, kernel-forge, omega-inference, penspear, pomerado, SpearVM, superspear, TensorFold |
| satellite | 8 | omarchy-xeno, xeno-dna, xeno-gpu, xeno-gwt-swarm-d64, xeno-moe, xeno-prototypes, xeno-quantum, xeno-selfspec |
| research | 46 | xpv4-avx512, xpv4-coulomb, xpv4-crispr, xpv4-crispr-d128, xpv4-cuda-d128, xpv4-d128, xpv4-exact-vec-d128, xpv4-exact-vecdb, xpv4-fgt-63d, xpv4-fgt-d128, xpv4-grain-audio, xpv4-grain-audio-d128, xpv4-hopfield-d128, xpv4-hopfield-thermo, xpv4-ising-20q, xpv4-kv-router, xpv4-kvrouter-d128, xpv4-lattice-d128, xpv4-lattice-sieve, xpv4-lattice-sieve-d128, xpv4-moe-d128, xpv4-omp, xpv4-omp-d128, xpv4-plato-d128, xpv4-plato-telepathy, xpv4-policy-brain, xpv4-policy-d128, xpv4-quantum-d128, xpv4-qubo-verify, xpv4-reasoner-6hop, xpv4-reasoner-d128, xpv4-rocs, xpv4-rocs-d128, xpv4-shannon-d128, xpv4-shannon-map, xpv4-sharpe, xpv4-sharpe-d128, xpv4-sonar-3d, xpv4-sonar-d128, xpv4-splat-ray, xpv4-splatray-d128, xpv4-symreg, xpv4-symreg-d128, xpv4-tristream-d128, xpv4-xenosort, xpv4-xenosort-d128 |
| archive | 3 | xeno-kv, xeno-u, xnt-gpu |
| **total** | **91** | |

Tier meanings used here: `core` = primary XENO/XPv4 components; `harness` =
verification/claims/showcase/paper repos (including `xeno-bench`); `companion`
= adjacent tools and research infrastructure that are not XENO-branded;
`satellite` = smaller or speculative XENO-branded side repos; `research` =
the `xpv4-*` experiment family (46, mostly C, many `-d128` variants —
clearly a templated family, not 46 independent products); `archive` = GitHub
archived.

Snapshot shape (context, not quality scores):

- Languages: C 63, Python 14, Jupyter 3, Cuda 3, JavaScript 2, HTML 2,
  TypeScript 2, Zig 1, QML 1.
- Stars: 13 total across 91 repos (max 2); stars carry no signal here.
- Pushed dates: earliest 2026-11-23 (`pomerado`), all others 2026-12-15 or
  later, several on 2026-12-24. The ecosystem is very young and active.
- Sum of GitHub `diskUsage`: ~481 MB across the 91 repos.

## 3. Local checkouts found (doctor, 2026-12-24)

13/91 repos were found under `C:\Users\Yuri\Documents` (alias
`XENO-2765` → `xeno`). `MATCH`/`DRIFT` compares local `HEAD` with the snapshot
pin; `dirty` = modified tracked files.

| Repo | Path | Local head | Pin | State | Tree |
|---|---|---|---|---|---|
| xeno | XENO-2765 | 4abebbd9c1 | 4abebbd9c1 | MATCH | clean |
| superspear | superspear | 417ffb9f25 | 417ffb9f25 | MATCH | clean |
| xen0 | xen0 | beea574e5f | beea574e5f | MATCH | clean |
| xeno-browser | xeno-browser | 031813ec37 | 031813ec37 | MATCH | dirty |
| SpearVM | spearVM | ad7b5f78c8 | 606e29d5… | DRIFT | dirty |
| experiments | experiments | d495a7b1c3 | 8995b7cf… | DRIFT | clean |
| omarchy-xeno | omarchy-xeno | f3e0795f2b | abc8cacc… | DRIFT | clean |
| penspear | penspear | 797af58ceb | (pin differs) | DRIFT | clean |
| xeno-audit-cli | xeno-audit-cli | 6e5194547a | 0a4d83963e | DRIFT | clean |
| xeno-jepa | xeno-jepa | 5963b10b51 | e7cbbc62… | DRIFT | clean |
| xeno-lang | xeno-lang | b86e349bb8 | 9a1173f014 | DRIFT | dirty |
| xeno-osfs | xeno-osfs | c7352fe1c3 | 4dcaf960… | DRIFT | clean |
| xeno-u | xeno-u | 1e652ec084 | f84fd996… | DRIFT | clean |

Interpretation: drift is against a same-day snapshot, so most local clones are
simply older than the remote default branch. Checked explicitly for the two
gate-relevant drifted repos: the pinned commits for `xeno-audit-cli`
(`0a4d83963e`) and `xeno-lang` (`9a1173f014`) were not present locally and
were fetched successfully by `tools/checkout_pinned.py`; the `xeno-audit-cli`
budget gate and `xeno-lang` codex gate both **passed at the pinned SHAs** in a
temp directory. Other drifted repos were not investigated (pin STATE only).
The pre-existing dirty state of `xeno-lang` (`.gitignore` edit plus untracked
files) and `xeno-browser` was left untouched.

## 4. Chosen gates (v0.1.0)

Six gates, all wrapping existing scripts; no target repo was modified.

| Gate | Repo | Script wrapped | What it checks | Verified 2026-12-24 |
|---|---|---|---|---|
| `xeno.claims_replay` | xeno | `scripts/claims_replay.py` | docs numbers == claims manifests (9 checks) | local @ pin: PASS 9/9 |
| `xeno.claims_manifests` | xeno | `tests/test_bench_regression.py` | 18 claims, 2 manifests: schema, range, unique | local @ pin: PASS |
| `xeno-audit-cli.budget_receipt` | xeno-audit-cli | `tests/test_audit_budget.py` | information budget + SHA-256 receipt tamper test | local (drift) + pinned SHA: PASS |
| `xeno-lang.verify_codex` | xeno-lang | `bench/verify_codex.py` | exact arithmetic codex claims (31) | local (drift) + pinned SHA: PASS |
| `xeno.bench_repro` | xeno | `bench_repro.ps1` / `.sh` | 4 suites, 0 misses, bit-exact vs oracle | local Windows: PASS (26.7 s) |
| `xeno-lang.run_bench_rope` | xeno-lang | `bench/run_bench.py --kernel rope_f32 --trials 1` | build + parity smoke, 0 parity failures | local Windows: PASS (31.7 s) |

Profiles: `quick` (first 4, hermetic, ~1 s), `offline` (all 6, ~1 min),
`full` (today identical to offline; placeholder for network/model gates).
Evidence receipts: `receipts/local-quick-2026-12-24.json`,
`receipts/local-offline-2026-12-24.json`, and the CI artifact
`receipts/ci-quick-2026-12-24.json` (Linux, Python 3.12.16, quick profile at
pinned SHAs: 4/4 PASS, `pin_match: true` for xeno, xeno-audit-cli, xeno-lang).

## 5. Why these gates and not others

- `xeno` and `xeno-lang` are the two repos with ready, deterministic, offline
  entry points that already self-assert success (no invented assertions).
- `xeno-audit-cli` carries the receipt convention this harness adopts, and its
  test detects receipt tampering — a natural gate for a receipt-producing
  system. Its test is script-style (`pytest` collects 0), hence direct
  execution.
- `xeno.bench_repro` is the flagship one-command CPU proof already in `xeno`;
  wrapping it preserves the existing contract instead of rewriting it.
- `xeno-lang.run_bench_rope` is a deliberately tiny slice (one kernel, one
  trial, no native build) of a much longer 50-kernel benchmark. It proves the
  build/parity plumbing works; it is not the full XL benchmark and asserts no
  speedup. It is optional (`offline`/`full`), not `quick`.

Candidates deliberately left out (with reasons):

| Candidate | Why not yet |
|---|---|
| `xeno-osfs` shell tests (`tests/osfs_*.sh`) | Shell + C toolchain; required env not probed on Windows; no pinned run attempted |
| `xeno-bench` (`bench_py.py`, `bench_js.mjs`) | Needs `xenocodec` on `PYTHONPATH` and local runner assumptions; repo stale since 2026-12-05 |
| `xeno-showcase` claims table | No executable verifier identified in the snapshot (claims are a table + workflow); older local copy exists |
| `xeno-llamacpp` (`ppl_xeno_q6q8.py`) | Requires a GGUF model → `network`/`model` gate; not runnable offline |
| `xeno-lang` full 50-kernel bench | Minutes-long; timing comparisons would need pinned-host tolerance; the rope smoke gate covers plumbing |
| `xeno-jepa`, `xeno-arch`, `xeno-kernel`, `xeno-db`, `xeno-browser`, etc. | No known deterministic offline entry point surveyed yet |
| `xpv4-*` research family (46) | Not surveyed individually; likely templated experiments; only catalogued with pins |
| `xeno-bench` / `xeno-audit-cli` overlap | `bench_py.py` vs `bench_repro` duplication is part of the deferred consolidation work |

## 6. Findings and recommended next steps

1. **The harness exists in pieces; this repo makes it addressable.** Every gate
   is a URL/SHA-pinned pointer to an existing proof script; `selftest` plus
   stdlib unittest cover the harness logic itself, not the target proofs.
2. **Provenance is already drifting.** 9 of 13 local checkouts differed from
   the same-day GitHub snapshot, and 3 of 13 were dirty. Pinning SHAs and
   recording `head`/`pin`/`pin_match`/`dirty` in every receipt makes that
   visible instead of implicit. Refresh pins deliberately via
   `tools/refresh_registry.py`, not by accident.
3. **Consolidation remains open.** `bench_repro.{sh,ps1}`, `xeno-lang`'s
   `run_bench.py`, `xeno-audit-cli run_bench`, and `xeno-bench` still overlap.
   The harness gives a place to compare them (gates per candidate) before
   deleting anything.
4. **Next gates by value/effort:** (a) `xeno-osfs` shell test on Linux CI;
   (b) `xeno-showcase` claim verification if a script exists at HEAD;
   (c) `xeno-llamacpp` as the first `needs: ["network"]` + model gate;
   (d) full `xeno-lang` bench behind a `slow` tag/profile; (e) survey
   `xeno-jepa` / `xeno-arch` / `xeno-kernel` for entry points.
5. **Receipt trust boundary:** SHA-256 proves consistency, not authorship.
   A future step could add detached signatures or CI OIDC attestation, but
   that adds a non-stdlib dependency and was intentionally left out of v0.1.0.

## 7. Reproducing this snapshot

```bash
gh api graphql ...                       # or use tools/refresh_registry.py online mode
python tools/refresh_registry.py --date 2026-12-24            # online via gh
python tools/refresh_registry.py --snapshot <graphql.json> --date 2026-12-24
python -m xeno_harness doctor --repos-dir C:\Users\Yuri\Documents
python -m xeno_harness run --profile offline --repos-dir C:\Users\Yuri\Documents
```

The 2026-12-24 snapshot JSON used for this registry is not committed (it is
regenerable from `gh api graphql` with the query in `tools/refresh_registry.py`);
the resulting pinned SHAs are in `xeno_harness/registry/repos.json`.

## 8. v0.2.0 satellite/companion/papers expansion (2026-12-24)

After the v0.1.0 survey, the companion, satellite and paper-corpus tiers were
audited against pinned checkouts under `repos/`. The result is 53 additional
executable gates (59 total: `quick` 7, `offline` 57, `full` 59), all run at
least once through the harness:

- papers: structural audit of `papers/` (44 PDFs, 29 notebooks, 232 cells) and
  of `xeno-papers`; executable Heston pricing, Schrödinger flow, MPPI,
  DS4.1-jewel and certified-gate scripts;
- codex re-runs: five C programs from `xeno-codex-v8-repro` (OT, QUBO,
  path-integral, diffusion, hyperbolic tree);
- exact-search lab: five `xen0` module self-tests plus the full lab;
- companions: `omega-inference` tests + read-count guard, `kernel-forge`,
  three `brainlab` gates, three `experiments` gates, `browser-bot-mcp` units;
- satellites: `xeno-dna`, `xeno-moe`, `xeno-quantum`, `xeno-gwt-swarm-d64`,
  `xeno-selfspec`, nine `xeno-prototypes` features, `SpearVM` encoding,
  `xeno-bench` Node codec, `xeno-showcase` link validator;
- architecture/world models: `xeno-arch` Plato bridge selftest + pure pytest,
  and six `xeno-jepa` CPU gates (native JEPA, XPv4 world memory, dispatch,
  Lie transport/rollout, Procrustes invariance).

The detailed per-repo evidence, observed headlines and the list of inspected
but un-gated repos are in
[`SATELLITE_AUDIT_2026-12-24.md`](SATELLITE_AUDIT_2026-12-24.md); the full gate
catalogue is in [`GATES.md`](GATES.md). Remaining survey targets are the
`research`/`archive` tiers and the GPU/model-dependent paths.
