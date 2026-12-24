"""Canonical JSON, SHA-256 receipt signing and verification.

Same canonicalisation convention as bahira/xeno-audit-cli: sort keys,
compact separators, UTF-8; the receipt hash covers every field except
``receipt_sha256`` itself.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
from pathlib import Path

SCHEMA = "xeno-harness.receipt.v1"


def utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def canonical_bytes(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sign_receipt(body: dict) -> dict:
    if "receipt_sha256" in body:
        raise ValueError("body already carries receipt_sha256")
    signed = dict(body)
    signed["receipt_sha256"] = sha256_hex(canonical_bytes(body))
    return signed


def verify_receipt(doc: dict) -> tuple[bool, str]:
    if not isinstance(doc, dict):
        return False, "receipt is not a JSON object"
    if doc.get("schema") != SCHEMA:
        return False, f"unexpected schema {doc.get('schema')!r}"
    claimed = doc.get("receipt_sha256")
    if not isinstance(claimed, str) or len(claimed) != 64:
        return False, "missing or malformed receipt_sha256"
    body = {k: v for k, v in doc.items() if k != "receipt_sha256"}
    try:
        computed = sha256_hex(canonical_bytes(body))
    except (TypeError, ValueError) as exc:
        return False, f"receipt not canonicalisable: {exc}"
    if claimed != computed:
        return False, f"sha256 mismatch: claimed {claimed[:16]}... computed {computed[:16]}..."
    return True, "receipt sha256 valid"


def write_receipt(path: str | Path, body: dict) -> dict:
    signed = sign_receipt(body)
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(signed, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return signed
