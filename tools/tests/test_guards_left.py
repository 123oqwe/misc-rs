"""#473 第1/6条、#475 五条、#482 四条：check_paths/check_tdd/plan/break 先红后绿用例。"""
import ast
import json
import pathlib
import runpy
import subprocess
import sys
import tempfile
import time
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
        base_impl = ("#[test]\nfn t() {\ng(Buf.write(1));\n}\nstruct Buf;\n"
                     "impl Write for Buf {\nfn write(&mut self) -> i32 {\n1\n}\n}\n")
        extra_impl = base_impl + ("struct BlockingOut;\nimpl Write for BlockingOut {\n"
                                  "fn write(&mut self) -> i32 {\n2\n}\n}\n")
        self.assertEqual(g(base_impl, extra_impl, path="crates/x/tests/a.rs"), [])
        renamed = ("#[test]\nfn t() {\ng(Buf.write(1));\n}\nstruct Buf;\n"
                   "impl Write for NewBuf {\nfn write(&mut self) -> i32 {\n2\n}\n}\n")
        self.assertTrue(any("helper value changed" in x
                            for x in g(base_impl, renamed, path="crates/x/tests/a.rs")))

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
            ("client.patch allowed",
             "\ndef test_z(self, client):\n    client.patch('/x')\n    self.assertEqual(1, 1)\n", 1),
            ("patch product fn allowed",
             "\nimport unittest.mock as mock\ndef test_z(self):\n"
             "    with mock.patch('product.fn'):\n        pass\n"
             "    self.assertEqual(1, 1)\n", 1),
            ("own object setattr allowed",
             "\ndef test_z(self):\n    obj = object()\n    setattr(obj, 'x', 1)\n"
             "    self.assertEqual(1, 1)\n", 1),
            ("plain obj.patch blocked",
             "\ndef test_z(self):\n    obj.patch('x')\n    self.assertEqual(1, 1)\n", 1),
            ("type(self) test_a", "\ndef test_z(self):\n    setattr(type(self), 'test_a', None)\n", 1),
            ("self class test_a", "\ndef test_z(self):\n    setattr(self.__class__, 'test_a', None)\n", 1),
            ("cls any attr", "\ndef test_z(cls):\n    setattr(cls, 'x', 1)\n", 1),
            ("file class any attr", "\ndef test_z():\n    setattr(T, 'x', 1)\n", 1),
            ("own object test attr", "\ndef test_z():\n    setattr(obj, 'test_a', None)\n", 1),
            ("own object hook attr", "\ndef test_z():\n    setattr(obj, 'setUp', None)\n", 1),
            ("patch string test attr", "\ndef test_z():\n    mock.patch('test_x.T.test_a').start()\n", 1),
            ("patch string hook", "\ndef test_z():\n    mock.patch('test_x.T.setUp').start()\n", 1),
            ("patch string product",
             "\nfrom unittest import mock\ndef test_z(self):\n    with mock.patch('os.getcwd'):\n        pass\n"
             "    self.assertEqual(1, 1)\n", 1),
            ("patch.object class", "\ndef test_z():\n    mock.patch.object(T, 'x')\n", 1),
            ("patch.object object test attr",
             "\ndef test_z():\n    mock.patch.object(o, 'test_a')\n", 1),
            ("patch.object imported normal attr",
             "\nimport product\nfrom unittest import mock\ndef test_z(self):\n"
             "    with mock.patch.object(product, 'v'):\n        pass\n"
             "    self.assertEqual(1, 1)\n", 1),
            ("patch.multiple class", "\ndef test_z():\n    mock.patch.multiple(T, v=1)\n", 1),
            ("patch.multiple test kw", "\ndef test_z():\n    mock.patch.multiple(o, test_a=1)\n", 1),
            ("patch.multiple normal",
             "\ndef test_z(self):\n    mock.patch.multiple(o, v=1)\n    self.assertEqual(1, 1)\n", 1),
            ("delattr class", "\ndef test_z():\n    delattr(T, 'x')\n", 1),
            ("delattr test attr", "\ndef test_z():\n    delattr(o, 'test_a')\n", 1),
            ("delattr normal",
             "\ndef test_z(self):\n    delattr(o, 'v')\n    self.assertEqual(1, 1)\n", 1),
        ]
        for label, addition, want in cases:
            bad = M["_late_py"](old, old + addition, set(), False, True)
            self.assertEqual(bool(bad), bool(want), (label, bad))
        nested = ("\nclass B(unittest.TestCase):\n    def test_new(self):\n"
                  "        def test_a():\n            setattr(T, 'test_a', None)\n"
                  "        test_a()\n")
        M["_bad_py_calls"](old + nested)
        self.assertIn(("B.", "test_new"), M["_bad_py_calls"](old + nested))
        self.assertNotIn(("B.", "test_a"), M["_bad_py_calls"](old + nested))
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

    def test_482_10_moved_test_inline_assert_and_pairs(self):
        g = mod("check_paths.py")["growth_issues"]
        def moved(macro, val, reverse=False):
            old = f"mod a {{\n    #[test]\n    fn t() {{ {macro.format(val)} }}\n}}\n"
            changed = f"mod a {{\n}}\nmod m {{\n    #[test]\n    fn t() {{ {macro.format(val + 1)} }}\n}}\n"
            decoy = f"mod z {{\n    #[test]\n    fn t() {{ {macro.format(val)} }}\n}}\n"
            return old, (decoy + changed if reverse else changed + decoy)
        for macro in ("assert!(got() == {});", "assert_eq!(got(), {});",
                      "assert_ne!(got(), {});", "assert_sorted!(got(), {});"):
            for reverse in (False, True):
                old, new = moved(macro, 1, reverse)
                out = g(old, new, (), False, False, False, path="crates/a/tests/x.rs")
                self.assertTrue(any("assertion changed or removed" in x for x in out),
                                (macro, reverse, out))
            old, new = moved(macro, 1)
            out = g(old, "mod a {\n}\nmod m {\n    #[test]\n    fn t() { "
                     + macro.format(1) + " }\n}\n", (), False, False, False,
                     path="crates/a/tests/x.rs")
            self.assertFalse(any("assertion changed" in x for x in out), (macro, out))
        two = ("mod a {\n    #[test]\n    fn t() { assert_eq!(got(), 1); }\n}\n"
               "mod b {\n    #[test]\n    fn t() { assert_eq!(got(), 5); }\n}\n")
        both = two.replace("mod a", "mod m").replace("mod b", "mod n")
        out = g(two, both, (), False, False, False, path="crates/a/tests/x.rs")
        self.assertTrue(any("mod line removed" in x for x in out), out)
        changed = both.replace("assert_eq!(got(), 5);", "assert_eq!(got(), 6);")
        out = g(two, changed, (), False, False, False, path="crates/a/tests/x.rs")
        self.assertTrue(any("assertion changed or removed" in x for x in out), out)
        replaced_old = "mod a {\n    #[test]\n    fn t() { assert_eq!(got(), 1); }\n}\n"
        replaced_new = "mod a {\n}\nmod m {\n    #[test]\n    fn t() { assert_eq!(got(), 2); }\n}\n"
        self.assertEqual(g(replaced_old, replaced_new, ("t",), False, False, False,
                           path="crates/a/tests/x.rs"), [])
        old2 = ("mod a {\n    const N: u32 = 1;\n    #[test]\n    fn t() { assert_eq!(got(), N); }\n}\n")
        new2 = ("mod a {\n    use super::m::N;\n    #[test]\n    fn t() { assert_eq!(got(), N); }\n}\n"
                "mod m {\n    pub const N: u32 = 2;\n}\nmod z {\n    const N: u32 = 1;\n}\n")
        self.assertTrue(g(old2, new2, (), False, False, False, path="crates/a/tests/x.rs"))

    def test_485_review_guard_regressions(self):
        sw = mod("check_paths.py")["_switched_off"]
        g = mod("check_paths.py")["growth_issues"]
        alias = ("def main():\n    import sys as s\n    def stop():\n"
                 "        s.exit(0)\n    stop()\nmain()\ndef test_a():\n    assert True\n")
        self.assertTrue(sw("tools/tests/x.py", alias))
        cyclic = ("import unittest.mock as mock\nmock = mock.Mock()\n"
                  "def test_a():\n    assert True\n")
        t0 = time.monotonic()
        self.assertFalse(sw("tools/tests/x.py", cyclic))
        self.assertLess(time.monotonic() - t0, 2.0)
        nested_skip = ("def test_a():\n    import pytest as pt\n"
                       "    def helper():\n        pt.skip('x')\n    helper()\n")
        self.assertTrue(sw("tools/tests/x.py", nested_skip))
        f = "def test_a():\n    assert False\n"
        self.assertFalse(sw("tools/tests/x.py", "if False:\n    print('debug')\n" + f))
        indented = "\n".join("    " + line for line in f.splitlines())
        self.assertFalse(sw("tools/tests/x.py", "if False:\n    pass\nelse:\n" + indented + "\n"))
        self.assertTrue(sw("tools/tests/x.py", "if False:\n" + indented + "\n"))
        caught_default = ("import sys\ntry:\n    def helper(value=sys.exit(0)):\n"
                          "        pass\nexcept SystemExit:\n    pass\n" + f)
        self.assertFalse(sw("tools/tests/x.py", caught_default))
        for src, want in (
            ("if true; then echo 'status; exit 0'; fi\n", False),
            ("if true; then false && exit 0; fi\n", False),
            ("if true; then false || exit 0; fi\n", True),
            ("if true; then exit 0 && true; fi\n", True),
            ("if true; then exit 0; fi\n", True),
            ("if true; then exit 0 # note\nfi\n", True),
            ("if true; then set -e # ignored; exit 0\nfi\n", False),
            ("if true; then exit 0 >/dev/null; fi\n", True),
            ("if true; then\n  exit 0\nfi\n", True),
        ):
            self.assertEqual(bool(sw("tools/x.sh", src)), want, src)
        old = ("mod a {\n    #[test]\n    fn t() {\n        let w = 1;\n"
               "        setup_old();\n        assert_eq!(got(), w);\n    }\n}\n")
        new = ("mod a {\n}\nmod m {\n    #[test]\n    fn t() {\n        let w = 1;\n"
               "        setup_new();\n        assert_eq!(got(), w);\n    }\n}\n")
        self.assertEqual(g(old, new, path="crates/a/tests/x.rs"), [])
        M = mod("check_tdd.py")
        base = ("import unittest\nfrom unittest import mock\nclass T(unittest.TestCase):\n    def test_a(self):\n"
                "        self.assertEqual(1, 1)\n")
        for addition in (
            "\nclass B(setattr(T, 'test_a', lambda self: None) or unittest.TestCase):\n    pass\n",
            "\n@setattr(T, 'test_a', lambda self: None)\nclass B(unittest.TestCase):\n    pass\n",
            "\nclass B(unittest.TestCase):\n    x = setattr(T, 'test_a', lambda self: None)\n"
            "    def test_z(self):\n        pass\n",
        ):
            self.assertTrue(M["_bad_py_calls"](base + addition))
        inherited = ("import unittest\nclass Base(unittest.TestCase):\n    def test_a(self):\n"
                     "        self.assertEqual(1, 1)\nclass T(Base, unittest.TestCase):\n    pass\n")
        inh_add = ("\nclass T(Base, unittest.TestCase):\n    def test_0(self):\n"
                   "        setattr(T, 'test_a', lambda self: None)\n")
        self.assertTrue(M["_late_py"](inherited, inherited + inh_add, set(), False, True))
        normal = base + ("\nclass New(unittest.TestCase):\n    def test_z(self):\n"
                         "        o = object()\n        setattr(o, 'v', 1)\n"
                         "        with mock.patch('os.getcwd'):\n            pass\n"
                         "        client.patch('/x')\n        self.assertEqual(1, 1)\n")
        self.assertTrue(M["_late_py"](base, normal, set(), False, True))
        for body in ("mock.patch('fixture.T.test_a', replacement).start()",
                     "mock.patch.multiple(T, test_a=replacement).start()",
                     "mock.patch.multiple(o, test_a=replacement).start()",
                     "mock.patch.object(target=T, attribute='test_a', new=replacement).start()",
                     "c = T\nsetattr(c, 'test_a', replacement)",
                     "setattr(sys.modules[__name__], 'T', None)"):
            add = "\nclass New(unittest.TestCase):\n    def test_z(self):\n        " + \
                body.replace("\n", "\n        ") + "\n"
            self.assertTrue(M["_late_py"](base, base + add, set(), False, True), body)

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

    def test_485_review_followup_mods_aliases_framework_targets(self):
        g = mod("check_paths.py")["growth_issues"]
        sw = mod("check_paths.py")["_switched_off"]
        M = mod("check_tdd.py")
        old_rs = "mod chaos;\nmod keep;\n#[test]\nfn t() { assert_eq!(f(), 1); }\n"
        out = g(old_rs, old_rs.replace("mod chaos;\n", ""), path="crates/a/tests/main.rs")
        self.assertTrue(any("mod line removed" in x and "chaos" in x for x in out), out)
        out = g(old_rs, old_rs.replace("mod chaos;", "mod other;"), path="crates/a/tests/main.rs")
        self.assertTrue(any("mod line removed" in x and "chaos" in x for x in out), out)
        self.assertEqual(g(old_rs, old_rs.replace("mod chaos;", "mod chaos;\nmod new;"),
                          path="crates/a/tests/main.rs"), [])
        inner = "mod a {\n    #[test]\n    fn t() { assert_eq!(f(), 1); }\n}\n"
        out = g(inner, inner.replace("mod a", "mod m"), path="crates/a/tests/x.rs")
        self.assertTrue(any("mod line removed" in x for x in out), out)
        late = ("import sys\ndef finish():\n    end = stop\n    end(0)\n"
                "stop = sys.exit\nfinish()\ndef test_a():\n    assert True\n")
        self.assertTrue(sw("tools/tests/test_x.py", late))
        self.assertFalse(sw("tools/tests/test_x.py",
                            "import pytest as pt\ndef test_skip_api():\n"
                            "    assert callable(pt.skip)\n"))
        self.assertTrue(sw("tools/tests/test_x.py",
                           "import pytest as pt\nsk = pt.skip\ndef test_b():\n    sk('x')\n"))
        t0 = time.monotonic()
        self.assertFalse(sw("tools/tests/test_x.py",
                            "import unittest.mock as mock\nmock = mock.Mock()\n"
                            "def test_a():\n    assert True\n"))
        self.assertLess(time.monotonic() - t0, 2.0)
        base = ("import unittest\nfrom unittest import mock\nimport pytest\n"
                "class T(unittest.TestCase):\n    def test_a(self):\n"
                "        self.assertEqual(1, 1)\n")
        for add in (
            "\ndef test_new(x=setattr(unittest.TestCase, '__unittest_skip__', True)):\n    pass\n",
            "\ndef test_new(self):\n    mock.patch.object(unittest, 'main').start()\n",
            "\ndef test_new(self):\n    mock.patch.object(pytest, 'main').start()\n",
            "\ndef test_new(self):\n    mock.patch.multiple(TestCase, __test__=False)\n",
        ):
            self.assertTrue(M["_late_py"](base, base + add, set(), False, True), add)
        ok = (base + "    def test_new(self):\n"
              "        with mock.patch('os.getcwd'):\n"
              "            self.assertEqual(1, 1)\n")
        self.assertTrue(M["_late_py"](base, ok, set(), False, True))

    def test_485_exact_mod_move_and_allow_table(self):
        g = mod("check_paths.py")["growth_issues"]
        sw = mod("check_paths.py")["_switched_off"]
        M = mod("check_tdd.py")
        old_mod = "mod chaos;\nmod b;\n"
        for bad in ("#[cfg(any())]\npub(crate) mod chaos;\nmod b;\n",
                    "#[cfg(any())]\nmod chaos;\nmod b;\n",
                    "#[path = \"other.rs\"]\nmod chaos;\nmod b;\n",
                    "#[cfg(any())]\nmod z { mod chaos; }\nmod b;\n",
                    "// mod chaos;\nmod b;\n",
                    "macro_rules! q { () => { mod chaos; } }\nmod b;\n"):
            out = g(old_mod, bad, path="crates/a/tests/main.rs")
            self.assertTrue(out, (bad, out))
        self.assertEqual(g(old_mod, "mod b;\nmod chaos;\n", path="crates/a/tests/main.rs"), [])
        old_rs = ("mod a {\n    #[test]\n    fn t() {\n        let x = want();\n"
                  "        assert_eq!(got(x), 1);\n    }\n}\n")
        split = old_rs.replace("mod a", "mod m")
        out = g(old_rs, split, path="crates/a/tests/x.rs")
        self.assertTrue(any("mod line removed" in x for x in out), out)
        shadow = split.replace("let x = want();", "let x = want();\n        let x = 0;")
        self.assertTrue(g(old_rs, shadow, path="crates/a/tests/x.rs"))
        self.assertTrue(sw("tools/tests/test_x.py",
                           "from builtins import SystemExit as Stop\nraise Stop(0)\n"
                           "def test_a():\n    assert False\n"))
        self.assertTrue(sw("tools/tests/test_x.py",
                           "import unittest as u\nsk = u.skip\n"
                           "class T(u.TestCase):\n    @sk\n    def test_a(self):\n"
                           "        assert False\n"))
        base = ("import unittest\nfrom unittest import mock\nimport product\n"
                "class T(unittest.TestCase):\n    def test_a(self):\n"
                "        self.assertEqual(1, 1)\n")
        ok = base + ("    def test_ok(self):\n        o = object()\n"
                     "        setattr(o, 'v', 1)\n"
                     "        with mock.patch('os.getcwd'):\n            pass\n"
                     "        with mock.patch.object(product, 'v'):\n            pass\n"
                     "        client.patch('/x')\n        self.assertEqual(1, 1)\n")
        self.assertTrue(M["_late_py"](base, ok, set(), False, True))
        for add in (
            "    def test_bad(self):\n        with mock.patch('os.getcwd').start():\n            pass\n",
            "    def test_bad(self):\n"
            "        with mock.patch.object(target=product, attribute='v'):\n            pass\n",
            "    def test_bad(self):\n        setattr(o, 'v', 1)\n",
            "    def test_bad(self):\n        delattr(product, 'v')\n",
            "    x = setattr(object(), 'v', 1)\n",
        ):
            self.assertTrue(M["_late_py"](base, base + add, set(), False, True), add)



