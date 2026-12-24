#!/usr/bin/env python3
"""Fetch the repositories a gate selection needs, at their pinned SHAs.

Uses the same selection rules as `xeno-harness run`, then performs a shallow
fetch-by-SHA into <dest>/<name> (network required). Existing checkouts are
left untouched and reported, never rewritten.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from xeno_harness.registry import load_registry, select_gates  # noqa: E402


def _git(dest: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(dest), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def fetch_pinned(name: str, url: str, sha: str, branch: str, dest: Path) -> tuple[bool, str]:
    if (dest / ".git").exists():
        head = _git(dest, "rev-parse", "HEAD").stdout.strip()
        return True, f"present at {head[:10] or '?'} (left untouched; pinned {sha[:10]})"
    dest.mkdir(parents=True, exist_ok=True)
    try:
        init = subprocess.run(["git", "init", "-q", str(dest)], capture_output=True, text=True)
        if init.returncode != 0:
            raise RuntimeError(init.stderr.strip())
        remote = _git(dest, "remote", "add", "origin", url)
        if remote.returncode != 0:
            raise RuntimeError(remote.stderr.strip())
        fetched = _git(dest, "fetch", "--depth", "1", "origin", sha)
        if fetched.returncode != 0 and branch:
            fetched = _git(dest, "fetch", "--depth", "1", "origin", branch)
        if fetched.returncode != 0:
            raise RuntimeError((fetched.stderr or fetched.stdout).strip()[:300])
        co = _git(dest, "checkout", "-q", "--detach", sha)
        if co.returncode != 0:
            raise RuntimeError((co.stderr or co.stdout).strip()[:300])
        return True, f"fetched pinned {sha[:10]}"
    except (OSError, RuntimeError) as exc:
        shutil.rmtree(dest, ignore_errors=True)
        return False, str(exc)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dest", type=Path, default=ROOT / "repos")
    ap.add_argument("--profile", default="quick", choices=("quick", "offline", "full", "all"))
    ap.add_argument("--gate", action="append", default=[])
    ap.add_argument("--tier", action="append", default=[])
    ap.add_argument("--repo", action="append", default=[])
    ap.add_argument("--registry-dir", default=None)
    args = ap.parse_args()

    reg = load_registry(args.registry_dir)
    if args.repo:
        unknown = [n for n in args.repo if n not in reg.repos]
        if unknown:
            print(f"unknown repo(s): {', '.join(unknown)}", file=sys.stderr)
            return 2
        names = sorted(set(args.repo))
    elif args.tier:
        names = sorted(r["name"] for r in reg.repo_list if r["tier"] in args.tier)
    else:
        gates = select_gates(reg, args.profile, gate_ids=tuple(args.gate))
        names = sorted({g["repo"] for g in gates})
    if not names:
        print("no repos selected", file=sys.stderr)
        return 2

    args.dest.mkdir(parents=True, exist_ok=True)
    failed = 0
    for name in names:
        r = reg.repos[name]
        ok, msg = fetch_pinned(name, r["url"], r["pinned_sha"], r.get("branch", ""), args.dest / name)
        print(f"[{'OK' if ok else 'FAIL'}] {name}: {msg}")
        failed += 0 if ok else 1
    print(f"{len(names) - failed}/{len(names)} repo(s) at pinned SHA under {args.dest}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
