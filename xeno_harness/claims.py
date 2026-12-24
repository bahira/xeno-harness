"""Generic claims-manifest validation and census across checked-out repos.

A claims manifest is docs/data/claims_*.json carrying:
  {"date", "machine", "entries": [{"metric","value","unit","command","output","expected_range"}]}
Rules mirror bahira/xeno tests/test_bench_regression.py: required fields,
value inside expected_range, metric unique per manifest.
"""
from __future__ import annotations

import json
from pathlib import Path

REQUIRED_DOC = ("date", "machine", "entries")
REQUIRED_ENTRY = ("metric", "value", "unit", "command", "output", "expected_range")


def validate_claims_doc(doc, name: str = "claims.json") -> list[str]:
    problems: list[str] = []
    if not isinstance(doc, dict):
        return [f"{name}: not a JSON object"]
    for key in REQUIRED_DOC:
        if key not in doc:
            problems.append(f"{name}: missing '{key}'")
    entries = doc.get("entries")
    if not isinstance(entries, list):
        problems.append(f"{name}: 'entries' is not a list")
        return problems
    seen: dict[str, object] = {}
    for e in entries:
        if not isinstance(e, dict):
            problems.append(f"{name}: entry is not an object")
            continue
        metric = e.get("metric", "?")
        missing = [k for k in REQUIRED_ENTRY if k not in e]
        if missing:
            problems.append(f"{name}: {metric}: missing {missing}")
            continue
        rng = e["expected_range"]
        try:
            lo, hi = rng
            val = e["value"]
            in_range = lo <= val <= hi
        except (TypeError, ValueError):
            problems.append(f"{name}: {metric}: malformed expected_range {rng!r}")
            continue
        if not in_range:
            problems.append(
                f"{name}: {metric} = {val} outside {rng} - re-run `{e['command']}` and update the range if intended"
            )
        if metric in seen:
            problems.append(f"{name}: {metric}: duplicate metric")
        seen[metric] = e
    return problems


def census(repo_map: dict) -> dict:
    repos = []
    total_entries = 0
    total_problems = 0
    for name in sorted(repo_map):
        root = Path(repo_map[name]["path"])
        files = sorted((root / "docs" / "data").glob("claims_*.json"))
        if not files:
            continue
        problems: list[str] = []
        entries = 0
        dates: list[str] = []
        for f in files:
            try:
                doc = json.loads(f.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                problems.append(f"{f.name}: invalid JSON: {exc}")
                continue
            if isinstance(doc, dict):
                entries += len(doc.get("entries") or [])
                if doc.get("date"):
                    dates.append(str(doc["date"]))
            problems += validate_claims_doc(doc, f.name)
        repos.append({
            "repo": name,
            "files": [f.name for f in files],
            "entries": entries,
            "dates": dates,
            "problems": problems,
        })
        total_entries += entries
        total_problems += len(problems)
    return {
        "repos": repos,
        "totals": {"repos": len(repos), "entries": total_entries, "problems": total_problems},
    }
