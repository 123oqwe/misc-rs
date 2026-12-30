"""写代码规矩、出卡印规矩和 check_code 名单/CI 接线的自测。"""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
PLAN = ROOT / "tools" / "plan.py"
CHECK = ROOT / "tools" / "check_code.py"
BASELINE = "docs/proposals/p15/12-coding-baseline.json"
GIT = ["-c", "user.name=t", "-c", "user.email=t@example.com"]


def git(root, *args):
    subprocess.run(["git", *GIT, *args], cwd=root, check=True, capture_output=True, text=True)


def write(root, rel, text):
    p = pathlib.Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def make_repo(tmp, baseline=None):
    git(tmp, "init", "-b", "main")
    write(tmp, "tools/check_code.py", CHECK.read_text(encoding="utf-8"))
    write(tmp, "tools/check_paths.py", (ROOT / "tools/check_paths.py").read_text(encoding="utf-8"))
    if baseline is not None:
        write(tmp, BASELINE, json.dumps(baseline))
    git(tmp, "add", "-A")
    git(tmp, "commit", "-m", "base")
    git(tmp, "checkout", "-b", "w")


def commit(tmp, rel, text):
    write(tmp, rel, text)
    git(tmp, "add", rel)
    git(tmp, "commit", "-m", "change")


def run_check(tmp):
    return subprocess.run([sys.executable, "-I", str(pathlib.Path(tmp) / "tools/check_code.py"),
                           "--base", "main", "--head", "HEAD", "--root", tmp],
                          capture_output=True, text=True)


class CodeRulesChecks(unittest.TestCase):
    def test_rules_doc_covers_common_modules_tests_and_tools(self):
        text = (ROOT / "docs/proposals/p15/12-coding.md").read_text(encoding="utf-8")
        for needle in ("## 通用 8 条", "一个函数最多 100 行", "## 产品源码",
                       "agent-kernel", "agent-runtime", "ledger", "## 产品测试",
                       "## 评测", "## 检查脚本"):
            self.assertIn(needle, text)
        self.assertNotIn("/Users/", text)
        self.assertNotIn("~/", text)

    def test_card_prints_common_and_module_rules(self):
        cases = {"P15-L08": "钱只用整数", "P15-B38": "包写的上限只能往小收",
                 "P15-E01": "起进程只有一个口"}
        for cid, phrase in cases.items():
            with self.subTest(card=cid):
                r = subprocess.run([sys.executable, "-I", str(PLAN), "card", cid],
                                   cwd=ROOT, capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("## 写代码的规矩", r.stdout)
                self.assertIn("一个函数最多 100 行", r.stdout)
                self.assertIn(phrase, r.stdout)

    def test_batch0_card_prints_rules_before_authoritative_body(self):
        r = subprocess.run([sys.executable, "-I", str(PLAN), "card", "P1-X48"],
                           cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        before, raw = r.stdout.split("## 批 0 权威卡", 1)
        self.assertIn("## 写代码的规矩", before)
        self.assertIn("一个函数最多 100 行", before)
        self.assertIsInstance(json.loads(raw), dict)

    def test_baseline_old_file_can_stay_or_shrink_but_not_grow(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {"tools/old.py": 1002}, "functions": {}})
            commit(tmp, "tools/old.py", "x\n" * 1002)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            commit(tmp, "tools/old.py", "x\n" * 1003)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("名单上限 1002", r.stdout)

    def test_baseline_old_function_does_not_grow_past_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            key = "crates/a/src/a.rs::big"
            make_repo(tmp, {"files": {}, "functions": {key: 102}})
            body = "fn big() {\n" + "    let x = 1;\n" * 99 + "}\n"
            commit(tmp, "crates/a/src/a.rs", body)
            commit(tmp, "crates/a/src/a.rs", body.replace("}\n", "    let y = 2;\n}\n"))
            r = run_check(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            commit(tmp, "crates/a/src/a.rs",
                   body.replace("}\n", "    let y = 2;\n    let z = 3;\n}\n"))
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("名单上限 102", r.stdout)

    def test_baseline_number_may_not_grow_even_with_file_growth(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {"tools/old.py": 1002}, "functions": {}})
            commit(tmp, BASELINE, json.dumps({"files": {"tools/old.py": 1003}, "functions": {}}))
            commit(tmp, "tools/old.py", "x\n" * 1003)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("名单里的数只许减", r.stdout)

    def test_new_overlong_file_is_red_with_baseline_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {"tools/old.py": 1002}, "functions": {}})
            commit(tmp, "tools/new.py", "x\n" * 1001)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("tools/new.py:1001: file too long", r.stdout)

    def test_bad_baseline_json_is_exit_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            git(tmp, "init", "-b", "main")
            write(tmp, "tools/check_code.py", CHECK.read_text(encoding="utf-8"))
            write(tmp, "tools/check_paths.py", (ROOT / "tools/check_paths.py").read_text(encoding="utf-8"))
            write(tmp, BASELINE, "{")
            git(tmp, "add", "-A")
            git(tmp, "commit", "-m", "base")
            git(tmp, "checkout", "-b", "w")
            commit(tmp, "README.md", "x\n")
            r = run_check(tmp)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn("check_code.py 没跑成", r.stderr)

    def test_ci_runs_check_code_on_pr_diff(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        tb = ci.split("  task-branch:", 1)[1].split("\n  model:", 1)[0]
        self.assertIn('python3 -I tools/check_code.py --base "origin/$BASE_REF" --head HEAD', tb)
        spec = (ROOT / "docs/04-spec/16-ci-and-gates.md").read_text(encoding="utf-8")
        self.assertIn("tools/check_code.py", spec)


if __name__ == "__main__":
    unittest.main()
