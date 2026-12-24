"""Unit tests for xeno-harness (stdlib unittest; also collected by pytest)."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from xeno_harness.claims import validate_claims_doc
from xeno_harness.drift import compare_pin
from xeno_harness.papers import audit_papers, notebook_problems, pdf_problem
from xeno_harness.receipt import SCHEMA, canonical_bytes, sign_receipt, verify_receipt, write_receipt
from xeno_harness.registry import (
    RegistryError, load_registry, render_cmd, render_env, select_gates, validate_registry,
)
from xeno_harness.runner import evaluate_expect, run_gates, summarize, verdict_of
from xeno_harness.selftest import run_selftest


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.reg = load_registry()

    def test_registry_is_valid_and_pinned(self):
        self.assertGreaterEqual(len(self.reg.repo_list), 80)
        for r in self.reg.repo_list:
            self.assertEqual(len(r["pinned_sha"]), 40, r["name"])

    def test_profiles_are_nested(self):
        quick = {g["id"] for g in select_gates(self.reg, "quick")}
        offline = {g["id"] for g in select_gates(self.reg, "offline")}
        full = {g["id"] for g in select_gates(self.reg, "full")}
        self.assertTrue(quick <= offline <= full)
        self.assertTrue(quick)

    def test_explicit_gate_selection(self):
        got = select_gates(self.reg, "quick", gate_ids=("xeno.claims_replay",))
        self.assertEqual([g["id"] for g in got], ["xeno.claims_replay"])

    def test_validation_rejects_bad_pin_and_unknown_repo(self):
        repos = json.loads(json.dumps(self.reg.repos_doc))
        gates = json.loads(json.dumps(self.reg.gates_doc))
        repos["repos"][0]["pinned_sha"] = "not-a-sha"
        gates["gates"][0]["repo"] = "no-such-repo"
        problems = validate_registry(repos, gates)
        self.assertTrue(any("pinned_sha" in p for p in problems))
        self.assertTrue(any("unknown repo" in p for p in problems))

    def test_template_rendering(self):
        gate = {"cmd": ["{python}", "{repo}/x"], "cmd_windows": ["win", "{python}"],
                "env": {"PYTHONPATH": "{repo}/src"}}
        self.assertEqual(render_cmd(gate, {"python": "PY", "repo": "R"}, plat="linux"), ["PY", "R/x"])
        self.assertEqual(render_cmd(gate, {"python": "PY", "repo": "R"}, plat="win32"), ["win", "PY"])
        self.assertEqual(render_env(gate, {"repo": "R"}), {"PYTHONPATH": "R/src"})

    def test_validation_rejects_bad_env(self):
        repos = json.loads(json.dumps(self.reg.repos_doc))
        gates = json.loads(json.dumps(self.reg.gates_doc))
        gates["gates"][0]["env"] = {"PYTHONPATH": 3}
        problems = validate_registry(repos, gates)
        self.assertTrue(any("env" in p for p in problems))


class RunnerTests(unittest.TestCase):
    def _run(self, gates, **kw):
        with tempfile.TemporaryDirectory() as td:
            repo_map = {"fake": {"name": "fake", "path": td, "head": "0" * 40, "dirty": False,
                                 "pin_match": True}}
            tools = kw.pop("tools", {"python": {"ok": True}})
            return run_gates(gates, repo_map=repo_map, tools=tools, **kw)

    def test_expectation_evaluation(self):
        ok, why, matched = evaluate_expect({"exit": 0, "output_regex": r"done \d+"}, 0, "x\ndone 42\ny")
        self.assertTrue(ok)
        self.assertIsNone(why)
        self.assertEqual(matched, "done 42")
        self.assertFalse(evaluate_expect({"exit": 0}, 2, "")[0])
        self.assertFalse(evaluate_expect({"exit": 0, "output_not_regex": "FAIL"}, 0, "FAIL")[0])

    def test_runner_statuses(self):
        base = {"repo": "fake", "title": "t", "profiles": ["quick"], "timeout_s": 10,
                "why": "w", "source": "s"}
        gates = [
            {**base, "id": "a.pass", "cmd": ["{python}", "-c", "print('ok 3/3')"],
             "expect": {"exit": 0, "output_regex": r"ok \d+/\d+"}},
            {**base, "id": "a.fail", "cmd": ["{python}", "-c", "import sys; sys.exit(4)"],
             "expect": {"exit": 0}},
            {**base, "id": "a.skip", "repo": "ghost", "cmd": ["{python}", "-c", "print(1)"],
             "expect": {"exit": 0}},
        ]
        res = {r["gate"]: r for r in self._run(gates)}
        self.assertEqual(res["a.pass"]["status"], "PASS")
        self.assertEqual(res["a.fail"]["status"], "FAIL")
        self.assertEqual(res["a.skip"]["status"], "SKIP")
        self.assertEqual(verdict_of(summarize(res.values())), "FAIL")

    def test_skip_when_tool_missing(self):
        gate = {"id": "g.gcc", "repo": "fake", "title": "t", "cmd": ["gcc", "-v"], "needs": ["gcc"],
                "expect": {"exit": 0}, "timeout_s": 10, "why": "w", "source": "s"}
        res = self._run([gate])
        self.assertEqual(res[0]["status"], "SKIP")
        self.assertIn("gcc", res[0]["reason"])

    def test_parallel_jobs_keep_order(self):
        base = {"repo": "fake", "title": "t", "profiles": ["quick"], "timeout_s": 10,
                "why": "w", "source": "s", "expect": {"exit": 0}}
        gates = [{**base, "id": f"p.{i}", "cmd": ["{python}", "-c", f"print('{i}')"]} for i in range(4)]
        res = self._run(gates, jobs=4)
        self.assertEqual([r["gate"] for r in res], ["p.0", "p.1", "p.2", "p.3"])
        self.assertTrue(all(r["status"] == "PASS" for r in res))
        self.assertIs(type(self._run(gates[:1], jobs=4)[0]["duration_s"]), float)

    def test_gate_env_is_rendered_and_applied(self):
        gate = {"id": "e.env", "repo": "fake", "title": "t", "timeout_s": 10, "why": "w",
                "source": "s", "env": {"XENO_TEST_ENV": "ok-{tmp}"},
                "cmd": ["{python}", "-c", "import os; print(os.environ.get('XENO_TEST_ENV'))"],
                "expect": {"exit": 0, "output_regex": r"ok-"}}
        res = self._run([gate])[0]
        self.assertEqual(res["status"], "PASS")
        self.assertTrue(res["env"]["XENO_TEST_ENV"].startswith("ok-"))


class ReceiptTests(unittest.TestCase):
    def test_sign_verify_and_tamper(self):
        body = {"schema": SCHEMA, "value": 7}
        signed = sign_receipt(body)
        self.assertEqual(verify_receipt(signed), (True, "receipt sha256 valid"))
        signed["value"] = 8
        self.assertFalse(verify_receipt(signed)[0])

    def test_canonical_form(self):
        self.assertEqual(canonical_bytes({"b": 1, "a": 2}), b'{"a":2,"b":1}')

    def test_write_receipt_roundtrip(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "sub" / "r.json"
            write_receipt(path, {"schema": SCHEMA, "n": 1})
            doc = json.loads(path.read_text(encoding="utf-8"))
            self.assertTrue(verify_receipt(doc)[0])
            self.assertEqual(len(doc["receipt_sha256"]), 64)


class ClaimsTests(unittest.TestCase):
    def test_valid_and_invalid(self):
        entry = {"metric": "m", "value": 1.0, "unit": "x", "command": "c", "output": "o",
                 "expected_range": [0.5, 2.0]}
        doc = {"date": "2026-12-24", "machine": "unit", "entries": [entry]}
        self.assertEqual(validate_claims_doc(doc), [])
        bad = {"date": "2026-12-24", "machine": "unit", "entries": [dict(entry, value=9.0)]}
        self.assertTrue(any("outside" in p for p in validate_claims_doc(bad)))
        dup = {"date": "d", "machine": "m", "entries": [entry, dict(entry)]}
        self.assertTrue(any("duplicate" in p for p in validate_claims_doc(dup)))


class PapersTests(unittest.TestCase):
    @staticmethod
    def _pdf() -> bytes:
        return b"%PDF-1.4\n" + b"x" * 1024 + b"\n%%EOF\n"

    def test_pdf_problem_rules(self):
        with tempfile.TemporaryDirectory() as td:
            good = Path(td) / "good.pdf"
            good.write_bytes(self._pdf())
            self.assertIsNone(pdf_problem(good))
            small = Path(td) / "small.pdf"
            small.write_bytes(b"%PDF-1.4\n%%EOF")
            self.assertIn("too small", pdf_problem(small))
            notpdf = Path(td) / "bad.pdf"
            notpdf.write_bytes(b"x" * 2000)
            self.assertIn("%PDF-", pdf_problem(notpdf))
            noeof = Path(td) / "noeof.pdf"
            noeof.write_bytes(b"%PDF-1.4\n" + b"x" * 2000)
            self.assertIn("%%EOF", pdf_problem(noeof))

    def test_notebook_skips_magic_cells(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "n.ipynb"
            nb = {"cells": [
                {"cell_type": "code", "source": ["%matplotlib inline\n", "x = 1\n"]},
                {"cell_type": "code", "source": "x += 1"},
                {"cell_type": "markdown", "source": "# t"},
            ]}
            p.write_text(json.dumps(nb), encoding="utf-8")
            self.assertEqual(notebook_problems(p), (1, []))

    def test_audit_flags_unpaired_and_differing_copies(self):
        with tempfile.TemporaryDirectory() as td:
            papers = Path(td) / "papers"
            (papers / "pdf").mkdir(parents=True)
            (papers / "a.md").write_text("# a", encoding="utf-8")
            (papers / "a.pdf").write_bytes(self._pdf())
            other = self._pdf().replace(b"xxxx", b"yyyy", 1)
            (papers / "pdf" / "a.pdf").write_bytes(other)
            (papers / "lone.pdf").write_bytes(self._pdf())
            (papers / "mdonly.md").write_text("# m", encoding="utf-8")
            rep = audit_papers(td)
            self.assertEqual(rep["duplicates_differ"], ["a"])
            self.assertEqual(rep["md_only"], ["mdonly"])
            self.assertEqual(rep["pdf_only"], ["lone"])
            self.assertTrue(any("lone" in p for p in rep["problems"]))
            self.assertEqual(rep["pairs"], ["a"])


class DriftTests(unittest.TestCase):
    def test_compare_pin(self):
        a, b = "a" * 40, "b" * 40
        self.assertEqual(compare_pin(a, a), "match")
        self.assertEqual(compare_pin(a, b), "drift")
        self.assertEqual(compare_pin(a, None), "missing")


class SelftestTests(unittest.TestCase):
    def test_selftest_all_green(self):
        failed = [c for c in run_selftest() if not c["ok"]]
        self.assertEqual(failed, [])


if __name__ == "__main__":
    unittest.main()
