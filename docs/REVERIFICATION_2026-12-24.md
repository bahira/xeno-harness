# Re-verification log index — 2026-12-24

The v0.2.0 documents listed several items as unverified or not gated. Earlier
runs existed but their logs were lost, so every item was re-checked on this
machine and the raw output is kept under `docs/verification/2026-12-24/`.

Environment unless stated otherwise: Windows 10, Python 3.10.4, MinGW gcc/g++
15.2.0, Node 24.13.0, Intel i7-7660U (2C/4T, AVX2, no AVX-512), Intel Iris Plus
640 (no NVIDIA GPU, no `nvcc`/`nvidia-smi`). WSL2 Ubuntu 24.04 provides gcc/g++
13.3, Python 3.12.3, numpy 1.26.4, pytest 7.4.4, jq 1.7 and bash, but no node.

## Result table

| Item | Re-checked status | Evidence |
|---|---|---|
| Linux execution of the C gates | **VERIFIED**: 20/20 gates PASS in 68.39 s under WSL Ubuntu (gcc 13.3) | `linux_c_gates.log` |
| Linux execution of node gates | **NOT RUN**: WSL has no node; the same gates already PASS on Windows Node 24.13 | header of `linux_c_gates.log` |
| Linux execution of numeric/pytest gates, POSIX `bench_repro.sh`, `run_bench_rope` | **VERIFIED with 2 environment failures** in the first pass: 40 PASS, 2 FAIL, 7 SKIP in 570.23 s. The 7 skips were the node gates (WSL has no node). `run_bench_rope` PASS (168.57 s). `bench_repro.sh` failed on stale musl binaries; after `--rebuild` the 3 C suites PASS and only the Python suite fails (WSL has no torch). `brainlab.gate_demo` failed because `omega_inference` is not installed in WSL; it PASSes with `omega-inference/src` on `PYTHONPATH`. A later serial triage at the refreshed pin passed all **57/57 offline gates** (log `offline_gate_triage.log`); the receipt is regenerated with `--jobs 4`. | `linux_offline_gates.log`, `linux_bench_repro_posix*.log`, `linux_brainlab_gate_demo*.log`, `offline_gate_triage.log` |
| macOS | **NOT POSSIBLE**: no Mac available | — |
| GPU/model paths | **NOT POSSIBLE**: Intel iGPU only, no CUDA toolkit | — |
| `xeno_mini.xeno` (XENOV1) | **VERIFIED on CPU** with the new `tools/xeno_mini_cpu.py`: container integrity PASS and coherent 20-token generation. The CUDA engine itself cannot run here (no NVIDIA GPU). | `xeno_mini_integrity.log`, `xeno_mini_cpu_selftest.log`, `xeno_mini_cpu_generate.log` |
| `TensorFold` | **NOT RUN**: 185 MB checkout not fetched; Apple Silicon/NVIDIA stack, CPU path needs AVX-512 which this CPU lacks | GitHub tree via `gh api` |
| `penspear` lab | **VERIFIED**: `GAUNTLET OK`, exit 0, in a temp copy with sibling `SpearVM`/`superspear` clones and a built kernels DLL | `penspear_full_audit.log` |
| `superspear` | **PARTIAL**: `node scripts/demo-compose.mjs` → `ALL PIPELINES OK` in 1 s; the full TS suite needs `npm` dependencies | `superspear_demo_compose.log` |
| `SpearVM` Python suite | **PARTIAL**: 540 passed, 9 skipped, 3 failed in 414.46 s; `test_counters` passes after adding the DLL directory, `test_sdist_compile` spawns a subprocess without it, and `test_xnt` needs the absent `qwen4_xnt` | `spearvm_pytest.log`, `spearvm_pytest_dll_rerun.log` |
| `pomerado` | **PARTIAL**: 2 dependency-free TS checks PASS; browser/live tests need npm + Chromium + OpenAI key | `pomerado_check_workflows.log`, `pomerado_check_public_content.log` |
| `omarchy-xeno` | **VERIFIED** on Linux: `validate_plugin: OK (dev.bahira.xeno ...)` with jq 1.7 | `omarchy_validate_plugin.log` |
| `xeno-gpu` | **PARTIAL**: CPU SIMT PASS; Node XV7 decoder PASS on the `xeno-bench` fixture; CUDA/WebGPU not run | `xeno_gpu_cpu_simt.log`, `xeno_gpu_node_decode.log` |
| `xeno-prototypes` #8 (POSIX-only) | **VERIFIED** on WSL Linux: `Accessed=200/2048 pages (9.8%) … memcmp=OK (0)` | `linux_prototype08.log` |
| `pip install -e .` | **VERIFIED** with modern pip/setuptools: `xeno-harness 0.2.0`, selftest 29/29 | `editable_install.log` |
| `xeno-arch` / `xeno-jepa` gates | **VERIFIED on Windows through the harness**: 8/8 PASS at the refreshed pins (`xeno-arch ea8c652`, `xeno-jepa e7bf726`). The 6 `xeno-jepa` C gates were not re-run on Linux here; upstream CI covers Ubuntu. | `xeno_arch_pin_*.log`, `xeno_jepa_*.log` |
| Python 3.13+ | **PARTIAL**: 3.13 verified (20 tests OK, selftest 29/29); the 3.14 launcher points to a missing interpreter | `python_versions.log` |
| Online registry refresh and `drift --online` | **VERIFIED**: refresh 16.2 s found 92 repos including the harness; the harness is excluded and a later refresh added `xeno-codex`, so the registry now has 92 repos. At the time of that check: 89 match / 2 drift (`xeno-arch`, `xeno-jepa`, both refreshed). The last check found 1 drift (`experiments`, refreshed). | `refresh_registry_online.log`, `drift_online.json`, `drift_online_before_refresh.json` |
| `xeno_agentic_code.jsonl` | **VERIFIED** integrity: 255 records, 0 malformed, unique ids, 4 categories | `xeno_agentic_code_jsonl.log` |

