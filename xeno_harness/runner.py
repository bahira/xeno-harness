"""Gate execution: render commands, run, evaluate expectations, collect results."""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .registry import gate_skip_reason, render_cmd, render_env

TAIL_CHARS = 1200


def _as_text(data) -> str:
    if data is None:
        return ""
    if isinstance(data, bytes):
        return data.decode("utf-8", errors="replace")
    return str(data)


def combined_output(stdout: str, stderr: str) -> str:
    if stdout and stderr:
        return stdout + ("" if stdout.endswith("\n") else "\n") + stderr
    return stdout or stderr or ""


def tail(text: str, n: int = TAIL_CHARS) -> str:
    text = (text or "").strip()
    return text if len(text) <= n else "..." + text[-n:]


def _line_of(text: str, start: int, end: int) -> str:
    ls = text.rfind("\n", 0, start) + 1
    le = text.find("\n", end)
    if le == -1:
        le = len(text)
    return text[ls:le].strip()[:300]


def evaluate_expect(expect: dict, rc: int, output: str) -> tuple[bool, str | None, str]:
    """Return (ok, reason, matched_line)."""
    reasons: list[str] = []
    matched = ""
    want = expect.get("exit", 0)
    if rc != want:
        reasons.append(f"exit code {rc} != expected {want}")
    rx = expect.get("output_regex")
    if rx:
        m = re.search(rx, output, re.MULTILINE)
        if m:
            matched = _line_of(output, m.start(), m.end())
        else:
            reasons.append(f"output_regex not matched: {rx}")
    bx = expect.get("output_not_regex")
    if bx:
        m = re.search(bx, output, re.MULTILINE)
        if m:
            reasons.append(f"output_not_regex matched: {m.group(0)[:80]!r}")
            if not matched:
                matched = _line_of(output, m.start(), m.end())
    return (not reasons), ("; ".join(reasons) if reasons else None), matched


def _run_one(gate: dict, repo_map: dict, tools: dict, allow_network: bool,
             timeout_scale: float, harness_root: str, python: str, tmpd: str) -> dict:
    base = {"gate": gate["id"], "title": gate.get("title", ""), "repo": gate["repo"]}
    reason = gate_skip_reason(gate, repo_map, tools, allow_network)
    if reason:
        return {**base, "status": "SKIP", "exit_code": None, "duration_s": 0.0, "reason": reason}

    repo_dir = repo_map[gate["repo"]]["path"]
    safe_id = re.sub(r"[^A-Za-z0-9_.-]", "_", gate["id"])
    gate_tmp = Path(tmpd) / safe_id
    gate_tmp.mkdir(parents=True, exist_ok=True)
    ctx = {"python": python, "repo": repo_dir, "harness": harness_root, "tmp": str(gate_tmp)}
    cmd = render_cmd(gate, ctx)
    gate_env = render_env(gate, ctx)
    if gate_env:
        base["env"] = gate_env
    timeout = float(gate.get("timeout_s", 120)) * float(timeout_scale)

    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.update(gate_env)

    t0 = time.perf_counter()
    try:
        p = subprocess.run(cmd, cwd=repo_dir, env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        dur = round(time.perf_counter() - t0, 3)
        out = combined_output(p.stdout or "", p.stderr or "")
        ok, why, matched = evaluate_expect(gate.get("expect", {}), p.returncode, out)
        res = {**base, "status": "PASS" if ok else "FAIL", "exit_code": p.returncode,
               "duration_s": dur, "cmd": cmd,
               "output_sha256": hashlib.sha256(out.encode("utf-8")).hexdigest(),
               "output_bytes": len(out.encode("utf-8"))}
        if matched:
            res["matched"] = matched
        if why:
            res["reason"] = why
            res["tail"] = tail(out)
    except subprocess.TimeoutExpired as exc:
        dur = round(time.perf_counter() - t0, 3)
        out = combined_output(_as_text(exc.stdout), _as_text(exc.stderr))
        res = {**base, "status": "FAIL", "exit_code": None, "duration_s": dur, "cmd": cmd,
               "reason": f"timeout after {timeout:g}s",
               "output_sha256": hashlib.sha256(out.encode("utf-8")).hexdigest(),
               "tail": tail(out)}
    except OSError as exc:
        dur = round(time.perf_counter() - t0, 3)
        res = {**base, "status": "ERROR", "exit_code": None, "duration_s": dur,
               "cmd": cmd, "reason": f"failed to launch: {exc}"}
    return res


def run_gates(gates: list[dict], *, repo_map: dict, tools: dict, allow_network: bool = False,
              timeout_scale: float = 1.0, harness_root: str | None = None,
              python: str | None = None, jobs: int = 1) -> list[dict]:
    """Run each runnable gate; never raises for a failing gate.

    ``jobs > 1`` runs up to that many gates concurrently in threads (each gate
    is its own subprocess + temp dir). Results keep the selection order.
    """
    python = python or sys.executable
    harness_root = str(harness_root or Path(__file__).resolve().parent.parent)
    jobs = max(1, int(jobs or 1))

    with tempfile.TemporaryDirectory(prefix="xeno-harness-") as tmpd:
        def task(gate: dict) -> dict:
            return _run_one(gate, repo_map, tools, allow_network, timeout_scale,
                            harness_root, python, tmpd)

        if jobs == 1 or len(gates) <= 1:
            return [task(g) for g in gates]
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=min(jobs, len(gates))) as pool:
            return list(pool.map(task, gates))


def summarize(results: list[dict]) -> dict:
    counts = {"pass": 0, "fail": 0, "skip": 0, "error": 0}
    for r in results:
        key = r["status"].lower()
        counts[key] = counts.get(key, 0) + 1
    counts["total"] = len(results)
    return counts


def verdict_of(summary: dict) -> str:
    if summary.get("fail", 0) or summary.get("error", 0):
        return "FAIL"
    if summary.get("pass", 0):
        return "PASS"
    return "INCOMPLETE"
