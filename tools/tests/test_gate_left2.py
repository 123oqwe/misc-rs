import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_gate_left import OTHER, SHA, TOOLS, clean_audit, load_tool_module, nightly_doc, write_json


class CheapStepsLeft2Checks(unittest.TestCase):
    def _root(self, tmp):
        root = pathlib.Path(tmp) / "repo"
        (root / ".github/workflows").mkdir(parents=True)
        (root / ".github/workflows/manual.yml").write_text(
            "jobs:\n  nightly-list:\n    runs-on: ubuntu-24.04\n", encoding="utf-8")
        d = root / "target/gate/1"
        d.mkdir(parents=True)
        write_json(d / "audit/linux/drill-1.json", {"from": "drill"})
        return root, d

    def _audit(self, d, audit):
        (d / "step4-audit.raw.log").write_text(json.dumps(audit), encoding="utf-8")
        write_json(d / "step4-audit.meta.json", {
            "commit": SHA, "start": "2026-12-28T00:00:00Z",
            "end": "2026-12-28T00:00:01Z", "exit_code": 0,
            "raw": "step4-audit.raw.log"})

    def test_cheap_steps_missing_verdict_is_warning_not_failure(self):
        g = __import__("runpy").run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            root, d = self._root(tmp)
            item = {"id": "s1#1", "request": {"method": "POST", "what": "/orders", "at_ms": 1}}
            self._audit(d, clean_audit([item]))
            write_json(d / "nightly.json", nightly_doc([{
                "run": 9001, "commit": SHA, "skip": False,
                "jobs": {"scenarios": "success", "crash": "success", "faults": "success"},
                "needs_review": []}], SHA, SHA))
            out = g["cheap_steps_errors"](root, "1")
            self.assertFalse(any("needs a verdict" in x for x in out), out)
            self.assertFalse(any("nightly.json:" in x for x in out), out)

    def test_cheap_steps_keeps_violation_and_missing_nightly(self):
        g = __import__("runpy").run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            root, d = self._root(tmp)
            item = {"id": "s1#1", "request": {"method": "POST", "what": "/orders", "at_ms": 1}}
            self._audit(d, clean_audit([item]))
            out = g["cheap_steps_errors"](root, "1")
            self.assertTrue(any("nightly.json: no result" in x for x in out), out)
            write_json(d / "nightly.json", nightly_doc([{
                "run": 9001, "commit": SHA, "skip": False,
                "jobs": {"scenarios": "success", "crash": "success", "faults": "success"},
                "needs_review": []}], SHA, SHA))
            write_json(root / "docs/gates/1-verdicts.json", {
                "commit": SHA, "needs_review": {
                    "linux/s1#1": {"commit": SHA, "item": item, "verdict": "违规"}}})
            out = g["cheap_steps_errors"](root, "1")
            self.assertTrue(any("违规" in x or "violation" in x for x in out), out)


class NightlyLogErrorLeft2Checks(unittest.TestCase):
    def test_picker_skip_surfaces_log_download_error(self):
        mod = __import__("runpy").run_path(str(TOOLS / "gate_audit.py"))
        gl = mod["_picker_skip"].__globals__
        orig = gl["_gh_bytes"]
        gl["_gh_bytes"] = lambda *a, **k: (None, "gh api logs failed: boom")
        try:
            skip, err = mod["_picker_skip"]("", "o/r", 9001)
        finally:
            gl["_gh_bytes"] = orig
        self.assertFalse(skip)
        self.assertIn("gh api logs failed: boom", err)


class ProgMatchesLeft2Checks(unittest.TestCase):
    def test_full_path_and_package_compare_exactly_short_forms_still_work(self):
        plan = load_tool_module("gate_plan")
        m = plan._prog_matches
        self.assertTrue(m("tests/scenarios/x.py", "tests/scenarios/x.py"))
        self.assertFalse(m("tests/scenarios/x.py", "tests/other/x.py"))
        self.assertTrue(m("agent-cli::one", "crates/agent-cli/tests/one.rs"))
        self.assertFalse(m("agent-std::one", "crates/agent-cli/tests/one.rs"))
        self.assertTrue(m("x.T.test_a", "tests/scenarios/x.py"))
        self.assertTrue(m("x", "tests/scenarios/x.py"))
        self.assertTrue(m("x.py", "tests/scenarios/x.py"))


