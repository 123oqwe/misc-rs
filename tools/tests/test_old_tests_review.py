"""Codex 第三轮 P1 回归用例（#512）。"""
import pathlib
import sys
import tempfile
import time
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import old_tests as ot
import old_tests_rust as ort


class CodexRound3Checks(unittest.TestCase):
    def test_inherited_methods_dedupe_canaries(self):
        s = ("import unittest\nclass T(unittest.TestCase):\n"
             "    def test_a(self): self.assertTrue(True)\nclass U(T):\n    pass\n")
        self.assertEqual(ot.check_change(s, s + "\n# harmless\n",
                                         path="tools/tests/test_x.py", timeout=20), [])

    def test_rust_fallback_canary_inside_single_line_function(self):
        s = 'fn check() { assert!(true); }\n#[test]\nfn t() { check(); }\n'
        edits, errs = ort._rust_edits(s, s, ["t"], "first")
        self.assertEqual(errs, [])
        out = ort._apply_rust_edits(s, edits)
        self.assertIn('fn t() { assert_eq!(1, 2, "canary");', out)
        self.assertNotIn("#[test]\nassert_eq!", out)

    def test_rust_runner_timeout_kills_descendants(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            script = ("import subprocess, sys\n"
                      "subprocess.Popen([sys.executable, '-c', "
                      "'import time,pathlib;time.sleep(0.6);pathlib.Path(\"late\").write_text(\"x\")'])\n"
                      "import time; time.sleep(5)\n")
            rc, _out, _err, timed = ort._run_capture(
                [sys.executable, "-c", script], root, 0.2)
            self.assertTrue(timed, rc)
            # 等：等过子进程准备写入的 0.6 秒，确认没留下 late
            time.sleep(0.9)
            self.assertFalse((root / "late").exists())

    def test_rust_attrs_with_comments_ie_same_line_and_multiline(self):
        cases = [
            ("#[test] // regression coverage\nfn u() { assert!(true); }\n", "u"),
            ("#[test] /* block */\nfn u() { assert!(true); }\n", "u"),
            ("#[test] #[should_panic]\nfn u() { panic!(); }\n", "u"),
            ("#[cfg_attr(any(),\n  test\n)]\nfn u() { assert!(true); }\n", "u"),
        ]
        for src, name in cases:
            self.assertEqual(ort.rust_test_names(src), [name], src)

    def test_rust_outcome_uses_changed_module_qualified_name(self):
        cases = {"a::t": True, "z::t": False}
        self.assertIs(ort._case_for(cases, "t", "crates/demo/tests/suite/z.rs"), False)
        self.assertIs(ort._case_for(cases, "t", "crates/demo/tests/suite/a.rs"), True)

    def test_shell_quoted_data_and_comments_not_commands(self):
        s = "set -e\ntest 'a;helper x' = 'a;helper x'\n"
        self.assertNotIn("helper", ot._shell_command_words(s))
        self.assertEqual(ot.check_change(s, s + "helper() { :; }\n",
                                         path="tools/tests/test_x.sh", timeout=20), [])
        s2 = 'set -e\ntest "a|helper" = "a|helper" # comment ;helper\n'
        self.assertNotIn("helper", ot._shell_command_words(s2))

    def test_rust_condition_canary_under_same_condition(self):
        base = ('fn f() -> bool { true }\n#[test]\nfn t() {\n'
                '    assert_eq!(1, 1);\n    assert!(f());\n'
                '    assert_eq!(2, 2);\n}\n')
        wraps = [
            '#[cfg(windows)] assert!(f());',
            '#[cfg(windows)]\n    assert!(f());',
            '#[cfg(any())] assert!(f());',
            '#[cfg(feature = "x")] assert!(f());',
            'if false {\n        assert!(f());\n    }',
            'if cfg!(windows) {\n        assert!(f());\n    }',
            'for _ in 0..0 {\n        assert!(f());\n    }',
            'match 0 {\n        1 => {\n            assert!(f());\n        }\n'
            '        _ => {}\n    }',
            'let _ = || {\n        assert!(f());\n    };',
            '#[cfg(windows)] {\n        assert!(f());\n    }',
        ]
        for rep in wraps:
            head = base.replace('    assert!(f());', '    ' + rep)
            extras = ort._rust_condition_extras(base, head, ["t"])
            self.assertEqual(len(extras), 1, rep)
            edits, errs = ort._rust_edits(head, base, ["t"], "first")
            self.assertEqual(errs, [], rep)
            out = ort._apply_rust_edits(head, [("assert", extras[0][2])])
            self.assertIn('{ assert_eq!(1, 2, "canary"); assert!(f()) }', out, rep)


class CodexRound4Checks(unittest.TestCase):
    def test_rust_module_prefix_from_declaration(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            suite = root / "crates/demo/tests/suite"
            suite.mkdir(parents=True)
            (suite / "main.rs").write_text('#[path="shared0.rs"]\nmod checks;\n', encoding="utf-8")
            (suite / "shared0.rs").write_text("#[test]\nfn t() { assert_eq!(0, 0); }\n",
                                              encoding="utf-8")
            path = "crates/demo/tests/suite/shared0.rs"
            self.assertEqual(ort._rust_module_prefix(path, root), "checks")
            self.assertIs(ort._case_for({"checks::t": True}, "t", path, root), True)

    def test_python_multiline_with_canary_before_statement(self):
        s = ("import unittest\nclass T(unittest.TestCase):\n"
             "    def test_a(self):\n        with (\n"
             "            self.assertRaises(ValueError)\n        ):\n"
             "            raise ValueError('boom')\n"
             "if __name__ == \"__main__\": unittest.main()\n")
        self.assertEqual(ot.check_change(s, s + "\n# harmless\n",
                                         path="tools/tests/test_x.py", timeout=20), [])

    def test_shell_conditional_assertion_bomb(self):
        s = "if ! test 1 = 1; then\n    exit 1\nfi\n"
        self.assertEqual(ot.check_change(s, s + "\n# harmless\n",
                                         path="tools/tests/test_x.sh", timeout=20), [])

    def test_python_script_runs_once(self):
        s = "from pathlib import Path\nPath('work').mkdir()\nassert 1 == 1\n"
        self.assertEqual(ot.check_change(s, s + "\n# harmless\n",
                                         path="tools/tests/test_x.py", timeout=20), [])

    def test_rust_support_field_addition_allowed(self):
        b = "pub struct P { pub a: i32 }\npub fn make() -> P {\n    P { a: 1 }\n}\n"
        h = ("pub struct P { pub a: i32, pub b: i32 }\npub fn make() -> P {\n"
             "    P { a: 1, b: 2 }\n}\n")
        self.assertEqual(ot.check_change(b, h, path="crates/demo/tests/common/mod.rs",
                                         timeout=20), [])

    def test_python_mro_inherited_test(self):
        b = ("import unittest\nclass Left:\n    def test_a(self):\n"
             "        self.assertEqual(1, 1)\nclass Right:\n    def test_a(self):\n"
             "        self.assertEqual(11, 11)\n"
             "class T(Left, Right, unittest.TestCase):\n    pass\n")
        self.assertEqual(ot.check_change(b, b + "\n# harmless\n",
                                         path="tools/tests/test_x.py", timeout=20), [])

    def test_rust_literal_whitespace_not_normalized_away(self):
        b = ('fn preserve(s: &str) -> &str { s }\n#[test]\nfn t() {\n'
             '    assert_eq!(preserve("hello world"), "hello world");\n}\n')
        h = b.replace("hello world", "helloworld")
        nb = ort._rust_assertion_nodes(b, ort.rust_functions(b)["t"])[0]["norm"]
        nh = ort._rust_assertion_nodes(h, ort.rust_functions(h)["t"])[0]["norm"]
        self.assertIn('"hello world"', nb)
        self.assertNotEqual(nb, nh)

    def test_symlink_target_rejected_before_write(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            victim = root / "victim.txt"
            victim.write_text("keep", encoding="utf-8")
            rel = pathlib.Path("tools/tests/test_x.py")
            target = root / rel
            target.parent.mkdir(parents=True)
            target.symlink_to(victim)
            with self.assertRaises(RuntimeError):
                ot._prepare_sandbox(root, None, rel, "import unittest\n")
            self.assertEqual(victim.read_text(encoding="utf-8"), "keep")


if __name__ == "__main__":
    unittest.main()
