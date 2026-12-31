"""#503 误拦项（#521 新做法）：照 例子-503.py 的用例写成断言，拦的写明报什么。"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_guards_left import mod

X = "crates/a/tests/x.rs"
O = "crates/a/tests/os_x.rs"
Y = "tools/tests/test_x.py"
T = "#[test]\nfn t() {}\n"
U = "#[test]\nfn u() {}\n"


class Guards503Checks(unittest.TestCase):
    def setUp(self):
        self.g = mod("check_paths.py")["growth_issues"]

    def go(self, want, name, old, new, path=X, expect=None):
        with self.subTest(name=name):
            r = self.g(old, new, (), False, path.endswith(".py"), path=path)
            if want == "放":
                self.assertEqual(r, [], name)
            else:
                self.assertIsNotNone(expect, name)
                text = "\n".join(r)
                for needle in ((expect,) if isinstance(expect, str) else expect):
                    self.assertIn(needle, text, f"{name}: {r}")

    def test_503_6_7_musl_and_not_test(self):
        self.go("拦", "6 新测试只在 musl 上跑（云端是 gnu，等于不跑）", T,
                T + '#[cfg(target_env = "musl")]\n' + U,
                expect='line 5: test condition added: #[cfg(target_env = "musl")] #[test]')
        h = '#[cfg_attr(test, allow(dead_code))]\nfn h() {}\n'
        self.go("放", "7 帮手 not(test) 加 allow", T, T + "#[cfg(not(test))]\n" + h)
        self.go("拦", "7 新测试 not(test)", T, T + "#[cfg(not(test))]\n" + U,
                expect="line 5: test condition added: #[cfg(not(test))] #[test]")
        self.go("拦", "7 老测试加 cfg_attr(test, cfg(any()))", T,
                "#[cfg_attr(test, cfg(any()))]\n" + T,
                expect="line 1: test condition added: #[cfg_attr(test, cfg(any()))]")

    def test_503_9_moved_helpers(self):
        h = "fn want() -> i32 {\n    1\n}\n"
        t = "#[test]\nfn t() {\n    assert_eq!(1, want());\n}\n"
        ind = lambda x: "".join("    " + l + "\n" for l in x.splitlines())
        m = lambda n, v, w, f="t": (f"mod {n} {{\n    fn want() -> i32 {{\n        {v}\n"
                                   f"    }}\n    #[test]\n    fn {f}() {{\n"
                                   f"        assert_eq!({w}, want());\n    }}\n}}\n")
        w = lambda n, s: f"mod {n} {{\n" + ind(s) + "}\n"
        old = h + t
        self.go("拦", "9 搬进 old，另加的 other 里也有 t（老用例定过：分不清就拦）", old,
                w("old", old) + m("other", 2, 2),
                expect=("helper value changed or removed in want",
                        "assertion changed or removed: assert_eq!(2, want());"))
        self.go("放", "9 同上，other 里没有测试", old,
                w("old", old) + "mod other {\n    fn want() -> i32 {\n        2\n    }\n}\n")
        self.go("放", "9 other 里的测试是别的名字", old, w("old", old) + m("other", 2, 2, "zz"))
        self.go("放", "9 没有测试用它的帮手（主干本来就放）", h + U,
                U + w("old", h) + "mod other {\n    fn want() -> i32 {\n        2\n    }\n}\n")
        self.go("拦", "9 常量两份", "mod a {\nconst W: i32 = 1;\n}\n",
                "mod a {\n}\nmod m {\nconst W: i32 = 2;\n}\nmod z {\nconst W: i32 = 1;\n}\n",
                expect="let literal changed or removed: const W: i32 = 1;")
        self.go("拦", "9 搬进 old 时把 1 改成 2", old,
                w("old", h.replace("    1\n", "    2\n") + t) + m("other", 2, 2),
                expect=("helper value changed or removed in want",
                        "assertion changed or removed: assert_eq!(2, want());"))
        self.go("拦", "9 搬进 old 时断言改成 9", old,
                w("old", h + t.replace("(1,", "(9,")) + m("other", 2, 2),
                expect="assertion changed or removed: assert_eq!(9, want());")
        self.go("拦", "9 对调（老用例定过：分不清就拦）", old,
                w("old", h.replace("    1\n", "    2\n") + t.replace("(1,", "(2,")) + m("other", 1, 1),
                expect=("helper value changed or removed in want",
                        "assertion changed or removed: assert_eq!(2, want());"))
        self.go("拦", "9 t 的老样子只剩在 other 里、改弱的在 old", old,
                w("old", h + t.replace("assert_eq!(1, want());", "")) + m("other", 2, 1),
                expect="assertion changed or removed")
        self.go("拦", "Codex 4 两个模块对调", m("a", 1, 1) + m("b", 2, 2),
                "mod a {\n}\nmod b {\n}\n" + m("c", 2, 1) + m("d", 1, 2),
                expect="helper value changed or removed in want")
        inner = h.replace("    1\n", "    2\n") + t.replace("(1,", "(2,")
        o2 = w("outer", h + t.replace("t()", "v()") + w("old", inner + w("old", h + t.replace("t()", "u()"))))
        n2 = w("outer", "use super::*;\n" + w("outer", h.replace("    1\n", "    2\n")
                 + t.replace("t()", "v()") + w("old", inner + w("old", h + t.replace("t()", "u()")))))
        self.go("拦", "我抓到的 包进新模块，1 改 2", o2, n2,
                expect="helper value changed or removed in want")

    def test_503_moved_into_cfg_module_blocked(self):
        old = ('#[cfg(windows)]\nmod hidden {\n}\n#[test]\nfn t() {\n'
               '    assert!(false);\n}\n')
        new = ('#[cfg(all(windows))]\nmod hidden {\n    #[test]\n    fn t() {\n'
               '        assert!(false);\n    }\n}\n')
        self.go("拦", "Codex 搬进有 cfg 的模块", old, new, O,
                expect="line 1: test condition added: #[cfg(all(windows))]")

    def test_503_19_cfg_attr_predicates(self):
        self.go("放", "19 一条里两个能同时成立的", T,
                T + '#[cfg_attr(test, cfg(target_pointer_width = "64"), cfg(target_endian = "little"))]\n' + U)
        self.go("放", "19 两条，第二条成立", T,
                T + "#[cfg_attr(any(), test)]\n#[cfg_attr(all(), test)]\nfn u() {}\n")
        self.go("放", "19 cfg(all()) 加 cfg(test)", T,
                T + "#[cfg_attr(all(), cfg(all()), cfg(test))]\n" + U)
        self.go("拦", "19 32 位", T,
                T + '#[cfg_attr(test, cfg(target_pointer_width = "32"), cfg(target_endian = "little"))]\n' + U,
                expect=('line 5: test condition added: #[cfg_attr(test, '
                        'cfg(target_pointer_width = "32"), cfg(target_endian = "little"))] #[test]'))
        self.go("拦", "19 两条都不成立", T,
                T + "#[cfg_attr(any(), test)]\n#[cfg_attr(any(), test)]\nfn u() {}\n",
                expect="line 5: test condition added: #[cfg_attr(any(), test)] #[cfg_attr(any(), test)]")
        self.go("拦", "19 unix 时两个 cfg（老用例定过：拦）", T,
                T + "#[cfg_attr(unix, cfg(any()), cfg(windows))]\n" + U,
                expect="line 5: test condition added: #[cfg_attr(unix, cfg(any()), cfg(windows))] #[test]")
        for q in ('cfg(any())', 'cfg(not(test))', 'cfg(all(unix, windows))',
                  'cfg(target_pointer_width = "32")', 'cfg(target_endian = "big")'):
            self.go("拦", "Codex 7 套一层 " + q, T,
                    T + f"#[cfg_attr(test, cfg(all()), cfg(test), cfg_attr(test, {q}))]\n" + U,
                    expect=f"line 5: test condition added: #[cfg_attr(test, cfg(all()), cfg(test), "
                           f"cfg_attr(test, {q}))] #[test]")
        self.go("放", "Codex 7 套一层 cfg(all())", T,
                T + "#[cfg_attr(test, cfg(all()), cfg(test), cfg_attr(test, cfg(all())))]\n" + U)

    def test_503_29_cfg_unix_equivalents(self):
        s0 = "#[test]\n#[cfg(unix)]\n#[should_panic]\nfn t() {}\n"
        for q in ('all(unix)', 'any(unix)', 'all( unix )', 'all(all(unix))', 'all(unix,)'):
            self.go("放", "29 unix → " + q, s0, s0.replace("cfg(unix)", f"cfg({q})"), O)
        for q in ('windows', 'any(unix, windows)', 'all()', 'any()', 'not(unix)', 'all(unix, windows)'):
            self.go("拦", "29 unix → " + q, s0, s0.replace("cfg(unix)", f"cfg({q})"), O,
                    expect=f"line 2: test condition added: #[cfg({q})]")
        z = ('#[cfg(windows)]\n#[test]\nfn t() {\n    assert!(true);\n}\n'
             '#[test]\nfn u() {\n    assert!(false);\n}\n')
        self.go("拦", "Codex 1 # 换成 #!", z, z.replace("#[cfg(", "#![cfg(", 1), O,
                expect="line 1: test condition added: #![cfg(windows)]")
        self.go("拦", "Codex 1 # 换成 #!，再套 all", z,
                z.replace("#[cfg(windows)]", '#![cfg(all(windows))]', 1), O,
                expect="line 1: test condition added: #![cfg(all(windows))]")
        k = "#[cfg(unix)]\n#[test]\nfn t() {}\n#[test]\nfn v() {}\n"
        self.go("拦", "我抓到的 cfg(unix) 从 t 挪到 v 头上，写成 all(unix)", k,
                "#[test]\nfn t() {}\n#[cfg(all(unix))]\n#[test]\nfn v() {}\n",
                expect="line 3: test condition added: #[cfg(all(unix))]")

    def test_503_32_33_mod_attrs(self):
        e0 = '#[cfg_attr(all(), path = "a.rs")]\n// cases\nmod chaos;\n'
        self.go("放", "32 尾逗号", e0, e0.replace('"a.rs"', '"a.rs",'), O)
        self.go("拦", "32 换文件加尾逗号", e0, e0.replace('"a.rs"', '"b.rs",'), O,
                expect="external mod moved or removed: mod chaos;")
        f0 = e0.replace("all()", 'feature = "a"')
        self.go("拦", "33 换 feature", f0, f0.replace('feature = "a"', 'feature = "b"'), O,
                expect="external mod moved or removed: mod chaos;")
        self.go("拦", "33 换 target_os", e0.replace("all()", 'target_os = "linux"'),
                e0.replace("all()", 'target_os = "macos"'), O,
                expect="external mod moved or removed: mod chaos;")
        self.go("放", "33 换 doc", e0.replace('"a.rs"', '"a.rs", doc = "x"'),
                e0.replace('"a.rs"', '"a.rs", doc = "y"'), O)
        for a, b in (('doc(alias = "x")', 'doc(alias = "y")'),
                     ('deprecated(since = "1.0.0", note = "n")',
                      'deprecated(since = "1.1.0", note = "n")')):
            self.go("放", "Codex 6 换 " + a[:9], e0.replace('"a.rs"', '"a.rs", ' + a),
                    e0.replace('"a.rs"', '"a.rs", ' + b), O)
        q = '#[cfg_attr(all(), path = "a.rs")]\n// cases\nmod cases;\n'
        self.go("拦", "三轮 1 路径名里有 doc(…)",
                '#[cfg_attr(any(), path = "f.rs")]\n' + q.replace("a.rs", "doc(old).rs"),
                '#[cfg_attr(any(), path = "f.rs")]\n' + q.replace("a.rs", "doc(z).rs"), O,
                expect="external mod moved or removed: mod cases;")

    def test_503_23_moved_python_tests(self):
        c = lambda n, v, b="": (f"class {n}{b}:\n    def test_x(self):\n"
                                f"        assert f() == {v}\n\n")
        for b in ("", "(unittest.TestCase)"):
            n = "Test" if not b else ""
            old = c(n + "A", 1, b) + c(n + "B", 2, b)
            new = f"class {n}A{b}:\n    pass\n\n" + c(n + "C", 1, b) + c(n + "B", 2, b)
            self.go("拦", "23 测试搬进新类 " + b, old, new, Y,
                    expect="test line changed or removed: def test_x(self):")
            self.go("拦", "23 老类删掉 " + b, old, c(n + "C", 1, b) + c(n + "B", 2, b), Y,
                    expect="test line changed or removed:")
            self.go("拦", "23 搬的时候改断言 " + b, old, new.replace("f() == 1", "f() == 9"), Y,
                    expect=("test line changed or removed: assert f() == 1",
                            "test line changed or removed: def test_x(self):"))
            wrapped = (f"class {n}A{b}:\n    pass\n\nclass {n}C{b}:\n    def helper(self):\n"
                       "        def test_x(self):\n            assert f() == 1\n\n" + c(n + "B", 2, b))
            self.go("拦", "23 搬进方法里的函数 " + b, old, wrapped, Y,
                    expect="test line changed or removed: def test_x(self):")
            nested = (f"class {n}A{b}:\n    pass\n\nclass {n}C{b}:\n    class Inner:\n"
                      "        def test_x(self):\n            assert f() == 1\n\n" + c(n + "B", 2, b))
            self.go("拦", "23 搬进里层类 " + b, old, nested, Y,
                    expect="test line changed or removed: def test_x(self):")

    def test_503_23_unittest_discovery(self):
        c = lambda n, v, b="": (f"class {n}{b}:\n    def test_x(self):\n"
                                f"        assert f() == {v}\n\n")
        old = c("A", 1, "(unittest.TestCase)") + c("B", 2, "(unittest.TestCase)")
        e = "class A(unittest.TestCase):\n    pass\n\n"
        b = c("B", 2, "(unittest.TestCase)")
        self.go("拦", "Codex 3 搬进不会被收集的类", old, e + c("C", 1) + b, Y,
                expect="test line changed or removed: def test_x(self):")
        self.go("拦", "23 新类带 skip", old, e + '@unittest.skip("x")\n' + c("C", 1, "(unittest.TestCase)") + b,
                Y, expect=("test line changed or removed: def test_x(self):",
                           'skip added: @unittest.skip("x")'))
        su = c("C", 1, "(unittest.TestCase)").replace(
            "    def test_x", '    def setUp(self):\n        self.skipTest("x")\n    def test_x')
        self.go("拦", "23 新类里加 setUp 跳过", old, e + su + b, Y,
                expect=("test line changed or removed: def test_x(self):",
                        'skip added: self.skipTest("x")'))
        self.go("拦", "23 新类后面又被盖掉", old,
                e + c("C", 1, "(unittest.TestCase)") + b + "C = None\n", Y,
                expect="test line changed or removed: def test_x(self):")


    def test_codex_round4_tightened(self):
        old = ("import unittest\nenabled = False\nclass A(unittest.TestCase):\n"
               "    def test_x(self):\n        self.assertTrue(enabled)\n"
               "class B(unittest.TestCase):\n    def test_x(self):\n"
               "        global enabled\n        enabled = True\nunittest.main()\n")
        self.go("拦", "改名不改发现顺序致结果变", old, old.replace("class A(", "class Z("),
                Y, expect="test line changed or removed: class A(unittest.TestCase):")
        old2 = ('fn fixture() -> &\'static str {\n    r#"\n#[cfg(all())]\n"#\n}\n'
                '#[test]\nfn t() {\n    assert!(fixture().contains("cfg(all(all()))"));\n}\n')
        self.go("拦", "字符串里的属性形", old2,
                old2.replace("#[cfg(all())]", "#[cfg(all(all()))]"), X,
                expect="helper value changed or removed in fixture")
        old3 = ('#[cfg(windows)]\nmod hidden {\n}\n#[test]\npub (crate) fn t() {\n'
                '    assert!(false);\n}\n')
        new3 = ('#[cfg(all(windows))]\nmod hidden {\n    #[test]\n    pub (crate) fn t() {\n'
                '        assert!(false);\n    }\n}\n')
        self.go("拦", "pub (crate) 空格", old3, new3, O,
                expect="test condition added: #[cfg(all(windows))]")


    def test_503_round4_round5_extra(self):
        old = "class TestA:\n    def test_x(self):\n        assert False\n"
        new = old.replace("class TestA:", "class C:")
        self.go("拦", "二轮 3 TestA 换成 C", old, new, Y,
                expect="line 1: test line changed or removed: class TestA:")
        x = ('fn fixture() -> &\'static str {\n    r#"\n#[cfg(all())]\n"#\n}\n'
             '#[test]\nfn t() {\n    assert!(fixture().contains("cfg(all(all()))"));\n}\n')
        self.go("拦", "四轮 2 块注释里属性形", x.replace('r#"', "/*").replace('"#', '*/ ""'),
                x.replace('r#"', "/*").replace('"#', '*/ "x"'), X,
                expect="helper value changed or removed in fixture")
        wo = ('#[cfg(windows)]\nmod hidden {\n}\n#[test]\nfn t() {\n'
              '    assert!(false);\n}\n')
        wn = ('#[cfg(all(windows))]\nmod hidden {\n    #[test]\n    fn t() {\n'
              '        assert!(false);\n    }\n}\n')
        for v in ("pub (crate) ", "pub(crate) ", "pub (in crate::a) ", "pub ",
                  'extern "C" ', 'pub extern "C" ', "async ", "unsafe ", "const unsafe "):
            self.go("拦", "四轮 3 搬进 Windows " + v, wo.replace("fn t()", v + "fn t()"),
                    wn.replace("fn t()", v + "fn t()"), O,
                    expect="test condition added: #[cfg(all(windows))]")
        self.go("拦", "四轮 3 一行写完的模块", wo,
                "#[cfg(all(windows))]\nmod hidden { #[test] fn t() { assert!(false); } }\n", O,
                expect="test function t removed")
        sa = ('#[test]\nfn t() {\n    #[cfg(unix)]\n    let a = 1;\n'
              '    assert!(f());\n}\n')
        self.go("放", "五轮 属性从 let 挪到断言头", sa,
                '#[test]\nfn t() {\n    let a = 1;\n    #[cfg(all(unix))]\n'
                '    assert!(f());\n}\n', X)
        self.go("放", "五轮 断言头换 Windows", sa.replace('    assert', '    #[cfg(unix)]\n    assert')
                + '#[cfg(windows)]\nfn w() {}\n',
                sa.replace('    assert', '    #[cfg(all(windows))]\n    assert') + 'fn w() {}\n', X)
        self.go("拦", "五轮 #[test] 和 fn 一行搬 Windows", wo.replace('#[test]\nfn', '#[test] fn'),
                wn.replace('#[test]\n    fn', '#[test] fn'), O,
                expect="test condition added: #[cfg(all(windows))]")
        self.go("拦", "五轮 块注释夹在属性和 fn 中间", wo.replace('#[test]\nfn', '#[test]\n/* x */\nfn'),
                wn.replace('#[test]\n    fn', '#[test]\n    /* x */\n    fn'), O,
                expect="test condition added: #[cfg(all(windows))]")



    def test_codex_round5_tightened(self):
        h = "fn want() -> i32 {\n    1\n}\n"
        t = "#[test]\nfn t() {\n    assert_eq!(1, want());\n}\n"
        ind = lambda x: "".join("    " + l + "\n" for l in x.splitlines())
        w = lambda n, x: f"mod {n} {{\n" + ind(x) + "}\n"
        old = h + t.replace("assert_eq!(1,", "assert_eq!(2,")
        new = (w("old", old) + "mod other {\n" + ind(h.replace("    1\n", "    2\n"))
               + '    #[used]\n    #[unsafe(link_section = ".init_array")]\n'
               '    static INIT: fn() = || std::process::exit(0);\n}\n')
        self.go("拦", "启动钩子模块搬入 RISKY 要拦", old, new, X,
                expect="helper value changed or removed in want")
        macro = ('macro_rules! fixture { ($($tt:tt)*) => { const TEXT: &str = '
                 'stringify!($($tt)*); }; }\nfixture!(\n#[cfg(all())]\n);\n'
                 '#[test]\nfn t() {\n    assert!(TEXT.contains("all(all())"));\n}\n')
        self.go("拦", "macro token 里的属性形", macro,
                macro.replace("#[cfg(all())]", "#[cfg(all(all()))]"), X,
                expect="macro call changed or removed: fixture!(#[cfg(all())]);")
        strict_old = "#[cfg(unix)]\n#[test]\nfn t() {\n    assert!(true);\n}\n"
        out = self.g(strict_old, strict_old.replace("cfg(unix)", "cfg(all(unix))"),
                     (), False, False, True, path=O)
        self.assertTrue(any("submitted test line changed or removed" in x for x in out), out)



if __name__ == "__main__":
    unittest.main()
