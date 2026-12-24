"""Registry loading and validation, local repo discovery, tool detection."""
from __future__ import annotations

import importlib.util
import json
import os
import platform
import re
import shutil
import subprocess
import sys
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
DEFAULT_REGISTRY_DIR = PACKAGE_DIR / "registry"

REPOS_SCHEMA = "xeno-harness.repos.v1"
GATES_SCHEMA = "xeno-harness.gates.v1"
PROFILES = ("quick", "offline", "full")
TIERS = ("core", "harness", "companion", "satellite", "research", "archive")
ALLOWED_NEEDS = ("python", "git", "gcc", "g++", "bash", "powershell", "node", "pytest", "numpy",
                 "torch", "gh", "network")
ALLOWED_PLATFORMS = ("linux", "darwin", "win32")

_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_GH_URL_RE = re.compile(r"^https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?$")


class RegistryError(RuntimeError):
    """Raised when registry/repos.json or registry/gates.json is invalid."""


def registry_dir() -> Path:
    env = os.environ.get("XENO_HARNESS_REGISTRY_DIR")
    return Path(env) if env else DEFAULT_REGISTRY_DIR


def platform_key() -> str:
    if sys.platform.startswith("win"):
        return "win32"
    if sys.platform == "darwin":
        return "darwin"
    return "linux"


def _read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def validate_registry(repos_doc: dict, gates_doc: dict) -> list[str]:
    """Return a list of human-readable problems (empty means valid)."""
    problems: list[str] = []

    if not isinstance(repos_doc, dict):
        return ["repos.json: not a JSON object"]
    if repos_doc.get("schema") != REPOS_SCHEMA:
        problems.append(f"repos.json: schema {repos_doc.get('schema')!r} != {REPOS_SCHEMA!r}")
    repos = repos_doc.get("repos")
    if not isinstance(repos, list) or not repos:
        problems.append("repos.json: 'repos' must be a non-empty list")
        repos = []

    names: dict[str, dict] = {}
    for i, r in enumerate(repos):
        if not isinstance(r, dict) or not isinstance(r.get("name"), str) or not r["name"]:
            problems.append(f"repos[{i}]: missing string 'name'")
            continue
        name = r["name"]
        if name in names:
            problems.append(f"repo {name}: duplicate name")
        names[name] = r
        if r.get("tier") not in TIERS:
            problems.append(f"repo {name}: bad tier {r.get('tier')!r}")
        if not isinstance(r.get("url"), str) or not _GH_URL_RE.match(r["url"]):
            problems.append(f"repo {name}: url must match https://github.com/<owner>/<repo>")
        if not _SHA_RE.match(r.get("pinned_sha") or ""):
            problems.append(f"repo {name}: pinned_sha must be 40 lowercase hex chars")
        if not isinstance(r.get("archived"), bool):
            problems.append(f"repo {name}: archived must be a bool")
        aliases = r.get("local_aliases")
        if aliases is not None and not (
            isinstance(aliases, list) and all(isinstance(a, str) and a for a in aliases)
        ):
            problems.append(f"repo {name}: local_aliases must be a list of non-empty strings")
    if repos_doc.get("count") != len(repos):
        problems.append(f"repos.json: count {repos_doc.get('count')!r} != {len(repos)}")
    tier_counts = repos_doc.get("tier_counts") or {}
    for tier in TIERS:
        actual = sum(1 for r in repos if isinstance(r, dict) and r.get("tier") == tier)
        if tier_counts.get(tier) != actual:
            problems.append(f"repos.json: tier_counts[{tier}] {tier_counts.get(tier)!r} != {actual}")

    if not isinstance(gates_doc, dict):
        problems.append("gates.json: not a JSON object")
        return problems
    if gates_doc.get("schema") != GATES_SCHEMA:
        problems.append(f"gates.json: schema {gates_doc.get('schema')!r} != {GATES_SCHEMA!r}")
    gates = gates_doc.get("gates")
    if not isinstance(gates, list) or not gates:
        problems.append("gates.json: 'gates' must be a non-empty list")
        return problems

    ids: set[str] = set()
    for i, g in enumerate(gates):
        if not isinstance(g, dict):
            problems.append(f"gates[{i}]: not an object")
            continue
        gid = g.get("id")
        where = f"gate {gid or i}"
        if not isinstance(gid, str) or not gid:
            problems.append(f"gates[{i}]: missing string 'id'")
            continue
        if gid in ids:
            problems.append(f"{where}: duplicate id")
        ids.add(gid)
        for key in ("repo", "title", "why", "source"):
            if not isinstance(g.get(key), str) or not g[key].strip():
                problems.append(f"{where}: missing non-empty '{key}'")
        if g.get("repo") not in names:
            problems.append(f"{where}: unknown repo {g.get('repo')!r}")
        profs = g.get("profiles")
        if not isinstance(profs, list) or not profs or any(p not in PROFILES for p in profs):
            problems.append(f"{where}: profiles must be a non-empty subset of {list(PROFILES)}")
        cmd = g.get("cmd")
        if not (isinstance(cmd, list) and cmd and all(isinstance(a, str) for a in cmd)):
            problems.append(f"{where}: cmd must be a non-empty list of strings")
        cmd_win = g.get("cmd_windows")
        if cmd_win is not None and not (
            isinstance(cmd_win, list) and cmd_win and all(isinstance(a, str) for a in cmd_win)
        ):
            problems.append(f"{where}: cmd_windows must be a non-empty list of strings")
        env = g.get("env")
        if env is not None and not (
            isinstance(env, dict) and all(isinstance(k, str) and k
                                        and isinstance(v, str) for k, v in env.items())
        ):
            problems.append(f"{where}: env must be an object of string values")
        expect = g.get("expect")
        if not isinstance(expect, dict):
            problems.append(f"{where}: expect must be an object")
        else:
            if "exit" in expect and not isinstance(expect["exit"], int):
                problems.append(f"{where}: expect.exit must be an int")
            for key in ("output_regex", "output_not_regex"):
                rx = expect.get(key)
                if rx is not None:
                    try:
                        re.compile(rx)
                    except (re.error, TypeError) as exc:
                        problems.append(f"{where}: expect.{key} invalid: {exc}")
        timeout = g.get("timeout_s", 120)
        if not isinstance(timeout, (int, float)) or timeout <= 0:
            problems.append(f"{where}: timeout_s must be a positive number")
        needs = g.get("needs", [])
        if not isinstance(needs, list) or any(n not in ALLOWED_NEEDS for n in needs):
            problems.append(f"{where}: needs must be a subset of {list(ALLOWED_NEEDS)}")
        plats = g.get("platforms", [])
        if not isinstance(plats, list) or any(p not in ALLOWED_PLATFORMS for p in plats):
            problems.append(f"{where}: platforms must be a subset of {list(ALLOWED_PLATFORMS)}")
        tags = g.get("tags", [])
        if not isinstance(tags, list) or any(not isinstance(t, str) for t in tags):
            problems.append(f"{where}: tags must be a list of strings")

    return problems


