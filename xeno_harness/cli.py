"""xeno-harness command line interface."""
from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import time
from pathlib import Path

from . import __version__
from .claims import census
from .drift import local_drift, online_drift
from .papers import audit_papers
from .receipt import SCHEMA, utc_now, verify_receipt, write_receipt
from .registry import (
    PROFILES, TIERS, RegistryError, detect_tools, discover_repos, gate_skip_reason,
    load_registry, platform_key, search_roots, select_gates,
)
from .runner import run_gates, summarize, verdict_of
from .selftest import run_selftest

DEFAULT_RECEIPT_DIR = Path(__file__).resolve().parent.parent / "receipts"


def _fix_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def _table(rows: list[list[str]], headers: list[str]) -> str:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(str(cell)))
    lines = ["  ".join(str(h).ljust(widths[i]) for i, h in enumerate(headers)).rstrip()]
    for row in rows:
        lines.append("  ".join(str(c).ljust(widths[i]) for i, c in enumerate(row)).rstrip())
    return "\n".join(lines)


def _load(args):
    try:
        return load_registry(getattr(args, "registry_dir", None))
    except RegistryError as exc:
        print(f"xeno-harness: {exc}", file=sys.stderr)
        raise SystemExit(2)


def _ctx(args):
    reg = _load(args)
    roots = search_roots(getattr(args, "repos_dir", None) or ())
    tools = detect_tools()
    repo_map = discover_repos(reg, roots)
    return reg, roots, tools, repo_map


def cmd_repos(args) -> int:
    reg = _load(args)
    rows = reg.repo_list
    if args.tier:
        rows = [r for r in rows if r["tier"] == args.tier]
    if args.json:
        print(json.dumps(rows, indent=2, ensure_ascii=False))
        return 0
    table_rows = [
        [r["name"], r["tier"], r["pinned_sha"][:10], r.get("pushed_at", ""), r.get("language", ""),
         (r.get("description") or "")[:76]]
        for r in rows
    ]
    print(f"{len(rows)} repo(s) | owner {reg.owner} | snapshot {reg.snapshot_date} | "
          f"{reg.repos_doc.get('tier_counts')}")
    print(_table(table_rows, ["repo", "tier", "pinned", "pushed", "lang", "description"]))
    return 0


def cmd_gates(args) -> int:
    reg = _load(args)
    gates = select_gates(reg, args.profile, gate_ids=(), tags=tuple(args.tag or ()),
                         repos=tuple(args.repo or ()))
    if args.json:
        print(json.dumps(gates, indent=2, ensure_ascii=False))
        return 0
    rows = [
        [g["id"], g["repo"], ",".join(g.get("profiles", [])), f"{g.get('timeout_s', 120)}s",
         g.get("title", "")]
        for g in gates
    ]
    print(f"{len(gates)} gate(s) | profiles: {' '.join(PROFILES)}")
    print(_table(rows, ["gate", "repo", "profiles", "timeout", "title"]))
    return 0


def cmd_doctor(args) -> int:
    reg, roots, tools, repo_map = _ctx(args)
    readiness = []
    for g in reg.gates:
        reason = gate_skip_reason(g, repo_map, tools, allow_network=False)
        readiness.append({"gate": g["id"], "repo": g["repo"], "ready": reason is None, "reason": reason})
    info = {
        "harness_version": __version__,
        "python": platform.python_version(),
        "platform": platform_key(),
        "tools": tools,
        "registry": {
            "source_dir": reg.source_dir,
            "snapshot_date": reg.snapshot_date,
            "repos": len(reg.repo_list),
            "gates": len(reg.gates),
            "repos_sha256": reg.repos_sha256,
            "gates_sha256": reg.gates_sha256,
        },
        "search_roots": [str(r) for r in roots],
        "repos_found": [
            {"name": name, **{k: repo_map[name][k] for k in ("path", "head", "dirty", "pin_match")}}
            for name in sorted(repo_map)
        ],
        "gates": readiness,
    }
    if args.json:
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return 0

    print(f"xeno-harness {__version__} | Python {platform.python_version()} | platform {platform_key()} "
          f"| {platform.platform()}")
    tool_bits = []
    for name in ("git", "gcc", "g++", "bash", "powershell", "node", "pytest", "numpy", "torch", "gh"):
        t = tools.get(name, {})
        tool_bits.append(f"{name}:{'ok' if t.get('ok') else 'MISSING'}")
    print("tools: " + "  ".join(tool_bits))
    print(f"registry: {len(reg.repo_list)} repos (snapshot {reg.snapshot_date}), {len(reg.gates)} gates")
    print("search roots: " + "; ".join(str(r) for r in roots))
    print(f"repos found: {len(repo_map)}/{len(reg.repo_list)}")
    if repo_map:
        rows = [
            [name, repo_map[name]["path"], repo_map[name]["head"][:10] or "-",
             "MATCH" if repo_map[name]["pin_match"] else "DRIFT",
             "dirty" if repo_map[name]["dirty"] else "clean"]
            for name in sorted(repo_map)
        ]
        print(_table(rows, ["repo", "path", "head", "pin", "tree"]))
    ready = sum(1 for r in readiness if r["ready"])
    print(f"gates runnable now (no --allow-network): {ready}/{len(readiness)}")
    rows = [[("READY" if r["ready"] else "SKIP"), r["gate"], r["reason"] or ""] for r in readiness]
    print(_table(rows, ["state", "gate", "reason"]))
    return 0


