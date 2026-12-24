"""Pin drift: local checkout HEAD vs pinned SHA, and online default-branch HEAD."""
from __future__ import annotations

import json
import subprocess

from .registry import Registry

_DRIFT_QUERY = """
query($owner:String!,$cursor:String){
  user(login:$owner){
    repositories(first:100, ownerAffiliations:[OWNER], after:$cursor,
                 orderBy:{field:PUSHED_AT, direction:DESC}){
      pageInfo{hasNextPage endCursor}
      nodes{ name defaultBranchRef{ target{ oid } } }
    }
  }
}
"""


def compare_pin(pinned: str, head: str | None) -> str:
    if not head:
        return "missing"
    return "match" if pinned == head else "drift"


def local_drift(registry: Registry, repo_map: dict) -> list[dict]:
    rows = []
    for r in registry.repo_list:
        name = r["name"]
        found = repo_map.get(name)
        head = found["head"] if found else None
        rows.append({
            "name": name,
            "tier": r["tier"],
            "pinned": r["pinned_sha"],
            "head": head,
            "state": compare_pin(r["pinned_sha"], head),
            "path": found["path"] if found else None,
        })
    return rows


def remote_heads(owner: str = "bahira") -> dict[str, str]:
    """Default-branch HEAD for every public repo of owner, via one paged gh GraphQL query."""
    heads: dict[str, str] = {}
    cursor = None
    for _ in range(20):
        cmd = ["gh", "api", "graphql", "-f", f"query={_DRIFT_QUERY}", "-F", f"owner={owner}"]
        if cursor:
            cmd += ["-F", f"cursor={cursor}"]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=60,
                               encoding="utf-8", errors="replace")
        except OSError as exc:
            raise RuntimeError(f"gh not available: {exc}") from exc
        if p.returncode != 0:
            raise RuntimeError(f"gh api graphql failed: {(p.stderr or p.stdout).strip()[:300]}")
        page = json.loads(p.stdout)["data"]["user"]["repositories"]
        for n in page["nodes"]:
            target = ((n.get("defaultBranchRef") or {}).get("target") or {})
            heads[n["name"]] = target.get("oid") or ""
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]
    return heads


def online_drift(registry: Registry) -> list[dict]:
    heads = remote_heads(registry.owner)
    rows = []
    for r in registry.repo_list:
        name = r["name"]
        head = heads.get(name) or None
        state = "absent" if not head else compare_pin(r["pinned_sha"], head)
        rows.append({
            "name": name,
            "tier": r["tier"],
            "pinned": r["pinned_sha"],
            "remote_head": head,
            "state": state,
        })
    return rows