class PytestOutcomeLeft2Checks(unittest.TestCase):
    def test_result_word_and_unbalanced_skip_reason(self):
        mod = load_tool_module("gate_steps1")
        cases = [
            ("tests/a.py::test_x[a FAILED b] PASSED\n", "test_x", "pass"),
            ("tests/a.py::test_x XFAIL (known FAILED case)\n", "test_x", "pass"),
            ("tests/a.py::test_x SKIPPED (known ) issue)\n", "test_x", "skipped"),
            ("tests/a.py::test_x XFAIL (known ) issue)\n", "test_x", "pass"),
            ("tests/a.py::test_x[x) PASSED ([] SKIPPED (no key)\n", "test_x", "skipped"),
            ("tests/a.py::test_x[x/y ] XFAIL (] FAILED\n", "test_x", "fail"),
            ("tests/a.py::test_x[x/y ] XFAIL (]\n", "test_x", "pass"),
        ]
        for text, name, state in cases:
            status, entries = mod._parse_test_log_entries(text)
            self.assertEqual(status.get(name), state, (text, entries))
            self.assertFalse(any(n == "__unrecognized__" for _, n, _ in entries), entries)


class NightlyMissingAuditLeft2Checks(unittest.TestCase):
    def test_red_before_audit_kept_with_missing_systems_and_needs_verdict(self):
        mod = load_tool_module("gate_audit")
        ng = load_tool_module("gate_nightly")
        oj, ob = mod._run_jobs_full, mod._gh_bytes
        mod._run_jobs_full = lambda *a, **k: (
            {"scenarios": "failure", "crash": "failure", "faults": "failure"},
            [{"attempt": 1, "jobs": {}}], "")
        mod._gh_bytes = lambda *a, **k: (b"", "")
        orig_json = mod._gh_json
        mod._gh_json = lambda *a, **k: ({"artifacts": []}, "")
        try:
            row, err = mod._nightly_run_row("", "o/r", {
                "id": 9001, "head_sha": SHA, "conclusion": "failure",
                "created_at": "2026-01-01T00:00:00Z"}, allow_missing_audit=True)
        finally:
            mod._run_jobs_full, mod._gh_bytes, mod._gh_json = oj, ob, orig_json
        self.assertEqual(err, "")
        self.assertEqual(row.get("missing_audits"), ["linux", "macos", "windows"])
        row["system_jobs"] = {"linux": "failure", "macos": "failure", "windows": "failure"}
        doc = {"commit": SHA, "from": OTHER, "last_green": "", "runs": [row]}
        errors, _ = ng.nightly_errors(doc, {"commit": SHA}, "4", SHA)
        joined = "\n".join(errors)
        self.assertIn("audit/linux", joined)
        self.assertIn("missing audit has no verdict", joined)


class NightlyMissingAuditVerdictLeft2Checks(unittest.TestCase):
    def _row(self, mod):
        oj, ob, og = mod._run_jobs_full, mod._gh_bytes, mod._gh_json
        mod._run_jobs_full = lambda *a, **k: (
            {"scenarios": "failure", "crash": "failure", "faults": "failure"},
            [{"attempt": 1, "jobs": {}}], "")
        mod._gh_bytes = lambda *a, **k: (b"", "")
        mod._gh_json = lambda *a, **k: ({"artifacts": []}, "")
        try:
            row, err = mod._nightly_run_row("", "o/r", {
                "id": 9001, "head_sha": SHA, "conclusion": "failure",
                "created_at": "2026-01-01T00:00:00Z"}, allow_missing_audit=True)
        finally:
            mod._run_jobs_full, mod._gh_bytes, mod._gh_json = oj, ob, og
        self.assertEqual(err, "")
        row["system_jobs"] = {"linux": "failure", "macos": "failure", "windows": "failure"}
        return row

    def test_verdict_works_only_when_that_system_job_failed(self):
        mod = load_tool_module("gate_audit")
        ng = load_tool_module("gate_nightly")
        row = self._row(mod)
        green = {"run": 9002, "commit": "b" * 40, "skip": False, "created_at": "2026-01-02T00:00:00Z",
                 "jobs": {"scenarios": "success", "crash": "success", "faults": "success"},
                 "needs_review": []}
        verdicts = {"commit": SHA, "nightly": {
            f"9001/{s}/audit": {"commit": SHA, "reason": "red before audit", "green_run": 9002}
            for s in ("linux", "macos", "windows")}}
        doc = {"commit": SHA, "from": OTHER, "last_green": "b" * 40, "runs": [row, green]}
        errors, _ = ng.nightly_errors(doc, verdicts, "3", SHA)
        self.assertFalse(any("audit/" in e for e in errors), errors)
        bad = dict(row, jobs={"scenarios": "success", "crash": "success", "faults": "success"},
                   system_jobs={"linux": "success", "macos": "success", "windows": "success"})
        doc2 = dict(doc, runs=[bad, green])
        errors2, _ = ng.nightly_errors(doc2, verdicts, "3", SHA)
        self.assertTrue(any("作业成功了却没有核账单" in e for e in errors2), errors2)