def cmd_run(args) -> int:
    reg, roots, tools, repo_map = _ctx(args)
    if args.jobs < 1:
        print("xeno-harness: --jobs must be >= 1", file=sys.stderr)
        return 2
    try:
        gates = select_gates(reg, args.profile, gate_ids=tuple(args.gate or ()),
                             tags=tuple(args.tag or ()), repos=tuple(args.repo or ()))
    except ValueError as exc:
        print(f"xeno-harness: {exc}", file=sys.stderr)
        return 2
    if not gates:
        print("xeno-harness: no gates selected (check --profile/--gate/--repo/--tag)", file=sys.stderr)
        return 2

    started = utc_now()
    t0 = time.time()
    results = run_gates(
        gates, repo_map=repo_map, tools=tools, allow_network=args.allow_network,
        timeout_scale=args.timeout_scale, harness_root=str(Path(__file__).resolve().parent.parent),
        jobs=args.jobs,
    )
    elapsed = round(time.time() - t0, 3)
    finished = utc_now()
    summary = summarize(results)
    verdict = verdict_of(summary)

    for r in results:
        detail = r.get("matched") or r.get("reason") or ""
        dur = f"{r.get('duration_s', 0.0):.2f}s" if r["status"] != "SKIP" else "-"
        print(f"[{r['status']:<4}] {r['gate']:<32} {dur:>7}  {detail}")
        if r["status"] in ("FAIL", "ERROR") and r.get("tail") and args.verbose:
            print("       tail: " + r["tail"].replace("\n", "\n       "))

    used = sorted({g["repo"] for g in gates})
    repos_used = {}
    for name in used:
        entry = reg.repos[name]
        found = repo_map.get(name)
        repos_used[name] = {
            "head": found["head"] if found else None,
            "pin": entry["pinned_sha"],
            "pin_match": bool(found and found["pin_match"]),
            "dirty": found["dirty"] if found else None,
        }
    body = {
        "schema": SCHEMA,
        "harness_version": __version__,
        "profile": args.profile if not args.gate else "gates",
        "jobs": args.jobs,
        "started_at": started,
        "finished_at": finished,
        "duration_s": elapsed,
        "host": {
            "platform": platform_key(),
            "platform_detail": platform.platform(),
            "machine": platform.machine(),
            "python": platform.python_version(),
            "cpu_count": os.cpu_count(),
        },
        "registry": {
            "snapshot_date": reg.snapshot_date,
            "repos_sha256": reg.repos_sha256,
            "gates_sha256": reg.gates_sha256,
        },
        "repos": repos_used,
        "results": results,
        "summary": summary,
        "verdict": verdict,
    }

    if not args.no_receipt:
        if args.receipt:
            receipt_path = Path(args.receipt)
        else:
            stamp = utc_now().replace("-", "").replace(":", "")
            receipt_path = DEFAULT_RECEIPT_DIR / f"receipt-{stamp}.json"
        write_receipt(receipt_path, body)
        print(f"receipt: {receipt_path}")

    print(f"verdict: {verdict} | {summary['pass']} passed, {summary['fail']} failed, "
          f"{summary['skip']} skipped, {summary['error']} errors in {elapsed:.2f}s")
    return 0 if verdict == "PASS" else 1


