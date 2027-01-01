"""#473 剩下的 break.py 6 条：先红后绿回归用例。"""
import ast
import contextlib
import io
import json
import os
import pathlib
import runpy
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
GIT = ["-c", "user.name=t", "-c", "user.email=t@example.com"]


def break_module():
    return runpy.run_path(str(TOOLS / "break.py"))


def write(root, rel, text):
    p = pathlib.Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def git_repo(root, *args):
    return subprocess.run(["git", *GIT, *args], cwd=root, capture_output=True, text=True)


def script_repo(tmp, trusted, manifest_challenges, card=None, check_extra=None, head_extra=None):
    root = pathlib.Path(tmp) / "r"
    root.mkdir()
    git_repo(str(root), "init", "-b", "main")
    card = card or {
        "id": "P1-X77", "owns": ["product.py", "product2.py"], "tests": [],
        "cases": [{"name": "x", "kind": "err"}], "green_cmd": "true",
    }
    write(root, "docs/tasks/cards.json", json.dumps({"tasks": [card]}, ensure_ascii=False))
    write(root, "docs/tasks/_p15-challenges.json",
          json.dumps({"challenges": {card["id"]: trusted}}, ensure_ascii=False))
    write(root, "product.py", 'VALUE = "ok"\n')
    write(root, "product2.py", 'OK = True\n')
    git_repo(str(root), "add", ".")
    git_repo(str(root), "commit", "-m", "base")
    base = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
    write(root, "feature.txt", "new\n")
    for rel, text in (head_extra or {}).items():
        write(root, rel, text)
    git_repo(str(root), "add", ".")
    git_repo(str(root), "commit", "-m", "head")
    head = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
    p1 = ('--- a/product.py\n+++ b/product.py\n@@ -1 +1 @@\n'
          '-VALUE = "ok"\n+VALUE = "bad"\n')
    p2 = ('--- a/product2.py\n+++ b/product2.py\n@@ -1 +1 @@\n'
          '-OK = True\n+OK = False\n')
    rej = p1.replace("bad", "worse")
    bad = ('--- a/product.py\n+++ b/product.py\n@@ -1 +1 @@\n'
           '-VALUE = "ok"\n+VALUE = "bad2"\n')
    check_json = {
        "card": card["id"], "base": base, "head": head,
        "patches": [
            {"id": "p1", "file": "product.py", "line": 1, "cases": ["x"],
             "assertion": "product must say ok", "patch": "chk/p1.patch"},
            {"id": "p2", "file": "product2.py", "line": 1, "cases": ["x"],
             "assertion": "product2 must say ok", "patch": "chk/p2.patch"},
            {"id": "rej", "file": "product.py", "line": 1, "reject": True, "cases": ["x"],
             "assertion": "product must say ok", "patch": "chk/rej.patch"},
        ],
        "challenges": manifest_challenges,
    }
    write(root, "check.json", json.dumps(check_json, ensure_ascii=False))
    write(root, "chk/p1.patch", p1)
    write(root, "chk/p2.patch", p2)
    write(root, "chk/rej.patch", rej)
    write(root, "chk/bad.patch", bad)
    for rel, text in (check_extra or {}).items():
        write(root, rel, text)
    git_repo(str(root), "checkout", "-b", f"check/{card['id']}")
    git_repo(str(root), "add", ".")
    git_repo(str(root), "commit", "-m", "check")
    check = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
    return str(root), base, head, check


