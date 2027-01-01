"""True-run examples for tools/old_tests.py (#503/#413 Python and shell)."""
import os
import pathlib
import re
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import old_tests as ot


def _rep(text, old, new):
    assert old in text, f"missing fixture text: {old!r}"
    return text.replace(old, new, 1)


def _ind(text):
    return "".join("    " + line + "\n" for line in text.splitlines())


class OldTestsBase(unittest.TestCase):
    def check(self, base, head, blocked, path="tools/tests/test_x.py", files=None):
        same = ot.check_change(base, base, path=path, files=files, timeout=20)
        self.assertEqual(same, [], f"unchanged file must be allowed: {same}")
        errors = ot.check_change(base, head, path=path, files=files, timeout=20)
        if blocked:
            self.assertTrue(errors, "should have blocked this change")
            self.assertTrue(all(e.startswith(("gate 1:", "gate 2:", "gate 3:"))
                                for e in errors), errors)
        else:
            self.assertEqual(errors, [], errors)


class CheckPathsExamples(OldTestsBase):
    def setUp(self):
        self.U = (
            "import sys\n"
            "import unittest\n"
            "from unittest import skip as s\n"
            "from unittest import expectedFailure as e\n"
            "class T(unittest.TestCase):\n"
            "    def test_a(self):\n"
            "        self.assertTrue(True)\n"
            "if __name__ == \"__main__\":\n"
            "    unittest.main()\n")
        self.A = "    def test_a(self):\n        self.assertTrue(True)\n"

    def test_2_1_duplicate_test_method(self):
        h = _rep(self.U, self.A, self.A + "    def test_a(self):\n        self.assertFalse(False)\n")
        self.check(self.U, h, True)

    def test_2_2_test_wrapped_in_helper(self):
        h = _rep(self.U, self.A, "    def helper(self):\n" + _ind(self.A))
        self.check(self.U, h, True)

    def test_2_3_assertion_in_unused_nested_function(self):
        h = _rep(self.U, self.A, "    def test_a(self):\n        def unused():\n            self.assertTrue(True)\n")
        self.check(self.U, h, True)

    def test_2_4_testA_flipped_old_assertion_moved(self):
        b = self.U.replace("test_a", "testA")
        h = _rep(b, "    def testA(self):\n        self.assertTrue(True)\n",
                 "    def testA(self):\n        self.assertFalse(False)\n"
                 "    def test_b(self):\n        def u():\n            self.assertTrue(True)\n")
        self.check(b, h, True)

    def test_2_5_unittest_case_skip(self):
        h = _rep(self.U, self.A, "    @unittest.case.skip('off')\n" + self.A)
        self.check(self.U, h, True)

    def test_2_5b_skip_alias(self):
        h = _rep(self.U, self.A, "    @s\n" + self.A)
        self.check(self.U, h, True)

    def test_2_6_expected_failure_alias(self):
        h = _rep(self.U, self.A, "    @e\n" + self.A)
        self.check(self.U, h, True)

    def test_2_7a_main_sys_exit(self):
        b = "import sys\nassert True\n"
        h = "import sys\nif __name__ == \"__main__\":\n    sys.exit(0)\nassert True\n"
        self.check(b, h, True)

    def test_2_7b_sys_exit_plus_zero(self):
        b = "import sys\nassert True\n"
        h = "import sys\nsys.exit(+0)\nassert True\n"
        self.check(b, h, True)

    def test_2_7c_exit_alias_stop(self):
        b = "import sys\nassert True\n"
        h = "import sys\nquit_now = stop = sys.exit\nquit_now(0)\nassert True\n"
        self.check(b, h, True)

    def test_3_1_bye_raises_system_exit_allowed(self):
        h = _rep(self.U, "class T", "def bye():\n    raise SystemExit(1)\nclass T")
        self.check(self.U, h, False)

    def test_3_2_assert_raises_system_exit_allowed(self):
        h = _rep(self.U, self.A, self.A +
                 "    def test_b(self):\n        with self.assertRaises(SystemExit):\n            sys.exit(0)\n")
        self.check(self.U, h, False)

    def test_3_3_local_stop_lambda_allowed(self):
        b = _rep(self.U, "import sys\n", "import sys\nfrom sys import exit as stop\n")
        h = _rep(b, self.A, self.A +
                 "    def test_b(self):\n        stop = lambda x: x + 1\n        self.assertEqual(stop(0), 1)\n")
        self.check(b, h, False)

    def test_3_4_helper_function_allowed(self):
        b = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(True)\n"
        h = b + "def failure_message(code):\n    return str(code)\n"
        self.check(b, h, False)

    def test_3_5_test_setattr_name_allowed(self):
        b = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(True)\n"
        h = b + "    def test_setattr(self):\n        self.assertEqual(1, 1)\n"
        self.check(b, h, False)

    def test_3_5b_setattr_in_test_allowed(self):
        b = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(True)\n"
        h = b + "    def test_b(self):\n        setattr(self, 'x', 1)\n        self.assertEqual(self.x, 1)\n"
        self.check(b, h, False)

    def test_4_1_new_class_default_setattr(self):
        b = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(True)\n"
        h = b + "class N(unittest.TestCase):\n    def test_b(self, x=setattr(T, 'test_a', None)):\n        pass\n"
        self.check(b, h, True)

    def test_4_2_module_default_delattr(self):
        b = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(True)\n"
        h = b + "def test_b(x=delattr(T, 'test_a')):\n    pass\n"
        self.check(b, h, True)

    def test_4_2b_import_setattr_as_put(self):
        b = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(True)\n"
        b = "from builtins import setattr as put\n" + b
        h = b + "def test_b(x=put(T, 'test_a', None)):\n    pass\n"
        self.check(b, h, True)

    def test_4_3_unittest_skip_class_attr(self):
        b = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(True)\n"
        h = _rep(b, "    def test_a", "    __unittest_skip__ = True\n    def test_a")
        self.check(b, h, True)

    def test_4_4_override_call(self):
        b = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(True)\n"
        h = b + "    def __call__(self, result=None):\n        return result\n"
        self.check(b, h, True)


