#!/usr/bin/env python3
"""#468 的外环修复用例：从 test_outer.py 分出来，登记在 P1-X15。"""
import json
import pathlib
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import test_outer as T
from test_outer import (
    entry,
    git,
    init_repo,
    mkcard,
    outer_cards,
    outer_mod,
    outer_repo,
    results,
    run_outer,
    seam_file,
    write,
    write_results,
)

class Issue468Checks(unittest.TestCase):
    def test_summary_regex_is_linear_and_normal_summaries_unchanged(self):
        mod = outer_mod()
        class R:
            def __init__(self, rc, out=""):
                self.returncode, self.stdout, self.stderr = rc, out, ""
        normal = [
            ("1 passed in 0.01s\n", 0, "passed"),
            ("1 passed, 1 warning in 0.01s\n", 0, "passed"),
            ("6 passed in 0.02s\n", 0, "passed"),
            ("1 failed in 0.04s\n", 1, "failed"),
            ("1 passed, 1 failed in 0.05s\n", 1, "failed"),
            ("1 passed, 1 failed, 1 skipped in 0.03s\n", 1, "failed"),
            ("1 skipped in 0.01s\n", 4, "error"),
            ("1 passed, 1 skipped in 0.03s\n", 4, "error"),
            ("1 xfailed in 0.02s\n", 0, "error"),
            ("1 failed in 65.12s (0:01:05)\n", 1, "failed"),
            ("1 skipped in 65.12s (0:01:05)\n", 4, "error"),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            p = root / "t.py"; p.write_text("def test_a(): pass\n", encoding="utf-8")
            real = mod["subprocess"].run
            try:
                for text, rc, want in normal:
                    mod["subprocess"].run = lambda *a, _r=R(rc, text), **k: _r
                    got, _ = mod["run_python_test"](root, p, None, "test_a", "linux", name="a")
                    self.assertEqual(got["status"], want, (text, got))
                big = ",".join(["word"] * 10000) + ", 1 failed in 0.01s\n"
                mod["subprocess"].run = lambda *a, _r=R(1, big), **k: _r
                start = time.monotonic()
                got, _ = mod["run_python_test"](root, p, None, "test_a", "linux", name="a")
                elapsed = time.monotonic() - start
                self.assertEqual(got["status"], "failed")
                self.assertLess(elapsed, 1.0, elapsed)
            finally:
                mod["subprocess"].run = real

    def test_marker_moved_to_other_function_is_red(self):
        mod = outer_mod()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            rel = "crates/agent-runner/src/budget/close.rs"
            init_repo(root, {rel: 'pub fn close() { mark!("budget::close"); }\n',
                             "docs/tasks/blocks.json": json.dumps({"outer": []})}, branch="task/X")
            write(root, rel, 'pub fn close() {}\npub fn other() { mark!("budget::close"); }\n')
            git(root, "add", ".")
            git(root, "commit", "-m", "move marker")
            errs = mod["marker_removed_errors"](root)
            self.assertTrue(any("budget::close" in e and "close" in e for e in errs), errs)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            rel = "crates/agent-runner/src/budget/close.rs"
            init_repo(root, {rel: 'pub fn close() { mark!("budget::close"); }\n',
                             "docs/tasks/blocks.json": json.dumps({"outer": []})}, branch="task/X")
            write(root, rel, 'pub fn close() { mark!("budget::close"); }\npub fn other() {}\n')
            git(root, "add", ".")
            git(root, "commit", "-m", "keep marker")
            self.assertEqual(mod["marker_removed_errors"](root), [])

    def test_short_mark_in_comment_or_string_is_not_real(self):
        h = T.OuterCrossCases20To30("test_own_tests_do_not_count_as_a_crossing")
        def go(body, want_hint):
            with tempfile.TemporaryDirectory() as tmp:
                src = {"crates/agent-runner/src/db/end.rs": "fn x() { budget::close(1); }\n",
                       "crates/agent-runner/src/budget/mod.rs": body}
                cards = outer_cards() + [mkcard("P15-R01", stage="1", owns=["crates/agent-runner/src/db/end.rs"]),
                                          mkcard("P15-L03", stage="1", owns=["crates/agent-runner/src/budget/mod.rs"])]
                root = h.scan_repo(tmp, src, entries=[entry("a", card="P15-X07", by=["P15-R01", "P15-L03"])],
                                   cards=cards, merged=["P15-R01", "P15-L03", "P15-X07"])
                write_results(root, "target/outer/results-linux.json", results(root, [{"name": "a", "status": "passed", "output": ""}]))
                seam_file(root, "a", ["fn budget::close real crates/agent-runner/src/budget/mod.rs:2"] * 30)
                r = run_outer(root, "gate", "--results", str(root / "target/outer/results-linux.json"), "--seam-log", str(root / "target/seam"))
                out = r.stdout + r.stderr
                self.assertEqual('记号要写全：mark!("budget::close")' in out, want_hint, out)
        go('pub fn close() { // mark!("close")\n    mark!("budget::close"); let _s = "mark!(\\"close\\")"; }\n', False)
        go('pub fn close() { mark!("close"); }\n', True)

    def test_local_function_is_not_a_wildcard_call(self):
        mod = outer_mod()
        files = {
            "crates/agent-runner/src/budget/close.rs": 'pub fn close() { mark!("budget::close"); }\n',
            "crates/agent-runner/src/verify/frame.rs": "use crate::budget::*;\nfn close() {}\n",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for rel, text in files.items():
                write(root, rel, text)
            calls = mod["_func_calls_and_marked"](root)
            self.assertNotIn("budget::close", [t for _r, t, _n in calls])
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for rel, text in {**files, "crates/agent-runner/src/verify/frame.rs": "use crate::budget::*;\nfn f() { close(); }\n"}.items():
                write(root, rel, text)
            calls = mod["_func_calls_and_marked"](root)
            self.assertIn("budget::close", [t for _r, t, _n in calls])

    def test_run_tests_now_uses_card_file_and_reports_file(self):
        mod = outer_mod()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            write(root, "tests/a.py", "import unittest\nclass T(unittest.TestCase):\n    def test_same(self): pass\nif __name__ == '__main__': unittest.main()\n")
            write(root, "tests/b.py", "import unittest\nclass T(unittest.TestCase):\n    def test_same(self): self.fail('own broke')\nif __name__ == '__main__': unittest.main()\n")
            dyn, err = mod["run_tests_now"](root, ["same"], "linux", python_only=True, paths={"same": ["tests/b.py"]})
            self.assertIsNone(err)
            self.assertEqual(len(dyn), 1, dyn)
            self.assertEqual(dyn[0]["status"], "failed", dyn)
            self.assertTrue(str(dyn[0].get("file", "")).endswith("tests/b.py"), dyn)
            dyn2, err2 = mod["run_tests_now"](root, ["same"], "linux", python_only=True, paths={"same": ["tests/a.py"]})
            self.assertIsNone(err2)
            self.assertEqual(dyn2[0]["status"], "passed", dyn2)

    def test_local_same_name_call_still_counts_but_definition_does_not(self):
        mod = outer_mod()
        cases = (
            ("use crate::budget::*;\nfn close() {}\n", False),
            ("use crate::budget::*;\nfn close() {}\nfn f() { close(); }\n", True),
            ("use crate::budget::close;\nfn close() {}\nfn f() { close(); }\n", True),
            ("use crate::budget::*;\nimpl Helper { fn close(&self) {} }\nfn f() { close(); }\n", True),
        )
        for frame, want in cases:
            with self.subTest(frame=frame), tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp)
                files = {
                    "crates/agent-runner/src/budget/close.rs": 'pub fn close() { mark!("budget::close"); }\n',
                    "crates/agent-runner/src/verify/frame.rs": frame,
                }
                for rel, text in files.items():
                    write(root, rel, text)
                calls = mod["_func_calls_and_marked"](root)
                self.assertEqual("budget::close" in [t for _r, t, _n in calls], want, calls)

    def test_fn_body_scan_ignores_semicolons_in_array_types(self):
        mod = outer_mod()
        rel = "crates/agent-runner/src/budget/close.rs"
        cases = (
            ('pub fn close(bytes: [u8; 32]) {\n    mark!("budget::close1");\n}\n', "close"),
            ('pub fn close() -> [u8; 4] {\n    mark!("budget::close1");\n}\n', "close"),
            ('trait T {\n    fn close(x: [u8; 4]);\n}\npub fn owner() {\n    mark!("budget::close1");\n}\n', "owner"),
        )
        for text, want in cases:
            with self.subTest(text=text):
                markers = mod["_collect_markers_from_texts"]([(rel, text)])
                self.assertEqual(markers[0]["fn"], want, markers)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            init_repo(root, {rel: 'pub fn close() { mark!("budget::close1"); }\n',
                             "docs/tasks/blocks.json": json.dumps({"outer": []})}, branch="task/X")
            write(root, rel, 'pub fn close(bytes: [u8; 32]) { mark!("budget::close1"); }\n')
            git(root, "add", ".")
            git(root, "commit", "-m", "add array param")
            self.assertEqual(mod["marker_removed_errors"](root), [])

    def test_const_generic_signature_markers_still_cross(self):
        mod = outer_mod()
        budget = "crates/agent-runner/src/budget/close.rs"
        frame = "crates/agent-runner/src/verify/frame.rs"
        def cross(text):
            with tempfile.TemporaryDirectory() as tmp:
                root = outer_repo(tmp, [], outer_cards(), files={
                    budget: text,
                    frame: "use crate::budget::*;\nfn f() { close(); }\n",
                })
                return mod["compute_cross"](root, mod["load_registry"](root),
                                            mod["load_cards"](root), set())[0]
        two = 'pub fn close(x: Buffer<{32}>) { mark!("budget::close1"); mark!("budget::close2"); }\n'
        unc = cross(two)
        self.assertIn("budget::close", [t for _r, t in unc], unc)
        one = 'pub fn close(x: Buffer<{32}>) { mark!("budget::close1"); }\n'
        unc = cross(one)
        self.assertIn("budget::close1", [t for _r, t in unc], unc)

    def test_marker_owner_is_innermost_enclosing_function_by_braces(self):
        mod = outer_mod()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            rel = "crates/agent-runner/src/budget/close.rs"
            init_repo(root, {rel: 'pub fn close() {\n    mark!("budget::close");\n}\n',
                             "docs/tasks/blocks.json": json.dumps({"outer": []})}, branch="task/X")
            write(root, rel, 'pub fn close() {\n    fn helper() {}\n    mark!("budget::close");\n}\n')
            git(root, "add", ".")
            git(root, "commit", "-m", "add nested helper")
            self.assertEqual(mod["marker_removed_errors"](root), [])
            current = mod["_collect_markers_from_texts"]([(rel, (root / rel).read_text())])
            self.assertEqual(current[0]["fn"], "close")

    def test_mine_without_results_uses_entry_owner_card_python_path(self):
        cards = outer_cards()
        for c in cards:
            if c["id"] == "P15-X33":
                c["tests"] = ["tools/tests/test_owner.py"]
            elif c["id"] == "P15-L07":
                c["tests"] = ["tools/tests/test_other.py"]
        with tempfile.TemporaryDirectory() as tmp:
            root = outer_repo(tmp, [entry("py_same", card="P15-X33", by=["P15-L07"])], cards, merged=[], branch="task/P15-L07")
            write(root, "tools/tests/test_owner.py", "import unittest\nclass T(unittest.TestCase):\n    def test_py_same(self):\n        pass\nif __name__ == '__main__': unittest.main()\n")
            r = run_outer(root, "mine", "P15-L07")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 0, out)
            self.assertIn("test_py_same", out)


