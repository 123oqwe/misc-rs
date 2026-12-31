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


if __name__ == "__main__":
    unittest.main()
