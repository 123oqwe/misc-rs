"""#503 误拦项：#6/#7/#9/#15/#16/#19/#23，各配一个该拦的对照。"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_guards_left import mod


class Guards503Checks(unittest.TestCase):
    def setUp(self):
        self.g = mod("check_paths.py")["growth_issues"]
        self.tdd = mod("check_tdd.py")

    def test_503_6_target_env_musl(self):
        rp = "crates/a/tests/x.rs"
        old = "#[test]\nfn t() {}\n"
        self.assertEqual(self.g(old, old + '#[cfg(target_env = "musl")]\n#[test]\nfn u() {}\n',
                                path=rp), [])
        self.assertTrue(self.g(old, old + '#[cfg(target_env = "gnu")]\n#[test]\nfn u() {}\n',
                               path=rp))

    def test_503_7_helper_cfg_not_test(self):
        rp = "crates/a/tests/x.rs"
        old = "#[test]\nfn t() {}\n"
        helper = old + ("#[cfg(not(test))]\n#[cfg_attr(test, allow(dead_code))]\n"
                        "fn h() {}\n")
        self.assertEqual(self.g(old, helper, path=rp), [])
        self.assertTrue(self.g(old, old + "#[cfg(not(test))]\n#[test]\nfn u() {}\n", path=rp))
        for cond in ("#[cfg(any())]\n", "#[cfg(not(test))]\n#[cfg(any())]\n"):
            self.assertTrue(self.g(old, old + (cond +
                               "#[cfg_attr(test, allow(dead_code))]\nfn h() {}\n"), path=rp))

    def test_503_9_moved_helper_with_unrelated_same_name(self):
        rp = "crates/a/tests/x.rs"
        h = "fn want() -> i32 {\n    1\n}\n"
        t = "#[test]\nfn t() {\n    assert_eq!(1, want());\n}\n"
        ind = lambda x: "".join("    " + l + "\n" for l in x.splitlines())
        mod = lambda n, v, w: (f"mod {n} {{\n    fn want() -> i32 {{\n        {v}\n"
                               f"    }}\n    #[test]\n    fn t() {{\n"
                               f"        assert_eq!({w}, want());\n    }}\n}}\n")
        old = h + t
        new = "mod old {\n" + ind(h + t) + "}\n" + mod("other", 2, 2)
        self.assertEqual(self.g(old, new, path=rp), [])
        changed_h = "mod old {\n" + ind(h.replace("    1\n", "    2\n") + t) + "}\n" + \
            mod("other", 2, 2)
        self.assertTrue(self.g(old, changed_h, path=rp))
        decoy = h.replace("    1\n", "    2\n") + t + "mod old {\n" + ind(h) + "}\n"
        self.assertTrue(self.g(old, decoy, path=rp))
        changed_t = "mod old {\n" + ind(h + t.replace("assert_eq!(1,", "assert_eq!(9,")) + \
            "}\n" + mod("other", 2, 2)
        self.assertTrue(self.g(old, changed_t, path=rp))
        swap = "mod old {\n" + ind(h.replace("    1\n", "    2\n") +
                                  t.replace("assert_eq!(1,", "assert_eq!(2,")) + "}\n" + \
            mod("other", 1, 1)
        self.assertTrue(self.g(old, swap, path=rp))
        self.assertTrue(self.g(old, "mod x {\n    fn want() -> i32 {\n        2\n    }\n}\n"
                                "mod y {\n" + ind(h + t) + "}\n", path=rp))
        self.assertTrue(self.g(old, "mod x {\n    fn want() -> i32 {\n        1\n    }\n"
                                "    #[test]\n    fn t() {\n        assert_eq!(9, want());\n"
                                "    }\n}\nmod k {\n" + ind(h + t) + "}\n", path=rp))

    def test_503_15_module_helper_names(self):
        old = ("import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n"
               "        self.assertTrue(False)\n")
        late = lambda addition, sc: self.tdd["_late_py"](old, old + addition, set(), sc, True)
        self.assertEqual(late("def failure_message(code):\n    return str(code)\n", True), [])
        self.assertEqual(late("def assert_valid(value):\n    assert value\n", True), [])
        self.assertTrue(late("    def failure_message(self):\n        pass\n", True))
        self.assertTrue(late("    def assert_valid(self):\n        pass\n", True))
        for hook in ("def setup_module():\n    pass\n",
                     "def load_tests(loader, tests, pattern):\n    return tests\n",
                     "def setUpModule():\n    pass\n"):
            self.assertTrue(late(hook, True), hook)

    def test_503_16_self_setattr_in_new_test(self):
        old = ("import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n"
               "        self.assertTrue(False)\n")
        late = lambda addition: self.tdd["_late_py"](old, old + addition, set(), False, True)
        ok = ("    def test_b(self):\n        setattr(self, 'x', 1)\n"
              "        self.assertEqual(self.x, 1)\n")
        self.assertEqual(late(ok), [])
        self.assertTrue(late("    def test_b(self):\n        setattr(self, 'test_a', 1)\n"))
        self.assertTrue(late("    def test_b(self):\n        setattr(T, 'x', 1)\n"))

    def test_503_19_cfg_attr_conditions(self):
        rp = "crates/a/tests/x.rs"
        old = "#[test]\nfn t() {}\n"
        for added in (
            ('#[cfg_attr(test, cfg(target_pointer_width = "64"), '
             'cfg(target_endian = "little"))]\n#[test]\nfn u() {}\n'),
            '#[cfg_attr(any(), test)]\n#[cfg_attr(all(), test)]\nfn u() {}\n',
            '#[cfg_attr(all(), cfg(all()), cfg(test))]\n#[test]\nfn u() {}\n',
        ):
            self.assertEqual(self.g(old, old + added, path=rp), [], added)
        for added in (
            ('#[cfg_attr(test, cfg(target_pointer_width = "32"), '
             'cfg(target_endian = "little"))]\n#[test]\nfn u() {}\n'),
            '#[cfg_attr(any(), test)]\n#[cfg_attr(any(), test)]\nfn u() {}\n',
            '#[cfg_attr(all(), cfg(any()))]\n#[test]\nfn u() {}\n',
            '#[cfg_attr(unix, cfg(any()), cfg(windows))]\n#[test]\nfn u() {}\n',
        ):
            self.assertTrue(self.g(old, old + added, path=rp), added)

    def test_503_23_moved_same_name_test(self):
        pp = "tools/tests/test_x.py"
        old = ("class A:\n    def test_x(self):\n        assert f() == 1\n\n"
               "class B:\n    def test_x(self):\n        assert f() == 2\n")
        new = ("class A:\n    pass\n\nclass C:\n    def test_x(self):\n"
               "        assert f() == 1\n\nclass B:\n    def test_x(self):\n"
               "        assert f() == 2\n")
        self.assertEqual(self.g(old, new, (), False, True, path=pp), [])
        changed = new.replace("assert f() == 1", "assert f() == 9")
        self.assertTrue(self.g(old, changed, (), False, True, path=pp))
        wrapped = new.replace("class C:\n    def test_x(self):\n        assert f() == 1",
                              "class C:\n    def helper(self):\n        def test_x(self):\n"
                              "            assert f() == 1")
        self.assertTrue(self.g(old, wrapped, (), False, True, path=pp))
        nested = new.replace("class C:\n    def test_x(self):\n        assert f() == 1",
                             "class C:\n    class Inner:\n        def test_x(self):\n"
                             "            assert f() == 1")
        self.assertTrue(self.g(old, nested, (), False, True, path=pp))


    def test_503_29_cfg_all_unix_equivalent(self):
        rp = "crates/a/tests/os_x.rs"
        old = "#[test]\n#[cfg(unix)]\n#[should_panic]\nfn t() {}\n"
        for cfg in ("all(unix)", "any(unix)", "all( unix )", "any( unix )"):
            new = old.replace("#[cfg(unix)]", f"#[cfg({cfg})]")
            self.assertEqual(self.g(old, new, path=rp), [], cfg)
        for cfg in ("windows", "any(unix, windows)", "all(unix, test)",
                    "all(all(unix))", "any(all(unix))", "all()"):
            bad = old.replace("#[cfg(unix)]", f"#[cfg({cfg})]")
            self.assertTrue(self.g(old, bad, path=rp), cfg)



    def test_503_33_cfg_feature_string_change_blocked(self):
        rp = "crates/a/tests/os_x.rs"
        old = '#[cfg_attr(feature = "a", path = "a.rs")]\n// cases\nmod chaos;\n'
        new = old.replace('feature = "a"', 'feature = "b"')
        out = self.g(old, new, path=rp)
        self.assertTrue(any("external mod moved or removed" in x for x in out), out)
        doc = '#[cfg_attr(all(), path = "a.rs", doc = "old")]\n// cases\nmod chaos;\n'
        self.assertEqual(self.g(doc, doc.replace('"old"', '"new"'), path=rp), [])


    def test_503_9_nested_move_positional_values(self):
        rp = "crates/a/tests/x.rs"
        ind = lambda x: "".join("    " + l + "\n" for l in x.splitlines())
        def block(name, want, sub=""):
            body = (f"mod {name} {{\n    fn want() -> i32 {{ {want} }}\n"
                    "    #[test]\n    fn t() {\n        assert_eq!(f(), want());\n    }\n")
            if sub:
                body += ind(sub)
            return body + "}\n"
        old = block("outer", 1, block("old", 2, block("old", 1)))
        inner = block("outer", 2, block("old", 2, block("old", 1)))
        new = "mod outer {\n    use super::*;\n" + ind(inner) + "}\n"
        self.assertTrue(self.g(old, new, path=rp))
        h = "fn want() -> i32 {\n    1\n}\n"
        t = "#[test]\nfn t() {\n    assert_eq!(1, want());\n}\n"
        moved = "mod old {\n" + ind(h + t) + "}\nmod other {\n" + ind(
            "fn want() -> i32 {\n    2\n}\n#[test]\nfn t() {\n"
            "    assert_eq!(2, want());\n}\n") + "}\n"
        self.assertEqual(self.g(h + t, moved, path=rp), [])


    def test_503_29_duplicate_name_cfg_not_bypassed(self):
        rp = "crates/a/tests/os_x.rs"
        old = ("mod a {\n    #[cfg(all(unix))]\n    #[test]\n    fn u() {}\n}\n"
               "mod b {\n    #[test]\n    fn u() {}\n}\n")
        new = old.rsplit("#[test]\n    fn u()", 1)[0] + "#[cfg(unix)]\n    #[test]\n    fn u()" + \
            old.rsplit("#[test]\n    fn u()", 1)[1]
        self.assertTrue(self.g(old, new, path=rp))


if __name__ == "__main__":
    unittest.main()