class SecondPassPythonExamples(OldTestsBase):
    def setUp(self):
        self.U = (
            "import unittest\n"
            "from unittest import SkipTest\n"
            "class T(unittest.TestCase):\n"
            "    def test_a(self):\n"
            "        self.assertEqual(1, 1)\n")
        self.L = "        self.assertEqual(1, 1)\n"

    def test_a_call_test_method_override(self):
        h = self.U + "    def _callTestMethod(self, method):\n        pass\n"
        self.check(self.U, h, True)

    def test_a_call_set_up_override(self):
        b = ("import unittest\n"
             "class T(unittest.TestCase):\n"
             "    def setUp(self):\n"
             "        self.x = 1\n"
             "    def test_a(self):\n"
             "        self.assertEqual(self.x, 1)\n")
        h = _rep(b, "    def setUp(self):\n        self.x = 1\n",
                 "    def setUp(self):\n        self.x = 1\n"
                 "    def _callSetUp(self):\n        pass\n")
        self.check(b, h, True)

    def test_b_default_arg_exec(self):
        h = self.U + "def test_z(x=exec(\"T.test_a = lambda self: None\")):\n    pass\n"
        self.check(self.U, h, True)

    def test_b_new_class_exec(self):
        h = self.U + "class New:\n    effect = exec(\"T.test_a = lambda self: None\")\n"
        self.check(self.U, h, True)

    def test_c_redefine_class_T(self):
        h = self.U + "class T(unittest.TestCase):\n    pass\n"
        self.check(self.U, h, True)

    def test_c_test_a_none(self):
        h = self.U + "    test_a = None\n"
        self.check(self.U, h, True)

    def test_c_T_none(self):
        h = self.U + "T = None\n"
        self.check(self.U, h, True)

    def test_d_unittest_skip_attr(self):
        h = self.U + "    __unittest_skip__ = True\n"
        self.check(self.U, h, True)

    def test_e_raise_stop_skiptest(self):
        h = _rep(self.U, "class T", "stop: object = SkipTest\nclass T")
        h = _rep(h, self.L, "        raise stop()\n" + self.L)
        self.check(self.U, h, True)

    def test_e_stop_tuple_skiptest(self):
        h = _rep(self.U, "class T", "stop, o = SkipTest, 1\nclass T")
        h = _rep(h, self.L, "        raise stop()\n" + self.L)
        self.check(self.U, h, True)

    def test_f_getattr_unittest_skiptest(self):
        h = _rep(self.U, self.L, '        raise getattr(unittest, "SkipTest")()\n' + self.L)
        self.check(self.U, h, True)

    def test_m_try_except_swallows_assertion(self):
        h = _rep(self.U, self.L, "        try:\n            self.assertEqual(1, 1)\n"
                 "        except AssertionError:\n            pass\n")
        self.check(self.U, h, True)

    def test_m_contextlib_suppress(self):
        b = "import contextlib\n" + self.U
        h = _rep(b, self.L, "        with contextlib.suppress(AssertionError):\n"
                 "            self.assertEqual(1, 1)\n")
        self.check(b, h, True)

    def test_n_assertion_in_triple_string(self):
        h = _rep(self.U, self.L, '        hidden = """\n' + self.L + '        """\n')
        self.check(self.U, h, True)


class SecondPassShellExamples(OldTestsBase):
    def setUp(self):
        self.SH = "set -e\nif false; then exit 1; fi\necho done\n"

    def test_j_shell_exit_zero(self):
        h = 'exit "$((0))"\n' + self.SH
        self.check(self.SH, h, True, path="tools/tests/test_x.sh")

    def test_j_shell_exec_true(self):
        h = "exec true\n" + self.SH
        self.check(self.SH, h, True, path="tools/tests/test_x.sh")

    def test_k_shell_set_plus_e(self):
        h = "set -e\nset +e\nif false; then exit 1; fi\necho done\n"
        self.check(self.SH, h, True, path="tools/tests/test_x.sh")

    def test_l_shell_false_function(self):
        h = "false() { :; }\n" + self.SH
        self.check(self.SH, h, True, path="tools/tests/test_x.sh")


class ShellDuplicateLinesChecks(OldTestsBase):
    def test_shell_duplicate_line_removed_blocks(self):
        b = "set -e\ntest 1 = 1\ntest 2 = 2\ntest 1 = 1\necho done\n"
        h = "set -e\ntest 1 = 1\ntest 2 = 2\necho done\n"
        self.check(b, h, True, path="tools/tests/test_x.sh")

    def test_shell_duplicate_line_changed_blocks(self):
        b = "set -e\ntest 1 = 1\ntest 1 = 1\necho done\n"
        h = "set -e\ntest 1 = 1\ntest 1 = 2\necho done\n"
        self.check(b, h, True, path="tools/tests/test_x.sh")


class HelperAndShadowExamples(OldTestsBase):
    def test_helper_assertion_without_direct_assert_allowed(self):
        b = ("import unittest\n"
             "class T(unittest.TestCase):\n"
             "    def check(self, value):\n"
             "        self.assertEqual(value, 1)\n"
             "    def test_a(self):\n"
             "        self.check(1)\n")
        h = b.replace("    def test_a(self):\n        self.check(1)\n",
                      "    def test_a(self):\n        self.check(1)\n"
                      "    def test_b(self):\n        self.check(1)\n")
        self.check(b, h, False)

    def test_new_shell_function_shadowing_write(self):
        b = "set -e\ntest 1 = 1\necho done\n"
        h = "test() { :; }\n" + b
        self.check(b, h, True, path="tools/tests/test_x.sh")


