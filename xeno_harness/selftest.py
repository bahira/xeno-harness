"""Hermetic self-checks: no network, no external repos, no compiler required."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from .claims import validate_claims_doc
from .drift import compare_pin
from .receipt import SCHEMA, canonical_bytes, sign_receipt, verify_receipt
from .registry import load_registry, render_cmd, select_gates
from .runner import run_gates, summarize, verdict_of


def _runner_checks(add) -> None:
    base = {
        "repo": "fake",
        "title": "synthetic",
        "profiles": ["quick"],
        "timeout_s": 15,
        "why": "selftest",
        "source": "selftest",
    }
    py = "{python}"
    gates = [
        {**base, "id": "s.pass", "cmd": [py, "-c", "print('ALL GOOD 7/7')"],
         "expect": {"exit": 0, "output_regex": r"ALL GOOD \d+/\d+"}},
        {**base, "id": "s.fail_exit", "cmd": [py, "-c", "import sys; sys.exit(3)"],
         "expect": {"exit": 0}},
        {**base, "id": "s.fail_regex", "cmd": [py, "-c", "print('nope')"],
         "expect": {"exit": 0, "output_regex": "MUST_APPEAR"}},
        {**base, "id": "s.forbidden", "cmd": [py, "-c", "print('status: FAIL')"],
         "expect": {"exit": 0, "output_not_regex": r"\bFAIL\b"}},
        {**base, "id": "s.timeout", "cmd": [py, "-c", "import time; time.sleep(5)"],
         "expect": {"exit": 0}, "timeout_s": 0.4},
        {**base, "id": "s.skip_repo", "repo": "ghost", "cmd": [py, "-c", "print('x')"],
         "expect": {"exit": 0}},
        {**base, "id": "s.skip_tool", "cmd": [py, "-c", "print('x')"],
         "expect": {"exit": 0}, "needs": ["gcc"]},
        {**base, "id": "s.skip_net", "cmd": [py, "-c", "print('x')"],
         "expect": {"exit": 0}, "needs": ["network"]},
    ]
    with tempfile.TemporaryDirectory(prefix="xeno-harness-selftest-") as td:
        repo_map = {"fake": {"name": "fake", "path": td, "head": "0" * 40, "dirty": False, "pin_match": True}}
        tools = {"python": {"ok": True}, "gcc": {"ok": False}}
        results = run_gates(gates, repo_map=repo_map, tools=tools, allow_network=False)
    by = {r["gate"]: r for r in results}

    add("runner: PASS on exit 0 + regex", by["s.pass"]["status"] == "PASS"
        and "ALL GOOD 7/7" in by["s.pass"].get("matched", ""), by["s.pass"].get("matched"))
    add("runner: FAIL on unexpected exit code", by["s.fail_exit"]["status"] == "FAIL"
        and "exit code 3" in by["s.fail_exit"].get("reason", ""), by["s.fail_exit"].get("reason"))
    add("runner: FAIL on missing regex", by["s.fail_regex"]["status"] == "FAIL"
        and "output_regex" in by["s.fail_regex"].get("reason", ""), by["s.fail_regex"].get("reason"))
    add("runner: FAIL on forbidden output", by["s.forbidden"]["status"] == "FAIL"
        and "output_not_regex" in by["s.forbidden"].get("reason", ""), by["s.forbidden"].get("reason"))
    add("runner: FAIL on timeout", by["s.timeout"]["status"] == "FAIL"
        and "timeout" in by["s.timeout"].get("reason", ""), by["s.timeout"].get("reason"))
    add("runner: SKIP when repo missing", by["s.skip_repo"]["status"] == "SKIP",
        by["s.skip_repo"].get("reason"))
    add("runner: SKIP when tool missing", by["s.skip_tool"]["status"] == "SKIP",
        by["s.skip_tool"].get("reason"))
    add("runner: SKIP when network not allowed", by["s.skip_net"]["status"] == "SKIP",
        by["s.skip_net"].get("reason"))
    summary = summarize(results)
    add("runner: summary counts", summary == {"pass": 1, "fail": 4, "skip": 3, "error": 0, "total": 8},
        json.dumps(summary))
    add("runner: verdict FAIL when a gate fails", verdict_of(summary) == "FAIL", verdict_of(summary))
    add("runner: verdict INCOMPLETE when all skipped",
        verdict_of(summarize([by["s.skip_repo"]])) == "INCOMPLETE", "")


def _receipt_checks(add) -> None:
    body = {"schema": SCHEMA, "x": 1, "results": [{"a": 2}]}
    signed = sign_receipt(body)
    ok, msg = verify_receipt(signed)
    add("receipt: sign/verify round-trip", ok and len(signed["receipt_sha256"]) == 64, msg)
    tampered = dict(signed)
    tampered["x"] = 2
    ok2, msg2 = verify_receipt(tampered)
    add("receipt: tamper detection", not ok2, msg2)
    add("receipt: canonical JSON is key-sorted and compact",
        canonical_bytes({"b": 1, "a": 2}) == b'{"a":2,"b":1}', "")
    add("receipt: signer refuses double-signing",
        _raises(lambda: sign_receipt(signed)), "")


def _raises(fn) -> bool:
    try:
        fn()
    except Exception:
        return True
    return False


def _claims_checks(add) -> None:
    good = {
        "date": "2026-12-24", "machine": "unit", "entries": [
            {"metric": "m1", "value": 1.5, "unit": "x", "command": "c", "output": "o",
             "expected_range": [1.0, 2.0]},
        ],
    }
    add("claims: valid manifest has no problems", validate_claims_doc(good) == [], "")
    bad = json.loads(json.dumps(good))
    bad["entries"][0]["value"] = 9.0
    bad["entries"].append(dict(good["entries"][0], metric="m1"))
    bad["entries"].append({"metric": "m2"})
    problems = validate_claims_doc(bad)
    add("claims: out-of-range value detected", any("outside" in p for p in problems), problems[:1])
    add("claims: duplicate metric detected", any("duplicate" in p for p in problems), "")
    add("claims: missing field detected", any("missing" in p for p in problems), "")


def _drift_and_render_checks(add) -> None:
    a, b = "a" * 40, "b" * 40
    add("drift: compare_pin match/drift/missing",
        compare_pin(a, a) == "match" and compare_pin(a, b) == "drift" and compare_pin(a, None) == "missing", "")
    gate = {"cmd": ["{python}", "-c", "{tmp}"], "cmd_windows": ["win", "{python}"]}
    add("render: posix cmd templates",
        render_cmd(gate, {"python": "PY", "tmp": "T"}, plat="linux") == ["PY", "-c", "T"], "")
    add("render: windows override",
        render_cmd(gate, {"python": "PY", "tmp": "T"}, plat="win32") == ["win", "PY"], "")


def run_selftest() -> list[dict]:
    checks: list[dict] = []

    def add(name: str, ok: bool, detail="") -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail or "")[:300]})

    try:
        reg = load_registry()
        add("registry: loads and validates", True, f"{len(reg.repo_list)} repos, {len(reg.gates)} gates")
    except Exception as exc:  # noqa: BLE001 - selftest reports any loader failure
        add("registry: loads and validates", False, exc)
        reg = None

    if reg is not None:
        quick = {g["id"] for g in select_gates(reg, "quick")}
        offline = {g["id"] for g in select_gates(reg, "offline")}
        everything = {g["id"] for g in select_gates(reg, "all")}
        add("registry: quick profile is non-empty", bool(quick), f"{len(quick)} gates")
        add("registry: quick subset of offline subset of all",
            quick <= offline <= everything, f"{len(quick)} / {len(offline)} / {len(everything)}")
        add("registry: explicit --gate overrides profile",
            [g["id"] for g in select_gates(reg, "quick", gate_ids=("xeno.bench_repro",))] == ["xeno.bench_repro"]
            or not any(g["id"] == "xeno.bench_repro" for g in reg.gates), "")

    _runner_checks(add)
    _receipt_checks(add)
    _claims_checks(add)
    _drift_and_render_checks(add)
    return checks