class SystemJobsLeft2Checks(unittest.TestCase):
    def test_system_jobs_recorded_and_judged_per_system(self):
        mod = load_tool_module("gate_audit")
        ng = load_tool_module("gate_nightly")
        oj = mod._gh_json
        def fake(root_arg, repo, endpoint, timeout=60):
            return ({"total_count": 3, "jobs": [
                {"name": "explore (ubuntu-24.04)", "conclusion": "success", "run_attempt": 1},
                {"name": "explore (macos-15)", "conclusion": "success", "run_attempt": 1},
                {"name": "explore (windows-2025)", "conclusion": "failure", "run_attempt": 1},
            ]}, "")
        mod._gh_json = fake
        out = {}
        try:
            _jobs, _att, err = mod._run_jobs_full("", "o/r", 9001, system_jobs_out=out)
        finally:
            mod._gh_json = oj
        self.assertEqual(err, "")
        self.assertEqual(out, {"linux": "success", "macos": "success", "windows": "failure"})
        row = {"run": 9001, "commit": SHA, "skip": False, "created_at": "2026-01-01T00:00:00Z",
               "jobs": {"scenarios": "success", "crash": "success", "faults": "success"},
               "system_jobs": {"linux": "success", "macos": "success", "windows": "failure"},
               "needs_review": [], "missing_audits": ["linux"]}
        doc = {"commit": SHA, "from": OTHER, "last_green": "", "runs": [row]}
        verdicts = {"commit": SHA, "nightly": {
            "9001/linux/audit": {"commit": SHA, "reason": "red", "green_run": 9002}}}
        errors, _ = ng.nightly_errors(doc, verdicts, "3", SHA)
        self.assertTrue(any("audit/linux" in e and "作业成功" in e for e in errors), errors)
        row2 = dict(row, system_jobs={"linux": "failure", "macos": "success", "windows": "success"})
        green = {"run": 9002, "commit": "b" * 40, "skip": False,
                 "created_at": "2026-01-02T00:00:00Z",
                 "jobs": {"scenarios": "success", "crash": "success", "faults": "success"},
                 "needs_review": [], "system_jobs": {"linux": "success", "macos": "success", "windows": "success"}}
        doc2 = {"commit": SHA, "from": OTHER, "last_green": "b" * 40, "runs": [row2, green]}
        errors2, _ = ng.nightly_errors(doc2, verdicts, "3", SHA)
        self.assertFalse(any("audit/linux" in e for e in errors2), errors2)


class VerdictRejectedLeft2Checks(unittest.TestCase):
    def test_written_but_rejected_verdict_is_not_missing(self):
        ng = load_tool_module("gate_nightly")
        ga = load_tool_module("gate_audit")
        item = {"id": "s1", "system": "linux",
                "request": {"method": "POST", "what": "/orders", "at_ms": 1}}
        v = {"commit": SHA, "needs_review": {
            "linux/s1": {"commit": SHA, "item": item, "verdict": "违规"}}}
        errs, _ = ng._check_review_item("linux/s1", item, v, SHA, SHA)
        self.assertTrue(any("verdict rejected" in e and "违规" in e for e in errs), errs)
        v2 = {"commit": SHA, "needs_review": {
            "linux/s1": {"commit": OTHER, "item": item, "verdict": "没问题"}}}
        errs2, _ = ng._check_review_item("linux/s1", item, v2, SHA, SHA)
        self.assertTrue(any("verdict rejected" in e and "commit" in e for e in errs2), errs2)
        errs3, _ = ng._check_review_item("linux/s1", item, {"commit": SHA}, SHA, SHA)
        self.assertTrue(any("needs a verdict" in e and "verdict rejected" not in e for e in errs3), errs3)
        orig = ga.step4_errors
        ga.step4_errors = lambda *a, **k: ([
            "step 4: linux/s1: verdict rejected: verdict is 违规",
            ga.MissingVerdict("step 4: linux/s2: needs a verdict")], [])
        try:
            out = ga.cheap_step4_errors("", pathlib.Path("."), "1", SHA, {})
        finally:
            ga.step4_errors = orig
        self.assertTrue(any("verdict rejected" in x for x in out), out)
        self.assertFalse(any("linux/s2" in x for x in out), out)

    def test_package_name_read_with_tomllib_and_bad_toml_means_none(self):
        names = load_tool_module("gate_names")
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            pkg = root / "tests" / "pkg"
            (pkg / "tests" / "browser").mkdir(parents=True)
            (pkg / "tests" / "browser" / "walk.rs").write_text("", encoding="utf-8")
            (pkg / "Cargo.toml").write_text('[package]\nname = "real-pkg"\n', encoding="utf-8")
            self.assertTrue(names._prog_matches("real-pkg::browser",
                                                "tests/pkg/tests/browser/walk.rs", root))
            (pkg / "Cargo.toml").write_text('[package\nname = "bad"\n', encoding="utf-8")
            self.assertFalse(names._prog_matches("bad::browser",
                                                 "tests/pkg/tests/browser/walk.rs", root))


