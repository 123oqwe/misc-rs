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
        moved_mixed = (mkmod("a", "") + mkmod("q", block("unix", True) +
                       block("windows", False)) + keep)
        out = g(old_m, moved_mixed, pythonish=False, path="crates/a/tests/x.rs")
        self.assertTrue(any("should_panic removed: t" in x for x in out), out)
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
    def _panic_block(self, cfg, panic):
        head = "#[test]\n" + (f"#[cfg({cfg})]\n" if cfg else "")
        return head + ("#[should_panic]\n" if panic else "") + "fn t() {\n    go();\n}\n"

    def _panic_mod(self, name, body):
        ind = "".join("    " + l + "\n" for l in body.splitlines())
        return f"mod {name} {{\n{ind}}}\n"

    def test_497_should_panic_lost_move_with_new_copy(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        old = self._panic_mod("a", self._panic_block(None, True)) + keep
        new = (self._panic_mod("b", self._panic_block(None, False)) +
               self._panic_mod("c", self._panic_block(None, True)) + keep)
        out = g(old, new, pythonish=False, path="crates/a/tests/x.rs")
        self.assertTrue(any("should_panic removed" in x for x in out), out)

    def test_497_should_panic_move_changes_cfg(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        old = self._panic_mod("b", self._panic_block("windows", True)) + keep
        new = self._panic_mod("c", self._panic_block("unix", True)) + keep
        out = g(old, new, pythonish=False, path="crates/a/tests/x.rs")
        self.assertTrue(any("test condition added" in x for x in out), out)

    def test_497_external_mod_ignores_attr_comment_change(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        old = '#[path = "a.rs"] // 说明\n// 注\nmod chaos;\n' + keep
        new = '#[path = "a.rs"] // 新说明\n// 注\nmod chaos;\n' + keep
        self.assertEqual(g(old, new, pythonish=False, path="crates/a/tests/x.rs"), [])

    def test_497_external_mod_ignores_doc_text_change(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        old = '#[doc = "old path="]\n// 注\nmod chaos;\n' + keep
        new = '#[doc = "new path="]\n// 注\nmod chaos;\n' + keep
        self.assertEqual(g(old, new, pythonish=False, path="crates/a/tests/x.rs"), [])

    def test_497_external_mod_detects_double_slash_in_path(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        old = '#[path = "a//b.rs"]\nmod chaos;\n' + keep
        new = '#[path = "a//c.rs"]\nmod chaos;\n' + keep
        out = g(old, new, pythonish=False, path="crates/a/tests/x.rs")
        self.assertTrue(any("external mod moved or removed" in x for x in out), out)

    def test_497_external_mod_detects_raw_path_change(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        old = '#[path = r"a.rs"]\n// 说明\nmod chaos;\n' + keep
        new = '#[path = r"b.rs"]\n// 说明\nmod chaos;\n' + keep
        out = g(old, new, pythonish=False, path="crates/a/tests/x.rs")
        self.assertTrue(any("external mod moved or removed" in x for x in out), out)

    def test_499_cfg_attr_multiline_comment_path_change(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        old = ('#[cfg_attr(\n    unix, // platform\n    path = "a.rs"\n)]\n'
               '// 说明\nmod chaos;\n' + keep)
        new = old.replace('"a.rs"', '"b.rs"')
        out = g(old, new, pythonish=False, path="crates/a/tests/x.rs")
        self.assertTrue(any("external mod moved or removed" in x for x in out), out)

    def test_499_cfg_attr_condition_change(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        old = '#[cfg_attr(unix, path = "a.rs", doc = "x")]\n// 说明\nmod chaos;\n' + keep
        new = old.replace("unix", "windows")
        out = g(old, new, pythonish=False, path="crates/a/tests/x.rs")
        self.assertTrue(any("external mod moved or removed" in x for x in out), out)

    def test_499_cfg_attr_doc_only_change_allowed(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        old = '#[cfg_attr(unix, path = "a.rs", doc = "x")]\n// 说明\nmod chaos;\n' + keep
        new = old.replace('doc = "x"', 'doc = "y"')
        self.assertEqual(g(old, new, pythonish=False, path="crates/a/tests/x.rs"), [])

    def test_499_cfg_widened_plus_plain_t_allowed(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        old = self._panic_block("unix", True) + keep
        new = (self._panic_block(None, True) +
               self._panic_mod("b", self._panic_block(None, False)) + keep)
        self.assertEqual(g(old, new, pythonish=False, path="crates/a/tests/os_x.rs"), [])

    def test_499_cfg_widened_lost_panic_with_new_panic_blocked(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        old = self._panic_block("unix", True) + keep
        new = (self._panic_block(None, False) +
               self._panic_mod("b", self._panic_block(None, True)) + keep)
        out = g(old, new, pythonish=False, path="crates/a/tests/os_x.rs")
        self.assertTrue(any("should_panic removed" in x for x in out), out)


    def test_499_external_mod_comment_inside_attr_before_path_allowed(self):
        g = mod("check_paths.py")["growth_issues"]
        keep = "#[test]\nfn keep() {\n    assert!(ok());\n}\n"
        old = ('#[cfg_attr(unix,\n// platform\npath = "a.rs")]\n'
               '// cases\nmod chaos;\n' + keep)
        new = old.replace("// platform", "// Unix platform")
        self.assertEqual(g(old, new, pythonish=False,
                           path="crates/a/tests/os_x.rs"), [])

    def test_499_should_panic_plain_broadens_cfg_with_panic_elsewhere_blocked(self):
        g = mod("check_paths.py")["growth_issues"]
        old = ('mod a {\n    #[test]\n    #[cfg(unix)]\n    #[should_panic]\n'
               '    fn t() {\n    }\n}\nmod b {\n}\n')
        new = ('mod a {\n    #[test]\n    fn t() {\n    }\n}\nmod b {\n'
               '    #[test]\n    #[cfg(unix)]\n    #[should_panic]\n'
               '    fn t() {\n    }\n}\n')
        out = g(old, new, pythonish=False, path="crates/a/tests/os_x.rs")
        self.assertTrue(any("should_panic removed: t" in x for x in out), out)


    def test_499_should_panic_plain_narrows_cfg_with_panic_elsewhere_blocked(self):
        g = mod("check_paths.py")["growth_issues"]
        old = ('mod a {\n#[test]\n#[should_panic]\n// cases\nfn t() {\n}\n}\n'
               'mod b {\n}\n')
        new = ('mod a {\n#[test]\n#[cfg(unix)]\n// cases\nfn t() {\n}\n}\n'
               'mod b {\n#[test]\n#[should_panic]\n// cases\nfn t() {\n}\n}\n')
        out = g(old, new, path="crates/a/tests/os_x.rs")
        self.assertTrue(any("should_panic removed: t" in x for x in out), out)

    def test_499_external_mod_doc_before_path_change_allowed(self):
        g = mod("check_paths.py")["growth_issues"]
        old = '#[cfg_attr(unix, doc = "old", path = "a.rs")]\n// cases\nmod chaos;\n'
        new = old.replace('"old"', '"new"')
        self.assertEqual(g(old, new, path="crates/a/tests/os_x.rs"), [])

    def test_499_assert_generic_line_comment_keeps_line_boundaries(self):
        g = mod("check_paths.py")["growth_issues"]
        old = ('#[test]\nfn t() {\n    assert_true::<\n'
               '        { 1 < 2 // compare\n        }\n'
               '    >();\n    setup();\n}\n'
               'fn assert_true<const B: bool>() { assert!(B); }\n'
               'fn setup() {}\nfn prepare() {}\n')
        new = old.replace('    setup();', '    prepare();')
        self.assertEqual(g(old, new, pythonish=False,
                           path="crates/a/tests/x.rs"), [])


    def test_499_external_mod_nested_cfg_attr_path_change_blocked(self):
        g = mod("check_paths.py")["growth_issues"]
        old = '#[cfg_attr(all(), cfg_attr(all(), path = "a.rs"))]\n// cases\nmod chaos;\n'
        new = old.replace('"a.rs"', '"b.rs"')
        out = g(old, new, path="crates/a/tests/os_x.rs")
        self.assertTrue(any("external mod moved or removed" in x for x in out), out)
        self.assertEqual(g(old, old.replace("// cases", "// other"),
                           path="crates/a/tests/os_x.rs"), [])

    def test_499_should_panic_ignores_doc_text(self):
        g = mod("check_paths.py")["growth_issues"]
        old = '#[test]\n#[doc = "should_panic"]\n#[should_panic]\nfn t() {\n}\n'
        new = old.replace("#[should_panic]\n", "")
        out = g(old, new, path="crates/a/tests/os_x.rs")
        self.assertTrue(any("should_panic removed: t" in x for x in out), out)


    def test_499_external_mod_escaped_quote_in_doc_path_change_blocked(self):
        g = mod("check_paths.py")["growth_issues"]
        old = '#[cfg_attr(all(), doc = "quote: \\"", path = "a.rs")]\n// cases\nmod chaos;\n'
        new = old.replace('"a.rs"', '"b.rs"')
        out = g(old, new, path="crates/a/tests/os_x.rs")
        self.assertTrue(any("external mod moved or removed" in x for x in out), out)
        self.assertEqual(g(old, old.replace("quote: ", "note: "),
                           path="crates/a/tests/os_x.rs"), [])

    def test_499_should_panic_same_line_adjacent_attr_blocked(self):
        g = mod("check_paths.py")["growth_issues"]
        old = '#[test] #[should_panic]\n// cases\nfn t() {\n}\n'
        new = old.replace(" #[should_panic]", "")
        out = g(old, new, path="crates/a/tests/os_x.rs")
        self.assertTrue(any("should_panic removed: t" in x for x in out), out)


    def test_499_external_mod_adjacent_attr_path_change_blocked(self):
        g = mod("check_paths.py")["growth_issues"]
        old = '#[doc = "cases"] #[path = "a.rs"]\n// cases\nmod chaos;\n'
        new = old.replace('"a.rs"', '"b.rs"')
        out = g(old, new, path="crates/a/tests/os_x.rs")
        self.assertTrue(any("external mod moved or removed" in x for x in out), out)
        self.assertEqual(g(old, old.replace('doc = "cases"', 'doc = "other"'),
                           path="crates/a/tests/os_x.rs"), [])


    def test_499_external_mod_unparsed_path_falls_back_to_identity(self):
        g = mod("check_paths.py")["growth_issues"]
        old = '#[some_attr(path = "a.rs")]\n// cases\nmod chaos;\n'
        new = old.replace('"a.rs"', '"b.rs"')
        out = g(old, new, path="crates/a/tests/os_x.rs")
        self.assertTrue(any("external mod moved or removed" in x for x in out), out)


    def test_499_should_panic_multiline_attr_line_comment(self):
        g = mod("check_paths.py")["growth_issues"]
        old = '#[allow(\n dead_code, // shared\n)] #[should_panic]\n#[test]\n// cases\nfn t() {\n}\n'
        new = old.replace(" #[should_panic]", "")
        out = g(old, new, path="crates/a/tests/os_x.rs")
        self.assertTrue(any("should_panic removed: t" in x for x in out), out)

    def test_499_external_mod_raw_ident_path_partial(self):
        g = mod("check_paths.py")["growth_issues"]
        old = '#[cfg_attr(all(), r#path = "a.rs", cfg_attr(any(), path = "unused.rs"))]\n// cases\nmod chaos;\n'
        new = old.replace('"a.rs"', '"b.rs"')
        out = g(old, new, path="crates/a/tests/os_x.rs")
        self.assertTrue(any("external mod moved or removed" in x for x in out), out)
        doc = '#[cfg_attr(all(), r#path = "a.rs", doc = "old")]\n// cases\nmod chaos;\n'
        self.assertEqual(g(doc, doc.replace('"old"', '"new"'),
                           path="crates/a/tests/os_x.rs"), [])


    def test_499_external_mod_raw_cfg_attr_path_change_blocked(self):
        g = mod("check_paths.py")["growth_issues"]
        old = ('#[cfg_attr(all(), r#cfg_attr(all(), path = "a.rs"), '
               'cfg_attr(any(), path = "unused.rs"))]\n// cases\nmod chaos;\n')
        new = old.replace('"a.rs"', '"b.rs"')
        out = g(old, new, path="crates/a/tests/os_x.rs")
        self.assertTrue(any("external mod moved or removed" in x for x in out), out)

    def test_499_multiline_attr_line_wrap_only_allowed(self):
        g = mod("check_paths.py")["growth_issues"]
        old = '#[test]\n#[allow(\nunused,\ndead_code\n)]\nfn t() {\n}\n'
        new = old.replace("unused,\ndead_code", "unused, dead_code")
        self.assertEqual(g(old, new, path="crates/a/tests/os_x.rs"), [])

    def test_499_should_panic_cfg_attr_with_doc_predicate_moved_blocked(self):
        g = mod("check_paths.py")["growth_issues"]
        old = ('#[test]\n#[cfg_attr(all(), cfg(unix), doc = "platform")]\n'
               '#[should_panic]\nfn t() {\n}\n'
               '#[test]\n#[cfg_attr(all(), cfg(windows), doc = "platform")]\n'
               'fn t() {\n}\n')
        new = old.replace('#[should_panic]\nfn t() {\n}\n', 'fn t() {\n}\n', 1)
        new = new.replace('#[cfg_attr(all(), cfg(windows), doc = "platform")]\nfn t() {\n}\n',
                          '#[cfg_attr(all(), cfg(windows), doc = "platform")]\n#[should_panic]\nfn t() {\n}\n')
        out = g(old, new, path="crates/a/tests/os_x.rs")
        self.assertTrue(any("should_panic removed: t" in x for x in out), out)


class GuardsLeft2ExtraChecks(unittest.TestCase):
    P = "crates/a/tests/os_x.rs"
    SP = "#[should_panic]\n"
    M = '#[cfg_attr(all(), path = "a.rs")]\n// cases\nmod chaos;\n'

    def setUp(self):
        self.g = mod("check_paths.py")["growth_issues"]

    def test_499_feature_string_swap_blocked(self):
        fa, fb = '#[cfg(feature = "a-b")]', '#[cfg(feature = "a_b")]'
        tw = lambda x, y, p, q: (
            f'#[test]\n{x}\n{p}// cases\nfn t() {{\n}}\n'
            f'#[test]\n{y}\n{q}// cases\nfn t() {{\n}}\n')
        out = self.g(tw(fa, fb, self.SP, ""), tw(fa, fb, "", self.SP), path=self.P)
        self.assertTrue(any("should_panic removed" in x for x in out), out)

    def test_499_nested_cfg_predicate_swap_blocked(self):
        nu = "#[cfg_attr(all(), cfg(all(all(), unix)))]"
        nw = "#[cfg_attr(all(), cfg(all(all(), windows)))]"
        tw = lambda x, y, p, q: (
            f'#[test]\n{x}\n{p}// cases\nfn t() {{\n}}\n'
            f'#[test]\n{y}\n{q}// cases\nfn t() {{\n}}\n')
        out = self.g(tw(nu, nw, self.SP, ""), tw(nu, nw, "", self.SP), path=self.P)
        self.assertTrue(any("should_panic removed" in x for x in out), out)

    def test_499_literal_swap_across_platforms_blocked(self):
        nu = "#[cfg_attr(all(), cfg(all(all(), unix)))]"
        nw = "#[cfg_attr(all(), cfg(all(all(), windows)))]"
        val = lambda a, b: (
            f'#[test]\n{nu}\nfn t() {{\n    let value = {a};\n    assert_eq!(value, 1);\n}}\n'
            f'#[test]\n{nw}\nfn t() {{\n    let value = {b};\n    assert_eq!(value, 1);\n}}\n')
        out = self.g(val(2, 1), val(1, 2), path=self.P)
        self.assertTrue(any("let literal changed or removed" in x for x in out), out)

    def test_499_path_with_doc_added_allowed(self):
        new = self.M.replace('"a.rs"', '"a.rs", doc = "extra"')
        self.assertEqual(self.g(self.M, new, path=self.P), [])

    def test_499_path_to_raw_path_allowed(self):
        new = self.M.replace("path =", "r#path =")
        self.assertEqual(self.g(self.M, new, path=self.P), [])

    def test_499_comment_only_change_allowed(self):
        fa, fb = '#[cfg(feature = "a-b")]', '#[cfg(feature = "a_b")]'
        tw = lambda x, y, p, q: (
            f'#[test]\n{x}\n{p}// cases\nfn t() {{\n}}\n'
            f'#[test]\n{y}\n{q}// cases\nfn t() {{\n}}\n')
        base = tw(fa, fb, self.SP, "")
        self.assertEqual(self.g(base, "// c\n" + base, path=self.P), [])

    def test_499_raw_path_file_change_blocked(self):
        old = self.M.replace("path =", "r#path =")
        new = old.replace("a.rs", "b.rs")
        out = self.g(old, new, path=self.P)
        self.assertTrue(any("external mod moved or removed" in x for x in out), out)

    def test_499_raw_cfg_attr_file_change_blocked(self):
        old = ('#[cfg_attr(all(), r#cfg_attr(all(), path = "a.rs"), '
               'cfg_attr(any(), path = "u.rs"))]\n// cases\nmod chaos;\n')
        new = old.replace("a.rs", "b.rs")
        out = self.g(old, new, path=self.P)
        self.assertTrue(any("external mod moved or removed" in x for x in out), out)

    def test_499_attribute_line_wrap_allowed(self):
        old = '#[test]\n#[allow(\nunused,\ndead_code\n)]\nfn t() {\n}\n'
        new = old.replace("unused,\ndead_code", "unused, dead_code")
        self.assertEqual(self.g(old, new, path=self.P), [])


class PyTestFunctionIssuesChecks(unittest.TestCase):
    OLD = ("import unittest\n"
           "class A(unittest.TestCase):\n"
           "    def test_one(self):\n"
           "        self.assertEqual(1, 1)\n")
    PATH = "tools/tests/test_x.py"

    def _issues(self, new):
        g = mod("check_paths.py")["growth_issues"]
        return g(self.OLD, new, pythonish=True, path=self.PATH)

    def _assert_changed(self, new):
        out = self._issues(new)
        self.assertTrue(any("test line changed or removed" in x for x in out), out)

    def test_old_assert_moved_to_unused_helper_blocks(self):
        new = self.OLD.replace(
            "        self.assertEqual(1, 1)\n",
            "        x = 0\n\n    def _helper(self):\n        self.assertEqual(1, 1)\n")
        self._assert_changed(new)

    def test_old_assert_moved_to_renamed_test_blocks(self):
        new = self.OLD.replace(
            "        self.assertEqual(1, 1)\n",
            "        x = 0\n\n    def test_renamed(self):\n        self.assertEqual(1, 1)\n")
        self._assert_changed(new)

    def test_old_assert_moved_to_other_class_same_name_blocks(self):
        new = self.OLD.replace(
            "        self.assertEqual(1, 1)\n",
            "        x = 0\n\nclass B(unittest.TestCase):\n"
            "    def test_one(self):\n        self.assertEqual(1, 1)\n")
        self._assert_changed(new)

    def test_add_only_new_test_allowed(self):
        new = self.OLD + "    def test_two(self):\n        self.assertEqual(2, 2)\n"
        self.assertEqual(self._issues(new), [])


if __name__ == "__main__":
    unittest.main()