def cmd_verify(args) -> int:
    path = Path(args.receipt)
    if not path.is_file():
        print(f"xeno-harness: receipt not found: {path}", file=sys.stderr)
        return 1
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"xeno-harness: cannot read receipt: {exc}", file=sys.stderr)
        return 1
    valid, msg = verify_receipt(doc)
    print(f"receipt: {path}")
    print(f"hash:    {'VALID' if valid else 'INVALID'} - {msg}")
    if valid:
        print(f"verdict: {doc.get('verdict')} | summary: {json.dumps(doc.get('summary', {}), sort_keys=True)}")
        print(f"run:     profile={doc.get('profile')} started={doc.get('started_at')} "
              f"harness={doc.get('harness_version')}")
    if not valid:
        return 1
    if args.require_pass and doc.get("verdict") != "PASS":
        return 1
    return 0


def cmd_drift(args) -> int:
    reg = _load(args)
    if args.online:
        try:
            rows = online_drift(reg)
        except RuntimeError as exc:
            print(f"xeno-harness: {exc}", file=sys.stderr)
            return 2
        key = "remote_head"
    else:
        roots = search_roots(args.repos_dir or ())
        repo_map = discover_repos(reg, roots)
        rows = local_drift(reg, repo_map)
        key = "head"
    if args.repo:
        rows = [r for r in rows if r["name"] in set(args.repo)]
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["state"]] = counts.get(r["state"], 0) + 1
    if args.json:
        print(json.dumps({"mode": "online" if args.online else "local", "counts": counts, "rows": rows},
                         indent=2, ensure_ascii=False))
    else:
        table_rows = [
            [r["name"], r["tier"], r["state"], r["pinned"][:10], (r.get(key) or "-")[:10],
             (r.get("path") or "")]
            for r in rows
        ]
        print(f"pin drift ({'online' if args.online else 'local'}) | "
              + " ".join(f"{k}={v}" for k, v in sorted(counts.items()))
              + f" | snapshot {reg.snapshot_date}")
        print(_table(table_rows, ["repo", "tier", "state", "pinned", "head", "path"]))
    if args.fail_on_drift and any(r["state"] in ("drift", "absent") for r in rows):
        return 1
    return 0


def cmd_claims(args) -> int:
    reg = _load(args)
    roots = search_roots(args.repos_dir or ())
    repo_map = discover_repos(reg, roots)
    report = census(repo_map)
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        rows = [
            [r["repo"], str(r["entries"]), ",".join(r["files"]), str(len(r["problems"]))]
            for r in report["repos"]
        ]
        print(f"claims census | {report['totals']['repos']} repo(s), {report['totals']['entries']} entries, "
              f"{report['totals']['problems']} problem(s)")
        if rows:
            print(_table(rows, ["repo", "entries", "files", "problems"]))
        for r in report["repos"]:
            for p in r["problems"]:
                print(f"PROBLEM {r['repo']}: {p}")
    return 1 if report["totals"]["problems"] else 0


def cmd_papers(args) -> int:
    reg, roots, tools, repo_map = _ctx(args)
    name = args.repo_name
    if name not in reg.repos:
        print(f"xeno-harness: unknown repo {name!r}", file=sys.stderr)
        return 2
    found = repo_map.get(name)
    if not found:
        print(f"xeno-harness: repo '{name}' not checked out under searched roots", file=sys.stderr)
        return 2
    report = audit_papers(found["path"])
    report["head"] = found["head"]
    report["pin"] = reg.repos[name]["pinned_sha"]
    report["pin_match"] = bool(found.get("pin_match"))
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"papers audit: {name} @ {found['head'][:10] or '?'} (pin_match={report['pin_match']}) | "
              f"top md={report['top_md']} pdf={report['top_pdf']} pairs={len(report['pairs'])} "
              f"md_only={len(report['md_only'])} pdf_only={len(report['pdf_only'])}")
        print(f"pdfs checked={report['pdf_checked']} invalid={len(report['pdf_invalid'])} | "
              f"duplicate copies identical={len(report['duplicates_identical'])} "
              f"differ={len(report['duplicates_differ'])} | notebooks={report['notebooks_checked']} "
              f"code_cells={report['code_cells_checked']} notebook_problems={len(report['notebook_problems'])}")
        if report["md_only"]:
            print("md only (no pdf): " + ", ".join(report["md_only"]))
        if report["duplicates_differ"]:
            print("copies differ between papers/ and papers/pdf/: " + ", ".join(report["duplicates_differ"]))
        for p in report["problems"]:
            print(f"PROBLEM {p}")
        print(f"papers audit: {'PASS' if not report['problems'] else 'FAIL'} "
              f"({len(report['problems'])} problem(s))")
    return 0 if not report["problems"] else 1


