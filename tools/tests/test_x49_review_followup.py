#!/usr/bin/env python3
"""P1-X49 首轮云端意见的九个补测（每条一个用例，带该过的反例）。"""
import copy
import importlib.util
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
import runpy

HERE = pathlib.Path(__file__).resolve()
TOOLS = HERE.parent.parent
REPO = TOOLS.parent
PLAN = TOOLS / "plan.py"
OUTER = TOOLS / "outer.py"
GATE = TOOLS / "gate.py"
CHECK_PATHS = TOOLS / "check_paths.py"
NIGHTLY = REPO / ".github" / "workflows" / "nightly.yml"
GIT_ID = ["-c", "user.name=test", "-c", "user.email=test@example.com"]


def _load_outer_test_helpers():
    spec = importlib.util.spec_from_file_location("x49_outer_helpers", str(HERE.parent / "test_outer.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _git(root, *args):
    return subprocess.run(["git", *GIT_ID, *args], cwd=root, capture_output=True, text=True)


def _write(root, rel, text="x\n"):
    p = pathlib.Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")
    return p


_MODULES = {}
def _load(path):
    key = str(path)
    if key not in _MODULES:
        spec = importlib.util.spec_from_file_location("x49_mod_" + path.stem, str(path))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _MODULES[key] = mod.__dict__
    return _MODULES[key]


class X49ReviewFollowupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers = _load_outer_test_helpers()

    def test_5084189680_gate_evidence_requires_candidate_ancestor_for_2a(self):
        mod = _load(PLAN)
        mod["_main_ci_green"] = lambda root, card: True

        def make(root, ancestor):
            root.mkdir(parents=True, exist_ok=True)
            _git(root, "init", "-b", "main")
            _write(root, "crates/agent-cli/src/lib.rs", "pub fn f() {}\n")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "candidate")
            cand = _git(root, "rev-parse", "HEAD").stdout.strip()
            if ancestor:
                _write(root, "docs/gates/2A.md", f"Result: pass\nCommit: {cand}\n")
                _git(root, "add", ".")
                _git(root, "commit", "-m", "[P15-X01] gate")
            else:
                _git(root, "checkout", "--orphan", "gate-only")
                _git(root, "rm", "-rf", "--ignore-unmatch", ".")
                _write(root, "docs/gates/2A.md", f"Result: pass\nCommit: {cand}\n")
                _git(root, "add", ".")
                _git(root, "commit", "-m", "[P15-X01] gate")
            at = _git(root, "rev-parse", "HEAD").stdout.strip()
            _git(root, "update-ref", "refs/remotes/origin/main", at)
            return mod["_gate_evidence_ok"](pathlib.Path(root), {"id": "P15-X01", "stage": "2A"})

        with tempfile.TemporaryDirectory() as tmp:
            self.assertTrue(make(pathlib.Path(tmp) / "good", True))
        with tempfile.TemporaryDirectory() as tmp:
            self.assertFalse(make(pathlib.Path(tmp) / "bad", False))

    def test_5084189693_merge_conflict_elsewhere_still_checks_outer_role(self):
        mod = _load(CHECK_PATHS)

        def make(tmp, role):
            root = pathlib.Path(tmp) / "r"
            root.mkdir()
            _git(root, "init", "-b", "main")
            reg0 = {"outer": [{"name": "a", "card": "P15-X33", "by": ["P15-L07"], "stage": "1"}],
                    "blocks": [], "pieces": [], "no_block": []}
            reg1 = copy.deepcopy(reg0)
            reg1["outer"][0]["by"].append("P15-R12")
            cards = {"tasks": [{"id": "P15-R12"}, {"id": "P15-L07"}, {"id": "P15-L08"}, {"id": "P15-X33"}]}
            _write(root, "docs/tasks/blocks.json", json.dumps(reg0))
            _write(root, "docs/tasks/p15-1-x.json", json.dumps(cards))
            _write(root, "crates/agent-runner/src/db/x.rs", 'pub fn f() { stub!("P15-R12"); }\n')
            _write(root, "README.md", "base\n")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "base")
            _git(root, "checkout", "-b", "task/P15-L08")
            _write(root, "README.md", "feature\n")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "[P15-L08] feature")
            _git(root, "checkout", "main")
            _git(root, "checkout", "-b", "other")
            _write(root, "README.md", "other\n")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "[P15-L07] other readme")
            _write(root, "docs/tasks/blocks.json", json.dumps(reg1))
            _git(root, "add", ".")
            _git(root, "commit", "-m", "[P15-L07] add by\n\nRole: outer")
            _git(root, "checkout", "task/P15-L08")
            r = _git(root, "merge", "other")
            self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
            _write(root, "README.md", "merged\n")
            _git(root, "add", ".")
            msg = "[P15-L08] merge other" + ("\n\nRole: outer" if role else "")
            _git(root, "commit", "-m", msg)
            errors, allowed = mod["_outer_registry_errors"](root, "main", "HEAD", "P15-L08", {"id": "P15-L08"})
            return errors, allowed

        with tempfile.TemporaryDirectory() as tmp:
            errors, ok = make(tmp, True)
            self.assertEqual(errors, [])
            self.assertTrue(ok)
        with tempfile.TemporaryDirectory() as tmp:
            errors, ok = make(tmp, False)
            self.assertIn("the registry is changed by the outer author, not the writer", errors)
            self.assertFalse(ok)

    def test_5084189710_not_due_filter_skips_eval_nightly_and_other_systems(self):
        ot = self.helpers
        entries = [
            ot.entry("due_linux", on=["linux"], by=["P15-L08"]),
            ot.entry("wait_linux", on=["linux"], by=["P15-L09"]),
            ot.entry("mac_only", on=["macos"], by=["P15-L08"]),
            ot.entry("night_only", on=["nightly"], by=["P15-L08"]),
            ot.entry("eval_only", on=["linux"], level="eval", by=["P15-L08"]),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = ot.outer_repo(tmp, entries, ot.outer_cards(), merged=["P15-L08", "P15-X33"],
                                 branch="task/P15-L09")
            r = ot.run_outer(root, "filter", "--on", "linux", "--not-due", "--merged", "P15-L08")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("wait_linux", r.stdout)
            for bad in ("due_linux", "mac_only", "night_only", "eval_only"):
                self.assertNotIn(bad, r.stdout)

    def test_5084189736_plan_card_os_defaults_to_linux_only(self):
        mod = _load(PLAN)
        reg = {"outer": [{"name": "r1", "by": ["P15-X01"]},
                          {"name": "r2", "by": ["P15-X01"], "on": ["macos"]}]}
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write(root, "docs/tasks/blocks.json", json.dumps(reg))
            P = types.SimpleNamespace(root=root,
                                      p15_all={"P15-X01": {"title": "t", "stage": "1", "kind": "worker", "what": "w"}})
            out, errs = mod["render_p15_card"](P, "P15-X01")
            self.assertEqual(errs, [])
            section = out.split("## os\n", 1)[1].split("\n## ", 1)[0]
            lines = [x.strip() for x in section.splitlines() if x.strip()]
            self.assertIn("- linux", lines)
            self.assertNotIn("- windows", lines)
            self.assertIn("- macos", lines)
            # an explicit os list still keeps its own platforms
            P.p15_all["P15-X01"]["os"] = ["windows"]
            out2, _ = mod["render_p15_card"](P, "P15-X01")
            section2 = out2.split("## os\n", 1)[1].split("\n## ", 1)[0]
            lines2 = [x.strip() for x in section2.splitlines() if x.strip()]
            self.assertIn("- windows", lines2)
            self.assertNotIn("- linux", lines2)

    def test_5084189759_report_bridge_registry_uses_root(self):
        mod = _load(OUTER)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _write(root, "docs/proposals/p15/check_how.py",
                   "def bridge_jobs():\n    return [{'suite':'bridge','owner':'P15-X33','providers':['P15-T37'],"
                   "'first_due':'3','selector':'test_custom_root','file':'tests/x.rs','systems':['linux'],"
                   "'groups':['real'],'goal':'g','negative':'n','evidence_schema':'job-v2'}]\n")
            rows = mod["_bridge_rows"](root)
            self.assertEqual([r.get("selector") for r in rows], ["test_custom_root"])
            empty = root.parent / (root.name + "-empty")
            empty.mkdir()
            fallback = mod["_bridge_rows"](empty)
            self.assertIn("test_bridge_published", [r.get("selector") for r in fallback])

    def test_5084189768_plain_panic_is_not_an_assertion_red(self):
        mod = _load(OUTER)
        reason = mod["_proof_assertion_reason"]
        text, why = reason("thread 'main' panicked at src/main.rs:10:5:\nboom\n")
        self.assertEqual(text, "")
        self.assertEqual(why, "panic is not an assertion: boom")
        text2, why2 = reason("thread 'main' panicked at src/main.rs:10:5:\nassertion `left == right` failed\n")
        self.assertTrue(text2)
        self.assertEqual(why2, "")

    def test_5084189781_jobs_parity_does_not_include_block_status(self):
        mod = _load(GATE)
        self.assertNotIn("block-status", mod["JOBS_PARITY"])
        for name in ("fmt", "plan", "test ubuntu-24.04"):
            self.assertIn(name, mod["JOBS_PARITY"])
        self.assertIn("block-status", (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))

    def test_5084189834_nightly_outer_gate_has_cancelled_guard(self):
        def guarded(text):
            lines = text.splitlines()
            for i, line in enumerate(lines):
                if re.match(r"^\s*-\s+name:\s*outer\.py gate \(nightly\)\s*$", line):
                    block = []
                    indent = len(line) - len(line.lstrip())
                    for nxt in lines[i + 1:]:
                        if re.match(rf"^\s{{0,{indent}}}-\s", nxt):
                            break
                        block.append(nxt)
                    return any(re.match(r"^\s+if:\s*\$\{\{\s*!cancelled\(\)\s*\}\}\s*$", b) for b in block)
            return False

        self.assertTrue(guarded("      - name: outer.py gate (nightly)\n        if: ${{ !cancelled() }}\n        run: x\n"))
        self.assertFalse(guarded("      - name: outer.py gate (nightly)\n        run: x\n"))
        self.assertTrue(guarded(NIGHTLY.read_text(encoding="utf-8")))

    def test_5084189852_mine_rejects_wrong_tree_or_system(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _git(root, "init", "-b", "main")
            _write(root, "x.txt", "x\n")
            _git(root, "add", ".")
            _git(root, "commit", "-m", "base")
            head = _git(root, "rev-parse", "HEAD").stdout.strip()
            tree = _git(root, "rev-parse", "HEAD^{tree}").stdout.strip()
            cmd = [sys.executable, "-I", str(OUTER), "--root", str(root), "--merged", "P15-X33",
                   "mine", "P15-X33", "--on", "linux"]

            def run(data):
                _write(root, "target/outer/results-linux.json", json.dumps(data))
                return subprocess.run(cmd, capture_output=True, text=True)

            ok = run({"commit": head, "tree": tree, "system": "linux", "tests": []})
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            bad_tree = run({"commit": head, "tree": "0" * 40, "system": "linux", "tests": []})
            self.assertEqual(bad_tree.returncode, 1, bad_tree.stdout + bad_tree.stderr)
            self.assertIn("these results are for another tree", bad_tree.stdout + bad_tree.stderr)
            bad_sys = run({"commit": head, "tree": tree, "system": "windows", "tests": []})
            self.assertEqual(bad_sys.returncode, 1, bad_sys.stdout + bad_sys.stderr)
            self.assertIn("these results are for another system", bad_sys.stdout + bad_sys.stderr)


if __name__ == "__main__":
    unittest.main()
