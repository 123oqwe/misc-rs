"""#473 第1/6条、#475 五条、#482 四条：check_paths/check_tdd/plan/break 先红后绿用例。"""
import ast
import json
import pathlib
import runpy
import subprocess
import sys
import tempfile
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
GIT = ["-c", "user.name=t", "-c", "user.email=t@example.com"]


def mod(name):
    return runpy.run_path(str(TOOLS / name))


def write(root, rel, text):
    p = pathlib.Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def git_repo(root, *args):
    return subprocess.run(["git", *GIT, *args], cwd=root, capture_output=True, text=True)


def make_old_repo(tmp, cid):
    root = pathlib.Path(tmp) / "r"
    root.mkdir()
    git_repo(str(root), "init", "-b", "main")
    card = {"id": cid, "title": "old", "phase": 1, "trunk": True, "owns": [],
            "tests": ["crates/a/tests/t.rs"]}
    write(root, "docs/tasks/cards.json", json.dumps({"tasks": [card]}))
    write(root, "crates/a/tests/t.rs", "#[test]\nfn t() {\nassert_eq!(f(), 1);\n}\n")
    git_repo(str(root), "add", ".")
    git_repo(str(root), "commit", "-m", "base")
    git_repo(str(root), "checkout", "-b", f"task/{cid}")
    write(root, "README.md", "changed\n")
    git_repo(str(root), "add", ".")
    git_repo(str(root), "commit", "-m", "change")
    return str(root)


def run_tool(root, script, *args):
    return subprocess.run([sys.executable, "-I", str(TOOLS / script), *args, "--root", str(root)],
                          cwd=".", capture_output=True, text=True)


