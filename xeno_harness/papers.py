"""Offline audit of a papers corpus inside a XENO checkout.

Checks only what is mechanically verifiable without network or heavy tools:
top-level Markdown/PDF pairing, PDF header/trailer/size sanity, duplicate
top-level vs ``papers/pdf`` copies (SHA-256), and notebook code-cell syntax
(the same rule as ``xeno``'s ``tests/test_notebooks_syntax.py``: cells using
IPython magics ``%`` / ``!`` are skipped).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

PDF_MIN_BYTES = 1024


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def pdf_problem(path: Path) -> str | None:
    try:
        size = path.stat().st_size
        with path.open("rb") as f:
            head = f.read(5)
            f.seek(max(0, size - 1024))
            tail = f.read(1024)
    except OSError as exc:
        return f"unreadable: {exc}"
    if size < PDF_MIN_BYTES:
        return f"too small ({size} bytes)"
    if not head.startswith(b"%PDF-"):
        return f"missing %PDF- header ({head!r})"
    if b"%%EOF" not in tail:
        return "missing %%EOF in last 1024 bytes"
    return None


def notebook_problems(path: Path) -> tuple[int, list[str]]:
    """Return (code cells compiled, problems)."""
    try:
        nb = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return 0, [f"invalid notebook JSON: {exc}"]
    if not isinstance(nb, dict) or not isinstance(nb.get("cells", []), list):
        return 0, ["not an nbformat object with 'cells'"]
    cells = 0
    problems: list[str] = []
    for i, cell in enumerate(nb.get("cells", [])):
        if not isinstance(cell, dict) or cell.get("cell_type") != "code":
            continue
        src = cell.get("source", [])
        src = "".join(src) if isinstance(src, list) else str(src)
        if any(line.lstrip().startswith(("%", "!")) for line in src.splitlines()):
            continue  # IPython magic / shell escape, not Python
        cells += 1
        try:
            compile(src, f"{path.name}:cell{i}", "exec")
        except SyntaxError as exc:
            problems.append(f"cell {i} does not compile: {exc.msg} (line {exc.lineno})")
    return cells, problems


def audit_papers(root: str | Path) -> dict:
    root = Path(root)
    papers = root / "papers"
    if not papers.is_dir():
        papers = root  # a papers-only repo keeps its Markdown/notebooks at the top level
    report: dict = {
        "repo": root.name,
        "papers_dir": str(papers),
        "top_md": 0,
        "top_pdf": 0,
        "pairs": [],
        "md_only": [],
        "pdf_only": [],
        "pdf_checked": 0,
        "pdf_invalid": [],
        "duplicates_identical": [],
        "duplicates_differ": [],
        "notebooks_checked": 0,
        "code_cells_checked": 0,
        "notebook_problems": [],
        "problems": [],
    }
    if not papers.is_dir():
        report["problems"].append("missing papers/ directory")
        return report
    top_md = {p.stem: p for p in sorted(papers.glob("*.md"))}
    top_pdf = {p.stem: p for p in sorted(papers.glob("*.pdf"))}
    report["top_md"] = len(top_md)
    report["top_pdf"] = len(top_pdf)
    for stem in sorted(set(top_md) | set(top_pdf)):
        if stem in top_md and stem in top_pdf:
            report["pairs"].append(stem)
        elif stem in top_md:
            report["md_only"].append(stem)
        else:
            report["pdf_only"].append(stem)
            report["problems"].append(f"papers/{stem}.pdf has no matching papers/{stem}.md")

    pdfs = sorted(papers.rglob("*.pdf"))
    report["pdf_checked"] = len(pdfs)
    for p in pdfs:
        why = pdf_problem(p)
        if why:
            rel = p.relative_to(papers).as_posix()
            report["pdf_invalid"].append({"path": rel, "reason": why})
            report["problems"].append(f"papers/{rel}: {why}")

    pdf_dir = papers / "pdf"
    for stem, top in sorted(top_pdf.items()):
        other = pdf_dir / f"{stem}.pdf"
        if other.is_file():
            if _sha256(top) == _sha256(other):
                report["duplicates_identical"].append(stem)
            else:
                report["duplicates_differ"].append(stem)

    notebooks = sorted((papers / "notebooks").glob("*.ipynb")) + sorted(papers.glob("*.ipynb"))
    for nb in notebooks:
        report["notebooks_checked"] += 1
        cells, problems = notebook_problems(nb)
        report["code_cells_checked"] += cells
        if problems:
            report["notebook_problems"].extend(problems)
            report["problems"].extend(f"{nb.relative_to(papers).as_posix()}: {p}" for p in problems)
    if not (report["top_md"] or report["top_pdf"] or report["notebooks_checked"]):
        report["problems"].append("no paper artifacts (Markdown, PDF or notebook) found")
    return report


def main(argv: list[str] | None = None) -> int:
    import sys
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print("usage: papers.py REPO_DIR [--json]")
        return 0 if args else 2
    as_json = "--json" in args
    paths = [a for a in args if a != "--json"]
    report = audit_papers(paths[0])
    if as_json:
        import json
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"papers audit: {report['repo']} | top md={report['top_md']} pdf={report['top_pdf']} "
              f"pairs={len(report['pairs'])} md_only={len(report['md_only'])} "
              f"pdf_only={len(report['pdf_only'])}")
        print(f"pdfs checked={report['pdf_checked']} invalid={len(report['pdf_invalid'])} | "
              f"duplicate copies identical={len(report['duplicates_identical'])} "
              f"differ={len(report['duplicates_differ'])} | notebooks={report['notebooks_checked']} "
              f"code_cells={report['code_cells_checked']} "
              f"notebook_problems={len(report['notebook_problems'])}")
        for p in report["problems"]:
            print(f"PROBLEM {p}")
        print(f"papers audit: {'PASS' if not report['problems'] else 'FAIL'} "
              f"({len(report['problems'])} problem(s))")
    return 0 if not report["problems"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