## Details

### `xeno_mini.xeno`

The file is a `XENOV1` container from `xeno-arch`'s
`native/xeno_infer_engine.cu` (CUDA-only engine). Header:
`vocab=50257 d_model=640 n_layers=4 n_heads=8 d_ff=1280 max_seq=256 profile=1`,
`payload_bytes=67,395,840`. The payload size recomputes exactly, and the
payload CRC32C (`0x25c6b5be`) and Freivalds F61 (`0x1f2b1f41d2645f52`) both match
the header. Those dimensions imply exactly **45,447,040 parameters**
(13,107,200 in the backbone), matching the archived T4 result. The CUDA engine
needs an NVIDIA GPU and CUDA; this machine has neither, so the engine itself was
not run.

A CPU decoder was written instead: `tools/xeno_mini_cpu.py` re-implements the
documented XENOV1 kernels in NumPy (INT8 activation quantization, B243 ternary
GEMV, causal KV attention, B9 Lean4 GELU, tied BF16 LM head). Its selftest
passes the B243 LUT round-trip over the 243 valid codes (13 byte values are
unreachable by construction), recomputes 45,447,040 parameters and generates
tokens. Prompt `Once upon a time` (GPT-2 ids `7454,2402,257,640`) with 20 steps
produced `, there was a little girl named Lily. She loved to play with her toys
and play with her`. A 50-step run took 1.509 s, i.e. **33.14 tok/s** including
the 4-token prefill (~30 ms/token, single process, 2C/4T). The `--xvm-rr 8`
emulation (8 streams sharing one weight bank, one KV cache each) decoded 312
tokens in 14.568 s = **21.42 aggregate tok/s** (**2.68 tok/s per worker**,
`all_match=1`): round-robin divides throughput on CPU and has no VRAM metric;
it is not the T4 `2,519.9 tok/s` result. This is a semantic validation of the
checkpoint on CPU; it is not claimed bit-identical to the CUDA engine because
float summation order differs.

The archived T4 log (`xeno-arch` `results/xeno_real_model_t4_results.json`)
describes a same-size `/content/xeno_mini.xeno` with different hashes
(`crc32c=48ec8686`, `freivalds61=02169e2be1dd4c07`): the local file is a
different export, not the one measured on the T4. The same T4 stdout is replayed
verbatim in `xeno-arch` HEAD `docs/terminal_demo.svg`. The pinned `xeno-arch`
registry checkout (`23c46e1`) predates the engine; the format source is at
current HEAD (`73da55e`), inspected in a throwaway clone.

### `SpearVM`

The full Python suite needs the native kernels and JIT DLLs plus MinGW's
`libgomp-1.dll` on the DLL search path (Python 3.8+ ignores `PATH` for DLL
dependencies; `os.add_dll_directory` is required). With that, 540 tests passed,
9 skipped and 3 failed. `test_counters` passes in the targeted rerun; the
remaining two are environmental/external: `test_sdist_compile` spawns a
subprocess without the DLL directory, and `test_xnt` imports `qwen4_xnt`,
which is absent from the current `xeno` checkout.

### Linux and platform coverage

