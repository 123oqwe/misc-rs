"""#503 误拦项（#521 新做法）：照 例子-503.py 的用例写成断言，拦的写明报什么。"""
import pathlib
import runpy
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_guards_left import TOOLS, mod

X = "crates/a/tests/x.rs"
O = "crates/a/tests/os_x.rs"
Y = "tools/tests/test_x.py"
T = "#[test]\nfn t() {}\n"
U = "#[test]\nfn u() {}\n"


class Guards503Checks(unittest.TestCase):
    def setUp(self):
        self.g = mod("check_paths.py")["growth_issues"]
        self.tdd = mod("check_tdd.py")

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

    def late(self, want, name, old, new, mine=(), sc=False, add=True, expect=None):
        with self.subTest(name=name):
            r = self.tdd["_late_py"](old, new, set(mine), sc, add)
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
        doc = ('#[cfg_attr(all(), path = "a.rs", '
               'cfg_attr(docsrs, doc(cfg(feature = "old"))))]\n// cases\nmod cases;\n')
        self.go("放", "33 doc(cfg) 元数据", doc, doc.replace('feature = "old"', 'feature = "new"'), O)

    def test_503_23_moved_python_tests(self):
        c = lambda n, v, b="": (f"class {n}{b}:\n    def test_x(self):\n"
                                f"        assert f() == {v}\n\n")
        for b in ("", "(unittest.TestCase)"):
            n = "Test" if not b else ""
            old = c(n + "A", 1, b) + c(n + "B", 2, b)
            new = f"class {n}A{b}:\n    pass\n\n" + c(n + "C", 1, b) + c(n + "B", 2, b)
            self.go("放", "23 测试搬进新类 " + b, old, new, Y)
            self.go("放", "23 老类删掉 " + b, old, c(n + "C", 1, b) + c(n + "B", 2, b), Y)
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

    def test_503_new_helper_definition_forms(self):
        l = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(False)\n"
        for name, d in (("setattr", 'setattr(T, "test_a", lambda self: None)'),
                        ("exec", 'exec("T.test_a = lambda self: None")'),
                        ("update", "globals().update(T=None)"), ("调用", "f()"),
                        ("名字", "T"), ("列表", "[T]")):
            self.late("拦", "二轮2 默认值是 " + name, l,
                      l + f"def assert_valid(x={d}):\n    pass\n", sc=True, expect="assert_valid")
        for name, addition in (
                ("只许关键字默认值", 'def assert_valid(*, x=exec("1")):\n    pass\n'),
                ("装饰器", "@d\ndef assert_valid(x):\n    pass\n"),
                ("标注里调用", 'def assert_valid(x: exec("1")):\n    pass\n'),
                ("返回标注里调用", 'def assert_valid(x) -> exec("1"):\n    pass\n')):
            self.late("拦", "二轮2 " + name, l, l + addition, sc=True, expect="assert_valid")
        self.late("放", "二轮2 默认值写死带标注", l,
                  l + 'def assert_valid(x: int = 1, *, y: str = "a") -> None:\n    assert x\n', sc=True)

    def test_503_23_pytest_class_prefix_loss_blocked(self):
        old = "class TestA:\n    def test_x(self):\n        assert False\n"
        new = old.replace("class TestA:", "class C:")
        self.go("拦", "Codex pytest Test 前缀丢了", old, new, Y,
                expect="line 1: test line changed or removed: class TestA:")
        c = ("import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n"
             "        self.assertTrue(False)\n")
        self.late("拦", "Codex 新帮手默认参数有副作用", c,
                  c + "def assert_valid(x=setattr(T, \"test_a\", lambda self: None)):\n    pass\n",
                  sc=True, expect="assert_valid")

    def test_503_16_inherited_and_fake_unittest_blocked(self):
        cases = (
            ("别处的父类", "from support import SharedCase\nclass T(SharedCase):\n"),
            ("别处来的 TestCase", "from support import TestCase\nclass T(TestCase):\n"),
            ("假的 unittest", "import support as unittest\nclass T(unittest.TestCase):\n"),
            ("unittest 又被换掉",
             "import unittest\nimport support as unittest\nclass T(unittest.TestCase):\n"),
            ("多一个父类", "import unittest\nclass T(M, unittest.TestCase):\n"),
            ("带 metaclass", "import unittest\nclass T(unittest.TestCase, metaclass=M):\n"),
            ("类带装饰器", "import unittest\n@d\nclass T(unittest.TestCase):\n"),
        )
        for name, prefix in cases:
            old = prefix + "    def test_a(self):\n        self.check()\n"
            new = old + '    def test_0(self):\n        setattr(self, "switch", True)\n'
            self.late("拦", "二轮5 " + name, old, new, expect="T.test_0")

    def test_503_15_module_helpers(self):
        l = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(False)\n"
        self.late("放", "15 模块顶上新帮手 failure_message", l,
                  l + "def failure_message(code):\n    return str(code)\n", sc=True)
        self.late("放", "15 模块顶上新帮手 assert_valid", l,
                  l + "def assert_valid(v):\n    assert v\n", sc=True)
        self.late("拦", "15 类里的", l, l + "    def failure_message(self):\n        pass\n",
                  sc=True, expect="T.failure_message")
        self.late("拦", "15 类里的 assertTrue", l,
                  l + "    def assertTrue(self, x):\n        pass\n", sc=True, expect="T.assertTrue")
        for k, name in (("def setup_module():\n    pass\n", "setup_module"),
                        ("def load_tests(a, b, c):\n    return b\n", "load_tests"),
                        ("def setUpModule():\n    pass\n", "setUpModule")):
            self.late("拦", "15 " + k[:20], l, l + k, sc=True, expect=name)
        v = ("import unittest\ndef assert_valid(x):\n    assert x\n"
             "class T(unittest.TestCase):\n    def test_a(self):\n        assert_valid(False)\n")
        wrapped = v.replace("def assert_valid(x):\n    assert x",
                            "def assert_valid(x):\n    def assert_valid(x):\n        assert x")
        self.late("拦", "Codex 5 改掉已有的 assert_valid", v, wrapped,
                  {("T.", "test_a")}, True, False, expect="assert_valid")
        self.late("拦", "15 老文件从别处引入的 assert_valid 被盖掉",
                  "from h import assert_valid\n" + l,
                  "from h import assert_valid\n" + l + "def assert_valid(v):\n    pass\n",
                  sc=True, expect="assert_valid")

    def test_503_16_inherited_setter_blocked(self):
        old = ("from support import SharedCase\nclass T(SharedCase):\n"
               "    def test_a(self):\n        self.check()\n")
        new = old + '    def test_0(self):\n        setattr(self, "switch", True)\n'
        self.late("拦", "16 继承来的 setter", old, new, expect="T.test_0")

    def test_503_16_self_setattr(self):
        l = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(False)\n"
        b = lambda s: l + "    def test_b(self):\n" + "".join("        " + x + "\n" for x in s)
        self.late("放", "16 setattr(self, x)", l,
                  b(["setattr(self, 'x', 1)", "self.assertEqual(self.x, 1)"]))
        bad = (
            ("test_a", ["setattr(self, 'test_a', 1)"]),
            ("换类", ["setattr(T, 'x', 1)"]),
            ("self = T", ["self = T", "setattr(self, 'helper', 1)"]),
            ("type(self)", ["setattr(type(self), 'x', 1)"]),
            ("__class__", ["setattr(self.__class__, 'x', 1)"]),
            ("框架的 maxDiff", ["setattr(self, 'maxDiff', 1)"]),
            ("下划线", ["setattr(self, '_x', 1)"]),
            ("for self", ["for self in [T]:", "    setattr(self, 'x', 1)"]),
            ("里层参数", ["(lambda self: setattr(self, 'x', 1))(T)"]),
            ("换了 setattr", ["setattr = print", "setattr(self, 'x', 1)"]),
            ("with as self", ["with c() as self:", "    setattr(self, 'x', 1)"]),
            ("walrus", ["(self := T)", "setattr(self, 'x', 1)"]),
            ("import as self", ["import os as self", "setattr(self, 'x', 1)"]),
            ("except as self", ["try:", "    pass", "except E as self:",
                                "    setattr(self, 'x', 1)"]),
        )
        for name, s in bad:
            self.late("拦", "16 " + name, l, b(s), expect="T.test_b")
        l2 = l.replace("class T(unittest.TestCase):\n",
                       "class T(unittest.TestCase):\n    def helper(self):\n        return False\n")
        self.late("拦", "Codex 2 老文件里有的名字", l2,
                  l2 + "    def test_0(self):\n        setattr(self, 'helper', lambda: True)\n",
                  expect="T.test_0")

    def test_503_without_harmless_still_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("check_paths.py", "check_tdd.py"):
                shutil.copy2(str(TOOLS / name), str(pathlib.Path(tmp) / name))
            p = runpy.run_path(str(pathlib.Path(tmp) / "check_paths.py"))
            d = runpy.run_path(str(pathlib.Path(tmp) / "check_tdd.py"))
            old = "#[test]\n#[cfg(unix)]\n#[should_panic]\nfn t() {}\n"
            out = p["growth_issues"](old, old.replace("cfg(unix)", "cfg(all(unix))"),
                                     (), False, False, path=O)
            self.assertTrue(any("test condition added" in x for x in out), out)
            l = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(False)\n"
            out = d["_late_py"](l, l + "    def test_b(self):\n        setattr(self, 'x', 1)\n",
                                set(), False, True)
            self.assertTrue(out)


if __name__ == "__main__":
    unittest.main()
