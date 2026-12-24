#!/usr/bin/env python3
"""Compile one standalone C source and run it, for xeno-harness gates.

The harness stores the documented build flags as data; this helper only turns
them into a gcc command line, adds platform-specific flags, builds into a
private temp dir (never the pinned checkout) and forwards the program exit code.
"""
from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("src", nargs="+", help="C sources, relative to the current directory")
    ap.add_argument("--compiler", default="gcc")
    ap.add_argument("--cflags", default="")
    ap.add_argument("--win-cflags", default="", help="extra flags only on Windows")
    ap.add_argument("--libs", default="")
    ap.add_argument("--win-libs", default="", help="extra libs only on Windows")
    ap.add_argument("--include", action="append", default=[])
    ap.add_argument("--timeout", type=float, default=600.0)
    args = ap.parse_args(argv)

    win = sys.platform.startswith("win")
    cflags = shlex.split(args.cflags) + (shlex.split(args.win_cflags) if win else [])
    libs = shlex.split(args.libs) + (shlex.split(args.win_libs) if win else [])
    includes = [f"-I{p}" for p in args.include]

    with tempfile.TemporaryDirectory(prefix="cc-run-") as td:
        exe = Path(td) / (Path(args.src[0]).stem + (".exe" if win else ""))
        cmd = [args.compiler, *cflags, *includes, *args.src, "-o", str(exe), *libs]
        print("+ " + " ".join(cmd), flush=True)
        built = subprocess.run(cmd)
        if built.returncode != 0:
            return built.returncode
        try:
            return subprocess.run([str(exe)], timeout=args.timeout).returncode
        except subprocess.TimeoutExpired:
            print(f"cc_run: timeout after {args.timeout:g}s", file=sys.stderr)
            return 124


if __name__ == "__main__":
    raise SystemExit(main())
