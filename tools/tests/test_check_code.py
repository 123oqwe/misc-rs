"""自测 tools/check_code.py 的六条写代码规矩。"""
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "tools" / "check_code.py"
GIT = ["-c", "user.name=t", "-c", "user.email=t@example.com"]


def git(root, *args):
    subprocess.run(["git", *GIT, *args], cwd=root, check=True, capture_output=True, text=True)


def write(root, rel, text):
    p = pathlib.Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def make_repo(tmp):
    git(tmp, "init", "-b", "main")
    write(tmp, "README.md", "base\n")
    git(tmp, "add", "-A")
    git(tmp, "commit", "-m", "base")
    git(tmp, "checkout", "-b", "w")


def commit_change(tmp, rel, text):
    write(tmp, rel, text)
    git(tmp, "add", rel)
    git(tmp, "commit", "-m", "change")


def run_check(root, *extra):
    return subprocess.run([sys.executable, "-I", str(SCRIPT), "--base", "main", "--head", "HEAD",
                           "--root", str(root), *extra], capture_output=True, text=True)


class CheckCodeTests(unittest.TestCase):
    def test_function_length(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/src/a.rs", "fn ok() {\n" + "    let x = 1;\n" * 98 + "}\n")
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_function_length_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/src/a.rs", "fn big() {\n" + "    let x = 1;\n" * 99 + "}\n")
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("crates/a/src/a.rs:", r.stdout + r.stderr)

    def test_function_length_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            text = "// 长：每种事件一条\nfn big() {\n" + "    let x = 1;\n" * 99 + "}\n"
            commit_change(tmp, "crates/a/src/a.rs", text)
            self.assertEqual(run_check(tmp).returncode, 0)


    def test_old_long_function_only_red_when_grows(self):
        body = "fn big() {\n" + "    let x = 1;\n" * 99 + "}\n"
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            git(tmp, "checkout", "main")
            commit_change(tmp, "crates/a/src/a.rs", body)
            git(tmp, "checkout", "-b", "grow")
            write(tmp, "crates/a/src/a.rs", body.replace("}\n", "    let y = 2;\n}\n", 1))
            git(tmp, "add", "-A"); git(tmp, "commit", "-m", "grow")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_old_long_function_only_red_when_grows_2(self):
        body = "fn big() {\n" + "    let x = 1;\n" * 99 + "}\n"
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            git(tmp, "checkout", "main")
            commit_change(tmp, "crates/a/src/a.rs", body)
            git(tmp, "checkout", "-b", "other")
            commit_change(tmp, "crates/a/src/b.rs", "fn small() {}\n")
            self.assertEqual(run_check(tmp).returncode, 0)


    def test_file_length(self):
        for ext in ("rs", "py", "sh"):
            with tempfile.TemporaryDirectory() as tmp:
                make_repo(tmp)
                commit_change(tmp, f"tools/new.{ext}", "x\n" * 1001)
                self.assertEqual(run_check(tmp).returncode, 1)

    def test_file_length_2(self):
        for rel in ("docs/new.md", "docs/tasks/new.json", "tools/new.txt"):
            with tempfile.TemporaryDirectory() as tmp:
                make_repo(tmp)
                commit_change(tmp, rel, "x\n" * 1001)
                self.assertEqual(run_check(tmp).returncode, 0)

    def test_file_length_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            git(tmp, "checkout", "main")
            commit_change(tmp, "tools/old.rs", "x\n" * 1001)
            git(tmp, "checkout", "-b", "grow")
            commit_change(tmp, "tools/old.rs", "x\n" * 1002)
            self.assertEqual(run_check(tmp).returncode, 1)


    def test_line_width(self):
        for ext in ("rs", "py", "sh"):
            with tempfile.TemporaryDirectory() as tmp:
                make_repo(tmp)
                commit_change(tmp, f"tools/a.{ext}", "x" * 120 + "\n")
                self.assertEqual(run_check(tmp).returncode, 0)
            with tempfile.TemporaryDirectory() as tmp:
                make_repo(tmp)
                commit_change(tmp, f"tools/a.{ext}", "x" * 121 + "\n")
                self.assertEqual(run_check(tmp).returncode, 1)

    def test_line_width_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            git(tmp, "checkout", "main")
            commit_change(tmp, "tools/a.py", "x = \"" + "a" * 130 + "\"\n")
            git(tmp, "checkout", "-b", "edit")
            commit_change(tmp, "tools/a.py", "x = \"" + "a" * 129 + "b\"\n")
            self.assertEqual(run_check(tmp).returncode, 0)


    def test_crash_prone_in_product(self):
        for bad in ("x.unwrap()", "x.expect(\"no\")", "panic!(\"x\")", "unreachable!()"):
            with tempfile.TemporaryDirectory() as tmp:
                make_repo(tmp)
                commit_change(tmp, "crates/a/src/a.rs", f"fn f() {{\n    {bad};\n}}\n")
                self.assertEqual(run_check(tmp).returncode, 1)

    def test_crash_prone_in_product_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            text = "fn f() {\n    // 走不到：上面已经检查过\n    x.unwrap();\n}\n"
            commit_change(tmp, "crates/a/src/a.rs", text)
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_crash_prone_in_product_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            text = "#[cfg(test)]\nmod tests {\n    fn f() {\n        x.unwrap();\n    }\n}\n"
            commit_change(tmp, "crates/a/src/a.rs", text)
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_crash_prone_in_product_4(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            git(tmp, "checkout", "main")
            commit_change(tmp, "crates/a/src/a.rs", "fn f() {\n    x.unwrap();\n}\n")
            git(tmp, "checkout", "-b", "other")
            commit_change(tmp, "crates/a/src/b.rs", "fn g() {}\n")
            self.assertEqual(run_check(tmp).returncode, 0)


    def test_dropped_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/src/a.rs", "fn f() {\n    let _ = g();\n}\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_dropped_errors_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            text = "fn f() {\n    // 丢：清理失败不影响结果\n    let _ = g();\n}\n"
            commit_change(tmp, "crates/a/src/a.rs", text)
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_dropped_errors_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/a.py", "try:\n    f()\nexcept Exception:\n    pass\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_dropped_errors_4(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/a.py", "try:\n    f()\nexcept Exception:  # 丢：读不到就跳过\n    pass\n")
            self.assertEqual(run_check(tmp).returncode, 0)


    def test_test_sleep(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/tests/t.rs", "fn t() {\n    sleep(1);\n}\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_test_sleep_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/tests/t.rs", "fn t() {\n    // 等：等后台写完\n    sleep(1);\n}\n")
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_test_sleep_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/src/a.rs", "fn t() {\n    sleep(1);\n}\n")
            self.assertEqual(run_check(tmp).returncode, 0)



    def test_lifetime_and_python_functions(self):
        for head in ("fn f<'a>(x: &'a str) {\n", "fn f(x: &'static str) {\n",
                     "fn f<T: Fn(i32) -> i32>(x: T) {\n"):
            with tempfile.TemporaryDirectory() as tmp:
                make_repo(tmp)
                commit_change(tmp, "crates/a/src/a.rs", head + "    let x = 1;\n" * 99 + "}\n")
                self.assertEqual(run_check(tmp).returncode, 1)

    def test_lifetime_and_python_functions_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/a.py", "def f():\n" + "    x = 1\n" * 100)
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_lifetime_and_python_functions_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/a.py", "# 长：每种事件一条\ndef f():\n" + "    x = 1\n" * 100)
            self.assertEqual(run_check(tmp).returncode, 0)



    def test_cubic_edge_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/src/a.rs", "fn f(x: &'static str) {\n    x.unwrap();\n}\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_cubic_edge_cases_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/src/a.rs", "#[cfg(test)]\nuse std::fmt;\nfn f() {\n    x.unwrap();\n}\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_cubic_edge_cases_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/a.py", "try:\n    f()\nexcept Exception:\n    pass\n")
            git(tmp, "checkout", "-b", "edit")
            commit_change(tmp, "tools/a.py", "try:\n    f()\nexcept Exception:\n    pass  # 丢：无所谓\n")
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_cubic_edge_cases_4(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/src/a.rs", "fn f() {\n    let s = \"//\"; let _ = g();\n}\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_cubic_edge_cases_5(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/tests/t.rs", "fn t() {\n    let s = \"等：\"; sleep(1);\n}\n")
            self.assertEqual(run_check(tmp).returncode, 1)


    def test_cubic_testkit_and_py_docstrings(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/src/testkit/x.rs", "fn f() {\n    x.unwrap();\n}\n")
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_cubic_testkit_and_py_docstrings_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/src/testkit/x.rs", "fn f() {\n    sleep(1);\n}\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_cubic_testkit_and_py_docstrings_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.py", 'doc = """\nsleep(1)\n"""\n')
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_cubic_testkit_and_py_docstrings_4(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/a.py", 'doc = """\nexcept Exception:\n    pass\n"""\n')
            self.assertEqual(run_check(tmp).returncode, 0)



    def test_testkit_and_triple_quote(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/src/testkit/mod.rs", "fn f() {\n    x.unwrap();\n}\n")
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_testkit_and_triple_quote_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/src/testkit/mod.rs", "fn f() {\n    sleep(1);\n}\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_testkit_and_triple_quote_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/test_x.py", "def t():\n    \"\"\"\n    sleep(1)\n    \"\"\"\n")
            self.assertEqual(run_check(tmp).returncode, 0)



    def test_shell_rust_comments_and_macro_delims(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "echo 'sleep(1)'\n")
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_shell_rust_comments_and_macro_delims_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/src/a.rs",
                          "fn f() {\n    /* sleep(1);\n       panic!(1); { */\n    g();\n}\n")
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_shell_rust_comments_and_macro_delims_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/src/a.rs", "fn f() {\n    panic!{1};\n}\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_rust_comments_and_macro_delims_4(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/test_x.py", "def t():\n    sleep(1)\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_rust_comments_and_macro_delims_5(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "sleep(1)\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_command_after_and(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "foo && sleep 5\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_argument_after_redirection(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "sleep >/dev/null 5\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_inside_substitution_after_escaped_paren(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "echo \"$(echo \\) ; sleep 5)\"\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_wrapped_non_sleep_command_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "env echo sleep 5\n")
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_shell_sleep_path_qualified(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "/bin/sleep 5\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_quoted_command_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "\"/bin/sleep\" 5\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_option_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "sleep -- 5\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_backtick_duration(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "sleep `printf 5`\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_after_env_assignment(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "env A=1 sleep 1\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_after_case_close(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "case x in a) sleep 1;; esac\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_after_xargs(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "xargs sleep 1\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_after_redirection(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", ">log sleep 5\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_after_fd_redirection(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "2>/dev/null sleep 5\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_after_timeout_option(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh",
                          "timeout --signal=TERM 5 sleep 5\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_escaped_separator_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "printf '%s' foo\\; sleep 5\n")
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_shell_sleep_in_double_quoted_substitution(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "echo \"$(sleep 5)\"\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_in_double_quoted_backtick(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "echo \"`sleep 5`\"\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_after_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "time sleep 5\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_after_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "timeout 5 sleep 6\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_after_nohup(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "nohup sleep 5\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_after_assignment(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "A=1 sleep 5\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_after_backtick(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "echo `sleep 5`\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_after_pipeline_negation(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "! sleep 5\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_keyword_in_echo_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "echo do sleep 5\n")
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_shell_sleep_after_paren(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "(sleep 1; echo x) &\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_after_brace(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "{ sleep 1; echo x; }\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_after_else(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh",
                          "if true; then echo y; else sleep 1; fi\n")
            self.assertEqual(run_check(tmp).returncode, 1)

    def test_shell_sleep_in_quoted_parens_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "echo \"(sleep 5)\"\n")
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_shell_sleep_previous_comment_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "# 等：等后台写完\nsleep 5\n")
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_shell_sleep_in_quotes_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "echo \"sleep 5\"\n")
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_shell_sleep_in_comment_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "tools/tests/test_a.sh", "# sleep 5\n")
            self.assertEqual(run_check(tmp).returncode, 0)

    def test_shell_rust_comments_and_macro_delims_6(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit_change(tmp, "crates/a/src/a.rs",
                          "fn f() {\n    let s = r#\"panic!(1);\n    sleep(1);\"#;\n    g();\n}\n")
            self.assertEqual(run_check(tmp).returncode, 0)



    def test_extern_and_same_name_matching(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            body = "fn big() {\n" + "    let x = 1;\n" * 100 + "}\n"
            commit_change(tmp, "crates/a/src/a.rs", 'extern "C" ' + body)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1)
            self.assertIn("function too long", r.stdout + r.stderr)

    def test_extern_and_same_name_matching_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            base = ("struct A; struct B;\nimpl A {\n    fn f() {\n" + "        let x = 1;\n" * 99
                    + "    }\n}\nimpl B {\n    fn f() {\n" + "        let y = 1;\n" * 99
                    + "    }\n}\n")
            commit_change(tmp, "crates/a/src/a.rs", base)
            git(tmp, "checkout", "-b", "grow")
            grown = base.replace("        let y = 1;\n",
                                  "        let y = 1;\n        let z = 2;\n", 1)
            write(tmp, "crates/a/src/a.rs", grown)
            git(tmp, "add", "-A"); git(tmp, "commit", "-m", "grow")
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1)


    def test_self_check_and_bad_args(self):
        chk = subprocess.run(["git", "rev-parse", "--verify", "--quiet", "origin/main"],
                             cwd=ROOT, capture_output=True, text=True)
        if chk.returncode == 0:
            r = subprocess.run([sys.executable, "-I", str(SCRIPT), "--base", "origin/main", "--head", "HEAD",
                                "--root", str(ROOT)], capture_output=True, text=True)
        else:
            with tempfile.TemporaryDirectory() as tmp:
                make_repo(tmp)
                write(tmp, "tools/check_paths.py", (SCRIPT.parent / "check_paths.py").read_text(encoding="utf-8"))
                git(tmp, "add", "-A"); git(tmp, "commit", "-m", "base check_paths")
                write(tmp, "tools/check_code.py", SCRIPT.read_text(encoding="utf-8"))
                src = (ROOT / "tools/tests/test_check_code.py").read_text(encoding="utf-8")
                write(tmp, "tools/tests/test_check_code.py", src)
                git(tmp, "add", "-A"); git(tmp, "commit", "-m", "add check_code")
                r = subprocess.run([sys.executable, "-I", str(pathlib.Path(tmp) / "tools/check_code.py"),
                                    "--base", "HEAD^", "--head", "HEAD", "--root", tmp],
                                   capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r2 = subprocess.run([sys.executable, "-I", str(SCRIPT), "--base", "no-such-ref", "--head", "HEAD",
                             "--root", str(ROOT)], capture_output=True, text=True)
        self.assertEqual(r2.returncode, 2)


if __name__ == "__main__":
    unittest.main()