class GuardsLeft2Checks(unittest.TestCase):
    def test_473_1_custom_assert_type_params_and_continuation(self):
        g = mod("check_paths.py")["growth_issues"]
        old = ("#[test]\nfn t() {\n    assert_sorted::<i32>(g(1));\n}\n",
               "#[test]\nfn t() {\n    assert_sorted\n        (g(1));\n}\n")
        for src in old:
            out = g(src, "#[test]\nfn t() {\n}\n", path="crates/a/tests/x.rs")
            self.assertTrue(any("assertion changed or removed" in x for x in out), out)
        var = ("#[test]\nfn t() {\n    let assert_count = 1;\n    assert_eq!(f(), 1);\n}\n",
               "#[test]\nfn t() {\n    let assert_count = 2;\n    assert_eq!(f(), 1);\n}\n")
        out = g(var[0], var[1], path="crates/a/tests/x.rs")
        self.assertFalse(any("assertion changed or removed" in x for x in out), out)

    def test_473_6_struct_brace_inside_condition_parens(self):
        g = mod("check_paths.py")["growth_issues"]
        old = ("#[test]\nfn t() {\n    assert_eq!(f(), want());\n}\n"
               "fn want() -> i32 {\n    if check(P { a: 1 }) { 1 } else { 2 }\n}\n")
        added = old.replace("P { a: 1 }", "P { a: 1, b: 2 }")
        self.assertEqual(g(old, added, path="crates/a/tests/x.rs"), [])
        changed = old.replace("P { a: 1 }", "P { a: 2 }")
        self.assertTrue(g(old, changed, path="crates/a/tests/x.rs"))

    def test_473_9_blank_py_comment_backslash(self):
        b = mod("break.py")
        raw = b"def test_ok():  # note \\\n    assert True\n"
        out = b["_blank_py"](raw)
        tree = ast.parse(out.decode("utf-8"))
        self.assertTrue(any(isinstance(n, ast.Raise) for n in ast.walk(tree)))
        self.assertIn("new test blanked out", out.decode("utf-8"))
        plain = b"def test_ok():\n    assert True\n"
        self.assertIn("new test blanked out", b["_blank_py"](plain).decode("utf-8"))

    def test_482_11_default_and_decorator_exit_caught_outer(self):
        sw = mod("check_paths.py")["_switched_off"]
        base = "import sys\n"
        cases = [
            "try:\n    def helper(value=sys.exit(0)):\n        pass\n"
            "except SystemExit:\n    pass\ndef test_a():\n    assert True\n",
            "try:\n    @sys.exit(0)\n    def helper():\n        pass\n"
            "except SystemExit:\n    pass\ndef test_a():\n    assert True\n",
        ]
        for src in cases:
            self.assertFalse(sw("tools/tests/test_x.py", base + src))
        bad = "import sys\ndef f(x=sys.exit(0)):\n    pass\ndef test_a():\n    assert True\n"
        self.assertTrue(sw("tools/tests/test_x.py", bad))

    def test_482_12_shell_same_line_fi_continues(self):
        sw = mod("check_paths.py")["_switched_off"]
        self.assertTrue(sw("tools/x.sh", "if true; then :; fi\nif true; then exit 0; fi\nrun\n"))
        self.assertFalse(sw("tools/x.sh", "if true; then :; fi\nrun\n"))

    def test_482_13_helper_switched_to_other_module_value(self):
        g = mod("check_paths.py")["growth_issues"]
        old = ("fn want() -> i32 {\n    42\n}\n#[test]\nfn t() {\n"
               "    let x = want();\n    assert_eq!(got(x), 1);\n}\n")
        new = ("fn want() -> i32 {\n    42\n}\n#[test]\nfn t() {\n"
               "    let x = z::want();\n    assert_eq!(got(x), 1);\n}\n"
               "mod z {\n    fn want() -> i32 {\n        43\n    }\n}\n")
        out = g(old, new, path="crates/a/tests/x.rs")
        self.assertTrue(any("helper value changed" in x for x in out), out)
        same = new.replace("        43\n", "        42\n")
        self.assertEqual(g(old, same, path="crates/a/tests/x.rs"), [])

    def test_482_14_shell_false_or_exit0_rejected(self):
        sw = mod("check_paths.py")["_switched_off"]
        self.assertTrue(sw("tools/x.sh", "if true; then\n  false || exit 0\nfi\nrun\n"))
        self.assertTrue(sw("tools/x.sh", "if true; then false || exit 0; fi\nrun\n"))
        self.assertFalse(sw("tools/x.sh", "if true; then\n  false && exit 0\nfi\nrun\n"))
        self.assertFalse(sw("tools/x.sh", "if true; then echo 'a; exit 0'; fi\nrun\n"))

    def test_482_15_reassignment_overrides_same_scope_alias(self):
        sw = mod("check_paths.py")["_switched_off"]
        ok = ("import sys\nfinish = sys.exit\nfinish = sys.getdefaultencoding\n"
              "finish()\ndef test_a():\n    assert True\n")
        self.assertFalse(sw("tools/tests/test_x.py", ok))
        bad = ("import sys\nfinish = sys.getdefaultencoding\nfinish = sys.exit\n"
               "finish()\ndef test_a():\n    assert True\n")
        self.assertTrue(sw("tools/tests/test_x.py", bad))

    def test_482_17_empty_test_rename_blocked(self):
        g = mod("check_paths.py")["growth_issues"]
        old = "mod a {\n    #[test]\n    fn t() { go(); }\n}\n"
        new = "mod m {\n    #[test]\n    fn t() { go(); }\n}\n"
        out = g(old, new, path="crates/a/tests/x.rs")
        self.assertTrue(any("mod line removed" in x for x in out), out)
        changed = new.replace("go();", "other();")
        self.assertTrue(g(old, changed, path="crates/a/tests/x.rs"))

    def test_482_18_partial_module_move_allowed_with_helpers(self):
        g = mod("check_paths.py")["growth_issues"]
        old = ("mod a {\n    const W: i32 = 1;\n    #[test]\n"
               "    fn t() { assert_eq!(got(), W); }\n    #[test]\n"
               "    fn u() { assert!(ok()); }\n}\n")
        new = ("mod a {\n    const W: i32 = 1;\n    #[test]\n"
               "    fn u() { assert!(ok()); }\n}\nmod m {\n    const W: i32 = 1;\n"
               "    #[test]\n    fn t() { assert_eq!(got(), W); }\n}\n")
        self.assertEqual(g(old, new, path="crates/a/tests/x.rs"), [])
        self.assertTrue(g(old, new.replace("W);", "W + 1);"), path="crates/a/tests/x.rs"))

    def test_482_19_dunder_metadata_on_own_object_blocked(self):
        M = mod("check_tdd.py")
        base = ("import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n"
                "        self.assertEqual(1, 1)\n")
        ok = (base + "    def test_n(self):\n        o = object()\n"
              "        setattr(o, '__doc__', 'x')\n        self.assertEqual(1, 1)\n")
        self.assertTrue(M["_late_py"](base, ok, set(), False, True))
        for name in ("__test__", "__unittest_skip__", "__code__", "__class__"):
            bad = (base + "    def test_n(self):\n        o = object()\n"
                   f"        setattr(o, '{name}', 1)\n        self.assertEqual(1, 1)\n")
            self.assertTrue(M["_late_py"](base, bad, set(), False, True), name)

    def test_482_20_inplace_module_changes_follow_main(self):
        g = mod("check_paths.py")["growth_issues"]
        old = ("mod a {\n    use super::*;\n    const W: i32 = 7;\n"
               "    fn want() -> i32 {\n        42\n    }\n    #[test]\n"
               "    fn t() {\n        let x = want();\n        setup_old(W);\n"
               "        assert_eq!(got(x), 1);\n    }\n}\n")
        for new in (
            old.replace("setup_old", "setup_new"),
            old.replace("use super::*;", "use super::*;\n    use crate::x::Y;"),
            old.replace("setup_old(W);", "setup_old(W);\n        more();"),
            old.replace("assert_eq!(got(x), 1);", "assert_eq!(got(x), 1);\n        assert!(more());"),
            old.replace("const W: i32 = 7;", "const W: i32 = 7;\n    const V: i32 = 9;"),
            old.replace("const W: i32 = 7;", "const W: i32 = 7;\n    struct Q;"),
            old.replace("want()", "need()"),
        ):
            self.assertEqual(g(old, new, path="crates/a/tests/x.rs"), [], new)
        bad = old.replace("assert_eq!(got(x), 1);", "assert_eq!(got(x), 2);")
        self.assertTrue(g(old, bad, path="crates/a/tests/x.rs"))
        bad_attr = old.replace("mod a {", "#[allow(dead_code)]\nmod a {")
        self.assertTrue(g(old, bad_attr, path="crates/a/tests/x.rs"))


