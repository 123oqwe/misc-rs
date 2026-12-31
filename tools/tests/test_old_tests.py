"""True-run examples for tools/old_tests.py (#503/#413 Python and shell)."""
import pathlib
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


if __name__ == "__main__":
    unittest.main()
