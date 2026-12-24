# Receipts

Every `xeno-harness run` writes a JSON receipt (`schema:
xeno-harness.receipt.v1`) unless `--no-receipt` is passed. The format follows
the same convention as `bahira/xeno-audit-cli`:

1. Take the receipt object **without** `receipt_sha256`.
2. Serialise canonically: keys sorted lexicographically at every level,
   separators `,` and `:`, UTF-8, `ensure_ascii=False`, `allow_nan=False`.
3. `receipt_sha256 = sha256(canonical_bytes).hexdigest()`.

The stored JSON is pretty-printed; verification re-canonicalises the parsed
object, so whitespace-only edits keep the hash valid while any semantic edit
(value, key, result, ordering-insensitive content) invalidates it.

## Fields

| Field | Content |
|---|---|
| `schema` | `xeno-harness.receipt.v1` |
| `harness_version` | package version that produced the receipt (`0.2.0`) |
| `profile` | profile name, or `gates` when `--gate` was used |
| `jobs` | concurrency requested with `--jobs` (1 = serial) |
| `started_at`, `finished_at` | UTC timestamps (`%Y-%m-%dT%H:%M:%SZ`) |
| `duration_s` | wall time in seconds |
| `host` | `platform` (linux/darwin/win32), `platform_detail`, `machine`, `python`, `cpu_count` |
| `registry` | `snapshot_date`, SHA-256 of `repos.json` and `gates.json` as loaded |
| `repos` | for each repo touched by a selected gate: local `head`, registry `pin`, `pin_match` (bool), `dirty` (tracked files modified) |
| `results` | one entry per selected gate: `gate`, `title`, `repo`, `status`, `exit_code`, `duration_s`, `cmd` (rendered argv), `env` when the gate declares it, `output_sha256`, `output_bytes`, and `reason`/`tail` on failure or `reason` on skip, `matched` on regex hit |
| `summary` | counts: `pass`, `fail`, `skip`, `error`, `total` |
| `verdict` | `PASS`, `FAIL`, or `INCOMPLETE` |
| `receipt_sha256` | canonical SHA-256 as described above |

## Verify

```bash
python -m xeno_harness verify receipts/local-quick-v0.2-2026-12-24.json
python -m xeno_harness verify receipts/local-offline-v0.2-2026-12-24.json --require-pass
python -m xeno_harness verify receipts/local-full-heavy-v0.2-2026-12-24.json --require-pass
```

`verify` re-computes the hash and prints the verdict/summary. Exit code 0
means the hash is valid (and `PASS` if `--require-pass`); 1 means tampered,
malformed, missing, or non-PASS under `--require-pass`.

Programmatic:

```python
from xeno_harness.receipt import verify_receipt
ok, message = verify_receipt(receipt_dict)
```

## What a receipt proves — and does not

- It binds the registry content (via hashes), the exact local checkout HEADs,
  the rendered commands, the per-gate expectations and their outcomes into one
  tamper-evident digest.
- It is **integrity, not authentication**: anyone can regenerate a receipt
  with different content and a matching SHA-256. There is no signing key,
  no timestamping authority, no attestation service. Authenticity comes from
  where the receipt was published (this repo, a git commit, CI logs) and from
  re-running the gates yourself.
- The `output_sha256` covers the output of the single run on that host; it is
  not a reproducibility proof across machines (only the asserted regex/exit
  codes are machine-checked by the gate).
- `dirty: true` for a repo means its working tree had modified tracked files
  at run time; the gate result then describes that tree, not the pinned commit.