def cmd_selftest(args) -> int:
    checks = run_selftest()
    for c in checks:
        print(f"[{'PASS' if c['ok'] else 'FAIL'}] {c['name']}" + (f": {c['detail']}" if c['detail'] else ""))
    failed = sum(1 for c in checks if not c["ok"])
    print(f"selftest: {len(checks) - failed}/{len(checks)} checks passed")
    return 0 if failed == 0 else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="xeno-harness",
        description="Deterministic CPU control plane for the XENO ecosystem: pinned provenance, "
                    "executable gates, claim-drift checks and SHA-256 receipts.",
    )
    p.add_argument("--version", action="version", version=f"xeno-harness {__version__}")
    p.add_argument("--registry-dir", default=None, help="override the registry directory")
    sub = p.add_subparsers(dest="command", required=True)

    def add_repos_dir(sp, dest="repos_dir"):
        sp.add_argument("--repos-dir", dest=dest, action="append", default=[],
                        help="directory containing XENO repo checkouts (repeatable)")

    sp = sub.add_parser("repos", help="list the pinned ecosystem registry")
    sp.add_argument("--tier", choices=TIERS)
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_repos)

    sp = sub.add_parser("gates", help="list the gate catalogue")
    sp.add_argument("--profile", default="all", choices=list(PROFILES) + ["all"])
    sp.add_argument("--repo", action="append")
    sp.add_argument("--tag", action="append")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_gates)

    sp = sub.add_parser("doctor", help="environment, local checkouts and gate readiness")
    add_repos_dir(sp)
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_doctor)

    sp = sub.add_parser("run", help="run gates and write a signed receipt")
    sp.add_argument("--profile", default="quick", choices=list(PROFILES) + ["all"])
    sp.add_argument("--gate", action="append", default=[], help="run this gate id (repeatable; overrides --profile)")
    sp.add_argument("--tag", action="append", default=[], help="only gates carrying this tag")
    sp.add_argument("--repo", action="append", default=[], help="only gates of this repo")
    add_repos_dir(sp)
    sp.add_argument("--receipt", default=None, help="receipt path (default receipts/receipt-<utc>.json)")
    sp.add_argument("--no-receipt", action="store_true")
    sp.add_argument("--allow-network", action="store_true", help="allow gates that need network")
    sp.add_argument("--timeout-scale", type=float, default=1.0)
    sp.add_argument("--jobs", type=int, default=1,
                    help="run up to N gates concurrently; results keep selection order")
    sp.add_argument("--verbose", "-v", action="store_true")
    sp.set_defaults(func=cmd_run)

    sp = sub.add_parser("verify", help="verify a receipt hash and print its verdict")
    sp.add_argument("receipt")
    sp.add_argument("--require-pass", action="store_true")
    sp.set_defaults(func=cmd_verify)

    sp = sub.add_parser("drift", help="compare pinned SHAs with local checkouts or live GitHub heads")
    sp.add_argument("--online", action="store_true", help="query GitHub via gh GraphQL (one paged call)")
    sp.add_argument("--repo", action="append")
    add_repos_dir(sp)
    sp.add_argument("--json", action="store_true")
    sp.add_argument("--fail-on-drift", action="store_true")
    sp.set_defaults(func=cmd_drift)

    sp = sub.add_parser("claims", help="census + validation of docs/data/claims_*.json in local checkouts")
    add_repos_dir(sp)
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_claims)

    sp = sub.add_parser("papers", help="offline audit of a checkout's papers corpus (pairs, PDFs, notebooks)")
    sp.add_argument("repo_name", nargs="?", default="xeno")
    add_repos_dir(sp)
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_papers)

    sp = sub.add_parser("selftest", help="hermetic self-checks (no network, no repos, no compiler)")
    sp.set_defaults(func=cmd_selftest)

    return p


def main(argv: list[str] | None = None) -> int:
    _fix_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
