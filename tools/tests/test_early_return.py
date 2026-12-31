"""#524 第 9 条：含断言的老帮手前面塞 return / if true return 要拦。"""
import pathlib
import runpy
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
G = runpy.run_path(str(ROOT / "tools/check_paths.py"))["growth_issues"]
RS = "crates/a/tests/x.rs"
PY = "tools/tests/test_x.py"


class EarlyReturnChecks(unittest.TestCase):
    def test_rust_early_return_in_assert_helper_blocks(self):
        r = ('fn check(x: i32) {\n    assert_eq!(x, 1);\n}\n'
             '#[test]\nfn t() {\n    check(1);\n}\n')
        for line in ("    return;\n", "    if true { return; }\n"):
            new = r.replace("    assert", line + "    assert", 1)
            out = G(r, new, path=RS)
            self.assertTrue(any("disabled branch added" in x for x in out), out)
        new = r.replace("    assert_eq!(x, 1);\n", "    assert_eq!(x, 1);\n    return;\n")
        self.assertEqual(G(r, new, path=RS), [])

    def test_rust_assert_free_helper_return_allowed(self):
        r = ('fn helper(x: i32) {\n    call(x);\n}\n'
             '#[test]\nfn t() {\n    helper(1);\n}\n')
        new = r.replace("    call(x);\n", "    return;\n    call(x);\n")
        self.assertEqual(G(r, new, path=RS), [])

    def test_python_early_return_in_assert_helper_blocks(self):
        p = ("import unittest\nclass T(unittest.TestCase):\n"
             "    def _chk(self, x):\n        self.assertEqual(x, 1)\n"
             "    def test_a(self):\n        self._chk(1)\n")
        new = p.replace("        self.assertEqual(x, 1)\n",
                        "        return\n        self.assertEqual(x, 1)\n")
        out = G(p, new, pythonish=True, path=PY)
        self.assertTrue(any("disabled line added" in x for x in out), out)
        after = p.replace("        self.assertEqual(x, 1)\n",
                          "        self.assertEqual(x, 1)\n        return\n")
        self.assertEqual(G(p, after, pythonish=True, path=PY), [])

    def test_python_assert_free_helper_return_allowed(self):
        p = ("import unittest\nclass T(unittest.TestCase):\n"
             "    def helper(self, x):\n        call(x)\n"
             "    def test_a(self):\n        self.assertEqual(1, 1)\n")
        new = p.replace("        call(x)\n", "        return\n        call(x)\n")
        self.assertEqual(G(p, new, pythonish=True, path=PY), [])


    def test_external_attr_feature_change_blocks(self):
        old = '#[cfg_attr(feature = "a", path = "a.rs")]\n// cases\nmod cases;\n'
        out = G(old, old.replace('feature = "a"', 'feature = "b"'), path="crates/a/tests/os_x.rs")
        self.assertTrue(any("external mod moved or removed" in x for x in out), out)

    def test_external_attr_target_os_change_blocks(self):
        old = '#[cfg_attr(target_os = "linux", path = "a.rs")]\n// cases\nmod cases;\n'
        out = G(old, old.replace('target_os = "linux"', 'target_os = "macos"'),
                path="crates/a/tests/os_x.rs")
        self.assertTrue(any("external mod moved or removed" in x for x in out), out)

    def test_external_attr_panic_change_blocks(self):
        old = '#[cfg_attr(panic = "abort", path = "a.rs")]\n// cases\nmod cases;\n'
        out = G(old, old.replace('"abort"', '"unwind"'), path="crates/a/tests/os_x.rs")
        self.assertTrue(any("external mod moved or removed" in x for x in out), out)




    def test_rust_same_named_helper_in_other_module_not_scoped(self):
        r = ('mod a {\nfn check(x: i32) {\n    println!("{x}");\n}\n}\n'
             'mod b {\nfn check(x: i32) {\n    assert_eq!(x, 1);\n}\n}\n')
        new = r.replace("    println!", "    if x == 0 { return; }\n    println!")
        self.assertEqual(G(r, new, path=RS, scaffold=("check",)), [])

    def test_python_same_named_method_in_other_class_not_scoped(self):
        p = ("class A:\n    def check(self, x):\n        return str(x)\n"
             "class B:\n    def check(self, x):\n        assert x == 1\n")
        new = p.replace("        return str(x)",
                        "        if x is None: return None\n        return str(x)")
        self.assertEqual(G(p, new, pythonish=True, path=PY, scaffold=("check",)), [])




if __name__ == "__main__":
    unittest.main()