class Registry:
    def __init__(self, repos_doc: dict, gates_doc: dict, repos_sha256: str, gates_sha256: str,
                 source_dir: str = ""):
        self.repos_doc = repos_doc
        self.gates_doc = gates_doc
        self.repo_list: list[dict] = repos_doc["repos"]
        self.repos: dict[str, dict] = {r["name"]: r for r in self.repo_list}
        self.gates: list[dict] = list(gates_doc["gates"])
        self.repos_sha256 = repos_sha256
        self.gates_sha256 = gates_sha256
        self.source_dir = source_dir

    @property
    def owner(self) -> str:
        return self.repos_doc.get("owner", "bahira")

    @property
    def snapshot_date(self) -> str:
        return self.repos_doc.get("snapshot_date", "")


def load_registry(directory: str | os.PathLike | None = None) -> Registry:
    d = Path(directory) if directory else registry_dir()
    repos_path = d / "repos.json"
    gates_path = d / "gates.json"
    if not repos_path.is_file():
        raise RegistryError(f"missing registry file: {repos_path}")
    if not gates_path.is_file():
        raise RegistryError(f"missing registry file: {gates_path}")
    repos_doc = _read_json(repos_path)
    gates_doc = _read_json(gates_path)
    problems = validate_registry(repos_doc, gates_doc)
    if problems:
        raise RegistryError("invalid registry:\n  - " + "\n  - ".join(problems))
    import hashlib
    return Registry(
        repos_doc,
        gates_doc,
        hashlib.sha256(repos_path.read_bytes()).hexdigest(),
        hashlib.sha256(gates_path.read_bytes()).hexdigest(),
        str(d),
    )


def select_gates(registry: Registry, profile: str = "quick", gate_ids: tuple[str, ...] = (),
                 tags: tuple[str, ...] = (), repos: tuple[str, ...] = ()) -> list[dict]:
    if profile != "all" and profile not in PROFILES:
        raise ValueError(f"unknown profile {profile!r}; choose one of {list(PROFILES) + ['all']}")
    out = []
    for g in registry.gates:
        if gate_ids:
            if g["id"] not in gate_ids:
                continue
        elif profile != "all" and profile not in g.get("profiles", []):
            continue
        if repos and g["repo"] not in repos:
            continue
        if tags and not (set(tags) & set(g.get("tags", []))):
            continue
        out.append(g)
    return out


# ---------------------------------------------------------------- repo discovery

def search_roots(extra: tuple[str, ...] | list[str] = ()) -> list[Path]:
    """Directories searched for checked-out XENO repos, in priority order."""
    home = Path(__file__).resolve().parent.parent
    candidates: list[Path] = [Path(p) for p in extra]
    env = os.environ.get("XENO_REPOS_DIR", "")
    candidates += [Path(p) for p in env.split(os.pathsep) if p]
    candidates += [home.parent, home / "repos", Path.cwd()]
    out: list[Path] = []
    seen: set[str] = set()
    for c in candidates:
        try:
            key = str(c.resolve())
        except OSError:
            continue
        if key not in seen and c.is_dir():
            seen.add(key)
            out.append(c)
    return out