class Tail475OuterChecks(unittest.TestCase):
    def test_fn_body_open_skips_arrows_and_shifts(self):
        fn_open = outer_mod()["_fn_body_open"]
        cases = [
            "fn f() -> Buffer<fn() -> (), {4}> {",
            "fn f(a: [u8; 1 << 4]) {",
            "fn f<T>() where T: Into<Vec<u8>> {",
            "fn f(a: [u8; 1 >> 4]) {",
            "fn f<T: X>() -> Foo<<T as X>::Assoc, {4}> {",
            "fn f() -> <<T as A>::B as C>::D {",
            "fn f(a: Foo<[u8; 8 >> 1]>, b: [u8; {1 >> 2}]) {",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertEqual(fn_open(text, 0), text.rindex("{"), text)


class SingleCommitChecks(unittest.TestCase):
    TEST = "tools/tests/test_x.py"
    PRODUCT = "crates/agent-runner/src/foo.rs"

    def _single(self, card_id, changes):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            cards = [
                mkcard("P15-X99", stage="1", kind="outer", tests=[self.TEST]),
                mkcard("P15-T99", stage="1", kind="tests", tests=[self.TEST]),
                mkcard("P15-N99", stage="1", tests=[self.TEST]),
            ]
            init_repo(root, {"docs/tasks/fake.json": json.dumps({"tasks": cards}),
                             self.TEST: "old\n", self.PRODUCT: "old\n"},
                      branch=f"task/{card_id}")
            for rels in changes:
                for rel in rels:
                    write(root, rel, "new\n")
                git(root, "add", ".")
                git(root, "commit", "-m", "change")
            return run_outer(root, "single", card_id, "--base", "main")

    def test_a_single_commit_of_tests_only_is_fine(self):
        cases = [
            ("outer tests only", "P15-X99", [[self.TEST]], 0),
            ("tests card tests only", "P15-T99", [[self.TEST]], 0),
            ("outer product one commit", "P15-X99", [[self.TEST, self.PRODUCT]], 1),
            ("outer product two commits", "P15-X99", [[self.TEST], [self.PRODUCT]], 1),
            ("normal card tests only", "P15-N99", [[self.TEST]], 1),
            ("normal card product only", "P15-N99", [[self.PRODUCT]], 1),
        ]
        for name, card, changes, want in cases:
            with self.subTest(name=name):
                r = self._single(card, changes)
                self.assertEqual(r.returncode, want, (name, r.stdout, r.stderr))


if __name__ == "__main__":
    unittest.main()