All 20 C gates passed on Linux through the same harness commands
(`--profile full --tag c`), and prototype #8 (`mmap`, POSIX-only) passed there
too. The full offline profile on Linux gave 40 PASS, 2 FAIL, 7 SKIP in 570.23 s:
the skips are the node gates (no node in WSL), `run_bench_rope` passed in
168.57 s, and the two failures were environmental:

- `xeno.bench_repro` used pre-existing Linux binaries linked against musl. After
  `bash bench_repro.sh --rebuild` the three C suites PASS (`585.88x`, `314.00x`,
  `6.03x` peaks, 0 misses); only the Python suite fails because WSL has no
  `torch`. The Windows run passes all four suites.
- `brainlab.gate_demo` imports `omega_inference`, which is installed on Windows
  but not in WSL. With `repos/omega-inference/src` on `PYTHONPATH` it prints the
  same three certificate lines and exits 0.

`xeno-gpu`'s CPU SIMT reference printed
`[XENO-GPU-SIMT32] memcmp=OK | exp=3680 B + sm=8192 B (72.46%)`; its JS decoder
was run against `xeno-bench`'s vendored `points.xv7`/`points.bf16` fixture
(N=393216): `T2 bit-exact: true (mismatches=0)`, `T1 cosine: 1.000000`,
`T0 finite: true`. macOS/GPU paths remain out of reach on this hardware.

### Packaging and online mode

Editable install works with current pip 26 + setuptools 80.9. A fresh venv's
bundled setuptools 58.1 silently produced an `UNKNOWN-0.0.0` package (no PEP 660
hook); exposing the newer setuptools fixed it. `refresh_registry.py` online mode
found `xeno-harness` itself as a new repository; it is now explicitly excluded
(the harness must not pin itself). The registry then had 91 repos; a later
refresh added `xeno-codex` (92) and moved `experiments`. Two repos had moved
earlier (`xeno-arch`, `xeno-jepa`) and their pins were refreshed.

### `xeno-arch` and `xeno-jepa` at HEAD

The registry was refreshed on 2026-12-24 to `xeno-arch` `ea8c652` and
`xeno-jepa` `e7bf726` (previous pins `23c46e1` / `e7cbbc62`). Pinned checkouts
were fetched for both. The README image with the Plato's Key × XVM v2 bridge is
`xeno-arch` `docs/xvm_plato_showcase.svg`.

- `xeno-arch` `tools/plato_donor_bridge.py --selftest`: PASS. `16→24`:
  `s=1.85`, `orth_err=2.66e-15`, `cos=1.0`, Top-1 `100%` vs raw `6.25%`;
  `24→16`: `s=0.72`, `orth_err=1.55e-15`, `cos=1.0`, Top-1 `100%` vs raw
  `3.125%`; `.plato` v1 CRC verified and 1-bit tamper rejected in both cases.
- `xeno-arch` pure pytest (`test_plato_donor_bridge.py`,
  `test_agentic_dataset.py`): 7 passed at the pin. The wider pytest subset needs
  sibling packages (first missing: `kernelforge`) and AVX-512 for native tests;
  the full suite was not run on this CPU.
- `xeno-jepa` at `e7bf726`: native scalar and AVX2 JEPA oracle tests PASS;
  XPv4 D=128 world model PASS (`99.61%` pruning on the clustered case, 32/32
  exact across 5 distributions); native dispatch + codec + world memory PASS;
  Lie transport / certified rollout PASS (`97.7%` and `21.3%` steps saved,
  exact); Procrustes/XPv4 invariance self-test PASS (`receipt_sha256
  d8a505db…`). All are now registered gates.
- Multi-donor Plato hub (`tools/plato_hub.py`) on the real `xeno_mini.xeno`
  embeddings (640D), deterministic anchor order after sorting:
  `Jeeves-Small-95M` (576D, 7,831 shared tokens) held-out Top-1 `0.244%`,
  Top-10 `1.951%` (raw `0.0%`), shared-bank Top-10 `0.244%`;
  `Qwen2.5-0.5B-Instruct` (896D, 42,257 shared) `0.366%` / `3.537%`
  (raw `0.244%`), bank Top-10 `0.488%`; `LFM2-350M` (1024D, 31,823 shared)
  `0.244%` / `3.171%` (raw `0.122%`), bank Top-10 `0.732%`. Every key has
  `orth_err` ~`1.2e-15`, is saved as `.plato` with CRC, and a 1-bit tamper is
  rejected. The image's `95.1%` Jeeves↔LFM3 result is donor-pair-specific and
  does **not** transfer to `xeno_mini`↔these donors. The first hub run exposed
  a reproducibility bug (anchor sampling followed randomized dict order); the
  tool now sorts token pairs before sampling.