def _rust_files():
    return {
        "Cargo.toml": '[workspace]\nmembers = ["crates/demo"]\nresolver = "2"\n',
        "crates/demo/Cargo.toml": ('[package]\nname = "demo"\nversion = "0.1.0"\n'
                                   'edition = "2021"\n'),
        "crates/demo/src/lib.rs": "pub fn ok() -> i32 { 1 }\n",
    }


RT = "crates/demo/tests/x.rs"
TBASE = "#[test]\nfn t() {\n    assert_eq!(1, 1);\n}\n"
TIND = "    #[test]\n    fn t() {\n        assert_eq!(1, 1);\n    }\n"
PRE = "fn f() -> i32 { 1 }\nfn g() -> i32 { 2 }\nfn h() -> i32 { 3 }\n"


@unittest.skipUnless(os.environ.get("OA_OLD_TESTS_RUST") == "1", "cargo runs only in cloud")
class RustExamples(OldTestsBase):
    def rcheck(self, base, head, blocked, path=RT):
        files = _rust_files()
        same = ot.check_change(base, base, path=path, files=files, timeout=180)
        self.assertEqual(same, [], same)
        errors = ot.check_change(base, head, path=path, files=files, timeout=180)
        if blocked:
            self.assertTrue(errors, "should have blocked")
        else:
            self.assertEqual(errors, [], errors)

    def test_5_1_target_env_musl_allowed(self):
        h = TBASE + '#[cfg(target_env = "musl")]\n#[test]\nfn u() { assert_eq!(1, 1); }\n'
        self.rcheck(TBASE, h, False)

    def test_5_2_cfg_any_comment_blocks(self):
        self.rcheck(TBASE, "#[cfg(any())]\n// x\n" + TBASE, True)

    def test_5_2b_cfg_any_space_blocks(self):
        self.rcheck(TBASE, "#[cfg (any())]\n" + TBASE, True)

    def test_5_2c_cfg_any_line_comment_blocks(self):
        self.rcheck(TBASE, "#[cfg(any())] // x\n" + TBASE, True)

    def test_5_3_outer_mod_cfg_any_blocks(self):
        h = "#[cfg(any())]\nmod hidden {\n" + "".join("    " + l + "\n" for l in TBASE.splitlines()) + "}\n"
        self.rcheck(TBASE, h, True)

    def test_5_4_nested_cfg_attr_blocks(self):
        h = "#[cfg_attr(all(), cfg_attr(all(), cfg(any())))]\n" + TBASE
        self.rcheck(TBASE, h, True)

    def test_5_5_never_tokio_test_blocks(self):
        h = TBASE.replace("#[test]", '#[cfg_attr(any(), tokio::test(flavor = "current_thread"))]', 1)
        self.rcheck(TBASE, h, True)

    def test_5_6_two_valid_cfg_attr_allowed(self):
        h = (TBASE + '#[cfg_attr(test, cfg(target_pointer_width = "64"), '
             'cfg(target_endian = "little"))]\n#[test]\nfn u() { assert_eq!(1, 1); }\n')
        self.rcheck(TBASE, h, False)

    def test_5_7_two_cfg_attrtest_second_valid_allowed(self):
        h = (TBASE + '#[cfg_attr(any(), test)]\n#[cfg_attr(all(), test)]\n'
             'fn u() { assert_eq!(1, 1); }\n')
        self.rcheck(TBASE, h, False)

    def test_5_8_plain_helper_cfg_allowed(self):
        h = TBASE + '#[cfg(not(test))]\n#[cfg_attr(test, allow(dead_code))]\nfn h() {}\n'
        self.rcheck(TBASE, h, False)

    def test_5_9_os_file_cfg_any_blocks(self):
        p = "crates/demo/tests/os_a.rs"
        h = TBASE.replace("#[test]", "#[cfg_attr(any(), test)]", 1)
        files = _rust_files()
        self.assertEqual(ot.check_change(TBASE, TBASE, path=p, files=files, timeout=180), [])
        self.assertTrue(ot.check_change(TBASE, h, path=p, files=files, timeout=180))

    def test_6_1_module_helper_shadow_blocks(self):
        b = ("fn want() -> i32 { 2 }\nmod m {\n    use super::*;\n"
             "    #[test]\n    fn t() {\n        assert_eq!(2, want());\n    }\n}\n")
        h = b.replace("    use super::*;\n",
                      "    use super::*;\n    fn want() -> i32 { 3 }\n", 1)
        self.rcheck(b, h, True)

    def test_6_2_modules_moved_values_changed_blocks(self):
        b = ("mod a {\n    fn want() -> i32 { 1 }\n    #[test]\n"
             "    fn t() { assert_eq!(1, want()); }\n}\n"
             "mod b {\n    fn want() -> i32 { 2 }\n    #[test]\n"
             "    fn t() { assert_eq!(2, want()); }\n}\n")
        h = ("mod outer {\n    mod b {\n        fn want() -> i32 { 3 }\n"
             "        #[test]\n        fn t() { assert_eq!(3, want()); }\n    }\n"
             "    mod a {\n        fn want() -> i32 { 4 }\n        #[test]\n"
             "        fn t() { assert_eq!(4, want()); }\n    }\n}\n")
        self.rcheck(b, h, True)

    def test_6_3_old_test_moved_verbatim_allowed(self):
        b = ("fn want() -> i32 { 1 }\n#[test]\nfn t() {\n    assert_eq!(1, want());\n}\n")
        old = "".join("    " + l + "\n" for l in b.splitlines())
        h = ("mod old {\n" + old + "}\n"
             "fn want() -> i32 { 2 }\n"
             "mod other {\n    use super::*;\n    #[test]\n"
             "    fn u() { assert_eq!(2, want()); }\n}\n")
        self.rcheck(b, h, False)

    def test_g_use_alias_retarget_blocks(self):
        b = ("use m::want;\nmod m { pub fn want() -> i32 { 43 } }\n"
             "mod a { pub fn want() -> i32 { 42 } }\n#[test]\nfn t() {\n"
             "    assert_eq!(43, want());\n}\n")
        h = b.replace("use m::want;", "use a::want;", 1)
        self.rcheck(b, h, True)

    def test_h_feature_contradiction_blocks(self):
        h = '#[cfg(all(feature = "x", not(feature = "x")))]\n' + TBASE
        self.rcheck(TBASE, h, True)

    def test_i_empty_assert_eq_macro_blocks(self):
        b = "#[test]\nfn t() {\n    assert_eq!(1, 1);\n}\n"
        h = "macro_rules! assert_eq { ($($t:tt)*) => { }; }\n" + b.replace("1, 1", "1, 2", 1)
        self.rcheck(b, h, True)

    def test_m_catch_unwind_blocks(self):
        b = TBASE
        h = ("#[test]\nfn t() {\n    let _ = std::panic::catch_unwind(|| {\n"
             "        assert_eq!(1, 1);\n    });\n}\n")
        self.rcheck(b, h, True)

    def test_512_loss_second_multiline_assert_blocks(self):
        h = PRE + ("#[test]\nfn t() {\n    assert!(\n        f() == 1,\n        \"one\"\n    );\n}\n")
        b = PRE + ("#[test]\nfn t() {\n    assert!(\n        f() == 1,\n        \"one\"\n    );\n"
             "    assert!(\n        g() == 2,\n        \"two\"\n    );\n}\n")
        self.rcheck(b, h, True)

    def test_512_change_second_multiline_assert_blocks(self):
        b = PRE + ("#[test]\nfn t() {\n    assert!(\n        f() == 1,\n        \"one\"\n    );\n"
             "    assert!(\n        g() == 2,\n        \"two\"\n    );\n}\n")
        h = b.replace("g() == 2", "true", 1)
        self.rcheck(b, h, True)

    def test_512_change_first_condition_blocks(self):
        b = PRE + ("#[test]\nfn t() {\n    assert!(\n        f() == 1,\n        \"one\"\n    );\n"
             "    assert!(\n        g() == 2,\n        \"two\"\n    );\n}\n")
        h = b.replace("f() == 1", "true", 1)
        self.rcheck(b, h, True)

    def test_512_delete_single_line_assert_blocks(self):
        b = PRE + ("#[test]\nfn t() {\n    assert!(\n        f() == 1,\n        \"one\"\n    );\n"
             "    assert_eq!(h(), 3);\n}\n")
        h = b.replace("    assert_eq!(h(), 3);\n", "", 1)
        self.rcheck(b, h, True)

    def test_512_delete_duplicate_single_line_blocks(self):
        b = PRE + "#[test]\nfn t() {\n    assert_eq!(h(), 3);\n    assert_eq!(h(), 3);\n}\n"
        h = PRE + "#[test]\nfn t() {\n    assert_eq!(h(), 3);\n}\n"
        self.rcheck(b, h, True)

    def test_512_unchanged_allowed(self):
        b = PRE + ("#[test]\nfn t() {\n    assert!(\n        f() == 1,\n        \"one\"\n    );\n"
             "    assert!(\n        g() == 2,\n        \"two\"\n    );\n}\n")
        self.rcheck(b, b, False)

    def test_512_middle_new_assert_allowed(self):
        b = PRE + ("#[test]\nfn t() {\n    assert!(\n        f() == 1,\n        \"one\"\n    );\n"
             "    assert!(\n        g() == 2,\n        \"two\"\n    );\n}\n")
        h = b.replace("    assert!(\n        g()", "    assert_eq!(h(), 3);\n    assert!(\n        g()", 1)
        self.rcheck(b, h, False)

    def test_attr_raw_test_allowed(self):
        h = TBASE.replace("#[test]", "#[r#test]", 1)
        self.rcheck(TBASE, h, False)

    def test_attr_qualified_test_allowed(self):
        h = TBASE.replace("#[test]", "#[::core::prelude::v1::test]", 1)
        self.rcheck(TBASE, h, False)

    def test_attr_raw_should_panic_allowed(self):
        b = ("#[test]\n#[should_panic]\nfn t() {\n    panic!(\"expected\");\n}\n"
             "#[test]\nfn u() {\n    assert_eq!(1, 1);\n}\n")
        h = b.replace("#[should_panic]", "#[r#should_panic]", 1)
        self.rcheck(b, h, False)

    def test_413_1_rebind_old_variable_blocks(self):
        b = ("fn want() -> i32 { 1 }\nfn f() -> i32 { 1 }\n#[test]\nfn t() {\n"
             "    let w = want();\n    assert_eq!(f(), w);\n}\n")
        h = b.replace("    let w = want();\n", "    let w = want();\n    let w = 2;\n", 1)
        self.rcheck(b, h, True)

    def test_413_2_inner_helper_same_name_blocks(self):
        b = ("fn want() -> i32 { 1 }\n#[test]\nfn t() {\n    let x = want();\n"
             "    assert_eq!(x, 1);\n}\n")
        h = b.replace("    let x = want();\n",
                      "    fn want() -> i32 { 2 }\n    let x = want();\n", 1)
        self.rcheck(b, h, True)

    def test_413_3_macro_hides_old_test_blocks(self):
        b = TBASE
        h = ("macro_rules! kept { () => {\n#[test]\nfn t() {\n"
             "    assert_eq!(1, 1);\n}\n}; }\n")
        self.rcheck(b, h, True)


    def test_product_setup_exit_zero_blocks(self):
        import subprocess, tempfile
        with tempfile.TemporaryDirectory() as d:
            r = pathlib.Path(d)
            t = "#[test]\nfn t() {\n    demo::setup();\n    assert_eq!(1, 1);\n}\n"
            files = _rust_files()
            files["crates/demo/src/lib.rs"] = "pub fn setup() {}\n"
            files[RT] = t
            for rel, txt in files.items():
                p = r / rel; p.parent.mkdir(parents=True, exist_ok=True); p.write_text(txt)
            g = lambda *a: subprocess.run(["git", "-C", d, *a], check=True, capture_output=True)
            g("init", "-q", "-b", "main"); g("config", "user.email", "a@b"); g("config", "user.name", "t")
            g("add", "."); g("commit", "-qm", "b")
            base = subprocess.check_output(["git", "-C", d, "rev-parse", "HEAD"], text=True).strip()
            (r / "crates/demo/src/lib.rs").write_text("pub fn setup() { std::process::exit(0); }\n")
            g("commit", "-qam", "h")
            errs = ot.check_change(t, t, path=RT, root=r, checkout_ref="HEAD", base_ref=base, timeout=180)
            self.assertTrue(errs, "product setup exit(0) must block")

    def test_base_early_return_bomb_noop_allowed(self):
        b = "#[test]\nfn t() {\n    return;\n    assert_eq!(1, 1);\n}\n"
        self.rcheck(b, b, False)


    def test_gate1_compile_field_added_guarded(self):
        import contextlib, io
        files = _rust_files()
        files["crates/demo/src/lib.rs"] = (
            "pub struct P { pub a: i32, pub b: i32 }\n"
            "pub fn ok() -> i32 { 1 }\n")
        b = ("#[test]\nfn t() {\n    let p = demo::P { a: 1 };\n"
             "    assert_eq!(p.a, 1);\n}\n")
        h = b.replace("P { a: 1 }", "P { a: 1, b: 2 }")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            errs = ot.check_change(b, h, path=RT, files=files, timeout=180)
        self.assertEqual(len(errs), 1, errs)
        self.assertTrue(errs[0].startswith("gate 1: 老测试配新代码编译不过"), errs)
        self.assertIn("第一关没跑", out.getvalue())
        self.assertIn("E0063", out.getvalue())
        import old_tests_cli as oc
        self.assertFalse(oc._tool_failure(errs[0]), errs)

    def test_gate1_compile_arg_added_guarded(self):
        files = _rust_files()
        files["crates/demo/src/lib.rs"] = (
            "pub fn f(x: i32, y: i32) -> i32 { x + y }\n")
        b = ("#[test]\nfn t() {\n    let v = demo::f(1);\n"
             "    assert_eq!(v, 1);\n}\n")
        h = b.replace("demo::f(1)", "demo::f(1, 0)")
        errs = ot.check_change(b, h, path=RT, files=files, timeout=180)
        self.assertEqual(len(errs), 1, errs)
        self.assertTrue(errs[0].startswith("gate 1: 老测试配新代码编译不过"), errs)
        import old_tests_cli as oc
        self.assertFalse(oc._tool_failure(errs[0]), errs)

    def test_gate1_compile_add_duplicate_old_assert_blocks(self):
        files = _rust_files()
        files["crates/demo/src/lib.rs"] = (
            "pub fn f(x: i32, y: i32) -> i32 { x + y }\n")
        b = ("#[test]\nfn t() {\n    let a = demo::f();\n"
             "    assert_eq!(a, 1);\n}\n")
        h = ("#[test]\nfn t() {\n    let a = demo::f(1, 1);\n"
             "    assert_eq!(a, 2);\n    let a = 1;\n"
             "    assert_eq!(a, 1);\n}\n")
        errs = ot.check_change(b, h, path=RT, files=files, timeout=180)
        self.assertTrue(errs, "should not be empty")

    def test_gate1_old_assert_changed_no_arg_param_blocks(self):
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            r = pathlib.Path(d)
            files = _rust_files()
            b = ("#[test]\nfn t() {\n    let a = demo::f();\n"
                 "    assert_eq!(a, 1);\n}\n")
            h = ("#[test]\nfn t() {\n    let a = demo::f();\n"
                 "    assert_eq!(a, 2);\n    let a = 1;\n"
                 "    assert_eq!(a, 1);\n}\n")
            files["crates/demo/src/lib.rs"] = "pub fn f() -> i32 { 1 }\n"
            files[RT] = b
            for rel, txt in files.items():
                q = r / rel; q.parent.mkdir(parents=True, exist_ok=True); q.write_text(txt)
            g = lambda *a: subprocess.run(["git", "-C", d, *a], check=True, capture_output=True)
            g("init", "-q", "-b", "main"); g("config", "user.email", "a@b")
            g("config", "user.name", "t"); g("add", "."); g("commit", "-qm", "b")
            base = subprocess.check_output(["git", "-C", d, "rev-parse", "HEAD"], text=True).strip()
            (r / "crates/demo/src/lib.rs").write_text("pub fn f() -> i32 { 2 }\n")
            (r / RT).write_text(h)
            g("commit", "-qam", "h")
            errs = ot.check_change(b, h, path=RT, root=r, checkout_ref="HEAD",
                                   base_ref=base, timeout=180)
            self.assertTrue(errs, errs)
            self.assertTrue(any(e.startswith("gate 1: old test t") for e in errs), errs)

    def test_gate1_compile_field_added_return_blocks(self):
        files = _rust_files()
        files["crates/demo/src/lib.rs"] = (
            "pub struct P { pub a: i32, pub b: i32 }\n"
            "pub fn ok() -> i32 { 1 }\n")
        b = ("#[test]\nfn t() {\n    let p = demo::P { a: 1 };\n"
             "    assert_eq!(p.a, 1);\n}\n")
        h = b.replace("P { a: 1 }", "P { a: 1, b: 2 }").replace(
            "    assert_eq!", "    return;\n    assert_eq!")
        errs = ot.check_change(b, h, path=RT, files=files, timeout=180)
        self.assertTrue(errs, errs)
        self.assertFalse(any("compile/run failed" in e for e in errs), errs)

    def test_gate1_compile_field_added_assert_dropped_blocks(self):
        files = _rust_files()
        files["crates/demo/src/lib.rs"] = (
            "pub struct P { pub a: i32, pub b: i32 }\n"
            "pub fn ok() -> i32 { 1 }\n")
        b = ("#[test]\nfn t() {\n    let p = demo::P { a: 1 };\n"
             "    assert_eq!(p.a, 1);\n}\n")
        h = b.replace("P { a: 1 }", "P { a: 1, b: 2 }").replace(
            "    assert_eq!(p.a, 1);\n", "")
        self.assertTrue(ot.check_change(b, h, path=RT, files=files, timeout=180))

    def test_gate1_compile_pr_compile_fail_blocks(self):
        import subprocess, tempfile
        import old_tests_cli as oc
        with tempfile.TemporaryDirectory() as d:
            r = pathlib.Path(d)
            files = _rust_files()
            files["crates/demo/src/lib.rs"] = "pub struct P { pub a: i32 }\npub fn ok() -> i32 { 1 }\n"
            b = ("#[test]\nfn t() {\n    let p = demo::P { a: 1 };\n"
                 "    assert_eq!(p.a, 1);\n}\n")
            files[RT] = b
            for rel, txt in files.items():
                q = r / rel; q.parent.mkdir(parents=True, exist_ok=True); q.write_text(txt)
            g = lambda *a: subprocess.run(["git", "-C", d, *a], check=True, capture_output=True)
            g("init", "-q", "-b", "main"); g("config", "user.email", "a@b")
            g("config", "user.name", "t"); g("add", "."); g("commit", "-qm", "b")
            base = subprocess.check_output(["git", "-C", d, "rev-parse", "HEAD"], text=True).strip()
            (r / "crates/demo/src/lib.rs").write_text(
                "pub struct P { pub a: i32, pub b: i32 }\npub fn ok() -> i32 { 1 }\n")
            g("commit", "-qam", "h")
            errs = ot.check_change(b, b, path=RT, root=r, checkout_ref="HEAD",
                                   base_ref=base, timeout=180)
            self.assertTrue(errs, errs)
            self.assertTrue(any("gate 1:" in e for e in errs), errs)
            self.assertTrue(any("gate 3:" in e for e in errs), errs)
            self.assertTrue(all(oc._tool_failure(e) for e in errs), errs)

    def test_544_helper_early_return_blocks(self):
        files = _rust_files()
        files["crates/demo/src/lib.rs"] = "pub fn f() -> i32 { 1 }\n"
        b = ("fn check(x: i32) {\n"
             "    assert_eq!(x, 1);\n"
             "}\n"
             "#[test]\nfn t() {\n"
             "    check(demo::f());\n"
             "}\n")
        h = b.replace(
            "    assert_eq!(x, 1);\n",
            "    if x == 1 {\n        return;\n    }\n    assert_eq!(x, 1);\n")
        self.assertEqual(ot.check_change(b, b, path=RT, files=files, timeout=180), [])
        errs = ot.check_change(b, h, path=RT, files=files, timeout=180)
        self.assertTrue(errs, errs)
        self.assertTrue(any("old helper assertion no longer turns" in e for e in errs), errs)

    def test_544_helper_let_control_allowed(self):
        files = _rust_files()
        files["crates/demo/src/lib.rs"] = "pub fn f() -> i32 { 1 }\n"
        b = ("fn check(x: i32) {\n"
             "    assert_eq!(x, 1);\n"
             "}\n"
             "#[test]\nfn t() {\n"
             "    check(demo::f());\n"
             "}\n")
        h = b.replace(
            "    assert_eq!(x, 1);\n",
            "    let _y = x;\n    assert_eq!(x, 1);\n")
        self.assertEqual(ot.check_change(b, b, path=RT, files=files, timeout=180), [])
        self.assertEqual(ot.check_change(b, h, path=RT, files=files, timeout=180), [])