def _git(args: list[str], cwd: Path, timeout: float = 15.0) -> str | None:
    try:
        p = subprocess.run(["git", *args], cwd=str(cwd), capture_output=True, text=True,
                           timeout=timeout, encoding="utf-8", errors="replace")
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout.strip() if p.returncode == 0 else None


def _remote_name(url: str) -> str:
    u = (url or "").strip().rstrip("/")
    if u.endswith(".git"):
        u = u[:-4]
    return u.rsplit("/", 1)[-1].rsplit(":", 1)[-1].lower()


def inspect_checkout(path: Path, expected_name: str) -> dict | None:
    """Return checkout info when path is a git clone of expected repo, else None."""
    origin = _git(["config", "--get", "remote.origin.url"], path)
    if origin is None or _remote_name(origin) != expected_name.lower():
        return None
    head = _git(["rev-parse", "HEAD"], path) or ""
    porcelain = _git(["status", "--porcelain", "--untracked-files=no"], path) or ""
    return {
        "path": str(Path(path).resolve()),
        "remote": origin,
        "head": head,
        "dirty": bool(porcelain.strip()),
    }


def discover_repos(registry: Registry, roots: list[Path]) -> dict[str, dict]:
    found: dict[str, dict] = {}
    for r in registry.repo_list:
        name = r["name"]
        dirnames = [name] + list(r.get("local_aliases") or [])
        for root in roots:
            hit = None
            for dn in dirnames:
                cand = Path(root) / dn
                if not cand.is_dir():
                    continue
                info = inspect_checkout(cand, name)
                if info:
                    hit = info
                    break
            if hit:
                hit["name"] = name
                hit["pin_match"] = bool(hit["head"]) and hit["head"] == r["pinned_sha"]
                found[name] = hit
                break
    return found


# ---------------------------------------------------------------- tools & gates

def _version_of(cmd: str) -> dict:
    exe = shutil.which(cmd)
    if not exe:
        return {"ok": False, "path": None, "version": None}
    try:
        p = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=10,
                           encoding="utf-8", errors="replace")
        lines = (p.stdout or p.stderr or "").strip().splitlines()
        return {"ok": bool(lines) or p.returncode == 0, "path": exe,
                "version": lines[0][:120] if lines else ""}
    except (OSError, subprocess.SubprocessError):
        return {"ok": False, "path": exe, "version": None}


def detect_tools() -> dict[str, dict]:
    tools: dict[str, dict] = {}
    tools["python"] = {"ok": True, "path": sys.executable, "version": platform.python_version()}
    tools["git"] = _version_of("git")
    tools["gcc"] = _version_of("gcc")
    tools["g++"] = _version_of("g++")
    bash = shutil.which("bash")
    tools["bash"] = {"ok": bash is not None, "path": bash, "version": None}
    pw = shutil.which("pwsh") or shutil.which("powershell")
    tools["powershell"] = {"ok": pw is not None, "path": pw, "version": None}
    tools["gh"] = _version_of("gh")
    tools["node"] = _version_of("node")
    for mod in ("pytest", "numpy", "torch"):
        tools[mod] = {"ok": importlib.util.find_spec(mod) is not None, "path": None, "version": None}
    tools["network"] = {"ok": False, "path": None, "version": None}
    return tools


def gate_skip_reason(gate: dict, repo_map: dict, tools: dict, allow_network: bool) -> str | None:
    """Return why this gate cannot run right now, or None when it is runnable."""
    plats = gate.get("platforms") or []
    if plats and platform_key() not in plats:
        return f"platform {platform_key()} not in {plats}"
    if gate["repo"] not in repo_map:
        return f"repo '{gate['repo']}' not checked out in searched roots"
    for need in gate.get("needs", []):
        if need == "network":
            if not allow_network:
                return "needs network (pass --allow-network)"
            continue
        t = tools.get(need)
        if not t or not t.get("ok"):
            return f"missing requirement: {need}"
    return None


def _render_arg(arg, ctx: dict) -> str:
    s = str(arg)
    for key, val in ctx.items():
        s = s.replace("{" + key + "}", str(val))
    return s


def render_cmd(gate: dict, ctx: dict, plat: str | None = None) -> list[str]:
    plat = plat or platform_key()
    tmpl = gate.get("cmd_windows") if (plat == "win32" and gate.get("cmd_windows")) else gate["cmd"]
    return [_render_arg(arg, ctx) for arg in tmpl]


def render_env(gate: dict, ctx: dict) -> dict:
    """Render the optional per-gate environment overrides with the same templates."""
    return {str(k): _render_arg(v, ctx) for k, v in (gate.get("env") or {}).items()}