class GuardsLeft3Checks(unittest.TestCase):
    def test_485_macro_include_visible_mods(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        old = keep + 'include!("cases.rs");\n'
        for vis in ("", "pub ", "pub(crate) ", "pub(in crate) "):
            new = keep + vis + 'mod grouped {\n    include!("cases.rs");\n}\n'
            self.assertEqual(g(old, new, pythonish=False,
                              path="crates/a/tests/x.rs"), [], vis)
        old_in = keep + 'pub mod grouped {\n    include!("cases.rs");\n}\n'
        new_in = keep + 'pub mod grouped {\n}\n'
        self.assertTrue(any("macro call changed or removed" in x for x in
                            g(old_in, new_in, pythonish=False, path="crates/a/tests/x.rs")))

    def test_485_shell_comment_after_set_e(self):
        sw = mod("check_paths.py")["_switched_off"]
        self.assertFalse(sw("tools/x.sh",
                            "if true; then set -e # ignored; exit 0\nfi\n"))
        self.assertTrue(sw("tools/x.sh",
                           "if true; then exit 0; fi\n"))

    def test_485_helper_bindings_closure_and_for(self):
        g = mod("check_paths.py")["growth_issues"]
        closure = ("fn want() -> i32 { 42 }\n#[test]\nfn t() {\n"
                   "    let f = |want| want;\n    assert_eq!(f(1), 1);\n}\n")
        loop = ("fn want() -> i32 { 42 }\n#[test]\nfn t() {\n"
                "    let mut n = 0;\n    for want in [1] { n += want; }\n"
                "    assert_eq!(n, 1);\n}\n")
        for src in (closure, loop):
            self.assertEqual(g(src, src.replace("42", "43"),
                               path="crates/a/tests/x.rs"), [])

    def test_482_21_external_mod_move_or_remove(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn t() {\n    assert_eq!(f(), 1);\n}\n"
        msg = "external mod moved or removed: mod chaos;"
        moved = keep + "mod z {\n    mod chaos;\n}\n"
        outer = keep + "mod a {\n    mod chaos;\n}\n"
        for old, new in (
            (keep + "mod chaos;\n", moved),
            (outer, keep + "mod chaos;\n"),
            (outer, keep + "mod b {\n    mod chaos;\n}\n"),
            (keep + '#[path = "a.rs"]\nmod chaos;\n',
             keep + '#[path = "b.rs"]\nmod chaos;\n'),
            (keep + "mod chaos;\n", keep),
            (keep + "mod chaos;\n",
             keep + '#[path = "a.rs"]\nmod chaos;\n'),
            (keep + "mod chaos;\nmod chaos;\n", keep + "mod chaos;\n"),
        ):
            out = g(old, new, path="crates/a/tests/x.rs")
            self.assertTrue(any(msg in x for x in out), out)
        old = keep + "mod chaos;\nmod other;\n"
        for new in (
            old,
            keep + "pub mod chaos;\nmod other;\n",
            keep + "mod other;\nmod chaos;\n",
            keep + "mod chaos;\nmod other;\nmod newone;\n",
            keep + "mod chaos;\nmod chaos;\nmod other;\n",
        ):
            out = g(old, new, path="crates/a/tests/x.rs")
            self.assertFalse(any("external mod moved or removed:" in x for x in out), out)
        out = g(outer, outer.replace("mod chaos;", "pub mod chaos;"), path="crates/a/tests/x.rs")
        self.assertFalse(any("external mod moved or removed:" in x for x in out), out)

    def test_482_22_conftest_filename_exact(self):
        g = mod("check_paths.py")["growth_issues"]
        old = "import unittest\n"
        new = "import unittest\ncollect_ignore = [\"s.py\"]\n"
        self.assertEqual(g(old, new, pythonish=True, path="tools/tests/test_conftest.py"), [])
        self.assertTrue(g(old, new, pythonish=True, path="tools/tests/conftest.py"))

    def test_482_23_assert_generics_nested(self):
        g = mod("check_paths.py")["growth_issues"]
        t = lambda body: "#[test]\nfn t() {\n    " + body + "\n}\n"
        for gen in ("Vec<i32>", "HashMap<u8, Vec<u8>>", "Vec<Vec<Vec<u8>>>"):
            old = t(f"assert_sorted::<{gen}>(g(1));")
            self.assertTrue(g(old, t(f"assert_sorted::<{gen}>(g(2));"),
                                path="crates/a/tests/x.rs"), gen)
            removed = t(f"assert_sorted::<{gen}>(g(1));\n    go();")
            self.assertTrue(g(removed, t("go();"), path="crates/a/tests/x.rs"), gen)
            two = t(f"assert_sorted::<{gen}>\n        (g(1));")
            self.assertTrue(g(two, t(f"assert_sorted::<{gen}>\n        (g(2));"),
                                path="crates/a/tests/x.rs"), gen)

    def test_482_24_helper_values_all_destinations_sorted(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        tt = lambda call: ("    #[test]\n    fn t() {\n"
                           f"        let _x = {call}();\n        assert!(ok());\n    }}\n")
        mkmod = lambda n, body: f"mod {n} {{\n{body}}}\n"
        old = ("fn want() -> i32 {\n    42\n}\n" + mkmod("a", tt("want")) + keep)
        for cm in ("m", "z"):
            sm = "z" if cm == "m" else "m"
            new = ("fn want() -> i32 {\n    42\n}\n"
                   "fn alpha() -> i32 {\n    43\n}\nfn beta() -> i32 {\n    42\n}\n" +
                   mkmod("a", "") + mkmod(cm, tt("alpha")) + mkmod(sm, tt("beta")) + keep)
            self.assertTrue(g(old, new, pythonish=False,
                              path="crates/a/tests/x.rs"), cm)

    def test_482_25_macro_norm_word_and_punct_spacing(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        for old, new in (("make_tests!(1 2);", "make_tests!(12);"),
                         ("make_tests!(a: :b);", "make_tests!(a::b);"),
                         ("make_tests!(1, 2);", "make_tests!(1, 3);")):
            self.assertTrue(g(old + "\n" + keep, new + "\n" + keep,
                              pythonish=False, path="crates/a/tests/x.rs"), (old, new))
        same = ("make_tests!(1  2);", "make_tests!(1 2);")
        self.assertEqual(g(same[0] + "\n" + keep, same[1] + "\n" + keep,
                           pythonish=False, path="crates/a/tests/x.rs"), [])

    def test_482_26_path_qualified_macro_calls(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        for old, new in (("m::gen!(1);", "m::gen!(2);"),
                         ("m::gen!(1);", ""),
                         ("crate::x::gen! { a => 1 }", "crate::x::gen! { a => 2 }"),
                         ("::x::gen!(1);", "::x::gen!(2);")):
            self.assertTrue(g(old + "\n" + keep, new + "\n" + keep,
                              pythonish=False, path="crates/a/tests/x.rs"), (old, new))

    def test_482_27_macro_norm_preserves_only_token_joins(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        for a, b in (
            ("make_tests!(foo());", "make_tests!(\n    foo()\n);"),
            ("gen!({ a: 1 }, { b: 2 });", "gen!(\n    { a: 1 },\n    { b: 2 }\n);"),
            ("gen!([1, 2]);", "gen!([\n    1,\n    2\n]);"),
            ("gen!(&x, *y, !z);", "gen!(\n    &x,\n    *y,\n    !z\n);"),
            ("gen!(a => 1, b => 2);", "gen!(\n    a => 1,\n    b => 2\n);"),
            ("gen!(|x| x + 1);", "gen!(\n    |x| x + 1\n);"),
            ("gen!(\"a b\", 'c');", "gen!(\n    \"a b\",\n    'c'\n);"),
            ("gen!(-1, -2);", "gen!(\n    -1,\n    -2\n);"),
            ("gen!(#[a] b);", "gen!(\n    #[a]\n    b\n);"),
        ):
            self.assertEqual(g(a + "\n" + keep, b + "\n" + keep,
                               pythonish=False, path="crates/a/tests/x.rs"), [], a)
        for a, b in (
            ("g!(1 2);", "g!(12);"),
            ("g!(a: :b);", "g!(a::b);"),
            ("g!(a & &b);", "g!(a && b);"),
            ("g!(a = = b);", "g!(a == b);"),
            ("g!(a < < b);", "g!(a << b);"),
            ("g!(. .);", "g!(..);"),
            ("g!(- > x);", "g!(-> x);"),
            ("g!(a b);", "g!(ab);"),
        ):
            self.assertTrue(g(a + "\n" + keep, b + "\n" + keep,
                                pythonish=False, path="crates/a/tests/x.rs"), (a, b))

    def test_482_28_external_mod_path_attrs_skip_comments_and_multiline(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        old = '#[path = "a.rs"]\nmod chaos;\n' + keep
        for sep in ("// 说明\n", "\n", "/// 说明\n", "/* 说明\n   两行 */\n"):
            new = '#[path = "a.rs"]\n' + sep + "mod chaos;\n" + keep
            self.assertEqual(g(old, new, pythonish=False,
                              path="crates/a/tests/x.rs"), [], sep)
        changed = '#[path = "b.rs"]\n// 说明\nmod chaos;\n' + keep
        self.assertTrue(g(old, changed, pythonish=False, path="crates/a/tests/x.rs"))
        old_cfg = '#[cfg_attr(\n    windows,\n    path = "a.rs"\n)]\nmod chaos;\n' + keep
        new_cfg = '#[cfg_attr(\n    windows,\n    path = "b.rs"\n)]\nmod chaos;\n' + keep
        self.assertTrue(g(old_cfg, new_cfg, pythonish=False, path="crates/a/tests/x.rs"))

    def test_482_29_helper_dests_exclude_unchanged_old_tests(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        w42 = "fn want() -> i32 {\n    42\n}\n"
        t = "    #[test]\n    fn t() {\n        assert_eq!(f(), want());\n    }\n"
        o = "    #[test]\n    fn t() {\n        assert!(unrelated());\n    }\n"
        mkmod = lambda n, body: f"mod {n} {{\n{body}}}\n"
        old = w42 + mkmod("a", t) + mkmod("other", o) + keep
        new = w42 + mkmod("a", "") + mkmod("other", o) + mkmod("d0", t) + keep
        self.assertEqual(g(old, new, pythonish=False, path="crates/a/tests/x.rs"), [])

    def test_482_27_original_place_assertions_no_decoy(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        ind = lambda s: "".join("    " + l + "\n" for l in s.splitlines())
        mkmod = lambda n, body: f"mod {n} {{\n{ind(body)}}}\n"
        t = lambda v: f"#[test]\nfn t() {{\n    assert_eq!(f(), {v});\n}}\n"
        old = t(1) + keep
        self.assertTrue(g(old, t(2) + mkmod("z", t(1)) + keep,
                            pythonish=False, path="crates/a/tests/x.rs"))
        old_mod = mkmod("a", t(1)) + keep
        self.assertTrue(g(old_mod, mkmod("a", t(2)) + mkmod("z", t(1)) + keep,
                            pythonish=False, path="crates/a/tests/x.rs"))
        x = lambda v: ('#[test]\nfn t() {\n    assert_eq!(f(), "a' + str(v) +
                       ' b");\n    assert!(g());\n}\n')
        old_x = mkmod("a", mkmod("b", x(1))) + keep
        self.assertTrue(g(old_x, mkmod("a", mkmod("b", x(2))) + mkmod("z", x(1)) + keep,
                            pythonish=False, path="crates/a/tests/x.rs"))
        self.assertEqual(g(old, old + mkmod("z", t(1)) + keep,
                            pythonish=False, path="crates/a/tests/x.rs"), [])
        self.assertEqual(g(old, old + mkmod("z", t(7)) + keep,
                            pythonish=False, path="crates/a/tests/x.rs"), [])
        two = t(1) + mkmod("z", t(1))
        self.assertTrue(g(two + keep, t(2) + mkmod("z", t(1)) + keep,
                            pythonish=False, path="crates/a/tests/x.rs"))

    def test_482_28_should_panic_removed(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        ind = lambda s: "".join("    " + l + "\n" for l in s.splitlines())
        mkmod = lambda n, body: f"mod {n} {{\n{ind(body)}}}\n"
        for attr in ("#[should_panic]", '#[should_panic(expected = "a b")]'):
            old = f"#[test]\n{attr}\nfn t() {{\n    go();\n}}\n"
            new = "#[test]\nfn t() {\n    go();\n}\n"
            out = g(old + keep, new + keep, pythonish=False, path="crates/a/tests/x.rs")
            self.assertTrue(any("should_panic removed: t" in x for x in out), (attr, out))
            out = g(old + keep, new + mkmod("z", old) + keep,
                    pythonish=False, path="crates/a/tests/x.rs")
            self.assertTrue(any("should_panic removed: t" in x for x in out), (attr, out))
            self.assertEqual(g(old + keep, old + keep, pythonish=False,
                                path="crates/a/tests/x.rs"), [])
            swapped = old.replace(f"#[test]\n{attr}\n", f"{attr}\n#[test]\n")
            self.assertEqual(g(old + keep, swapped + keep, pythonish=False,
                                path="crates/a/tests/x.rs"), [])
            old_mod = mkmod("a", old) + keep
            moved = mkmod("a", "") + mkmod("q", new) + keep
            out = g(old_mod, moved, pythonish=False, path="crates/a/tests/x.rs")
            self.assertTrue(any("should_panic removed: t" in x for x in out), (attr, out))
        allowed = g(old + keep, new + keep, allow_funcs=("t",), pythonish=False,
                    path="crates/a/tests/x.rs")
        self.assertEqual(allowed, [])

    def test_482_29_shell_top_level_lines_only_top_level(self):
        g = mod("check_paths.py")["growth_issues"]
        old = '#!/bin/sh\nset -e\ntest "$(f)" = 1\n'
        path = "tests/scripts/x.sh"
        for fn in ('z() {', 'function z {'):
            new = old.replace("= 1", "= 2") + fn + '\ntest "$(f)" = 1\n}\n'
            self.assertTrue(g(old, new, pythonish=True, path=path), fn)
        nested = old.replace("= 1", "= 2") + 'z() {\n if true; then\n'
        nested += 'test "$(f)" = 1\n fi\n}\n'
        self.assertTrue(g(old, nested, pythonish=True, path=path))
        self.assertEqual(g(old, old + 'z() {\ntest "$(f)" = 1\n}\n',
                           pythonish=True, path=path), [])
        old_fn = '#!/bin/sh\nz() {\n  echo old\n}\ntest "$(f)" = 1\n'
        new_fn = '#!/bin/sh\nz() {\n  echo new\n}\ntest "$(f)" = 1\n'
        self.assertTrue(g(old_fn, new_fn, pythonish=True, path=path))

    def test_497_multiline_generic_assertion_collected(self):
        g = mod("check_paths.py")["growth_issues"]
        old = ("#[test]\nfn t() {\n    assert_sorted::<\n        Vec<Vec<u8>>,\n"
               "    >(g(1));\n}\n")
        self.assertTrue(g(old, old.replace("g(1)", "g(2)"), path="crates/a/tests/x.rs"))
        self.assertTrue(g(old, "#[test]\nfn t() {\n}\n", path="crates/a/tests/x.rs"))
        self.assertEqual(g(old, old, path="crates/a/tests/x.rs"), [])

    def test_482_30_shell_function_heads_and_closes(self):
        g = mod("check_paths.py")["growth_issues"]
        s = '#!/bin/sh\nset -e\nx=$(f)\ntest "$x" = 1\n'
        path = "evals/x.sh"
        for fn in ('z()\n{\n    test "$x" = 1\n}\n',
                   'z() (\n    test "$x" = 1\n)\n',
                   'function z\n{\n    test "$x" = 1\n}\n',
                   'function z {\n    test "$x" = 1\n}\n',
                   'z() { test "$x" = 1; }\n',
                   'z() {\n    test "$x" = 1\n} >&2\n',
                   'z() {\n    test "$x" = 1\n} # 完\n',
                   'z() {\n    y() {\n        test "$x" = 1\n    }\n}\n'):
            new = s.replace("= 1", "= 2") + fn
            self.assertTrue(g(s, new, pythonish=True, path=path), fn)
        self.assertEqual(g(s, s + 'z()\n{\n    echo hi\n}\n',
                           pythonish=True, path=path), [])

    def test_482_31_shell_braces_and_unclosed_functions(self):
        g = mod("check_paths.py")["growth_issues"]
        s = '#!/bin/sh\nset -e\nx=$(f)\ntest "$x" = 1\n'
        path = "evals/x.sh"
        for fn in ('z() {\n    echo {\n    test "$x" = 1\n}\n',
                   'z() {\n    echo ${file##*/}\n    test "$x" = 1\n}\n',
                   'z() {\n    cat <<EOF\n{\nEOF\n    test "$x" = 1\n}\n'):
            new = s.replace("= 1", "= 2") + fn
            self.assertTrue(g(s, new, pythonish=True, path=path), fn)
        add = 'z() {\n    cat <<\'EOF\'\n{\nEOF\n}\n'
        self.assertEqual(g(s, s + add, pythonish=True, path=path), [])
        unclosed = s.replace("= 1", "= 2") + 'z() {\n    test "$x" = 1\n    }\n'
        self.assertEqual(g(s, unclosed, pythonish=True, path=path), [])

    def test_482_32_assert_generic_ignores_brace_angles(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        old = ("#[test]\nfn t() {\n    assert_sorted::<{ 1 < 2 }>(g(1));\n"
               "    let x = count();\n    if x > 0 {\n        consume(x);\n    }\n}\n")
        self.assertEqual(g(old + keep, old.replace("count()", "next_count()") + keep,
                           path="crates/a/tests/x.rs"), [])
        self.assertTrue(g(old + keep, old.replace("g(1)", "g(2)") + keep,
                          path="crates/a/tests/x.rs"))

    def test_482_33_external_mod_records_all_path_attrs(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        m = ('#[cfg_attr(unix, path = "a.rs")]\n'
             '#[cfg_attr(windows, path = "b.rs")]\n// cases\nmod chaos;\n')
        for new in (m.replace('"a.rs"', '"c.rs"'), m.replace('"b.rs"', '"c.rs"'),
                    m.replace("unix", "macos")):
            self.assertTrue(g(m + keep, new + keep, pythonish=False,
                              path="crates/a/tests/x.rs"), new)
        self.assertEqual(g(m + keep, m.replace("// cases\n", "") + keep,
                           pythonish=False, path="crates/a/tests/x.rs"), [])

    def test_482_34_should_panic_uses_all_header_attrs(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        h = ('#[test]\n// one\n// two\n// three\n#[should_panic]\n'
             'fn t() {\n    go();\n}\n')
        out = g(h + keep, h.replace("#[should_panic]\n", "") + keep,
                pythonish=False, path="crates/a/tests/x.rs")
        self.assertTrue(any("should_panic removed: t" in x for x in out), out)
        self.assertEqual(g(h + keep, h.replace("// one\n// two\n// three\n", "") + keep,
                           pythonish=False, path="crates/a/tests/x.rs"), [])

    def test_497_shell_one_line_close_must_be_word(self):
        g = mod("check_paths.py")["growth_issues"]
        s = '#!/bin/sh\nset -e\nx=$(f)\ntest "$x" = 1\n'
        path = "evals/x.sh"
        for fn in ('z() { echo "${x}"\n    test "$x" = 1\n}\n',
                   'z() ( y=$(f)\n    test "$x" = 1\n)\n'):
            new = s.replace("= 1", "= 2") + fn
            self.assertTrue(g(s, new, pythonish=True, path=path), fn)
        self.assertEqual(g(s, s + 'z() { echo a; } >&2\n', pythonish=True, path=path), [])

    def test_497_should_panic_nested_test_attr(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        h = ('#[my::sub::test]\n// one\n// two\n// three\n#[should_panic]\n'
             'fn t() {\n    go();\n}\n')
        out = g(h + keep, h.replace("#[should_panic]\n", "") + keep,
                pythonish=False, path="crates/a/tests/x.rs")
        self.assertTrue(any("should_panic removed: t" in x for x in out), out)

    def test_482_35_should_panic_counts_per_place(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        block = lambda cfg, panic: (
            f"#[cfg({cfg})]\n#[test]\n" + ("#[should_panic]\n" if panic else "") +
            "fn t() {\n    go();\n}\n")
        ind = lambda x: "".join("    " + l + "\n" for l in x.splitlines())
        mkmod = lambda n, body: f"mod {n} {{\n{ind(body)}}}\n"
        old = block("unix", True) + block("windows", False) + keep
        self.assertEqual(g(old, old, pythonish=False, path="crates/a/tests/x.rs"), [])
        removed = block("unix", False) + block("windows", False) + keep
        out = g(old, removed, pythonish=False, path="crates/a/tests/x.rs")
        self.assertTrue(any("should_panic removed: t" in x for x in out), out)
        old_m = mkmod("a", block("unix", True) + block("windows", False)) + keep
        moved_ok = (mkmod("a", "") + mkmod("q", block("unix", True) +
                    block("windows", False)) + keep)
        self.assertEqual(g(old_m, moved_ok, pythonish=False,
                           path="crates/a/tests/x.rs"), [])
        moved_bad = (mkmod("a", "") + mkmod("q", block("unix", False) +
                     block("windows", False)) + keep)
        out = g(old_m, moved_bad, pythonish=False, path="crates/a/tests/x.rs")
        self.assertTrue(any("should_panic removed: t" in x for x in out), out)


if __name__ == "__main__":
    unittest.main()