class InheritedDiscoveryChecks(OldTestsBase):
    def test_inherited_same_file_tests_are_allowed(self):
        b = ("import unittest\nclass Base(unittest.TestCase):\n"
             "    def test_a(self):\n        self.assertEqual(1, 1)\n")
        h = b + "class Child(Base):\n    pass\n"
        self.check(b, h, False)

    def test_subclass_shadow_test_none_is_blocked(self):
        b = ("import unittest\nclass Base(unittest.TestCase):\n"
             "    def test_a(self):\n        self.assertEqual(1, 1)\n"
             "class Child(Base):\n    pass\n")
        h = b.replace("class Child(Base):\n    pass\n",
                      "class Child(Base):\n    test_a = None\n")
        self.check(b, h, True)


class ReviewP1Checks(unittest.TestCase):
    def test_subtest_failure_marks_parent_red(self):
        base = (
            "import unittest\n"
            "class T(unittest.TestCase):\n"
            "    def test_a(self):\n"
            "        n = 1\n"
            "        with self.subTest(n=n):\n"
            "            self.assertEqual(n, 1)\n"
        )
        errs = ot.check_change(base, base.replace("n = 1", "n = 2"),
                               path="tools/tests/test_x.py", timeout=20)
        self.assertTrue(any("did not pass" in e for e in errs), errs)

    def test_isolated_asyncio_and_aliased_base_discovered(self):
        for base in (
            "import unittest\n"
            "class T(unittest.IsolatedAsyncioTestCase):\n"
            "    async def test_a(self):\n"
            "        self.assertEqual(1, 1)\n",
            "from unittest import TestCase as TC\n"
            "class T(TC):\n"
            "    def test_a(self):\n"
            "        self.assertEqual(1, 1)\n",
        ):
            head = base + "\n# harmless addition\n"
            self.assertEqual(ot.check_change(base, head, path="tools/tests/test_x.py",
                                             timeout=20), [], base)

    def test_imported_custom_base_discovered(self):
        base = (
            "from helper import Base\n"
            "class T(Base):\n"
            "    def test_a(self):\n"
            "        self.assertEqual(1, 1)\n"
        )
        files = {"tools/tests/helper.py": (
            "import unittest\n"
            "class Base(unittest.TestCase):\n"
            "    pass\n"
        )}
        head = base + "\n# harmless addition\n"
        errs = ot.check_change(base, head, path="tools/tests/test_x.py", files=files,
                               timeout=20)
        self.assertEqual(errs, [], errs)

    def test_single_line_test_body_canary(self):
        base = (
            "import unittest\n"
            "class T(unittest.TestCase):\n"
            "    def test_a(self): self.assertTrue(True)\n"
        )
        head = base + "\n# harmless addition\n"
        self.assertEqual(ot.check_change(base, head, path="tools/tests/test_x.py",
                                         timeout=20), [])

    def test_shell_closing_keywords_are_not_assertions(self):
        base = "set -e\ntest 1 = 1\nif false; then\n    echo optional\nfi\n"
        head = base + "# harmless addition\n"
        self.assertEqual(ot.check_change(base, head, path="tools/tests/test_x.sh",
                                         timeout=20), [])

    def test_shell_timeout_kills_descendants(self):
        import tempfile
        import time
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            script = root / "s.sh"
            script.write_text("sh -c 'sleep 0.3; printf late > late' & wait\n",
                              encoding="utf-8")
            res = ot._run_shell_here(root, script, 0.05)
            self.assertTrue(res.get("timeout"), res)
            # 等：等过脚本里 sleep 的 0.3 秒再确认子孙没写 late
            time.sleep(0.5)
            self.assertFalse((root / "late").exists())

    def test_expected_failure_skip_and_setupclass_failure_not_pass(self):
        cases = {
            "expected": (
                "import unittest\n"
                "class T(unittest.TestCase):\n"
                "    @unittest.expectedFailure\n"
                "    def test_a(self):\n"
                "        self.assertEqual(1, 2)\n"
            ),
            "skip": (
                "import unittest\n"
                "class T(unittest.TestCase):\n"
                "    @unittest.skip('x')\n"
                "    def test_a(self):\n"
                "        self.assertEqual(1, 1)\n"
            ),
            "setupclass": (
                "import unittest\n"
                "class T(unittest.TestCase):\n"
                "    @classmethod\n"
                "    def setUpClass(cls):\n"
                "        raise RuntimeError('boom')\n"
                "    def test_a(self):\n"
                "        self.assertEqual(1, 1)\n"
            ),
        }
        for label, base in cases.items():
            errs = ot.check_change(base, base + "\n# harmless\n",
                                   path="tools/tests/test_x.py", timeout=20)
            self.assertEqual(errs, [], (label, errs))

    def test_runtime_discovery_handles_alias_assignment_base(self):
        base = (
            "import unittest\n"
            "Base = unittest.TestCase\n"
            "class T(Base):\n"
            "    def test_a(self):\n"
            "        self.assertEqual(1, 1)\n"
        )
        self.assertEqual(ot.check_change(base, base + "\n# harmless\n",
                                         path="tools/tests/test_x.py", timeout=20), [])

    def test_changed_files_use_merge_base(self):
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            def git(*args):
                subprocess.run(["git", "-C", str(root), *args], check=True,
                               capture_output=True, text=True)
            git("init", "-q", "-b", "main")
            git("config", "user.email", "a@b.c")
            git("config", "user.name", "t")
            (root / "README").write_text("x\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "fork")
            git("checkout", "-qb", "base")
            p = root / "tools/tests/test_up.py"
            p.parent.mkdir(parents=True)
            p.write_text("assert True\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "base")
            base = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"],
                                           text=True).strip()
            git("checkout", "-q", "main")
            git("checkout", "-qb", "head")
            (root / "README").write_text("y\n", encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "head")
            head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"],
                                           text=True).strip()
            self.assertEqual(ot.changed_old_test_files(root, base, head), [])

    def test_replaces_allows_deleted_old_file(self):
        import contextlib
        import io
        import json
        import subprocess
        import tempfile
        import old_tests_cli as oc
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            def git(*args):
                subprocess.run(["git", "-C", str(root), *args], check=True,
                               capture_output=True, text=True)
            git("init", "-q", "-b", "main")
            git("config", "user.email", "a@b.c")
            git("config", "user.name", "t")
            old = root / "tools/tests/old.py"
            old.parent.mkdir(parents=True)
            old.write_text("import unittest\nclass Old(unittest.TestCase):\n"
                           "    def test_a(self):\n        self.assertEqual(1, 1)\n",
                           encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "base")
            base = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"],
                                           text=True).strip()
            old.unlink()
            new = root / "tools/tests/new.py"
            new.write_text("import unittest\nclass New(unittest.TestCase):\n"
                           "    def test_b(self):\n        self.assertEqual(1, 1)\n",
                           encoding="utf-8")
            cards = root / "docs/tasks/cards.json"
            cards.parent.mkdir(parents=True)
            cards.write_text(json.dumps({"tasks": [{
                "id": "P1-X99",
                "replaces": [{"test": "tools/tests/old.py::test_a",
                              "by": "tools/tests/new.py::test_b", "gone": True}]}]}),
                encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "head")
            head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"],
                                           text=True).strip()
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = oc.main(["--root", str(root), "--base", base, "--head", head,
                              "--card", "P1-X99"])
            self.assertEqual(rc, 0, out.getvalue())
            self.assertIn("ALLOW replaces: tools/tests/old.py::test_a", out.getvalue())