class GuardsLeftChecks(unittest.TestCase):
    def test_473_1_custom_assert_generic_and_continuation(self):
        g = mod("check_paths.py")["growth_issues"]
        base = "#[test]\nfn t() {\n    assert_sorted(g(1));\n}\n"
        for old, new in (
            ("#[test]\nfn t() {\n    assert_sorted::<i32>(g(1));\n}\n",
             "#[test]\nfn t() {\n}\n"),
            ("#[test]\nfn t() {\n    assert_sorted::<i32>(g(1));\n}\n",
             "#[test]\nfn t() {\n    assert_sorted::<i32>(g(2));\n}\n"),
            ("#[test]\nfn t() {\n    assert_sorted\n        (g(1));\n}\n",
             "#[test]\nfn t() {\n    assert_sorted\n        (g(2));\n}\n"),
        ):
            out = g(old, new, path="crates/x/tests/a.rs")
            self.assertTrue(any("assertion changed or removed" in x for x in out), out)
        same = "#[test]\nfn t() {\n    assert_count = 1;\n    assert_sorted(g(1));\n}\n"
        self.assertFalse(any("assertion changed or removed" in x
                             for x in g(same, same, path="crates/x/tests/a.rs")))

    def test_473_6_struct_brace_inside_condition_parens(self):
        g = mod("check_paths.py")["growth_issues"]
        old = ("#[test]\nfn t() {\n    assert_eq!(f(), want());\n}\n"
               "fn want() -> i32 {\n    if check(P { a: 1 }) { 1 } else { 2 }\n}\n")
        new = old.replace("P { a: 1 }", "P { a: 1, b: 2 }")
        self.assertEqual(g(old, new, path="crates/x/tests/a.rs"), [])
        bad = old.replace("if check(P { a: 1 }) { 1 } else { 2 }",
                          "if check(P { a: 2 }) { 1 } else { 2 }")
        self.assertTrue(g(old, bad, path="crates/x/tests/a.rs"))

    def test_475_1_switched_off_nested_branches_and_shell(self):
        sw = mod("check_paths.py")["_switched_off"]
        self.assertTrue(sw("tools/tests/test_x.py",
                           "if False:\n    def test_a():\n        assert True\n"))
        self.assertTrue(sw("tools/tests/test_x.py",
                           "import sys\nif True:\n    raise SystemExit(0)\n"))
        self.assertTrue(sw("tools/tests/test_x.py",
                           "try:\n    raise SystemExit(0)\nfinally:\n    pass\n"))
        self.assertTrue(sw("tools/tests/test_x.sh",
                           "#!/bin/sh\nif true; then exit 0; fi\n"))
        self.assertFalse(sw("tools/tests/test_x.py",
                            "import sys\nif sys.platform == 'win32':\n    def test_a():\n        pass\n"))
        self.assertFalse(sw("tools/tests/test_x.sh",
                            "#!/bin/sh\nif [ \"$(uname)\" = Darwin ]; then exit 0; fi\n"))

    def test_482_1_switched_off_local_alias_scoped(self):
        sw = mod("check_paths.py")["_switched_off"]
        code = ("import pytest\ndef test_a():\n    pytest = sys\n    pass\n"
                "def test_b():\n    pytest.skip('x')\n")
        self.assertIn(5, sw("tools/tests/test_x.py", code))
        normal = "import pytest as pt\ndef test_a():\n    pt.skip('x')\n"
        self.assertTrue(sw("tools/tests/test_x.py", normal))

    def test_482_2_helper_moved_same_name_changed_value(self):
        g = mod("check_paths.py")["growth_issues"]
        old = ("mod a {\nfn want() -> i32 {\n42\n}\n#[test]\nfn t() {\n"
               "assert_eq!(f(), want());\n}\n}\n")
        new = ("mod a {\nfn want() -> i32 {\n42\n}\n}\n"
               "mod z {\nfn want() -> i32 {\n43\n}\n#[test]\nfn t() {\n"
               "assert_eq!(f(), want());\n}\n}\n")
        issues = g(old, new, path="crates/x/tests/a.rs")
        self.assertTrue(any("helper value changed" in x for x in issues), issues)
        same = new.replace("43", "42")
        self.assertEqual(g(old, same, path="crates/x/tests/a.rs"), [])

    def test_482_3_p1_x25_recognized_as_merged_old_card(self):
        for cid in ("P1-X25",):
            with self.subTest(cid=cid), tempfile.TemporaryDirectory() as tmp:
                root = make_old_repo(tmp, cid)
                pw = run_tool(root, "check_paths.py", "--task", cid,
                              "--base", "main", "--head", "HEAD")
                td = run_tool(root, "check_tdd.py", "--task", cid,
                              "--base", "main", "--head", "HEAD")
                self.assertEqual(pw.returncode, 1, pw.stdout + pw.stderr)
                self.assertEqual(td.returncode, 1, td.stdout + td.stderr)
                self.assertIn("合过了", pw.stdout + pw.stderr)
                self.assertIn("合过了", td.stdout + td.stderr)

    def test_475_2_verify_materials_non_string_case_names(self):
        b = mod("break.py")
        card = {"id": "P15-A01", "cases": [{"name": "a", "kind": "ok"}],
                "contract": {"reject": "b"}}
        challenges = [{"when": "pr", "catches": "x", "kind": "hidden",
                       "how": "some how words enough", "red": "some red words"}]
        manifest = {"card": "P15-A01",
                    "patches": [
                        {"id": "p1", "file": "a.py", "line": 1, "cases": ["a"],
                         "assertion": "assert", "patch": "p1.patch"},
                        {"id": "p2", "file": "a.py", "line": 2, "cases": ["a"],
                         "assertion": "assert", "patch": "p2.patch"},
                        {"id": "p3", "file": "a.py", "line": 3, "cases": ["a"],
                         "assertion": "assert", "patch": "p3.patch", "reject": True}],
                    "challenges": [{"id": "c1", "catches": "x", "script": "s.sh",
                                    "cases": [{"x": 1}], "patch": "b.patch",
                                    "assertion": "assert"}]}
        errs = b["verify_materials"](card, challenges, manifest)
        self.assertTrue(any("用例名认不得" in e for e in errs), errs)
        manifest2 = json.loads(json.dumps(manifest))
        manifest2["challenges"][0]["cases"] = ["a"]
        self.assertEqual(b["verify_materials"](card, challenges, manifest2), [])
        manifest2["patches"][0]["cases"] = [{}]
        errs2 = b["verify_materials"](card, challenges, manifest2)
        self.assertTrue(any("用例名认不得" in e for e in errs2), errs2)


    def test_482_4_const_sample_keeps_empty_mod_and_reports_value(self):
        g = mod("check_paths.py")["growth_issues"]
        old = "mod a {\nconst W: i32 = 1;\n}\n"
        new = ("mod a {\n}\nmod m {\nconst W: i32 = 2;\n}\n"
               "mod z {\nconst W: i32 = 1;\n}\n")
        out = g(old, new, (), False, False, False, path="crates/x/tests/a.rs")
        self.assertTrue(any("literal changed or removed" in x for x in out), out)

    def test_482_5_9_bad_py_calls_scope_and_targets(self):
        M = mod("check_tdd.py")
        old = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(1)\n"
        cases = [
            ("default setattr", "\ndef test_z(x=setattr(T, 'test_a', None)):\n    pass\n", 1),
            ("decorator patch", "\n@mock.patch.object(T, 'test_a')\ndef test_z():\n    pass\n", 1),
            ("body setattr old class", "\ndef test_z():\n    setattr(T, 'test_a', None)\n", 1),
            ("client.patch allowed", "\ndef test_z(self, client):\n    client.patch('/x')\n", 0),
            ("patch product fn allowed",
             "\nimport unittest.mock as mock\ndef test_z():\n    mock.patch('product.fn')\n", 0),
            ("own object setattr allowed", "\ndef test_z():\n    obj = object()\n    setattr(obj, 'x', 1)\n", 0),
            ("own object patch allowed", "\ndef test_z():\n    obj.patch('x')\n", 0),
        ]
        for label, addition, want in cases:
            bad = M["_late_py"](old, old + addition, set(), False, True)
            self.assertEqual(bool(bad), bool(want), (label, bad))
        nested = ("\nclass B(unittest.TestCase):\n    def test_new(self):\n"
                  "        def test_a():\n            setattr(T, 'test_a', None)\n"
                  "        test_a()\n")
        M["_bad_py_calls"](old + nested, {"T"})
        self.assertIn(("B.", "test_new"), M["_bad_py_calls"](old + nested, {"T"}))
        self.assertNotIn(("B.", "test_a"), M["_bad_py_calls"](old + nested, {"T"}))
        safe = old + ("\nclass B(unittest.TestCase):\n    def test_new(self):\n"
                      "        def test_a():\n            return 1\n"
                      "        self.assertEqual(test_a(), 1)\n")
        self.assertEqual(M["_late_py"](old, safe, set(), False, True), [])

    def test_482_6_7_8_switched_off_os_exit_and_try_handlers(self):
        sw = mod("check_paths.py")["_switched_off"]
        cases = [
            ("os._exit in test", "import os\ndef test_a():\n    os._exit(0)\n", True),
            ("os._exit in assertRaises",
             "import os\nimport unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n"
             "        with self.assertRaises(SystemExit):\n            os._exit(0)\n", True),
            ("os._exit in except", "import os\ntry:\n    pass\nexcept SystemExit:\n    os._exit(0)\n", True),
            ("os._exit top", "import os\nos._exit(0)\n", True),
            ("except tuple sys.exit",
             "import sys\ntry:\n    pass\nexcept (ValueError, SystemExit):\n    sys.exit(0)\n", True),
            ("try body sys.exit caught", "import sys\ntry:\n    sys.exit(0)\nexcept SystemExit:\n    pass\n", False),
            ("func in try called outside",
             "import sys\ntry:\n    def f():\n        sys.exit(0)\nexcept SystemExit:\n    pass\nf()\n", True),
        ]
        for label, src, want in cases:
            self.assertEqual(bool(sw("tools/tests/test_x.py", src)), want,
                             (label, sw("tools/tests/test_x.py", src)))

    def test_482_10_moved_same_name_all_values_checked(self):
        g = mod("check_paths.py")["growth_issues"]
        old = ("mod a {\n#[test]\nfn t() {\nlet x = 1;\n"
               "assert_eq!(x, 1);\n}\n}\n")
        m = ("mod m {\n#[test]\nfn t() {\nlet x = 2;\n"
             "assert_eq!(x, 2);\n}\n}\n")
        z = ("mod z {\n#[test]\nfn t() {\nlet x = 1;\n"
             "assert_eq!(x, 1);\n}\n}\n")
        for new in (m + z, z + m):
            out = g(old, new, (), False, False, False, path="crates/x/tests/a.rs")
            self.assertTrue(any("literal changed or removed" in x for x in out), out)
        oldc = "mod a {\nconst N: i32 = 1;\n}\n"
        for new in ("mod a {\n}\nmod m {\nconst N: i32 = 2;\n}\nmod z {\nconst N: i32 = 1;\n}\n",
                    "mod a {\n}\nmod z {\nconst N: i32 = 1;\n}\nmod m {\nconst N: i32 = 2;\n}\n"):
            out = g(oldc, new, (), False, False, False, path="crates/x/tests/a.rs")
            self.assertTrue(any("literal changed or removed" in x for x in out), out)
        oldm = "mod a {\nconst N: i32 = 1;\n}\nmod b {\nconst N: i32 = 2;\n}\n"
        newm = "mod m {\nconst N: i32 = 1;\n}\nmod z {\nconst N: i32 = 2;\n}\n"
        out = g(oldm, newm, (), False, False, False, path="crates/x/tests/a.rs")
        self.assertFalse(any("literal changed or removed" in x for x in out), out)



    def test_473_9_blank_py_inline_comment_backslash(self):
        blank = mod("break.py")["_blank_test"]
        samples = {
            "inline_comment_bs": b"def test_ok():  # note \\\n    assert True\n",
            "normal_inline_comment": b"def test_ok():  # note\n    assert True\n",
        }
        for name, src in samples.items():
            with self.subTest(name=name):
                out = blank("test_x.py", src)
                ast.parse(out.decode("utf-8"))
                ns = {}
                exec(compile(out, "<blank>", "exec"), ns)
                with self.assertRaises(SystemExit):
                    ns["test_ok"]()

    def test_413_test_section_four_cases(self):
        g = mod("check_paths.py")["growth_issues"]
        old = ("mod a {\n#[test]\nfn t() {\nlet w = 1;\n"
               "assert_eq!(f(), w);\n}\n}\n")
        new = ("mod m {\n#[test]\nfn t() {\nlet w = 2;\n"
               "assert_eq!(f(), w);\n}\n}\n"
               "mod z {\n#[test]\nfn t() {\nlet w = 1;\n"
               "assert_eq!(f(), w);\n}\n}\n")
        out = g(old, new, (), False, False, False, path="crates/x/tests/a.rs")
        self.assertTrue(any("literal changed or removed" in x for x in out), out)
        oldc = "mod a {\nconst W: i32 = 1;\n}\n"
        newc = ("mod m {\nconst W: i32 = 2;\n}\n"
                "mod z {\nconst W: i32 = 1;\n}\n")
        out = g(oldc, newc, (), False, False, False, path="crates/x/tests/a.rs")
        self.assertTrue(any("literal changed or removed" in x for x in out), out)
        moved = ("mod a {\n#[test]\nfn keep() {}\n}\n"
                 "mod m {\n#[test]\nfn t() {\nlet w = 1;\n"
                 "assert_eq!(f(), w);\n}\n}\n")
        out = g(old, moved, (), False, False, False, path="crates/x/tests/a.rs")
        self.assertFalse(any("literal changed or removed" in x for x in out), out)
        for p in sorted(ROOT.glob("crates/*/tests/**/*.rs")):
            txt = p.read_text(encoding="utf-8")
            rel = str(p.relative_to(ROOT))
            self.assertEqual(g(txt, txt, (), False, False, False, path=rel), [], rel)

    def test_475_3_4_5_plan_guard_fixes(self):
        T = runpy.run_path(str(ROOT / "tools/tests/test_plan.py"))
        mkcard, base_root, run_check = T["mkcard"], T["base_root"], T["run_check"]
        for key in ("use", "write", "change"):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as tmp:
                card = mkcard("P15-A01")
                card["how"][key] = 5
                root = base_root(tmp, {"p15-1-x.json": [card]})
                rc, out = run_check(root)
                self.assertEqual(rc, 1, out)
                self.assertNotIn("Traceback", out)
                self.assertIn(f"P15-A01: how.{key} must be a list", out)
        with tempfile.TemporaryDirectory() as tmp:
            old = T["mkold"]()
            old["owns"] = ["crates/a/src/missing.rs"]
            root = base_root(tmp, {"phase1.json": [old],
                                   "p15-1-x.json": [mkcard("P15-A01", after=["P15-Z99"])]})
            rc, out = run_check(root)
            self.assertEqual(rc, 1, out)
            self.assertIn("P15-A01: after names unknown card P15-Z99", out)
        for path in ("crates/x/tests/main.rs", "crates/x/tests/a.rs"):
            with self.subTest(path=path), tempfile.TemporaryDirectory() as tmp:
                card = mkcard("P15-A01", tests=[path, path])
                root = base_root(tmp, {"p15-1-x.json": [card]})
                rc, out = run_check(root)
                self.assertIn(f"tests 重名：{path} 在 P15-A01 这张卡里写了两遍", out)
        with tempfile.TemporaryDirectory() as tmp:
            a = mkcard("P15-A01", tests=["crates/x/tests/one.rs"])
            b = mkcard("P15-A02", tests=["crates/x/tests/one.rs"])
            root = base_root(tmp, {"p15-1-x.json": [a, b]})
            rc, out = run_check(root)
            self.assertNotIn("tests 重名", out)


if __name__ == "__main__":
    unittest.main()