class BreakLeftChecks(unittest.TestCase):
    def test_trial_entry_matches_catches_only(self):
        b = break_module()
        m = b["_trial_entry_matches"]
        self.assertTrue(m({"kind": "hidden", "catches": "x"}, {"id": "a", "catches": "x"}))
        self.assertFalse(m({"kind": "hidden", "catches": "x", "id": "case_one"}, {"id": "case_one"}))
        self.assertFalse(m({"kind": "pair", "case": "case_one"}, {"id": "case_one", "catches": "y"}))
        self.assertTrue(m({"kind": "pair", "case": "case_one"}, {"id": "case_one"}))

    def test_new_tests_checked_and_blanked_without_runner_keyword(self):
        b = break_module()
        script = ("#!/bin/bash\necho hi\n"
                  "if grep -q bad2 product.py; then echo 'challenge went red'; exit 1; fi\n"
                  "echo 'did 1 row'\n")
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x"}]
        challenge = {"id": "ch_new", "when": "pr", "catches": "x", "cases": ["x"],
                     "script": "chk/ch.sh", "bad": "chk/bad.patch",
                     "red_says": "challenge went red", "new_tests": ["chk/test_new.py"]}
        test_src = ("import unittest\nclass T(unittest.TestCase):\n"
                    "    def test_a(self):\n        self.assertTrue(True)\n")
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = script_repo(
                tmp, trusted, [challenge], check_extra={"chk/ch.sh": script, "chk/test_new.py": test_src})
            self.assertTrue(b["_script_new_tests_ok"](
                b"echo hi\n", [], challenge, root, check, head))
            missing = dict(challenge, new_tests=["chk/missing.py"])
            self.assertFalse(b["_script_new_tests_ok"](
                b"echo hi\n", [], missing, root, check, head))
            self.assertTrue(b["_script_new_tests_ok"](
                b"echo hi\n", [], {"script": "chk/x.sh"}, root, check, head))
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o.json"))
            joined = "\n".join(errors)
            self.assertIn("never runs chk/test_new.py", joined, errors)

    def test_blank_py_before_decorator_and_backslash_suite(self):
        blank = break_module()["_blank_test"]
        samples = {
            "deco": ("def test_deco():\n    @staticmethod\n    def helper():\n"
                     "        return 1\n    assert helper() == 1\n", "test_deco"),
            "backslash": ("def test_bs(): \\\n    assert True\n", "test_bs"),
            "comment_bs": ("def test_comment():\n    # note \\" + "\n"
                           + "    assert True\n", "test_comment"),
            "normal": ("def test_ok():\n    assert 1 == 1\n", "test_ok"),
        }
        for name, (src, fn_name) in samples.items():
            with self.subTest(name=name):
                out = blank("test_x.py", src.encode("utf-8"))
                ast.parse(out.decode("utf-8"))
                ns = {}
                exec(compile(out, "<blank>", "exec"), ns)
                with self.assertRaises(SystemExit):
                    ns[fn_name]()

    def test_blank_rust_avoids_unreachable_and_rejects_compile_error(self):
        b = break_module()
        src = b'#[test]\nfn test_x() {\n    assert_eq!(1, 1);\n}\n'
        out = b["_blank_test"]("t.rs", src)
        self.assertIn(b"std::process::exit(101)", out)
        self.assertIn(b"black_box", out)
        self.assertNotIn(b'#[test]\nfn test_x() {\n    std::process::exit(101);', out)
        script = ("#!/bin/bash\n# cargo test\necho hi\n"
                  "if grep -q 'std::process::exit(101)' chk/test_new.rs; then\n"
                  "  echo 'error[E0001]: simulated blank compile error'; exit 1\nfi\n"
                  "if grep -q bad2 product.py; then echo 'challenge went red'; exit 1; fi\n"
                  "echo 'did 1 row'\n")
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x"}]
        challenge = {"id": "ch_rs", "when": "pr", "catches": "x", "cases": ["x"],
                     "script": "chk/ch.sh", "bad": "chk/bad.patch",
                     "red_says": "challenge went red", "new_tests": ["check/test_new.rs"],
                     "files": ["check/test_new.rs"]}
        rs = "#[test]\nfn test_new() {\n    assert_eq!(1, 1);\n}\n"
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = script_repo(
                tmp, trusted, [challenge], check_extra={"chk/ch.sh": script, "check/test_new.rs": rs})
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o.json"))
            joined = "\n".join(errors)
            self.assertIn("did not compile", joined, errors)
            self.assertNotIn("never runs check/test_new.rs", joined, errors)

    def test_bad_patch_file_rejects_crate_docs(self):
        b = break_module()
        card = {"id": "P15-D36", "kind": "tests",
                "owns": ["tools/trial/script/src/main.rs"],
                "edits": ["tools/tests/test_checks.py"],
                "tests": ["crates/agent-gateway/tests/ui/test_walk.py"],
                "fixtures": ["tests/data/demo/"]}
        for p in ("crates/agent-kernel/AGENTS.md", "crates/a/README.md", "README.md"):
            self.assertFalse(b["_is_bad_patch_file"](p, card), p)
        self.assertTrue(b["_is_bad_patch_file"]("crates/agent-runner/src/lib.rs", card))
        self.assertTrue(b["_is_bad_patch_file"]("crates/agent-std/prompts/system.md", card))

    def test_baseline_result_names_failed_tests_before_tail(self):
        b = break_module()
        lines = ["FAIL: test_alpha", "Error: boom"] + [f"warning: noise {i}" for i in range(1, 70)]
        out = b["_CmdOutput"]("\n".join(lines), "\n".join(lines))
        rec = b["_baseline_result"](1, out, False, "h" * 40)
        text = "\n".join(b["_baseline_failure_lines"]("正确基线：", rec))
        self.assertIn("test_alpha", text)
        self.assertEqual(len(rec["output_tail"].splitlines()), 40)
        ok = b["_baseline_result"](0, b["_CmdOutput"]("all good", "all good"), False, "h" * 40)
        self.assertEqual(b["_baseline_failure_lines"]("正确基线：", ok), [])


