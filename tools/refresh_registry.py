#!/usr/bin/env python3
"""Build registry/repos.json: the pinned XENO ecosystem inventory.

Input is a GitHub GraphQL snapshot of the owner's repositories (nodes with
name, description, pushedAt, stargazerCount, isArchived, primaryLanguage,
diskUsage, homepageUrl, url, defaultBranchRef). Use --snapshot for an offline
file, or --online to page the owner's repositories through `gh api graphql`.

Only metadata is stored. No secrets, no tokens, no clone paths.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REGISTRY_DIR = ROOT / "xeno_harness" / "registry"
OUT = REGISTRY_DIR / "repos.json"

SCHEMA = "xeno-harness.repos.v1"

# Selection: anything XENO / XPv4 by name, description or topic.
SELECT_NAME = re.compile(
    r"^(xeno|xpv4|xen0|xenocodec|xenocc|omega-inference|kernel-forge|superspear|"
    r"spearvm|tensorfold|pomerado|penspear|brainlab|experiments|browser-bot)",
    re.I,
)
SELECT_TEXT = re.compile(r"\bXENO\b|\bXPv4\b|bit-exact lossless BF16|BF16 compression", re.I)

# Curated tiers. Archive wins over everything (isArchived).
HARNESS = {
    "xeno-audit-cli", "xeno-bench", "xeno-showcase", "xeno-papers",
    "xeno-codex-v8-repro", "xen0", "xeno-monetization-hub",
}
CORE = {
    "xeno", "xeno-osfs", "xeno-lang", "xeno-llamacpp", "xeno-jepa", "xeno-arch",
    "xeno-db", "xeno-video", "xeno-kernel", "xeno-browser", "xenocodec",
    "xenocc", "xeno-cli", "xeno-exact-numerics", "xeno-unified4k",
    "xeno-photon", "xeno-zcomp",
}
COMPANION = {
    "omega-inference", "kernel-forge", "superspear", "SpearVM", "TensorFold",
    "pomerado", "penspear", "brainlab", "experiments", "browser-bot-mcp",
}
# Local checkout aliases: repo name -> directory names seen on real machines.
LOCAL_ALIASES = {"xeno": ["XENO-2765", "xeno-2765"]}

EXCLUDE = {"bahira", "xeno-harness"}  # the profile repo itself and the harness (no self-pin)

TIER_ORDER = ["core", "harness", "companion", "satellite", "research", "archive"]

QUERY = """
query($owner:String!,$cursor:String){
  user(login:$owner){
    repositories(first:100, ownerAffiliations:[OWNER], after:$cursor,
                 orderBy:{field:PUSHED_AT, direction:DESC}){
      pageInfo{hasNextPage endCursor}
      nodes{
        name description pushedAt stargazerCount isArchived isFork
        primaryLanguage{name} diskUsage homepageUrl url
        repositoryTopics(first:12){nodes{topic{name}}}
        defaultBranchRef{name target{oid}}
      }
    }
  }
}
"""


def gh_graphql(owner: str) -> list[dict]:
    nodes: list[dict] = []
    cursor = None
    for _ in range(20):
        cmd = ["gh", "api", "graphql", "-f", f"query={QUERY}", "-F", f"owner={owner}"]
        if cursor:
            cmd += ["-F", f"cursor={cursor}"]
        raw = subprocess.run(cmd, capture_output=True, text=True, check=True).stdout
        page = json.loads(raw)["data"]["user"]["repositories"]
        nodes += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
    return nodes


def load_snapshot(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if isinstance(data, dict):
        # accept {data:{user:{repositories:{nodes:[...]}}}} or {repos:[...]}
        if "repos" in data:
            return data["repos"]
        return data["data"]["user"]["repositories"]["nodes"]
    return data


def selected(node: dict) -> bool:
    topics = [t["topic"]["name"] for t in ((node.get("repositoryTopics") or {}).get("nodes") or [])]
    hay = " ".join([node.get("name") or "", node.get("description") or "", " ".join(topics)])
    return bool(SELECT_NAME.search(node.get("name") or "") or SELECT_TEXT.search(hay))


def tier_of(node: dict) -> str:
    name = node["name"]
    if node.get("isArchived"):
        return "archive"
    if name in HARNESS:
        return "harness"
    if name in CORE:
        return "core"
    if name in COMPANION:
        return "companion"
    if name.lower().startswith("xpv4-"):
        return "research"
    return "satellite"


def build(nodes: list[dict], owner: str, snapshot_date: str) -> dict:
    repos = []
    for n in nodes:
        if n["name"] in EXCLUDE or not selected(n):
            continue
        ref = n.get("defaultBranchRef") or {}
        oid = ((ref.get("target") or {}).get("oid")) or ""
        entry = {
            "name": n["name"],
            "url": n.get("url") or f"https://github.com/{owner}/{n['name']}",
            "tier": tier_of(n),
            "pinned_sha": oid,
            "branch": ref.get("name") or "",
            "pushed_at": (n.get("pushedAt") or "")[:10],
            "archived": bool(n.get("isArchived")),
            "language": ((n.get("primaryLanguage") or {}).get("name")) or "",
            "stars": int(n.get("stargazerCount") or 0),
            "size_kb": int(n.get("diskUsage") or 0),
            "homepage": n.get("homepageUrl") or "",
            "description": (n.get("description") or "").strip(),
        }
        aliases = LOCAL_ALIASES.get(n["name"])
        if aliases:
            entry["local_aliases"] = aliases
        repos.append(entry)
    repos.sort(key=lambda r: (TIER_ORDER.index(r["tier"]), r["name"].lower()))
    counts = {t: sum(1 for r in repos if r["tier"] == t) for t in TIER_ORDER}
    return {
        "schema": SCHEMA,
        "owner": owner,
        "snapshot_date": snapshot_date,
        "source": "GitHub GraphQL, default-branch HEAD at snapshot time",
        "note": "Pinned SHAs are a snapshot, not a claim of latest. Run `xeno-harness drift --online` to see movement.",
        "tiers": TIER_ORDER,
        "count": len(repos),
        "tier_counts": counts,
        "repos": repos,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--snapshot", type=Path, help="GraphQL snapshot JSON (offline)")
    ap.add_argument("--owner", default="bahira")
    ap.add_argument("--date", required=True, help="snapshot date YYYY-MM-DD")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()

    nodes = load_snapshot(args.snapshot) if args.snapshot else gh_graphql(args.owner)
    doc = build(nodes, args.owner, args.date)
    args.out.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {args.out}: {doc['count']} repos {doc['tier_counts']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
