import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_guards_left import mod


class GuardsLeft2Checks(unittest.TestCase):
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