class ShellPipeChecks(unittest.TestCase):
    def _verify(self, command):
        b = break_module()
        meta = {"base": "b", "head": "h", "check": "c"}
        outcomes = {
            "base": "b", "head": "h", "check": "c", "selected": ["p1"],
            "baseline": {"status": "ok", "exit": 0, "commit": "h"},
            "results": [{"id": "p1", "commit": "h", "patch_applied": True,
                         "compiled": True, "command": command, "exit": 1,
                         "command_exit": 1, "status": "caught",
                         "failed_cases": ["x"], "failed_messages": {"x": "must"}}],
        }
        return b["verify_outcomes"](["p1"], meta, outcomes, "h",
                                    {"p1": {"cases": ["x"], "assertion": "must"}})

    def _green(self, command):
        b = break_module()
        card = {"id": "P1-X77", "owns": ["product.py", "product2.py"], "tests": [],
                "cases": [{"name": "x", "kind": "err"}], "green_cmd": command}
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = script_repo(tmp, [], [], card=card)
            return b["run_round"](root, "P1-X77", base, head, check,
                                  str(pathlib.Path(tmp) / "o.json"))

    def test_shell_pipe_blocks_outcomes_and_green_cmd(self):
        controls = ["echo hi", "a || b", "echo 'a|b'", 'echo "a|b"']
        for cmd in controls:
            with self.subTest(cmd=cmd):
                errs = self._verify(cmd)
                self.assertFalse(any("命令经过管道" in e for e in errs), errs)
                errs = self._green(cmd)
                self.assertFalse(any("green_cmd 经过管道" in e for e in errs), errs)
        errs = self._verify("echo hi | cat")
        self.assertTrue(any("p1: 命令经过管道，退出码不可信" in e for e in errs), errs)
        errs = self._green("true | false")
        self.assertTrue(any("green_cmd 经过管道，退出码不可信" in e for e in errs), errs)


class SafeRelChecks(unittest.TestCase):
    def _stage(self, ch):
        return break_module()["_script_stage_paths"](ch)[2]

    def test_safe_rel_rejects_absolute_and_parent_paths(self):
        bad_scripts = ["/tmp/x.sh", "check/../x.sh", "../x.sh"]
        for script in bad_scripts:
            with self.subTest(script=script):
                self.assertEqual(self._stage({"script": script, "files": []}), "脚本路径不对")
        for files in (["/tmp/a.txt"], ["../a.txt"], ["check/../a.txt"]):
            with self.subTest(files=files):
                self.assertTrue(self._stage({"script": "check/a.sh", "files": files}).startswith(
                    "随附文件路径不对"))
        for ch in ({"script": "check/a.sh", "files": []},
                   {"script": "check/a..b.sh", "files": ["check/a..b.txt"]}):
            with self.subTest(ch=ch):
                self.assertEqual(self._stage(ch), "")


if __name__ == "__main__":
    unittest.main()
