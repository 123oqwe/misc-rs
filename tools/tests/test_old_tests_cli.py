"""CLI report/judge tests for tools/old_tests_cli.py (#512)."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

class JudgeReportChecks(unittest.TestCase):
    def _repo(self):
        import contextlib
        import io
        import subprocess
        import tempfile
        import old_tests_cli as oc
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        def git(*args):
            subprocess.run(["git", "-C", str(root), *args], check=True,
                           capture_output=True, text=True)
        git("init", "-q", "-b", "main")
        git("config", "user.email", "a@b.c")
        git("config", "user.name", "t")
        target = root / "tools/tests/test_x.py"
        target.parent.mkdir(parents=True)
        base_test = (
            "import unittest\n\n"
            "class T(unittest.TestCase):\n"
            "    def test_ok(self):\n"
            "        try:\n"
            "            self.assertEqual(1, 1)\n"
            "        except AssertionError:\n"
            "            pass\n\n"
            "if __name__ == '__main__':\n"
            "    unittest.main()\n"
        )
        target.write_text(base_test, encoding="utf-8")
        git("add", ".")
        git("commit", "-qm", "base")
        base = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"],
                                       text=True).strip()
        target.write_text(base_test.replace("self.assertEqual(1, 1)",
                                            "self.assertEqual(1, 1)  # x"), encoding="utf-8")
        git("add", ".")
        git("commit", "-qm", "head")
        head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"],
                                       text=True).strip()
        report = root / "report.json"
        with contextlib.redirect_stdout(io.StringIO()):
            rc = oc.main(["--root", str(root), "--base", base, "--head", head,
                          "--timeout", "20", "--report", str(report)])
        self.assertEqual(rc, 0)
        return root, base, head, report, oc

    def _label_env(self, head):
        import json
        import os
        import tempfile
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        timeline = root / "timeline.json"
        comments = root / "comments.json"
        timeline.write_text(json.dumps([[{
            "event": "labeled", "label": {"name": "test-change-ok"},
            "created_at": "2030-01-01T00:00:00Z", "actor": {"login": "123oqwe"}}]]),
            encoding="utf-8")
        comments.write_text(json.dumps([[{
            "user": {"login": "123oqwe"},
            "body": f"ok test-change-ok {head}"}]]), encoding="utf-8")
        saved = {k: os.environ.get(k) for k in ("OA_REPO", "OA_TIMELINE_JSON",
                                                "OA_COMMENTS_JSON")}
        def restore():
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
        self.addCleanup(restore)
        os.environ["OA_REPO"] = "123oqwe/misc-rs"
        os.environ["OA_TIMELINE_JSON"] = str(timeline)
        os.environ["OA_COMMENTS_JSON"] = str(comments)

    def test_six_bad_results_are_rejected(self):
        import contextlib
        import io
        import json
        root, base, head, report, oc = self._repo()
        valid = json.loads(report.read_text(encoding="utf-8"))
        cases = []
        cases.append(("missing", root / "missing.json", None))
        empty = root / "empty.json"
        empty.write_text("", encoding="utf-8")
        cases.append(("empty", empty, None))
        for name, text in (("object", "{}"), ("array", "[]"), ("notjson", "{bad")):
            p = root / f"{name}.json"
            p.write_text(text, encoding="utf-8")
            cases.append((name, p, text))
        other = json.loads(json.dumps(valid))
        other["head"] = "0" * 40
        p = root / "other.json"
        p.write_text(json.dumps(other), encoding="utf-8")
        cases.append(("other", p, None))
        for label, path, _text in cases:
            with contextlib.redirect_stdout(io.StringIO()):
                rc = oc.main(["--root", str(root), "--base", base, "--head", head,
                              "--judge", str(path)])
            self.assertEqual(rc, 1, label)
        missing_errors = json.loads(json.dumps(valid))
        missing_errors.pop("errors")
        p = root / "no-errors.json"
        p.write_text(json.dumps(missing_errors), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            rc = oc.main(["--root", str(root), "--base", base, "--head", head,
                          "--judge", str(p)])
        self.assertEqual(rc, 1, "missing errors")
        bad_type = json.loads(json.dumps(valid))
        bad_type["files"] = {}
        p = root / "bad-files.json"
        p.write_text(json.dumps(bad_type), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            rc = oc.main(["--root", str(root), "--base", base, "--head", head,
                          "--judge", str(p)])
        self.assertEqual(rc, 1, "bad files type")

    def test_label_prints_each_allowed_error(self):
        import contextlib
        import io
        import json
        root, base, head, report, oc = self._repo()
        valid = json.loads(report.read_text(encoding="utf-8"))
        self.assertTrue(valid["errors"])
        self._label_env(head)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = oc.main(["--root", str(root), "--base", base, "--head", head,
                          "--judge", str(report)])
        self.assertEqual(rc, 0)
        for err in valid["errors"]:
            self.assertIn(f"ALLOW test-change-ok: {err}", out.getvalue())

    def test_tool_failure_stays_red_with_label(self):
        import contextlib
        import io
        import json
        root, base, head, report, oc = self._repo()
        valid = json.loads(report.read_text(encoding="utf-8"))
        valid["errors"] = ["tools/tests/test_x.py: gate 1: timeout after 20s"]
        report.write_text(json.dumps(valid), encoding="utf-8")
        self._label_env(head)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = oc.main(["--root", str(root), "--base", base, "--head", head,
                          "--judge", str(report)])
        self.assertEqual(rc, 1)
        self.assertIn("ERROR tools/tests/test_x.py: gate 1: timeout after 20s", out.getvalue())
        self.assertNotIn("ALLOW test-change-ok:", out.getvalue())

if __name__ == "__main__":
    unittest.main()
