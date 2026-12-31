import copy
import importlib.util
import io
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
import zipfile

TOOLS = pathlib.Path(__file__).resolve().parent.parent
SHA = "a" * 40
OTHER = "b" * 40


def load_audit_tool():
    p = TOOLS / "gate_audit.py"
    spec = importlib.util.spec_from_file_location("gate_audit_left_under_test", str(p))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def load_tool_module(name):
    sys.path.insert(0, str(TOOLS))
    p = TOOLS / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, str(p))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write_json(path, doc):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def nightly_doc(runs, commit, last_green, base=OTHER):
    return {"commit": commit, "from": base, "last_green": last_green, "runs": runs}


def make_git(root):
    def g(*args):
        proc = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t", *args],
                              cwd=root, check=True, capture_output=True, text=True)
        return proc.stdout.strip()
    g("init", "-b", "main")
    return g


def clean_audit(needs_linux=None):
    rules = {str(i): {"bad": 0, "of": 10, "who": []} for i in range(1, 13)}
    doc = {"commit": SHA}
    for name in ("linux", "macos", "windows"):
        doc[name] = dict(rules, needs_review=(list(needs_linux or []) if name == "linux" else []))
    return doc


class Issue474Checks(unittest.TestCase):
    def test_fin_run_pass_rejects_zero_counts(self):
        g = __import__("runpy").run_path(str(TOOLS / "gate.py"))
        for text in ("0 passed", "0 checks passed", "no tests passed", "test result: 0 passed"):
            with self.subTest(text=text):
                self.assertFalse(g["fin_run_pass"](text))
        for text in ("pass", "passed", "3 tests passed", "fake model: 3/3"):
            with self.subTest(text=text):
                self.assertTrue(g["fin_run_pass"](text))

    def test_prog_matches_requires_same_file_and_accepts_short_form(self):
        plan = load_tool_module("gate_plan")
        self.assertFalse(plan._prog_matches("tests/scenarios/bar.py", "tests/scenarios/foo.py"))
        self.assertTrue(plan._prog_matches("foo.T", "tests/scenarios/foo.py"))
        self.assertTrue(plan._prog_matches("foo.T.test_x", "tests/scenarios/foo.py"))
        self.assertTrue(plan._prog_matches("tests/scenarios/foo.py", "tests/scenarios/foo.py"))
        self.assertTrue(plan._prog_matches("consumer::browser", "tests/consumer/tests/browser/walk.rs"))
        g = __import__("runpy").run_path(str(TOOLS / "gate.py"))
        entries = [("tests/scenarios/bar.py", "test_x", "pass")]
        self.assertIsNone(g["_entries_state"](entries, "test_x", ["tests/scenarios/foo.py"]))

    def test_step7_each_metric_must_appear_in_all_three_runs(self):
        g = __import__("runpy").run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            d = pathlib.Path(tmp) / "target/gate/1"
            d.mkdir(parents=True)
            for i in (1, 2, 3):
                body = "PERF boot ms=10.0\n" if i != 2 else "PERF boot other_ms=1.0\n"
                (d / f"step7-perf-{i}.raw.log").write_text(body, encoding="utf-8")
                write_json(d / f"step7-perf-{i}.meta.json", {
                    "commit": SHA, "start": "2026-12-28T00:00:00Z",
                    "end": "2026-12-28T00:00:01Z", "exit_code": 0,
                    "raw": f"step7-perf-{i}.raw.log"})
            errors = []
            _runs, ok, msg, _logs, _ids = g["_step7_collect_runs"](d, SHA, errors)
            self.assertFalse(ok)
            joined = "\n".join(msg)
            self.assertIn("run 2", joined)
            self.assertIn("boot.ms", joined)
            (d / "step7-perf-2.raw.log").write_text("PERF boot ms=10.0\n", encoding="utf-8")
            _runs, ok, msg, _logs, _ids = g["_step7_collect_runs"](d, SHA, errors)
            self.assertTrue(ok, msg)

    def test_regression_not_run_checks_commit_like_j16(self):
        g = __import__("runpy").run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "README.md").write_text("Not checked with real models: regression\n", encoding="utf-8")
            d = root / "target/gate/1"
            d.mkdir(parents=True)
            meta = {"commit": OTHER, "status": "not_run", "exit_code": 0,
                    "authorized": False, "disclosed": True, "suite": "regression"}
            write_json(d / "step9-regression-basic.meta.json", meta)
            errors = []
            _rows, _present, ok, _not_run = g["_step9_reg_rows"](root, d, SHA, None, errors)
            self.assertTrue(any("another commit" in m for _s, m in errors), errors)
            self.assertFalse(ok)
            meta["commit"] = SHA
            write_json(d / "step9-regression-basic.meta.json", meta)
            errors = []
            _rows, _present, ok, not_run = g["_step9_reg_rows"](root, d, SHA, None, errors)
            self.assertEqual(errors, [])
            self.assertTrue(ok)
            self.assertTrue(not_run)

    def test_validate_judge_requires_nonempty_stage(self):
        g = __import__("runpy").run_path(str(TOOLS / "gate.py"))
        base = copy.deepcopy(g["JUDGE_V1_SAMPLE"])
        base["commit"] = SHA
        base["stage"] = "1"
        self.assertEqual(g["_validate_judge"](base, "1", SHA, "judge"), [])
        for bad in (None, "", "  "):
            doc = copy.deepcopy(base)
            if bad is None:
                doc.pop("stage")
            else:
                doc["stage"] = bad
            errs = g["_validate_judge"](doc, "1", SHA, "judge")
            self.assertTrue(any("missing stage" in e for e in errs), errs)
        doc = copy.deepcopy(base)
        doc["stage"] = "2"
        self.assertTrue(any("another batch" in e for e in g["_validate_judge"](doc, "1", SHA, "judge")))
        with tempfile.TemporaryDirectory() as tmp:
            d = pathlib.Path(tmp)
            doc = copy.deepcopy(base)
            doc.pop("stage")
            write_json(d / "judge-all.json", doc)
            meta = {"commit": SHA, "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                    "exit_code": 0, "raw": "step9-judge-all.raw.log"}
            write_json(d / "step9-judge-all.meta.json", meta)
            (d / "step9-judge-all.raw.log").write_text("judge-all.json\n", encoding="utf-8")
            errors = []
            judge = g["_step9_judge"](d, "1", SHA, errors)
            errs = g["_validate_judge"](judge, "1", SHA, "judge-all")
            self.assertTrue(any("missing stage" in e for e in errs), errs)

    def test_pytest_parameterized_lines_are_matched_and_all_must_pass(self):
        g = __import__("runpy").run_path(str(TOOLS / "gate.py"))
        _s, entries = g["_parse_test_log_entries"](
            "tests/test_x.py::test_x[one] PASSED\n"
            "tests/test_x.py::test_x[two] PASSED\n")
        self.assertEqual(g["_entries_state"](entries, "test_x", ["tests/test_x.py"]), "pass")
        _s, entries = g["_parse_test_log_entries"](
            "tests/test_x.py::test_x[one] PASSED\n"
            "tests/test_x.py::test_x[two] FAILED\n")
        self.assertEqual(g["_entries_state"](entries, "test_x", ["tests/test_x.py"]), "fail")
        for bad_param in ("left::right", "one two", "a/b", "[inner]", "a]b"):
            with self.subTest(param=bad_param):
                _s, entries = g["_parse_test_log_entries"](
                    "tests/test_x.py::test_x[ok] PASSED\n"
                    f"tests/test_x.py::test_x[{bad_param}] FAILED\n")
                self.assertEqual(g["_entries_state"](entries, "test_x", ["tests/test_x.py"]), "fail")
        _s, entries = g["_parse_test_log_entries"](
            "tests/test_x.py::test_x[ok] PASSED\n"
            "FAILED tests/test_x.py::test_x[a b/c] - AssertionError: boom\n")
        self.assertEqual(g["_entries_state"](entries, "test_x", ["tests/test_x.py"]), "fail")
        for param, status, want in (
            ("expected PASSED", "SKIPPED [100%]", "skipped"),
            ("expected FAILED", "PASSED [100%]", "pass"),
            ("expected SKIPPED", "FAILED [100%]", "fail"),
            ("expected PASSED", "PASSED [ 50%] in 0.01s", "pass"),
        ):
            with self.subTest(param=param, status=status):
                _s, entries = g["_parse_test_log_entries"](
                    f"tests/test_x.py::test_x[{param}] {status}\n")
                self.assertEqual(g["_entries_state"](entries, "test_x", ["tests/test_x.py"]), want)
        _s, entries = g["_parse_test_log_entries"](
            "tests/test_x.py::test_x[ok] PASSED\n"
            "FAILED tests/test_x.py::test_x[expected FAILED] - AssertionError\n")
        self.assertEqual(g["_entries_state"](entries, "test_x", ["tests/test_x.py"]), "fail")
        for line, want in (
            ("tests/test_x.py::test_x[b] SKIPPED (理由) [100%]\n", "skipped"),
            ("tests/test_x.py::test_x[c] SKIPPED (will be PASSED)\n", "skipped"),
            ("tests/test_x.py::test_x[d] XPASS (flaky PASSED) [100%]\n", "fail"),
            ("tests/test_x.py::test_x[expected PASSED (cached)] SKIPPED (no service) [100%]\n", "skipped"),
            ("tests/test_x.py::test_x[a FAILED b] PASSED\n", "pass"),
            ("tests/test_x.py::test_x[was FAILED] PASSED\n", "pass"),
        ):
            with self.subTest(reason_line=line):
                _s, entries = g["_parse_test_log_entries"](line)
                self.assertEqual(g["_entries_state"](entries, "test_x", ["tests/test_x.py"]), want)
        _s, entries = g["_parse_test_log_entries"](
            "tests/test_x.py::test_x[a] PASSED\n"
            "tests/test_x.py::test_x[b] SKIPPED (no key)\n")
        self.assertEqual(g["_entries_state"](entries, "test_x", ["tests/test_x.py"]), "skipped")
        _s, entries = g["_parse_test_log_entries"](
            "tests/test_x.py::test_x PASSED trailing junk\n")
        self.assertTrue(any(name == "__unrecognized__" for _p, name, _line in entries), entries)
        _s, entries = g["_parse_test_log_entries"](
            "tests/test_x.py::test_x[ok] PASSED\n"
            "tests/test_x.py::test_x[ERROR]\n")
        self.assertEqual(g["_entries_state"](entries, "test_x", ["tests/test_x.py"]), "pass")
        self.assertFalse(any(name == "__unrecognized__" for _p, name, _line in entries), entries)
        _s, entries = g["_parse_test_log_entries"]("tests/test_x.py::test_x[a] PASSED,\n")
        self.assertTrue(any(name == "__unrecognized__" for _p, name, _line in entries), entries)
        self.assertEqual(g["_entries_state"]([("x.py", "test_y[a]", "pass"), ("x.py", "test_y[b]", "pass")],
                                             "test_y", ["x.py"]), "pass")

    def test_unrecognized_result_line_is_reported(self):
        g = __import__("runpy").run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            d = root / "target/gate/1"
            d.mkdir(parents=True)
            base = {"commit": SHA, "start": "2026-12-28T00:00:00Z",
                    "end": "2026-12-28T00:00:01Z", "exit_code": 0}
            write_json(d / "step1-linux.meta.json", dict(base, raw="step1-linux.raw.log"))
            (d / "step1-linux.raw.log").write_text(
                "        PASS [ 0.1s] tests/all::test_j01\n", encoding="utf-8")
            write_json(d / "step1-python.meta.json", dict(base, raw="step1-python.raw.log"))
            (d / "step1-python.raw.log").write_text(
                "tests/test_x.py::test_x PASSED trailing junk\n", encoding="utf-8")
            ctx = {"docs": {}, "errors": [], "not_due": [], "test_status": {},
                   "prog": {}, "ca": {}, "pending_gate": []}
            g["_ev_step1"](root, d, "1", SHA, ctx)
            joined = "\n".join(msg for _step, msg in ctx["errors"])
            self.assertIn("认不得的行", joined)
            self.assertIn("trailing junk", joined)

    def test_check_jobs_run_bad_jobs_shape_reports_error(self):
        g = __import__("runpy").run_path(str(TOOLS / "gate.py"))
        ci = (TOOLS.parent / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        for jobs in ([], "", None, {}):
            with self.subTest(jobs=jobs):
                results = {"sha": SHA, "run_attempt": 1, "jobs": jobs}
                errs = g["check_jobs_run"](ci, "pull_request", False, SHA, results)
                self.assertTrue(any("jobs" in e for e in errs), errs)
        table = g["route_table"](ci, "pull_request", False, {})
        jobs = {}
        for name, info in table.items():
            concl = "success" if info["runs"] else "skipped"
            jobs[name] = {"sha": SHA, "run_attempt": 1, "conclusion": concl, "tests": [], "skipped_lines": []}
        good = {"sha": SHA, "run_attempt": 1, "jobs": jobs}
        self.assertEqual(g["check_jobs_run"](ci, "pull_request", False, SHA, good, expected=[]), [])

    def test_manual_batch_has_issues_read_within_line_budget(self):
        lines = (TOOLS.parent / ".github/workflows/manual.yml").read_text(encoding="utf-8").splitlines()
        self.assertLessEqual(len(lines), 599)
        start = lines.index("  batch:")
        end = next((i for i in range(start + 1, len(lines))
                    if lines[i].startswith("  ") and not lines[i].startswith("    ")
                    and lines[i].strip()), len(lines))
        block = "\n".join(lines[start:end])
        self.assertIn("issues: read", block)
        cheap = "\n".join(lines[lines.index("  batch-cheap:"):lines.index("  batch:")])
        self.assertIn('name: "gate-${{ inputs.batch }}-step4-nightly"', cheap)
        self.assertIn('pattern: "gate-${{ inputs.batch }}-audit-*"', cheap)
        self.assertIn('path: "target/audit/${{ inputs.batch }}"', cheap)


class Issue476Item5Checks(unittest.TestCase):
    def _root(self, tmp):
        root = pathlib.Path(tmp) / "repo"
        (root / ".github/workflows").mkdir(parents=True)
        (root / ".github/workflows/manual.yml").write_text(
            "jobs:\n  nightly-list:\n    runs-on: ubuntu-24.04\n", encoding="utf-8")
        d = root / "target/gate/1"
        d.mkdir(parents=True)
        write_json(d / "audit/linux/drill-1.json", {"from": "drill"})
        return root, d

    def _write_audit(self, d, audit):
        (d / "step4-audit.raw.log").write_text(json.dumps(audit), encoding="utf-8")
        write_json(d / "step4-audit.meta.json", {
            "commit": SHA, "start": "2026-12-28T00:00:00Z",
            "end": "2026-12-28T00:00:01Z", "exit_code": 0,
            "raw": "step4-audit.raw.log"})

    def test_cheap_steps_reports_missing_nightly_and_missing_verdict(self):
        g = __import__("runpy").run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            root, d = self._root(tmp)
            self._write_audit(d, clean_audit())
            out = g["cheap_steps_errors"](root, "1")
            self.assertTrue(any("nightly.json: no result" in x for x in out), out)
            item = {"id": "s1#1", "request": {"method": "POST", "what": "/orders", "at_ms": 1}}
            self._write_audit(d, clean_audit([item]))
            write_json(d / "nightly.json", nightly_doc([{
                "run": 9001, "commit": SHA, "skip": False,
                "jobs": {"scenarios": "success", "crash": "success", "faults": "success"},
                "needs_review": []}], SHA, SHA))
            out = g["cheap_steps_errors"](root, "1")
            self.assertFalse(any("needs a verdict" in x for x in out), out)
            self._write_audit(d, clean_audit())
            out = g["cheap_steps_errors"](root, "1")
            self.assertFalse(any("nightly.json:" in x for x in out), out)
            self.assertFalse(any("needs a verdict" in x for x in out), out)


class Issue472Checks(unittest.TestCase):
    def _repo(self, tmp):
        root = pathlib.Path(tmp) / "repo"
        root.mkdir()
        g = make_git(root)
        g("commit", "--allow-empty", "-m", "base")
        g("commit", "--allow-empty", "-m", "candidate")
        cand = g("rev-parse", "HEAD")
        g("commit", "--allow-empty", "-m", "later one")
        g("commit", "--allow-empty", "-m", "later two")
        g("commit", "--allow-empty", "-m", "later three")
        main = g("rev-parse", "HEAD")
        return root, cand, main

    def _fake(self, mod, root, cand, main, green_later):
        runs = {"workflow_runs": [
            {"id": 9001, "head_sha": cand, "created_at": "2026-12-28T01:00:00Z",
             "conclusion": "success", "run_attempt": 1},
            {"id": 9003, "head_sha": main, "created_at": "2026-12-28T03:00:00Z",
             "conclusion": "success" if green_later else "failure", "run_attempt": 1},
        ]}

        artifacts = {"artifacts": [
            {"id": 1, "name": "nightly-audit-ubuntu-24.04"},
            {"id": 2, "name": "nightly-audit-macos-15"},
            {"id": 3, "name": "nightly-audit-windows-2025"}]}
        z = io.BytesIO()
        with zipfile.ZipFile(z, "w") as archive:
            archive.writestr("a.json", json.dumps({"needs_review": []}))

        def fake(r, repo, ep, timeout=60):
            if ep == "commits/main":
                return {"sha": main}, ""
            if ep.startswith("actions/workflows/nightly.yml/runs"):
                return runs, ""
            if "/artifacts" in ep:
                return artifacts, ""
            if ep.startswith("actions/runs/9001/jobs"):
                return {"total_count": 3,
                        "jobs": [{"name": n, "conclusion": "success"}
                                 for n in ("scenarios", "crash", "faults")]}, ""
            if ep.startswith("actions/runs/9003/jobs"):
                state = "success" if green_later else "failure"
                return {"total_count": 3,
                        "jobs": [{"name": "scenarios", "conclusion": state},
                                 {"name": "crash", "conclusion": "success"},
                                 {"name": "faults", "conclusion": "success"}]}, ""
            return None, "unexpected " + ep

        mod._gh_json = fake
        mod._gh_bytes = lambda *a, **k: (z.getvalue(), "")

    def test_batch_b_collects_nightly_runs_after_candidate_to_main(self):
        mod = load_audit_tool()
        orig = mod._gh_json
        try:
            for green_later in (False, True):
                with self.subTest(green_later=green_later), tempfile.TemporaryDirectory() as tmp:
                    root, cand, main = self._repo(tmp)
                    self._fake(mod, root, cand, main, green_later)
                    doc, err = mod.build_nightly(root, "B", cand, cand, "o/r")
                    self.assertEqual(err, "", err)
                    self.assertIn(9003, {r["run"] for r in doc["runs"]})
                    errors, _ = mod.nightly_errors(doc, {}, "B", cand)
                    if green_later:
                        self.assertEqual(errors, [], errors)
                    else:
                        self.assertTrue(any("9003" in e for e in errors), errors)
        finally:
            mod._gh_json = orig

    def test_batch_b_uses_remote_main_head_not_local_refs(self):
        mod = load_audit_tool()
        orig = mod._gh_json
        try:
            for mode in ("stale", "absent"):
                with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                    root, cand, main = self._repo(tmp)
                    if mode == "stale":
                        subprocess.run(["git", "update-ref", "refs/remotes/origin/main", cand],
                                       cwd=root, check=True, capture_output=True)
                    else:
                        subprocess.run(["git", "update-ref", "-d", "refs/remotes/origin/main"],
                                       cwd=root, check=True, capture_output=True)
                        subprocess.run(["git", "checkout", "--detach", cand], cwd=root,
                                       check=True, capture_output=True)
                        subprocess.run(["git", "update-ref", "-d", "refs/heads/main"], cwd=root,
                                       check=True, capture_output=True)
                    seen = []
                    self._fake(mod, root, cand, main, True)
                    fake = mod._gh_json
                    def recording(r, repo, ep, timeout=60):
                        seen.append(ep)
                        return fake(r, repo, ep, timeout)
                    mod._gh_json = recording
                    doc, err = mod.build_nightly(root, "B", cand, cand, "o/r")
                    self.assertEqual(err, "", err)
                    self.assertIn("commits/main", seen)
                    self.assertIn(9003, {r["run"] for r in doc["runs"]})
        finally:
            mod._gh_json = orig

    def test_batch_b_main_query_and_missing_local_fail(self):
        mod = load_audit_tool()
        orig = mod._gh_json
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root, cand, main = self._repo(tmp)
                self._fake(mod, root, cand, main, True)
                mod._gh_json = lambda r, repo, ep, timeout=60: (None, "gh down") if ep == "commits/main" else (None, "boom")
                doc, err = mod.build_nightly(root, "B", cand, cand, "o/r")
                self.assertIsNone(doc)
                self.assertIn("main", err)
                mod._gh_json = lambda r, repo, ep, timeout=60: ({"sha": "d" * 40}, "") if ep == "commits/main" else (None, "boom")
                doc, err = mod.build_nightly(root, "B", cand, cand, "o/r")
                self.assertIsNone(doc)
                self.assertIn("main", err)
        finally:
            mod._gh_json = orig

    def test_other_stage_keeps_candidate_range(self):
        mod = load_audit_tool()
        orig = mod._gh_json
        try:
            with tempfile.TemporaryDirectory() as tmp:
                root, cand, main = self._repo(tmp)
                self._fake(mod, root, cand, main, True)
                doc, err = mod.build_nightly(root, "4", cand, cand, "o/r")
                self.assertEqual(err, "", err)
                self.assertEqual({r["run"] for r in doc["runs"]}, {9001})
        finally:
            mod._gh_json = orig


if __name__ == "__main__":
    unittest.main()
