"""Codex 第三轮 P1 回归用例（#512）。"""
import pathlib
import re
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


class FinalFixChecks(unittest.TestCase):
    def test_helper_unchanged_skips_round(self):
        import contextlib, io
        b = ("import unittest\nclass T(unittest.TestCase):\n"
             "    def _chk(self, x):\n        self.assertEqual(x, 1)\n"
             "    def test_a(self):\n        self._chk(1)\n")
        h = b.replace("self.assertEqual(x, 1)", "self.assertEqual(x, 1)  # note")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            errs = ot.check_change(b, h, path="tools/tests/test_x.py", timeout=20)
        self.assertEqual(errs, [])
        self.assertIn("帮手没动，跳过帮手那轮", out.getvalue())

    def test_python_helper_pr_run_failure_reports(self):
        b = ("import unittest\nclass T(unittest.TestCase):\n"
             "    def _chk(self, x):\n        self.assertEqual(x, 1)\n"
             "    def test_a(self):\n        self._chk(1)\n")
        h = b.replace("        self.assertEqual", "        log = x\n        self.assertEqual")
        orig = ot._run_py_passes
        for mode in ("err", "raise"):
            with self.subTest(mode=mode):
                shards = [{"total": 1, "discovered": ["T.test_a"],
                           "outcomes": {"T.test_a": "fail"},
                           "failed": ["T.test_a"], "error": ""}]
                shards += [{"total": 1, "discovered": [], "outcomes": {}, "failed": [],
                            "error": ""}] * 3
                def fake(root, ref, files, path, passes, timeout):
                    if passes[0][0] == "helper_old":
                        return {"helper_old": shards}, []
                    if mode == "err":
                        return {}, ["gate 1: sandbox failed: boom"]
                    raise RuntimeError("boom")
                ot._run_py_passes = fake
                try:
                    errs = ot._py_helper_round(b, h, "tools/tests/test_x.py", {}, 20,
                                               None, None, None)
                finally:
                    ot._run_py_passes = orig
                self.assertTrue(any("PR helper run failed" in e for e in errs), errs)

    def test_rust_helper_unchanged_comparison(self):
        b = "fn check(x: i32) {\n    assert_eq!(x, 1);\n}\n#[test]\nfn t() { check(1); }\n"
        self.assertTrue(ort._rust_helpers_unchanged(b, b.replace("assert_eq!(x, 1);", "assert_eq!(x, 1); // c")))
        self.assertFalse(ort._rust_helpers_unchanged(b, b.replace("x, 1", "x, 2")))
        self.assertFalse(ort._rust_helpers_unchanged(
            b, b + "mod m {\n    fn check(x: i32) { assert_eq!(x, 1); }\n}\n"))

    def test_control_plan_targets_only_failed_test(self):
        plan = ot._control_plan([
            "gate 1: old test T.test_a did not pass on new code",
            "gate 2: first bomb did not turn T.test_b red (pass)",
            "gate 2: last bomb did not turn T.test_c red (pass)"])
        self.assertEqual(plan["gate1"], {"T.test_a"})
        self.assertEqual(plan["bombs"]["first"], {"T.test_b"})
        self.assertEqual(plan["bombs"]["last"], {"T.test_c"})
        self.assertFalse(plan["fallback"])
        self.assertTrue(ot._control_plan(["gate 1: suite error: boom"])["fallback"])

    def test_py_selected_filter_runs_only_named_test(self):
        s = ("import unittest\nclass T(unittest.TestCase):\n"
             "    def test_a(self):\n        self.fail('a')\n"
             "    def test_b(self):\n        self.assertTrue(True)\n")
        res, err = ot._run_py_passes(None, None, {}, "tools/tests/test_x.py",
                                     [("gate1", s, ["T.test_b"])], 20)
        self.assertEqual(err, [])
        merged, shard_errs = ot._finish_py_shards(res["gate1"])
        self.assertEqual(shard_errs, [])
        self.assertEqual(merged["discovered"], ["T.test_b"])
        self.assertEqual(merged["outcomes"], {"T.test_b": "pass"})

    def test_nextest_config_symlink_rejected_before_write(self):
        for kind in ("file", "dir"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as d:
                root = pathlib.Path(d)
                victim = root / "victim.toml"
                victim.write_text('marker = "keep-0"\n', encoding="utf-8")
                cfg = root / ".config" / "nextest.toml"
                if kind == "file":
                    cfg.parent.mkdir(parents=True)
                    cfg.symlink_to(victim)
                else:
                    real = root / "real"
                    real.mkdir()
                    (root / ".config").symlink_to(real)
                with self.assertRaises(RuntimeError):
                    ort._ensure_ci_config(root)
                self.assertEqual(victim.read_text(encoding="utf-8"), 'marker = "keep-0"\n')

    def test_python_nonzero_exit_after_result_rejected(self):
        b = ("import unittest\nclass T(unittest.TestCase):\n"
             "    def test_a(self):\n        self.assertTrue(True)\n")
        h = b + "import atexit, os\natexit.register(os._exit, 3)\n"
        errs = ot.check_change(b, h, path="tools/tests/test_x.py", timeout=20)
        self.assertTrue(errs, errs)

    def test_python_existing_failure_comment_only_allowed(self):
        b = ("import unittest\nclass T(unittest.TestCase):\n"
             "    def test_a(self):\n        self.fail('x')\n")
        self.assertEqual(ot.check_change(b, b + "\n# harmless\n",
                                         path="tools/tests/test_x.py", timeout=20), [])

    def test_tool_failure_ignores_quoted_shell_source(self):
        import old_tests_cli as oc
        bad = ("tools/tests/test_x.sh: gate 2: old shell assertion removed or moved: "
               "line 2: test \"timeout after\" = \"timeout after\"")
        self.assertFalse(oc._tool_failure(bad))
        self.assertTrue(oc._tool_failure("gate 1: timeout after 0.5s"))

    def test_tool_failure_infra_markers_block_with_label(self):
        import old_tests_cli as oc
        for msg in ("gate 1: python not available", "gate 1: sh not found",
                    "gate 1: cargo not available", "gate 1: git worktree add failed: x",
                    "gate 1: list JSON bad: x"):
            self.assertTrue(oc._tool_failure(msg), msg)
        polite = ("gate 1: 老测试配新代码编译不过，第 2、3 关照跑了；"
                  "要人看过老测试的改动再贴 test-change-ok（crates/demo/tests/x.rs E0063）")
        self.assertFalse(oc._tool_failure(polite))
        self.assertIsNone(ot._soft_error_key(polite))

    def test_python_binary_stdout_allowed(self):
        b = ("import unittest\nclass T(unittest.TestCase):\n"
             "    def test_a(self):\n        self.assertTrue(True)\n")
        h = b + ("    def test_binary(self):\n        import os\n"
                 "        os.write(1, bytes.fromhex('ff'))\n"
                 "        self.assertTrue(True)\n")
        self.assertEqual(ot.check_change(b, h, path="tools/tests/test_x.py", timeout=20), [])

    def test_rust_gate1_timeout_blocks(self):
        import os
        import old_tests_cli as oc
        with tempfile.TemporaryDirectory() as d:
            cargo = pathlib.Path(d) / "cargo"
            cargo.write_text("#!/bin/sh\nsleep 5\n", encoding="utf-8")
            cargo.chmod(0o755)
            old_path = os.environ["PATH"]
            os.environ["PATH"] = d + os.pathsep + old_path
            try:
                files = {
                    "Cargo.toml": '[workspace]\nmembers = ["crates/demo"]\nresolver = "2"\n',
                    "crates/demo/Cargo.toml": ('[package]\nname = "demo"\n'
                                               'version = "0.1.0"\nedition = "2021"\n'),
                    "crates/demo/src/lib.rs": "pub fn ok() -> i32 { 1 }\n",
                }
                b = "#[test]\nfn t() {\n    assert_eq!(1, 1);\n}\n"
                errs = ot.check_change(b, b + "\n// x\n", path="crates/demo/tests/x.rs",
                                       files=files, timeout=0.3)
            finally:
                os.environ["PATH"] = old_path
            self.assertTrue(errs)
            self.assertTrue(any("timeout" in e for e in errs), errs)
            self.assertTrue(all(oc._tool_failure(e) for e in errs), errs)

    def test_toml_headers_with_comments_quotes_kept_valid(self):
        import tomllib
        cases = [
            '[profile.ci] # CI configuration\nfail-fast = false\n'
            '[profile.ci.junit]\npath = "junit.xml"\n',
            '[ "profile" . "ci" ] # spaced\nslow-timeout = { period = "30s" }\n'
            '[profile.ci.junit] # junit\n',
        ]
        for text in cases:
            with tempfile.TemporaryDirectory() as d:
                root = pathlib.Path(d)
                cfg = root / ".config/nextest.toml"
                cfg.parent.mkdir(parents=True)
                cfg.write_text(text, encoding="utf-8")
                ort._ensure_ci_config(root)
                data = tomllib.loads(cfg.read_text(encoding="utf-8"))
                self.assertFalse(data["profile"]["ci"]["fail-fast"])
                self.assertEqual(data["profile"]["ci"]["junit"]["path"], "junit.xml")





class NextestConfigChecks(unittest.TestCase):
    def test_existing_ci_profile_gets_fail_fast_false(self):
        import tempfile
        import old_tests_rust as ort
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            cfg = root / ".config" / "nextest.toml"
            cfg.parent.mkdir(parents=True)
            cfg.write_text('[profile.ci]\nslow-timeout = { period = "30s" }\n'
                           '[profile.ci.junit]\npath = "junit.xml"\n')
            ort._ensure_ci_config(root)
            text = cfg.read_text()
            self.assertIn("fail-fast = false", text)
            self.assertIn("slow-timeout", text)
            self.assertEqual(text.count('path = "junit.xml"'), 1)

    def test_missing_ci_profile_is_created(self):
        import tempfile
        import old_tests_rust as ort
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            ort._ensure_ci_config(root)
            text = (root / ".config" / "nextest.toml").read_text()
            self.assertIn("[profile.ci]\nfail-fast = false", text)
            self.assertIn('[profile.ci.junit]\npath = "junit.xml"', text)


class CiSplitChecks(unittest.TestCase):
    def test_old_tests_split_run_fetch_judge_without_token_on_run(self):
        ci = (pathlib.Path(__file__).resolve().parents[2] / ".github/workflows/ci.yml").read_text(
            encoding="utf-8")
        blocks = re.split(r"(?m)^(?=  [a-z0-9-]+:\s*$)", ci)
        mutants = next(x for x in blocks if x.startswith("  mutants:"))
        steps = re.split(r"(?m)^      - name: ", mutants)
        run_step = next(x for x in steps if x.startswith("old tests still bite (run)\n"))
        fetch = next(x for x in steps if x.startswith("pr body\n"))
        judge = next(x for x in steps if x.startswith("old tests still bite (judge)\n"))
        self.assertNotIn("GH_TOKEN", run_step)
        self.assertNotIn("github.token", run_step)
        self.assertNotIn("OA_TIMELINE_JSON", run_step)
        self.assertNotIn("OA_COMMENTS_JSON", run_step)
        self.assertIn("old_tests_cli.py", run_step)
        self.assertIn("--report", run_step)
        self.assertIn("GH_TOKEN: ${{ github.token }}", fetch)
        self.assertIn("timeline", fetch)
        self.assertIn("comments", fetch)
        self.assertNotIn("GH_TOKEN", judge)
        self.assertNotIn("github.token", judge)
        self.assertIn("OA_TIMELINE_JSON", judge)
        self.assertIn("OA_COMMENTS_JSON", judge)
        self.assertIn("--judge", judge)
        self.assertLess(mutants.index("old tests still bite (run)"), mutants.index("pr body\n"))
        self.assertLess(mutants.index("pr body\n"), mutants.index("old tests still bite (judge)"))



class PinnedConstantStillRunsBombs(unittest.TestCase):
    def test_pinned_constant_change_still_runs_four_gates(self):
        base = (
            "import unittest\n\n"
            "PINNED = 'old'\n\n"
            "class T(unittest.TestCase):\n"
            "    def test_ok(self):\n"
            "        try:\n"
            "            self.assertEqual(1, 1)\n"
            "        except AssertionError:\n"
            "            pass\n\n"
            "if __name__ == '__main__':\n"
            "    unittest.main()\n"
        )
        head = base.replace("PINNED = 'old'", "PINNED = 'new'")
        errs = ot.check_change(base, head, path="tools/tests/test_x.py", timeout=20)
        self.assertEqual(errs, [])


class RustTargetScopeChecks(unittest.TestCase):
    def test_workspace_member_outside_crates(self):
        import tempfile
        import old_tests_rust as ort
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            (root / "Cargo.toml").write_text(
                '[workspace]\nmembers = ["tests/consumer"]\nresolver = "2"\n',
                encoding="utf-8")
            pkg = root / "tests/consumer"
            pkg.mkdir(parents=True)
            (pkg / "Cargo.toml").write_text(
                '[package]\nname = "consumer-check"\nversion = "0.1.0"\n'
                'edition = "2021"\n', encoding="utf-8")
            self.assertEqual(ort.rust_package_target(root, "tests/consumer/tests/consumer.rs"),
                             ("consumer-check", "consumer"))

    def test_full_target_sources_reconcile_sibling_modules(self):
        import tempfile
        import old_tests_rust as ort
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            suite = root / "crates/demo/tests/suite"
            suite.mkdir(parents=True)
            (suite / "main.rs").write_text("mod left;\nmod right;\n", encoding="utf-8")
            left = "#[test]\nfn left_0() { assert!(true); }\n"
            (suite / "left.rs").write_text(left, encoding="utf-8")
            (suite / "right.rs").write_text(
                "#[test]\nfn right_0() { assert!(true); }\n", encoding="utf-8")
            path = "crates/demo/tests/suite/left.rs"
            known = ort._rust_target_known(root, path, suite / "left.rs", left)
            self.assertIn("left::left_0", known)
            self.assertIn("right::right_0", known)
            self.assertEqual(ort._rust_missing_names({"left::left_0", "right::right_0"},
                                                     known), [])

    def test_path_attribute_module_name_is_used(self):
        import tempfile
        import old_tests_rust as ort
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            tdir = root / "crates/demo/tests/suite"
            tdir.mkdir(parents=True)
            (tdir / "main.rs").write_text('#[path = "p.rs"]\nmod renamed;\n',
                                           encoding="utf-8")
            p = tdir / "p.rs"
            p.write_text("#[test]\nfn probe_child() { assert!(true); }\n",
                         encoding="utf-8")
            known = ort._rust_target_known(root, "crates/demo/tests/suite/p.rs", p,
                                           p.read_text(encoding="utf-8"))
            self.assertIn("renamed::probe_child", known)


class ShardBalanceChecks(unittest.TestCase):
    def test_four_shards_split_individual_tests_evenly(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            target = root / "test_x.py"
            body = ["import unittest", "class A(unittest.TestCase):"]
            body += [f"    def test_a{i}(self): pass" for i in range(4)]
            body += ["class B(unittest.TestCase):"]
            body += [f"    def test_b{i}(self): pass" for i in range(4)]
            body += ["if __name__ == '__main__':", "    unittest.main()", ""]
            target.write_text("\n".join(body), encoding="utf-8")
            counts = []
            seen = []
            for shard in range(4):
                out = root / f"r{shard}.json"
                res = ot._run_python_here(root, target, out, 20, shard, 4)
                counts.append(len(res.get("discovered", [])))
                seen.extend(res.get("discovered", []))
            self.assertEqual(counts, [2, 2, 2, 2])
            self.assertEqual(len(seen), 8)
            self.assertEqual(len(set(seen)), 8)

if __name__ == "__main__":
    unittest.main()