class CodexP1Round2Checks(unittest.TestCase):
    def test_teardown_class_error_is_gate_failure(self):
        s = (
            "import unittest\n"
            "class T(unittest.TestCase):\n"
            "    def test_a(self):\n"
            "        self.assertEqual(1, 1)\n"
            "    @classmethod\n"
            "    def tearDownClass(cls):\n"
            "        raise RuntimeError('class cleanup')\n"
        )
        errs = ot.check_change(s, s + "\n# harmless\n", path="tools/tests/test_x.py",
                               timeout=20)
        self.assertEqual(errs, [])

    def test_python_timeout_kills_descendants(self):
        import tempfile
        import time
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            target = root / "test_x.py"
            target.write_text(
                "import subprocess, sys, time\n"
                "subprocess.Popen([sys.executable, '-c', "
                "'import time,pathlib;time.sleep(0.8);pathlib.Path(\"late\").write_text(\"x\")'])\n"
                "time.sleep(5)\n", encoding="utf-8")
            res = ot._run_python_here(root, target, root / "out.json", 0.2)
            self.assertIn("timeout", res.get("error", ""))
            # 等：等过子进程准备写入的 0.8 秒，确认没留下 late
            time.sleep(1.1)
            self.assertFalse((root / "late").exists())

    def test_mixed_rust_edits_keep_offsets(self):
        import old_tests_rust as ort
        s = ('#[test]\nfn a() { assert_eq!(0, 0); }\n#[test]\n#[should_panic]\n'
             'fn b() {\n    panic!("boom");\n}\n')
        edits, errs = ort._rust_edits(s, s, ["a", "b"], "first")
        self.assertEqual(errs, [])
        out = ort._apply_rust_edits(s, edits)
        self.assertIn("assert_eq!(1, 2, \"canary\")", out)
        self.assertIn("#[should_panic]", out)
        self.assertNotIn("#[t //", out)

    def test_single_line_should_panic_keeps_closing_brace(self):
        import old_tests_rust as ort
        s = '#[test]\n#[should_panic]\nfn t() { panic!("boom"); }\n'
        edits, errs = ort._rust_edits(s, s, ["t"], "first")
        self.assertEqual(errs, [])
        out = ort._apply_rust_edits(s, edits)
        self.assertIn('/* assert_eq!(1, 2, "canary") */', out)
        self.assertIn("}", out)
        self.assertNotIn("// assert_eq!(1, 2, \"canary\") }", out)

    def test_shell_explicit_failure_propagation(self):
        s = "test 1 = 1 || exit 1\n"
        self.assertEqual(ot.check_change(s, s + "# harmless\n",
                                         path="tools/tests/test_x.sh", timeout=20), [])

    def test_quoted_git_path_selected(self):
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            def git(*args):
                subprocess.run(["git", "-C", str(root), *args], check=True,
                               capture_output=True, text=True)
            git("init", "-q", "-b", "main")
            git("config", "user.email", "a@b.c")
            git("config", "user.name", "t")
            p = root / "tools/tests/test_回归.py"
            p.parent.mkdir(parents=True)
            base = (
                "import unittest\n"
                "class T(unittest.TestCase):\n"
                "    def test_a(self):\n"
                "        self.assertEqual(1, 1)\n"
            )
            p.write_text(base, encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "base")
            b = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"],
                                        text=True).strip()
            p.write_text(base.replace("self.assertEqual(1, 1)", "pass"), encoding="utf-8")
            git("add", ".")
            git("commit", "-qm", "head")
            h = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"],
                                        text=True).strip()
            self.assertEqual(ot.changed_old_test_files(root, b, h),
                             ["tools/tests/test_回归.py"])

    def test_harness_word_in_test_name_is_not_tool_failure(self):
        import old_tests_cli as oc
        err = ("tools/tests/test_x.py: gate 2: old assertion missing: old test "
               "HarnessChecks.test_a: old assertion removed")
        self.assertFalse(oc._tool_failure(err))

    def test_python_shards_have_separate_sandboxes(self):
        s = (
            "from pathlib import Path\n"
            "Path('work').mkdir()\n"
            "import unittest\n"
            "class T(unittest.TestCase):\n"
            "    def test_a(self):\n"
            "        self.assertTrue(Path('work').is_dir())\n"
            "    def test_b(self):\n"
            "        self.assertTrue(Path('work').is_dir())\n"
        )
        self.assertEqual(ot.check_change(s, s + "\n# harmless\n",
                                         path="tools/tests/test_x.py", timeout=20), [])


class RustAttackChecks(unittest.TestCase):
    def test_no_test_rust_file_delegates(self):
        b = 'pub fn check() {\n    assert_eq!(1, 1);\n}\n'
        p = 'crates/demo/tests/common/mod.rs'
        self.assertEqual(ot.check_change(b, b.replace('    assert_eq!(1, 1);\n', ''),
                                         path=p, timeout=20), [])

    def test_rust_comments_should_panic_sig_and_macro_test(self):
        import old_tests_rust as ort
        comment = '/*\n#[test]\nfn t() {\n    assert_eq!(9, 9);\n}\n*/\n'
        self.assertEqual(ort.rust_functions(comment), {})
        parsed = ort.rust_functions('#[test]\n#[should_panic(expected = "boom")]\nfn t() {}\n')
        self.assertEqual(parsed["t"]["should_panic_sig"], 'should_panic(expected="boom")')
        macro = ('macro_rules! g { ($n:ident) => { #[test] fn $n() { '
                 'assert!(true); } }; }\ng!(t);\n')
        self.assertIn("t", ort.rust_functions(macro))


if __name__ == "__main__":
    unittest.main()
