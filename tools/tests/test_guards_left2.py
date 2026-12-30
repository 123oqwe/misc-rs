import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_guards_left import mod


class GuardsLeft2Checks(unittest.TestCase):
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

    def test_497_external_mod_path_whitespace_in_string(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        path = lambda p: f'#[path = "{p}"]\n// 说明\nmod chaos;\n'
        self.assertTrue(g(path("a b.rs") + keep, path("ab.rs") + keep,
                          pythonish=False, path="crates/a/tests/x.rs"))
        old = '#[cfg_attr(unix, path = "a b.rs")]\n// 说\nmod chaos;\n' + keep
        new = '#[cfg_attr(unix, path = "ab.rs")]\n// 说\nmod chaos;\n' + keep
        self.assertTrue(g(old, new, pythonish=False, path="crates/a/tests/x.rs"))

    def test_497_should_panic_cfg_is_part_of_place(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        p1 = "#[should_panic]\n"
        u = lambda a: f"#[test]\n#[cfg(unix)]\n{a}fn t() {{\n    go();\n}}\n"
        w = lambda a: f"#[test]\n#[cfg(windows)]\n{a}fn t() {{\n    go();\n}}\n"
        self.assertEqual(g(u(p1) + w("") + keep, u(p1) + w("") + keep,
                           pythonish=False, path="crates/a/tests/x.rs"), [])
        for old, new in ((u(p1) + w(""), u("") + w(p1)),
                         (u("") + w(p1), u(p1) + w("")),
                         (u(p1) + w(p1), u(p1) + w(""))):
            out = g(old + keep, new + keep, pythonish=False,
                    path="crates/a/tests/x.rs")
            self.assertTrue(any("should_panic removed" in x for x in out), out)
    def test_497_should_panic_moved_into_same_module(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        ind = lambda x: "".join("    " + l + "\n" for l in x.splitlines())
        mkmod = lambda n, x: f"mod {n} {{\n{ind(x)}}}\n"
        t = lambda cfg, panic: (
            f"#[test]\n#[cfg({cfg})]\n" + ("#[should_panic]\n" if panic else "") +
            "fn t() {\n    go();\n}\n")
        old = mkmod("a", t("unix", True)) + mkmod("b", t("windows", True)) + keep
        ok = (mkmod("a", t("unix", True) + t("windows", True)) +
              mkmod("b", "") + keep)
        self.assertEqual(g(old, ok, pythonish=False, path="crates/a/tests/x.rs"), [])
        bad = (mkmod("a", t("unix", True) + t("windows", False)) +
               mkmod("b", "") + keep)
        out = g(old, bad, pythonish=False, path="crates/a/tests/x.rs")
        self.assertTrue(any("should_panic removed: t" in x for x in out), out)

if __name__ == "__main__":
    unittest.main()