class LatestAttemptAndMarkerLeft2Checks(unittest.TestCase):
    def test_same_job_rerun_uses_last_attempt_only(self):
        mod = load_tool_module("gate_audit")
        ng = load_tool_module("gate_nightly")
        oj = mod._gh_json
        def fake(root_arg, repo, endpoint, timeout=60):
            return ({"total_count": 4, "jobs": [
                {"name": "explore (ubuntu-24.04)", "conclusion": "failure", "run_attempt": 1},
                {"name": "explore (ubuntu-24.04)", "conclusion": "success", "run_attempt": 2},
                {"name": "explore (macos-15)", "conclusion": "failure", "run_attempt": 1},
                {"name": "doc tests (macos-15)", "conclusion": "success", "run_attempt": 1},
            ]}, "")
        mod._gh_json = fake
        out = {}
        try:
            _j, _a, err = mod._run_jobs_full("", "o/r", 9001, system_jobs_out=out)
        finally:
            mod._gh_json = oj
        self.assertEqual(err, "")
        self.assertEqual(out["linux"], "success")
        self.assertEqual(out["macos"], "failure")
        row = {"run": 9001, "commit": SHA, "skip": False, "created_at": "2026-01-01T00:00:00Z",
               "jobs": {"scenarios": "success", "crash": "success", "faults": "success"},
               "system_jobs": out, "needs_review": [], "missing_audits": ["linux"]}
        doc = {"commit": SHA, "from": OTHER, "last_green": "", "runs": [row]}
        verdicts = {"commit": SHA, "nightly": {
            "9001/linux/audit": {"commit": SHA, "reason": "red", "green_run": 9002}}}
        errors, _ = ng.nightly_errors(doc, verdicts, "3", SHA)
        self.assertTrue(any("audit/linux" in e and "作业成功" in e for e in errors), errors)

    def test_missing_verdict_marker_and_system_jobs_values(self):
        mod = load_tool_module("gate_audit")
        ng = load_tool_module("gate_nightly")
        self.assertTrue(issubclass(ng.MissingVerdict, str))
        item = {"id": "s1", "system": "linux",
                "request": {"method": "POST", "what": "/needs a verdict", "at_ms": 1}}
        errs, _ = ng._check_review_item("linux/s1", item, {"commit": SHA}, SHA, SHA)
        self.assertTrue(all(isinstance(x, ng.MissingVerdict) for x in errs), errs)
        v = {"commit": SHA, "needs_review": {
            "linux/s1": {"commit": SHA, "item": item, "verdict": "违规"}}}
        errs2, _ = ng._check_review_item("linux/s1", item, v, SHA, SHA)
        self.assertTrue(any("verdict rejected" in x and not isinstance(x, ng.MissingVerdict)
                            for x in errs2), errs2)
        orig = mod.step4_errors
        mod.step4_errors = lambda *a, **k: ([
            mod.MissingVerdict("step 4: x: needs a verdict"),
            "step 4: y: verdict rejected: verdict is 违规 POST /needs a verdict"], [])
        try:
            out = mod.cheap_step4_errors("", pathlib.Path("."), "1", SHA, {})
        finally:
            mod.step4_errors = orig
        self.assertEqual(len(out), 1, out)
        self.assertIn("/needs a verdict", out[0])
        for bad in (None, "", "   "):
            row = {"run": 9001, "commit": SHA, "skip": False, "created_at": "2026-01-01T00:00:00Z",
                   "jobs": {"scenarios": "success", "crash": "success", "faults": "success"},
                   "needs_review": [], "system_jobs": {"linux": bad}}
            errs3, _ = ng.nightly_errors({"commit": SHA, "from": OTHER, "last_green": "",
                                          "runs": [row]}, {"commit": SHA}, "3", SHA)
            self.assertTrue(any("system_jobs is bad" in e for e in errs3), (bad, errs3))


class FindEntryNullLeft2Checks(unittest.TestCase):
    def test_explicit_null_is_written_rejected_not_missing(self):
        ng = load_tool_module("gate_nightly")
        ga = load_tool_module("gate_audit")
        item = {"id": "s1", "system": "linux",
                "request": {"method": "POST", "what": "/orders", "at_ms": 1}}
        errs, _ = ng._check_review_item(
            "linux/s1", item,
            {"commit": SHA, "needs_review": {"linux/s1": None}}, SHA, SHA)
        self.assertTrue(any("verdict rejected" in e and not isinstance(e, ng.MissingVerdict)
                            for e in errs), errs)
        errs2, _ = ng._check_review_item("linux/s1", item, {"commit": SHA}, SHA, SHA)
        self.assertTrue(all(isinstance(e, ng.MissingVerdict) for e in errs2), errs2)
        row = {"run": 9001, "commit": SHA, "skip": False, "created_at": "2026-01-01T00:00:00Z",
               "jobs": {"scenarios": "failure", "crash": "failure", "faults": "failure"},
               "system_jobs": {"linux": "failure", "macos": "failure", "windows": "failure"},
               "needs_review": [], "missing_audits": ["linux"]}
        v = {"commit": SHA, "nightly": {"9001/linux/audit": None}}
        errors, _ = ng.nightly_errors({"commit": SHA, "from": OTHER, "last_green": "",
                                       "runs": [row]}, v, "3", SHA)
        self.assertTrue(any("audit/linux" in e and "verdict rejected" in e and
                            not isinstance(e, ng.MissingVerdict) for e in errors), errors)
        v2 = {"commit": SHA, "nightly": {"9001/scenarios": None}}
        row2 = dict(row, missing_audits=[])
        errors2, _ = ng.nightly_errors({"commit": SHA, "from": OTHER, "last_green": "",
                                        "runs": [row2]}, v2, "3", SHA)
        self.assertTrue(any("scenarios" in e and "verdict rejected" in e and
                            not isinstance(e, ng.MissingVerdict) for e in errors2), errors2)
        orig = ga.step4_errors
        ga.step4_errors = lambda *a, **k: ([
            ga.MissingVerdict("nightly: missing"),
            "nightly: run 9001 scenarios: verdict rejected: entry is not an object"], [])
        try:
            out = ga.cheap_step4_errors("", pathlib.Path("."), "1", SHA, {})
        finally:
            ga.step4_errors = orig
        self.assertEqual(len(out), 1, out)
        self.assertIn("verdict rejected", out[0])


class SpecIncludeUnclosedLeft2Checks(unittest.TestCase):
    def _repo(self, tmp):
        import shutil
        root = pathlib.Path(tmp)
        (root / "tools").mkdir()
        shutil.copy(TOOLS / "spec_include.py", root / "tools" / "spec_include.py")
        (root / "docs" / "04-spec").mkdir(parents=True)
        (root / "note.md").write_text("new\n", encoding="utf-8")
        (root / "note2.md").write_text("new2\n", encoding="utf-8")
        return root

    def test_unclosed_fence_errors_names_file_line_and_writes_nothing(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            root = self._repo(tmp)
            good = "<!-- include: note.md -->\n```\nold\n```\n"
            bad = "<!-- include: note2.md -->\n```\nold2\n"
            (root / "docs" / "04-spec" / "a.md").write_text(good, encoding="utf-8")
            (root / "docs" / "04-spec" / "b.md").write_text(bad, encoding="utf-8")
            r = subprocess.run([sys.executable, "-I", str(root / "tools" / "spec_include.py")],
                               cwd=root, capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
            out = r.stdout + r.stderr
            self.assertIn("b.md:1", out)
            self.assertIn("找不到收尾围栏", out)
            self.assertNotIn("updated", out)
            self.assertEqual((root / "docs" / "04-spec" / "a.md").read_text(encoding="utf-8"), good)
            self.assertEqual((root / "docs" / "04-spec" / "b.md").read_text(encoding="utf-8"), bad)
            c = subprocess.run([sys.executable, "-I", str(root / "tools" / "spec_include.py"), "--check"],
                               cwd=root, capture_output=True, text=True)
            self.assertNotEqual(c.returncode, 0, c.stdout + c.stderr)
            self.assertIn("找不到收尾围栏", c.stdout + c.stderr)


if __name__ == "__main__":
    unittest.main()
