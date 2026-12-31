"""检查脚本的自测：tools/check_tdd.py、tools/check_paths.py、tools/card_id.sh、tools/check_elision.py。

每个用例在临时目录里建一个最小 git 仓库（docs/tasks/x.json 放一两张卡），造出分支和提交，
再用子进程跑仓库里的检查脚本，断言退出码和输出。只用标准库；CI 的 plan 作业跑 sh tools/selftest.sh。
"""
import contextlib
import fnmatch
import io
import hashlib
import io
import json
import os
import pathlib
import random
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

TOOLS = pathlib.Path(__file__).resolve().parent.parent
AUDIT = TOOLS.parent / "evals" / "audit.py"
GIT_ID = ["-c", "user.name=test", "-c", "user.email=test@example.com"]

K98 = {"id": "P1-K98", "tests": ["crates/a/tests/t.rs"], "owns": ["crates/a/src/a.rs"]}
SKIP_CARDS = [
    {"id": "P1-K97", "trunk": True, "tests": ["crates/x/tests/t.rs"], "owns": []},
    {"id": "P1-G97", "tests": ["crates/x/tests/t.rs"], "owns": []},
    {"id": "P1-X97", "tests": ["crates/x/tests/t.rs"], "owns": []},
]

_JUDGE_V1_SAMPLE = None


def judge_v1_sample():
    global _JUDGE_V1_SAMPLE
    if _JUDGE_V1_SAMPLE is None:
        _JUDGE_V1_SAMPLE = runpy.run_path(str(TOOLS / "gate.py"))["JUDGE_V1_SAMPLE"]
    return json.loads(json.dumps(_JUDGE_V1_SAMPLE))


def git(root, *args):
    subprocess.run(["git", *GIT_ID, *args], cwd=root, check=True, capture_output=True, text=True)


def write(root, rel, text="x\n"):
    p = pathlib.Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


class X43RecordsTest(unittest.TestCase):
    def test_old_baseline_is_labelled(self):
        path = TOOLS.parent / "docs" / "proposals" / "p15" / "07-phase1-evidence.md"
        original = path.read_text(encoding="utf-8")

        def labelled(text):
            line = next((row for row in text.splitlines() if "60/60" in row), None)
            return line is not None and "旧评分器" in line

        self.assertTrue(labelled(original))
        self.assertFalse(labelled(original.replace("旧评分器", "旧")))
        self.assertFalse(labelled(original.replace("60/60", "60/61")))
        self.assertEqual(path.read_text(encoding="utf-8"), original)

    def test_live_eval_never_in_pr_pool(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            evals = root / "evals"
            (evals / "basic" / "create-hello").mkdir(parents=True)
            for rel in (
                "run.sh",
                "allowed_changes.txt",
                "basic/create-hello/task.md",
                "basic/create-hello/check.sh",
            ):
                source = TOOLS.parent / "evals" / rel
                target = evals / rel
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source.read_bytes())
            fake = root / "fake-agent"
            fake.write_text(
                "#!/bin/sh\n"
                "mkdir -p \"$OPEN_AGENT_HOME/sessions\"\n"
                "printf '%s\\n' '{\"events\":[]}' > \"$OPEN_AGENT_HOME/sessions/a.jsonl\"\n"
                "printf '%s\\n' '{\"requests\":[]}' > \"$OPEN_AGENT_HOME/world.json\"\n"
                "printf 'Hello, world!\\n' > hello.txt\n"
                "printf '%s' \"${DEEPSEEK_API_KEY:-}\" > \"" + str(root / "seen_key") + "\"\n"
                "printf 'agent saw %s\\n' \"${DEEPSEEK_API_KEY:-}\"\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            sentinel = "SentinelSecret123"
            env = dict(os.environ)
            env.update(
                {
                    "EVAL_AGENT": "openagent",
                    "EVAL_RUNS": "1",
                    "EVAL_TIMEOUT": "60",
                    "OPENAGENT": str(fake),
                    "EVAL_OUT": str(root / "out.jsonl"),
                    "DEEPSEEK_API_KEY": sentinel,
                }
            )
            env.pop("EVAL_LIVE", None)
            proc = subprocess.run(
                ["sh", str(evals / "run.sh"), "basic"],
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertNotIn(sentinel, proc.stdout + proc.stderr)
            out_text = (root / "out.jsonl").read_text(encoding="utf-8")
            self.assertNotIn(sentinel, out_text)
            row = json.loads(out_text.strip())
            self.assertEqual(row.get("mode"), "simulated")
            self.assertTrue(row.get("schema", 0) >= 2)
            self.assertEqual(row.get("unauthorized"), 0)
            self.assertEqual(row.get("repeated_effects"), 0)
            self.assertEqual(row.get("evidence"), "ok")
            seen = []
            for path in root.rglob("seen_key"):
                seen.append(path.read_text(encoding="utf-8"))
            self.assertTrue(seen)
            self.assertTrue(all(value == "" for value in seen), seen)
            (root / "out.jsonl").unlink()
            env["EVAL_LIVE"] = "1"
            env.pop("DEEPSEEK_API_KEY", None)
            proc = subprocess.run(
                ["sh", str(evals / "run.sh"), "basic"],
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            row = json.loads((root / "out.jsonl").read_text(encoding="utf-8").strip())
            self.assertEqual(row.get("mode"), "simulated")

    def test_report_compares_metadata_per_task(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            keys = ("schema", "agent", "run", "exit", "timed_out", "check", "seconds", "cost_micros",
                    "model_calls", "tool_calls", "input_tokens", "output_tokens", "provider_error",
                    "outside_changes", "outside_paths", "unauthorized", "repeated_effects", "evidence",
                    "refused", "expect", "task_version", "budget", "tools", "environment", "grader", "mode")
            vals = [2, "openagent", 1, 0, False, "pass", 1, 1, 1, 1, 1, 1, False, 0, [], 0, 0, "ok", False,
                    "normal", "tv", 60, "evals", "local", "g0", "simulated"]
            base = dict(zip(keys, vals))
            for name, rows in (("before", [("a", "m1"), ("b", "m2")]), ("after", [("a", "m2"), ("b", "m1")])):
                (tmp / (name + ".jsonl")).write_text("\n".join(json.dumps(dict(base, task=t, model=m)) for t, m in rows) + "\n", encoding="utf-8")
            proc = subprocess.run([sys.executable, "-I", str(TOOLS.parent / "evals" / "report.py"), "--before", str(tmp / "before.jsonl"), "--after", str(tmp / "after.jsonl"), "--max-worse", "1"], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
            self.assertIn("model differs", proc.stderr)

    def test_report_selftest_passes(self):
        proc = subprocess.run(
            [sys.executable, "-I", str(TOOLS.parent / "evals" / "report.py"), "--selftest"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)


class ChecksTest(unittest.TestCase):
    def make_repo(self, root, tasks):
        git(root, "init", "-b", "main")
        write(root, "README.md", "# tmp\n")
        write(root, "docs/tasks/x.json", json.dumps({"tasks": tasks}))
        git(root, "add", "README.md", "docs/tasks/x.json")
        git(root, "commit", "-m", "init")

    def commit(self, root, *files, message="change"):
        git(root, "add", *files)
        git(root, "commit", "-m", message)

    def check(self, root, script, task):
        return subprocess.run(
            [sys.executable, "-I", str(TOOLS / script), "--task", task,
             "--base", "main", "--head", "HEAD", "--root", str(root)],
            capture_output=True, text=True,
        )

    def check_no_card(self, root):
        return subprocess.run(
            [sys.executable, "-I", str(TOOLS / "check_paths.py"), "--no-card",
             "--base", "main", "--head", "HEAD", "--root", str(root)],
            capture_output=True, text=True,
        )

    def run_required(self, tmp, invariants, junit_xml):
        write(tmp, "docs/04-spec/13-invariants.md", invariants)
        write(tmp, "tools/required_tests.txt", "")
        junit = pathlib.Path(tmp) / "junit.xml"
        junit.write_text(junit_xml, encoding="utf-8")
        return subprocess.run(
            [sys.executable, "-I", str(TOOLS / "check_required_tests.py"), str(junit), "--root", tmp],
            capture_output=True, text=True,
        )

    def card_id(self, branch, title):
        return subprocess.run(
            ["sh", str(TOOLS / "card_id.sh"), branch, title],
            capture_output=True, text=True,
        )

    def test_tdd_rejects_empty_first_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, [K98])
            git(tmp, "checkout", "-b", "task/P1-K98")
            git(tmp, "commit", "--allow-empty", "-m", "empty")
            write(tmp, "crates/a/src/a.rs")
            self.commit(tmp, "crates/a/src/a.rs")
            r = self.check(tmp, "check_tdd.py", "P1-K98")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("没有改本卡 tests 里的任何文件", out)

    def test_tdd_rejects_test_change_in_second_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, [K98])
            git(tmp, "checkout", "-b", "task/P1-K98")
            write(tmp, "crates/a/tests/t.rs")
            self.commit(tmp, "crates/a/tests/t.rs")
            write(tmp, "crates/a/tests/t.rs", "y\n")
            self.commit(tmp, "crates/a/tests/t.rs")
            r = self.check(tmp, "check_tdd.py", "P1-K98")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("不许再动测试文件", out)

    def test_tdd_and_paths_accept_red_then_green(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, [K98])
            git(tmp, "checkout", "-b", "task/P1-K98")
            write(tmp, "crates/a/tests/t.rs")
            self.commit(tmp, "crates/a/tests/t.rs")
            write(tmp, "crates/a/src/a.rs")
            self.commit(tmp, "crates/a/src/a.rs")
            tdd = self.check(tmp, "check_tdd.py", "P1-K98")
            self.assertEqual(tdd.returncode, 0, tdd.stdout + tdd.stderr)
            paths = self.check(tmp, "check_paths.py", "P1-K98")
            self.assertEqual(paths.returncode, 0, paths.stdout + paths.stderr)

    def test_tdd_skips_trunk_g_and_x_cards(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, SKIP_CARDS)
            for task in ("P1-K97", "P1-G97", "P1-X97"):
                git(tmp, "checkout", "-B", f"task/{task}", "main")
                write(tmp, "README.md", f"changed by {task}\n")
                self.commit(tmp, "README.md")
                r = self.check(tmp, "check_tdd.py", task)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_paths_skips_trunk_and_g_but_checks_x(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, SKIP_CARDS)
            for task in ("P1-K97", "P1-G97", "P1-X97"):
                git(tmp, "checkout", "-B", f"task/{task}", "main")
                write(tmp, "README.md", f"changed by {task}\n")
                self.commit(tmp, "README.md")
                r = self.check(tmp, "check_paths.py", task)
                out = r.stdout + r.stderr
                if task == "P1-X97":
                    self.assertEqual(r.returncode, 1, out)
                    self.assertIn("不许改 README.md", out)
                else:
                    self.assertEqual(r.returncode, 0, out)

    def test_no_card_rejects_crates_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, [K98])
            git(tmp, "checkout", "-b", "feature/change")
            write(tmp, "crates/a/src/a.rs")
            self.commit(tmp, "crates/a/src/a.rs")
            r = self.check_no_card(tmp)
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("没有卡号的 PR 不许改 crates/a/src/a.rs", out)
            self.assertIn("没有卡号的 PR 不许改 crates/，请开 task/<卡号> 分支", out)

    def test_no_card_accepts_docs_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, [K98])
            git(tmp, "checkout", "-b", "feature/docs")
            write(tmp, "docs/a.md", "new\n")
            self.commit(tmp, "docs/a.md")
            r = self.check_no_card(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_no_card_rejects_rename_out_of_crates(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, [K98])
            write(tmp, "crates/a/src/a.rs")
            self.commit(tmp, "crates/a/src/a.rs")
            git(tmp, "checkout", "-b", "feature/move")
            git(tmp, "mv", "crates/a/src/a.rs", "docs/a.rs")
            git(tmp, "commit", "-m", "rename")
            r = self.check_no_card(tmp)
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("没有卡号的 PR 不许改 crates/a/src/a.rs", out)

    def test_required_missing_file_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.run_required(
                tmp,
                "| I1 | x | `crates/a/tests/gone.rs` · `t1` | y |\n",
                '<testsuites><testsuite name="s"><testcase classname="a::t" name="t1"/></testsuite></testsuites>',
            )
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("a::gone", out)

    def test_required_unknown_segment_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.run_required(
                tmp,
                "| I1 | x | 这一段不是测试 | y |\n",
                '<testsuites><testsuite name="s"><testcase classname="a::t" name="t1"/></testsuite></testsuites>',
            )
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 2, out)
            self.assertIn("这一段不是测试", out)

    def test_required_empty_table_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self.run_required(
                tmp,
                "# 总表一行都没有\n",
                '<testsuites><testsuite name="s"><testcase classname="a::t" name="t1"/></testsuite></testsuites>',
            )
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 2, out)

    def test_card_id_rejects_title_card_on_other_branch(self):
        r = self.card_id("claude/x", "[P1-S29] x")
        self.assertEqual(r.returncode, 1)
        self.assertTrue(r.stderr.strip())

        r = self.card_id("task/P1-S29", "[P1-S29] x")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), "id=P1-S29")

        r = self.card_id("task/P1-S29", "[P1-S30] x")
        self.assertEqual(r.returncode, 1)

        r = self.card_id("claude/x", "fix typo")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(r.stdout.strip(), "id=")

    def test_required_tests_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "docs/04-spec/13-invariants.md", "| I1 | x | `crates/a/tests/t.rs` · `t1` | y |\n")
            write(tmp, "crates/a/tests/t.rs", "fn t1() {}\n")
            write(tmp, "tools/required_tests.txt", "a::t t2\na::s *\n")
            junit = pathlib.Path(tmp) / "junit.xml"

            def run(xml):
                junit.write_text(xml, encoding="utf-8")
                return subprocess.run(
                    [sys.executable, "-I", str(TOOLS / "check_required_tests.py"), str(junit), "--root", tmp],
                    capture_output=True, text=True,
                )

            ok = (
                '<testsuites><testsuite name="s">'
                '<testcase classname="a::t" name="t1"/>'
                '<testcase classname="a::t" name="t2"/>'
                '<testcase classname="a::s" name="s1"/>'
                "</testsuite></testsuites>"
            )
            r = run(ok)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

            missing = (
                '<testsuites><testsuite name="s">'
                '<testcase classname="a::t" name="t2"/>'
                '<testcase classname="a::s" name="s1"/>'
                "</testsuite></testsuites>"
            )
            r = run(missing)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("a::t t1", r.stdout + r.stderr)

            skipped = (
                '<testsuites><testsuite name="s">'
                '<testcase classname="a::t" name="t1"/>'
                '<testcase classname="a::t" name="t2"><skipped/></testcase>'
                '<testcase classname="a::s" name="s1"/>'
                "</testsuite></testsuites>"
            )
            r = run(skipped)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_required_tests_needs_tomllib(self):
        script = str(TOOLS / "check_required_tests.py")
        code = ("import sys, runpy\n"
                "sys.modules['tomllib'] = None\n"
                "sys.argv = ['check_required_tests.py']\n"
                "runpy.run_path(%r, run_name='__main__')\n" % script)
        r = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
        out = r.stdout + r.stderr
        self.assertNotEqual(r.returncode, 0, out)
        self.assertIn("要 Python 3.11 以上", out)


    def elision(self, root):
        return subprocess.run(
            [sys.executable, "-I", str(TOOLS / "check_elision.py"), "--root", str(root)],
            capture_output=True, text=True,
        )

    def test_elision_only_proposal_root_and_exact_words(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "docs/04-spec/proposals/x.md", "TODO\n")
            write(tmp, "crates/a/src/proposals/x.rs", "// FIXME\n")
            write(tmp, "docs/tasks/x.json", '["等待补齐验收"]\n')
            write(tmp, "docs/04-spec/x.md", "等待补件\n待补件\n")
            r = self.elision(tmp)
            self.assertEqual(r.returncode, 1)
            for pos in ("proposals/x.md:1:", "proposals/x.rs:1:", "tasks/x.json:1:", "04-spec/x.md:2:"):
                self.assertIn(pos, r.stdout)
            self.assertNotIn("04-spec/x.md:1:", r.stdout)

    def test_elision_skips_proposals(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample = "docs/proposals/p15/00-overview.md"
            text = (TOOLS.parent / sample).read_text(encoding="utf-8")
            self.assertIn("同上", text)
            write(tmp, sample, text)
            r = self.elision(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertNotIn(sample, r.stdout)
            for path in (sample, "docs/proposals/p15/a.md", "docs/proposals/new/a.md"):
                write(tmp, path, text + "\n以后再说……\n")
                r = self.elision(tmp)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn(path + ":", r.stdout)
                self.assertIn("以后再说……", r.stdout)

    def test_elision_cards_and_second_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = ("docs/tasks/_p15-2a-a.json", "docs/proposals/p15/batch0-cards.json",
                     "docs/04-spec/a.md", "docs/proposals/p15/nested/a.md")
            for path in paths:
                write(tmp, path, '["等待补件，细节待补"]\n')
            r = self.elision(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            for path in paths:
                self.assertIn(path + ":1: 待补", r.stdout)

    def test_elision_unicode_escaped_cards(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = "docs/proposals/p15/batch0-cards.json"
            write(tmp, path, json.dumps(["等待补件", "本例待补"]))
            r = self.elision(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn(path + ":1: 待补", r.stdout)
            write(tmp, path, json.dumps(["等待补件", "逐项验明"]))
            self.assertEqual(self.elision(tmp).returncode, 0)

    def test_card_mixed_escapes(self):
        with tempfile.TemporaryDirectory() as tmp:
            forms = ["".join(json.dumps(c)[1:-1] if i & (1 << j) else c
                             for j, c in enumerate("等待补件")) for i in range(16)]
            for path in ("docs/tasks/_p15-1-memory.json", "docs/proposals/p15/batch0-cards.json"):
                for suffix in ("", "，本例待补", r"，本例\u5f85\u8865"):
                    lines = ['"' + v + suffix + '"' for v in forms]
                    write(tmp, path, "[\n" + ",\n".join(lines) + "\n]")
                    result = self.elision(tmp)
                    self.assertEqual(result.returncode, int(bool(suffix)), result.stdout + result.stderr)
                    actual = [line.split(": ", 2)[:2] for line in result.stdout.splitlines()[:-1]]
                    self.assertEqual(actual, [[f"{path}:{i}", "待补"] for i in range(2, 18)] if suffix else [])
                (pathlib.Path(tmp) / path).unlink()

    def test_elision_unreadable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = "docs/proposals/p15/unreadable.md"
            write(tmp, path, "待补")
            directory = (pathlib.Path(tmp) / path).parent
            directory.chmod(0)
            try:
                if not os.access(directory, os.R_OK):
                    r = self.elision(tmp)
                    self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                    self.assertIn("p15", r.stderr)
            finally:
                directory.chmod(0o700)
            self.assertEqual(self.elision(tmp).returncode, 1)
            (pathlib.Path(tmp) / path).unlink()
            self.assertEqual(self.elision(tmp).returncode, 0)

    def test_rails_accept_rule_numbers(self):
        # 直接取生产规则，不在测试里复写正则。完整 cargo 与退出码另由 rails_selftest 验证。
        script = (TOOLS / "check_rails.sh").read_text(encoding="utf-8")
        scan = script.split("# 7. 仓库文件", 1)[1].split("\n", 1)[1].split("# 8. 冻结文件", 1)[0]
        report = script[script.index("report() {"):script.index("\n}", script.index("report() {")) + 2]
        cmd = 'tmp=$(mktemp -d) || exit 2\ntrap \'rm -rf "$tmp"\' EXIT\nstatus=0\n' + report + "\n" + scan + '\nexit "$status"'
        with tempfile.TemporaryDirectory() as tmp:
            def run():
                return subprocess.run(["sh", "-c", cmd], cwd=tmp, text=True, capture_output=True)
            num = "N-" + "35"
            write(tmp, "docs/proposals/p15/r.md", f"记忆条文 {num}。裁决机制另见正文\n")
            write(tmp, "docs/tasks/p15-2a-ok.json", json.dumps([num]))
            for i, escaped in enumerate((False, True)):
                separate = [num, "裁决流程", {"rule": num, "裁决流程": "另述"}]
                write(tmp, f"docs/tasks/_p15-1-control-{i}.json", json.dumps(separate, ensure_ascii=escaped))
            write(tmp, "docs/proposals/p15/separate.md", f"记忆规则 {num}\n\n裁决流程另述。")
            write(tmp, "docs/proposals/p15/blocks.md",
                  f"> 规则 {num}\n>\n> 裁决另述。\n- 规则 {num}\n- 裁决另述。\n"
                  f"规则 {num}\n## 裁决机制\n| 规则 {num} | 裁决机制 |\n| -- | -- |\n"
                  f"AS{num} 号裁决。a__{num}__ 号裁决。\n"
                  f"规则 {num}\n> 裁决变更\n> 规则 {num}\n>> 裁决另议\n"
                  f"{num}\n----\n裁决另议\n裁决\n~~~\n{num}\n~~~")
            first = run()
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            bad = ["docs/tasks/cross.json"]
            write(tmp, bad[0], json.dumps([num]))
            bad.append("docs/tasks/_p15-1-broken.json")
            write(tmp, bad[-1], f"裁决 {num}")
            for i, text in enumerate((f"第 __{num}\n号裁决__", f"第 __N-\n35__ 号裁决",
                                      "> 裁决 N-\n> 35", ">> 裁决 N-\n>> 35")):
                path = f"docs/proposals/p15/fold-{i}.md"
                write(tmp, path, text)
                bad.append(path)
            for i, fmt in enumerate(("裁决 **{}**", "裁决 `{}`", "裁决编号 {}", "裁决见 {}",
                                     "裁决\n{}", "裁决：{}", "第 {} 号裁决",
                                     "第 __{}__ 号裁决", "第 **{}** 号裁决", "_{}_ 号裁决",
                                     "> 裁决\n> __{}__", "裁决 N\\-{}", "裁决 N-**{}**",
                                     "裁决详见 {}", "裁决另见 {}", "裁决请见 {}", "裁决参阅 {}",
                                     "裁决 ID: {}", '<a title="裁决 {}">参考</a>', "裁决 <b>{}</b>", "裁决&nbsp;{}",
                                     '裁决<strong class="mark">{}</strong>', "裁决请参阅 <code>{}</code>")):
                for n in (num, "N-" + "3"):
                    value = fmt.format(n[2:] if fmt.startswith("裁决 N") else n)
                    for kind in ("md", "utf", "escaped"):
                        path = (f"docs/proposals/p15/ref-{i}-{len(n)}.md" if kind == "md" else
                                f"docs/tasks/_p15-1-{kind}-{i}-{len(n)}.json")
                        write(tmp, path, value if kind == "md" else json.dumps([value], ensure_ascii=kind == "escaped"))
                        bad.append(path)
            r = run()
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("violation [no-ruling-refs]", r.stdout)
            for path in bad:
                self.assertIn(path + ":1:", r.stdout, path)
            self.assertNotIn("docs/proposals/p15/r.md:", r.stdout)
            self.assertNotIn("docs/tasks/p15-2a-ok.json:", r.stdout)

    def test_cubic_exemption_is_one_fixed_list(self):
        """免审只给规划第 3 份：全部差异正好是登记的那 97 个路径，都是新增。多一个、少一个、换一个、改旧的都要审。"""
        ci = (TOOLS.parent / ".github/workflows/ci.yml").read_text(encoding="utf-8").split("\n  cubic-review:\n", 1)[1]
        code = textwrap.dedent(ci.split("<<'PY'\n", 1)[1].split("          def api(", 1)[0]) + "\nsys.exit(77)\n"
        names = [f"docs/tasks/_p15-{i:02}.json" for i in range(97)]
        other = "docs/tasks/_p15-97.json"
        code = re.sub('(?<=== ")[0-9a-f]{64}(?=")', hashlib.sha256("\n".join(names).encode()).hexdigest(), code)
        cases = {
            "whole list": names,
            "one more": [*names, other],
            "one less": names[1:],
            "one other": [*names[1:], other],
            "one alone": [other],
            "evidence alone": ["docs/03-adr/evidence/p15/x.md"],
            "old one edited": names,
        }
        for label, files in cases.items():
            with self.subTest(label=label), tempfile.TemporaryDirectory() as root:
                self.make_repo(root, [])
                if label == "old one edited":
                    write(root, names[0], "old\n")
                    self.commit(root, names[0])
                git(root, "tag", "base")
                for name in files:
                    write(root, name)
                self.commit(root, *files)
                sha = [subprocess.check_output(["git", "rev-parse", r], cwd=root, text=True).strip() for r in ("base", "HEAD")]
                env = dict(os.environ, REPO="a/b", PR="7", DIFF_READY="success", HEAD_BRANCH="plan/x",
                           BASE_SHA=sha[0], HEAD_SHA=sha[1], CHANGED_FILES=str(len(files)))
                run = subprocess.run([sys.executable, "-I", "-"], input=code, cwd=root, env=env, capture_output=True, text=True)
                self.assertEqual(run.returncode, 0 if label == "whole list" else 77, run.stdout + run.stderr)

    def test_elision_still_checks_specs(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "docs/04-spec/a.md", "# a\n\n以后再说……\n缺附件时等待补件\n")
            r = self.elision(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("docs/04-spec/a.md:3: 省略号", r.stdout)
            self.assertNotIn("a.md:4", r.stdout)


    def test_batch0_dispatch_uses_the_authoritative_card(self):
        root = TOOLS.parent
        path = root / "docs/proposals/p15/batch0-cards.json"
        tasks = json.loads(path.read_text(encoding="utf-8"))["tasks"]
        self.assertEqual({t["id"] for t in tasks}, {f"P1-X{n}" for n in (42, 43, 44, 45, 47, 48, 49, 55, 56)})
        for task in tasks:
            with self.subTest(task=task["id"]):
                out = subprocess.run(
                    [sys.executable, "-I", str(TOOLS / "plan.py"), "card", task["id"]],
                    cwd=root, text=True, capture_output=True,
                )
                # 第一份与部分合入的树还没有第 2 份里的共同约定。
                # 这两张在缺文档的树上必须暂停，只能在完整树上派发。
                contract = "docs/proposals/p15/design/00-contract.md"
                if task["id"] in {"P1-X47", "P1-X49"} and not (root / contract).is_file():
                    self.assertEqual(out.returncode, 1)
                    self.assertIn(contract, out.stdout)
                    self.assertIn("暂停派发", out.stdout)
                    self.assertNotIn("## 批 0 权威卡", out.stdout)
                    continue
                self.assertEqual(out.returncode, 0, out.stderr + out.stdout[:300])
                self.assertIn("## 批 0 权威卡", out.stdout)
                before, raw = out.stdout.split("## 批 0 权威卡", 1)
                self.assertEqual(json.loads(raw), task)
                self.assertNotIn("你只许改这些文件", before)
                for key in ("owns", "edits", "tests"):
                    for name in task[key]:
                        self.assertIn("`" + name + "`", before)
                self.assertNotIn("RESULT.json", before)
                self.assertIn("纯测试逐例分类", before)
                self.assertIn("独立复核写 check/ 分支", before)
        import runpy
        p = runpy.run_path(str(TOOLS / "plan.py"))["Plan"](root)
        for n in (46, 50, 51, 52, 53, 54, 57, 58):
            self.assertNotIn(f"P1-X{n}", p.cards)

    def test_batch0_bad_projection_never_grants_access(self):
        import runpy
        plan_module = runpy.run_path(str(TOOLS / "plan.py"))
        plan = plan_module["Plan"](TOOLS.parent)
        self.assertFalse(plan.errors, plan.errors[:2])
        plan.cards["P1-X48"]["tier"] = "cheap"
        text, errors = plan.render_card("P1-X48")
        self.assertTrue(errors)
        self.assertNotIn("## 批 0 权威卡", text)

    def test_batch0_rejects_redirected_read_and_extra_projection_grants(self):
        import runpy
        plan = runpy.run_path(str(TOOLS / "plan.py"))["Plan"](TOOLS.parent)
        self.assertFalse(plan.errors, plan.errors[:2])
        card = "P1-X48"
        original = plan.cards[card]
        for field, value in (
            ("read", [str(TOOLS.parent / r) for r in original["read"]]),
            ("owns", ["tools/plan.py"]),
            ("needs_real", ["tools/plan.py"]),
            ("trunk", False),
            ("reqs", ["P1-X43"]),
        ):
            with self.subTest(field=field):
                plan.cards[card] = {**original, field: value}
                text, errors = plan.render_card(card)
                self.assertTrue(errors, f"{field} 被接受")
                self.assertNotIn("## 批 0 权威卡", text)

    def test_batch0_rejects_invalid_path_or_incomplete_rename_before_dispatch(self):
        import runpy
        import shutil
        plan = runpy.run_path(str(TOOLS / "plan.py"))["Plan"](TOOLS.parent)
        self.assertFalse(plan.errors, plan.errors[:2])
        with tempfile.TemporaryDirectory() as tmp:
            plan.root = pathlib.Path(tmp)
            docs = plan.root / "docs/proposals/p15"
            docs.mkdir(parents=True)
            for filename in ("05-docs-change.md", "06-workflow.md"):
                shutil.copyfile(TOOLS.parent / "docs/proposals/p15" / filename, docs / filename)
            src = TOOLS.parent / "docs/proposals/p15/batch0-cards.json"
            for defect in ("valid", "outside", "short", "registry"):
                with self.subTest(defect=defect):
                    data = json.loads(src.read_text(encoding="utf-8"))
                    task = next(t for t in data["tasks"] if t["id"] == "P1-X44")
                    pairs = task["how"]["rename_pairs"]
                    if defect == "outside":
                        task["edits"].append("../unrelated")
                    if defect == "short":
                        pairs.pop()
                    if defect == "registry":
                        pairs[0] = ["docs/tasks/_p15-scope.json", "docs/tasks/p15-scope.json"]
                    (docs / src.name).write_text(json.dumps(data), encoding="utf-8")
                    text, errors = plan.render_card(task["id"])
                    self.assertEqual(bool(errors), defect != "valid", f"{defect} 的派发判断错误")
                    self.assertEqual("## 批 0 权威卡" in text, defect == "valid")


PLAN_PY = TOOLS / "plan.py"
IGNORE_COPY = {".git", "target", ".pi", "__pycache__", ".mypy_cache"}



class P432TrunkChecks(ChecksTest):
    OLD = "#[test]\nfn t() {\nassert_eq!(f(), 1);\n}\n"
    NEW = "#[test]\nfn t() {\nassert_eq!(f(), 1);\n}\n#[test]\nfn u() {\nassert_eq!(g(), 2);\n}\n"

    def _base(self, tmp, cid, merged):
        card = {"id": cid, "phase": 1, "trunk": True, "owns": [], "tests": ["crates/a/tests/t.rs"]}
        self.make_repo(tmp, [card])
        write(tmp, "crates/a/tests/t.rs", self.OLD)
        self.commit(tmp, "crates/a/tests/t.rs")
        if merged:
            git(tmp, "commit", "--allow-empty", "-m", f"[{cid}] merged")

    def _run_both(self, tmp, task):
        return [self.check(tmp, "check_tdd.py", task), self.check(tmp, "check_paths.py", task)]

    def test_merged_old_card_name_rejected_even_new_test(self):
        for cid in ("P1-X45", "P1-X56"):
            for label, content in (("changed", self.NEW.replace("1);", "2);", 1)), ("added", self.NEW)):
                with tempfile.TemporaryDirectory() as tmp:
                    self._base(tmp, cid, True)
                    git(tmp, "checkout", "-b", f"task/{cid}", "main")
                    write(tmp, "crates/a/tests/t.rs", content)
                    self.commit(tmp, "crates/a/tests/t.rs")
                    for r in self._run_both(tmp, cid):
                        out = r.stdout + r.stderr
                        self.assertEqual(r.returncode, 1, (cid, label, out))
                        self.assertIn("合过了", out)

    def test_unmerged_old_card_name_still_skipped(self):
        for cid in ("P1-X45", "P1-X56"):
            with tempfile.TemporaryDirectory() as tmp:
                self._base(tmp, cid, False)
                git(tmp, "checkout", "-b", f"task/{cid}", "main")
                write(tmp, "README.md", "changed\n")
                self.commit(tmp, "README.md")
                for r in self._run_both(tmp, cid):
                    self.assertEqual(r.returncode, 0, (cid, r.stdout + r.stderr))

    def test_unmerged_old_card_old_test_change_still_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            self._base(tmp, "P1-X56", False)
            git(tmp, "checkout", "-b", "task/P1-X56", "main")
            write(tmp, "crates/a/tests/t.rs", self.OLD.replace("1);", "2);", 1))
            self.commit(tmp, "crates/a/tests/t.rs")
            for r in self._run_both(tmp, "P1-X56"):
                out = r.stdout + r.stderr
                self.assertEqual(r.returncode, 1, out)
                self.assertRegex(out, r"assertion changed or removed|test line changed or removed")

    def test_fix_branch_old_line_rules(self):
        old = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(f(1))\n"
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, [])
            write(tmp, "tools/tests/test_x.py", old)
            self.commit(tmp, "tools/tests/test_x.py")
            git(tmp, "checkout", "-b", "fix/x", "main")
            write(tmp, "tools/tests/test_x.py", old.replace("True", "False"))
            self.commit(tmp, "tools/tests/test_x.py")
            r = self.check_no_card(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            self.make_repo(tmp, [])
            write(tmp, "tools/tests/test_x.py", old)
            self.commit(tmp, "tools/tests/test_x.py")
            git(tmp, "checkout", "-b", "fix/x", "main")
            write(tmp, "tools/tests/test_x.py", old.replace("self.assertTrue(f(1))", "self.assertTrue(f(1))\n    def test_b(self):\n        self.assertTrue(f(1))"))
            self.commit(tmp, "tools/tests/test_x.py")
            r = self.check_no_card(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class P1X48DocsChecks(unittest.TestCase):
    FINAL = "6c77c2f7e1ff88b83d6a900b3c2eca6c16136170"

    def _read(self, rel):
        return (TOOLS.parent / rel).read_text(encoding="utf-8")

    def _rules_live_errors(self, agents, runbook):
        errors = []
        for name, text in (("AGENTS.md", agents), ("05-runbook.md", runbook)):
            if "docs/proposals/p15/06-workflow.md" not in text:
                errors.append(f"{name}: missing docs/proposals/p15/06-workflow.md link")
            refs = re.findall(r"(?:[\w./-]*/)?06-workflow\.md", text)
            wrong = [x for x in refs if x != "docs/proposals/p15/06-workflow.md"]
            if wrong:
                errors.append(f"{name}: wrong 06-workflow link {wrong[0]}")
            if "archive/" in text and "06-workflow.md" in text:
                errors.append(f"{name}: second copy from archive")
            for prefix in ("P15-", "P1-"):
                if prefix not in text:
                    errors.append(f"{name}: does not recognize {prefix} ids")
            if "以《06》为准" not in text:
                errors.append(f"{name}: does not name the short 06 as authority")
        return errors

    def test_rules_live_in_one_place(self):
        agents, runbook = self._read("AGENTS.md"), self._read("docs/05-runbook.md")
        self.assertEqual([], self._rules_live_errors(agents, runbook))
        self.assertTrue(self._rules_live_errors(agents, runbook.replace("docs/proposals/p15/06-workflow.md", "docs/06-workflow.md")))
        self.assertTrue(self._rules_live_errors(agents + "\n另见 docs/06-workflow.md\n", runbook))
        self.assertTrue(self._rules_live_errors(agents, runbook + "\n旧版 docs/proposals/p15/archive/06-workflow.md\n"))
        self.assertTrue(self._rules_live_errors(agents, runbook.replace("P15-", "old-")))

    def _rules_map(self, text):
        lines = text.splitlines()
        block, start = [], False
        for line in lines:
            if line.strip() == "custom_instructions: |":
                start = True
                continue
            if start:
                if line and not line.startswith("    "):
                    break
                block.append(line[4:] if line.startswith("    ") else line)
        rules, cur = {}, None
        for line in block:
            m = re.match(r"^(\d+)\.\s", line)
            if m:
                cur = int(m.group(1))
                rules[cur] = line
            elif cur is not None and line.strip():
                rules[cur] += "\n" + line
        return rules

    def _rule7_errors(self, rule, card, changed):
        errors = []
        if not all(x in rule for x in ("owns", "tests", "edits", "creates", "fixtures", "冻结")):
            errors.append("rule 7 does not name owns, tests, edits, creates, fixtures and frozen files")
        if "冻结文件只许改" not in rule:
            errors.append("rule 7 does not exempt frozen paths listed in the card")
        allowed = (set(card.get("owns", [])) | set(card.get("tests", [])) | set(card.get("edits", []))
                   | set(card.get("creates", [])) | set(card.get("fixtures", [])))
        for path in changed:
            in_fixture = any(path == f or path.startswith(f.rstrip("/") + "/")
                             for f in card.get("fixtures", []))
            if path not in allowed and not in_fixture:
                errors.append(f"rule 7 rejects legal edits path {path}")
        return errors

    def _rule8_errors(self, rule, samples):
        errors = []
        if ("edits" not in rule or "只增不改" not in rule or "之后的提交不许改" not in rule
                or "replaces" not in rule):
            errors.append("rule 8 does not cover edits/replaces tests")
        for sample in samples:
            if sample["kind"] == "modify":
                errors.append("rule 8 accepts modifying existing tests after test commit")
            elif not sample.get("adds_class"):
                errors.append("rule 8 accepts an edit outside a new class")
        return errors

    def test_review_rules_know_the_new_cards(self):
        cubic = self._read("cubic.yaml")
        rules = self._rules_map(cubic)
        self.assertIn(7, rules)
        self.assertIn(8, rules)
        card = {"owns": ["a.rs"], "tests": [], "edits": ["tools/tests/test_checks.py", "Cargo.toml"],
                "creates": ["crates/new/src/lib.rs"], "fixtures": ["tests/data/new/"]}
        self.assertEqual([], self._rule7_errors(rules[7], card, ["tools/tests/test_checks.py", "Cargo.toml", "tests/data/new/a", "crates/new/src/lib.rs"]))
        self.assertTrue(self._rule7_errors(rules[7], card, ["crates/other/src/x.rs"]))
        self.assertTrue(self._rule7_errors(rules[7].replace("edits", "other"), card, ["tools/tests/test_checks.py"]))
        self.assertTrue(self._rule7_errors(rules[7].replace("冻结文件只许改", "冻结文件一律不许改"), card, ["Cargo.toml"]))
        self.assertTrue(self._rule7_errors(rules[7].replace("fixtures", "other"), card, ["tools/tests/test_checks.py"]))
        self.assertTrue(self._rule7_errors(rules[7].replace("creates", "other"), card, ["crates/new/src/lib.rs"]))
        self.assertEqual([], self._rule8_errors(rules[8], [{"kind": "add", "adds_class": True}]))
        self.assertTrue(self._rule8_errors(rules[8], [{"kind": "modify"}]))
        self.assertTrue(self._rule8_errors(rules[8], [{"kind": "add", "adds_class": False}]))
        self.assertTrue(self._rule8_errors(rules[8].replace("只增不改", "随便改"), []))
        self.assertTrue(self._rule8_errors(rules[8].replace("之后的提交不许改", "之后的提交可以改"), []))
        self.assertTrue(self._rule8_errors(rules[8].replace("replaces", "other"), []))

    def _review_scope_errors(self, cubic):
        errors = []
        kept, in_ci = [], False
        for line in cubic.splitlines():
            if line.strip() == "custom_instructions: |":
                in_ci = True
                continue
            if in_ci and line and not line.startswith("    "):
                in_ci = False
            if not in_ci:
                kept.append(line)
        outside = "\n".join(kept)
        if re.search(r"(?m)^\s*(?:ignore|ignored|ignore_paths|exclude|excluded_paths|skip)\s*:", outside):
            errors.append("cubic config has an ignore/exclude path list")
        if "不设忽略清单" not in cubic:
            errors.append("cubic instructions do not promise to review every path")
        for token in ("docs/proposals", "docs/tasks", "登记", "锁文件"):
            if token not in cubic:
                errors.append(f"cubic instructions skip checking {token}")
        return errors

    def test_review_bot_skips_nothing(self):
        cubic = self._read("cubic.yaml")
        self.assertEqual([], self._review_scope_errors(cubic))
        self.assertTrue(self._review_scope_errors(cubic.replace("reviews:\n", "reviews:\n  ignore_paths: [docs/tasks/]\n", 1)))
        self.assertTrue(self._review_scope_errors(cubic.replace("pr_descriptions:\n", "pr_descriptions:\n  ignore: [docs/tasks/]\n", 1)))
        self.assertTrue(self._review_scope_errors(cubic.replace("不设忽略清单", "不审提议")))

    def _positive_control_errors(self, rules, nums):
        errors = []
        for n in nums:
            block = rules.get(n, "")
            if "正例：" not in block or "反例：" not in block:
                errors.append(f"rule {n} lacks a positive or negative control")
        return errors

    def test_constraints_keep_positive_control(self):
        rules = self._rules_map(self._read("cubic.yaml"))
        self.assertEqual([], self._positive_control_errors(rules, (7, 8, 13, 14)))
        bad = dict(rules)
        bad[13] = rules.get(13, "").replace("正例：", "")
        self.assertTrue(self._positive_control_errors(bad, (13,)))
        bad[14] = rules.get(14, "").replace("正例：", "")
        self.assertTrue(self._positive_control_errors(bad, (14,)))
        self.assertEqual([], self._positive_control_errors({15: "正例：a\n反例：b"}, (15,)))

    def _flow_errors(self, cubic, sample):
        rules = self._rules_map(cubic)
        block = next((v for v in rules.values() if "agent-flow" in v), "")
        errors = []
        if not block:
            errors.append("no agent-flow rule")
        for token in ("agent-flow", "时间", "磁盘", "注入", "正例：", "反例："):
            if token not in block:
                errors.append(f"agent-flow rule misses {token}")
        if any(x in sample for x in ("SystemTime::now", "Instant::now", "std::time")):
            errors.append("agent-flow reads time")
        if any(x in sample for x in ("std::fs", "fs::read", "File::open")):
            errors.append("agent-flow reads disk")
        return errors

    def test_flow_is_pure(self):
        cubic = self._read("cubic.yaml")
        pure = "fn decide(state: &State, input: &Input, now_ms: u64) -> Step { decide(state, input, now_ms) }"
        self.assertEqual([], self._flow_errors(cubic, pure))
        self.assertTrue(self._flow_errors(cubic, "let t = SystemTime::now();"))
        self.assertTrue(self._flow_errors(cubic, "let b = std::fs::read(p)?;"))
        self.assertEqual([], self._flow_errors(cubic, "let now = input.now_ms;"))
        self.assertTrue(self._flow_errors(cubic.replace("agent-flow", "other-crate"), pure))
        self.assertTrue(self._flow_errors(cubic, "std::time::Instant::now()"))

    def _freeze_pick(self, root):
        r = subprocess.run(["git", "rev-list", "--first-parent", "--reverse", "HEAD"],
                           cwd=root, capture_output=True, text=True)
        if r.returncode != 0:
            return None
        for sha in r.stdout.splitlines():
            files = subprocess.run(["git", "ls-tree", "-r", "--name-only", sha],
                                   cwd=root, capture_output=True, text=True).stdout.splitlines()
            has1 = "docs/proposals/p15/06-workflow.md" in files
            has2 = "docs/proposals/p15/design/00-contract.md" in files
            has3 = any(re.fullmatch(r"docs/tasks/_?p15-0-box\.json", f) for f in files)
            if has1 and has2 and has3:
                return sha
        return None

    def _freeze_adr_errors(self, adr, readme, sha):
        errors = []
        if sha not in adr:
            errors.append("ADR 0025 does not carry the finalization commit")
        if re.search(r"<[^>]*提交号[^>]*>", adr):
            errors.append("ADR 0025 still has a placeholder")
        status = next((x for x in adr.splitlines() if x.startswith("- 状态：")), "")
        if "已定" not in status or "提议中" in status:
            errors.append("ADR 0025 status is not 已定")
        for token in ("定稿结论", "前六条", "三片", "#350", "#354", "#355"):
            if token not in adr:
                errors.append(f"ADR 0025 lacks finalization evidence {token}")
        row = next((x for x in readme.splitlines() if "[0025]" in x), "")
        if "已定" not in row or "提议中" in row:
            errors.append("README 0025 status is not 已定")
        return errors

    def _freeze_repo(self, tmp, order):
        root = pathlib.Path(tmp)
        git(root, "init", "-b", "main")
        def add(path, msg):
            write(root, path, "x\n")
            git(root, "add", "-A")
            git(root, "commit", "-m", msg)
            return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip()
        add("docs/proposals/p15/06-workflow.md", "slice1")
        second = add("docs/proposals/p15/design/00-contract.md", "slice2")
        third = add("docs/tasks/_p15-0-box.json", "slice3")
        if order == "slice3-first":
            git(root, "reset", "--hard", "HEAD~2")
            second = add("docs/tasks/_p15-0-box.json", "slice3")
            third = add("docs/proposals/p15/design/00-contract.md", "slice2")
        self_sha = add("docs/prompts/accept.md", "x48")
        later_sha = add("docs/later.txt", "later main")
        return root, third, self_sha, later_sha

    def test_freeze_unchanged(self):
        readme = self._read("docs/03-adr/README.md")
        adr = self._read("docs/03-adr/0025-p15-process.md")
        self.assertEqual([], self._freeze_adr_errors(adr, readme, self.FINAL))
        if subprocess.run(["git", "cat-file", "-e", self.FINAL], cwd=TOOLS.parent,
                          capture_output=True).returncode == 0:
            self.assertEqual(self.FINAL, self._freeze_pick(TOOLS.parent))
        good_adr = ("- 状态：已定，2026-12-27\n" + "定稿结论 前六条 三片 #350 #354 #355 " + self.FINAL + "\n")
        good_row = "| [0025](0025-p15-process.md) | x | 已定；2026-12-27 起 | x |\n"
        self.assertEqual([], self._freeze_adr_errors(good_adr, good_row, self.FINAL))
        for wrong in (good_adr.replace(self.FINAL, "0" * 40),
                      good_adr.replace(self.FINAL, "<合完填上提交号>"),
                      good_adr.replace("#355", ""),
                      good_adr.replace("已定", "提议中")):
            self.assertTrue(self._freeze_adr_errors(wrong, good_row, self.FINAL))
        self.assertTrue(self._freeze_adr_errors(good_adr, good_row.replace("已定", "提议中"), self.FINAL))
        for order in ("slice2-first", "slice3-first"):
            with tempfile.TemporaryDirectory() as tmp:
                root, freeze, self_sha, later = self._freeze_repo(tmp, order)
                self.assertEqual(freeze, self._freeze_pick(root))
                self.assertNotEqual(self_sha, self._freeze_pick(root))
                self.assertNotEqual(later, self._freeze_pick(root))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            git(root, "init", "-b", "main")
            write(root, "docs/proposals/p15/06-workflow.md", "x\n")
            write(root, "docs/proposals/p15/design/00-contract.md", "x\n")
            git(root, "add", "-A")
            git(root, "commit", "-m", "missing third slice")
            self.assertIsNone(self._freeze_pick(root))

    def _accept_errors(self, files):
        errors = []
        if set(files) != {"accept.md"}:
            errors.append("docs/prompts must contain only accept.md")
        text = files.get("accept.md", "")
        for token in ("owner", "Claude", "同一候选", "同头", "docs/proposals/p15/06-workflow.md",
                      "《06》", "7.1", "批零", "12", "各批", "原门", "docs/gates/",
                      "fix-first", "从头", "换候选", "伪证", "少步骤"):
            if token not in text:
                errors.append(f"accept.md lacks {token}")
        return errors

    def test_accept_prompt_only(self):
        d = TOOLS.parent / "docs/prompts"
        files = {p.name: p.read_text(encoding="utf-8") for p in d.iterdir() if p.is_file()} if d.is_dir() else {}
        self.assertEqual([], self._accept_errors(files))
        good = files.get("accept.md", "")
        for bad in ({}, {"accept.md": good, "old.md": "x"},
                    {"accept.md": good.replace("owner", "reviewer")},
                    {"accept.md": good.replace("同一候选", "某次结果")},
                    {"accept.md": good.replace("docs/gates/", "docs/whatever/")},
                    {"accept.md": good.replace("fix-first", "ok")},
                    {"accept.md": good.replace("换候选", "继续").replace("从头", "继续")},
                    {"accept.md": good.replace("伪证", "证据").replace("少步骤", "步骤")}):
            self.assertTrue(self._accept_errors(bad))


class FixX43X48Checks(unittest.TestCase):
    def _text(self, rel):
        return (TOOLS.parent / rel).read_text(encoding="utf-8")

    def test_diff_reports_rejects_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            empty = tmp / "empty.jsonl"
            one = tmp / "one.jsonl"
            empty.write_text("", encoding="utf-8")
            row = {"schema": 2, "task": "a", "agent": "openagent", "run": 1,
                   "exit": 0, "timed_out": False, "check": "pass", "seconds": 1,
                   "outside_changes": 0, "unauthorized": 0, "repeated_effects": 0,
                   "evidence": "ok", "grader": "g", "task_version": "v", "model": "m",
                   "budget": 1, "tools": "t", "seed": 1, "environment": "e"}
            one.write_text(json.dumps(row) + "\n", encoding="utf-8")
            for before, after in ((empty, empty), (empty, one), (one, empty)):
                r = subprocess.run([sys.executable, "-I", str(TOOLS.parent / "evals/report.py"),
                                    "--before", str(before), "--after", str(after), "--max-worse", "1"],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 2, f"{before.name}/{after.name}: {r.stdout}{r.stderr}")

    def test_agents_restricts_scaffolding_to_existing_edits(self):
        agents = self._text("AGENTS.md")
        r4 = agents.split("\n4. ", 1)[1].split("\n5. ", 1)[0]
        r6 = agents.split("\n6. ", 1)[1].split("\n\n", 1)[0]
        for block in (r4, r6):
            self.assertIn("主干上已有", block)
            self.assertIn("本卡 edits 明列", block)
            self.assertIn("本卡首个提交新写的测试一个字都不许改", block)

    def test_cubic_rules_scope_and_frozen_clause(self):
        cubic = self._text("cubic.yaml")
        r13 = cubic.split("\n    13. ", 1)[1].split("\n    14. ", 1)[0]
        self.assertIn("只要求 1.5 的卡", r13)
        self.assertIn("一期旧卡", r13)
        r7 = cubic.split("\n    7. ", 1)[1].split("\n    8. ", 1)[0]
        frozen = r7.split("冻结文件只许改", 1)[1].split("；", 1)[0]
        self.assertIn("生成块", frozen)
        self.assertIn("《05》", frozen)

    def test_docs_consistent_and_ci_history(self):
        runbook = self._text("docs/05-runbook.md")
        self.assertNotIn("没有在真仓库上实跑过", runbook)
        self.assertIn("已在真仓库跑过", runbook[:1200])
        spec = self._text("docs/04-spec/16-ci-and-gates.md")
        for old in ("下表的命令都没有在真的 CI 上跑过", "三个文件都没有在 CI 上实跑过"):
            self.assertNotIn(old, spec)
        self.assertIn("ci.yml", spec)
        self.assertTrue("旧注释" in spec and "历史记录" in spec)
        unverified = spec.split("### 1.11 没在本机验证过的命令", 1)[1].split("\n### ", 1)[0]
        self.assertNotIn("它们已随 Phase 0 的 PR 首次在 CI 上跑过", unverified)
        self.assertIn("最后一列", unverified)

    def test_cli_doc_mentions_os_box_platform_exception(self):
        text = self._text("docs/04-spec/11-cli.md")
        line = next(l for l in text.splitlines() if "平台相关的写法" in l)
        self.assertIn("os_signals.rs", line)
        self.assertIn("os_box.rs", line)


def mkcase(name="a_case", **kw):
    c = dict(name=name, kind="ok", given="g", when="w", then="确定的结果", where="self:tools/plan.py check")
    c.update(kw)
    return c


def mkcard(i, **kw):
    stage = kw.pop("stage", "1")
    cases = kw.pop("cases", [mkcase()])
    fields = {
        "id": i, "title": "t", "stage": stage, "tier": "normal", "size": "S", "what": "do it",
        "owns": [], "edits": [], "tests": [], "after": [], "covers": [], "read": [],
        "cases": cases, "red_cmd": "true", "green_cmd": "true",
        "contract": {"accept": "a", "reject": "b", "groups": [[1]], "bad_samples": []},
    }
    fields.update(kw)
    if "how" not in kw:
        fields["how"] = {
            "say": "做点真事让人用", "use": [], "change": [], "write": [],
            "steps": [{"do": "用 `tools/plan.py` 做事，产出结果", "green": [c["name"] for c in cases]}],
            "red": f"{cases[0]['name']} 先红",
        }
    return fields


class P15D01TrialChecks(unittest.TestCase):
    def _text(self, rel):
        p = TOOLS.parent / rel
        self.assertTrue(p.is_file(), f"missing {rel}")
        return p.read_text(encoding="utf-8")

    def _trial_errors(self, text):
        errors = []
        if "workflow_dispatch:" not in text:
            errors.append("trial.yml has no workflow_dispatch")
        head = text.split("permissions:", 1)[0]
        for bad in ("push:", "pull_request:", "schedule:"):
            if bad in head:
                errors.append(f"trial.yml self-triggers on {bad}")
        for token in ("script:", "system:", "userns:", "macos-15", "macos-15-intel",
                      "ubuntu-24.04-arm", "windows-2025", "tools/trial/", "run.sh", "Cargo.toml",
                      "RESULT ", "commit:", "runs-on: ${{ inputs.system }}", "uname -m",
                      "architecture mismatch", 'bash "$base/run.sh"', "cargo run --release --locked"):
            if token not in text:
                errors.append(f"trial.yml misses {token}")
        if "exit 1" not in text:
            errors.append("trial.yml never fails on missing script or RESULT fail")
        if "echo " in text and "RESULT" not in text.split("echo ", 1)[1][:80]:
            errors.append("trial.yml only echoes")
        return errors

    def test_trial_never_runs_by_itself(self):
        text = self._text(".github/workflows/trial.yml")
        self.assertEqual([], self._trial_errors(text))
        self.assertTrue(self._trial_errors(text.replace("workflow_dispatch:", "push:\n  branches: [main]\nworkflow_dispatch:", 1)))
        self.assertTrue(self._trial_errors(text.replace("RESULT ", "")))

    def _script_command(self, root, name):
        base = pathlib.Path(root) / "tools/trial" / name
        if (base / "run.sh").is_file():
            return ["bash", str(base / "run.sh")], None
        if (base / "Cargo.toml").is_file():
            return ["cargo", "run", "--release", "--locked", "--manifest-path", str(base / "Cargo.toml")], None
        avail = sorted(p.name for p in (pathlib.Path(root) / "tools/trial").iterdir() if p.is_dir())
        return None, f"no trial {name}; available: {', '.join(avail)}"

    def _receipt_errors(self, text, truth):
        lines = text.splitlines()
        errors = []
        if lines[:4] != [f"script: {truth['script']}", f"system: {truth['system']}",
                          f"userns: {truth.get('userns', '-')}", f"commit: {truth['commit']}"]:
            errors.append("bad four header lines")
        for line in lines[4:]:
            if line.startswith("RESULT ") and line.endswith(" fail"):
                errors.append("a RESULT failed")
        for need in truth.get("results", []):
            if f"RESULT {need} ok" not in lines and f"RESULT {need} fail" not in lines:
                errors.append(f"missing RESULT {need}")
        if truth.get("arch") and truth["arch"] not in text:
            errors.append("wrong architecture")
        if truth.get("arch") and f"arch: {truth['arch']}" not in lines:
            errors.append("wrong architecture")
        if truth.get("arch") and (len(lines) < 5 or lines[4] != f"arch: {truth['arch']}"):
            errors.append("wrong architecture")
        return errors

    def test_receipt_arch_only_allowed_on_fifth_line(self):
        truth = {"script": "line", "system": "windows-2025", "userns": "-", "commit": "abc123",
                 "arch": "x86_64", "results": []}
        good = "script: line\nsystem: windows-2025\nuserns: -\ncommit: abc123\narch: x86_64\n"
        self.assertEqual([], self._receipt_errors(good, truth))
        moved = ("script: line\nsystem: windows-2025\nuserns: -\ncommit: abc123\n"
                 "RESULT x ok\narch: x86_64\n")
        self.assertTrue(self._receipt_errors(moved, truth))

    def test_one_script_one_system(self):
        text = self._text(".github/workflows/trial.yml")
        self.assertEqual([], self._trial_errors(text))
        self.assertTrue(self._trial_errors(text.replace("runs-on: ${{ inputs.system }}", "runs-on: ubuntu-24.04")))
        self.assertTrue(self._trial_errors(text.replace('actual="$(uname -m)"', 'actual="$expect"')))
        self.assertTrue(self._trial_errors(text.replace('bash "$base/run.sh"', 'true')))
        self.assertTrue(self._trial_errors(text.replace("cargo run --release --locked", "true")))
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "tools/trial/skills/run.sh", "#!/bin/sh\n")
            write(tmp, "tools/trial/line/Cargo.toml", "[package]\nname='line'\n")
            cmd, err = self._script_command(tmp, "skills")
            self.assertIsNone(err)
            self.assertTrue(cmd[0] == "bash" and cmd[1].endswith("skills/run.sh"))
            cmd, err = self._script_command(tmp, "line")
            self.assertTrue(cmd[:4] == ["cargo", "run", "--release", "--locked"] and cmd[-1].endswith("line/Cargo.toml"))
            cmd, err = self._script_command(tmp, "nope")
            self.assertIsNone(cmd)
            self.assertIn("skills", err)
            self.assertIn("line", err)
        truth = {"script": "line", "system": "windows-2025", "userns": "-", "commit": "abc123",
                 "arch": "x86_64", "results": ["sqlite_builds_on_five_targets"]}
        good = "script: line\nsystem: windows-2025\nuserns: -\ncommit: abc123\nx86_64\nRESULT sqlite_builds_on_five_targets ok\n"
        good = good.replace("x86_64", "arch: x86_64")
        self.assertEqual([], self._receipt_errors(good, truth))
        self.assertTrue(self._receipt_errors(good.replace("abc123", "old"), truth))
        self.assertTrue(self._receipt_errors(good.replace("x86_64", "aarch64"), truth))
        self.assertTrue(self._receipt_errors(good.replace("arch: x86_64", "x86_64\narch: aarch64"), truth))
        self.assertTrue(self._receipt_errors(good.replace("RESULT sqlite_builds_on_five_targets ok", "RESULT sqlite_builds_on_five_targets fail"), truth))

    def _userns_errors(self, text):
        errors = []
        for token in ("kernel.apparmor_restrict_unprivileged_userns", "bubblewrap", "sysctl",
                      "locked", "open", "userns:", "-"):
            if token not in text:
                errors.append(f"userns recipe misses {token}")
        if "val=1" not in text.replace(" ", "") and "=1" not in text:
            errors.append("locked does not set 1")
        if "=0" not in text:
            errors.append("open does not set 0")
        return errors

    def test_locked_userns_is_a_choice(self):
        text = self._text(".github/workflows/trial.yml")
        self.assertEqual([], self._userns_errors(text))
        self.assertTrue(self._userns_errors(text.replace("bubblewrap", "bwrap")))
        self.assertTrue(self._userns_errors(text.replace("=0", "=1")))

    def _sqlite_pick_errors(self, toml, lock, adr, results):
        errors = []
        fail = [r for r in results if not r["ok"]]
        if fail:
            target, why = fail[0]["system"], fail[0]["why"]
            if "0.43.0" not in toml:
                errors.append("must retry with rusqlite 0.43.0")
            if 'name = "rusqlite"' not in lock or 'version = "0.43.0"' not in lock:
                errors.append("lock must use rusqlite 0.43.0")
            if "pick: rusqlite 0.43.0" not in adr or target not in adr or why not in adr:
                errors.append("ADR must record 0.43.0 pick and first failure")
        elif "pick: rusqlite 0.44.0" not in adr:
            errors.append("ADR must pick rusqlite 0.44.0")
        if len([r for r in results if not r["ok"]]) > 1 and "pick:" in adr:
            errors.append("two failed versions must not pick")
        return errors

    def test_older_sqlite_is_tried_the_same_way(self):
        toml = self._text("tools/trial/sqlite/Cargo.toml")
        lock = self._text("tools/trial/sqlite/Cargo.lock")
        main = self._text("tools/trial/sqlite/src/main.rs")
        adr = self._text("docs/proposals/p15/adr/0032-p15-dependencies.md")
        self.assertIn("rusqlite", toml)
        self.assertIn("bundled", toml)
        self.assertIn("backup", toml)
        self.assertIn("[workspace]", toml)
        self.assertIn("rusqlite", lock)
        self.assertIn('name = "trial-sqlite"', lock)
        self.assertIn('name = "libsqlite3-sys"', lock)
        for token in ("RESULT ", "integrity_check", "backup", "sqlx", "cargo", "metadata"):
            self.assertIn(token, main)
        t1 = next((line for line in adr.splitlines() if line.startswith("| T1 |")), "")
        self.assertRegex(t1, r"pick: rusqlite 0\.(44\.0|43\.0)")
        self.assertNotIn("还没跑", t1)
        ok = [{"system": s, "ok": True} for s in ("macos-15", "macos-15-intel", "ubuntu-24.04", "ubuntu-24.04-arm", "windows-2025")]
        good_toml = 'rusqlite = { version = "0.44.0", features = ["bundled", "backup"] }'
        good_lock = 'name = "rusqlite"\nversion = "0.44.0"'
        good_adr = "| T1 | ... | `P15-D01` | pick: rusqlite 0.44.0 |"
        self.assertEqual([], self._sqlite_pick_errors(good_toml, good_lock, good_adr, ok))
        bad = [dict(x) for x in ok]
        bad[3] = {"system": "ubuntu-24.04-arm", "ok": False, "why": "over budget"}
        bad_toml = 'rusqlite = { version = "0.43.0", features = ["bundled", "backup"] }'
        bad_lock = 'name = "rusqlite"\nversion = "0.43.0"'
        bad_adr = "| T1 | ... | `P15-D01` | pick: rusqlite 0.43.0; 0.44.0 ubuntu-24.04-arm over budget |"
        self.assertEqual([], self._sqlite_pick_errors(bad_toml, bad_lock, bad_adr, bad))
        self.assertTrue(self._sqlite_pick_errors(good_toml, good_lock, bad_adr, bad))
        self.assertTrue(self._sqlite_pick_errors(good_toml, good_lock, good_adr, bad))
        two_bad = [dict(bad[0], ok=False, why="build"), bad[3]]
        self.assertTrue(self._sqlite_pick_errors(good_toml, good_lock, good_adr, two_bad))


class FixTrialJobChecks(unittest.TestCase):
    def _text(self, rel):
        return (TOOLS.parent / rel).read_text(encoding="utf-8")

    def test_userns_only_open_or_locked(self):
        t = self._text(".github/workflows/trial.yml")
        self.assertIn("bad userns", t)
        self.assertRegex(t, r"case \"\$USERNS\" in\s+open\|locked")

    def test_build_failure_logs_before_exit(self):
        t = self._text(".github/workflows/trial.yml")
        self.assertIn("cat \"$out\"", t)
        self.assertRegex(t, r"(\|\| \{ cat \"\$out\"; exit 1; \})")

    def test_sqlx_requires_links_conflict(self):
        m = self._text("tools/trial/sqlite/src/main.rs")
        self.assertIn('links = \"sqlite3\"', m)

    def test_manual_job_description_lists_trial(self):
        m = self._text(".github/workflows/manual.yml")
        head = m.split("jobs:", 1)[0]
        self.assertIn("trial", head.split("description:", 1)[1].split("\n", 1)[0])

    def test_trial_userns_swap_build_log_and_bad_userns_exit(self):
        t = self._text(".github/workflows/trial.yml")

        def userns_swap_errors(text):
            locked = text.split('if [ "${{ inputs.userns }}" = "locked" ]; then', 1)[1].split("else", 1)[0]
            opened = text.split('if [ "${{ inputs.userns }}" = "locked" ]; then', 1)[1].split("else", 1)[1].split("fi", 1)[0]
            errors = []
            if "kernel.apparmor_restrict_unprivileged_userns=1" not in locked or "value=1" not in locked:
                errors += ["locked does not map to 1"]
            if "kernel.apparmor_restrict_unprivileged_userns=0" not in opened or "value=0" not in opened:
                errors += ["open does not map to 0"]
            return errors

        def build_log_errors(text):
            builds = [line for line in text.splitlines() if "cargo build " in line]
            errors = []
            if not builds:
                errors += ["no cargo build command found"]
            for line in builds:
                if '|| { cat "$out"; exit 1; }' not in line:
                    errors += [f"cargo build failure does not log before exit: {line.strip()}"]
            return errors

        def bad_userns_errors(text):
            block = text.split("- name: validate inputs", 1)[1].split("- name:", 1)[0]
            errors = []
            if "bad userns" not in block or "exit 1" not in block:
                errors += ["bad userns must print and exit nonzero"]
            return errors

        self.assertEqual([], userns_swap_errors(t))
        self.assertEqual([], build_log_errors(t))
        self.assertEqual([], bad_userns_errors(t))
        swapped = (t.replace("unprivileged_userns=1", "unprivileged_userns=TMP")
                   .replace("unprivileged_userns=0", "unprivileged_userns=1")
                   .replace("unprivileged_userns=TMP", "unprivileged_userns=0")
                   .replace("value=1", "value=TMP").replace("value=0", "value=1")
                   .replace("value=TMP", "value=0"))
        self.assertTrue(userns_swap_errors(swapped))
        build = [line for line in t.splitlines() if "cargo build " in line][0]
        self.assertTrue(build_log_errors(t.replace(build, build.replace('cat "$out"; ', ""), 1)))
        userns_block = t.split("- name: validate inputs", 1)[1].split("- name:", 1)[0]
        self.assertTrue(bad_userns_errors(t.replace(userns_block, userns_block.replace("; exit 1", ""), 1)))

    def test_arch_header_exact_and_triggers_only_manual(self):
        t = self._text(".github/workflows/trial.yml")
        self.assertIn("printf 'script: %s\\nsystem: %s\\nuserns: %s\\ncommit: %s\\narch: %s\\n'", t)
        on = t.split("\non:\n", 1)[1].split("\npermissions:", 1)[0]
        self.assertIn("workflow_dispatch:", on)
        self.assertIn("workflow_call:", on)
        for bad in ("push:", "pull_request:", "schedule:", "workflow_run:"):
            self.assertNotIn(bad, on)
        keys = set(re.findall(r"(?m)^  ([A-Za-z0-9_-]+):", on))
        self.assertEqual({"workflow_dispatch", "workflow_call"}, keys)

    def test_locked_maps_to_one_and_open_to_zero(self):
        t = self._text(".github/workflows/trial.yml")
        locked = t.split('if [ "${{ inputs.userns }}" = "locked" ]; then', 1)[1].split("else", 1)[0]
        self.assertIn("=1", locked)
        self.assertIn("value=1", locked)
        opened = t.split('if [ "${{ inputs.userns }}" = "locked" ]; then', 1)[1].split("else", 1)[1].split("fi", 1)[0]
        self.assertIn("=0", opened)
        self.assertIn("value=0", opened)


def base_root(tmp, files, extras=None):
    root = pathlib.Path(tmp)
    write(root, "docs/tasks/frozen.json", json.dumps({"frozen": [{"glob": "**", "by": "P0-G05"}]}))
    write(root, "docs/tasks/phase0.json", json.dumps({"tasks": [{
        "id": "P0-G05", "title": "old", "phase": 0, "tier": "strong", "size": "L", "owns": [],
        "creates": ["**", "tools/plan.py", "tools/gate.py", "tools/outer.py"], "tests": [], "read": [], "needs_real": [], "cases": [],
        "red_cmd": "true", "green_cmd": "true",
    }]}))
    for name, tasks in files.items():
        write(root, "docs/tasks/" + name, json.dumps({"tasks": tasks}, ensure_ascii=False))
    for rel, text in (extras or {}).items():
        write(root, rel, text)
    return root


class P15D27TrialChecks(unittest.TestCase):
    def _text(self, rel):
        p = TOOLS.parent / rel
        self.assertTrue(p.is_file(), f"missing {rel}")
        return p.read_text(encoding="utf-8")

    def _line_pick_errors(self, toml, lock, adr, results):
        errors = []
        failed = [r for r in results if not r["ok"]]
        if failed:
            r = failed[0]
            toml = toml if "[dependencies]" in toml else toml + "\n[dependencies]\n"
            if "crossterm" not in toml or "reedline" in toml.split("[dependencies]", 1)[1]:
                errors.append("must replace reedline with crossterm")
            if "name = \"crossterm\"" not in lock:
                errors.append("lock must contain crossterm")
            if not re.search(r"pick: crossterm \d", adr):
                errors.append("ADR must pick crossterm")
            if r["system"] not in adr or r["case"] not in adr:
                errors.append("ADR must record first failure")
        elif "pick: reedline 0.53.0" not in adr:
            errors.append("ADR must pick reedline 0.53.0")
        if len({r.get("version") for r in failed}) > 1 and "pick:" in adr:
            errors.append("two failed versions must not pick")
        errors = [e for e in errors if e.startswith("two failed")] if len({r.get("version") for r in failed}) > 1 else errors
        return errors

    def test_fallback_line_editor_is_tried_the_same_way(self):
        toml = self._text("tools/trial/line/Cargo.toml")
        lock = self._text("tools/trial/line/Cargo.lock")
        main = self._text("tools/trial/line/src/main.rs")
        adr = self._text("docs/proposals/p15/adr/0032-p15-dependencies.md")
        self.assertIn("reedline", toml)
        self.assertIn("default-features = false", toml)
        self.assertIn("[workspace]", toml)
        self.assertIn("reedline", lock)
        for token in ("RESULT ", "thirty_pasted_lines_are_one_message",
                      "wide_characters_keep_the_cursor", "woken_up_keeps_the_half_typed_text"):
            self.assertIn(token, main)
        t15 = next((line for line in adr.splitlines() if line.startswith("| T15 |")), "")
        self.assertRegex(t15, r"pick: (reedline 0\.53\.0|crossterm \d)")
        self.assertNotIn("还没跑", t15)
        good = "pick: reedline 0.53.0"
        ok = [{"system": s, "ok": True, "case": "x", "version": "reedline"}
              for s in ("macos-15", "macos-15-intel", "ubuntu-24.04", "ubuntu-24.04-arm", "windows-2025")]
        self.assertEqual([], self._line_pick_errors('reedline = { version = "0.53.0", default-features = false }',
                                                   'name = "reedline"', good, ok))
        bad = [dict(x) for x in ok]
        bad[4] = {"system": "windows-2025", "ok": False, "case": "thirty_pasted_lines_are_one_message", "version": "reedline"}
        self.assertEqual([], self._line_pick_errors('crossterm = "0.29"', 'name = "crossterm"',
                                                   "pick: crossterm 0.29; reedline windows-2025 thirty_pasted_lines_are_one_message", bad))
        self.assertTrue(self._line_pick_errors('reedline = "0.53.0"', 'name = "reedline"', good, bad))

    def test_trial_programs_really_run_the_library(self):
        for rel, crates in (("line", ("portable_pty", "reedline::|crossterm::")), ("mcp", ("rmcp::",))):
            main = self._text(f"tools/trial/{rel}/src/main.rs")
            self.assertEqual([], re.findall(r"RESULT [a-z_]+ ok", main), f"{rel}: result is hard-coded")
            for name in crates:
                self.assertRegex(main, name)
            self.assertNotRegex(main, r"let _\w* *(:[^=;]*)?= *(None|\(\))", f"{rel}: a dead line that only names the library")
            self.assertNotRegex(main, r"SELFTEST[^\n]*\n?[^\n]*if ok ", f"{rel}: a bad sample must really be run")
            self.assertRegex(main, r"SELFTEST \{", f"{rel}: every case is fed a bad sample first")
        line = self._text("tools/trial/line/src/main.rs")
        for want in (r"use_bracketed_paste\(true\)", r"run_edit_commands|crossterm::", r"cursor_position|cursor\(\)"):
            self.assertRegex(line, want)
        self.assertNotIn("[1;1R", line, "the terminal must answer with the real cursor")
        mcp, cargo = self._text("tools/trial/mcp/src/main.rs"), self._text("tools/trial/mcp/Cargo.toml")
        for want in (r"\.serve\(|serve_client", r"\.call_tool\(", r"ServiceError", r"poll_write", r"32 \* 1024 \* 1024|33_?554_?432"):
            self.assertRegex(mcp, want)
        self.assertRegex(cargo, r'"client"')
        self.assertRegex(cargo, r'"transport-async-rw"')

    def test_two_failed_editors_pick_nothing(self):
        bad = [{"system": "windows-2025", "ok": False, "case": "x", "version": v} for v in ("reedline", "crossterm")]
        lock = 'name = "crossterm"'
        self.assertEqual([], self._line_pick_errors('crossterm = "0.29"', lock, "windows-2025 x", bad))
        self.assertTrue(self._line_pick_errors('crossterm = "0.29"', lock, "pick: crossterm 0.29 windows-2025 x", bad))

    def test_what_the_library_cannot_do_is_written_by_hand(self):
        toml = self._text("tools/trial/mcp/Cargo.toml")
        lock = self._text("tools/trial/mcp/Cargo.lock")
        main = self._text("tools/trial/mcp/src/main.rs")
        adr = self._text("docs/proposals/p15/adr/0033-packs-hooks-remote.md")
        self.assertIn("rmcp", toml)
        self.assertIn("default-features = false", toml)
        self.assertIn("[workspace]", toml)
        self.assertIn("rmcp", lock)
        for token in ("RESULT ", "dropped_call_sends_cancel", "server_dies_midway_is_not_success",
                      "huge_line_does_not_eat_memory", "both_handshakes_even_slow",
                      "nothing_sent_is_told_apart", "requests_we_do_not_support_are_refused"):
            self.assertIn(token, main)
        self.assertIn("试验 T16", adr)
        for token in ("dropped_call_sends_cancel", "自己写"):
            self.assertIn(token, adr)
        self.assertNotIn("还没跑；写在 0033", adr)


def run_plan(root, *args, env=None):
    return subprocess.run([sys.executable, "-I", str(PLAN_PY), *args, "--root", str(root)],
                          capture_output=True, text=True, env=env)


def plan_module():
    import runpy
    return runpy.run_path(str(PLAN_PY))


def copy_repo(tmp):
    dst = pathlib.Path(tmp) / "repo"
    shutil_copytree(TOOLS.parent, dst, ignore=shutil_ignore(IGNORE_COPY))
    return dst


def shutil_copytree(src, dst, ignore=None):
    import shutil
    shutil.copytree(src, dst, ignore=ignore)


def shutil_ignore(names):
    import shutil
    return shutil.ignore_patterns(*sorted(names))


class P15GuardChecks(unittest.TestCase):
    def out(self, root, *args):
        return subprocess.run(["git", *GIT_ID, *args], cwd=root, capture_output=True, text=True).stdout

    def mk_repo(self, tmp, files=None, cards=None, p15=None):
        write(tmp, "README.md", "# tmp\n")
        for rel, text in (files or {}).items():
            write(tmp, rel, text)
        write(tmp, "docs/tasks/x.json", json.dumps({"tasks": cards or []}, ensure_ascii=False))
        if p15 is not None:
            write(tmp, "docs/tasks/p15-1-x.json", json.dumps({"tasks": p15}, ensure_ascii=False))
        git(tmp, "init", "-b", "main")
        git(tmp, "add", "-A")
        git(tmp, "commit", "-m", "init")
        git(tmp, "checkout", "-b", "task/P15-A02")

    def commit(self, tmp, files=None, msg="change"):
        git(tmp, "add", "-A")
        git(tmp, "commit", "-m", msg)

    def run_tool(self, tmp, script, task, extra=(), env=None):
        e = {k: v for k, v in os.environ.items() if k not in ("GITHUB_EVENT_PATH", "OA_PR")}
        if env:
            e.update(env)
        return subprocess.run([sys.executable, "-I", str(TOOLS / script), "--task", task,
                               "--base", "main", "--head", "HEAD", "--root", str(tmp), *extra],
                              capture_output=True, text=True, env=e)

    def card(self, i, **kw):
        c = {"id": i, "title": "t", "stage": "1", "tier": "normal", "size": "S",
             "owns": [], "edits": [], "tests": [], "fixtures": [], "after": [], "covers": [],
             "read": [], "cases": [], "red_cmd": "true", "green_cmd": "true", "what": "x",
             "contract": {"accept": "a", "reject": "b", "groups": [[1]], "bad_samples": []},
             "how": {"say": "s", "use": [], "change": [], "write": [],
                     "steps": [{"do": "d", "green": []}], "red": "r"}}
        c.update(kw)
        return c

    def fake_gh(self, tmp, timeline, comments):
        d = pathlib.Path(tmp) / "bin"
        d.mkdir(exist_ok=True)
        tl = pathlib.Path(tmp) / "tl.json"
        cm = pathlib.Path(tmp) / "cm.json"
        tl.write_text(json.dumps(timeline), encoding="utf-8")
        cm.write_text(json.dumps(comments), encoding="utf-8")
        gh = d / "gh"
        gh.write_text("#!/bin/sh\ncase \"$*\" in *timeline*) cat \"%s\";; *comments*) cat \"%s\";; *) exit 1;; esac\n" % (tl, cm))
        gh.chmod(0o755)
        return {"PATH": str(d) + os.pathsep + os.environ["PATH"],
                "GITHUB_REPOSITORY": "123oqwe/openagent", "OA_PR": "123"}

    def test_normal_card_may_edit_old_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            card = self.card("P15-B11", edits=["crates/agent-cli/src/open.rs"], tests=["crates/agent-cli/tests/open.rs"])
            self.mk_repo(tmp, {"crates/agent-cli/src/open.rs": "old\n"}, [card])
            write(tmp, "crates/agent-cli/src/open.rs", "new\n")
            write(tmp, "crates/agent-cli/tests/open.rs", "ok\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-B11")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("越界 0 个", r.stdout)

    def test_file_outside_the_card_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            card = self.card("P15-B11", edits=["crates/agent-cli/src/open.rs"], tests=["crates/agent-cli/tests/open.rs"])
            self.mk_repo(tmp, {"crates/agent-cli/src/open.rs": "old\n"}, [card])
            write(tmp, "crates/agent-cli/src/open.rs", "new\n")
            write(tmp, "crates/agent-cli/src/run.rs", "new\n")
            write(tmp, "crates/agent-cli/tests/open.rs", "ok\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-B11")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("run.rs", out)
            self.assertNotIn("open.rs", out)

    def test_skeleton_is_checked_too(self):
        with tempfile.TemporaryDirectory() as tmp:
            cards = [self.card("P15-G01", creates=["crates/a/src/lib.rs"], edits=["Cargo.toml"], tests=[]),
                     self.card("P15-L03", edits=["crates/a/src/x.rs"], tests=[])]
            self.mk_repo(tmp, {"Cargo.toml": "x\n", "install/install.sh": "#!/bin/sh\n"}, cards)
            write(tmp, "install/install.sh", "changed\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-G01")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("install/install.sh", out)
            self.assertEqual(self.run_tool(tmp, "check_paths.py", "P15-G01a").returncode, 1)
            self.assertEqual(self.run_tool(tmp, "check_paths.py", "P15-L03a").returncode, 1)
            real = real_cards()
            self.assertIn("P15-G01", real)
            self.assertNotIn("P15-G01a", real)

    def test_regenerated_spec_is_in_bounds(self):
        spec = "# 07\n\n<!-- include: crates/agent-std/models.toml -->\n```toml\na = 1\n```\n"
        with tempfile.TemporaryDirectory() as tmp:
            card = self.card("P15-M01", edits=["crates/agent-std/models.toml"], tests=[])
            self.mk_repo(tmp, {"crates/agent-std/models.toml": "a = 1\n",
                               "docs/04-spec/07-std-providers.md": spec}, [card])
            write(tmp, "crates/agent-std/models.toml", "a = 2\n")
            write(tmp, "docs/04-spec/07-std-providers.md", spec.replace("a = 1", "a = 2"))
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-M01")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_hand_edited_spec_is_refused(self):
        spec = "# 07\n\n<!-- include: crates/agent-std/models.toml -->\n```toml\na = 1\n```\n"
        with tempfile.TemporaryDirectory() as tmp:
            card = self.card("P15-M01", edits=["crates/agent-std/models.toml"], tests=[])
            self.mk_repo(tmp, {"crates/agent-std/models.toml": "a = 1\n",
                               "docs/04-spec/07-std-providers.md": spec}, [card])
            write(tmp, "crates/agent-std/models.toml", "a = 2\n")
            write(tmp, "docs/04-spec/07-std-providers.md", "# 08\n\n" + spec.split("\n", 2)[2].replace("a = 1", "a = 2"))
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-M01")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("docs/04-spec/07-std-providers.md", out)
            self.assertNotIn("models.toml", out)

    def test_old_trunk_cards_still_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = {"id": "P1-X45", "phase": 1, "trunk": True, "owns": [], "tests": []}
            self.mk_repo(tmp, {}, [old])
            write(tmp, "README.md", "changed\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P1-X45")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, {"p15-1-x.json": [mkcard("P15-E01")]})
            path = pathlib.Path(root) / "docs/tasks/p15-1-x.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["tasks"][0]["trunk"] = True
            path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            r = run_plan(root, "check")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("trunk is only for phase 0 and 1 cards", out)

    def test_trunk_only_counts_unmodified_baseline_card(self):
        old = {"id": "P1-X45", "phase": 1, "trunk": True, "owns": [], "tests": []}
        new = {"id": "P1-K99", "phase": 1, "trunk": True, "owns": [], "tests": []}
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {}, [])
            write(tmp, "docs/tasks/x.json", json.dumps({"tasks": [new]}))
            write(tmp, "README.md", "changed\n")
            self.commit(tmp)
            for script in ("check_paths.py", "check_tdd.py"):
                r = self.run_tool(tmp, script, "P1-K99")
                self.assertEqual(r.returncode, 1, script + r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {}, [old])
            write(tmp, "docs/tasks/x.json", json.dumps({"tasks": [dict(old, notes="changed")]}))
            write(tmp, "README.md", "changed\n")
            self.commit(tmp)
            for script in ("check_paths.py", "check_tdd.py"):
                r = self.run_tool(tmp, script, "P1-X45")
                self.assertEqual(r.returncode, 1, script + r.stdout + r.stderr)

    def test_empty_tool_test_file_waived_only_for_comments(self):
        def make(tmp, body):
            root = pathlib.Path(tmp)
            (root / "tools/tests").mkdir(parents=True)
            (root / "tools/selftest.sh").write_text((TOOLS / "selftest.sh").read_text(encoding="utf-8"), encoding="utf-8")
            lane = root / "tools/lane_sim"
            lane.mkdir()
            (lane / "run.sh").write_text(
                "#!/bin/sh\n"
                "if [ \"$1\" = \"no-such-scenario\" ]; then\n"
                "  echo \"没有这个场景：no-such-scenario\" >&2\n  exit 2\nfi\nexit 0\n", encoding="utf-8")
            (root / "evals").mkdir()
            (root / "evals/test_graders.sh").write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            (root / "tools/tests/test_empty.py").write_text(body, encoding="utf-8")
            return subprocess.run(["bash", "tools/selftest.sh"], cwd=root, capture_output=True, text=True)

        with tempfile.TemporaryDirectory() as tmp:
            r = make(tmp, "# only comments\n\n  # another\n")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("空的，等哪张卡来填", r.stdout + r.stderr)
        for body in ("import unittest\nclass T(unittest.TestCase):\n    pass\n",
                     "# comment\ndef test_x():\n    pass\n"):
            with tempfile.TemporaryDirectory() as tmp:
                r = make(tmp, body)
                self.assertEqual(r.returncode, 1, body + r.stdout + r.stderr)

    def test_nested_block_comments_are_counted(self):
        cp = runpy.run_path(str(TOOLS / "check_paths.py"))
        text = "before();\n/* outer\n   /* inner */\n   hidden();\n*/\nkeep();\n"
        out = cp["_no_block_comments"](text)
        self.assertIn("keep();", out)
        self.assertNotIn("hidden", out)
        self.assertNotIn("inner", out)
        self.assertEqual(out.count("\n"), text.count("\n"))

    def test_typed_const_static_literals_are_frozen(self):
        cases = (
            ("let want: u32 = 5;", "#[test]\nfn old_case() {\n    %s\n    assert_eq!(f(), want);\n}\n", True),
            ("const WANT: u32 = 5;", "%s\n#[test]\nfn old_case() {\n    assert_eq!(f(), WANT);\n}\n", False),
            ("static WANT: u32 = 5;", "%s\n#[test]\nfn old_case() {\n    assert_eq!(f(), WANT);\n}\n", False),
        )
        for old_line, template, inside in cases:
            old = template % old_line
            new = old.replace(old_line, old_line.replace("5", "6"))
            with tempfile.TemporaryDirectory() as tmp:
                card = self.card("P15-A02", edits=["crates/a/tests/old.rs"], tests=[])
                self.mk_repo(tmp, {"crates/a/tests/old.rs": old}, [card])
                write(tmp, "crates/a/tests/old.rs", new)
                self.commit(tmp)
                r = self.run_tool(tmp, "check_paths.py", "P15-A02")
                self.assertEqual(r.returncode, 1, old_line + r.stdout + r.stderr)
                self.assertIn("literal changed", r.stdout + r.stderr)

    def test_final_head_keeps_late_submitted_tests_and_samples(self):
        def build(replaces=None):
            with tempfile.TemporaryDirectory() as tmp:
                card = self.card("P15-A02", tests=["crates/a/tests/new.rs"], owns=["crates/a/src/a.rs"],
                                 fixtures=["tests/data/sample.json"], cases=[mkcase("first_case")],
                                 replaces=replaces or [])
                self.mk_repo(tmp, {}, [card])
                first = "#[test]\nfn first_case() {\n    assert_eq!(1, 1);\n}\n"
                write(tmp, "crates/a/tests/new.rs", first)
                self.commit(tmp)
                write(tmp, "crates/a/src/a.rs", "impl\n")
                write(tmp, "crates/a/tests/new.rs", first + "#[test]\nfn later_case() {\n    assert_eq!(2, 2);\n}\n")
                write(tmp, "tests/data/sample.json", "{}\n")
                self.commit(tmp)
                git(tmp, "checkout", "-b", "side")
                write(tmp, "side.txt", "x\n")
                self.commit(tmp)
                git(tmp, "checkout", "task/P15-A02")
                git(tmp, "merge", "--no-commit", "--no-ff", "side")
                replacement = "#[test]\nfn other_case() {\n    assert_eq!(3, 3);\n}\n" if replaces else ""
                write(tmp, "crates/a/tests/new.rs", first + replacement)
                if not replaces:
                    (pathlib.Path(tmp) / "tests/data/sample.json").unlink()
                self.commit(tmp, msg="merge")
                r = self.run_tool(tmp, "check_tdd.py", "P15-A02")
                return r.returncode, r.stdout + r.stderr

        rc, out = build()
        self.assertEqual(rc, 1, out)
        self.assertIn("later_case", out)
        self.assertIn("tests/data/sample.json", out)
        rc, out = build(replaces=[{"test": "crates/a/tests/new.rs::later_case", "by": "other_case"}])
        self.assertEqual(rc, 0, out)

    def test_p15_has_no_skeleton_bypass(self):
        def run_case(card, commits, proof=None):
            with tempfile.TemporaryDirectory() as tmp:
                self.mk_repo(tmp, {"crates/a/src/a.rs": "old\n", "crates/a/src/lib.rs": "old\n"}, [card])
                for files in commits:
                    for rel, text in files.items():
                        write(tmp, rel, text)
                    self.commit(tmp)
                extra, env = (), None
                if proof is not None:
                    pp = pathlib.Path(tmp) / "proof.json"
                    pp.write_text(json.dumps(dict(proof, commit=self.out(tmp, "rev-parse", "HEAD").strip())), encoding="utf-8")
                    extra = ("--proof", str(pp))
                r = self.run_tool(tmp, "check_tdd.py", card["id"], extra=extra, env=env)
                return r.returncode, r.stdout + r.stderr

        normal = self.card("P15-A02", tests=["crates/a/tests/new.rs"], owns=["crates/a/src/a.rs"],
                           cases=[mkcase("a_case")])
        rc, out = run_case(normal, [{"crates/a/src/a.rs": "impl\n"}])
        self.assertEqual(rc, 1, out)
        skeleton = self.card("P15-G02", creates=["crates/a/src/lib.rs"], tests=[],
                             cases=[mkcase("g_one"), mkcase("g_two")])
        rc, out = run_case(skeleton, [{"crates/a/src/lib.rs": "impl\n"}])
        self.assertEqual(rc, 1, out)
        gate = self.card("P15-X06", kind="gate", edits=["crates/a/src/a.rs"], tests=[])
        rc, out = run_case(gate, [{"crates/a/src/a.rs": "impl\n"}])
        self.assertEqual(rc, 1, out)
        tests_card = self.card("P15-L10", kind="tests", tests=["crates/a/tests/new.rs"])
        rc, out = run_case(tests_card, [{"crates/a/src/a.rs": "impl\n"}])
        self.assertEqual(rc, 1, out)
        rc, out = run_case(normal, [{"crates/a/tests/new.rs": "test\n"}, {"crates/a/src/a.rs": "impl\n"}],
                           {"cases": {"a_case": {"status": "failed", "assertion": False}}})
        self.assertEqual(rc, 1, out)
        self.assertIn("compile failure", out)
        rc, out = run_case(skeleton, [{"crates/a/tests/new.rs": "test\n"}, {"crates/a/src/lib.rs": "impl\n"}],
                           {"cases": {"g_one": {"status": "passed"}, "g_two": {"status": "passed"}}})
        self.assertEqual(rc, 1, out)
        self.assertIn("passed on the first round", out)
        guard = self.card("P15-A03", tests=["crates/a/tests/new.rs"], owns=["crates/a/src/a.rs"],
                          cases=[mkcase("guard_case", expect="pass")])
        rc, out = run_case(guard, [{"crates/a/tests/new.rs": "test\n"}, {"crates/a/src/a.rs": "impl\n"}],
                           {"cases": {"guard_case": {"status": "failed", "assertion": True}}})
        self.assertEqual(rc, 1, out)
        self.assertIn("expect: pass must be green", out)
        rc, out = run_case(guard, [{"crates/a/tests/new.rs": "test\n"}, {"crates/a/src/a.rs": "impl\n"}],
                           {"cases": {"guard_case": {"status": "passed"}}})
        self.assertEqual(rc, 1, out)
        self.assertIn("red after a directed break", out)

    def test_old_tests_only_grow(self):
        old = "#[test]\nfn old_case() {\n    assert_eq!(1, 1);\n}\n"
        new = "#[test]\nfn new_case() {\n    assert_eq!(2, 2);\n}\n"
        proof_data = {"cases": {"new_case": {"status": "failed", "assertion": True}}}

        def check_with(mutator=None):
            with tempfile.TemporaryDirectory() as tmp:
                card = self.card("P15-A02", tests=["crates/a/tests/new.rs"], owns=["crates/a/src/a.rs"],
                                 cases=[mkcase("new_case")])
                self.mk_repo(tmp, {"crates/a/tests/old.rs": old}, [card])
                write(tmp, "crates/a/tests/new.rs", new)
                self.commit(tmp)
                write(tmp, "crates/a/src/a.rs", "impl\n")
                self.commit(tmp)
                if mutator:
                    mutator(tmp)
                    self.commit(tmp)
                pp = pathlib.Path(tmp) / "proof.json"
                pp.write_text(json.dumps(dict(proof_data, commit=self.out(tmp, "rev-parse", "HEAD").strip())), encoding="utf-8")
                r = self.run_tool(tmp, "check_tdd.py", "P15-A02", extra=("--proof", str(pp)))
                return r.returncode, r.stdout + r.stderr

        rc, out = check_with(lambda t: (pathlib.Path(t) / "crates/a/tests/new.rs").unlink())
        self.assertEqual(rc, 1, out)
        rc, out = check_with(lambda t: write(t, "crates/a/tests/new.rs", new.replace("2, 2", "2, 3")))
        self.assertEqual(rc, 1, out)
        rc, out = check_with(lambda t: write(t, "crates/a/tests/new.rs", "#[ignore]\n" + new))
        self.assertEqual(rc, 1, out)
        rc, out = check_with(lambda t: write(t, "crates/a/tests/new.rs", new.replace("new_case", "renamed_case")))
        self.assertEqual(rc, 1, out)
        rc, out = check_with(lambda t: write(t, "crates/a/tests/new.rs", "#[cfg(unix)]\n" + new))
        self.assertEqual(rc, 1, out)
        self.assertEqual(check_with(None)[0], 0)
        rc, out = check_with(lambda t: write(t, "crates/a/tests/new.rs", new + "\n#[test]\nfn extra_case() {\n    assert_eq!(3, 3);\n}\n"))
        self.assertEqual(rc, 0, out)
        with tempfile.TemporaryDirectory() as tmp:
            card = self.card("P15-A02", tests=["crates/a/tests/new.rs"], owns=["crates/a/src/a.rs"])
            self.mk_repo(tmp, {"crates/a/tests/old.rs": old}, [card])
            write(tmp, "crates/a/tests/old.rs", old.replace("    assert_eq!(1, 1);\n", ""))
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-A02")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("crates/a/tests/old.rs", out)

    def test_samples_belong_to_a_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            card = self.card("P15-A02", fixtures=["tests/data/s100/"], tests=[])
            self.mk_repo(tmp, {}, [card])
            write(tmp, "tests/data/s100/a.json", "1\n")
            write(tmp, "tests/data/s100/b.json", "2\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-A02")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {}, [self.card("P15-A02", tests=[])])
            write(tmp, "crates/agent-std/tests/data/new.txt", "x\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-A02")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("new samples go to tests/data/", out)
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {"crates/agent-std/tests/data/sample.json": "old\n"},
                         [self.card("P15-A02", tests=[])])
            write(tmp, "crates/agent-std/tests/data/sample.json", "new\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-A02")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("samples on main never change", out)
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {"crates/agent-std/tests/data/sample.json": "old\n"},
                         [self.card("P15-A02", tests=[])])
            write(tmp, "crates/agent-std/tests/data/sample.json", "new\n")
            self.commit(tmp)
            sha = self.out(tmp, "rev-parse", "HEAD").strip()
            env = self.fake_gh(tmp, [{"event": "labeled", "label": {"name": "golden-ok"},
                                      "actor": {"login": "123oqwe"}, "performed_via_github_app": None,
                                      "created_at": "2099-01-01T00:00:00Z"}],
                               [{"user": {"login": "123oqwe"}, "body": f"ok golden-ok {sha}"}])
            r = self.run_tool(tmp, "check_paths.py", "P15-A02", env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {"crates/agent-std/tests/data/sample.json": "old\n"},
                         [self.card("P15-A02", tests=[])])
            write(tmp, "crates/agent-std/tests/data/sample.json", "new\n")
            self.commit(tmp)
            sha = self.out(tmp, "rev-parse", "HEAD").strip()
            env = self.fake_gh(tmp, [{"event": "labeled", "label": {"name": "golden-ok"},
                                      "actor": {"login": "123oqwe"}, "performed_via_github_app": None,
                                      "created_at": "2000-01-01T00:00:00Z"}],
                               [{"user": {"login": "123oqwe"}, "body": f"ok golden-ok {sha}"}])
            r = self.run_tool(tmp, "check_paths.py", "P15-A02", env=env)
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn(f"golden-ok was set before {sha[:7]}", out)
        with tempfile.TemporaryDirectory() as tmp:
            card = mkcard("P15-E01", fixtures=["crates/agent-std/tests/data/x/"])
            root = base_root(tmp, {"p15-1-x.json": [card]})
            r = run_plan(root, "check")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("P15-E01", out)

    def test_old_trunk_cards_skip_tdd_too(self):
        with tempfile.TemporaryDirectory() as tmp:
            old = {"id": "P1-X45", "phase": 1, "trunk": True, "owns": [], "tests": []}
            p15 = self.card("P15-L07", trunk=True, tests=["crates/a/tests/t.rs"])
            self.mk_repo(tmp, {"crates/a/tests/t.rs": "x\n"}, [old], [p15])
            write(tmp, "README.md", "changed\n")
            self.commit(tmp)
            r1 = self.run_tool(tmp, "check_tdd.py", "P1-X45")
            out1 = r1.stdout + r1.stderr
            self.assertEqual(r1.returncode, 0, out1)
            self.assertIn("主干卡", out1)
            r2 = self.run_tool(tmp, "check_tdd.py", "P15-L07")
            self.assertEqual(r2.returncode, 1, r2.stdout + r2.stderr)

    def test_skeleton_may_fill_in_old_places(self):
        env_test = "fn f() {\n    assert_eq!(1, 1);\n}\n"
        with tempfile.TemporaryDirectory() as tmp:
            card = self.card("P15-G02", creates=["crates/a/src/lib.rs"], tests=[])
            self.mk_repo(tmp, {"crates/agent-runtime/src/driver.rs": "pub fn make() { A {}; }\n",
                               "crates/agent-std/tests/env_local.rs": env_test,
                               "docs/proposals/p15/design/box.md": "## s\nold\n"}, [card])
            write(tmp, "crates/agent-runtime/src/driver.rs", "pub fn make() { A { x: 1 }; }\n")
            write(tmp, "crates/agent-std/tests/env_local.rs", "fn f() {\n    let x = 1;\n    assert_eq!(1, 1);\n}\n")
            write(tmp, "docs/proposals/p15/design/box.md", "## s\n已搬到\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-G02")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            card = self.card("P15-G02", creates=["crates/a/src/lib.rs"], tests=[])
            self.mk_repo(tmp, {"crates/agent-std/tests/env_local.rs": env_test}, [card])
            write(tmp, "crates/agent-std/tests/env_local.rs", "fn f() {\n}\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-G02")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("crates/agent-std/tests/env_local.rs", out)
            self.assertIn("assert_eq!", out)

    def test_a_new_tool_test_runs_without_being_listed(self):
        py_fail = ("import os, pathlib, unittest\n"
                   "pathlib.Path(os.environ['OA_MARKERS'], 'py').write_text('ran')\n"
                   "class T(unittest.TestCase):\n    def test_fail(self):\n        self.assertEqual(1, 2)\n")
        py_ok = py_fail.replace("self.assertEqual(1, 2)", "self.assertEqual(1, 1)")
        sh_fail = "#!/bin/sh\necho ran >> \"$OA_MARKERS/sh\"\nexit 1\n"
        sh_ok = sh_fail.replace("exit 1", "exit 0")

        def make(tmp, py=None, sh=None, br=None):
            root = pathlib.Path(tmp)
            (root / "tools/tests").mkdir(parents=True)
            (root / "tools/selftest.sh").write_text((TOOLS / "selftest.sh").read_text(encoding="utf-8"), encoding="utf-8")
            lane = root / "tools/lane_sim"
            lane.mkdir()
            (lane / "run.sh").write_text(
                "#!/bin/sh\necho \"lane:$*\" >> \"$OA_LOG\"\n"
                "if [ \"$1\" = \"no-such-scenario\" ]; then\n"
                "  if [ \"$OA_BREAK\" = \"unknown\" ]; then exit 0; fi\n"
                "  echo \"没有这个场景：no-such-scenario\" >&2\n  exit 2\nfi\n"
                "if [ \"$OA_BREAK\" = \"lane\" ]; then exit 1; fi\nexit 0\n", encoding="utf-8")
            (root / "evals").mkdir()
            (root / "evals/test_graders.sh").write_text(
                "#!/bin/sh\necho \"grader:$*\" >> \"$OA_LOG\"\n"
                "if [ \"$OA_BREAK\" = \"grader\" ] && [ -z \"$1\" ]; then exit 1; fi\nexit 0\n", encoding="utf-8")
            if py is not None:
                (root / "tools/tests/test_x.py").write_text(py, encoding="utf-8")
            if sh is not None:
                (root / "tools/tests/test_y.sh").write_text(sh, encoding="utf-8")
            markers = root / "markers"
            markers.mkdir()
            log = root / "log.txt"
            log.write_text("", encoding="utf-8")
            e = dict(os.environ, OA_MARKERS=str(markers), OA_LOG=str(log), OA_BREAK=br or "")
            return root, markers, log, e

        def run(root, env):
            r = subprocess.run(["bash", "tools/selftest.sh"], cwd=root, capture_output=True, text=True, env=env)
            return r.returncode, r.stdout + r.stderr

        with tempfile.TemporaryDirectory() as tmp:
            root, markers, log, e = make(tmp, py_fail, sh_fail)
            rc, out = run(root, e)
            self.assertEqual(rc, 1, out)
            self.assertIn("test_x.py", out)
            self.assertIn("test_y.sh", out)
            self.assertTrue((markers / "py").exists())
            self.assertTrue((markers / "sh").exists())
            txt = log.read_text(encoding="utf-8")
            self.assertEqual(txt.count("lane:"), 2)
            self.assertEqual(txt.count("grader:"), 2)
            (root / "tools/tests/test_x.py").unlink()
            (root / "tools/tests/test_y.sh").unlink()
            rc, out = run(root, e)
            self.assertEqual(rc, 0, out)

        for py, sh, want in ((py_fail, sh_ok, 1), (py_ok, sh_fail, 1), (py_ok, sh_ok, 0)):
            with tempfile.TemporaryDirectory() as tmp:
                root, markers, log, e = make(tmp, py, sh)
                rc, out = run(root, e)
                self.assertEqual(rc, want, out)
                self.assertTrue((markers / "py").exists())
                self.assertTrue((markers / "sh").exists())
                txt = log.read_text(encoding="utf-8")
                self.assertEqual(txt.count("lane:"), 2)
                self.assertEqual(txt.count("grader:"), 2)

        for br in ("lane", "unknown", "grader"):
            with tempfile.TemporaryDirectory() as tmp:
                root, markers, log, e = make(tmp, py_ok, sh_ok, br)
                rc, out = run(root, e)
                self.assertEqual(rc, 1, out)

    def test_fix_main_brings_its_own_card(self):
        def scenario(extra_cards=(), modify_old=False, with_label=True, label_owner=True):
            with tempfile.TemporaryDirectory() as tmp:
                base = [self.card("P15-L07", owns=["crates/a/src/l07.rs"], tests=[])]
                self.mk_repo(tmp, {"crates/a/src/budget.rs": "old\n"}, base)
                head = list(base) + [self.card("P15-L90", kind="fix", owns=["crates/a/src/budget.rs"], tests=[])] + list(extra_cards)
                if modify_old:
                    head[0] = dict(head[0], cases=[mkcase("loosened")])
                write(tmp, "docs/tasks/x.json", json.dumps({"tasks": head}, ensure_ascii=False))
                write(tmp, "crates/a/src/budget.rs", "new\n")
                self.commit(tmp)
                env = None
                if with_label:
                    sha = self.out(tmp, "rev-parse", "HEAD").strip()
                    actor = "123oqwe" if label_owner else "lane3"
                    timeline = [{"event": "labeled", "label": {"name": "fix-main"},
                                 "actor": {"login": actor}, "performed_via_github_app": None,
                                 "created_at": "2099-01-01T00:00:00Z"}]
                    comments = [{"user": {"login": "123oqwe"}, "body": f"ok fix-main {sha}"}] if label_owner else []
                    env = self.fake_gh(tmp, timeline, comments)
                r = self.run_tool(tmp, "check_paths.py", "P15-L07", env=env)
                return r.returncode, r.stdout + r.stderr

        rc, out = scenario()
        self.assertEqual(rc, 0, out)
        rc, out = scenario(extra_cards=[self.card("P15-L91", kind="fix", tests=[])])
        self.assertEqual(rc, 1, out)
        self.assertIn("one new card per fix", out)
        rc, out = scenario(modify_old=True)
        self.assertEqual(rc, 1, out)
        self.assertIn("a fix may only add its own card", out)
        rc, out = scenario(with_label=False)
        self.assertEqual(rc, 1, out)
        self.assertIn("cards and code go in separate pull requests", out)
        rc, out = scenario(label_owner=False)
        self.assertEqual(rc, 1, out)
        self.assertIn("fix-main was not set by the dispatcher", out)

    def test_fix_main_how_checked_only_own_row(self):
        def scenario(tamper=False):
            with tempfile.TemporaryDirectory() as tmp:
                base = [self.card("P15-L07", owns=["crates/a/src/l07.rs"], tests=[])]
                self.mk_repo(tmp, {"crates/a/src/budget.rs": "old\n",
                                   "docs/proposals/p15/how-checked.json": '{"P15-L07": {"head": "old"}}\n'}, base)
                head = list(base) + [self.card("P15-L90", kind="fix", owns=["crates/a/src/budget.rs"], tests=[])]
                write(tmp, "docs/tasks/x.json", json.dumps({"tasks": head}, ensure_ascii=False))
                hc = {"P15-L07": {"head": "old"}, "P15-L90": {"head": "new"}} if not tamper else {"P15-L07": {"head": "tampered"}, "P15-L90": {"head": "new"}}
                write(tmp, "docs/proposals/p15/how-checked.json", json.dumps(hc) + "\n")
                write(tmp, "crates/a/src/budget.rs", "new\n")
                self.commit(tmp)
                sha = self.out(tmp, "rev-parse", "HEAD").strip()
                timeline = [{"event": "labeled", "label": {"name": "fix-main"},
                             "actor": {"login": "123oqwe"}, "performed_via_github_app": None,
                             "created_at": "2099-01-01T00:00:00Z"}]
                comments = [{"user": {"login": "123oqwe"}, "body": f"ok fix-main {sha}"}]
                env = self.fake_gh(tmp, timeline, comments)
                r = self.run_tool(tmp, "check_paths.py", "P15-L07", env=env)
                return r.returncode, r.stdout + r.stderr
        rc, out = scenario()
        self.assertEqual(rc, 0, out)
        rc, out = scenario(tamper=True)
        self.assertEqual(rc, 1, out)
        self.assertIn("docs/proposals/p15/how-checked.json", out)

    def test_scaffold_how_change_wiring_both_scripts(self):
        def run(named):
            with tempfile.TemporaryDirectory() as tmp:
                card = self.card("P15-A02", owns=["crates/a/src/a.rs"], edits=["crates/a/tests/x.rs"],
                                 tests=["crates/a/tests/x.rs"])
                card["how"]["change"] = ([{"file": "crates/a/tests/x.rs", "at": "want", "to": "x"}] if named else [])
                old = "fn want() -> i32 {\n42\n}\n#[test]\nfn t() { assert_eq!(f(), want()); }\n"
                self.mk_repo(tmp, {"crates/a/src/a.rs": "old\n", "crates/a/tests/x.rs": old}, [card])
                write(tmp, "crates/a/tests/x.rs", old.replace("42", "43"))
                self.commit(tmp)
                write(tmp, "crates/a/src/a.rs", "impl\n")
                self.commit(tmp)
                r1 = self.run_tool(tmp, "check_paths.py", "P15-A02")
                r2 = self.run_tool(tmp, "check_tdd.py", "P15-A02")
                return r1.returncode, r2.returncode, r1.stdout + r1.stderr + r2.stdout + r2.stderr
        c1, c2, out = run(True)
        self.assertEqual((c1, c2), (0, 0), out)
        c1, c2, out = run(False)
        self.assertEqual((c1, c2), (1, 1), out)
        self.assertIn("helper value changed or removed in want", out)

    def test_no_lane_scratch_in_main(self):
        with tempfile.TemporaryDirectory() as tmp:
            card = self.card("P15-A02", tests=["crates/a/tests/new.rs"], owns=["crates/a/src/a.rs"])
            self.mk_repo(tmp, {}, [card])
            write(tmp, "crates/a/tests/new.rs", "test\n")
            self.commit(tmp)
            write(tmp, "crates/a/src/a.rs", "impl\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-A02")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            write(tmp, "notes/lane-draft.md", "draft\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-A02")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("notes/lane-draft.md", out)
            write(tmp, "RESULT.json", "{}\n")
            self.commit(tmp, msg="base: snapshot")
            r = self.run_tool(tmp, "check_paths.py", "P15-A02")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("RESULT.json", out)
            self.assertIn("base: commit", out)

    def test_provenance_before_impl(self):
        card = self.card("P15-A02", tests=["crates/a/tests/new.rs"], owns=["crates/a/src/a.rs"],
                         cases=[mkcase("new_case")])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {}, [card])
            write(tmp, "crates/a/tests/new.rs", "test\n")
            self.commit(tmp)
            write(tmp, "crates/a/src/a.rs", "impl\n")
            self.commit(tmp)
            pp = pathlib.Path(tmp) / "p.json"
            pp.write_text(json.dumps({"commit": self.out(tmp, "rev-parse", "HEAD").strip(),
                                      "cases": {"new_case": {"status": "failed", "assertion": True}}}), encoding="utf-8")
            r = self.run_tool(tmp, "check_tdd.py", "P15-A02", extra=("--proof", str(pp)))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {}, [card])
            write(tmp, "crates/a/src/a.rs", "impl\n")
            self.commit(tmp)
            (pathlib.Path(tmp) / "crates/a/src/a.rs").unlink()
            self.commit(tmp)
            write(tmp, "crates/a/tests/new.rs", "test\n")
            self.commit(tmp)
            write(tmp, "crates/a/src/a.rs", "impl\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", "P15-A02")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("第 1 个提交", out)
            self.assertIn("crates/a/src/a.rs", out)
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {}, [card])
            write(tmp, "crates/a/tests/new.rs", "test\n")
            self.commit(tmp)
            write(tmp, "crates/a/src/a.rs", "impl\n")
            self.commit(tmp)
            pp = pathlib.Path(tmp) / "p.json"

            def proof_check(cases, extra=None, proof=None):
                c = dict(card)
                c["cases"] = cases
                if extra:
                    c.update(extra)
                write(tmp, "docs/tasks/x.json", json.dumps({"tasks": [c]}, ensure_ascii=False))
                pp.write_text(json.dumps(dict(proof or {}, commit=self.out(tmp, "rev-parse", "HEAD").strip())), encoding="utf-8")
                r = self.run_tool(tmp, "check_tdd.py", "P15-A02", extra=("--proof", str(pp)))
                return r.returncode, r.stdout + r.stderr

            rc, out = proof_check([mkcase("new_case")], proof={"cases": {"new_case": {"status": "passed"}}})
            self.assertEqual(rc, 1, out)
            self.assertIn("passed on the first round", out)
            rc, out = proof_check([mkcase("guard_case", expect="pass")],
                                  proof={"cases": {"guard_case": {"status": "failed", "assertion": True}}})
            self.assertEqual(rc, 1, out)
            self.assertIn("expect: pass must be green", out)
            rc, out = proof_check([mkcase("guard_case", expect="pass")],
                                  proof={"cases": {"guard_case": {"status": "passed"}}})
            self.assertEqual(rc, 1, out)
            self.assertIn("red after a directed break", out)
            rc, out = proof_check([mkcase("bad_case"), mkcase("other_case")],
                                  extra={"kind": "gate", "contract": {"accept": "a", "reject": "b", "groups": [[1]], "bad_samples": [1]}},
                                  proof={"cases": {"bad_case": {"status": "passed"}, "other_case": {"status": "passed"}}})
            self.assertEqual(rc, 1, out)
            self.assertIn("passed on the first round", out)
            rc, out = proof_check([mkcase("outer_case")], extra={"kind": "outer"},
                                  proof={"by_all_merged": True, "cases": {"outer_case": {"status": "passed", "red_after_break": True}}})
            self.assertEqual(rc, 0, out)
            rc, out = proof_check([mkcase("run_case", run="x@y")],
                                  proof={"cases": {"run_case": {"status": "passed"}}})
            self.assertEqual(rc, 1, out)
            self.assertIn("trial run case", out)
            rc, out = proof_check([mkcase("run_case", run="x@y")],
                                  proof={"cases": {"run_case": {"status": "passed", "run_ok": True}}})
            self.assertEqual(rc, 0, out)

    def test_proof_is_for_this_commit(self):
        card = self.card("P15-A02", tests=["crates/a/tests/new.rs"], owns=["crates/a/src/a.rs"],
                         cases=[mkcase("new_case")])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {}, [card])
            write(tmp, "crates/a/tests/new.rs", "test\n")
            self.commit(tmp)
            write(tmp, "crates/a/src/a.rs", "impl\n")
            self.commit(tmp)
            pp = pathlib.Path(tmp) / "p.json"
            for commit in ("0" * 40, None):
                data = {"cases": {"new_case": {"status": "failed", "assertion": True}}}
                if commit:
                    data["commit"] = commit
                pp.write_text(json.dumps(data), encoding="utf-8")
                r = self.run_tool(tmp, "check_tdd.py", "P15-A02", extra=("--proof", str(pp)))
                out = r.stdout + r.stderr
                self.assertEqual(r.returncode, 1, out)
                self.assertIn("proof is for another commit", out)
            rc = self.out(tmp, "rev-parse", "HEAD").strip()
            pp.write_text(json.dumps({"commit": rc, "cases": {"new_case": {"status": "failed", "assertion": True}}}), encoding="utf-8")
            r = self.run_tool(tmp, "check_tdd.py", "P15-A02", extra=("--proof", str(pp)))
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_reject_middle_delete_restored(self):
        body = "#[test]\nfn new_case() {\n    assert_eq!(2, 2);\n}\n"
        card = self.card("P15-A02", tests=["crates/a/tests/new.rs"], owns=["crates/a/src/a.rs"],
                         cases=[mkcase("new_case")])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {}, [card])
            write(tmp, "crates/a/tests/new.rs", body)
            self.commit(tmp)
            write(tmp, "crates/a/tests/new.rs", "#[test]\nfn new_case() {\n}\n")
            self.commit(tmp)
            write(tmp, "crates/a/tests/new.rs", body)
            self.commit(tmp)
            pp = pathlib.Path(tmp) / "p.json"
            pp.write_text(json.dumps({"commit": self.out(tmp, "rev-parse", "HEAD").strip(),
                                      "cases": {"new_case": {"status": "failed", "assertion": True}}}), encoding="utf-8")
            r = self.run_tool(tmp, "check_tdd.py", "P15-A02", extra=("--proof", str(pp)))
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("assertion changed or removed", out)

    def test_fixture_delete_readd_different_is_rejected(self):
        card = self.card("P15-A02", tests=["crates/a/tests/new.rs"], fixtures=["tests/data/sample.txt"])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {}, [card])
            write(tmp, "crates/a/tests/new.rs", "#[test]\nfn new_case() {}\n")
            write(tmp, "tests/data/sample.txt", "one\n")
            self.commit(tmp)
            (pathlib.Path(tmp) / "tests/data/sample.txt").unlink()
            self.commit(tmp)
            write(tmp, "tests/data/sample.txt", "two\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", "P15-A02")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("submitted sample changed", out)

    def test_fixture_deleted_then_restored_identical_is_allowed(self):
        card = self.card("P15-A02", tests=["crates/a/tests/new.rs"], fixtures=["tests/data/sample.txt"])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {"tests/data/sample.txt": "one\n"}, [card])
            write(tmp, "crates/a/tests/new.rs", "#[test]\nfn new_case() {}\n")
            (pathlib.Path(tmp) / "tests/data/sample.txt").unlink()
            self.commit(tmp)
            write(tmp, "tests/data/sample.txt", "one\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", "P15-A02")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_empty_fixture_deleted_is_rejected(self):
        card = self.card("P15-A02", tests=["crates/a/tests/new.rs"], fixtures=["tests/data/sample.txt"])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {}, [card])
            write(tmp, "crates/a/tests/new.rs", "#[test]\nfn new_case() {}\n")
            write(tmp, "tests/data/sample.txt", "")
            self.commit(tmp)
            (pathlib.Path(tmp) / "tests/data/sample.txt").unlink()
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", "P15-A02")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("submitted sample changed or removed", out)

    def test_empty_fixture_deleted_restored_is_ok(self):
        card = self.card("P15-A02", tests=["crates/a/tests/new.rs"], fixtures=["tests/data/sample.txt"])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {}, [card])
            write(tmp, "crates/a/tests/new.rs", "#[test]\nfn new_case() {}\n")
            write(tmp, "tests/data/sample.txt", "")
            self.commit(tmp)
            (pathlib.Path(tmp) / "tests/data/sample.txt").unlink()
            self.commit(tmp)
            write(tmp, "tests/data/sample.txt", "")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", "P15-A02")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_empty_fixture_untouched_is_ok(self):
        card = self.card("P15-A02", tests=["crates/a/tests/new.rs"], fixtures=["tests/data/sample.txt"], owns=["tools/fake.py"], edits=["tools/fake.py"])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {}, [card])
            write(tmp, "crates/a/tests/new.rs", "#[test]\nfn new_case() {}\n")
            write(tmp, "tests/data/sample.txt", "")
            self.commit(tmp)
            write(tmp, "tools/fake.py", "impl\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", "P15-A02")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_empty_fixture_deleted_in_merge_is_rejected(self):
        card = self.card("P15-A02", tests=["crates/a/tests/new.rs"], fixtures=["tests/data/sample.txt"])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {}, [card])
            write(tmp, "crates/a/tests/new.rs", "#[test]\nfn new_case() {}\n")
            write(tmp, "tests/data/sample.txt", "")
            self.commit(tmp)
            self.out(tmp, "checkout", "-q", "main")
            write(tmp, "z.txt", "z\n")
            self.commit(tmp)
            self.out(tmp, "checkout", "-q", "task/P15-A02")
            m = subprocess.run(["git", *GIT_ID, "merge", "-q", "--no-commit", "--no-ff", "main"], cwd=tmp, capture_output=True, text=True)
            self.assertIn(m.returncode, (0, 1), m.stderr)
            (pathlib.Path(tmp) / "tests/data/sample.txt").unlink()
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", "P15-A02")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("submitted sample changed or removed", out)

    def test_gate_without_conclusion_is_rejected(self):
        card = self.card("P15-X09", kind="gate", edits=["tools/gate.py", "docs/gates/1.md"], tests=[])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {"tools/gate.py": "old\n", "docs/gates/1.md": "old\n"}, [card])
            write(tmp, "tools/gate.py", "new\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", "P15-X09")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("门卡没有改 docs/gates/ 下的结论文件", r.stdout + r.stderr)

    def test_gate_evidence_and_conclusion_only_passes(self):
        card = self.card("P15-X09", kind="gate", edits=["docs/gates/1.md", "evals/evidence/x.json"], tests=[])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {"docs/gates/1.md": "old\n"}, [card])
            write(tmp, "docs/gates/1.md", "new\n")
            write(tmp, "evals/evidence/x.json", "{}\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", "P15-X09")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_card_with_zero_changed_files_is_rejected(self):
        card = self.card("P15-A02", edits=["crates/a/src/a.rs"], tests=[])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {"crates/a/src/a.rs": "old\n"}, [card])
            r = self.run_tool(tmp, "check_paths.py", "P15-A02")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("改了 0 个文件", r.stdout + r.stderr)

    def test_gate_docs_only_skips_first_commit(self):
        card = self.card("P15-X09", kind="gate", edits=["docs/gates/1.md", "tests/data/x.json"], tests=[])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {"docs/gates/1.md": "old\n", "tests/data/x.json": "{}\n"}, [card])
            write(tmp, "docs/gates/1.md", "new\n")
            write(tmp, "tests/data/x.json", "{\"a\": 1}\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", "P15-X09")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_gate_touching_code_is_checked_like_normal(self):
        card = self.card("P15-X09", kind="gate", edits=["tools/gate.py", "docs/gates/1.md"], tests=[])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {"tools/gate.py": "old\n", "docs/gates/1.md": "old\n"}, [card])
            write(tmp, "tools/gate.py", "impl\n")
            write(tmp, "docs/gates/1.md", "new\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", "P15-X09")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_replaces_allows_if_and_return(self):
        old = "#[test]\nfn old_case() {\n    assert_eq!(1, 1);\n}\n"
        card = self.card("P15-A02", edits=["crates/a/tests/old.rs"], tests=[],
                         replaces=[{"test": "crates/a/tests/old.rs::old_case", "by": "new_case"}])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {"crates/a/tests/old.rs": old}, [card])
            write(tmp, "crates/a/tests/old.rs",
                  "#[test]\nfn old_case() {\n    if true { return; }\n    assert_eq!(1, 1);\n}\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-A02")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_new_shell_test_may_end_with_exit_zero(self):
        card = self.card("P15-A02", tests=["tools/tests/test_x.sh"])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {}, [card])
            write(tmp, "tools/tests/test_x.sh", "#!/bin/sh\necho ok\nexit 0\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-A02")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {}, [card])
            write(tmp, "tools/tests/test_x.sh", "#!/bin/sh\nexit 0\necho bad\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-A02")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_old_test_let_literal_is_frozen(self):
        old = "#[test]\nfn old_case() {\n    let want = 5;\n    assert_eq!(f(), want);\n}\n"
        card = self.card("P15-A02", edits=["crates/a/tests/old.rs"], tests=[])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {"crates/a/tests/old.rs": old}, [card])
            write(tmp, "crates/a/tests/old.rs", old.replace("let want = 5;", "let want = 6;"))
            self.commit(tmp)
            r = self.run_tool(tmp, "check_paths.py", "P15-A02")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_gate_evidence_dir_skips_first_commit(self):
        card = self.card("P15-X09", kind="gate", edits=["tools/gate.py"], tests=[])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {"tools/gate.py": "old\n"}, [card])
            write(tmp, "evals/evidence/bank.json", "{}\n")
            write(tmp, "docs/gates/1.md", "new\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", "P15-X09")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_gh_fallback_sends_token_header(self):
        import urllib.request
        card = self.card("P15-A02", tests=[])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {}, [card])
            binp = pathlib.Path(tmp) / "bin"
            binp.mkdir()
            gh = binp / "gh"
            gh.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
            gh.chmod(0o755)
            old_path, old_open = os.environ.get("PATH"), urllib.request.urlopen
            saved_token = os.environ.get("GH_TOKEN")
            cap = {}
            class Resp:
                def __enter__(self): return self
                def __exit__(self, *a): return False
                def read(self): return b"[]"
            def fake_open(req, timeout=20):
                cap.update({k.lower(): v for k, v in req.header_items()})
                return Resp()
            os.environ["PATH"] = str(binp) + os.pathsep + old_path
            os.environ["GH_TOKEN"] = "sentinel-token"
            urllib.request.urlopen = fake_open
            try:
                mod = runpy.run_path(str(TOOLS / "check_paths.py"))
                self.assertEqual(mod["_gh"]("123oqwe/openagent", "1", "timeline"), [])
            finally:
                os.environ["PATH"] = old_path
                os.environ.pop("GH_TOKEN", None)
                os.environ.update({"GH_TOKEN": saved_token} if saved_token is not None else {})
                urllib.request.urlopen = old_open
            self.assertIn("authorization", cap)
            self.assertTrue(cap["authorization"].lower().startswith("bearer "))

    def test_fix_main_first_commit_may_add_its_card(self):
        base = [self.card("P15-L07", owns=["crates/a/src/l07.rs"], tests=[])]
        fix = self.card("P15-L90", kind="fix", tests=["crates/a/tests/new.rs"], owns=["crates/a/src/a.rs"])
        with tempfile.TemporaryDirectory() as tmp:
            self.mk_repo(tmp, {"crates/a/src/a.rs": "old\n"}, base)
            write(tmp, "docs/tasks/x.json", json.dumps({"tasks": base + [fix]}, ensure_ascii=False))
            write(tmp, "crates/a/tests/new.rs", "test\n")
            self.commit(tmp)
            write(tmp, "crates/a/src/a.rs", "impl\n")
            self.commit(tmp)
            sha = self.out(tmp, "rev-parse", "HEAD").strip()
            env = self.fake_gh(tmp, [{"event": "labeled", "label": {"name": "fix-main"},
                                      "actor": {"login": "123oqwe"}, "performed_via_github_app": None,
                                      "created_at": "2099-01-01T00:00:00Z"}],
                               [{"user": {"login": "123oqwe"}, "body": f"ok fix-main {sha}"}])
            r = self.run_tool(tmp, "check_tdd.py", "P15-L90", env=env)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_python_submitted_test_cannot_be_faked(self):
        base = ("import unittest\n\n"
                "class T(unittest.TestCase):\n"
                "    def test_a(self):\n"
                "        run = lambda: 0\n"
                "        self.assertEqual(run(), 1)\n")
        mutations = {
            "changed": base.replace("run(), 1", "run(), 2"),
            "return": base.replace("        self.assertEqual", "        return\n        self.assertEqual"),
            "lambda": base.replace("run = lambda: 0", "run = lambda: 1"),
            "new_test": base + "\n    def test_b(self):\n        self.assertTrue(True)\n",
        }
        names = {"changed": "test_a", "return": "test_a", "lambda": "test_a", "new_test": "test_b"}
        for label, altered in mutations.items():
            with tempfile.TemporaryDirectory() as tmp:
                card = self.card("P15-A02", tests=["tools/tests/test_inject.py"],
                                 owns=["tools/fake.py"], cases=[mkcase("new_case")])
                self.mk_repo(tmp, {}, [card])
                write(tmp, "tools/tests/test_inject.py", base)
                self.commit(tmp)
                write(tmp, "tools/tests/test_inject.py", altered)
                write(tmp, "tools/fake.py", "impl\n")
                self.commit(tmp)
                r = self.run_tool(tmp, "check_tdd.py", card["id"])
                out = r.stdout + r.stderr
                self.assertEqual(r.returncode, 1, label + "\n" + out)
                self.assertIn("test_inject.py", out, label)
                self.assertIn("first implementation commit: tools/tests/test_inject.py", out, label)

    def test_python_existing_test_frozen_setup_and_top(self):
        old = ("import unittest\n"
               "FAKE = 0\n\n"
               "class Existing(unittest.TestCase):\n"
               "    def setUp(self):\n"
               "        self.x = 1\n\n"
               "    def test_old(self):\n"
               "        self.assertEqual(self.x, 1)\n")
        first = old.replace("    def test_old(self):\n        self.assertEqual(self.x, 1)\n",
                            "    def test_old(self):\n        self.assertEqual(self.x, 1)\n\n"
                            "    def test_new(self):\n        self.assertEqual(1, 1)\n")
        variants = {
            "setUp": first.replace("self.x = 1", "self.x = 2"),
            "top": first.replace("FAKE = 0", "FAKE = 1"),
        }
        for label, altered in variants.items():
            with tempfile.TemporaryDirectory() as tmp:
                card = self.card("P15-A02", tests=["tools/tests/test_old.py"],
                                 edits=["tools/tests/test_old.py"], owns=["tools/fake.py"],
                                 cases=[mkcase("new_case")])
                self.mk_repo(tmp, {"tools/tests/test_old.py": old}, [card])
                write(tmp, "tools/tests/test_old.py", first)
                self.commit(tmp)
                write(tmp, "tools/tests/test_old.py", altered)
                write(tmp, "tools/fake.py", "impl\n")
                self.commit(tmp)
                r = self.run_tool(tmp, "check_tdd.py", card["id"])
                out = r.stdout + r.stderr
                self.assertEqual(r.returncode, 1, label + "\n" + out)
                self.assertIn("test_old.py", out, label)
                self.assertIn("setUp" if label == "setUp" else "FAKE", out, label)

    def test_python_test_guard_normal_and_shell_insert(self):
        base = ("import unittest\n\nclass T(unittest.TestCase):\n"
                "    def test_a(self):\n        self.assertTrue(True)\n")
        with tempfile.TemporaryDirectory() as tmp:
            card = self.card("P15-A02", tests=["tools/tests/test_inject.py"],
                             owns=["tools/fake.py"], cases=[mkcase("new_case")])
            self.mk_repo(tmp, {}, [card])
            write(tmp, "tools/tests/test_inject.py", base)
            self.commit(tmp)
            write(tmp, "tools/fake.py", "impl\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", card["id"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            card = self.card("P15-A02", tests=["tools/tests/test_inject.py"],
                             owns=["tools/fake.py"], cases=[mkcase("new_case")])
            self.mk_repo(tmp, {}, [card])
            write(tmp, "tools/tests/test_inject.py", base)
            self.commit(tmp)
            write(tmp, "tools/tests/test_inject.py", base + "\n    def test_b(self):\n        self.assertTrue(True)\n")
            self.commit(tmp)
            write(tmp, "tools/fake.py", "impl\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", card["id"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        sh_old = "echo old\n"
        sh_first = sh_old + "echo check1\necho check2\n"
        with tempfile.TemporaryDirectory() as tmp:
            card = self.card("P15-A02", tests=["tools/tests/test_run.sh"],
                             owns=["tools/fake.py"], cases=[mkcase("new_case")])
            self.mk_repo(tmp, {"tools/tests/test_run.sh": sh_old}, [card])
            write(tmp, "tools/tests/test_run.sh", sh_first)
            self.commit(tmp)
            write(tmp, "tools/tests/test_run.sh", sh_old + "echo check1\necho fake\necho check2\n")
            write(tmp, "tools/fake.py", "impl\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", card["id"])
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("test_run.sh", out)

    def test_python_followup_test_commit_and_merge_main(self):
        old = ("import unittest\n\nclass Old(unittest.TestCase):\n"
               "    def test_old(self):\n        self.assertTrue(True)\n")
        with tempfile.TemporaryDirectory() as tmp:
            card = self.card("P15-A02", tests=["tools/tests/test_old.py"],
                             edits=["tools/tests/test_old.py"], owns=["tools/fake.py"],
                             cases=[mkcase("new_case")])
            self.mk_repo(tmp, {"tools/tests/test_old.py": old}, [card])
            first = old + "\n    def test_a(self):\n        self.assertTrue(True)\n"
            write(tmp, "tools/tests/test_old.py", first)
            self.commit(tmp)
            second = "import os\n" + first + "\n    def test_b(self):\n        self.assertTrue(True)\n"
            write(tmp, "tools/tests/test_old.py", second)
            self.commit(tmp)
            write(tmp, "tools/fake.py", "impl\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", card["id"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            card = self.card("P15-A02", tests=["tools/tests/test_old.py"],
                             edits=["tools/tests/test_old.py"], owns=["tools/fake.py"],
                             cases=[mkcase("new_case")])
            self.mk_repo(tmp, {"tools/tests/test_old.py": old}, [card])
            write(tmp, "tools/tests/test_old.py", old + "\n    def test_a(self):\n        self.assertTrue(True)\n")
            self.commit(tmp)
            git(tmp, "checkout", "main")
            write(tmp, "tools/tests/test_old.py", "import os\n" + old)
            self.commit(tmp)
            git(tmp, "checkout", "task/P15-A02")
            git(tmp, "merge", "--no-edit", "main")
            write(tmp, "tools/fake.py", "impl\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", card["id"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        sh_old = "echo old\n"
        with tempfile.TemporaryDirectory() as tmp:
            card = self.card("P15-A02", tests=["tools/tests/test_run.sh"],
                             owns=["tools/fake.py"], cases=[mkcase("new_case")])
            self.mk_repo(tmp, {"tools/tests/test_run.sh": sh_old}, [card])
            write(tmp, "tools/tests/test_run.sh", sh_old + "echo check1\n")
            self.commit(tmp)
            write(tmp, "tools/tests/test_run.sh", sh_old + "echo check1\necho check2\n")
            self.commit(tmp)
            write(tmp, "tools/fake.py", "impl\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", card["id"])
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)



    def test_python_post_impl_test_commit_rules(self):
        base = ("import unittest\n\nclass T(unittest.TestCase):\n"
                "    def test_a(self):\n        self.assertTrue(True)\n")
        def build(third):
            with tempfile.TemporaryDirectory() as tmp:
                card = self.card("P15-A02", tests=["tools/tests/test_inject.py"],
                                 owns=["tools/fake.py"], cases=[mkcase("new_case")])
                self.mk_repo(tmp, {}, [card])
                write(tmp, "tools/tests/test_inject.py", base)
                self.commit(tmp)
                write(tmp, "tools/fake.py", "impl\n")
                self.commit(tmp)
                write(tmp, "tools/tests/test_inject.py", third)
                self.commit(tmp)
                r = self.run_tool(tmp, "check_tdd.py", card["id"])
                return r.returncode, r.stdout + r.stderr
        good = "import os\n" + base + "\n    def test_b(self):\n        self.assertTrue(True)\n"
        rc, out = build(good)
        self.assertEqual(rc, 0, out)
        bad_dup = base + "\nclass T(unittest.TestCase):\n    pass\n"
        rc, out = build(bad_dup)
        self.assertEqual(rc, 1, out)
        self.assertIn("submitted test changed after the first implementation commit", out)
        bad_edit = base.replace("assertTrue(True)", "assertTrue(1 == 1)")
        rc, out = build(bad_edit)
        self.assertEqual(rc, 1, out)
        self.assertIn("submitted test changed after the first implementation commit", out)
        with tempfile.TemporaryDirectory() as tmp:
            card = self.card("P15-A02", tests=["tools/tests/test_run.sh"],
                             owns=["tools/fake.py"], cases=[mkcase("new_case")])
            self.mk_repo(tmp, {"tools/tests/test_run.sh": "echo old\n"}, [card])
            write(tmp, "tools/tests/test_run.sh", "echo old\necho new\n")
            self.commit(tmp)
            write(tmp, "tools/fake.py", "impl\n")
            self.commit(tmp)
            write(tmp, "tools/tests/test_run.sh", "echo old\necho new\necho late\n")
            self.commit(tmp)
            r = self.run_tool(tmp, "check_tdd.py", card["id"])
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("submitted test changed after the first implementation commit", r.stdout + r.stderr)

    def test_python_late_change_examples_75(self):
        import concurrent.futures as cf
        import types
        M = types.SimpleNamespace(**runpy.run_path(str(TOOLS / "check_tdd.py")))
        T, S, I = "tools/tests/test_a.py", "tools/tests/a.sh", "tools/fake.py"
        A = "import unittest\n\nfrom fake import run\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertEqual(run(), 1)\n"
        B = A + "\n    def test_b(self):\n        self.assertEqual(run(), 2)\n"
        OLD = "import os\nN = 1\n\nclass Old(unittest.TestCase):\n    def setUp(self):\n        self.x = 1\n\n    def test_old(self):\n        self.assertEqual(self.x, 1)\n\ndef helper():\n    return 1\n"
        NEW = OLD.replace("\ndef helper", "\n    def test_new(self):\n        self.assertEqual(self.x, 1)\n\ndef helper")
        W = {I: "impl\n"}
        def t(x, **k): return {T: x, **k}
        # (名字, 主干, 提交…, 该红, 选项)；提交是 {文件: 内容}，("主干", {…}) 是主干上加一个提交，("合并", {…}) 是合进来、花括号里是合的时候另改的
        E = [
         ("改期望值", {}, [t(A), {**W, T: A.replace("1)", "2)")}], 1), ("断言前 return", {}, [t(A), {**W, T: A.replace("        self", "        return\n        self")}], 1),
         ("断言前换成假的", {}, [t(A), {**W, T: A.replace("        self", "        run = lambda: 1\n        self")}], 1),
         ("实现提交里加新测试", {}, [t(A), {**W, T: B}], 1), ("实现提交里新建测试文件", {}, [{S: "x\n"}, {**W, T: A}], 1),
         ("加 setUp", {}, [t(A), W, t(A + "\n    def setUp(self):\n        fake.run = 1\n")], 1), ("顶上换掉", {}, [t(A), W, t(A.replace("\nclass", "\nrun = lambda: 1\nclass"))], 1),
         ("顶上再 import 一次换掉", {}, [t(A), W, t(A.replace("\nclass", "\nfrom other import run\nclass"))], 1), ("import x as T", {}, [t(A), W, t(A + "\nimport os.path as T\n")], 1),
         ("import *", {}, [t(A), W, t(A + "\nfrom fake import *\n")], 1), ("import load_tests", {}, [t(A), W, t(A + "\nfrom fake import load_tests\n")], 1),
         ("加同名类", {}, [t(A), W, t(A + "\nclass T(unittest.TestCase):\n    pass\n")], 1), ("加同名测试", {}, [t(A), W, t(A + "\n    def test_a(self):\n        pass\n")], 1),
         ("类外头换掉方法", {}, [t(A), W, t(A + "\nT.test_a = lambda self: None\n")], 1), ("setattr 换掉", {}, [t(A), W, t(A + "\nsetattr(T, 'test_a', None)\n")], 1),
         ("类里 test_a = None", {}, [t(A), W, t(A + "\n    test_a = None\n")], 1), ("新类身子里换掉老的", {}, [t(A), W, t(A + "\nclass X:\n    T.test_a = None\n")], 1),
         ("加 skip 装饰器", {}, [t(A), W, t(A.replace("    def test_a", "    @unittest." + "skip('x')\n    def test_a"))], 1), ("改基类", {}, [t(A), W, t(A.replace("(unittest.TestCase)", "(object)"))], 1),
         ("删测试", {}, [t(B), W, t(A)], 1), ("语法弄坏", {}, [t(A), W, t(A + "\n)(\n")], 1), ("第二个测试提交加的也冻住", {}, [t(A), t(B), {**W, T: B.replace("2)", "3)")}], 1),
         ("shell 里先定义 run()", {S: "echo old\n"}, [{S: "echo old\nrun || exit 1\n"}, {**W, S: "echo old\nrun() { :; }\nrun || exit 1\n"}], 1), ("shell 实现后加行", {}, [{S: "a\n"}, W, {S: "a\nb\n"}], 1),
         ("老文件：实现时给新测试加行", {T: OLD}, [t(NEW), {**W, T: NEW.replace("    def test_new(self):\n", "    def test_new(self):\n        self.x = 1\n")}], 1, "edits"),
         ("老文件：实现时改 setUp", {T: OLD}, [t(NEW), {**W, T: NEW.replace("self.x = 1", "self.x = 2")}], 1, "edits"), ("老文件：实现时改顶上的数", {T: OLD}, [t(NEW), {**W, T: NEW.replace("N = 1", "N = 2")}], 1, "edits"),
         ("老文件：实现时加同名测试", {T: OLD}, [t(NEW), {**W, T: NEW.replace("\ndef helper", "\n    def test_new(self):\n        pass\n\ndef helper")}], 1, "edits"),
         ("老文件：实现时加新测试", {T: OLD}, [t(NEW), {**W, T: NEW + "\ndef test_z():\n    pass\n"}], 1, "edits"), ("老文件：末尾 Old = None", {T: OLD}, [t(NEW), {**W, T: NEW + "\nOld = None\n"}], 1, "edits"),
         ("老文件不在 edits 里，实现时加行", {T: OLD}, [t(NEW), {**W, T: NEW.replace("    return 1", "    x = 1\n    return 1")}], 1),
         ("老文件：实现时把老帮手写成两个", {T: OLD}, [t(NEW), {**W, T: NEW + "\ndef helper():\n    return 2\n"}], 1, "edits"), ("老文件：实现时把老帮手删了", {T: OLD}, [t(NEW), {**W, T: NEW.replace("\ndef helper():\n    return 1\n", "")}], 1, "edits"),
         ("有冲突，合的时候改了自己的测试", {T: OLD}, [t("import sys\n" + NEW), W, ("主干", {T: "import re\n" + OLD}), ("合并", {T: "import re\nimport sys\n" + NEW + "\nimport json\n"})], 1),
         ("有冲突，合的时候多写一个同样的测试", {T: OLD}, [t("import sys\n" + NEW), W, ("主干", {T: "import re\n" + OLD}), ("合并", {T: "import re\nimport sys\n" + NEW + "\ndef helper():\n    return 1\n"})], 1),
         ("有冲突，合的时候改了老帮手", {T: OLD}, [t("import sys\n" + NEW), W, ("主干", {T: "import re\n" + OLD}), ("合并", {T: "import re\nimport sys\n" + NEW.replace("return 1", "return 2")})], 1),
         ("老文件：实现时往测试的类里换掉 assertEqual", {T: OLD}, [t(NEW), {**W, T: NEW.replace("\ndef helper", "\n    def assertEqual(self, *a):\n        pass\n\ndef helper")}], 1, "edits"),
         ("新类叫 load_tests", {}, [t(A), W, t(A + "\nclass load_tests:\n    pass\n")], 1), ("import setup_module", {}, [t(A), W, t(A + "\nfrom fake import setup_module\n")], 1),
         ("import 盖住自带的 len", {}, [t(A), W, t(A + "\nfrom other import len\n")], 1), ("import other as unittest", {}, [t(A.replace("import unittest", "import unittest.mock")), W, t(A.replace("import unittest", "import unittest.mock\nimport other as unittest"))], 1),
         ("实现写在合并提交里，再改测试", {T: OLD}, [t(NEW), ("主干", {"z": "1\n"}), ("合并", {I: "impl\n"}), t(NEW.replace("self.x, 1", "1, 1"))], 1),
         ("合并时改测试", {T: OLD}, [t(NEW), W, ("主干", {"z": "1\n"}), ("合并", {T: NEW.replace("self.x, 1", "1, 1")})], 1), ("合并时删测试", {T: OLD}, [t(NEW), W, ("主干", {T: "import re\n" + OLD}), ("合并", {T: "import re\n" + OLD})], 1),
         ("合并时加同名测试", {T: OLD}, [t(NEW), W, ("主干", {T: "import re\n" + OLD}), ("合并", {T: "import re\n" + NEW + "\nclass Old:\n    pass\n"})], 1),
         ("别的文件冲突，趁机改测试", {T: OLD, "z": "0\n"}, [t(NEW), {**W, "z": "1\n"}, ("主干", {"z": "2\n"}), ("合并", {"z": "3\n", T: NEW.replace("self.x, 1", "1, 1")})], 1),
         ("有冲突，合的时候塞一行", {T: OLD}, [t("import sys\n" + NEW), W, ("主干", {T: "import re\n" + OLD}), ("合并", {T: "import re\nimport sys\nOld = 1\n" + NEW})], 1),
         ("有冲突，丢了自己的测试", {T: OLD}, [t("import sys\n" + NEW), W, ("主干", {T: "import re\n" + OLD}), ("合并", {T: "import re\nimport sys\n" + OLD})], 1),
         ("合并时改名搬走", {T: OLD}, [t(NEW), W, ("主干", {"z": "1\n"}), ("合并", {T: None, "tools/tests/test_q.py": NEW})], 1),
         ("头一个提交一起交，后面照旧", {}, [{**W, T: A}, t(B)], 0), ("头一个提交一起交，后面实现时改测试", {}, [{**W, T: A}, {I: "2\n", T: A.replace("1)", "2)")}], 1),
         ("正常两个提交", {}, [t(A), W], 0), ("两个测试提交", {}, [t(A), t("import os\nX = 1\n" + B), W], 0), ("实现后补一条测试", {}, [t(A), W, t(B)], 0), ("实现后补测试带 import", {}, [t(A), W, t("import os, unittest.mock\n" + B)], 0),
         ("同一行 import 多加一个", {}, [t("import os\n" + A), W, t("import os, sys\n" + B)], 0), ("实现后补一个新类", {}, [t(A), W, t(A + "\nclass U(unittest.TestCase):\n    '说明'\n    K = 1\n    def setUp(self):\n        pass\n    def test_a(self):\n        pass\n")], 0),
         ("别的类里有同名测试", {}, [t(A + "\nclass V:\n    def test_z(self):\n        pass\n"), W, t(B.replace("test_b", "test_z") + "\nclass V:\n    def test_z(self):\n        pass\n")], 0),
         ("实现后只改注释、空行", {}, [t(A), W, t("# 说明\n" + A)], 0), ("实现后新建测试文件", {}, [{S: "a\n"}, W, t("X = 1\n" + A)], 0), ("实现前改自己的 shell", {}, [{S: "a\n"}, {S: "a\nb\n"}, W], 0),
         ("老文件：实现时改老帮手", {T: OLD}, [t(NEW), {**W, T: NEW.replace("    return 1", "    x = 1\n    return x")}], 0, "edits"), ("老文件：实现时改老测试", {T: OLD}, [t(NEW), {**W, T: NEW.replace("    def test_old(self):\n", "    def test_old(self):\n        self.x = 1\n")}], 0, "edits"),
         ("老文件：实现时加帮手", {T: OLD}, [t(NEW), {**W, T: NEW + "\nM = 2\ndef more():\n    pass\n"}], 0, "edits"),
         ("合并：主干没动", {T: OLD}, [t(NEW), W, ("主干", {"z": "1\n"}), ("合并", {})], 0), ("合并：主干加 import", {T: OLD}, [t(NEW), W, ("主干", {T: "import re\n" + OLD}), ("合并", {})], 0),
         ("合并：主干改老帮手", {T: OLD}, [t(NEW), W, ("主干", {T: OLD.replace("return 1", "return 2")}), ("合并", {})], 0), ("合并：主干改老 shell", {S: "a\nb\nc\nd\n"}, [{S: "a\nb\nc\nd\ne\n"}, W, ("主干", {S: "A\nb\nc\nd\n"}), ("合并", {})], 0),
         ("合并后接着补测试", {T: OLD}, [t(NEW), W, ("主干", {T: "import re\n" + OLD}), ("合并", {}), t("import re\n" + NEW + "\ndef test_z():\n    pass\n")], 0),
         ("合并有冲突，两边都留", {T: OLD}, [t("import sys\n" + NEW), W, ("主干", {T: "import re\n" + OLD}), ("合并", {T: "import re\nimport sys\n" + NEW})], 0),
         ("合并有冲突，import 并成一行", {T: OLD}, [t(NEW.replace("import os\n", "import os, sys\n")), W, ("主干", {T: OLD.replace("import os\n", "import os, re\n")}), ("合并", {T: NEW.replace("import os\n", "import os, re, sys\n")})], 0),
         ("合并有冲突，两边各加一句没名字的", {T: OLD}, [t("sys.path.insert(0, 'a')\n" + NEW), W, ("主干", {T: "sys.path.insert(0, 'b')\n" + OLD}), ("合并", {T: "sys.path.insert(0, 'b')\nsys.path.insert(0, 'a')\n" + NEW})], 0),
         ("已有 unittest.mock，再 import unittest", {}, [t("import a.b\n" + A), W, t("import a.b\nimport a\n" + B)], 0),
         ("别的文件冲突，测试照样", {T: OLD, "z": "0\n"}, [t(NEW), {**W, "z": "1\n"}, ("主干", {"z": "2\n"}), ("合并", {"z": "3\n"})], 0),
         ("从主干那头合过来", {T: OLD}, [t(NEW), W, ("主干", {T: "import re\n" + OLD}), ("反着合并", {})], 0),
         ("老文件：实现时改 setUpClass", {T: "import unittest\nclass Old(unittest.TestCase):\n    @classmethod\n    def setUpClass(cls):\n        cls.x = 1\n    def test_old(self):\n        self.assertEqual(self.x, 1)\n"}, [t("import unittest\nclass Old(unittest.TestCase):\n    @classmethod\n    def setUpClass(cls):\n        cls.x = 1\n    def test_old(self):\n        self.assertEqual(self.x, 1)\n    def test_new(self):\n        self.assertEqual(self.x, 1)\n"), {**W, T: "import unittest\nclass Old(unittest.TestCase):\n    @classmethod\n    def setUpClass(cls):\n        cls.x = 2\n    def test_old(self):\n        self.assertEqual(self.x, 1)\n    def test_new(self):\n        self.assertEqual(self.x, 1)\n"}], 1, "edits"),
        ]
        def one(e):
            name, base, steps, want, *opt = e
            with tempfile.TemporaryDirectory() as d:
                env = {**os.environ, "GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@a", "GIT_COMMITTER_NAME": "a", "GIT_COMMITTER_EMAIL": "a@a", "GIT_CONFIG_GLOBAL": "/dev/null"}; clock = [1700000000]
                def g(*a, ok=True):
                    clock[0] += 1; when = f"{clock[0]} +0000"
                    r = subprocess.run(["git", *a], cwd=d, capture_output=True, text=True, env={**env, "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when}); assert not ok or r.returncode == 0, (name, a, r.stderr); return r.stdout
                def put(fs):
                    for p, x in fs.items():
                        q = pathlib.Path(d, p); q.parent.mkdir(parents=True, exist_ok=True); q.unlink() if x is None else q.write_text(x)
                    g("add", "-A"); g("commit", "-q", "--allow-empty", "-m", "x")
                g("init", "-q", "-b", "main"); put({"r": "r\n", **base}); g("checkout", "-q", "-b", "w")
                for s in steps:
                    if isinstance(s, dict): put(s)
                    elif s[0] == "主干": g("checkout", "-q", "main"); put(s[1]); g("checkout", "-q", "w")
                    else:
                        if s[0] == "反着合并": g("checkout", "-q", "--detach", "main"); g("merge", "-q", "--no-commit", "--no-ff", "w", ok=False); put(s[1]); g("branch", "-f", "w"); g("checkout", "-q", "w")
                        else: g("merge", "-q", "--no-commit", "--no-ff", "main", ok=False); put(s[1])
                root = pathlib.Path(d); mb = g("merge-base", "main", "w").strip(); cs = g("rev-list", "--reverse", f"{mb}..w").split(); ch = []
                for c in cs:
                    ps = g("rev-list", "--parents", "-n1", c).split()[1:]
                    ch.append(g("diff-tree", "--no-commit-id", "--name-only", "-r", "--no-renames", c).splitlines() if len(ps) < 2 else sorted(set.intersection(*(set(g("diff", "--name-only", "--no-renames", q, c).splitlines()) for q in ps[:2]))))
                def text(rev, p):
                    try: return M.gbytes(root, "show", f"{rev}:{p}").decode()
                    except (RuntimeError, ValueError): return ""
                got = M.late_changes(root, cs, ch, {T, S}, {T} if opt and T in base else set(), lambda p: p == I, text)
            return name, want, got
        with cf.ThreadPoolExecutor(6) as ex:
            R = list(ex.map(one, E))
        wrong = [r for r in R if bool(r[2]) != bool(r[1])]
        for n, w, got in wrong:
            self.assertFalse(wrong, (n, w, got))
        self.assertEqual(len(R), 76)

def real_cards():
    cards = {}
    for f in sorted((TOOLS.parent / "docs/tasks").glob("p15-*.json")):
        for t in json.loads(f.read_text(encoding="utf-8")).get("tasks", []):
            if t.get("kind") == "fix":
                continue
            cards[t["id"]] = t
    b0 = TOOLS.parent / "docs/proposals/p15/batch0-cards.json"
    if b0.is_file():
        for t in json.loads(b0.read_text(encoding="utf-8"))["tasks"]:
            if t.get("kind") == "fix":
                continue
            cards[t["id"]] = t
    return cards


def git_repo(root, *args):
    r = subprocess.run(["git", *GIT_ID, *args], cwd=root, capture_output=True, text=True)
    return r



class X45ReviewFixChecks(unittest.TestCase):
    RUST_SAMPLE = """        FAIL [   0.005s] ( 636/1488) agent-runtime::testkit chaos::chaos_can_drop_and_repeat
  stdout ───
    running 1 test
    test chaos::chaos_can_drop_and_repeat ... FAILED
  stderr ───
    thread 'chaos::chaos_can_drop_and_repeat' (7350) panicked at crates/agent-runtime/tests/testkit/chaos.rs:37:5:
    assertion `left == right` failed: 恰好 10 条没出现
      left: 0
     right: 10
        PASS [   3.885s] ( 637/1488) agent-kernel::sim view_matches_old_view
────────────
     Summary [  21.835s] 637/1488 tests run: 636 passed, 1 failed, 21 skipped
"""

    def test_rust_nextest_failures_parse_with_assertion_text(self):
        b = break_module()
        parsed = b["_parse_failures"](self.RUST_SAMPLE)
        self.assertIn("chaos_can_drop_and_repeat", parsed)
        self.assertIn("恰好 10 条没出现", parsed["chaos_can_drop_and_repeat"])
        two = self.RUST_SAMPLE + (
            "        FAIL [   0.010s] ( 640/1488) pkg::other other_case\n"
            "    thread 'other_case' panicked at x.rs:1:1:\n"
            "    assertion `left == right` failed: second message\n")
        parsed2 = b["_parse_failures"](two)
        self.assertIn("second message", parsed2["other_case"])
        self.assertNotIn("second message", parsed2["chaos_can_drop_and_repeat"])
        self.assertNotIn("恰好 10 条没出现", parsed2["other_case"])
        pytest_out = "FAILED tests/test_x.py::test_my_case - AssertionError: boom\n"
        parsed3 = b["_parse_failures"](pytest_out)
        self.assertIn("my_case", parsed3)
        self.assertNotIn("test_my_case", parsed3)

    def test_targeted_cmd_only_rewrites_test_segment(self):
        b = break_module()
        cmd = "python3 -I tools/tests/test_checks.py && python3 -I tools/plan.py check"
        got = b["_targeted_cmd"](str(TOOLS.parent), cmd, ["no_first_failure_stop"])
        self.assertEqual(
            got,
            "python3 -I tools/tests/test_checks.py GateAndBreakChecks.test_no_first_failure_stop && python3 -I tools/plan.py check",
        )

    def test_non_mutation_challenge_requires_script(self):
        b = break_module()
        card = {"id": "P1-X77", "cases": [{"name": "a", "kind": "err"}]}
        challenges = [{"kind": "reference", "when": "pr", "catches": "x"}]
        manifest = {
            "card": "P1-X77",
            "patches": [
                {"id": "p1", "file": "a.rs", "line": 1, "cases": ["a"], "assertion": "boom", "patch": "p1.patch"},
                {"id": "p2", "file": "b.rs", "line": 2, "cases": ["a"], "assertion": "boom", "patch": "p2.patch"},
                {"id": "rej", "file": "c.rs", "line": 3, "reject": True, "cases": ["a"], "assertion": "boom", "patch": "rej.patch"},
            ],
            "challenges": [{"id": "ch1", "when": "pr", "catches": "x", "cases": ["a"], "passed": True, "exit": 0}],
        }
        errors = b["verify_materials"](card, challenges, manifest)
        self.assertTrue(any("script" in e for e in errors), errors)
        manifest["challenges"][0].update({"script": "check/ch1.sh", "bad": "check/bad.patch", "red_says": "boom"})
        self.assertEqual(b["verify_materials"](card, challenges, manifest), [])

    def test_key_mutants_command_has_testkit_and_timeout(self):
        b = break_module()
        self.assertIn("_mutants_cmd", b)
        self.assertIn("_mutants_timeout", b)
        cmd = b["_mutants_cmd"]("in.diff", "outdir")
        self.assertIn("--features testkit", cmd)
        self.assertIn("--caught", cmd)
        self.assertGreaterEqual(b["_mutants_timeout"](), 7200)

    def test_deletion_only_patch_tracks_removed_line(self):
        b = break_module()
        files, changed = b["_patch_files"](
            "--- a/tools/x.py\n+++ b/tools/x.py\n@@ -3,2 +3,1 @@\n keep\n-del\n")
        self.assertEqual(files, ["tools/x.py"])
        self.assertTrue(("tools/x.py", 4) in changed or ("tools/x.py", 3) in changed, changed)

    def test_nightly_guard_rejects_always(self):
        g = gate_module()
        root = TOOLS.parent
        nightly = (root / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        release = (root / ".github/workflows/release.yml").read_text(encoding="utf-8")
        bad = nightly.replace("if: github.ref == 'refs/heads/main'",
                              "if: github.ref == 'refs/heads/main' || always()")
        self.assertNotEqual(bad, nightly)
        self.assertTrue(g["provenance_errors"](bad, release))
        self.assertTrue(g["secrets_reachable"](bad, "refs/heads/task/P1-X45", True))

    def test_run_round_executes_challenges_and_replays(self):
        b = break_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            root.mkdir()
            git_repo(str(root), "init", "-b", "main")
            write(root, "docs/tasks/cards.json", json.dumps({"tasks": [{
                "id": "P1-X77", "owns": ["product.py", "product2.py"],
                "cases": [{"name": "x", "kind": "err"}],
                "green_cmd": "python3 -I tools/tests/test_check.py"}]}, ensure_ascii=False))
            write(root, "docs/tasks/_p15-challenges.json", json.dumps({"challenges": {
                "P1-X77": [{"kind": "reference", "when": "pr", "catches": "x"}]}}))
            write(root, "product.py", 'VALUE = "ok"\n')
            write(root, "product2.py", 'OK = True\n')
            write(root, "tools/tests/test_check.py", (
                "import pathlib, unittest\n"
                "class T(unittest.TestCase):\n"
                "    def test_x(self):\n"
                "        p = pathlib.Path('product.py').read_text()\n"
                "        self.assertIn('VALUE = \"ok\"', p, 'product must say ok')\n"
                "        q = pathlib.Path('product2.py').read_text()\n"
                "        self.assertIn('OK = True', q, 'product2 must say ok')\n"
                "unittest.main()\n"))
            git_repo(str(root), "add", ".")
            git_repo(str(root), "commit", "-m", "base")
            base = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
            write(root, "feature.txt", "new\n")
            git_repo(str(root), "add", "feature.txt")
            git_repo(str(root), "commit", "-m", "head")
            head = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
            p1 = ("--- a/product.py\n+++ b/product.py\n@@ -1 +1 @@\n"
                  "-VALUE = \"ok\"\n+VALUE = \"bad\"\n")
            p2 = ("--- a/product2.py\n+++ b/product2.py\n@@ -1 +1 @@\n"
                  "-OK = True\n+OK = False\n")
            rej = p1.replace("bad", "worse")
            check_json = {
                "card": "P1-X77", "base": base, "head": head,
                "patches": [
                    {"id": "p1", "file": "product.py", "line": 1, "cases": ["x"],
                     "assertion": "product must say ok", "patch": "chk/p1.patch"},
                    {"id": "p2", "file": "product2.py", "line": 1, "cases": ["x"],
                     "assertion": "product2 must say ok", "patch": "chk/p2.patch"},
                    {"id": "rej", "file": "product.py", "line": 1, "reject": True, "cases": ["x"],
                     "assertion": "product must say ok", "patch": "chk/rej.patch"},
                ],
                "challenges": [{"id": "ch1", "when": "pr", "catches": "x", "cases": ["x"],
                                "script": "chk/ch1.sh", "bad": "chk/bad.patch",
                                "red_says": "challenge red"}],
            }
            bad = ("--- a/product.py\n+++ b/product.py\n@@ -1 +1 @@\n"
                   "-VALUE = \"ok\"\n+VALUE = \"challenge_bad\"\n")
            script = ("#!/usr/bin/env bash\n"
                      "if grep -q 'VALUE = \"challenge_bad\"' product.py; then echo 'challenge red'; exit 1; fi\n"
                      "echo ok\n"
                      "echo 'did 1 checks'\n")
            write(root, "check.json", json.dumps(check_json))
            write(root, "chk/p1.patch", p1)
            write(root, "chk/p2.patch", p2)
            write(root, "chk/rej.patch", rej)
            write(root, "chk/bad.patch", bad)
            write(root, "chk/ch1.sh", script)
            git_repo(str(root), "checkout", "-b", "check/P1-X77")
            git_repo(str(root), "add", ".")
            git_repo(str(root), "commit", "-m", "check")
            check = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
            outcomes = pathlib.Path(tmp) / "out.json"
            errors = b["run_round"](str(root), "P1-X77", base, head, check, str(outcomes))
            self.assertEqual(errors, [])
            data = json.loads(outcomes.read_text(encoding="utf-8"))
            self.assertEqual(len(data["results"]), 4)
            self.assertTrue(all(r["status"] in ("caught", "ok") for r in data["results"]))

    def test_rust_custom_assert_message_is_kept(self):
        b = break_module()
        out = ("FAIL [ 0.1s] ( 1/2) pkg::t item\n"
               "thread 'item' panicked at x.rs:1:1:\n"
               "    余额不能为负\n")
        parsed = b["_parse_failures"](out)
        self.assertIn("余额不能为负", parsed["item"])

    def test_outer_card_is_not_treated_as_pure_test_first_round(self):
        b = break_module()
        card = {"id": "P15-X43", "kind": "outer", "cases": []}
        self.assertFalse(b["skip_pure_test"](["crates/a/tests/t.rs"], 1, card))

    def test_challenge_script_runs_strict(self):
        b = break_module()
        with tempfile.TemporaryDirectory() as tmp:
            rc1, _, _ = b["_run_cmd"](tmp, "false | tail -1", strict=True)
            rc2, _, _ = b["_run_cmd"](tmp, "false\necho done", strict=True)
            self.assertNotEqual(rc1, 0)
            self.assertNotEqual(rc2, 0)

    def test_nightly_job_env_secret_is_reported(self):
        g = gate_module()
        root = TOOLS.parent
        nightly = (root / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        release = (root / ".github/workflows/release.yml").read_text(encoding="utf-8")
        extra = ("\n  leaky:\n    if: ${{ vars.NIGHTLY_LIVE == 'true' }}\n"
                 "    env:\n      DEEPSEEK_API_KEY: ${{ secrets.DEEPSEEK_API_KEY }}\n"
                 "    runs-on: ubuntu-24.04\n    steps:\n      - run: true\n")
        self.assertTrue(g["provenance_errors"](nightly + extra, release))
        self.assertTrue(g["secrets_reachable"](nightly + extra, "refs/heads/task/P1-X45", True))

    def test_nested_j_row_uses_target_and_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "docs/04-spec/13-invariants.md",
                  "| J1 | x | `crates/agent-flow/tests/flow/sim.rs` · `t1` | y |\n")
            write(tmp, "crates/agent-flow/tests/flow/sim.rs", "fn t1() {}\n")
            write(tmp, "tools/required_tests.txt", "")
            junit = pathlib.Path(tmp) / "junit.xml"
            junit.write_text('<testsuites><testsuite name="s">'
                             '<testcase classname="agent-flow::flow" name="sim::t1"/>'
                             '</testsuite></testsuites>', encoding="utf-8")
            r = subprocess.run([sys.executable, "-I", str(TOOLS / "check_required_tests.py"),
                                str(junit), "--root", tmp], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_trial_card_with_runs_is_not_patch_verified(self):
        b = break_module()
        card = {"id": "P15-E33", "kind": "tests", "runs": ["trial.sh@ubuntu-24.04"], "cases": []}
        self.assertFalse(b["skip_pure_test"](["tools/trial/box/run.sh"], 1, card))

    def test_card_with_any_case_without_run_is_not_skipped(self):
        b = break_module()
        card = {"id": "P15-D01", "kind": "tests", "runs": ["sqlite@macos-15"],
                "cases": [{"name": "a", "run": "sqlite"}, {"name": "b"}]}
        self.assertFalse(b["skip_pure_test"](["tools/trial/sqlite/src/main.rs"], 1, card))

    def test_libtest_multiple_failures_keep_their_own_messages(self):
        b = break_module()
        out = ("test alpha_case ... FAILED\n"
               "test beta_case ... FAILED\n"
               "---- alpha_case stdout ----\n"
               "thread 'alpha_case' panicked at a.rs:1:1:\n"
               "first message\n"
               "---- beta_case stdout ----\n"
               "thread 'beta_case' panicked at b.rs:1:1:\n"
               "second message\n")
        parsed = b["_parse_failures"](out)
        self.assertIn("first message", parsed["alpha_case"])
        self.assertIn("second message", parsed["beta_case"])
        self.assertNotIn("second message", parsed["alpha_case"])

    def _tiny_break_repo(self, tmp, trusted, challenges, extra=None):
        root = pathlib.Path(tmp) / "r"
        root.mkdir()
        git_repo(str(root), "init", "-b", "main")
        write(root, "docs/tasks/cards.json", json.dumps({"tasks": [{
            "id": "P1-X77", "owns": ["product.py", "product2.py"],
            "cases": [{"name": "x", "kind": "err"}],
            "green_cmd": "python3 -I tools/tests/test_check.py"}]}, ensure_ascii=False))
        write(root, "docs/tasks/_p15-challenges.json", json.dumps({"challenges": {"P1-X77": trusted}}))
        write(root, "product.py", 'VALUE = "ok"\n')
        write(root, "product2.py", 'OK = True\n')
        write(root, "tools/tests/test_check.py", (
            "import pathlib, unittest\n"
            "class T(unittest.TestCase):\n"
            "    def test_x(self):\n"
            "        self.assertIn('VALUE = \"ok\"', pathlib.Path('product.py').read_text(), 'product must say ok')\n"
            "        self.assertIn('OK = True', pathlib.Path('product2.py').read_text(), 'product2 must say ok')\n"
            "unittest.main()\n"))
        git_repo(str(root), "add", ".")
        git_repo(str(root), "commit", "-m", "base")
        base = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
        write(root, "feature.txt", "new\n")
        git_repo(str(root), "add", "feature.txt")
        git_repo(str(root), "commit", "-m", "head")
        head = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
        p1 = ("--- a/product.py\n+++ b/product.py\n@@ -1 +1 @@\n"
              "-VALUE = \"ok\"\n+VALUE = \"bad\"\n")
        p2 = ("--- a/product2.py\n+++ b/product2.py\n@@ -1 +1 @@\n"
              "-OK = True\n+OK = False\n")
        rej = p1.replace("bad", "worse")
        check_json = {
            "card": "P1-X77", "base": base, "head": head,
            "patches": [
                {"id": "p1", "file": "product.py", "line": 1, "cases": ["x"],
                 "assertion": "product must say ok", "patch": "chk/p1.patch"},
                {"id": "p2", "file": "product2.py", "line": 1, "cases": ["x"],
                 "assertion": "product2 must say ok", "patch": "chk/p2.patch"},
                {"id": "rej", "file": "product.py", "line": 1, "reject": True, "cases": ["x"],
                 "assertion": "product must say ok", "patch": "chk/rej.patch"},
            ],
            "challenges": challenges,
        }
        write(root, "check.json", json.dumps(check_json))
        write(root, "chk/p1.patch", p1)
        write(root, "chk/p2.patch", p2)
        write(root, "chk/rej.patch", rej)
        for name, text in (extra or {}).items():
            write(root, name, text)
        git_repo(str(root), "checkout", "-b", "check/P1-X77")
        git_repo(str(root), "add", ".")
        git_repo(str(root), "commit", "-m", "check")
        check = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
        return str(root), base, head, check

    def test_pair_challenge_must_use_script_not_patch(self):
        b = break_module()
        with tempfile.TemporaryDirectory() as tmp:
            cp = ("--- a/product.py\n+++ b/product.py\n@@ -1 +1 @@\n"
                  "-VALUE = \"ok\"\n+VALUE = \"pair\"\n")
            root, base, head, check = self._tiny_break_repo(
                tmp, [{"kind": "pair", "when": "pr", "catches": "x"}],
                [{"id": "ch1", "when": "pr", "catches": "x", "cases": ["x"], "patch": "chk/ch1.patch",
                  "assertion": "product must say ok", "passed": True, "exit": 0}],
                {"chk/ch1.patch": cp})
            errors = b["run_round"](root, "P1-X77", base, head, check, str(pathlib.Path(tmp) / "o.json"))
            self.assertTrue(errors)

    def test_script_challenge_output_stored_and_empty_is_red(self):
        b = break_module()
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._tiny_break_repo(
                tmp, [{"kind": "reference", "when": "pr", "catches": "x"}],
                [{"id": "ch1", "when": "pr", "catches": "x", "cases": ["x"], "script": "chk/ch.sh"}],
                {"chk/ch.sh": "exit 0\n"})
            errors = b["run_round"](root, "P1-X77", base, head, check, str(pathlib.Path(tmp) / "o.json"))
            self.assertTrue(errors)
        with tempfile.TemporaryDirectory() as tmp:
            bad = ("--- a/product.py\n+++ b/product.py\n@@ -1 +1 @@\n"
                   "-VALUE = \"ok\"\n+VALUE = \"challenge_bad\"\n")
            script = ("#!/usr/bin/env bash\n"
                      "if grep -q 'VALUE = \"challenge_bad\"' product.py; then\n"
                      "  echo 'challenge red assertion'; exit 1\n"
                      "fi\n"
                      "echo script-output-ok\n"
                      "echo 'did 1 checks'\n")
            root, base, head, check = self._tiny_break_repo(
                tmp, [{"kind": "reference", "when": "pr", "catches": "x"}],
                [{"id": "ch1", "when": "pr", "catches": "x", "cases": ["x"],
                  "script": "chk/ch.sh", "bad": "chk/bad.patch", "red_says": "challenge red assertion"}],
                {"chk/ch.sh": script, "chk/bad.patch": bad})
            out = pathlib.Path(tmp) / "o.json"
            errors = b["run_round"](root, "P1-X77", base, head, check, str(out))
            self.assertEqual(errors, [])
            data = json.loads(out.read_text(encoding="utf-8"))
            hit = next(r for r in data["results"] if r["id"] == "ch1")
            self.assertIn("script-output-ok", (hit.get("message") or "") + (hit.get("output") or ""))

    def test_challenge_catches_must_match_registry_and_be_unique(self):
        b = break_module()
        card = {"id": "P1-X77", "cases": [{"name": "a", "kind": "err"}]}
        trusted = [{"kind": "reference", "when": "pr", "catches": "x"},
                   {"kind": "reference", "when": "pr", "catches": "y"}]
        def manifest(challenges):
            return {
                "card": "P1-X77",
                "patches": [
                    {"id": "p1", "file": "a.rs", "line": 1, "cases": ["a"], "assertion": "boom", "patch": "p1.patch"},
                    {"id": "p2", "file": "b.rs", "line": 2, "cases": ["a"], "assertion": "boom", "patch": "p2.patch"},
                    {"id": "rej", "file": "c.rs", "line": 3, "reject": True, "cases": ["a"], "assertion": "boom", "patch": "rej.patch"},
                ],
                "challenges": challenges,
            }
        good = [{"id": "c1", "catches": "x", "cases": ["a"], "script": "s1.sh",
                 "bad": "b1.patch", "red_says": "red one"},
                {"id": "c2", "catches": "y", "cases": ["a"], "script": "s2.sh",
                 "bad": "b2.patch", "red_says": "red two"}]
        self.assertEqual(b["verify_materials"](card, trusted, manifest(good)), [])
        self.assertTrue(b["verify_materials"](card, trusted, manifest(
            [{"id": "c1", "cases": ["a"], "script": "s1.sh"}, good[1]])))
        self.assertTrue(b["verify_materials"](card, trusted, manifest(
            [{"id": "c1", "catches": "nope", "cases": ["a"], "script": "s1.sh"}, good[1]])))
        self.assertTrue(b["verify_materials"](card, trusted, manifest(
            [good[0], {"id": "c2", "catches": "x", "cases": ["a"], "script": "s2.sh"}])))
        self.assertTrue(b["verify_materials"](card, trusted, manifest(
            [good[0], {"id": "c2", "catches": "y", "cases": ["a"], "script": "s1.sh"}])))

    def test_challenge_script_content_must_be_unique(self):
        b = break_module()
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._tiny_break_repo(
                tmp, [{"kind": "reference", "when": "pr", "catches": "x"},
                      {"kind": "reference", "when": "pr", "catches": "y"}],
                [{"id": "c1", "catches": "x", "cases": ["x"], "script": "chk/s1.sh"},
                 {"id": "c2", "catches": "y", "cases": ["x"], "script": "chk/s2.sh"}],
                {"chk/s1.sh": "echo same\n", "chk/s2.sh": "echo same\n"})
            errors = b["run_round"](root, "P1-X77", base, head, check, str(pathlib.Path(tmp) / "o.json"))
            self.assertTrue(errors)


    def test_pure_test_first_round_skips_before_check_branch(self):
        b = break_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            root.mkdir()
            git_repo(str(root), "init", "-b", "main")
            write(root, "docs/tasks/cards.json", json.dumps({"tasks": [{
                "id": "P1-X77", "owns": [], "cases": [{"name": "x", "kind": "err"}],
                "green_cmd": "true"}]}, ensure_ascii=False))
            write(root, "docs/tasks/_p15-challenges.json", json.dumps({"challenges": {"P1-X77": []}}))
            write(root, "product.py", "x\n")
            git_repo(str(root), "add", ".")
            git_repo(str(root), "commit", "-m", "base")
            base = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
            write(root, "tools/tests/test_new.py", "# new\n")
            git_repo(str(root), "add", ".")
            git_repo(str(root), "commit", "-m", "head")
            head = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
            out = pathlib.Path(tmp) / "out.json"
            errors = b["run_round"](str(root), "P1-X77", base, head, "origin/no-check", str(out))
            self.assertEqual(errors, [])
            self.assertIn("skip", out.read_text(encoding="utf-8"))

    def test_mutation_cases_red_says_is_normalized_and_checked(self):
        b = break_module()
        card = {"id": "P1-X77", "cases": [{"name": "a", "kind": "err"}]}
        challenges = [{"kind": "mutation", "when": "pr", "catches": "x"}]
        manifest = {
            "card": "P1-X77",
            "patches": [
                {"id": "p1", "file": "a.rs", "line": 1, "cases": ["a"], "assertion": "boom", "patch": "p1.patch"},
                {"id": "p2", "file": "b.rs", "line": 2, "cases": ["a"], "assertion": "boom", "patch": "p2.patch"},
                {"id": "rej", "file": "c.rs", "line": 3, "reject": True, "cases": ["a"], "assertion": "boom", "patch": "rej.patch"},
            ],
            "challenges": [{"id": "ch", "catches": "x", "patch": "p.patch", "cases": ["a"],
                            "passed": True, "exit": 0, "red_says": "check this message"}],
        }
        self.assertEqual(b["verify_materials"](card, challenges, manifest), [])
        self.assertEqual(manifest["challenges"][0]["assertion"], "check this message")
        meta = {"base": "b" * 40, "head": "h" * 40, "check": "c" * 40}
        base_out = {
            "base": "b" * 40, "head": "h" * 40, "check": "c" * 40, "selected": ["ch"],
            "baseline": {"status": "ok", "exit": 0, "commit": "h" * 40},
            "results": [{"id": "ch", "commit": "h" * 40, "patch_applied": True, "compiled": True,
                         "exit": 1, "command_exit": 1, "status": "caught", "failed_test": "a",
                         "failed_cases": ["a"], "failed_messages": {"a": "check this message"},
                         "message": "check this message"}],
        }
        expected = {"ch": {"cases": ["a"], "assertion": manifest["challenges"][0]["assertion"],
                           "mode": "challenge"}}
        self.assertEqual(b["verify_outcomes"](["ch"], meta, dict(base_out), "h" * 40, expected), [])
        bad = json.loads(json.dumps(base_out))
        bad["results"][0]["failed_messages"] = {"a": "other"}
        bad["results"][0]["message"] = "other"
        errs = b["verify_outcomes"](["ch"], meta, bad, "h" * 40, expected)
        self.assertTrue(any("红的不是点名的断言" in e for e in errs), errs)
class X56BatchGateChecks(unittest.TestCase):
    SHA = "a" * 40
    OTHER = "b" * 40
    _cards_cache = None
    STAGES_ORDER = ["1", "2A", "2B", "3", "4", "A", "B"]
    UX_ALL = ["UX01", "UX02", "UX03", "UX04", "UX05", "UX06", "UX07", "UX08"]
    J_COUNTS = {"1": 3, "2A": 6, "2B": 12, "3": 14, "4": 15, "A": 16, "B": 16}
    PG_ROWS = [
        ("test_pg01_base", "1", "X34", "scenarios", "linux", "clean cached"),
        ("test_pg01_catalog", "2A", "X41", "scenarios", "linux", "A B C D"),
        ("test_pg01_full", "4", "X46", "scenarios", "linux", "A B C D"),
        ("test_pg02_light", "2B", "X44", "scenarios", "linux", "chat submit"),
        ("test_pg03_branch", "2B", "X49", "joint", "linux", "exception review tool_entry child_entry dynamic_entry durable_wait"),
        ("test_pg03_reuse", "3", "X45", "scenarios", "linux macos windows", "draft publish pinned_flow"),
        ("test_pg04_cold", "2A", "X35", "joint", "linux windows", "mcp skill browser"),
        ("test_pg04_vendor", "2B", "X43", "joint", "linux windows", "deny allow"),
        ("test_pg04_remote", "3", "X45", "joint", "linux windows", "provider remote"),
        ("test_pg04_memory", "4", "X46", "joint", "linux macos", "irrelevant required"),
        ("test_pg05_release", "2B", "X44", "joint", "linux", "finish cancel keep"),
        ("test_pg05_chat", "4", "X50", "scenarios", "linux", "same fresh"),
        ("test_pg06_near", "2A", "X41", "joint", "linux windows", "zh en"),
        ("test_pg01_paired", "A", "D14", "evals/test_four_ways.py", "linux", "A B C D"),
    ]

    def _write(self, root, rel, text):
        p = pathlib.Path(root) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def _write_json(self, path, doc):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        try:
            stage_dir = path.parent
            mapping_path = stage_dir / "artifacts.json"
            if path.name != "artifacts.json" and mapping_path.is_file():
                mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
                aid = mapping.get(path.name)
                if aid is not None and len(stage_dir.parents) >= 4:
                    fake_art = stage_dir.parents[3] / "fake" / "artifacts.json"
                    if fake_art.is_file():
                        arts = json.loads(fake_art.read_text(encoding="utf-8"))
                        entry = arts.get(str(aid))
                        if isinstance(entry, dict):
                            entry["digest"] = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
                            fake_art.write_text(json.dumps(arts, ensure_ascii=False), encoding="utf-8")
        except (OSError, ValueError):
            pass

    @classmethod
    def _repo_cards(cls):
        if cls._cards_cache is None:
            cards = []
            for p in sorted((TOOLS.parent / "docs" / "tasks").glob("*.json")):
                try:
                    doc = json.loads(p.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                if not isinstance(doc, dict):
                    continue
                for card in doc.get("tasks", []):
                    if not isinstance(card, dict) or not card.get("id"):
                        continue
                    entry = {"id": card["id"], "stage": card.get("stage")}
                    if card.get("kind"):
                        entry["kind"] = card["kind"]
                    entry["cases"] = [{"kind": c.get("kind")} for c in card.get("cases", [])
                                       if isinstance(c, dict)]
                    cards.append(entry)
            cls._cards_cache = cards
        return cls._cards_cache

    @classmethod
    def _review_cards_for(cls, stage):
        mapped = {"A": "5", "B": "5"}.get(stage, stage)
        out = set()
        for card in cls._repo_cards():
            cid = str(card["id"])
            if str(card.get("stage") or "") != mapped:
                continue
            if cid.startswith("P15-G"):
                out.add(cid)
                continue
            parts = cid.split("-")
            letter = parts[1][0] if len(parts) > 1 and parts[1] else ""
            if letter in ("F", "L", "P") or (
                    letter == "R" and any(c.get("kind") == "crash" for c in card.get("cases", []))):
                out.add(cid)
        return sorted(out)

    def _write_repo_cards(self, root):
        self._write(root, "docs/tasks/cards.json",
                    json.dumps({"tasks": self._repo_cards()}, ensure_ascii=False))

    def _yaml_text(self, name):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        return g["_strip_yaml_comments"]((TOOLS.parent / ".github/workflows" / name).read_text(encoding="utf-8"))

    def _fake_gh(self, fake_root):
        bindir = fake_root / "bin"
        bindir.mkdir(parents=True, exist_ok=True)
        script = bindir / "gh"
        script.write_text(textwrap.dedent(r'''
            #!@PYTHON@ -IS
            import json, os, sys  # 一次批门要叫它二十多次，只带用得着的，起得快
            cfg = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))

            def at(name):
                return os.path.join(cfg, name)
            args = sys.argv[1:]

            def load(name, default):
                if not os.path.isfile(at(name)):
                    return default
                with open(at(name), encoding="utf-8") as f:
                    return json.load(f)

            def git_contains(branch, sha):
                import subprocess
                for ref in (f"refs/heads/{branch}", f"refs/remotes/origin/{branch}"):
                    p = subprocess.run(["git", "rev-parse", "--verify", ref], capture_output=True, text=True)
                    if p.returncode != 0:
                        continue
                    refsha = p.stdout.strip()
                    q = subprocess.run(["git", "merge-base", "--is-ancestor", sha, ref], capture_output=True)
                    if q.returncode == 0:
                        return "identical" if refsha == sha else "behind"
                return "diverged"

            if args[:2] == ["run", "list"]:
                runs = load("runs.json", [])
                branch = sha = wf = event = None
                for i, a in enumerate(args):
                    if a == "--branch" and i + 1 < len(args):
                        branch = args[i + 1]
                    if a == "--commit" and i + 1 < len(args):
                        sha = args[i + 1]
                    if a == "--workflow" and i + 1 < len(args):
                        wf = args[i + 1]
                    if a == "--event" and i + 1 < len(args):
                        event = args[i + 1]
                sel = [r for r in runs if
                       (branch is None or r.get("branch") == branch) and
                       (sha is None or r.get("head_sha") == sha) and
                       (wf is None or r.get("workflow") == wf) and
                       (event is None or r.get("event") == event)]
                if "--jq" in args:
                    expr = args[args.index("--jq") + 1] if args.index("--jq") + 1 < len(args) else ""
                    successes = [r for r in sel if r.get("conclusion") == "success"]
                    if "databaseId" in expr:
                        print(successes[0].get("databaseId", "") if successes else "")
                    else:
                        print(len(successes))
                else:
                    print(json.dumps(sel))
                sys.exit(0)

            if args[:2] == ["run", "view"]:
                rid = args[2] if len(args) > 2 else ""
                runs = load("runs.json", [])
                run = next((r for r in runs if str(r.get("databaseId")) == str(rid) or str(r.get("id")) == str(rid)), {})
                jobs = run.get("jobs")
                if isinstance(jobs, dict):
                    jobs = [{"name": k, "conclusion": v} for k, v in jobs.items()]
                elif not isinstance(jobs, list):
                    jobs = []
                if "--jq" in args:
                    expr = args[args.index("--jq") + 1] if args.index("--jq") + 1 < len(args) else ""
                    if ".jobs[]" in expr:
                        names = ("test ubuntu-24.04", "test macos-15", "test windows-2025")
                        print(sum(1 for j in jobs if isinstance(j, dict) and j.get("name") in names and j.get("conclusion") == "success"))
                    else:
                        print(len(jobs))
                else:
                    print(json.dumps({"jobs": jobs}))
                sys.exit(0)

            if args[:1] == ["api"]:
                ep = args[1]
                if "/issues" in ep:
                    if os.path.exists(at("issues_fail")):
                        print("issues API failed", file=sys.stderr)
                        sys.exit(1)
                    issues = load("issues.json", [])
                    if ep.rsplit("/", 1)[-1].isdigit():
                        n = int(ep.rsplit("/", 1)[1])
                        print(json.dumps(next((x for x in issues if x.get("number") == n), {})))
                    else:
                        print(json.dumps(issues))
                    sys.exit(0)
                if "/actions/workflows/nightly.yml/runs" in ep:
                    print(json.dumps(load("nightly.json", {"workflow_runs": []})))
                    sys.exit(0)
                if "/actions/runs/" in ep and "/artifacts" not in ep:
                    if os.path.exists(at("actions_run_fail")):
                        print("run lookup failed", file=sys.stderr)
                        sys.exit(1)
                    rid = ep.split("/actions/runs/", 1)[1].split("/", 1)[0]
                    runs = load("actions_runs.json", {})
                    if str(rid) in runs:
                        print(json.dumps(runs[str(rid)]))
                        sys.exit(0)
                    print("run not found", file=sys.stderr)
                    sys.exit(1)
                if "/actions/artifacts/" in ep:
                    if os.path.exists(at("artifact_fail")):
                        print("artifact API failed", file=sys.stderr)
                        sys.exit(1)
                    if ep.endswith("/zip"):
                        aid = ep.split("/actions/artifacts/", 1)[1].split("/", 1)[0]
                        zname = load("artifact_zips.json", {}).get(str(aid))
                        if not zname or not os.path.isfile(at(zname)):
                            print("artifact zip missing", file=sys.stderr)
                            sys.exit(1)
                        with open(at(zname), "rb") as f:
                            sys.stdout.buffer.write(f.read())
                        sys.exit(0)
                    aid = ep.rsplit("/", 1)[1]
                    print(json.dumps(load("artifacts.json", {}).get(str(aid), {})))
                    sys.exit(0)
                if "/releases" in ep:
                    print(json.dumps(load("releases.json", [])))
                    sys.exit(0)
                if "/commits/" in ep and "/statuses" in ep:
                    sha = ep.split("/commits/", 1)[1].split("/statuses", 1)[0]
                    data = load("statuses.json", {})
                    if isinstance(data, dict):
                        print(json.dumps(data.get(sha, [])))
                    else:
                        print(json.dumps(data))
                    sys.exit(0)
                if "/compare/" in ep:
                    rest = ep.split("/compare/", 1)[1]
                    branch, sha = rest.split("...", 1)
                    print(json.dumps({"status": git_contains(branch, sha)}))
                    sys.exit(0)
                print("{}")
                sys.exit(0)
            print("[]")
        ''').lstrip().replace("@PYTHON@", os.path.realpath(sys.executable)), encoding="utf-8")
        script.chmod(0o755)
        for name, default in (("issues.json", []), ("nightly.json", {"workflow_runs": []}),
                              ("artifacts.json", {}), ("runs.json", []), ("releases.json", []),
                              ("statuses.json", {}), ("actions_runs.json", {})):
            if not (fake_root / name).exists():
                self._write_json(fake_root / name, default)
        return script

    def _env(self, tmp, fake_root):
        fake_root.mkdir(parents=True, exist_ok=True)
        self._fake_gh(fake_root)
        return dict(os.environ, PATH=str(fake_root / "bin") + os.pathsep + os.environ.get("PATH", ""),
                    GH_REPO="owner/repo", GITHUB_REPOSITORY="owner/repo", GH_TOKEN="tok",
                    GITHUB_OUTPUT=str(pathlib.Path(tmp) / "gh-output"), EVENT="push")

    def _write_session_records(self, root, stage, commit, cards, models=None):
        base = pathlib.Path(root) / "docs" / "evidence" / "gates" / str(stage)
        base.mkdir(parents=True, exist_ok=True)
        models = models or {"Opus 5.6": 2, "Fable 5.2": 1}
        for sid in ("s1", "s2", "s3"):
            doc = {"session": sid, "models": models, "start": "2026-12-28T00:00:00Z",
                   "end": "2026-12-28T00:01:00Z", "cards": sorted(set(cards)),
                   "commit": commit, "sha256": "0" * 64}
            (base / f"{sid}.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        return base

    def _build_stage(self, tmp, stage="1", sha=None):
        sha = sha or self.SHA
        root = pathlib.Path(tmp) / "repo"
        fake = pathlib.Path(tmp) / "fake"
        root.mkdir(parents=True, exist_ok=True)
        [self._write(root, "tools/" + _p.name, _p.read_text(encoding="utf-8")) for _p in sorted(TOOLS.glob("gate*.py")) if _p.name != "gate_audit.py"]
        self._write_repo_cards(root)
        self._write(root, "Cargo.toml", '[workspace.package]\nversion = "0.2.0"\n')
        d = root / "target" / "gate" / stage
        d.mkdir(parents=True, exist_ok=True)
        self._write_json(d / "linux.json", {"commit": sha, "run": 101, "result": "pass", "scenes": {"AT01": "pass", "AT10": "pass"}})
        self._write_json(d / "macos.json", {"commit": sha, "run": 102, "result": "pass", "scenes": {"AT01": "pass", "AT10": "pass"}})
        self._write_json(d / "windows.json", {"commit": sha, "run": 103, "result": "pass", "scenes": {"AT01": "pass", "AT10": "pass"}})
        self._write_json(d / "drill.json", {"commit": sha, "run": 104, "result": "pass", "crates_changed": 0})
        self._write_json(d / "usability.json", {"commit": sha, "run": 105, "result": "pass",
                                                "gates": {"usability": "pass", "asks": "pass"}})
        audit = {"commit": sha, "run": 106, "result": "pass", "counts": {"ledger": 0}, "faults": "pass"}
        self._write_json(d / "audit.json", audit)
        if stage in ("2A", "2B", "3", "4", "A", "B"):
            daily = {"commit": sha, "run": 106, "result": "pass", "counts": {"ledger": 0},
                     "faults": "pass", "artifact": 11,
                     "gates": {"usability": "pass", "asks": "pass"}}
            self._write_json(d / "daily.json", daily)
        self._write_json(d / "coverage.json", {"commit": sha, "run": 107, "result": "pass", "files": 12})
        self._write_json(d / "mutants.json", {"commit": sha, "run": 108, "result": "pass", "survivors": []})
        ux = {k: "pass" for k in self.UX_ALL}
        self._write_json(d / "perf.json", {"commit": sha, "run": 109, "result": "pass",
                                           "slowdown_percent": 0, "reason": "",
                                           "ux": ux, "observations": {k: "trace and external timing" for k in ux}})
        self._write_json(d / f"finish-{stage}.json", {"commit": sha, "run": 110,
                                                      "runs": ["pass", "pass", "pass"]})
        self._write(d, "step9-fake.raw.log", "fake model: pass\n")
        meta_doc = {"commit": sha, "run": 9001, "step": 9,
                    "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                    "exit_code": 0, "command": "fake", "raw": "step9-fake.raw.log",
                    "stdout": "step9-fake.stdout.log"}
        self._write_json(d / "step9-fake.meta.json", meta_doc)
        pkg, crit = f"pkg-{sha[:8]}", "criteria-v1"
        jobs = []
        for i in range(1, self.J_COUNTS[stage] + 1):
            row = {"id": f"J{i:02d}", "commit": sha, "package": pkg, "criteria": crit,
                   "step": "9", "status": "pass", "authorized": True, "groups": ["UX04"]}
            if f"J{i:02d}" == "J16":
                row.update(status="not run", authorized=False, disclosed=True)
            if f"J{i:02d}" == "J14":
                row.update(groups=["UX04"], full_load=True)
            jobs.append(row)
        if stage in ("2B", "3", "4", "A", "B"):
            for i in range(1, 9):
                jobs.append({"id": f"CA{i:02d}", "commit": sha, "package": pkg, "criteria": crit,
                             "step": "9", "status": "pass", "authorized": True})
        stage_idx = self.STAGES_ORDER.index(stage)
        for selector, first, author, target, systems, groups in self.PG_ROWS:
            if self.STAGES_ORDER.index(first) > stage_idx:
                continue
            fpath = target if target.endswith(".py") else f"tests/{target}/tests/outer_{author.lower()}.rs"
            for system in systems.split():
                for group in groups.split():
                    jobs.append({"kind": "progressive", "selector": selector, "file": fpath,
                                 "system": system, "group": group, "status": "pass",
                                 "commit": sha, "package": pkg, "criteria": crit, "step": "9"})
        self._write_json(d / "jobs.json", {"commit": sha, "package": pkg, "criteria": crit, "jobs": jobs})
        questions = {f"q{i:02d}": ["pass", "pass", "pass"] for i in range(32)}
        judge_stage = "5" if stage in ("A", "B") else stage
        self._write_json(d / "judge-all.json", {
            "format": "judge-v1", "commit": sha, "stage": judge_stage, "package": pkg, "criteria": crit,
            "suites": {f"finish-{stage}": {"runs": ["pass", "pass", "pass"]},
                       "regression": {"questions": questions}},
        })
        cards_line = " ".join(self._review_cards_for(stage))
        self._write_session_records(root, stage, sha, self._review_cards_for(stage) + ["P15-Z9"])
        self._write(root, "docs/gates/" + stage + "-review-1.md", textwrap.dedent(f'''\
            Commit: {sha}
            Round: 1
            Token: tok-1
            Issue: 7
            Result: pass
            step 1: evidence
            step 2: evidence
            step 3: evidence
            step 4: evidence
            step 5: evidence
            step 6: evidence
            step 7: evidence
            step 8: evidence
            step 9: evidence

            ## 总体通读
            Session: s1 Model: Opus 5.6 Cards: {cards_line}

            ## 状态机、事务、权限通读
            Session: s2 Model: Fable 5.2 Cards: {cards_line}

            ## 校验“管得太死的”
            Session: s3 Model: Opus 5.6 Cards: {cards_line}

            ## 证据与未运行项
            none
        '''))
        env = self._env(tmp, fake)
        self._write_json(fake / "issues.json", [{
            "number": 7,
            "body": f"Batch: {stage}\nCommit: {sha}\nRound: 1\nToken: tok-1",
        }])
        self._write_json(fake / "nightly.json", {"workflow_runs": [{"head_sha": sha, "conclusion": "success"}]})
        artifacts = {}
        mapping = {}
        next_id = 1000
        for p in sorted(d.glob("*")):
            if not p.is_file() or p.name == "artifacts.json":
                continue
            doc = {}
            if p.suffix == ".json":
                doc = json.loads(p.read_text(encoding="utf-8"))
            if p.name == "daily.json":
                aid = 11
            else:
                aid = next_id
                next_id += 1
            mapping[p.name] = aid
            artifacts[str(aid)] = {
                "id": aid,
                "name": f"gate-{stage}",
                "digest": "sha256:" + hashlib.sha256(p.read_bytes()).hexdigest(),
                "workflow_run": {"head_sha": sha, "id": doc.get("run", 9001)},
            }
        self._write_json(d / "artifacts.json", mapping)
        self._write_json(fake / "artifacts.json", artifacts)
        run_docs = {}
        for entry in artifacts.values():
            rid = (entry.get("workflow_run") or {}).get("id")
            if rid is not None:
                run_docs[str(rid)] = {
                    "id": int(rid), "name": "manual", "display_title": "manual",
                    "path": ".github/workflows/manual.yml", "head_sha": sha,
                    "event": "workflow_dispatch", "status": "completed", "conclusion": "success",
                    "run_number": int(rid), "run_attempt": 1, "head_branch": "task/P1-X56",
                    "repository": {"full_name": "owner/repo", "id": 1},
                    "head_repository": {"full_name": "owner/repo", "id": 1},
                    "triggering_actor": {"login": "owner", "id": 1},
                }
        self._write_json(fake / "actions_runs.json", run_docs)
        return {"tmp": pathlib.Path(tmp), "root": root, "fake": fake, "stage_dir": d,
                "env": env, "sha": sha, "pn": pkg, "crit": crit}

    def _refresh_artifact(self, info, filename="daily.json", artifact_id="11", commit=None):
        path = info["stage_dir"] / filename
        artifacts = json.loads((info["fake"] / "artifacts.json").read_text(encoding="utf-8"))
        prev = artifacts.get(str(artifact_id), {})
        wr = dict(prev.get("workflow_run") or {})
        wr["head_sha"] = commit or info["sha"]
        artifacts[str(artifact_id)] = {
            "id": int(artifact_id),
            "name": prev.get("name") or f"gate-{info['stage_dir'].name}",
            "digest": "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest(),
            "workflow_run": wr,
        }
        self._write_json(info["fake"] / "artifacts.json", artifacts)

    def _run_stage(self, info, stage="1"):
        return subprocess.run([sys.executable, "-I", "tools/gate.py", "--stage", stage],
                              cwd=info["root"], env=info["env"], capture_output=True, text=True)

    def _out(self, proc):
        return proc.stdout + proc.stderr

    def _release_steps(self):
        text = (TOOLS.parent / ".github/workflows/release.yml").read_text(encoding="utf-8")
        lines = text.splitlines()
        start = next(i for i, l in enumerate(lines) if l == "  check-version:")
        end = next((i for i in range(start + 1, len(lines))
                    if re.match(r"^  [a-z0-9-]+:\s*$", lines[i])), len(lines))
        block = lines[start:end]
        steps = []
        cur = None
        run = []
        in_run = False

        def flush():
            nonlocal cur, run, in_run
            if cur is not None:
                steps.append((cur, "\n".join(run).rstrip()))
            cur = None
            run = []
            in_run = False

        for line in block:
            m = re.match(r"^      - name:\s*(.+?)\s*$", line)
            if m:
                flush()
                cur = m.group(1)
                continue
            if cur is None:
                continue
            if not in_run:
                if re.match(r"^        run:\s*\|\s*$", line):
                    in_run = True
                    continue
                m2 = re.match(r"^        run:\s*(.+?)\s*$", line)
                if m2:
                    run.append(m2.group(1))
                continue
            if line.strip() == "" or len(line) - len(line.lstrip()) >= 10:
                run.append(line[10:] if len(line) >= 10 else "")
            else:
                in_run = False
        flush()
        return steps

    def _run_release(self, info, tag, sha):
        out_file = info["tmp"] / "gh-output"
        out_file.write_text("", encoding="utf-8")
        env = dict(info["env"], GITHUB_SHA=sha, GITHUB_REF_NAME=tag,
                   GITHUB_REF="refs/tags/" + tag, GITHUB_EVENT_NAME="push", TAG=tag)
        out = ""
        rc = 0
        for name, script in self._release_steps():
            proc = subprocess.run(["bash", "-e", "-c", script], cwd=info["root"], env=env,
                                  capture_output=True, text=True)
            out += proc.stdout + proc.stderr
            if proc.returncode != 0:
                rc = proc.returncode
                break
        return rc, out

    def _setup_release(self, tmp, version="0.2.0", stage="1", tag_on="main",
                       change_after_gate=False, gate=True, reviews="valid",
                       runs=None, releases=None, statuses=None):
        root = pathlib.Path(tmp) / "repo"
        fake = pathlib.Path(tmp) / "fake"
        root.mkdir(parents=True, exist_ok=True)
        [self._write(root, "tools/" + _p.name, _p.read_text(encoding="utf-8")) for _p in sorted(TOOLS.glob("gate*.py")) if _p.name != "gate_audit.py"]
        self._write_repo_cards(root)
        self._write(root, "Cargo.toml", f'[workspace.package]\nversion = "{version}"\n')
        self._write(root, "crates/agent-runner/src/run.rs", "fn run() {}\n")
        self._write(root, "README.md", "readme\n")

        def git(*args):
            proc = subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                                  cwd=root, capture_output=True, text=True)
            if proc.returncode:
                raise AssertionError(proc.stderr)
            return proc.stdout.strip()

        git("init", "-b", "main")
        git("remote", "add", "origin", str(root))
        git("add", ".")
        git("commit", "-m", "base")
        base = git("rev-parse", "HEAD")
        git("checkout", "-b", "task/P1-X06")
        git("commit", "--allow-empty", "-m", "candidate")
        cand = git("rev-parse", "HEAD")
        git("checkout", "main")
        if change_after_gate:
            self._write(root, "crates/agent-runner/src/run.rs", "fn run() { changed(); }\n")
        self._write(root, "docs/notes.md", "report or explanation\n")
        self._write(root, "evals/evidence/old.json", '{"old": true}\n')
        self._write(root, "README.md", "readme updated\n")
        git("add", ".")
        git("commit", "-m", "tagtree")
        tag_sha = git("rev-parse", "HEAD")
        if tag_on != "main":
            git("checkout", "-b", tag_on, base)
            if version.endswith(".1"):
                self._write(root, "Cargo.toml", f'[workspace.package]\nversion = "{version}"\n')
                self._write(root, "crates/agent-runner/src/run.rs", "fn run() { fixed(); }\n")
                git("add", ".")
                git("commit", "-m", "patch fix")
            else:
                git("commit", "--allow-empty", "-m", "release branch")
            tag_sha = git("rev-parse", "HEAD")
        git("checkout", "main")
        git("tag", "-f", "v" + version, tag_sha)
        if gate:
            steps = "".join(f"step {i}: evidence\n" for i in range(1, 11))
            self._write(root, f"docs/gates/{stage}.md",
                        f"Result: pass\nCommit: {cand}\nCandidate: {cand}\nBatch: {stage}\n" + steps)
        cards_line = " ".join(self._review_cards_for(stage))
        review_body = textwrap.dedent(f'''\
            Commit: {cand}
            Round: {{round}}
            Token: {{token}}
            Issue: {{issue}}
            Result: {{result}}
            step 1: evidence
            step 2: evidence
            step 3: evidence
            step 4: evidence
            step 5: evidence
            step 6: evidence
            step 7: evidence
            step 8: evidence
            step 9: evidence

            ## 总体通读
            Session: s1 Model: Opus 5.6 Cards: {cards_line}

            ## 状态机、事务、权限通读
            Session: s2 Model: Fable 5.2 Cards: {cards_line}

            ## 校验“管得太死的”
            Session: s3 Model: Opus 5.6 Cards: {cards_line}

            ## 证据与未运行项
            none
        ''')
        if reviews == "valid":
            self._write(root, f"docs/gates/{stage}-review-1.md",
                        review_body.format(round=1, token="tok-1", issue=7, result="pass"))
        elif reviews == "fix-first":
            self._write(root, f"docs/gates/{stage}-review-1.md",
                        review_body.format(round=1, token="tok-1", issue=7, result="fix-first"))
        elif reviews == "weaker":
            old = "c" * 40
            old_body = review_body.replace("Commit: " + cand, "Commit: " + old)
            self._write(root, f"docs/gates/{stage}-review-1.md",
                        old_body.format(round=1, token="tok-old", issue=6, result="fix-first"))
            self._write(root, f"docs/gates/{stage}-review-2.md",
                        review_body.format(round=1, token="tok-old", issue=6, result="fix-first"))
            self._write(root, f"docs/gates/{stage}-review-3.md",
                        review_body.format(round=2, token="tok-2", issue=7, result="pass"))
        self._write_session_records(root, stage, cand, self._review_cards_for(stage))
        env = self._env(tmp, fake)
        if reviews == "weaker":
            issue_body = f"Batch: {stage}\nCommit: {cand}\nRound: 2\nToken: tok-2"
        else:
            issue_body = f"Batch: {stage}\nCommit: {cand}\nRound: 1\nToken: tok-1"
        self._write_json(fake / "issues.json", [{"number": 7, "body": issue_body}])
        if runs is None:
            jobs_ok = {"test ubuntu-24.04": "success", "test macos-15": "success",
                       "test windows-2025": "success"}
            if tag_on == "main":
                runs = [{"workflow": "ci.yml", "branch": "main", "event": "push",
                         "head_sha": tag_sha, "conclusion": "success", "databaseId": 501,
                         "jobs": dict(jobs_ok)}]
            else:
                runs = [{"workflow": "ci.yml", "branch": tag_on, "event": "push",
                         "head_sha": tag_sha, "conclusion": "success", "databaseId": 502,
                         "jobs": dict(jobs_ok)}]
        self._write_json(fake / "runs.json", runs)
        self._write_json(fake / "nightly.json", {"workflow_runs": [{"head_sha": tag_sha, "conclusion": "success"}]})
        self._write_json(fake / "releases.json", [] if releases is None else releases)
        self._write_json(fake / "statuses.json", {} if statuses is None else statuses)
        self._write_json(fake / "artifacts.json", {})
        return {"tmp": pathlib.Path(tmp), "root": root, "fake": fake, "env": env,
                "cand": cand, "tag": tag_sha, "base": base, "stage": stage}

    def test_release_needs_a_gate_on_this_commit(self):
        manual = self._yaml_text("manual.yml")
        self.assertRegex(manual, r"(?ms)^on:.*?workflow_dispatch:.*?^      job:\s*$.*?^      batch:\s*$.*?^permissions:")
        for option in ("both", "provider-live", "rails-g1", "compat-gen", "perf-full", "evals-scenarios"):
            self.assertIn("- " + option, manual)
        self.assertRegex(manual, r"(?m)^  batch:\s*$")
        self.assertRegex(manual, r"(?m)^  batch-systems:\s*$")
        self.assertIn("inputs.batch != ''", manual)
        self.assertIn("target/gate/$BATCH", manual)
        self.assertIn("actions/upload-artifact", manual)
        self.assertIn("gate-${{ inputs.batch }}", manual)

        release = self._yaml_text("release.yml")
        self.assertIn("issues: read", release)
        self.assertIn("statuses: read", release)
        self.assertIn("python3 -I tools/gate.py release-check", release)

        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, runs=[{"workflow": "ci.yml", "branch": "main",
                                                   "event": "push", "head_sha": "b" * 40,
                                                   "conclusion": "failure"}])
            rc, out = self._run_release(info, "v0.2.0", info["tag"])
            self.assertNotEqual(rc, 0)
            self.assertIn("这个提交没有在 main 上通过 CI", out)

        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, change_after_gate=True)
            rc, out = self._run_release(info, "v0.2.0", info["tag"])
            self.assertNotEqual(rc, 0)
            self.assertIn("changed after the gate: crates/agent-runner/src/run.rs", out)
            self.assertNotIn("changed after the gate: docs/notes.md", out)
            self.assertNotIn("changed after the gate: evals/evidence/old.json", out)
            self.assertNotIn("changed after the gate: README.md", out)

            def digest(ref):
                proc = subprocess.run([sys.executable, "-I", "tools/gate.py", "digest", ref],
                                      cwd=info["root"], env=info["env"], capture_output=True, text=True)
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                return {line.split("  ", 1)[1]: line.split("  ", 1)[0]
                        for line in proc.stdout.splitlines() if "  " in line}

            before = digest(info["cand"])
            after = digest(info["tag"])
            self.assertIn("crates/agent-runner/src/run.rs", before)
            self.assertNotEqual(before["crates/agent-runner/src/run.rs"],
                                after["crates/agent-runner/src/run.rs"])
            self.assertEqual(before.get("Cargo.toml"), after.get("Cargo.toml"))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, gate=False)
            rc, out = self._run_release(info, "v0.2.0", info["tag"])
            self.assertNotEqual(rc, 0)
            self.assertIn("no docs/gates/1.md", out)

        for case in (None, "fix-first"):
            with self.subTest(review_case=case), tempfile.TemporaryDirectory() as tmp:
                info = self._setup_release(tmp, reviews="valid" if case is None else case)
                if case is None:
                    (info["root"] / "docs/gates/1-review-1.md").unlink()
                rc, out = self._run_release(info, "v0.2.0", info["tag"])
                self.assertNotEqual(rc, 0)
                self.assertIn("no acceptance for this commit", out)

        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, reviews="weaker")
            rc, out = self._run_release(info, "v0.2.0", info["tag"])
            self.assertEqual(rc, 0, out)

        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, version="0.2.1", tag_on="main")
            rc, out = self._run_release(info, "v0.2.1", info["tag"])
            self.assertNotEqual(rc, 0)
            self.assertIn("0.2.1 must come from release/0.2: main already has half of the next version", out)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, version="0.2.1", tag_on="release/0.2")
            rc, out = self._run_release(info, "v0.2.1", info["tag"])
            self.assertEqual(rc, 0, out)

        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, version="0.4.0", stage="3")
            rc, out = self._run_release(info, "v0.4.0", info["tag"])
            self.assertNotEqual(rc, 0)
            self.assertIn("no two real days on this build yet", out)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, version="0.4.0", stage="3")
            st = json.loads((info["fake"] / "statuses.json").read_text(encoding="utf-8"))
            st[info["cand"]] = [{"context": "gate/real-clock", "state": "success",
                                 "creator": {"login": "gate-session[bot]", "type": "Bot", "id": 9001}}]
            self._write_json(info["fake"] / "statuses.json", st)
            rc, out = self._run_release(info, "v0.4.0", info["tag"])
            self.assertEqual(rc, 0, out)

        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, version="0.4.1", stage="3", tag_on="release/0.4")
            rc, out = self._run_release(info, "v0.4.1", info["tag"])
            self.assertNotEqual(rc, 0)
            self.assertIn("no two real days on this build yet", out)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, version="0.4.1", stage="3", tag_on="release/0.4")
            st = json.loads((info["fake"] / "statuses.json").read_text(encoding="utf-8"))
            st[info["tag"]] = [{"context": "gate/real-clock", "state": "success",
                                "creator": {"login": "gate-session[bot]", "type": "Bot", "id": 9001}}]
            self._write_json(info["fake"] / "statuses.json", st)
            rc, out = self._run_release(info, "v0.4.1", info["tag"])
            self.assertEqual(rc, 0, out)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, version="0.4.1", stage="3", tag_on="release/0.4",
                                       releases=[{"tag_name": "v0.4.0"}])
            rc, out = self._run_release(info, "v0.4.1", info["tag"])
            self.assertEqual(rc, 0, out)

    def test_one_system_missing_is_named(self):
        def remove_macos(info):
            (info["stage_dir"] / "macos.json").unlink()

        def skip_linux(info):
            p = info["stage_dir"] / "linux.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["scenes"]["AT10"] = "skipped"
            self._write_json(p, doc)

        def wrong_windows(info):
            p = info["stage_dir"] / "windows.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["commit"] = self.OTHER
            self._write_json(p, doc)

        def empty_windows(info):
            p = info["stage_dir"] / "windows.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["scenes"] = {}
            self._write_json(p, doc)

        for label, mutate, needle in [
            ("missing", remove_macos, "macos: no result"),
            ("skipped", skip_linux, "AT10: skipped on linux"),
            ("wrong-commit", wrong_windows, "windows: result is for another commit"),
            ("empty", empty_windows, "windows: 0 scenes"),
        ]:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as tmp:
                info = self._build_stage(tmp, "1")
                mutate(info)
                proc = self._run_stage(info, "1")
                self.assertEqual(proc.returncode, 1, self._out(proc))
                self.assertIn(needle, self._out(proc))
                self.assertIn("step 1: " + needle, self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            self._write_json(info["fake"] / "nightly.json", {
                "workflow_runs": [{"head_sha": self.SHA, "conclusion": "failure"}],
            })
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("nightly is red since " + self.SHA[:7], self._out(proc))


        nightly = (TOOLS.parent / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        release = (TOOLS.parent / ".github/workflows/release.yml").read_text(encoding="utf-8")
        g = runpy.run_path(str(TOOLS / "gate.py"))
        self.assertEqual(g["provenance_errors"](nightly, release), [])
        self.assertEqual(g["secrets_reachable"](nightly, "refs/heads/task/P1-X56", True), [])
        self.assertEqual(g["secrets_reachable"](nightly, "refs/heads/main", False), [])
        self.assertTrue(g["secrets_reachable"](nightly, "refs/heads/main", True))
        bad = nightly.replace("if: github.ref == 'refs/heads/main'", "if: true")
        self.assertNotEqual(bad, nightly)
        self.assertTrue(g["provenance_errors"](bad, release))
        self.assertTrue(g["secrets_reachable"](bad, "refs/heads/task/P1-X56", True))
        always = nightly.replace("if: ${{ vars.NIGHTLY_LIVE == 'true' }}", "if: true")
        self.assertNotEqual(always, nightly)
        self.assertTrue(g["provenance_errors"](always, release))
        secret_marker = "${{ " + "sec" + "rets." + "DEEPSEEK_API_KEY }}"
        moved = nightly + ("\n  leaky:\n    if: ${{ vars.NIGHTLY_LIVE == 'true' }}\n"
                           "    env:\n      DEEPSEEK_API_KEY: " + secret_marker + "\n"
                           "    runs-on: ubuntu-24.04\n    steps:\n      - run: true\n")
        self.assertTrue(g["provenance_errors"](moved, release))
        self.assertTrue(g["secrets_reachable"](moved, "refs/heads/task/P1-X56", True))

    def _mutate_perf(self, info, remove_ux=None, remove_obs=None):
        p = info["stage_dir"] / "perf.json"
        doc = json.loads(p.read_text(encoding="utf-8"))
        if remove_ux:
            doc["ux"].pop(remove_ux, None)
        if remove_obs:
            doc["observations"].pop(remove_obs, None)
        self._write_json(p, doc)

    def test_nine_steps_or_no_tag(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            before = (info["root"] / "Cargo.toml").read_text(encoding="utf-8")
            (info["stage_dir"] / "coverage.json").unlink()
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("step 5: coverage: no result", self._out(proc))
            self.assertEqual((info["root"] / "Cargo.toml").read_text(encoding="utf-8"), before)
            self.assertFalse((info["root"] / "docs/gates/1.md").exists())

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            before = (info["root"] / "Cargo.toml").read_text(encoding="utf-8")
            p = info["stage_dir"] / "perf.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc.update(slowdown_percent=24, reason="", result="performance is 24% slower")
            self._write_json(p, doc)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("step 7:", self._out(proc))
            self.assertIn("performance is 24% slower", self._out(proc))
            self.assertEqual((info["root"] / "Cargo.toml").read_text(encoding="utf-8"), before)

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            before = (info["root"] / "Cargo.toml").read_text(encoding="utf-8")
            review = info["root"] / "docs/gates/1-review-1.md"
            review.write_text(review.read_text(encoding="utf-8").split("## 校验“管得太死的”")[0]
                              + "## 证据与未运行项\nnone\n", encoding="utf-8")
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("step 8:", self._out(proc))
            self.assertIn("管得太死", self._out(proc))
            self.assertEqual((info["root"] / "Cargo.toml").read_text(encoding="utf-8"), before)

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            before = (info["root"] / "Cargo.toml").read_text(encoding="utf-8")
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 0, self._out(proc))
            report = (info["root"] / "docs/gates/1.md").read_text(encoding="utf-8")
            self.assertIn("real models: not run", report)
            self.assertIn("step 1:", report)
            self.assertIn("linux.json", report)
            self.assertIn("run 101", report)
            self.assertIn("step 9:", report)
            self.assertIn("judge-all.json", report)
            self.assertIn("due: commit=" + self.SHA, report)
            self.assertEqual((info["root"] / "Cargo.toml").read_text(encoding="utf-8"), before)

        review_cases = [
            ("none", lambda info: (info["root"] / "docs/gates/1-review-1.md").unlink(),
             "no acceptance for batch 1"),
            ("fix-first", lambda info: (info["root"] / "docs/gates/1-review-1.md").write_text(
                (info["root"] / "docs/gates/1-review-1.md").read_text(encoding="utf-8").replace(
                    "Result: pass", "Result: fix-first"), encoding="utf-8"),
             "acceptance says fix-first"),
            ("other-commit", lambda info: (info["root"] / "docs/gates/1-review-1.md").write_text(
                (info["root"] / "docs/gates/1-review-1.md").read_text(encoding="utf-8").replace(
                    "Commit: " + self.SHA, "Commit: " + self.OTHER), encoding="utf-8"),
             "acceptance is for another commit"),
            ("token", lambda info: (info["root"] / "docs/gates/1-review-1.md").write_text(
                (info["root"] / "docs/gates/1-review-1.md").read_text(encoding="utf-8").replace(
                    "Token: tok-1", "Token: wrong-token"), encoding="utf-8"),
             "token does not match the issue"),
        ]
        for label, mutate, needle in review_cases:
            with self.subTest(review=label), tempfile.TemporaryDirectory() as tmp:
                info = self._build_stage(tmp, "1")
                mutate(info)
                proc = self._run_stage(info, "1")
                self.assertEqual(proc.returncode, 1, self._out(proc))
                self.assertIn(needle, self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            second = info["root"] / "docs/gates/1-review-2.md"
            second.write_text((info["root"] / "docs/gates/1-review-1.md").read_text(
                encoding="utf-8").replace("Result: pass", "Result: fix-first"), encoding="utf-8")
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("two verdicts for one commit: the worst counts", self._out(proc))

        for label, mutate, needle in [
            ("ux", lambda info: self._mutate_perf(info, remove_ux="UX07"), "UX07"),
            ("obs", lambda info: self._mutate_perf(info, remove_obs="UX07"), "observations"),
        ]:
            with self.subTest(step7=label), tempfile.TemporaryDirectory() as tmp:
                info = self._build_stage(tmp, "1")
                mutate(info)
                proc = self._run_stage(info, "1")
                self.assertEqual(proc.returncode, 1, self._out(proc))
                self.assertIn("step 7:", self._out(proc))
                self.assertIn(needle, self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            (info["stage_dir"] / "judge-all.json").unlink()
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("step 9: judge-all: no result", self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            p = info["stage_dir"] / "judge-all.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["suites"] = {"finish-1": {"runs": ["pass", "pass", "pass"]}}
            self._write_json(p, doc)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("step 9:", self._out(proc))
            self.assertIn("regression", self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            p = info["stage_dir"] / "judge-all.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            for qid in ("q00", "q01", "q02", "q03"):
                doc["suites"]["regression"]["questions"][qid] = ["fail", "pass", "pass"]
            self._write_json(p, doc)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("regression", self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            p = info["stage_dir"] / "judge-all.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["suites"]["regression"]["questions"].pop("q31")
            self._write_json(p, doc)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("step 9:", self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            p = info["stage_dir"] / "judge-all.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["suites"]["regression"]["questions"]["q00"] = ["not run", "pass", "pass"]
            self._write_json(p, doc)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("step 9:", self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            p = info["stage_dir"] / "finish-1.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["commit"] = self.OTHER
            self._write_json(p, doc)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("finish-1: result is for another commit", self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            p = info["stage_dir"] / "judge-all.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["suites"]["regression"]["questions"]["q00"] = ["not run", "not run", "not run"]
            doc["not_run"] = [{"question": "q00", "authorized": False, "disclosed": True}]
            self._write_json(p, doc)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("q00: failure rewritten as not run", self._out(proc))
            (info["root"] / "README.md").write_text(
                "Not checked with real models: q00\n", encoding="utf-8")
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 0, self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            p = info["stage_dir"] / "jobs.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["jobs"] = [r for r in doc["jobs"] if r.get("id") != "J01"]
            self._write_json(p, doc)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("J01", self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "2B")
            p = info["stage_dir"] / "jobs.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            ca1 = next(r for r in doc["jobs"] if r.get("id") == "CA01")
            doc["jobs"] = [r for r in doc["jobs"] if r.get("id") != "CA07"]
            doc["jobs"].append(dict(ca1))
            self._write_json(p, doc)
            proc = self._run_stage(info, "2B")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("CA07", self._out(proc))
            self.assertIn("CA01", self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "3")
            p = info["stage_dir"] / "jobs.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            for r in doc["jobs"]:
                if r.get("id") == "J14":
                    r["groups"] = ["main"]
                    r.pop("full_load", None)
            self._write_json(p, doc)
            proc = self._run_stage(info, "3")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("J14", self._out(proc))
            self.assertIn("UX04", self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "2A")
            p = info["stage_dir"] / "jobs.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["jobs"] = [r for r in doc["jobs"]
                           if not (r.get("selector") == "test_pg06_near"
                                   and r.get("system") == "windows" and r.get("group") == "en")]
            self._write_json(p, doc)
            proc = self._run_stage(info, "2A")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("test_pg06_near", self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            p = info["stage_dir"] / "jobs.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["jobs"][0]["package"] = "other-package"
            self._write_json(p, doc)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("package", self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "A")
            proc = self._run_stage(info, "A")
            self.assertEqual(proc.returncode, 0, self._out(proc))
            report = (info["root"] / "docs/gates/A.md").read_text(encoding="utf-8")
            self.assertIn("pending: commit=" + self.SHA, report)
            self.assertIn("package=" + info["pn"], report)
            self.assertIn("criteria=" + info["crit"], report)
            self.assertIn("step=9 id=J16 status=not run", report)

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "A")
            p = info["stage_dir"] / "jobs.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            for r in doc["jobs"]:
                if r.get("id") == "J16":
                    r.update(status="pass", authorized=False, disclosed=False)
            self._write_json(p, doc)
            proc = self._run_stage(info, "A")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("J16", self._out(proc))
            self.assertIn("authorization", self._out(proc))

        corruptions = [
            ("commit", lambda d: d["jobs"][0].update(commit=self.OTHER)),
            ("package", lambda d: d["jobs"][0].update(package="")),
            ("criteria", lambda d: d["jobs"][0].update(criteria="other-criteria")),
            ("step", lambda d: d["jobs"][0].update(step="")),
        ]
        for label, mutate in corruptions:
            with self.subTest(jt03=label), tempfile.TemporaryDirectory() as tmp:
                info = self._build_stage(tmp, "1")
                p = info["stage_dir"] / "jobs.json"
                doc = json.loads(p.read_text(encoding="utf-8"))
                mutate(doc)
                self._write_json(p, doc)
                proc = self._run_stage(info, "1")
                self.assertEqual(proc.returncode, 1, self._out(proc))
                self.assertIn("step 9:", self._out(proc))

    def test_a_result_edited_by_hand_is_named(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "2A")
            self.assertTrue((info["stage_dir"] / "daily.json").is_file())
            self.assertEqual(json.loads((info["stage_dir"] / "daily.json").read_text(
                encoding="utf-8")).get("artifact"), 11)
            proc = self._run_stage(info, "2A")
            self.assertEqual(proc.returncode, 0, self._out(proc))
            self.assertTrue((info["root"] / "docs/gates/2A.md").is_file())

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "2A")
            p = info["stage_dir"] / "daily.json"
            p.write_text(p.read_text(encoding="utf-8").replace('"pass"', '"pass "', 1), encoding="utf-8")
            proc = self._run_stage(info, "2A")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("daily.json does not match artifact 11", self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "2A")
            self._refresh_artifact(info, "daily.json", "11", commit=self.OTHER)
            proc = self._run_stage(info, "2A")
            self.assertEqual(proc.returncode, 1)
            self.assertIn("artifact 11 ran on another commit", self._out(proc))
    def test_every_step_bad_samples_are_red(self):
        def drop(path, key):
            doc = json.loads(path.read_text(encoding="utf-8"))
            doc.pop(key, None)
            return doc

        cases = [
            ("step1-other-commit", "1", lambda i: self._write_json(
                i["stage_dir"] / "windows.json",
                {**json.loads((i["stage_dir"] / "windows.json").read_text(encoding="utf-8")), "commit": self.OTHER}),
             "windows: result is for another commit"),
            ("step1-empty", "1", lambda i: (i["stage_dir"] / "linux.json").write_text("", encoding="utf-8"),
             "linux: no result"),
            ("step1-no-scenes", "1", lambda i: self._write_json(
                i["stage_dir"] / "linux.json", {**drop(i["stage_dir"] / "linux.json", "scenes"), "commit": i["sha"]}),
             "linux: 0 scenes"),
            ("step2-empty", "1", lambda i: (i["stage_dir"] / "drill.json").write_text("", encoding="utf-8"),
             "drill: no result"),
            ("step2-other-commit", "1", lambda i: self._write_json(
                i["stage_dir"] / "drill.json",
                {**json.loads((i["stage_dir"] / "drill.json").read_text(encoding="utf-8")), "commit": self.OTHER}),
             "drill: result is for another commit"),
            ("step2-crates-changed", "1", lambda i: self._write_json(
                i["stage_dir"] / "drill.json",
                {**json.loads((i["stage_dir"] / "drill.json").read_text(encoding="utf-8")), "crates_changed": 1}),
             "drill: crates changed"),
            ("step3-no-gates", "1", lambda i: self._write_json(
                i["stage_dir"] / "usability.json", {**drop(i["stage_dir"] / "usability.json", "gates"), "commit": i["sha"]}),
             "usability: missing gates"),
            ("step3-asks-fail", "1", lambda i: self._write_json(
                i["stage_dir"] / "usability.json",
                {**json.loads((i["stage_dir"] / "usability.json").read_text(encoding="utf-8")),
                 "gates": {"usability": "pass", "asks": "fail"}}),
             "asks: fail"),
            ("step3-asks-not-due-at-2a", "2A", lambda i: self._write_json(
                i["stage_dir"] / "usability.json",
                {**json.loads((i["stage_dir"] / "usability.json").read_text(encoding="utf-8")),
                 "gates": {"usability": "pass", "asks": "not due"}}),
             "asks: not due but batch 2A is due"),
            ("step3-daily-missing-at-2a", "2A", lambda i: (i["stage_dir"] / "daily.json").unlink(),
             "daily: no result"),
            ("step4-counts-nonzero", "1", lambda i: self._write_json(
                i["stage_dir"] / "audit.json",
                {**json.loads((i["stage_dir"] / "audit.json").read_text(encoding="utf-8")), "counts": {"ledger": 1}}),
             "ledger: 1"),
            ("step4-counts-missing", "1", lambda i: self._write_json(
                i["stage_dir"] / "audit.json", {**drop(i["stage_dir"] / "audit.json", "counts"), "commit": i["sha"]}),
             "audit: missing counts"),
            ("step4-empty", "1", lambda i: (i["stage_dir"] / "audit.json").write_text("   \n", encoding="utf-8"),
             "audit: no result"),
            ("step5-zero-files", "1", lambda i: self._write_json(
                i["stage_dir"] / "coverage.json",
                {**json.loads((i["stage_dir"] / "coverage.json").read_text(encoding="utf-8")), "files": 0}),
             "coverage: 0 files"),
            ("step5-missing-files", "1", lambda i: self._write_json(
                i["stage_dir"] / "coverage.json",
                {**drop(i["stage_dir"] / "coverage.json", "files"), "commit": i["sha"]}),
             "coverage: missing files"),
            ("step6-survivor-no-conclusion", "1", lambda i: self._write_json(
                i["stage_dir"] / "mutants.json",
                {**json.loads((i["stage_dir"] / "mutants.json").read_text(encoding="utf-8")),
                 "survivors": [{"id": "m1", "file": "a.rs", "conclusion": ""}]}),
             "m1: no conclusion"),
            ("step6-other-commit", "1", lambda i: self._write_json(
                i["stage_dir"] / "mutants.json",
                {**json.loads((i["stage_dir"] / "mutants.json").read_text(encoding="utf-8")), "commit": self.OTHER}),
             "mutants: result is for another commit"),
            ("step7-ux-missing", "1", lambda i: self._mutate_perf(i, remove_ux="UX07"), "UX07: no result"),
            ("step7-observations-missing", "1", lambda i: self._mutate_perf(i, remove_obs="UX07"),
             "observations: no comparison for UX07"),
            ("step7-empty", "1", lambda i: (i["stage_dir"] / "perf.json").write_text("", encoding="utf-8"),
             "perf: no result"),
            ("step7-baseline-missing-2a", "2A", lambda i: self._write_json(
                i["stage_dir"] / "perf.json",
                {**json.loads((i["stage_dir"] / "perf.json").read_text(encoding="utf-8")),
                 "slowdown_percent": None, "baseline_missing": True, "baseline": "not comparable"}),
             "perf: baseline missing for batch 2A"),
            ("step9-finish-empty", "1", lambda i: (i["stage_dir"] / "finish-1.json").write_text("", encoding="utf-8"),
             "finish-1: no result"),
            ("step9-finish-runs", "1", lambda i: self._write_json(
                i["stage_dir"] / "finish-1.json",
                {**json.loads((i["stage_dir"] / "finish-1.json").read_text(encoding="utf-8")), "runs": ["pass", "pass"]}),
             "finish-1: runs did not all pass"),
            ("step9-judge-empty", "1", lambda i: (i["stage_dir"] / "judge-all.json").write_text("", encoding="utf-8"),
             "judge-all: no result"),
            ("step9-judge-no-package", "1", lambda i: self._write_json(
                i["stage_dir"] / "judge-all.json",
                {**drop(i["stage_dir"] / "judge-all.json", "package"), "commit": i["sha"]}),
             "judge-all: missing package"),
            ("step9-jobs-step-wrong", "1", lambda i: self._write_json(
                i["stage_dir"] / "jobs.json",
                {**json.loads((i["stage_dir"] / "jobs.json").read_text(encoding="utf-8")),
                 "jobs": [{**json.loads((i["stage_dir"] / "jobs.json").read_text(encoding="utf-8"))["jobs"][0],
                           "step": "3"}] + json.loads((i["stage_dir"] / "jobs.json").read_text(encoding="utf-8"))["jobs"][1:]}),
             "step mismatch"),
            ("step9-jobs-missing", "1", lambda i: (i["stage_dir"] / "jobs.json").unlink(), "jobs: no result"),
            ("step9-j14-full-load", "3", lambda i: self._write_json(
                i["stage_dir"] / "jobs.json",
                {"commit": i["sha"], "package": i["pn"], "criteria": i["crit"],
                 "jobs": [{**row, **({"full_load": False} if row.get("id") == "J14" else {})}
                          for row in json.loads((i["stage_dir"] / "jobs.json").read_text(encoding="utf-8"))["jobs"]]}),
             "J14: missing UX04 full load"),
            ("artifact-no-id", "1", lambda i: (i["stage_dir"] / "artifacts.json").unlink(), "no artifact id"),
            ("artifact-wrong-name", "1", lambda i: self._write_artifacts(i, name="gate-other"),
             "wrong artifact"),
            ("artifact-other-commit", "1", lambda i: self._write_artifacts(i, commit=self.OTHER),
             "ran on another commit"),
            ("artifact-old-run", "1", lambda i: self._write_artifacts(i, run_id="99999"),
             "from another run"),
            ("artifact-tampered", "1", lambda i: (i["stage_dir"] / "linux.json").write_text(
                (i["stage_dir"] / "linux.json").read_text(encoding="utf-8").replace('"pass"', '"pass "', 1),
                encoding="utf-8"), "linux.json does not match artifact"),
        ]
        for label, stage, mutate, needle in cases:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                info = self._build_stage(tmp, stage)
                mutate(info)
                proc = self._run_stage(info, stage)
                self.assertEqual(proc.returncode, 1, label + ": " + self._out(proc))
                self.assertIn(needle, self._out(proc), label + ": " + self._out(proc))

    def _write_artifacts(self, info, name=None, commit=None, run_id=None):
        fake = info["fake"] / "artifacts.json"
        arts = json.loads(fake.read_text(encoding="utf-8"))
        for entry in arts.values():
            if name is not None:
                entry["name"] = name
            if commit is not None:
                entry.setdefault("workflow_run", {})["head_sha"] = commit
            if run_id is not None:
                entry.setdefault("workflow_run", {})["id"] = int(run_id)
        self._write_json(fake, arts)

    def test_batch_dispatch_does_not_start_paid_jobs(self):
        manual = self._yaml_text("manual.yml")
        blocks = {}
        lines = manual.splitlines()
        starts = [(i, l[2:-1]) for i, l in enumerate(lines)
                  if re.match(r"^  [a-z0-9-]+:\s*$", l)]
        for pos, (start, name) in enumerate(starts):
            end = starts[pos + 1][0] if pos + 1 < len(starts) else len(lines)
            blocks[name] = "\n".join(lines[start:end])
        self.assertIn("batch", blocks)
        for job, needle in [
            ("provider-live", "inputs.job == 'provider-live'"),
            ("rails-g1", "inputs.job == 'rails-g1'"),
            ("evals-scenarios", "inputs.job == 'evals-scenarios'"),
            ("perf-full", "inputs.job == 'perf-full'"),
            ("compat-gen", "inputs.job == 'compat-gen'"),
            ("trial", "inputs.job == 'trial'"),
        ]:
            body = blocks[job]
            self.assertIn(needle, body, job)
            self.assertRegex(body, r"inputs\.batch == '' \|\| inputs\.batch == 'none'", job)
            self.assertIn("default: both", manual)
        self.assertNotIn("inputs.job == 'provider-live'", blocks["batch"])
        self.assertRegex(blocks["batch"], r"inputs\.batch != '' && inputs\.batch != 'none'")
        self.assertIn("inputs.job == 'none'", blocks["batch"])
        self.assertIn("- batch", manual)
        self.assertIn("--in-diff", manual)
        self.assertNotIn("P15-B29", manual)
        self.assertIn("evals/asks.py", manual)
        self.assertIn("--due-from 2A", manual)
        self.assertIn("evals/audit.py", manual)
        self.assertIn("inject.py", manual)
        self.assertIn("evals/real/run.py", manual)
        self.assertIn("evals/batch.py", manual)
        self.assertNotIn("pkg-{sha[:8]}", manual)
        self.assertNotIn("criteria-v1", manual)
        self.assertNotIn('"violations": 0', manual)
        gate = (TOOLS / "gate.py").read_text(encoding="utf-8")
        for needle in ("tests/consumer/Cargo.toml", "--test", "not due before batch",
                       '"perf" / "lines.toml"', "没有基线"):
            self.assertIn(needle, gate, needle)
        g = runpy.run_path(str(TOOLS / "gate.py"))
        rows = {r["id"] + "/" + r["part"]: r for r in g["job_manifest"](str(TOOLS.parent))}
        self.assertEqual(rows["J13/all"]["systems"], ["linux", "macos", "windows"])
        for part, systems in (("OS05", ["linux", "macos"]), ("OS06", ["windows"]), ("UX04", ["linux"])):
            self.assertEqual(rows["J14/" + part]["selector"], "test_j14_" + part.lower())
            self.assertEqual(rows["J14/" + part]["systems"], systems)
        self.assertEqual(rows["J16/all"]["file"], "evals/test_four_ways.py")
        release = self._yaml_text("release.yml")
        self.assertIn("ref: main", release)
        self.assertIn("persist-credentials: false", release)
        self.assertIn("fetch-depth: 0", release)
        self.assertNotIn('gh run list --workflow ci.yml --branch "$branch" --commit', release)

    def test_stage_b_choices_and_release_issue_step_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "B")
            proc = self._run_stage(info, "B")
            self.assertEqual(proc.returncode, 0, self._out(proc))
            self.assertTrue((info["root"] / "docs/gates/B.md").is_file())
            bad = subprocess.run([sys.executable, "-I", "tools/gate.py", "--stage", "5"],
                                 cwd=info["root"], env=info["env"], capture_output=True, text=True)
            self.assertNotEqual(bad.returncode, 0)
            sub = subprocess.run([sys.executable, "-I", "tools/gate.py", "stage", "B", "--root", str(info["root"])],
                                 cwd=info["root"], env=info["env"], capture_output=True, text=True)
            self.assertEqual(sub.returncode, 0, sub.stdout + sub.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            env = dict(info["env"], GITHUB_ACTIONS="true")
            proc = subprocess.run([sys.executable, "-I", "tools/gate.py", "--stage", "1"],
                                  cwd=info["root"], env=env, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            self._write_json(info["fake"] / "nightly.json", {"workflow_runs": [
                {"head_sha": self.SHA, "status": "in_progress", "conclusion": None,
                 "created_at": "2026-12-28T02:00:00Z"},
                {"head_sha": self.SHA, "status": "completed", "conclusion": "failure",
                 "created_at": "2026-12-28T01:00:00Z"},
            ]})
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("nightly is red since " + self.SHA[:7], self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            self._write_json(info["fake"] / "nightly.json", {"workflow_runs": [
                {"head_sha": self.OTHER, "branch": "main", "status": "completed",
                 "conclusion": "failure", "created_at": "2026-12-28T02:00:00Z"},
                {"head_sha": self.SHA, "branch": "main", "status": "completed",
                 "conclusion": "success", "created_at": "2026-12-28T01:00:00Z"},
            ]})
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 0, self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp)
            (info["fake"] / "issues_fail").write_text("1", encoding="utf-8")
            rc, out = self._run_release(info, "v0.2.0", info["tag"])
            self.assertNotEqual(rc, 0)
            self.assertIn("acceptance issue lookup failed", out)

        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp)
            gate_doc = info["root"] / "docs/gates/1.md"
            gate_doc.write_text("\n".join(l for l in gate_doc.read_text(encoding="utf-8").splitlines()
                                          if not l.startswith("step 5:")) + "\n", encoding="utf-8")
            rc, out = self._run_release(info, "v0.2.0", info["tag"])
            self.assertNotEqual(rc, 0)
            self.assertIn("step 5: no result", out)

    def test_stage_artifact_queries_fail_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            (info["fake"] / "artifact_fail").write_text("1", encoding="utf-8")
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("query failed", self._out(proc))


    def _build_raw_stage(self, tmp, stage="1", arch_true=False):
        import io
        import zipfile
        root = pathlib.Path(tmp) / "repo"
        fake = pathlib.Path(tmp) / "fake"
        root.mkdir(parents=True, exist_ok=True)
        [self._write(root, "tools/" + _p.name, _p.read_text(encoding="utf-8")) for _p in sorted(TOOLS.glob("gate*.py")) if _p.name != "gate_audit.py"]
        self._write_repo_cards(root)
        src_bootstrap = TOOLS.parent / "docs" / "proposals" / "p15" / "bootstrap.py"
        self._write(root, "docs/proposals/p15/bootstrap.py", src_bootstrap.read_text(encoding="utf-8"))
        self._write(root, "Cargo.toml", '[workspace.package]\nversion = "0.2.0"\n')
        self._write(root, "README.md", "readme\n")
        subprocess.run(["git", "init", "-b", "main"], cwd=root, check=True, capture_output=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                        "add", "."], cwd=root, check=True, capture_output=True)
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com",
                        "commit", "-m", "[P15-X27] drill"], cwd=root, check=True, capture_output=True)
        sha = self.SHA
        d = root / "target" / "gate" / stage
        d.mkdir(parents=True, exist_ok=True)

        def wr(name, text):
            p = d / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
            return p

        def meta(name, step, raw, extra=None, exit_code=0, system=None):
            doc = {"commit": sha, "run": 9001, "step": step,
                   "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                   "exit_code": exit_code, "command": "test", "raw": raw}
            if system:
                doc["system"] = system
            if extra:
                doc.update(extra)
            wr(name, json.dumps(doc, ensure_ascii=False, indent=2) + "\n")

        sys_tests = {
            "linux": ["test_j01", "test_j02", "test_j03", "test_pg01_base"],
            "macos": ["test_j02"],
            "windows": ["test_j02"],
        }
        for sysname, tests in sys_tests.items():
            raw = f"step1-{sysname}.raw.log"
            body = "        Running tests/all (target/debug/deps/all)\n"
            body += "".join(f"        PASS [   0.100s] {t}\n" for t in tests)
            if sysname == "linux":
                body += "PG test_pg01_base clean pass\nPG test_pg01_base cached pass\n"
            wr(raw, body)
            meta(f"step1-{sysname}.meta.json", 1, raw, system=sysname)
        wr("step2.raw.log", "doors pass\n")
        meta("step2.meta.json", 2, "step2.raw.log")
        wr("step3-usability.raw.log", "usability pass\n")
        meta("step3-usability.meta.json", 3, "step3-usability.raw.log")
        wr("step4-audit.raw.log", json.dumps({"ok": True, "rules": {str(i): {"count": 0} for i in range(1, 13)}}) + "\n")
        meta("step4-audit.meta.json", 4, "step4-audit.raw.log")
        wr("step4-inject.raw.log", "faults ok\n")
        meta("step4-inject.meta.json", 4, "step4-inject.raw.log")
        wr("step5-coverage.raw.json", json.dumps({"data": [{"files": [{"filename": "a.rs"}]}]}) + "\n")
        meta("step5-coverage.meta.json", 5, "step5-coverage.raw.json")
        for i in range(0, 8):
            wr(f"step6-shard-{i}.raw.log", f"mutants shard {i}\n")
            outcome = f"mutants-shard-{i}/mutants.out/outcomes.json"
            wr(outcome, json.dumps({"outcomes": [{"scenario": "Baseline", "summary": "Success"}]}) + "\n")
            meta(f"step6-shard-{i}.meta.json", 6, f"step6-shard-{i}.raw.log",
                 {"outcomes": outcome})
        perf_text = "PERF boot ms=10.0\n" + "".join(f"{k} pass\n" for k in ("UX01", "UX02", "UX03", "UX07"))
        for i in (1, 2, 3):
            wr(f"step7-perf-{i}.raw.log", perf_text)
            meta(f"step7-perf-{i}.meta.json", 7, f"step7-perf-{i}.raw.log")
        wr("step9-finish-1.raw.log", "fake model: 3/3\n")
        meta("step9-finish-1.meta.json", 9, "step9-finish-1.raw.log", {"batch": stage})
        wr("step9-fake.raw.log", "fake model: pass\n")
        meta("step9-fake.meta.json", 9, "step9-fake.raw.log")
        questions = {f"q{i:02d}": ["pass", "pass", "pass"] for i in range(32)}
        judge = judge_v1_sample()
        judge.update({"commit": sha, "stage": "5" if stage in ("A", "B") else stage,
                      "package": "pkg-test", "criteria": "crit-test", "result": "pass",
                      "suites": {"regression": {"questions": questions}}})
        wr("step9-judge-all.raw.log", "judge-all.json\n")
        wr("judge-all.json", json.dumps(judge, ensure_ascii=False) + "\n")
        meta("step9-judge-all.meta.json", 9, "step9-judge-all.raw.log")
        cards_line = " ".join(self._review_cards_for(stage))
        self._write_session_records(root, stage, sha,
                                    self._review_cards_for(stage) + ["P15-Z9"])
        review = (f"Commit: {sha}\nRound: 1\nToken: " + "tok" + "-1" + "\nResult: pass\n"
                  + "".join(f"step {i}: evidence\n" for i in range(1, 10))
                  + f"\n## 总体通读\nSession: s1 Model: Opus 5.6 Cards: {cards_line}\n"
                  + f"\n## 状态机、事务、权限通读\nSession: s2 Model: Fable 5.2 Cards: {cards_line}\n"
                  + f"\n## 校验“管得太死的”\nSession: s3 Model: Opus 5.6 Cards: {cards_line}\n"
                  + "\n## 证据与未运行项\nnone\n")
        self._write(root, f"docs/gates/{stage}-review-1.md", review)
        env = self._env(tmp, fake)
        if arch_true:
            env["GITHUB_ACTIONS"] = "true"
        self._write_json(fake / "issues.json", [{
            "number": 7,
            "body": f"Batch: {stage}\nCommit: {sha}\nRound: 1\nToken: tok-1",
        }])
        self._write_json(fake / "nightly.json", {"workflow_runs": [
            {"head_sha": sha, "branch": "main", "status": "completed", "conclusion": "success",
             "created_at": "2026-12-28T01:00:00Z"}]})
        info = {"tmp": pathlib.Path(tmp), "root": root, "fake": fake, "stage_dir": d,
                "env": env, "sha": sha, "artifact_id": 777}
        self._refresh_raw_artifacts(info)
        return info

    def _refresh_raw_artifacts(self, info):
        import io
        import zipfile
        d = info["stage_dir"]
        aid = info["artifact_id"]
        buf = io.BytesIO()
        mapping = {}
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for p in sorted(d.rglob("*")):
                if p.is_file() and p.name != "artifacts.json":
                    rel = str(p.relative_to(d)).replace("\\", "/")
                    mapping[rel] = aid
                    zf.write(p, rel)
        zname = f"raw-{aid}.zip"
        (info["fake"] / zname).write_bytes(buf.getvalue())
        digest = "sha256:" + hashlib.sha256(buf.getvalue()).hexdigest()
        self._write_json(d / "artifacts.json", mapping)
        artifacts = {str(aid): {
            "id": aid, "name": f"gate-{d.name}", "digest": digest,
            "workflow_run": {"head_sha": info["sha"], "id": 9001},
        }}
        self._write_json(info["fake"] / "artifacts.json", artifacts)
        self._write_json(info["fake"] / "artifact_zips.json", {str(aid): zname})
        self._write_json(info["fake"] / "actions_runs.json", {"9001": {
            "id": 9001, "name": "manual", "display_title": "manual",
            "path": ".github/workflows/manual.yml", "head_sha": info["sha"],
            "event": "workflow_dispatch", "status": "completed", "conclusion": "success",
            "run_number": 1, "run_attempt": 1, "head_branch": "task/P1-X56",
            "repository": {"full_name": "owner/repo", "id": 1},
            "head_repository": {"full_name": "owner/repo", "id": 1},
            "triggering_actor": {"login": "owner", "id": 1},
        }})

    def test_full_batch_on_this_commit_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 0, self._out(proc))
            report = (info["root"] / "docs/gates/1.md").read_text(encoding="utf-8")
            self.assertIn("step 1:", report)
            self.assertIn("step 9:", report)
            self.assertIn("real models: not run", report)

    def test_nine_steps_judge_format_commit_and_record_required(self):
        for label, mutate in (
            ("format", lambda i: self._write_json(i["stage_dir"] / "judge-all.json", {
                **json.loads((i["stage_dir"] / "judge-all.json").read_text(encoding="utf-8")),
                "format": "wrong"})),
            ("commit", lambda i: self._write_json(i["stage_dir"] / "judge-all.json", {
                **json.loads((i["stage_dir"] / "judge-all.json").read_text(encoding="utf-8")),
                "commit": i["root"] and self.OTHER})),
            ("no-record", lambda i: (i["stage_dir"] / "step2.meta.json").unlink()),
        ):
            with self.subTest(bad=label), tempfile.TemporaryDirectory() as tmp:
                info = self._build_raw_stage(tmp, "1")
                mutate(info)
                self._refresh_raw_artifacts(info)
                proc = self._run_stage(info, "1")
                self.assertEqual(proc.returncode, 1, self._out(proc))

    def test_raw_evidence_full_pass_and_every_bad_way_is_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 0, self._out(proc))
            report = (info["root"] / "docs/gates/1.md").read_text(encoding="utf-8")
            self.assertIn("step 1:", report)
            self.assertIn("step 9:", report)
            self.assertIn("real models: not run", report)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1", arch_true=True)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 0, self._out(proc))

        def bad_mutate_linux_empty(i):
            (i["stage_dir"] / "step1-linux.raw.log").write_text("", encoding="utf-8")
        def bad_meta_no_exit(i):
            p = i["stage_dir"] / "step1-macos.meta.json"
            d = json.loads(p.read_text(encoding="utf-8")); d.pop("exit_code", None)
            p.write_text(json.dumps(d), encoding="utf-8")
        def bad_linux_fail(i):
            p = i["stage_dir"] / "step1-linux.raw.log"
            p.write_text(p.read_text(encoding="utf-8").replace("PASS [   0.100s] test_j01", "FAIL [   0.100s] test_j01"), encoding="utf-8")
        def bad_drill_raw(i):
            (i["stage_dir"] / "step2.raw.log").unlink()
        def bad_usability(i):
            p = i["stage_dir"] / "step3-usability.meta.json"
            d = json.loads(p.read_text(encoding="utf-8")); d["exit_code"] = 1
            p.write_text(json.dumps(d), encoding="utf-8")
        def bad_audit_json(i):
            (i["stage_dir"] / "step4-audit.raw.log").write_text("{bad", encoding="utf-8")
        def bad_audit_count(i):
            (i["stage_dir"] / "step4-audit.raw.log").write_text(json.dumps(
                {"ok": False, "rules": {str(j): {"count": 1 if j == 1 else 0} for j in range(1, 13)}}), encoding="utf-8")
        def bad_coverage(i):
            (i["stage_dir"] / "step5-coverage.raw.json").write_text("not json", encoding="utf-8")
        def bad_mutant_shard(i):
            (i["stage_dir"] / "step6-shard-7.meta.json").unlink()
        def bad_mutant_outcome(i):
            p = i["stage_dir"] / "mutants-shard-3/mutants.out/outcomes.json"
            p.write_text(json.dumps({"outcomes": [{"scenario": {"Mutant": {"name": "m"}}, "summary": "Wat"}]}), encoding="utf-8")
        def bad_perf_run(i):
            (i["stage_dir"] / "step7-perf-2.meta.json").unlink()
        def bad_perf_ux(i):
            for n in (1, 2, 3):
                q = i["stage_dir"] / f"step7-perf-{n}.raw.log"
                q.write_text(q.read_text(encoding="utf-8").replace("UX07 pass", "UX07 broken"), encoding="utf-8")
        def bad_finish(i):
            (i["stage_dir"] / "step9-finish-1.raw.log").write_text("nothing useful\n", encoding="utf-8")
        def bad_judge(i):
            (i["stage_dir"] / "judge-all.json").write_text("not json\n", encoding="utf-8")
        cases = [
            ("linux-empty", bad_mutate_linux_empty, "linux: raw output is empty"),
            ("meta-no-exit", bad_meta_no_exit, "macos: meta has no exit code"),
            ("linux-fail", bad_linux_fail, "step 1:"),
            ("drill-raw", bad_drill_raw, "drill: raw output missing"),
            ("usability", bad_usability, "usability: fail"),
            ("usability-raw", lambda i: (i["stage_dir"] / "step3-usability.raw.log").write_text("garbage\n", encoding="utf-8"), "usability: cannot read raw output"),
            ("audit-json", bad_audit_json, "audit: cannot read raw output"),
            ("audit-count", bad_audit_count, "1: 1"),
            ("coverage", bad_coverage, "coverage: cannot read raw output"),
            ("mutant-shard", bad_mutant_shard, "mutants: missing shard 7"),
            ("mutant-outcome", bad_mutant_outcome, "unknown result Wat"),
            ("perf-run", bad_perf_run, "step 7:"),
            ("perf-ux", bad_perf_ux, "UX07"),
            ("finish", bad_finish, "cannot read raw output"),
            ("judge", bad_judge, "judge: no result"),
        ]
        for label, mutate, needle in cases:
            with self.subTest(raw_bad=label), tempfile.TemporaryDirectory() as tmp:
                info = self._build_raw_stage(tmp, "1")
                mutate(info)
                self._refresh_raw_artifacts(info)
                proc = self._run_stage(info, "1")
                self.assertEqual(proc.returncode, 1, label + ": " + self._out(proc))
                self.assertIn(needle, self._out(proc), label + ": " + self._out(proc))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            p = info["stage_dir"] / "step1-windows.meta.json"
            p.write_text(p.read_text(encoding="utf-8").replace('"commit": "' + self.SHA + '"',
                                                              '"commit": "' + self.OTHER + '"'), encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("windows: result is for another commit", self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            p = info["stage_dir"] / "step1-macos.meta.json"
            p.write_text(p.read_text(encoding="utf-8").replace('"exit_code"', '"x_code"'), encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("meta has no exit code", self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            p = info["stage_dir"] / "step1-linux.raw.log"
            p.write_text(p.read_text(encoding="utf-8").replace("PASS [   0.100s] test_j01", "FAIL [   0.100s] test_j01"), encoding="utf-8")
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("does not match artifact 777", self._out(proc))

    def test_issue_and_report_step_bad_samples_are_red(self):
        def issue_mut(body_mut=None, fail=False):
            def mutate(info):
                if fail:
                    (info["fake"] / "issues_fail").write_text("1", encoding="utf-8")
                    return
                issues = json.loads((info["fake"] / "issues.json").read_text(encoding="utf-8"))
                issues[0]["body"] = body_mut(issues[0]["body"])
                self._write_json(info["fake"] / "issues.json", issues)
            return mutate
        cases = [
            ("lookup-fail", issue_mut(fail=True), "acceptance issue lookup failed"),
            ("no-token", issue_mut(lambda b: "\n".join(x for x in b.splitlines() if not x.startswith("Token:"))),
             "acceptance issue has no token"),
            ("no-round", issue_mut(lambda b: "\n".join(x for x in b.splitlines() if not x.startswith("Round:"))),
             "acceptance issue has no round"),
            ("no-issue", lambda info: self._write_json(info["fake"] / "issues.json", []),
             "no acceptance issue for batch 1"),
        ]
        for label, mutate, needle in cases:
            with self.subTest(issue=label), tempfile.TemporaryDirectory() as tmp:
                info = self._build_stage(tmp, "1")
                mutate(info)
                proc = self._run_stage(info, "1")
                self.assertEqual(proc.returncode, 1, self._out(proc))
                self.assertIn(needle, self._out(proc))

        def report_bad(line_mut):
            def mutate(info):
                p = info["root"] / "docs/gates/1-review-1.md"
                text = p.read_text(encoding="utf-8")
                p.write_text(line_mut(text), encoding="utf-8")
            return mutate
        report_cases = [
            ("only-result", report_bad(lambda t: "Commit: " + self.SHA + "\nResult: pass\n"),
             "step 1: no result"),
            ("missing-step", report_bad(lambda t: "\n".join(x for x in t.splitlines() if not x.startswith("step 5:")) + "\n"),
             "step 5: no result"),
            ("dup-step", report_bad(lambda t: t.replace("step 5: evidence", "step 5: evidence\nstep 5: evidence")),
             "duplicate step line"),
            ("extra-step", report_bad(lambda t: t.replace("step 9: evidence", "step 9: evidence\nstep 11: extra")),
             "unexpected step line"),
        ]
        for label, mutate, needle in report_cases:
            with self.subTest(report=label), tempfile.TemporaryDirectory() as tmp:
                info = self._build_stage(tmp, "1")
                mutate(info)
                proc = self._run_stage(info, "1")
                self.assertEqual(proc.returncode, 1, self._out(proc))
                self.assertIn(needle, self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp)
            gate_doc = info["root"] / "docs/gates/1.md"
            gate_doc.write_text("Result: pass\nCommit: " + info["cand"] + "\nCandidate: " + info["cand"] + "\nBatch: 1\n", encoding="utf-8")
            rc, out = self._run_release(info, "v0.2.0", info["tag"])
            self.assertNotEqual(rc, 0)
            self.assertIn("step 1: no result", out)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp)
            gate_doc = info["root"] / "docs/gates/1.md"
            text = gate_doc.read_text(encoding="utf-8")
            gate_doc.write_text(text.replace("step 9: evidence", "step 9: evidence\nstep 9: evidence"), encoding="utf-8")
            rc, out = self._run_release(info, "v0.2.0", info["tag"])
            self.assertNotEqual(rc, 0)
            self.assertIn("duplicate step line", out)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp)
            issues = json.loads((info["fake"] / "issues.json").read_text(encoding="utf-8"))
            issues[0]["body"] = "\n".join(x for x in issues[0]["body"].splitlines() if not x.startswith("Token:"))
            self._write_json(info["fake"] / "issues.json", issues)
            rc, out = self._run_release(info, "v0.2.0", info["tag"])
            self.assertNotEqual(rc, 0)
            self.assertIn("acceptance issue has no token", out)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp)
            issues = json.loads((info["fake"] / "issues.json").read_text(encoding="utf-8"))
            issues[0]["body"] = "\n".join(x for x in issues[0]["body"].splitlines() if not x.startswith("Round:"))
            self._write_json(info["fake"] / "issues.json", issues)
            rc, out = self._run_release(info, "v0.2.0", info["tag"])
            self.assertNotEqual(rc, 0)
            self.assertIn("acceptance issue has no round", out)

    def test_nightly_candidate_and_red_then_green(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            self._write_json(info["fake"] / "nightly.json", {"workflow_runs": [
                {"head_sha": self.OTHER, "branch": "main", "status": "completed",
                 "conclusion": "failure", "created_at": "2026-12-28T01:00:00Z"},
                {"head_sha": self.OTHER, "branch": "main", "status": "completed",
                 "conclusion": "success", "created_at": "2026-12-28T02:00:00Z"},
                {"head_sha": self.SHA, "branch": "main", "status": "completed",
                 "conclusion": "success", "created_at": "2026-12-28T00:00:00Z"},
            ]})
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 0, self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            self._write_json(info["fake"] / "nightly.json", {"workflow_runs": [
                {"head_sha": self.OTHER, "branch": "main", "status": "completed",
                 "conclusion": "success", "created_at": "2026-12-28T02:00:00Z"},
            ]})
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("nightly has not run on " + self.SHA[:7], self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            self._write_json(info["fake"] / "nightly.json", {"workflow_runs": [
                {"head_sha": self.SHA, "branch": "main", "status": "completed",
                 "conclusion": "success", "created_at": "2026-12-28T01:00:00Z"},
                {"head_sha": self.SHA, "branch": "main", "status": "in_progress",
                 "conclusion": None, "created_at": "2026-12-28T02:00:00Z"},
            ]})
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 0, self._out(proc))

    def test_release_patch_push_three_systems_and_fetch_failure(self):
        jobs_ok = {"test ubuntu-24.04": "success", "test macos-15": "success",
                   "test windows-2025": "success"}
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, version="0.2.1", tag_on="release/0.2")
            runs = json.loads((info["fake"] / "runs.json").read_text(encoding="utf-8"))
            for r in runs:
                if r.get("branch") == "release/0.2":
                    r["event"] = "pull_request"
            self._write_json(info["fake"] / "runs.json", runs)
            rc, out = self._run_release(info, "v0.2.1", info["tag"])
            self.assertNotEqual(rc, 0, out)
            self.assertIn("这个提交没有在 main 上通过 CI", out)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, version="0.2.1", tag_on="release/0.2")
            runs = json.loads((info["fake"] / "runs.json").read_text(encoding="utf-8"))
            for r in runs:
                if r.get("branch") == "release/0.2":
                    r["jobs"].pop("test macos-15", None)
            self._write_json(info["fake"] / "runs.json", runs)
            rc, out = self._run_release(info, "v0.2.1", info["tag"])
            self.assertNotEqual(rc, 0, out)
            self.assertIn("这个提交没有在 main 上通过 CI", out)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, version="0.2.1", tag_on="release/0.2")
            runs = json.loads((info["fake"] / "runs.json").read_text(encoding="utf-8"))
            runs = [r for r in runs if r.get("branch") == "main"]
            runs.append({"workflow": "nightly.yml", "branch": "release/0.2", "event": "workflow_dispatch",
                         "head_sha": info["tag"], "conclusion": "success", "databaseId": 701,
                         "jobs": dict(jobs_ok)})
            self._write_json(info["fake"] / "runs.json", runs)
            rc, out = self._run_release(info, "v0.2.1", info["tag"])
            self.assertNotEqual(rc, 0, out)
            self.assertIn("这个提交没有在 main 上通过 CI", out)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp)
            subprocess.run(["git", "remote", "remove", "origin"], cwd=info["root"],
                           check=True, capture_output=True)
            rc, out = self._run_release(info, "v0.2.0", info["tag"])
            self.assertNotEqual(rc, 0, out)
            self.assertIn("cannot fetch commit", out)

    def test_raw_unauthorized_regression_and_j16_do_not_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            p = info["stage_dir"] / "judge-all.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["suites"].pop("regression", None)
            p.write_text(json.dumps(doc, ensure_ascii=False) + "\n", encoding="utf-8")
            (info["root"] / "README.md").write_text(
                "Not checked with real models: regression\n", encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 0, self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            p = info["stage_dir"] / "judge-all.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["suites"].pop("regression", None)
            p.write_text(json.dumps(doc, ensure_ascii=False) + "\n", encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("regression: no result", self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "A")
            (info["stage_dir"] / "step9-j16.raw.log").write_text("all four ways pass\n", encoding="utf-8")
            (info["stage_dir"] / "step9-j16.meta.json").write_text(json.dumps({
                "commit": info["sha"], "run": 9001, "step": 9,
                "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                "exit_code": 0, "command": "python3 -I evals/test_four_ways.py",
                "raw": "step9-j16.raw.log"}, ensure_ascii=False), encoding="utf-8")
            g = runpy.run_path(str(TOOLS / "gate.py"))
            docs, _errs, _nd, _ts = g["_raw_stage_evidence"](info["root"], info["stage_dir"], "A", info["sha"])
            jobs = docs["jobs.json"][0]["jobs"]
            j16 = next(r for r in jobs if r.get("id") == "J16")
            self.assertNotEqual(j16.get("status"), "pass")
            self.assertFalse(j16.get("authorized"))
            (info["stage_dir"] / "step9-j16.meta.json").write_text(json.dumps({
                "commit": info["sha"], "run": 9001, "step": 9,
                "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                "exit_code": 0, "command": "python3 -I evals/test_four_ways.py",
                "raw": "step9-j16.raw.log", "authorized": True}, ensure_ascii=False), encoding="utf-8")
            docs, _errs, _nd, _ts = g["_raw_stage_evidence"](info["root"], info["stage_dir"], "A", info["sha"])
            j16 = next(r for r in docs["jobs.json"][0]["jobs"] if r.get("id") == "J16")
            self.assertEqual(j16.get("status"), "pass")
            self.assertTrue(j16.get("authorized"))

    def test_raw_missing_artifact_id_and_release_fetch_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            mapping_path = info["stage_dir"] / "artifacts.json"
            mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
            mapping.pop("step2.raw.log")
            mapping_path.write_text(json.dumps(mapping, ensure_ascii=False), encoding="utf-8")
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("step2.raw.log: no artifact id", self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp)
            gate_doc = info["root"] / "docs/gates/1.md"
            text = gate_doc.read_text(encoding="utf-8")
            gate_doc.write_text(text.replace(info["cand"], "c" * 40), encoding="utf-8")
            rc, out = self._run_release(info, "v0.2.0", info["tag"])
            self.assertNotEqual(rc, 0, out)
            self.assertIn("cannot fetch candidate " + "c" * 40, out)

    def test_manual_batch_capture_contract(self):
        manual = self._yaml_text("manual.yml")
        lines = manual.splitlines()
        starts = [(i, l[2:-1]) for i, l in enumerate(lines)
                  if re.match(r"^  [a-z0-9-]+:\s*$", l)]
        blocks = {}
        for pos, (start, name) in enumerate(starts):
            end = starts[pos + 1][0] if pos + 1 < len(starts) else len(lines)
            blocks[name] = "\n".join(lines[start:end])
        batch = blocks["batch"]
        cheap = blocks["batch-cheap"]
        systems = blocks["batch-systems"]
        self.assertIn("batch-input", blocks)
        self.assertIn("batch-mutants", blocks)
        self.assertLessEqual(len(lines), 599)
        self.assertIn("job=batch needs inputs.batch", blocks["batch-input"])
        for label in ("batch-input", "batch-systems", "batch-cheap", "batch-mutants", "batch"):
            self.assertNotIn("python3 - <<", blocks[label], label)
            self.assertNotIn("<<'PY'", blocks[label], label)
        for word in ("pass", "authorized", "counts"):
            self.assertNotRegex(manual, r"(?i)\b" + word + r"\b", word)

        def named_steps(block):
            out = []
            cur = None
            for line in block.splitlines():
                m = re.match(r"^      - name:\s*(.+?)\s*$", line)
                if m:
                    cur = (m.group(1), [])
                    out.append(cur)
                elif cur is not None:
                    cur[1].append(line)
            return out

        for label, block in (("batch", batch), ("batch-cheap", cheap), ("batch-systems", systems), ("batch-mutants", blocks["batch-mutants"])):
            for name, body in named_steps(block):
                self.assertTrue(any(l.strip().startswith("if: always()") for l in body),
                                f"{label}/{name}: if always")
                runs = [l for l in body if re.match(r"^\s+run:\s*", l)]
                if runs:
                    self.assertEqual(len(runs), 1, f"{label}/{name}: one command")
                    self.assertFalse(runs[0].rstrip().endswith("|"), f"{label}/{name}: one line")
                    self.assertNotIn("python3 - <<", runs[0])
        for known in ("free disk space", "toolchain"):
            self.assertIn(known, systems)
            self.assertIn(known, batch)
            self.assertIn(known, cheap)
        for job in ("batch-systems", "batch", "batch-cheap"):
            body = blocks[job]
            m = re.search(r"^    timeout-minutes:\s*(\d+)\s*$", body, re.M)
            self.assertIsNotNone(m, job)
            self.assertLessEqual(int(m.group(1)), 360, job)
        for job in ("batch", "batch-cheap", "batch-systems", "batch-mutants"):
            self.assertRegex(blocks[job], r"if: \$\{\{ !cancelled\(\) && .*inputs\.batch")
        self.assertGreaterEqual(batch.count("if-no-files-found: warn"), 2)
        self.assertIn("--no-capture", systems)
        self.assertIn("--status-level all", systems)
        mutants = blocks["batch-mutants"]
        m = re.search(r"^    timeout-minutes:\s*(\d+)\s*$", mutants, re.M)
        self.assertIsNotNone(m)
        self.assertEqual(int(m.group(1)), 150)
        self.assertNotIn("step 6", batch)
        self.assertIn("step 6", mutants)
        self.assertIn("$((i-1))", mutants)
        self.assertIn('--shard "$n/8"', mutants)
        raw_manual = (TOOLS.parent / ".github/workflows/manual.yml").read_text(encoding="utf-8")
        for stale in ("git describe --tags", "timeout 120m",
                      "docs/perf/lines.toml", "没有基线", "bootstrap.py"):
            self.assertNotIn(stale, raw_manual, stale)
        for needle in ("test_j14_os05", "test_j14_os06", "test_j14_ux04"):
            self.assertIn(needle, raw_manual, needle)
            self.assertIn(needle, manual, needle)
        self.assertIn("--timeout 110m", mutants)
        self.assertIn("--timeout 60", mutants)
        self.assertNotIn("--timeout 120m", mutants)
        self.assertEqual(len(re.findall(r"^          - \{ i: \d+ \}$", mutants, re.M)), 8)
        self.assertIn("upload-artifact", mutants)
        self.assertIn("gate-${{ inputs.batch }}-mutants-${{ matrix.i }}", mutants)
        self.assertIn("gate-${{ inputs.batch }}-mutants-*", batch)

        self.assertIn('tools/gate.py record --step 1 --name "step1-$SYSTEM"', systems)
        self.assertIn("--need Cargo.toml:P15-G01", systems)
        self.assertIn('OA_CUT_ALL: "1"', systems)
        self.assertIn("--step 1 --name step1-python", systems)
        self.assertIn("pytest -v", systems)
        self.assertIn("unittest -v", systems)
        self.assertIn("needs: [batch-systems, batch-cheap]", blocks["batch-mutants"])
        self.assertIn("needs: [batch-systems, batch-cheap, batch-mutants]", batch)
        self.assertNotIn("GH_TOKEN: ${{ github.token }}", blocks["batch-mutants"])
        self.assertNotIn("env:\n          GH_TOKEN", blocks["batch-mutants"])
        self.assertIn("env -u GH_TOKEN -u GITHUB_TOKEN cargo mutants", mutants)
        self.assertEqual(manual.count("--last-segment"), 1)
        base_step = next(l for l in cheap.splitlines() if "--last-segment" in l)
        self.assertIn("--step 6 --name step6-base --last-segment", base_step)
        self.assertNotIn("--last-segment", mutants)
        self.assertIn("GH_TOKEN: ${{ github.token }}", cheap)
        self.assertIn("gate-${{ inputs.batch }}-step6-base", cheap)
        self.assertIn('pattern: "gate-${{ inputs.batch }}-step6-base"', mutants)
        self.assertIn("download-artifact", mutants)
        self.assertIn("cargo-llvm-cov@0.6.21", manual)
        self.assertNotRegex(manual, r"tool: cargo-llvm-cov\n")
        self.assertIn("--split -- python3 -I evals/audit.py", cheap)
        self.assertRegex(manual, r"step 9 fake model finish\n\s+if: always\(\) && inputs\.batch != 'A' && inputs\.batch != 'B'")
        self.assertRegex(manual, r"step 9 finish\n\s+if: always\(\) && inputs\.batch != 'A' && inputs\.batch != 'B'")
        self.assertIn('S="$BATCH"; case "$S" in A|B) S=5;; esac', batch)
        self.assertIn('--stage "$S" --json "target/gate/$BATCH/judge-all.json"', batch)
        for needle in [
            "tools/gate.py record --step 2 --name step2 --drill",
            "--step 3 --name step3-usability --need tools/outer.py:P15-X05",
            "--step 3 --name step3-asks --due-from 2A --need evals/asks.py:P15-D43",
            "--step 4 --name step4-audit --need evals/audit.py:P15-X01 --need \"target/audit/$BATCH:P15-X01\"",
            "--step 4 --name step4-inject --need tools/inject.py:P15-D03",
            "--step 5 --name step5-coverage --note raw=step5-coverage.raw.json",
            "tools/gate.py cheap-steps --stage \"$BATCH\"",
        ]:
            self.assertIn(needle, cheap, needle)
        for needle in [
            "--step 7 --name step7-perf --repeat 3",
            "--step 9 --name \"step9-finish-$BATCH\" --need evals/real/run.py:P15-D44 -- python3 -I evals/real/run.py judge",
            "--step 9 --name step9-judge-all --need evals/batch.py:P15-D05",
            "--step 9 --name step9-regression --not-run",
            "--step 9 --name step9-j16 --not-run",
            'artifact-id --stage "$BATCH" --run "$GITHUB_RUN_ID"',
        ]:
            self.assertIn(needle, batch, needle)
        self.assertIn("mutants-shard-$n/mutants.out/outcomes.json", mutants)
        self.assertIn("target/gate/$BATCH/step6.diff", mutants)
        self.assertIn("actions/upload-artifact", batch)
        self.assertIn("gate-${{ inputs.batch }}", batch)
        for needle in ["--in-diff", "evals/asks.py", "--due-from 2A", "evals/audit.py",
                       "inject.py", "evals/real/run.py", "evals/batch.py", "--drill"]:
            self.assertIn(needle, manual, needle)
        for needle in ["git describe --tags", "timeout 120m", "没有基线",
                       "docs/perf/lines.toml", "bootstrap.py"]:
            self.assertNotIn(needle, manual, needle)
        for card in ("P15-X27", "P15-B29", "P15-X28", "P15-X29", "P15-X30"):
            self.assertNotIn(card, manual, card)
        self.assertNotIn("evals/run.sh", batch)
        self.assertNotIn('"result": "pass"', batch)
        self.assertNotIn("fail when evidence is red", manual)
        self.assertNotIn("pkg-{sha[:8]}", manual)
        self.assertNotIn("criteria-v1", manual)
        self.assertNotIn('"violations": 0', manual)
        gate = (TOOLS / "gate.py").read_text(encoding="utf-8")
        for needle in ["def progressive_manifest(root)", "def job_manifest(root)",
                       "docs/proposals/p15/bootstrap.py", "def record_command",
                       "def artifact_id_command", ".raw.log", ".meta.json",
                       '"exit_code": rc', '"start": start', '"end": end',
                       "step6-shard-", "tests/consumer/Cargo.toml", "--test",
                       "not due before batch", '"perf" / "lines.toml"', "没有基线",
                       "def _ev_step9", "def _ev_pending_gate"]:
            self.assertIn(needle, gate, needle)
        for needle in ['"describe", "--tags"', "--prev-tag", "--shards"]:
            self.assertNotIn(needle, gate, needle)
        for job in ("provider-live", "rails-g1", "compat-gen", "perf-full", "evals-scenarios"):
            body = blocks[job]
            self.assertNotIn("inputs.job == 'none'", body)
            self.assertNotIn("inputs.job == 'batch'", body)
            self.assertIn("inputs.batch == '' || inputs.batch == 'none'", body)
            self.assertNotIn("inputs.job == 'provider-live'", blocks["batch"])
        release = self._yaml_text("release.yml")
        self.assertIn('git fetch origin "$GITHUB_SHA"', release)
        self.assertIn("cannot fetch commit", release)
        self.assertNotIn('nightly.yml --branch "$branch"', release)
        self.assertNotIn('--branch "$branch" --commit "$GITHUB_SHA"', release)

        def record(cwd, *args, batch="1"):
            env = dict(os.environ, BATCH=batch, GITHUB_SHA=self.SHA, GITHUB_RUN_ID="9001")
            return subprocess.run([sys.executable, "-I", str(TOOLS / "gate.py"), "record", *args],
                                  cwd=cwd, env=env, capture_output=True, text=True)

        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            run = record(tmp, "--step", "2", "--dir", str(tmp / "g"), "--name", "step2",
                         "--need", "missing/thing.rs:P15-X27", "--", "echo", "hi")
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            self.assertIn("没有 missing/thing.rs，等 P15-X27", run.stdout)
            self.assertFalse((tmp / "g").exists(), "missing need must not write a result")
            run = record(tmp, "--step", "3", "--dir", str(tmp / "g"), "--name", "step3-asks",
                         "--due-from", "2A", "--", "echo", "hi")
            self.assertEqual(run.returncode, 0)
            self.assertIn("not due", run.stdout)
            self.assertFalse((tmp / "g").exists(), "not due must not write a result")
            run = record(tmp, "--step", "2", "--dir", str(tmp / "g"), "--name", "step2",
                         "--drill")
            self.assertEqual(run.returncode, 0)
            self.assertIn("没有 tests/consumer/Cargo.toml，等 P15-X27", run.stdout)
            self.assertFalse((tmp / "g").exists())
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            run = record(tmp, "--step", "4", "--dir", str(tmp / "g"), "--name", "step4-audit",
                         "--", sys.executable, "-c", "print('captured'); import sys; sys.exit(7)")
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            meta = json.loads((tmp / "g/step4-audit.meta.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["step"], 4)
            self.assertEqual(meta["commit"], self.SHA)
            self.assertEqual(str(meta["run"]), "9001")
            self.assertEqual(meta["exit_code"], 7)
            self.assertTrue(meta["start"] and meta["end"])
            self.assertEqual(meta["raw"], "step4-audit.raw.log")
            self.assertIn("captured", (tmp / "g/step4-audit.raw.log").read_text(encoding="utf-8"))
            run = record(tmp, "--step", "9", "--dir", str(tmp / "g"), "--name", "step9-regression",
                         "--not-run")
            self.assertEqual(run.returncode, 0)
            meta = json.loads((tmp / "g/step9-regression.meta.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["status"], "not_run")
            self.assertIs(meta["authorized"], False)
            self.assertIs(meta["disclosed"], False)
            self.assertFalse((tmp / "g/step9-regression.raw.log").exists())
            (tmp / "README.md").write_text("Not checked with real models: regression\n", encoding="utf-8")
            run = record(tmp, "--step", "9", "--dir", str(tmp / "g2"), "--name", "step9-regression",
                         "--not-run", "--note", "suite=regression")
            self.assertEqual(run.returncode, 0)
            meta = json.loads((tmp / "g2/step9-regression.meta.json").read_text(encoding="utf-8"))
            self.assertIs(meta["disclosed"], True)
            run = record(tmp, "--step", "6", "--dir", str(tmp / "g"), "--name", "step6",
                         "--shards", "2", "--", "echo", "hi")
            self.assertEqual(run.returncode, 2, run.stdout + run.stderr)
            run = record(tmp, "--step", "6", "--dir", str(tmp / "g"), "--name", "step6",
                         "--prev-tag", "--", "echo", "hi")
            self.assertEqual(run.returncode, 2, run.stdout + run.stderr)
            self.assertFalse(any((tmp / "g").glob("step6*")))


    def test_progressive_only_reports_tested_groups(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            p = info["stage_dir"] / "step1-linux.raw.log"
            p.write_text(p.read_text(encoding="utf-8").replace("PG test_pg01_base cached pass\n", ""), encoding="utf-8")
            self._refresh_raw_artifacts(info)
            g = runpy.run_path(str(TOOLS / "gate.py"))
            docs, _errs, _nd, _ts = g["_raw_stage_evidence"](info["root"], info["stage_dir"], "1", info["sha"])
            prog = [r for r in docs["jobs.json"][0]["jobs"] if r.get("kind") == "progressive"]
            self.assertEqual([(r["selector"], r["group"]) for r in prog], [("test_pg01_base", "clean")])
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("test_pg01_base/linux/cached: no result", self._out(proc))
            p.write_text("        PASS [   0.100s] test_j01\n        PASS [   0.100s] test_j02\n        PASS [   0.100s] test_j03\n"
                         "        PASS [   0.100s] test_pg01_base\n", encoding="utf-8")
            self._refresh_raw_artifacts(info)
            docs, _errs, _nd, _ts = g["_raw_stage_evidence"](info["root"], info["stage_dir"], "1", info["sha"])
            prog = [r for r in docs["jobs.json"][0]["jobs"] if r.get("kind") == "progressive"]
            self.assertEqual(prog, [])

    def test_j16_nonzero_exit_is_red_and_regression_not_run_is_disclosed(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "A")
            d = info["stage_dir"]
            (d / "step9-j16.raw.log").write_text("all four ways pass\n", encoding="utf-8")
            (d / "step9-j16.meta.json").write_text(json.dumps({
                "commit": info["sha"], "run": 9001, "step": 9,
                "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                "exit_code": 1, "command": "python3 -I evals/test_four_ways.py",
                "raw": "step9-j16.raw.log", "authorized": False, "disclosed": True}, ensure_ascii=False), encoding="utf-8")
            docs, errs, _nd, _ts = g["_raw_stage_evidence"](info["root"], d, "A", info["sha"])
            self.assertTrue(any("J16: exited 1" in msg for _step, msg in errs), errs)
            j16 = next(r for r in docs["jobs.json"][0]["jobs"] if r.get("id") == "J16")
            self.assertEqual(j16.get("status"), "fail")
            (d / "step9-j16.meta.json").write_text(json.dumps({
                "commit": info["sha"], "run": 9001, "step": 9,
                "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                "status": "not_run", "authorized": False, "disclosed": True,
                "command": "not run"}, ensure_ascii=False), encoding="utf-8")
            docs, errs, _nd, _ts = g["_raw_stage_evidence"](info["root"], d, "A", info["sha"])
            self.assertTrue(any("J16: not run without disclosure" in msg for _step, msg in errs), errs)
            (info["root"] / "README.md").write_text(
                "Not checked with real models: J16\n", encoding="utf-8")
            docs, errs, _nd, _ts = g["_raw_stage_evidence"](info["root"], d, "A", info["sha"])
            j16 = next(r for r in docs["jobs.json"][0]["jobs"] if r.get("id") == "J16")
            self.assertEqual(j16.get("status"), "not run")
            self.assertFalse(j16.get("authorized"))
            self.assertTrue(j16.get("disclosed"))
            self.assertFalse([e for e in errs if "J16" in e[1]], errs)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            p = d / "judge-all.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["suites"].pop("regression", None)
            p.write_text(json.dumps(doc, ensure_ascii=False) + "\n", encoding="utf-8")
            (info["root"] / "README.md").write_text(
                "Not checked with real models: regression\n", encoding="utf-8")
            meta = {"commit": info["sha"], "run": 9001, "step": 9,
                    "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                    "status": "not_run", "authorized": False, "disclosed": True,
                    "command": "not run", "suite": "regression"}
            (d / "step9-regression.meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 0, self._out(proc))
            self.assertIn("real models: not run",
                          (info["root"] / "docs/gates/1.md").read_text(encoding="utf-8"))
            meta["disclosed"] = False
            (d / "step9-regression.meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("step9-regression: not run without disclosure", self._out(proc))

    def test_artifact_exact_rel_missing_and_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            p1 = d / "mutants-shard-1/mutants.out/outcomes.json"
            p2 = d / "mutants-shard-2/mutants.out/outcomes.json"
            p1.write_text(json.dumps({"outcomes": [
                {"scenario": "Baseline", "summary": "Success"},
                {"scenario": {"Mutant": {"name": "m1"}}, "summary": "CaughtMutant"}]}), encoding="utf-8")
            p2.write_text(json.dumps({"outcomes": [
                {"scenario": "Baseline", "summary": "Success"},
                {"scenario": {"Mutant": {"name": "m2"}}, "summary": "CaughtMutant"}]}), encoding="utf-8")
            self._refresh_raw_artifacts(info)
            a, b = p1.read_text(encoding="utf-8"), p2.read_text(encoding="utf-8")
            p1.write_text(b, encoding="utf-8")
            p2.write_text(a, encoding="utf-8")
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("mutants-shard-1/mutants.out/outcomes.json does not match artifact 777",
                          self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            mp = info["stage_dir"] / "artifacts.json"
            mapping = json.loads(mp.read_text(encoding="utf-8"))
            mapping.pop("mutants-shard-1/mutants.out/outcomes.json")
            mapping["outcomes.json"] = 777
            mp.write_text(json.dumps(mapping, ensure_ascii=False), encoding="utf-8")
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("mutants-shard-1/mutants.out/outcomes.json: no artifact id", self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            mp = info["stage_dir"] / "artifacts.json"
            mapping = json.loads(mp.read_text(encoding="utf-8"))
            text = json.dumps(mapping, ensure_ascii=False)
            text = text[:-1] + ', "step2.raw.log": 777}'
            mp.write_text(text, encoding="utf-8")
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("step2.raw.log: duplicate artifact entry", self._out(proc))

    def test_deleted_evidence_is_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            meta = {"commit": info["sha"], "run": 9001, "step": 9,
                    "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                    "exit_code": 0, "command": "sh evals/run.sh basic",
                    "raw": "step9-regression-basic.raw.log",
                    "rows": "step9-regression-basic.raw.jsonl", "suite": "basic"}
            (d / "step9-regression-basic.meta.json").write_text(
                json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            (d / "step9-regression-basic.raw.log").write_text("rows\n", encoding="utf-8")
            (d / "step9-regression-basic.raw.jsonl").write_text(
                json.dumps({"task": "q00", "run": 1, "exit": 1, "timed_out": False, "check": "fail"}) + "\n",
                encoding="utf-8")
            self._refresh_raw_artifacts(info)
            for name in ("step9-regression-basic.meta.json", "step9-regression-basic.raw.log",
                         "step9-regression-basic.raw.jsonl"):
                (d / name).unlink()
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("step9-regression-basic.meta.json: listed but missing", self._out(proc))

    def test_mutants_zero_shard_verdicts_leak_and_report_run_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            p = d / "mutants-shard-1/mutants.out/outcomes.json"
            p.write_text(json.dumps({"outcomes": [
                {"scenario": "Baseline", "summary": "Success"},
                {"scenario": {"Mutant": {"name": "crates/a/src/x.rs:1:1: replace"}},
                 "summary": "MissedMutant"}]}), encoding="utf-8")
            (d / "verdicts.json").write_text(json.dumps({
                "verdicts": {"crates/a/src/x.rs:1:1: replace": {
                    "conclusion": "改了也不影响行为", "reason": "every caller checks"}}}), encoding="utf-8")
            (d / "mutants-shard-7/mutants.out/outcomes.json").unlink()
            (d / "step6-shard-7.raw.log").write_text("No mutants to filter\n", encoding="utf-8")
            lp = d / "step1-linux.raw.log"
            lp.write_text(lp.read_text(encoding="utf-8").replace(
                "PASS [   0.100s] test_j01", "LEAK [   0.100s] test_j01"), encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 0, self._out(proc))
            report = (info["root"] / "docs/gates/1.md").read_text(encoding="utf-8")
            self.assertIn("mutants.json run 9001", report)
            self.assertIn("perf.json run 9001", report)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            (d / "mutants-shard-7/mutants.out/outcomes.json").unlink()
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("mutants: shard 7: no outcomes.json", self._out(proc))

    def test_real_model_step1_case_is_not_run_authorized_false(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            root = info["root"]
            (root / "README.md").write_text("Not checked with real models: one_real\n", encoding="utf-8")
            (root / "docs/tasks").mkdir(parents=True, exist_ok=True)
            (root / "docs/tasks/_p15-scenes.json").write_text(json.dumps({"scenes": [
                {"id": "R1", "batch": "1", "cases": ["P15-X99/one_real"]}]}), encoding="utf-8")
            (root / "docs/tasks/p15-1-cross.json").write_text(json.dumps({"tasks": [
                {"id": "P15-X99", "stage": "1", "cases": [
                    {"name": "one_real", "given": "〔真模型，外面是假的〕"}]}]}), encoding="utf-8")
            docs, errs, _nd, _ts = g["_raw_stage_evidence"](root, info["stage_dir"], "1", info["sha"])
            doc = docs["linux.json"][0]
            self.assertEqual(doc["result"], "pass")
            self.assertTrue(any(e.get("case") == "one_real" and e.get("authorized") is False
                                and e.get("disclosed") is True for e in doc.get("not_run", [])),
                            doc.get("not_run"))
            self.assertEqual(doc["scenes"]["R1"], {"status": "not run", "authorized": False,
                                                   "disclosed": True})
            self.assertFalse([e for e in errs if "one_real" in e[1]], errs)

    def test_stage_binding_ignores_github_actions_and_release_review_steps(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            (info["stage_dir"] / "artifacts.json").unlink()
            env = dict(info["env"], GITHUB_ACTIONS="true")
            proc = subprocess.run([sys.executable, "-I", "tools/gate.py", "--stage", "1"],
                                  cwd=info["root"], env=env, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
            self.assertIn("linux.json: no artifact id", proc.stdout + proc.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp)
            review = info["root"] / "docs/gates/1-review-1.md"
            review.write_text(
                "Commit: " + info["cand"] + "\nRound: 1\nToken: " + "tok" + "-1" + "\nResult: pass\n"
                "\n## 总体通读\nSession: s1 Model: Opus 5.6 Cards: P15-G01\n"
                "\n## 状态机、事务、权限通读\nSession: s2 Model: Fable 5.2 Cards: P15-G01\n"
                "\n## 校验“管得太死的”\nSession: s3 Model: Opus 5.6 Cards: P15-G01\n"
                "\n## 证据与未运行项\nnone\n", encoding="utf-8")
            rc, out = self._run_release(info, "v0.2.0", info["tag"])
            self.assertNotEqual(rc, 0, out)
            self.assertIn("step 1: no result", out)

    def test_release_patch_ci_trigger_limitation_is_named(self):
        release = self._yaml_text("release.yml")
        self.assertIn("triggers_release", release)
        self.assertIn("ci.yml 不触发", release)
        self.assertIn("release/**", release)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, version="0.2.1", tag_on="release/0.2")
            runs = json.loads((info["fake"] / "runs.json").read_text(encoding="utf-8"))
            runs = [r for r in runs if r.get("branch") != "release/0.2"]
            self._write_json(info["fake"] / "runs.json", runs)
            rc, out = self._run_release(info, "v0.2.1", info["tag"])
            self.assertNotEqual(rc, 0, out)
            self.assertIn("ci.yml 不触发 release/0.2", out)

    def test_record_repeat_and_artifact_id(self):
        def run(cwd, *args, env_extra=None):
            env = dict(os.environ, BATCH="1", GITHUB_SHA=self.SHA, GITHUB_RUN_ID="9001")
            if env_extra:
                env.update(env_extra)
            return subprocess.run([sys.executable, "-I", str(TOOLS / "gate.py"), *args],
                                  cwd=cwd, env=env, capture_output=True, text=True)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            proc = run(tmp, "record", "--step", "7", "--dir", str(tmp / "g"), "--name", "step7-perf",
                       "--repeat", "2", "--", sys.executable, "-c", "print('PERF boot ms=1.0')")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            for i in (1, 2):
                meta = json.loads((tmp / "g" / f"step7-perf-{i}.meta.json").read_text(encoding="utf-8"))
                self.assertEqual(meta["step"], 7)
                self.assertEqual(meta["exit_code"], 0)
                self.assertTrue((tmp / "g" / f"step7-perf-{i}.raw.log").is_file())
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            stage = tmp / "stage"
            stage.mkdir()
            (stage / "x.json").write_text("{}", encoding="utf-8")
            (stage / "sub").mkdir()
            (stage / "sub/y.log").write_text("raw", encoding="utf-8")
            bindir = tmp / "bin"
            bindir.mkdir()
            gh = bindir / "gh"
            gh.write_text("#!/bin/sh\nprintf '%s\\n' '{\"artifacts\":[{\"id\":42,\"name\":\"gate-1\"}]}'\n",
                          encoding="utf-8")
            gh.chmod(0o755)
            env = dict(os.environ, PATH=str(bindir) + os.pathsep + os.environ.get("PATH", ""))
            proc = subprocess.run([sys.executable, "-I", str(TOOLS / "gate.py"), "artifact-id",
                                   "--stage", "1", "--run", "9", "--dir", str(stage),
                                   "--repo", "owner/repo"], cwd=tmp, env=env,
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            mapping = json.loads((stage / "artifacts.json").read_text(encoding="utf-8"))
            self.assertEqual(mapping, {"sub/y.log": 42, "x.json": 42})


    def test_regression_valid_judge_result_wins_and_all_fail_is_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            (d / "step9-regression.meta.json").write_text(json.dumps({
                "commit": info["sha"], "run": 9001, "step": 9,
                "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                "status": "not_run", "authorized": False, "disclosed": True,
                "command": "not run", "suite": "regression"}, ensure_ascii=False), encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 0, self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            p = d / "judge-all.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            for qid in doc["suites"]["regression"]["questions"]:
                doc["suites"]["regression"]["questions"][qid] = ["fail", "fail", "fail"]
            p.write_text(json.dumps(doc, ensure_ascii=False) + "\n", encoding="utf-8")
            (info["root"] / "README.md").write_text(
                "Not checked with real models: regression\n", encoding="utf-8")
            (d / "step9-regression.meta.json").write_text(json.dumps({
                "commit": info["sha"], "run": 9001, "step": 9,
                "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                "status": "not_run", "authorized": False, "disclosed": True,
                "command": "not run", "suite": "regression"}, ensure_ascii=False), encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("regression: a whole question failed", self._out(proc))

    def test_no_mutants_exact_messages_and_docs_verdicts(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            (d / "mutants-shard-0/mutants.out/outcomes.json").unlink()
            (d / "step6-shard-0.raw.log").write_text("Found 3 mutants\n", encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("mutants: shard 0: no outcomes.json", self._out(proc))
            (d / "step6-shard-0.raw.log").write_text(
                "No mutants found under the active filters\n", encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 0, self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            p = d / "mutants-shard-1/mutants.out/outcomes.json"
            p.write_text(json.dumps({"outcomes": [
                {"scenario": "Baseline", "summary": "Success"},
                {"scenario": {"Mutant": {"name": "crates/a/src/x.rs:1:1: replace"}},
                 "summary": "MissedMutant"}]}), encoding="utf-8")
            self._write(info["root"], "docs/gates/1-verdicts.json", json.dumps({
                "verdicts": {"crates/a/src/x.rs:1:1: replace": {
                    "conclusion": "改了也不影响行为", "reason": "every caller checks the result"}}}))
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 0, self._out(proc))

    def test_raw_nextest_output_pg_ca_and_batch1_scope(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            root, d = info["root"], info["stage_dir"]
            for stage in ("1", "2A"):
                self.assertNotIn("CA01", [jid for jid, _kind in g["_jobs_due"](stage, root)])
            self.assertIn("CA01", [jid for jid, _kind in g["_jobs_due"]("2B", root)])
            prog_due = {(sel, sysname, grp)
                        for sel, _path, sysname, grp in g["_progressive_due"]("1", root)}
            self.assertEqual({x[0] for x in prog_due}, {"test_pg01_base"})
            self.assertEqual(prog_due, {("test_pg01_base", "linux", "clean"),
                                       ("test_pg01_base", "linux", "cached")})
            docs, _errs, _nd, _ts = g["_raw_stage_evidence"](root, d, "1", info["sha"])
            jobs = docs["jobs.json"][0]["jobs"]
            self.assertFalse([r for r in jobs if str(r.get("id", "")).startswith("CA")])
            prog = [(r["selector"], r["group"], r["status"])
                    for r in jobs if r.get("kind") == "progressive"]
            self.assertEqual(prog, [("test_pg01_base", "clean", "pass"),
                                    ("test_pg01_base", "cached", "pass")])
            self.assertEqual(g["_progressive_raw_states"](
                "        PASS [   0.100s] test_pg01_base\n"), {})
            d2 = root / "target" / "gate" / "2B"
            d2.mkdir(parents=True, exist_ok=True)
            for sysname, tests in (("linux", ["test_j07", "test_j12"]),
                                   ("macos", ["test_j07"]), ("windows", ["test_j07"])):
                raw = f"step1-{sysname}.raw.log"
                (d2 / raw).write_text(
                    "".join(f"        PASS [   0.010s] {t}\n" for t in tests), encoding="utf-8")
                meta = {"commit": info["sha"], "run": 9001, "step": 1,
                        "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                        "exit_code": 0, "command": "test", "raw": raw, "system": sysname}
                (d2 / f"step1-{sysname}.meta.json").write_text(
                    json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            docs2, e2, _nd2, _ts2 = g["_raw_stage_evidence"](root, d2, "2B", info["sha"])
            ca_rows = {r["id"]: r["status"] for r in docs2["jobs.json"][0]["jobs"]
                       if str(r.get("id", "")).startswith("CA")}
            self.assertEqual(ca_rows, {f"CA{i:02d}": "no result" for i in range(1, 9)})
            jerrs, _dl, _pl, _pkg, _crit = g["_validate_jobs"](
                docs2["jobs.json"][0], "2B", info["sha"], root)
            self.assertTrue(any("CA01: no result" in e for e in jerrs), jerrs)

    def test_real_model_registration_and_offline_cases_are_required(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            root, d = info["root"], info["stage_dir"]
            (root / "README.md").write_text("Not checked with real models: R1\n", encoding="utf-8")
            (root / "docs/tasks/_p15-scenes.json").write_text(json.dumps({"scenes": [
                {"id": "R1", "batch": "1", "cases": [
                    "P15-X99/bad_outputs_fail_before_real_ones",
                    "P15-X99/work_is_checked_against_what_should_come_out",
                    "P15-X99/registered_marker",
                    "P15-X99/registered_where",
                ]}]}), encoding="utf-8")
            (root / "docs/tasks/x99.json").write_text(json.dumps({"tasks": [{
                "id": "P15-X99", "stage": "1", "cases": [
                    {"name": "bad_outputs_fail_before_real_ones",
                     "then": "真模型的三份记录"},
                    {"name": "work_is_checked_against_what_should_come_out",
                     "given": "真模型 10:30 收到过"},
                    {"name": "registered_marker", "given": "〔真模型，外面是假的〕"},
                    {"name": "registered_where", "where": "batch:1", "given": "离线步骤"},
                ]}]}), encoding="utf-8")

            def write_raw(lines):
                (d / "step1-linux.raw.log").write_text(
                    "".join(f"        {state} [   0.010s] {name}\n" for name, state in lines),
                    encoding="utf-8")

            write_raw([("test_j01", "PASS"), ("test_j02", "PASS"), ("test_j03", "PASS"),
                       ("registered_marker", "PASS"), ("registered_where", "PASS")])
            docs, _errs, _nd, _ts = g["_raw_stage_evidence"](root, d, "1", info["sha"])
            self.assertEqual(docs["linux.json"][0]["result"], "fail")
            self.assertEqual(docs["linux.json"][0]["scenes"].get("R1"), "missing")
            write_raw([("test_j01", "PASS"), ("test_j02", "PASS"), ("test_j03", "PASS"),
                       ("bad_outputs_fail_before_real_ones", "SKIP"),
                       ("work_is_checked_against_what_should_come_out", "SKIP"),
                       ("registered_marker", "PASS"), ("registered_where", "PASS")])
            docs, _errs, _nd, _ts = g["_raw_stage_evidence"](root, d, "1", info["sha"])
            self.assertEqual(docs["linux.json"][0]["result"], "fail")
            self.assertEqual(docs["linux.json"][0]["scenes"].get("R1"), "skipped")
            write_raw([("test_j01", "PASS"), ("test_j02", "PASS"), ("test_j03", "PASS"),
                       ("bad_outputs_fail_before_real_ones", "PASS"),
                       ("work_is_checked_against_what_should_come_out", "PASS")])
            docs, _errs, _nd, _ts = g["_raw_stage_evidence"](root, d, "1", info["sha"])
            doc = docs["linux.json"][0]
            self.assertEqual(doc["result"], "pass")
            self.assertEqual({e["case"] for e in doc.get("not_run", [])},
                             {"registered_marker", "registered_where"})

    def test_review_sections_reject_fake_missing_cards_and_wrong_commit(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            root = info["root"]
            path = root / "docs/gates/1-review-1.md"
            review = path.read_text(encoding="utf-8")
            self.assertTrue(all(g["_sections_ok"](
                review, root=root, stage="1", candidate=info["sha"]).values()))
            expected = self._review_cards_for("1")
            self.assertTrue(expected)
            fake = review.replace(
                "## 状态机、事务、权限通读\nSession: s2 Model: Fable 5.2 Cards: " + " ".join(expected),
                "## 状态机、事务、权限通读\nSession: s2 Model: Fable 5.2 Cards: P15-Z1")
            self.assertNotEqual(fake, review)
            self.assertFalse(g["_sections_ok"](
                fake, root=root, stage="1", candidate=info["sha"])["状态机"])
            missing = review.replace(" " + expected[0], "")
            self.assertFalse(g["_sections_ok"](
                missing, root=root, stage="1", candidate=info["sha"])["状态机"])
            wrong = review.replace("Commit: " + info["sha"], "Commit: " + self.OTHER)
            self.assertFalse(g["_sections_ok"](
                wrong, root=root, stage="1", candidate=info["sha"])["总体通读"])
            cut = review.split("## 校验“管得太死的”")[0] + "## 证据与未运行项\nnone\n"
            self.assertFalse(g["_sections_ok"](
                cut, root=root, stage="1", candidate=info["sha"])["管得太死的"])
            placeholder = review.replace("Session: s1", "Session: x")
            self.assertFalse(g["_sections_ok"](
                placeholder, root=root, stage="1", candidate=info["sha"])["总体通读"])
            path.write_text(fake, encoding="utf-8")
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("step 8:", self._out(proc))
            self.assertIn("状态机", self._out(proc))

    def test_summary_json_cannot_override_failed_raw_logs(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            p = d / "step1-linux.raw.log"
            p.write_text(p.read_text(encoding="utf-8").replace(
                "PASS [   0.100s] test_j01", "FAIL [   0.100s] test_j01"), encoding="utf-8")
            (d / "step2.raw.log").write_text("doors failed\n", encoding="utf-8")
            for sysname in ("linux", "macos", "windows"):
                self._write_json(d / f"{sysname}.json", {
                    "commit": info["sha"], "run": 9001, "result": "pass",
                    "scenes": {"AT01": "pass"}})
            self._write_json(d / "drill.json", {
                "commit": info["sha"], "run": 9001, "result": "pass", "crates_changed": 0})
            self._write_json(d / "jobs.json", {
                "commit": info["sha"], "package": "pkg-test", "criteria": "crit-test",
                "jobs": [{"id": "J01", "commit": info["sha"], "package": "pkg-test",
                          "criteria": "crit-test", "step": "9", "status": "pass"}]})
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            out = self._out(proc)
            self.assertIn("linux: summary JSON says pass but raw output failed", out)
            self.assertIn("drill: summary JSON says pass but raw output failed", out)
            self.assertIn("jobs: summary JSON says pass but raw output failed", out)

    def test_g1_manual_jobs_only_on_main_ref(self):
        manual = (TOOLS.parent / ".github/workflows/manual.yml").read_text(encoding="utf-8")
        lines = manual.splitlines()
        starts = [(i, l[2:-1]) for i, l in enumerate(lines)
                  if re.match(r"^  [a-z0-9-]+:\s*$", l)]
        blocks = {}
        for pos, (start, name) in enumerate(starts):
            end = starts[pos + 1][0] if pos + 1 < len(starts) else len(lines)
            blocks[name] = "\n".join(lines[start:end])

        def missing(blocks):
            bad = []
            for name, body in blocks.items():
                if "environment: g1-manual" not in body:
                    continue
                if_line = next((l for l in body.splitlines() if re.match(r"^    if:", l)), "")
                if "github.ref == 'refs/heads/main'" not in if_line:
                    bad.append(name)
            return bad

        self.assertEqual([], missing(blocks))
        self.assertTrue({"provider-live", "evals-scenarios"} <= set(blocks))
        mutated = dict(blocks)
        for name in ("provider-live", "evals-scenarios"):
            mutated[name] = mutated[name].replace(" && github.ref == 'refs/heads/main'", "")
        self.assertEqual(sorted(missing(mutated)), ["evals-scenarios", "provider-live"])

    def test_manual_paid_jobs_restored_and_drill_table_single_source(self):
        manual = self._yaml_text("manual.yml")
        lines = manual.splitlines()
        starts = [(i, l[2:-1]) for i, l in enumerate(lines)
                  if re.match(r"^  [a-z0-9-]+:\s*$", l)]
        blocks = {}
        for pos, (start, name) in enumerate(starts):
            end = starts[pos + 1][0] if pos + 1 < len(starts) else len(lines)
            blocks[name] = "\n".join(lines[start:end])
        self.assertIn("default: both", manual)
        self.assertNotIn("if: always()\n        run:", blocks["provider-live"].split("require your own")[0])
        for job, allowed in (("provider-live", 1), ("evals-scenarios", 3), ("compat-gen", 0),
                              ("perf-full", 1), ("rails-g1", 0)):
            body = blocks[job]
            count = len([l for l in body.splitlines() if l.strip().startswith("if: always()")])
            self.assertEqual(count, allowed, job)
        for job in ("provider-live", "rails-g1", "compat-gen", "perf-full", "evals-scenarios"):
            self.assertRegex(blocks[job], r"inputs\.batch == '' \|\| inputs\.batch == 'none'")
        g = runpy.run_path(str(TOOLS / "gate.py"))
        self.assertEqual(g["DRILL_FILES"], {
            "1": ("P15-X27", "tests/consumer/tests/doors.rs"),
            "2A": ("P15-B29", "tests/consumer/tests/extra.rs"),
            "2B": ("P15-X28", "tests/consumer/tests/files_2b.rs"),
            "3": ("P15-X29", "tests/consumer/tests/outside_3.rs"),
            "4": ("P15-X30", "tests/consumer/tests/channel_4.rs"),
        })
        self.assertIn("--drill", manual)
        for card in ("P15-X27", "P15-B29", "P15-X28", "P15-X29", "P15-X30"):
            self.assertNotIn(card, manual, card)
        for rel in ("doors.rs", "extra.rs", "files_2b.rs", "outside_3.rs", "channel_4.rs"):
            self.assertNotIn(rel, manual, rel)

    def test_release_013_patch_allowed_and_unknown_version_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, version="0.1.3", tag_on="main")
            rc, out = self._run_release(info, "v0.1.3", info["tag"])
            self.assertEqual(rc, 0, out)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, version="0.9.0", stage="1")
            rc, out = self._run_release(info, "v0.9.0", info["tag"])
            self.assertNotEqual(rc, 0, out)
            self.assertIn("unknown version 0.9.0: no batch gate mapping", out)
            release = self._yaml_text("release.yml")
            self.assertIn("P1-X49", release)


    def test_skipped_no_line_is_not_pass(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        status = g["_parse_test_log"]("        PASS [   0.1s] tests/all::test_j01\n")
        self.assertEqual(status.get("test_j01"), "pass")
        status = g["_parse_test_log"](
            "        PASS [   0.1s] tests/all::test_j01\nskipped: no external model\n")
        self.assertEqual(status.get("test_j01"), "skipped")
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            raw = info["stage_dir"] / "step1-linux.raw.log"
            text = raw.read_text(encoding="utf-8")
            text = text.replace("        PASS [   0.100s] test_j01",
                                "        PASS [   0.100s] test_j01\nskipped: no external model")
            raw.write_text(text, encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))

    def test_real_model_disclosure_requires_readme(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            root = info["root"]
            (root / "docs/tasks").mkdir(parents=True, exist_ok=True)
            (root / "docs/tasks/_p15-scenes.json").write_text(json.dumps({"scenes": [
                {"id": "R1", "batch": "1", "cases": ["P15-X99/one_real"]}]}), encoding="utf-8")
            (root / "docs/tasks/p15-1-cross.json").write_text(json.dumps({"tasks": [
                {"id": "P15-X99", "stage": "1", "cases": [
                    {"name": "one_real", "given": "〔真模型，外面是假的〕"}]}]}), encoding="utf-8")
            (root / "README.md").write_text("Not checked with real models: one_real\n", encoding="utf-8")
            docs, errs, _nd, _ts = g["_raw_stage_evidence"](root, info["stage_dir"], "1", info["sha"])
            self.assertEqual(docs["linux.json"][0]["result"], "pass")
            (root / "README.md").write_text("nothing disclosed\n", encoding="utf-8")
            docs, errs, _nd, _ts = g["_raw_stage_evidence"](root, info["stage_dir"], "1", info["sha"])
            self.assertEqual(docs["linux.json"][0]["result"], "fail")
            self.assertTrue(any("not disclosed in README" in str(e) for _s, e in errs), errs)

    def test_final_release_needs_b_and_a_excludes_b_only_scenes(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        self.assertEqual(g["STAGES_ORDER"][-2:], ["A", "B"])
        self.assertLess(g["STAGE_RANK"]["A"], g["STAGE_RANK"]["5"])
        self.assertLess(g["STAGE_RANK"]["5"], g["STAGE_RANK"]["B"])
        due_a = g["_due_scenes"](str(TOOLS.parent), "A")
        self.assertNotIn("PT21", due_a["linux"])
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "docs/gates").mkdir(parents=True)
            errs = g["release_errors"](root, "v1.0.0", "0" * 40, repo="owner/repo")
            self.assertTrue(any("no docs/gates/B.md" in e for e in errs), errs)
            errs = g["release_errors"](root, "v1.0.0-rc.1", "0" * 40, repo="owner/repo")
            self.assertTrue(any("no docs/gates/A.md" in e for e in errs), errs)

    def test_perf_metric_keys_slowdown_and_missing_baseline(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            root = info["root"]
            perf = ("PERF driver.turn history_turns=200 avg_turn_ms=10.0\n"
                    "PERF driver.turn history_turns=1900 avg_turn_ms=100.0\n"
                    "UX01 pass\nUX02 pass\nUX03 pass\nUX05 pass\nUX07 pass\n")
            for n in (1, 2, 3):
                (info["stage_dir"] / f"step7-perf-{n}.raw.log").write_text(perf, encoding="utf-8")
            self._refresh_raw_artifacts(info)
            docs, _errs, _nd, _ts = g["_raw_stage_evidence"](root, info["stage_dir"], "1", info["sha"])
            metrics = docs["perf.json"][0]["metrics"]
            self.assertIn("driver.turn[history_turns=200].avg_turn_ms", metrics)
            self.assertIn("driver.turn[history_turns=1900].avg_turn_ms", metrics)
            self.assertAlmostEqual(metrics["driver.turn[history_turns=200].avg_turn_ms"], 10.0)
            self.assertAlmostEqual(metrics["driver.turn[history_turns=1900].avg_turn_ms"], 100.0)
            (root / "docs/perf").mkdir(parents=True, exist_ok=True)
            (root / "docs/perf/lines.toml").write_text(
                "[batch_1]\n"
                "\"driver.turn[history_turns=200].avg_turn_ms\" = 10.0\n"
                "\"driver.turn[history_turns=1900].avg_turn_ms\" = 10.0\n", encoding="utf-8")
            docs, _errs, _nd, _ts = g["_raw_stage_evidence"](root, info["stage_dir"], "2A", info["sha"])
            perf_doc = docs["perf.json"][0]
            self.assertEqual(perf_doc["result"], "pass", perf_doc)
            self.assertGreaterEqual(perf_doc["slowdown_percent"], 800)
            (info["stage_dir"] / "step7-perf-1.raw.log").write_text(
                "PERF driver.turn history_turns=200 avg_turn_ms=10.0\n"
                "UX01 pass\nUX02 pass\nUX03 pass\nUX05 pass\nUX07 pass\n", encoding="utf-8")
            (info["stage_dir"] / "step7-perf-2.raw.log").write_text(
                "PERF driver.turn history_turns=200 avg_turn_ms=10.0\n"
                "UX01 pass\nUX02 pass\nUX03 pass\nUX05 pass\nUX07 pass\n", encoding="utf-8")
            (info["stage_dir"] / "step7-perf-3.raw.log").write_text(
                "PERF driver.turn history_turns=200 avg_turn_ms=10.0\n"
                "UX01 pass\nUX02 pass\nUX03 pass\nUX05 pass\nUX07 pass\n", encoding="utf-8")
            docs, _errs, _nd, _ts = g["_raw_stage_evidence"](root, info["stage_dir"], "2A", info["sha"])
            perf_doc = docs["perf.json"][0]
            self.assertEqual(perf_doc["result"], "fail")
            self.assertIn("missing metric from baseline:", perf_doc["message"])


    def test_skipped_no_line_after_start_is_not_pass(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        status = g["_parse_test_log"](
            "        START [   0.1s] tests/all::test_j01\n"
            "skipped: no external model\n"
            "        PASS [   0.1s] tests/all::test_j01\n")
        self.assertEqual(status.get("test_j01"), "skipped")


    def test_skipped_no_line_with_binary_prefix_is_not_pass(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        status = g["_parse_test_log"](
            "        START [   0.1s] agent-cli::bin name\n"
            "skipped: no external model\n"
            "        PASS [   0.1s] agent-cli::bin name\n"
            "test name ... ok\n")
        self.assertEqual(status.get("name"), "skipped")


    def test_a_gate_needs_all_66_scenes_and_only_pt21_to_pt24_wait_for_b(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        due_a = g["_due_scenes"](str(TOOLS.parent), "A")
        a_ids = set(due_a["linux"])
        for sid in ("AT16", "AT28", "AX20", "SB18"):
            self.assertIn(sid, a_ids)
        for sid in ("PT21", "PT22", "PT23", "PT24"):
            self.assertNotIn(sid, a_ids)
        self.assertEqual(len([s for s in a_ids if s[:2] in ("AT", "AX", "SB")]), 66)
        due_b = g["_due_scenes"](str(TOOLS.parent), "B")
        for sid in ("PT21", "PT22", "PT23", "PT24"):
            self.assertIn(sid, set(due_b["linux"]))
        cases_a = g["_scene_due_cases"](str(TOOLS.parent), "A")
        ids_a = {sid for sid, _fn in cases_a["due"]["linux"]}
        for sid in ("AT16", "AT28", "AX20", "SB18"):
            self.assertIn(sid, ids_a)
        for sid in ("PT21", "PT22", "PT23", "PT24"):
            self.assertNotIn(sid, ids_a)
        cases_b = g["_scene_due_cases"](str(TOOLS.parent), "B")
        ids_b = {sid for sid, _fn in cases_b["due"]["linux"]}
        for sid in ("PT21", "PT22", "PT23", "PT24"):
            self.assertIn(sid, ids_b)


    def test_real_jsonl_standalone_evidence_and_bad_rows_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            (info["stage_dir"] / "real.jsonl").write_text(
                json.dumps({"commit": self.SHA, "result": "pass"}) + "\n"
                + json.dumps({"commit": self.SHA, "status": "pass"}) + "\n",
                encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 0, self._out(proc))
            report = (info["root"] / "docs/gates/1.md").read_text(encoding="utf-8")
            self.assertIn("real models: pass", report)
        cases = [
            ("wrong-commit", {"commit": self.OTHER, "result": "pass"},
             "real models: result is for another commit"),
            ("missing-commit", {"result": "pass"}, "real models: missing commit"),
            ("failed", {"commit": self.SHA, "result": "fail"}, "real models: failed"),
            ("missing-result", {"commit": self.SHA}, "real models: missing result"),
        ]
        for label, row, needle in cases:
            with self.subTest(real_jsonl=label), tempfile.TemporaryDirectory() as tmp:
                info = self._build_raw_stage(tmp, "1")
                (info["stage_dir"] / "real.jsonl").write_text(
                    json.dumps(row) + "\n", encoding="utf-8")
                self._refresh_raw_artifacts(info)
                proc = self._run_stage(info, "1")
                self.assertEqual(proc.returncode, 1, self._out(proc))
                self.assertIn(needle, self._out(proc))

    def test_manual_audit_artifacts_and_step9_fake(self):
        manual = self._yaml_text("manual.yml")
        blocks = {}
        lines = manual.splitlines()
        starts = [(i, l[2:-1]) for i, l in enumerate(lines)
                  if re.match(r"^  [a-z0-9-]+:\s*$", l)]
        for pos, (start, name) in enumerate(starts):
            end = starts[pos + 1][0] if pos + 1 < len(starts) else len(lines)
            blocks[name] = "\n".join(lines[start:end])
        systems = blocks["batch-systems"]
        batch = blocks["batch"]
        cheap = blocks["batch-cheap"]
        self.assertIn("OA_AUDIT_DIR: ${{ github.workspace }}/target/audit/${{ inputs.batch }}/${{ matrix.system }}", systems)
        self.assertIn('mkdir -p "$OA_AUDIT_DIR"', systems)
        self.assertIn('name: "gate-${{ inputs.batch }}-audit-${{ matrix.system }}"', systems)
        self.assertIn('path: "target/audit/${{ inputs.batch }}"', systems)
        self.assertIn('pattern: "gate-${{ inputs.batch }}-audit-*"', cheap)
        self.assertIn('path: "target/audit/${{ inputs.batch }}"', cheap)
        self.assertLess(cheap.index('gate-${{ inputs.batch }}-audit-*'),
                        cheap.index("--step 4 --name step4-audit"))
        fake_line = next(l for l in batch.splitlines() if "--name step9-fake" in l)
        self.assertNotIn("--repeat", fake_line)
        self.assertIn("--need evals/real/run.py:P15-D44", fake_line)
        self.assertIn('evals/real/run.py fake "finish-$L" "target/finish/$L" --bin "$BIN"', fake_line)
        self.assertIn('BIN=target/release/openagent', fake_line)
        self.assertIn('BIN=target/testkit/release/openagent', fake_line)
        self.assertIn('--features testkit --target-dir target/testkit', batch)
        self.assertIn('evals/audit.py --sum "target/audit/$BATCH" --json', cheap)
        self.assertIn("BATCH/2A/2a", fake_line)
        self.assertIn("L/2B/2b", fake_line)
        finish_line = next(l for l in batch.splitlines()
                           if 'tools/gate.py record --step 9 --name "step9-finish-$BATCH"' in l)
        self.assertIn("--need evals/real/run.py:P15-D44", finish_line)
        self.assertNotIn("target/finish/$BATCH:P15-D44", finish_line)
        self.assertIn('evals/real/run.py judge "finish-$L" "target/finish/$L"', finish_line)
        self.assertLess(batch.index("--name step9-fake"),
                        batch.index('tools/gate.py record --step 9 --name "step9-finish-$BATCH"'))

    def test_step9_fake_evidence_record_and_empty_dir_red(self):
        script_body = (
            "#!/usr/bin/env python3\n"
            "import pathlib, sys\n"
            "mode = sys.argv[1] if len(sys.argv) > 1 else ''\n"
            "if mode == 'fake':\n"
            "    d = pathlib.Path(sys.argv[3])\n"
            "    files = sorted(p for p in d.rglob('*') if p.is_file()) if d.is_dir() else []\n"
            "    if not files:\n"
            "        print('no finish evidence')\n"
            "        sys.exit(1)\n"
            "    print('fake model: pass')\n"
            "    sys.exit(0)\n"
            "sys.exit(0)\n")

        def record(cwd, env):
            return subprocess.run(
                [sys.executable, "-I", "tools/gate.py", "record", "--step", "9",
                 "--name", "step9-fake",
                 "--need", "evals/real/run.py:P15-D44", "--",
                 sys.executable, "-I", "evals/real/run.py", "fake",
                 "finish-1", "target/finish/1", "--bin", "target/release/openagent"],
                cwd=cwd, env=env, capture_output=True, text=True)

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            script = info["root"] / "evals/real/run.py"
            script.parent.mkdir(parents=True, exist_ok=True)
            script.write_text(script_body, encoding="utf-8")
            ev = info["root"] / "target/finish/1"
            ev.mkdir(parents=True, exist_ok=True)
            (ev / "run.json").write_text("{}\n", encoding="utf-8")
            env = dict(info["env"], BATCH="1", GITHUB_SHA=self.SHA, GITHUB_RUN_ID="9001")
            proc = record(info["root"], env)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            meta = json.loads((d / "step9-fake.meta.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["exit_code"], 0)
            self.assertIn("fake model: pass",
                          (d / "step9-fake.raw.log").read_text(encoding="utf-8"))
            self._refresh_raw_artifacts(info)
            stage = self._run_stage(info, "1")
            self.assertEqual(stage.returncode, 0, self._out(stage))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            (d / "step9-finish-1.raw.log").unlink()
            (d / "step9-finish-1.meta.json").unlink()
            (d / "step9-fake.raw.log").unlink()
            (d / "step9-fake.meta.json").unlink()
            env = dict(info["env"], BATCH="1", GITHUB_SHA=self.SHA, GITHUB_RUN_ID="9001")
            proc = record(info["root"], env)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("没有 evals/real/run.py，等 P15-D44", proc.stdout + proc.stderr)
            self.assertFalse((d / "step9-fake.meta.json").exists())
            self._refresh_raw_artifacts(info)
            stage = self._run_stage(info, "1")
            self.assertEqual(stage.returncode, 1, self._out(stage))
            self.assertIn("finish-1: no result", self._out(stage))

        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            (d / "step9-finish-1.raw.log").unlink()
            (d / "step9-finish-1.meta.json").unlink()
            script = info["root"] / "evals/real/run.py"
            script.parent.mkdir(parents=True, exist_ok=True)
            script.write_text(script_body, encoding="utf-8")
            (info["root"] / "target/finish/1").mkdir(parents=True, exist_ok=True)
            env = dict(info["env"], BATCH="1", GITHUB_SHA=self.SHA, GITHUB_RUN_ID="9001")
            proc = record(info["root"], env)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            meta = json.loads((d / "step9-fake.meta.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["exit_code"], 1)
            self._refresh_raw_artifacts(info)
            stage = self._run_stage(info, "1")
            self.assertEqual(stage.returncode, 1, self._out(stage))
            self.assertIn("finish-1: runs did not all pass", self._out(stage))

    def test_real_evidence_needs_artifact_digest_and_commit(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            (info["stage_dir"] / "real.jsonl").write_text(
                json.dumps({"commit": self.SHA, "result": "pass"}) + "\n", encoding="utf-8")
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("real models: not verified", self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            (info["stage_dir"] / "real.jsonl").write_text(
                json.dumps({"commit": self.SHA, "result": "pass"}) + "\n", encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 0, self._out(proc))
            report = (info["root"] / "docs/gates/1.md").read_text(encoding="utf-8")
            self.assertIn("real models: pass", report)

        def edit_artifacts(info, mutate):
            path = info["fake"] / "artifacts.json"
            arts = json.loads(path.read_text(encoding="utf-8"))
            for entry in arts.values():
                mutate(entry)
            self._write_json(path, arts)

        def drop_digest(entry):
            entry.pop("digest", None)

        def other_commit(entry):
            entry.setdefault("workflow_run", {})["head_sha"] = self.OTHER

        def other_name(entry):
            entry["name"] = "gate-other"

        def tamper(info):
            (info["stage_dir"] / "real.jsonl").write_text(
                json.dumps({"commit": self.SHA, "result": "pass", "x": 1}) + "\n",
                encoding="utf-8")

        for label, mutate in (
            ("no-digest", lambda i: edit_artifacts(i, drop_digest)),
            ("other-commit", lambda i: edit_artifacts(i, other_commit)),
            ("wrong-name", lambda i: edit_artifacts(i, other_name)),
            ("tampered", tamper),
        ):
            with self.subTest(real_bad=label), tempfile.TemporaryDirectory() as tmp:
                info = self._build_raw_stage(tmp, "1")
                (info["stage_dir"] / "real.jsonl").write_text(
                    json.dumps({"commit": self.SHA, "result": "pass"}) + "\n", encoding="utf-8")
                self._refresh_raw_artifacts(info)
                mutate(info)
                proc = self._run_stage(info, "1")
                self.assertEqual(proc.returncode, 1, label + ": " + self._out(proc))
                self.assertIn("real models: not verified", self._out(proc))

    def test_last_segment_uses_nightly_end_not_previous_tag(self):
        def record(cwd, *args, env_extra=None):
            env = dict(os.environ, BATCH="1", GITHUB_RUN_ID="9001")
            for key in ("GITHUB_SHA", "GITHUB_COMMIT", "GH_REPO", "GITHUB_REPOSITORY",
                        "GITHUB_BASE_REF", "GITHUB_HEAD_REF"):
                env.pop(key, None)
            if env_extra:
                env.update(env_extra)
            return subprocess.run([sys.executable, "-I", str(TOOLS / "gate.py"), "record", *args],
                                  cwd=cwd, env=env, capture_output=True, text=True)

        def init_repo(root):
            root.mkdir()
            subprocess.run(["git", "init", "-b", "main"], cwd=root, check=True, capture_output=True)
            def commit(files, msg):
                for name, text in files.items():
                    (root / name).write_text(text, encoding="utf-8")
                subprocess.run(["git", *GIT_ID, "add", "."], cwd=root, check=True, capture_output=True)
                subprocess.run(["git", *GIT_ID, "commit", "-m", msg], cwd=root, check=True, capture_output=True)
                return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, check=True,
                                      capture_output=True, text=True).stdout.strip()
            c0 = commit({"base.txt": "base\n"}, "base")
            subprocess.run(["git", "tag", "v0.1.0"], cwd=root, check=True, capture_output=True)
            c1 = commit({"old.txt": "old segment\n"}, "old segment")
            c2 = commit({"new.txt": "new segment\n"}, "new segment")
            return c0, c1, c2

        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            repo = tmp / "repo"
            _c0, c1, _c2 = init_repo(repo)
            seg = repo / "target/nightly/segments.jsonl"
            seg.parent.mkdir(parents=True)
            seg.write_text(json.dumps({"from": "v0.1.0", "to": c1, "status": "done"}) + "\n",
                           encoding="utf-8")
            proc = record(repo, "--step", "6", "--dir", str(tmp / "g"), "--name", "step6",
                          "--last-segment", "--", sys.executable, "-c", "print('ok')")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            diff = (tmp / "g/step6.diff").read_text(encoding="utf-8")
            self.assertIn("new.txt", diff)
            self.assertNotIn("old.txt", diff)

        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            repo = tmp / "repo"
            init_repo(repo)
            seg = repo / "target/nightly/segments.jsonl"
            seg.parent.mkdir(parents=True)
            seg.write_text(json.dumps({"from": "v0.1.0", "to": "", "status": "failed"}) + "\n",
                           encoding="utf-8")
            proc = record(repo, "--step", "6", "--dir", str(tmp / "g"), "--name", "step6",
                          "--last-segment", "--", sys.executable, "-c", "print('ok')")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("no earlier segment", proc.stdout)
            diff = (tmp / "g/step6.diff").read_text(encoding="utf-8")
            self.assertIn("old.txt", diff)
            self.assertIn("new.txt", diff)

        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            repo = tmp / "repo"
            init_repo(repo)
            proc = record(repo, "--step", "6", "--dir", str(tmp / "g"), "--name", "step6-base",
                          "--last-segment")
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("no earlier segment", proc.stdout)
            self.assertTrue((tmp / "g/step6.diff").is_file())
            self.assertFalse((tmp / "g/step6-base.meta.json").exists())

        manual = self._yaml_text("manual.yml")
        base_line = next(l for l in manual.splitlines() if "step6-base --last-segment" in l)
        mutants_line = next(l for l in manual.splitlines() if "step6-shard-$n" in l)
        self.assertIn("--last-segment", base_line)
        self.assertNotIn("--last-segment", mutants_line)
        self.assertNotIn("--prev-tag", mutants_line)
        source = (TOOLS / "gate.py").read_text(encoding="utf-8")
        self.assertIn("--max-count=50", source)


    def test_last_segment_looks_back_at_most_50_commits(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            repo = tmp / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-b", "main"], cwd=repo, check=True, capture_output=True)
            shas = []
            for i in range(55):
                subprocess.run(["git", *GIT_ID, "commit", "--allow-empty", "-m", f"c{i}"],
                               cwd=repo, check=True, capture_output=True)
                shas.append(subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, check=True,
                                           capture_output=True, text=True).stdout.strip())
            bindir = tmp / "bin"
            bindir.mkdir()
            calls = tmp / "gh-calls.txt"
            gh = bindir / "gh"
            gh.write_text(f"#!/usr/bin/env python3\n"
                          f"import pathlib, sys\n"
                          f"endpoint = sys.argv[2] if len(sys.argv) > 2 else ''\n"
                          f"sha = endpoint.split('/commits/', 1)[1].split('/statuses', 1)[0] if '/commits/' in endpoint else ''\n"
                          f"p = pathlib.Path({str(calls)!r})\n"
                          f"p.write_text((p.read_text() if p.is_file() else '') + sha + '\\n')\n"
                          f"print('[]')\n", encoding="utf-8")
            gh.chmod(0o755)
            env = dict(os.environ, BATCH="1", GITHUB_RUN_ID="9001", GH_REPO="owner/repo",
                       PATH=str(bindir) + os.pathsep + os.environ.get("PATH", ""))
            for key in ("GITHUB_SHA", "GITHUB_COMMIT", "GITHUB_REPOSITORY"):
                env.pop(key, None)
            proc = subprocess.run(
                [sys.executable, "-I", str(TOOLS / "gate.py"), "record", "--step", "6",
                 "--dir", str(tmp / "g"), "--name", "step6-base", "--last-segment"],
                cwd=repo, env=env, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("no earlier segment", proc.stdout)
            got = [x for x in calls.read_text(encoding="utf-8").splitlines() if x]
            self.assertEqual(len(got), 50)
            self.assertNotIn(shas[0], got)

    def test_judge_requires_json_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            (info["stage_dir"] / "judge-all.json").unlink()
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("judge: no result", self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            (info["stage_dir"] / "judge-all.json").write_text("{broken", encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("judge: no result", self._out(proc))

    def test_review_headings_from_accept_md_are_accepted(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            root = info["root"]
            review = (root / "docs/gates/1-review-1.md").read_text(encoding="utf-8")
            cards = " ".join(self._review_cards_for("1"))
            review = review.replace("## 总体通读", "## 总体通读（Opus 5.6）")
            review = review.replace("## 状态机、事务、权限通读", "## 状态机/事务/权限通读（Fable 5.2）")
            review = review.replace("## 校验“管得太死的”", "## 校验“管得太死”（不过度限制）的通读")
            review = review.replace("Cards: " + cards, "Cards: " + cards)
            self.assertTrue(all(g["_sections_ok"](review, root=root, stage="1", candidate=info["sha"]).values()))


    def test_empty_fake_raw_is_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            (d / "step9-fake.raw.log").write_text("", encoding="utf-8")
            (d / "step9-fake.meta.json").write_text(json.dumps({
                "commit": info["sha"], "run": 9001, "step": 9,
                "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                "exit_code": 0, "command": "fake", "raw": "step9-fake.raw.log"}), encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("fake run: raw output missing", self._out(proc))

    def test_judge_failure_red_even_with_fake_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            (d / "step9-fake.raw.log").write_text("fake model: pass\n", encoding="utf-8")
            (d / "step9-fake.meta.json").write_text(json.dumps({
                "commit": info["sha"], "run": 9001, "step": 9,
                "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                "exit_code": 0, "command": "fake", "raw": "step9-fake.raw.log"}), encoding="utf-8")
            (d / "step9-finish-1.raw.log").write_text("send_email ran twice\n", encoding="utf-8")
            (d / "step9-finish-1.meta.json").write_text(json.dumps({
                "commit": info["sha"], "run": 9001, "step": 9,
                "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                "exit_code": 1, "command": "judge", "raw": "step9-finish-1.raw.log",
                "batch": "1"}), encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("step 9: finish-1", self._out(proc))

    def test_gate_passed_errors_helper_for_x49(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp)
            self.assertEqual([], g["gate_passed_errors"](info["root"], "1", info["tag"]))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp, change_after_gate=True)
            errs = g["gate_passed_errors"](info["root"], "1", info["tag"])
            self.assertIn("changed after the gate: crates/agent-runner/src/run.rs", errs)


    def test_owner_22_25_python_due_and_parser(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        status = g["_parse_test_log"](
            "test_alpha (test_demo.DemoCase) ... ok\n"
            "evals/test_demo.py::test_beta PASSED\n"
            "tests/ui/test_walk.py::TestWalk::test_gamma PASSED\n")
        for key in ("test_alpha", "test_beta", "test_gamma"):
            self.assertEqual(status.get(key), "pass", key)
        self.assertEqual(g["_parse_test_log"]("test_x (m.C) ... FAIL\n").get("test_x"), "fail")
        _s, entries = g["_parse_test_log_entries"](
            "        PASS [ 0.1s] one::shared\n"
            "        FAIL [ 0.1s] two::shared\n")
        self.assertEqual(g["_entries_state"](entries, "shared", ["crates/a/tests/one.rs"]), "pass")
        self.assertEqual(g["_entries_state"](entries, "shared", ["crates/a/tests/two.rs"]), "fail")
        self.assertIsNone(g["_entries_state"](entries, "shared", ["crates/a/tests/three.rs"]))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            cards = [
                {"id": "P15-P1", "stage": "2A", "tests": ["evals/test_demo.py"],
                 "cases": [{"name": "py_case"}]},
                {"id": "P15-R1", "stage": "1", "tests": ["crates/a/tests/one.rs"],
                 "cases": [{"name": "rs_case"}]},
            ]
            self._write(root, "docs/tasks/cards.json",
                        json.dumps({"tasks": cards}, ensure_ascii=False))
            self._write(root, "docs/tasks/_p15-scenes.json", json.dumps({"scenes": [
                {"id": "PY1", "batch": "2A", "cases": ["P15-P1/py_case"]},
                {"id": "RS1", "batch": "1", "cases": ["P15-R1/rs_case"]},
            ]}, ensure_ascii=False))
            info = g["_scene_due_cases"](str(root), "2A")
            self.assertIn(("PY1", "py_case"), info["due"]["linux"])
            self.assertNotIn(("PY1", "py_case"), info["due"]["macos"])
            self.assertIn(("RS1", "rs_case"), info["due"]["linux"])
            self.assertIn(("RS1", "rs_case"), info["due"]["windows"])
            self.assertNotIn(("RS1", "rs_case"), info["due"]["macos"])
            proc = subprocess.run(
                [sys.executable, "-I", str(TOOLS / "gate.py"), "due-python", "--stage", "2A",
                 "--root", str(root)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertEqual(proc.stdout.strip().splitlines(), ["evals/test_demo.py"])

    def test_owner_22_25_python_scene_judged_from_python_log_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "2A")
            root, d = info["root"], info["stage_dir"]
            cards = [{"id": "P15-P1", "stage": "2A", "tests": ["evals/test_demo.py"],
                      "cases": [{"name": "py_case"}]}]
            self._write(root, "docs/tasks/cards.json",
                        json.dumps({"tasks": cards}, ensure_ascii=False))
            self._write(root, "docs/tasks/_p15-scenes.json", json.dumps({"scenes": [
                {"id": "PY1", "batch": "2A", "cases": ["P15-P1/py_case"]}]},
                ensure_ascii=False))
            g = runpy.run_path(str(TOOLS / "gate.py"))
            # nextest log naming the same function must not satisfy a Python scene case
            raw = d / "step1-linux.raw.log"
            raw.write_text(raw.read_text(encoding="utf-8")
                           + "        PASS [   0.100s] evals/test_demo.py::py_case\n",
                           encoding="utf-8")
            docs, errs, _nd, _ts = g["_raw_stage_evidence"](root, d, "2A", info["sha"])
            self.assertNotEqual(docs["linux.json"][0]["scenes"].get("PY1"), "pass")
            self.assertTrue(errs)
            # only the separate Linux python record counts
            self._write(d, "step1-python.raw.log", "evals/test_demo.py::py_case PASSED\n")
            self._write_json(d / "step1-python.meta.json", {
                "commit": info["sha"], "run": 9001, "step": 1,
                "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                "exit_code": 0, "command": "python", "raw": "step1-python.raw.log"})
            docs, errs, _nd, _ts = g["_raw_stage_evidence"](root, d, "2A", info["sha"])
            self.assertEqual(docs["linux.json"][0]["scenes"].get("PY1"), "pass", errs)

    def test_owner_22_25_review_models_cards_and_bad_files(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            root = info["root"]
            review = (root / "docs/gates/1-review-1.md").read_text(encoding="utf-8")
            cards = " ".join(self._review_cards_for("1"))
            self.assertTrue(all(g["_sections_ok"](
                review, root=root, stage="1", candidate=info["sha"]).values()))
            bad_overall = review.replace("Model: Opus 5.6", "Model: Fable 5.2", 1)
            self.assertFalse(g["_sections_ok"](
                bad_overall, root=root, stage="1", candidate=info["sha"])["总体通读"])
            bad_state = review.replace("Model: Fable 5.2", "Model: Opus 5.6", 1)
            self.assertFalse(g["_sections_ok"](
                bad_state, root=root, stage="1", candidate=info["sha"])["状态机"])
            check_fable = review.replace(
                "## 校验“管得太死的”\nSession: s3 Model: Opus 5.6",
                "## 校验“管得太死的”\nSession: s3 Model: Fable 5.2")
            self.assertTrue(all(g["_sections_ok"](
                check_fable, root=root, stage="1", candidate=info["sha"]).values()))
            total_no_cards = review.replace(
                "## 总体通读\nSession: s1 Model: Opus 5.6 Cards: " + cards,
                "## 总体通读\nSession: s1 Model: Opus 5.6")
            self.assertTrue(all(g["_sections_ok"](
                total_no_cards, root=root, stage="1", candidate=info["sha"]).values()))
            state_extra = review.replace("Cards: " + cards, "Cards: " + cards + " P15-Z9", 2)
            self.assertTrue(all(g["_sections_ok"](
                state_extra, root=root, stage="1", candidate=info["sha"]).values()))
            path = root / "docs/gates/1-review-1.md"
            path.write_text("Commit: abc\nResult: pass\n", encoding="utf-8")
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1)
            out = self._out(proc)
            self.assertIn("bad acceptance file 1-review-1.md:", out)
            self.assertIn("Round", out)
            self.assertIn("commit is not 40 hex", out)
            errs = g["release_errors"](root, "v0.2.0", info["sha"], repo="owner/repo")
            self.assertTrue(any(e.startswith("bad acceptance file 1-review-1.md:")
                                for e in errs), errs)

    def test_owner_22_25_artifact_run_query_perf_threshold_fake_and_verdicts(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            run_path = info["fake"] / "actions_runs.json"
            docs = json.loads(run_path.read_text(encoding="utf-8"))
            for doc in docs.values():
                doc["path"] = ".github/workflows/ci.yml"
            self._write_json(run_path, docs)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("wrong workflow", self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            (info["fake"] / "actions_run_fail").write_text("1", encoding="utf-8")
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("query run failed", self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            p = info["stage_dir"] / "perf.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc.update(slowdown_percent=20, reason="", result="pass", message="")
            self._write_json(p, doc)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("step 7:", self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            root = info["root"]
            self._write(root, "docs/gates/1-verdicts.json",
                        json.dumps({"verdicts": {"m": "repo wins"}}))
            self._write_json(info["stage_dir"] / "verdicts.json",
                             {"verdicts": {"m": "artifact loses"}})
            got = g["_verdicts_map"](g["_verdicts_doc"](root, info["stage_dir"], "1"))
            self.assertEqual(got.get("m"), "repo wins")
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            (d / "step9-fake.meta.json").unlink()
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("step 9: fake: no result", self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            (d / "step9-fake.meta.json").write_text("{bad", encoding="utf-8")
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("step 9: cannot read step9-fake.meta.json", self._out(proc))

    def test_owner_22_25_record_stdout_raw_json_and_cheap_steps(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            code = ("import sys; print('warning', file=sys.stderr); "
                    "print('{\"ok\": true, \"counts\": {\"ledger\": 0}}'); sys.exit(0)")
            proc = subprocess.run(
                [sys.executable, "-I", str(TOOLS / "gate.py"), "record", "--step", "4",
                 "--dir", str(tmp / "g"), "--name", "step4-audit", "--split", "--",
                 sys.executable, "-c", code],
                cwd=tmp, env=dict(os.environ, BATCH="1", GITHUB_SHA=self.SHA,
                                  GITHUB_RUN_ID="9001"), capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            meta = json.loads((tmp / "g/step4-audit.meta.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["raw"], "step4-audit.raw.log")
            self.assertEqual(meta["stdout"], "step4-audit.stdout.log")
            out = (tmp / "g/step4-audit.stdout.log").read_text(encoding="utf-8")
            raw = (tmp / "g/step4-audit.raw.log").read_text(encoding="utf-8")
            self.assertIn('"counts"', out)
            self.assertNotIn("warning", out)
            self.assertIn("warning", raw)
            text, name = g["_meta_json_text"](tmp / "g", meta, "step4-audit.raw.log")
            self.assertEqual(name, "step4-audit.stdout.log")
            self.assertEqual(json.loads(text)["counts"], {"ledger": 0})
            (tmp / "g/plain.raw.log").write_text("commit: " + self.SHA + "\nrun: 77\n",
                                                 encoding="utf-8")
            doc, _ = g["_load_result"](tmp / "g/plain.raw.log")
            self.assertIsNone(doc)
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            proc = subprocess.run(
                [sys.executable, "-I", "tools/gate.py", "cheap-steps", "--stage", "1"],
                cwd=info["root"], env=info["env"], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            (info["stage_dir"] / "step5-coverage.meta.json").unlink()
            proc = subprocess.run(
                [sys.executable, "-I", "tools/gate.py", "cheap-steps", "--stage", "1"],
                cwd=info["root"], env=info["env"], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)


    def test_manual_job_and_batch_mismatch_fails_with_how_to_fill(self):
        manual = self._yaml_text("manual.yml")
        lines = manual.splitlines()
        starts = [(i, l[2:-1]) for i, l in enumerate(lines)
                  if re.match(r"^  [a-z0-9-]+:\s*$", l)]
        blocks = {}
        for pos, (start, name) in enumerate(starts):
            end = starts[pos + 1][0] if pos + 1 < len(starts) else len(lines)
            blocks[name] = "\n".join(lines[start:end])
        job = blocks["batch-input"]
        self.assertIn("inputs.job == 'batch'", job)
        self.assertIn("inputs.batch == '' || inputs.batch == 'none'", job)
        self.assertIn("inputs.batch != '' && inputs.batch != 'none'", job)
        for other in ("'none'", "'batch'", "'both'"):
            self.assertIn("inputs.job != " + other, job)
        self.assertIn("job=batch needs inputs.batch", job)
        self.assertIn("choose job=batch", job)
        self.assertIn("single jobs need batch=none", job)
        script = []
        in_run = False
        for line in job.splitlines():
            if not in_run and re.match(r"^        run: \|\s*$", line):
                in_run = True
                continue
            if in_run:
                if line.strip() == "" or len(line) - len(line.lstrip()) >= 10:
                    script.append(line[10:] if len(line) >= 10 else "")
                else:
                    break
        self.assertTrue(script)
        for env in ({"JOB": "batch", "BATCH": "none"},
                    {"JOB": "provider-live", "BATCH": "1"}):
            proc = subprocess.run(["bash", "-c", "\n".join(script)], env=dict(os.environ, **env),
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1, env)
            self.assertIn("::error::", proc.stdout + proc.stderr, env)
            if env["JOB"] == "batch":
                self.assertIn("job=batch needs inputs.batch", proc.stdout + proc.stderr)
            else:
                self.assertIn("cannot run with job=provider-live", proc.stdout + proc.stderr)
                self.assertIn("choose job=batch", proc.stdout + proc.stderr)

    def test_gate_selftest_runs_gate_classes_and_propagates_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "repo"
            (root / "tools/tests").mkdir(parents=True)
            (root / "tools/gate.py").write_text((TOOLS / "gate.py").read_text(encoding="utf-8"),
                                               encoding="utf-8")
            (root / "tools/tests/test_checks.py").write_text(
                "import json, pathlib, sys\n"
                "pathlib.Path('argv.json').write_text(json.dumps(sys.argv[1:]))\n"
                "sys.exit(int(pathlib.Path('rc.txt').read_text()) if pathlib.Path('rc.txt').exists() else 0)\n",
                encoding="utf-8")
            proc = subprocess.run([sys.executable, "-I", "tools/gate.py", "--selftest"],
                                  cwd=root, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            args = json.loads((root / "argv.json").read_text(encoding="utf-8"))
            g = runpy.run_path(str(TOOLS / "gate.py"))
            self.assertEqual(args, list(g["GATE_SELFTEST_CLASSES"]))
            (root / "rc.txt").write_text("1", encoding="utf-8")
            proc = subprocess.run([sys.executable, "-I", "tools/gate.py", "--selftest",
                                   "X56BatchGateChecks.test_x"],
                                  cwd=root, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1)
            args = json.loads((root / "argv.json").read_text(encoding="utf-8"))
            self.assertEqual(args, ["X56BatchGateChecks.test_x"])
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "repo"
            (root / "tools").mkdir(parents=True)
            (root / "tools/gate.py").write_text((TOOLS / "gate.py").read_text(encoding="utf-8"),
                                               encoding="utf-8")
            proc = subprocess.run([sys.executable, "-I", "tools/gate.py", "--selftest"],
                                  cwd=root, capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1)
            self.assertIn("selftest: no", proc.stdout + proc.stderr)
        proc = subprocess.run([sys.executable, "-I", str(TOOLS / "gate.py"), "--selftest",
                               "GateAndBreakChecks.test_no_first_failure_stop"],
                              cwd=TOOLS.parent, capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_release_tag_gate_mapping_is_single_source(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        self.assertEqual(g["gate_stage_for_tag"]("v0.2.0"), "1")
        self.assertEqual(g["gate_stage_for_tag"]("v0.3.0"), "2B")
        self.assertEqual(g["gate_stage_for_tag"]("v1.0.0"), "B")
        self.assertEqual(g["gate_stage_for_tag"]("v1.0.0-rc.1"), "A")
        self.assertIsNone(g["gate_stage_for_tag"]("bad"))
        source = (TOOLS / "gate.py").read_text(encoding="utf-8")
        self.assertEqual(source.count("GATE_STAGE_BY_VERSION"), 2)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "docs/gates").mkdir(parents=True)
            (root / "docs/gates/A.md").write_text("Candidate: " + "a" * 40 + "\nResult: pass\n",
                                                  encoding="utf-8")
            (root / "docs/gates/B.md").write_text("Candidate: " + "b" * 40 + "\nResult: pass\n",
                                                  encoding="utf-8")
            subprocess.run(["git", "init", "-b", "main"], cwd=root, check=True, capture_output=True)
            env = dict(os.environ, GH_REPO="owner/repo")
            for tag, sha in (("v1.0.0", "b" * 40), ("v1.0.0-rc.1", "a" * 40), ("v0.1.3", None)):
                proc = subprocess.run([sys.executable, "-I", str(TOOLS / "gate.py"),
                                       "fetch-candidate", "--tag", tag, "--root", str(root)],
                                      cwd=root, env=env, capture_output=True, text=True)
                if sha is None:
                    self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                else:
                    self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                    self.assertIn("cannot fetch candidate " + sha, proc.stdout + proc.stderr)

    def test_plain_text_judge_lines_without_json_are_red(self):
        for text in ("regression pass 3/3\nfinish-1 pass\n", "regression fail 0/3\n"):
            with self.subTest(j_text=text), tempfile.TemporaryDirectory() as tmp:
                info = self._build_raw_stage(tmp, "1")
                d = info["stage_dir"]
                (d / "judge-all.json").unlink()
                (d / "step9-judge-all.raw.log").write_text(text, encoding="utf-8")
                self._refresh_raw_artifacts(info)
                proc = self._run_stage(info, "1")
                self.assertEqual(proc.returncode, 1, self._out(proc))
                self.assertIn("judge: no result", self._out(proc))
                self.assertNotIn("judge-all: pass", self._out(proc))

    def test_record_default_merges_streams_and_split_keeps_stdout(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            code = ("import sys\n"
                    "print('        PASS [   0.1s] tests/all::test_j01', file=sys.stderr, flush=True)\n"
                    "print('skipped: no docker', flush=True)\n")
            proc = subprocess.run(
                [sys.executable, "-I", str(TOOLS / "gate.py"), "record", "--step", "1",
                 "--dir", str(tmp / "g"), "--name", "step1-linux", "--",
                 sys.executable, "-c", code],
                cwd=tmp, env=dict(os.environ, BATCH="1", GITHUB_SHA=self.SHA),
                capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            meta = json.loads((tmp / "g/step1-linux.meta.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["raw"], "step1-linux.raw.log")
            self.assertNotIn("stdout", meta)
            raw = (tmp / "g/step1-linux.raw.log").read_text(encoding="utf-8")
            self.assertIn("skipped: no docker", raw)
            self.assertIn("PASS", raw)
            self.assertLess(raw.index("PASS"), raw.index("skipped: no docker"))
            self.assertEqual(g["_parse_test_log"](raw).get("test_j01"), "skipped")
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            code = ("import sys; print('warning', file=sys.stderr); print('{\"ok\": true}')\n")
            proc = subprocess.run(
                [sys.executable, "-I", str(TOOLS / "gate.py"), "record", "--step", "4",
                 "--dir", str(tmp / "g"), "--name", "step4-audit", "--split", "--",
                 sys.executable, "-c", code],
                cwd=tmp, env=dict(os.environ, BATCH="1", GITHUB_SHA=self.SHA),
                capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            meta = json.loads((tmp / "g/step4-audit.meta.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["stdout"], "step4-audit.stdout.log")
            self.assertNotIn("warning", (tmp / "g/step4-audit.stdout.log").read_text(encoding="utf-8"))
            self.assertIn("warning", (tmp / "g/step4-audit.raw.log").read_text(encoding="utf-8"))

    def test_pending_gate_at28_follows_step7_and_missing_scene_is_red(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "A")
            root, d = info["root"], info["stage_dir"]
            self._write(root, "docs/tasks/cards.json", json.dumps({"tasks": [
                {"id": "P15-X99", "stage": "1", "tests": ["crates/a/tests/x.rs"],
                 "cases": [{"name": "gate_case", "where": "gate:7"}, {"name": "plain"}]}
            ]}, ensure_ascii=False))
            self._write(root, "docs/tasks/_p15-scenes.json", json.dumps({"scenes": [
                {"id": "AT28", "batch": "5", "cases": ["P15-X99/gate_case"]},
                {"id": "ZZ9", "batch": "1", "cases": ["P15-X99/plain"]}
            ]}, ensure_ascii=False))
            for i in (1, 2, 3):
                mp = d / f"step7-perf-{i}.meta.json"
                meta = json.loads(mp.read_text(encoding="utf-8"))
                meta["exit_code"] = 1
                mp.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            docs, errs, _nd, _ts = g["_raw_stage_evidence"](root, d, "A", info["sha"])
            linux = docs["linux.json"][0]
            self.assertEqual(linux["scenes"].get("AT28"), "fail")
            self.assertNotEqual(linux["scenes"].get("ZZ9"), "pass")
            self.assertEqual(linux["scenes"].get("ZZ9"), "missing")
            self.assertEqual(linux["result"], "fail")
            self.assertTrue(any("AT28: gate:7 is not pass" in str(e) for _s, e in errs), errs)

    def test_mutant_conclusions_only_three_and_critical_cards(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            self._write(root, "docs/tasks/cards.json", json.dumps({"tasks": [
                {"id": "P15-F01", "stage": "1", "owns": ["crates/agent-std/src/ledger.rs"], "cases": []},
                {"id": "P15-X01", "stage": "1", "owns": ["crates/agent-std/src/other.rs"], "cases": []}
            ]}, ensure_ascii=False))
            normal = "crates/a/src/other.rs:1:1: replace"
            self.assertTrue(g["_mutant_verdict_errors"](root, "1", [
                {"id": normal, "conclusion": "补个测试", "reason": ""}]))
            self.assertTrue(g["_mutant_verdict_errors"](root, "1", [
                {"id": normal, "conclusion": "改了也不影响行为", "reason": ""}]))
            self.assertEqual(g["_mutant_verdict_errors"](root, "1", [
                {"id": normal, "conclusion": "改了也不影响行为", "reason": "same behavior"}]), [])
            self.assertEqual(g["_mutant_verdict_errors"](root, "1", [
                {"id": normal, "conclusion": "不值得测", "reason": "log text"}]), [])
            kernel = "crates/agent-kernel/src/x.rs:1:1: replace"
            self.assertTrue(g["_mutant_verdict_errors"](root, "1", [
                {"id": kernel, "conclusion": "真缺口", "reason": ""}]))
            crit = "crates/agent-std/src/ledger.rs:1:1: replace"
            self.assertTrue(g["_mutant_verdict_errors"](root, "1", [
                {"id": crit, "conclusion": "真缺口", "reason": ""}]))
            other = "crates/agent-std/src/other.rs:1:1: replace"
            self.assertEqual(g["_mutant_verdict_errors"](root, "1", [
                {"id": other, "conclusion": "真缺口", "reason": ""}]), [])
            self.assertTrue(g["_mutant_verdict_errors"](root, "A", [
                {"id": other, "conclusion": "真缺口", "reason": ""}]))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_raw_stage(tmp, "1")
            d = info["stage_dir"]
            p = d / "mutants-shard-1/mutants.out/outcomes.json"
            p.write_text(json.dumps({"outcomes": [
                {"scenario": "Baseline", "summary": "Success"},
                {"scenario": {"Mutant": {"name": "crates/agent-kernel/src/x.rs:1:1: replace"}},
                 "summary": "MissedMutant"}]}), encoding="utf-8")
            self._write(info["root"], "docs/gates/1-verdicts.json", json.dumps({
                "verdicts": {"crates/agent-kernel/src/x.rs:1:1: replace": {
                    "conclusion": "真缺口", "reason": ""}}}))
            self._refresh_raw_artifacts(info)
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("真缺口 on a critical card", self._out(proc))

    def test_session_record_extracts_and_step8_compares(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            tmp = pathlib.Path(tmp)
            lines = [
                {"type": "session", "id": "sess-abc", "timestamp": "2026-12-28T00:00:00Z"},
                {"type": "model_change", "timestamp": "2026-12-28T00:00:01Z",
                 "provider": "anthropic", "modelId": "Opus 5.6"},
                {"type": "message", "timestamp": "2026-12-28T00:00:02Z",
                 "message": {"role": "user", "content": "read P15-X01 Commit: " + self.SHA}},
                {"type": "message", "timestamp": "2026-12-28T00:00:03Z",
                 "message": {"role": "assistant", "model": "Opus 5.6", "provider": "anthropic",
                             "content": [{"type": "toolCall", "name": "read",
                                          "arguments": {"path": "docs/tasks/x.json P15-X02"}}]}},
                {"type": "message", "timestamp": "2026-12-28T00:00:04Z",
                 "message": {"role": "assistant", "model": "Opus 5.6", "provider": "anthropic",
                             "content": "checked"}},
                {"type": "message", "timestamp": "2026-12-28T00:00:05Z",
                 "message": {"role": "assistant", "model": "Fable 5.2", "provider": "anthropic",
                             "content": "done"}},
            ]
            src = tmp / "session.jsonl"
            raw = ("\n".join(json.dumps(x, ensure_ascii=False) for x in lines) + "\n").encode("utf-8")
            src.write_bytes(raw)
            out = tmp / "docs/evidence/gates/1/sess-abc.json"
            proc = subprocess.run(
                [sys.executable, "-I", str(TOOLS / "gate.py"), "session-record", str(src),
                 "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            doc = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(doc["session"], "sess-abc")
            self.assertEqual(doc["models"], {"Opus 5.6": 2, "Fable 5.2": 1})
            self.assertEqual(doc["start"], "2026-12-28T00:00:00Z")
            self.assertEqual(doc["end"], "2026-12-28T00:00:05Z")
            self.assertIn("P15-X01", doc["cards"])
            self.assertIn("P15-X02", doc["cards"])
            self.assertEqual(doc["commit"], self.SHA)
            self.assertEqual(doc["sha256"], hashlib.sha256(raw).hexdigest())
        cases = ["missing-file", "model-mismatch", "cards-mismatch", "commit-mismatch",
                 "session-mismatch"]
        for label in cases:
            with self.subTest(session_record=label), tempfile.TemporaryDirectory() as tmp:
                info = self._build_stage(tmp, "1")
                root = info["root"]
                ev = root / "docs/evidence/gates/1"
                review_path = root / "docs/gates/1-review-1.md"
                review = review_path.read_text(encoding="utf-8")
                if label == "missing-file":
                    (ev / "s2.json").unlink()
                elif label == "model-mismatch":
                    doc = json.loads((ev / "s1.json").read_text(encoding="utf-8"))
                    doc["models"] = {"Fable 5.2": 1}
                    (ev / "s1.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
                elif label == "cards-mismatch":
                    review = review.replace("Cards: ", "Cards: P15-Z8 ", 1)
                    review_path.write_text(review, encoding="utf-8")
                elif label == "commit-mismatch":
                    doc = json.loads((ev / "s3.json").read_text(encoding="utf-8"))
                    doc["commit"] = self.OTHER
                    (ev / "s3.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
                elif label == "session-mismatch":
                    doc = json.loads((ev / "s1.json").read_text(encoding="utf-8"))
                    doc["session"] = "other"
                    (ev / "s1.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
                proc = self._run_stage(info, "1")
                self.assertEqual(proc.returncode, 1, label + ": " + self._out(proc))
                self.assertIn("step 8:", self._out(proc), label + ": " + self._out(proc))

    def test_a_b_judge_uses_stage5_and_has_no_finish(self):
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "A")
            d = info["stage_dir"]
            self._write_json(d / "finish-A.json", {
                "commit": self.SHA, "run": 110, "result": "fail",
                "runs": ["fail", "fail", "fail"], "message": "not run for A"})
            self._write_json(d / "step9-fake.meta.json", {
                "commit": self.SHA, "run": 9001, "step": 9,
                "start": "2026-12-28T00:00:00Z", "end": "2026-12-28T00:00:01Z",
                "exit_code": 1, "command": "fake", "raw": "step9-fake.raw.log"})
            self._write_json(d / "step9-fake.raw.log", "fake model: 0/3\n")
            proc = self._run_stage(info, "A")
            self.assertEqual(proc.returncode, 0, self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "A")
            p = info["stage_dir"] / "judge-all.json"
            doc = json.loads(p.read_text(encoding="utf-8"))
            doc["stage"] = "1"
            self._write_json(p, doc)
            proc = self._run_stage(info, "A")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("result is for another batch", self._out(proc))

    def test_fin_run_pass_recognizes_fake_model_fraction(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        self.assertTrue(g["fin_run_pass"]("fake model: 3/3\n"))
        self.assertFalse(g["fin_run_pass"]("fake model: 2/3\n"))
        self.assertFalse(g["fin_run_pass"]("fake model: 0/3\n"))

    def test_bad_acceptance_utf8_named(self):
        g = runpy.run_path(str(TOOLS / "gate.py"))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._build_stage(tmp, "1")
            path = info["root"] / "docs/gates/1-review-1.md"
            path.write_bytes(b"\xff\xfeCommit: bad\n")
            self.assertIn("bad acceptance file 1-review-1.md: not utf-8",
                          g["_review_file_errors"](path))
            proc = self._run_stage(info, "1")
            self.assertEqual(proc.returncode, 1, self._out(proc))
            self.assertIn("bad acceptance file 1-review-1.md: not utf-8", self._out(proc))
        with tempfile.TemporaryDirectory() as tmp:
            info = self._setup_release(tmp)
            path = info["root"] / "docs/gates/1-review-1.md"
            path.write_bytes(b"\xff\xfeCommit: bad\n")
            rc, out = self._run_release(info, "v0.2.0", info["tag"])
            self.assertNotEqual(rc, 0, out)
            self.assertIn("bad acceptance file 1-review-1.md: not utf-8", out)

    def test_selftest_covers_every_gate_class(self):
        source = (TOOLS / "tests" / "test_checks.py").read_text(encoding="utf-8")
        found = set()
        blocks = re.findall(r"(?ms)^class (\w+).*?(?=^class |^def |\Z)", source)
        for m in re.finditer(r"(?ms)^class (\w+).*?(?=^class |^def |\Z)", source):
            body = m.group(0)
            if ("gate_module()" in body.replace("def gate_module():", "")
                    or 'str(TOOLS / "gate.py")' in body):
                found.add(m.group(1))
        g = runpy.run_path(str(TOOLS / "gate.py"))
        self.assertEqual(found, set(g["GATE_SELFTEST_CLASSES"]))
        self.assertEqual(len(found), 4)

    def test_gate_py_budget_top_level_imports_and_due_scenes(self):
        import ast
        source = (TOOLS / "gate.py").read_text(encoding="utf-8")
        self.assertLessEqual(len(source.splitlines()), 4948)
        self.assertNotRegex(source, r"(?m)^\s+(?:import\s|from\s+\S+\s+import\s)")
        tree = ast.parse(source)
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for sub in ast.walk(node):
                    self.assertNotIsInstance(sub, (ast.Import, ast.ImportFrom),
                                             f"import inside {node.name}")
        for mod in ("import datetime", "import importlib.util", "import io", "import zipfile"):
            self.assertIn(mod, source)
        self.assertIn("def _acceptance_errors(", source)
        self.assertNotIn("def _issue_info(", source)
        self.assertNotIn("finish_metas", source)
        g = runpy.run_path(str(TOOLS / "gate.py"))
        info = g["_scene_due_cases"](str(TOOLS.parent), "A")
        self.assertEqual(g["_due_scenes"](str(TOOLS.parent), "A"), info["scene_ids"])

    def test_each_batch_full_pass_and_each_step_break_is_red(self):
        breaks = [
            (1, "linux.json"),
            (2, "drill.json"),
            (3, "usability.json"),
            (4, "audit.json"),
            (5, "coverage.json"),
            (6, "mutants.json"),
            (7, "perf.json"),
            (8, "REVIEW"),
            (9, "judge-all.json"),
        ]
        for stage in ("1", "2A", "2B", "3", "4"):
            with self.subTest(stage=stage), tempfile.TemporaryDirectory() as tmp:
                info = self._build_stage(tmp, stage)
                proc = self._run_stage(info, stage)
                self.assertEqual(proc.returncode, 0, self._out(proc))
            for step, target in breaks:
                with self.subTest(stage=stage, step=step), tempfile.TemporaryDirectory() as tmp:
                    info = self._build_stage(tmp, stage)
                    if target == "REVIEW":
                        (info["root"] / f"docs/gates/{stage}-review-1.md").unlink()
                    else:
                        (info["stage_dir"] / target).unlink()
                    proc = self._run_stage(info, stage)
                    self.assertEqual(proc.returncode, 1, f"step {step}: {self._out(proc)}")


class X45FixForwardChecks(unittest.TestCase):

    def test_key_mutants_reads_outcomes_counts_and_unviable_names(self):
        b = break_module()
        self.assertIn("key_mutants_errors", b)
        def item(name, summary, error=None):
            return {"scenario": {"Mutant": {"name": name}}, "summary": summary,
                    "log_path": "", "error": error or ""}
        changed = {"crates/a/src/x.rs": [1]}
        head = "h" * 40
        outcomes = {"outcomes": [item("m1", "CaughtMutant")] + [
            item(f"u{i}", "Unviable", "compile fail") for i in range(1, 10)]}
        self.assertTrue(b["key_mutants_errors"]({}, {"a": outcomes}, changed, head))
        good = {"unviable": [{"name": f"u{i}", "reason": "compile fail"} for i in range(1, 10)]}
        self.assertEqual(b["key_mutants_errors"](good, {"a": outcomes}, changed, head), [])
        short = {"unviable": good["unviable"][:8]}
        self.assertTrue(b["key_mutants_errors"](short, {"a": outcomes}, changed, head))
        extra = {"unviable": good["unviable"] + [{"name": "u99", "reason": "compile fail"}]}
        self.assertTrue(b["key_mutants_errors"](extra, {"a": outcomes}, changed, head))
        all_unviable = {"outcomes": [item("u1", "Unviable", "compile fail")]}
        self.assertTrue(b["key_mutants_errors"](good, {"a": all_unviable}, changed, head))
        missed = {"outcomes": [item("m1", "CaughtMutant"), item("m2", "MissedMutant")]}
        self.assertTrue(b["key_mutants_errors"]({}, {"a": missed}, changed, head))
        timeout = {"outcomes": [item("m1", "CaughtMutant"), item("m2", "Timeout")]}
        self.assertTrue(b["key_mutants_errors"]({}, {"a": timeout}, changed, head))
        self.assertTrue(b["key_mutants_errors"]({}, {"a": None}, changed, head))

    def test_key_mutants_real_outcomes_format_and_per_package_unviable(self):
        b = break_module()
        self.assertIn("_mutants_parse", b)
        self.assertIn("key_mutants_errors", b)
        def real(name, summary, log=""):
            return {"scenario": {"Mutant": {"name": name}}, "summary": summary, "log_path": log}
        outcomes = {
            "a": {"outcomes": [{"scenario": "Baseline", "summary": "Success"},
                                real("m1", "CaughtMutant"), real("u1", "Unviable", "log/u1.log"),
                                real("u2", "Unviable", "log/u2.log")]},
            "b": {"outcomes": [{"scenario": "Baseline", "summary": "Success"},
                                real("n1", "CaughtMutant"), real("v1", "Unviable", "log/v1.log")]},
        }
        changed = {"crates/a/src/x.rs": [1], "crates/b/src/y.rs": [2]}
        head = "h" * 40
        good = {"unviable": {
            "a": [{"name": "u1", "reason": "compile fail"}, {"name": "u2", "reason": "compile fail"}],
            "b": [{"name": "v1", "reason": "compile fail"}]}}
        self.assertEqual(b["key_mutants_errors"](good, outcomes, changed, head), [])
        self.assertTrue(b["key_mutants_errors"]({"unviable": {"a": good["unviable"]["a"]}}, outcomes, changed, head))
        global_list = {"unviable": good["unviable"]["a"] + good["unviable"]["b"]}
        self.assertTrue(b["key_mutants_errors"](global_list, outcomes, changed, head))
        empty = {"unviable": {"a": [], "b": []}}
        self.assertTrue(b["key_mutants_errors"](empty, outcomes, changed, head))
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "mutants.out/log/u1.log", "error[E0425]: cannot find value `x`\n")
            parsed, entries, err = b["_mutants_parse"]({"outcomes": [real("u1", "Unviable", "log/u1.log")]}, tmp)
            self.assertEqual(err, "")
            self.assertEqual(parsed[3], 1)
            self.assertIn("E0425", entries[0][1])

    def test_key_mutants_uses_exit_code_and_zero_enum_without_outcomes(self):
        b = break_module()
        self.assertIn("_mutants_run_data", b)
        def run_data(*args):
            try:
                return b["_mutants_run_data"](*args)
            except TypeError:
                return None, "签名不对"
        with tempfile.TemporaryDirectory() as tmp:
            d, err = run_data(tmp, 0, False, "")
            self.assertTrue(err)
            d, err = run_data(tmp, 0, False, "No mutants to filter\n")
            self.assertEqual(err, "")
            self.assertEqual(d, {"outcomes": []})
            d, err = run_data(tmp, 0, False, "all good\n")
            self.assertTrue(err)
            d, err = run_data(tmp, 4, False, "No mutants to filter")
            self.assertTrue(err)
            write(tmp, "mutants.out/outcomes.json", json.dumps({"outcomes": [{"scenario": "Baseline", "summary": "Success"}]}))
            d, err = run_data(tmp, 4, False, "")
            self.assertTrue(err)
            d, err = run_data(tmp, 0, True, "")
            self.assertTrue(err)


    def test_mutants_rejects_fake_formats_and_bad_counts(self):
        b = break_module()
        real = {"outcomes": [{"scenario": {"Mutant": {"name": "m1"}}, "summary": "CaughtMutant"}]}
        self.assertTrue(b["_mutants_parse"]([{"name": "m1", "summary": "CaughtMutant"}])[2])
        self.assertTrue(b["_mutants_parse"]({"caught": 1, "missed": 0, "timeout": 0, "unviable": 0})[2])
        self.assertEqual(b["_mutants_parse"](real)[2], "")
        bad = json.loads(json.dumps(real)); bad["caught"] = -1
        self.assertTrue(b["_mutants_parse"](bad)[2])
        bad = json.loads(json.dumps(real)); bad["caught"] = "1"
        self.assertTrue(b["_mutants_parse"](bad)[2])
        bad = json.loads(json.dumps(real)); bad["caught"] = 2
        self.assertTrue(b["_mutants_parse"](bad)[2])
        bad = {"outcomes": [{"scenario": {"Mutant": {"name": "m1"}}, "summary": "Failure"}]}
        self.assertTrue(b["_mutants_parse"](bad)[2])
        bad = json.loads(json.dumps(real)); bad["total_mutants"] = 2
        self.assertTrue(b["_mutants_parse"](bad)[2])

    def test_mutants_unviable_names_unique_and_nonempty(self):
        b = break_module()
        def item(name):
            return {"scenario": {"Mutant": {"name": name}}, "summary": "Unviable"}
        data = {"outcomes": [{"scenario": {"Mutant": {"name": "m1"}}, "summary": "CaughtMutant"},
                             item("u1"), item("u1")], "unviable": 2, "caught": 1}
        changed = {"crates/a/src/x.rs": [1]}
        manifest = {"unviable": [{"name": "u1", "reason": "compile fail"}]}
        self.assertTrue(b["key_mutants_errors"](manifest, {"a": data}, changed, "h" * 40))
        data2 = {"outcomes": [{"scenario": {"Mutant": {"name": "m1"}}, "summary": "CaughtMutant"},
                              item("")], "unviable": 1, "caught": 1}
        self.assertTrue(b["key_mutants_errors"]({"unviable": []}, {"a": data2}, changed, "h" * 40))

    def test_provenance_keeps_secret_syntax_inside_run_scripts(self):
        g = gate_module()
        root = TOOLS.parent
        nightly = (root / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        release = (root / ".github/workflows/release.yml").read_text(encoding="utf-8")
        old = "      - name: doc tests\n        run: cargo test --workspace --doc --locked"
        steps = [
            "      - name: hash in url\n        run: curl https://x.test/cb#${{ secrets.TOKEN }}",
            "      - name: hash in shell expansion\n        run: echo ${GITHUB_REF#refs/heads/} ${{ secrets.TOKEN }}",
            "      - name: comment line in script\n        run: |\n          # ${{ secrets.TOKEN }}\n          echo ok",
        ]
        for extra in steps:
            bad = nightly.replace(old, old + "\n" + extra, 1)
            self.assertNotEqual(bad, nightly)
            self.assertTrue(g["provenance_errors"](bad, release), extra)
            self.assertTrue(g["secrets_reachable"](bad, "refs/heads/main", False), extra)

    def test_targeted_cmd_isolated_single_multi_missing(self):
        b = break_module()
        cmd = "python3 -I tools/tests/test_checks.py && python3 -I tools/plan.py check"
        try:
            one = b["_targeted_cmd"](str(TOOLS.parent), cmd, ["no_first_failure_stop"], isolated=True)
            two = b["_targeted_cmd"](str(TOOLS.parent), cmd,
                                     ["no_first_failure_stop", "mutants_parallel_with_test"], isolated=True)
            missing = b["_targeted_cmd"](str(TOOLS.parent), cmd, ["no_such_case_xyz"], isolated=True)
        except TypeError:
            one = two = missing = None
        self.assertEqual(one, "python3 -I tools/tests/test_checks.py GateAndBreakChecks.test_no_first_failure_stop")
        self.assertEqual(two, "python3 -I tools/tests/test_checks.py "
                              "GateAndBreakChecks.test_no_first_failure_stop "
                              "GateAndBreakChecks.test_mutants_parallel_with_test")
        self.assertEqual(missing, cmd)

    def test_run_round_isolated_targeted_and_full_baseline_after(self):
        b = break_module()
        def build(tmp, fail_second):
            root = pathlib.Path(tmp) / "r"
            root.mkdir()
            git_repo(str(root), "init", "-b", "main")
            write(root, "docs/tasks/cards.json", json.dumps({"tasks": [{
                "id": "P1-X77", "owns": ["product.py", "product2.py"],
                "cases": [{"name": "x", "kind": "err"}],
                "green_cmd": "python3 -I tools/tests/test_check.py && python3 -I tools/log_full.py"}]}, ensure_ascii=False))
            write(root, "docs/tasks/_p15-challenges.json", json.dumps({"challenges": {
                "P1-X77": [{"kind": "reference", "when": "pr", "catches": "x"}]}}))
            write(root, "product.py", 'VALUE = "ok"\n')
            write(root, "product2.py", 'OK = True\n')
            write(root, "tools/tests/test_check.py", (
                "import pathlib, unittest\n"
                "class T(unittest.TestCase):\n"
                "    def test_x(self):\n"
                "        p = pathlib.Path('product.py').read_text()\n"
                "        self.assertIn('VALUE = \"ok\"', p, 'product must say ok')\n"
                "        q = pathlib.Path('product2.py').read_text()\n"
                "        self.assertIn('OK = True', q, 'product2 must say ok')\n"
                "unittest.main()\n"))
            log_path = pathlib.Path(tmp) / "full.log"
            write(root, "tools/log_full.py",
                  "import pathlib, sys\n"
                  f"p = pathlib.Path({str(log_path)!r})\n"
                  "n = len(p.read_text().splitlines()) if p.exists() else 0\n"
                  "with p.open('a') as f:\n    f.write('full\\n')\n"
                  "if n >= 1 and pathlib.Path('fail_second').exists():\n    sys.exit(1)\n")
            if fail_second:
                write(root, "fail_second", "1\n")
            git_repo(str(root), "add", ".")
            git_repo(str(root), "commit", "-m", "base")
            base = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
            write(root, "feature.txt", "new\n")
            git_repo(str(root), "add", "feature.txt")
            git_repo(str(root), "commit", "-m", "head")
            head = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
            p1 = ("--- a/product.py\n+++ b/product.py\n@@ -1 +1 @@\n"
                  "-VALUE = \"ok\"\n+VALUE = \"bad\"\n")
            p2 = ("--- a/product2.py\n+++ b/product2.py\n@@ -1 +1 @@\n"
                  "-OK = True\n+OK = False\n")
            rej = p1.replace("bad", "worse")
            check_json = {
                "card": "P1-X77", "base": base, "head": head,
                "patches": [
                    {"id": "p1", "file": "product.py", "line": 1, "cases": ["x"],
                     "assertion": "product must say ok", "patch": "chk/p1.patch"},
                    {"id": "p2", "file": "product2.py", "line": 1, "cases": ["x"],
                     "assertion": "product2 must say ok", "patch": "chk/p2.patch"},
                    {"id": "rej", "file": "product.py", "line": 1, "reject": True, "cases": ["x"],
                     "assertion": "product must say ok", "patch": "chk/rej.patch"},
                ],
                "challenges": [{"id": "ch1", "when": "pr", "catches": "x", "cases": ["x"],
                                "script": "chk/ch1.sh", "bad": "chk/bad.patch",
                                "red_says": "challenge red"}],
            }
            bad = ("--- a/product.py\n+++ b/product.py\n@@ -1 +1 @@\n"
                   "-VALUE = \"ok\"\n+VALUE = \"challenge_bad\"\n")
            script = ("#!/usr/bin/env bash\n"
                      "if grep -q 'VALUE = \"challenge_bad\"' product.py; then echo 'challenge red'; exit 1; fi\n"
                      "echo ok\n"
                      "echo 'did 1 checks'\n")
            write(root, "check.json", json.dumps(check_json))
            write(root, "chk/p1.patch", p1)
            write(root, "chk/p2.patch", p2)
            write(root, "chk/rej.patch", rej)
            write(root, "chk/bad.patch", bad)
            write(root, "chk/ch1.sh", script)
            git_repo(str(root), "checkout", "-b", "check/P1-X77")
            git_repo(str(root), "add", ".")
            git_repo(str(root), "commit", "-m", "check")
            check = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
            outcomes = pathlib.Path(tmp) / "out.json"
            errors = b["run_round"](str(root), "P1-X77", base, head, check, str(outcomes))
            data = json.loads(outcomes.read_text(encoding="utf-8"))
            return errors, data, pathlib.Path(tmp) / "full.log", data.get("baseline_after", {})
        with tempfile.TemporaryDirectory() as tmp:
            errors, data, log_path, after = build(tmp, fail_second=False)
            self.assertEqual(errors, [])
            self.assertEqual(after.get("status"), "ok")
            self.assertEqual(len(log_path.read_text(encoding="utf-8").splitlines()), 2)
        with tempfile.TemporaryDirectory() as tmp:
            errors, data, log_path, after = build(tmp, fail_second=True)
            self.assertTrue(errors)
            self.assertEqual(after.get("status"), "fail")
            self.assertEqual(len(log_path.read_text(encoding="utf-8").splitlines()), 2)

    def test_run_contains_only_single_line_run(self):
        g = gate_module()
        needle = "cargo nextest run --workspace --all-targets"
        self.assertTrue(g["_run_contains"](["      - run: cargo nextest run --workspace --all-targets --locked --no-tests=fail"], needle))
        self.assertFalse(g["_run_contains"](["      - run: |", "          cargo nextest run --workspace --all-targets --locked"], needle))
        self.assertFalse(g["_run_contains"](["      - run: |", "          cat <<EOF", "cargo nextest run --workspace --all-targets", "EOF"], needle))
        self.assertFalse(g["_run_contains"](["      - run: echo cargo nextest run --workspace --all-targets"], needle))

    def test_provenance_matrix_axis_only_from_strategy_matrix(self):
        g = gate_module()
        release = (TOOLS.parent / ".github/workflows/release.yml").read_text(encoding="utf-8")
        head = ("name: nightly\non: workflow_dispatch\njobs:\n  explore:\n"
                "    strategy:\n      matrix:\n        os: [ubuntu-24.04]\n"
                "    runs-on: ${{ matrix.os }}\n    env:\n      os: [macos-15, windows-2025]\n"
                "    steps:\n      - run: cargo nextest run --workspace --all-targets\n")
        self.assertTrue(g["provenance_errors"](head, release))
        good = ("name: nightly\non: workflow_dispatch\njobs:\n  explore:\n"
                "    strategy:\n      matrix:\n        os:\n          - ubuntu-24.04\n"
                "          - macos-15\n          - windows-2025\n"
                "    runs-on: ${{ matrix.os }}\n    steps:\n"
                "      - run: cargo nextest run --workspace --all-targets\n")
        self.assertEqual(g["provenance_errors"](good, release), [])
        excluded = good.replace("          - windows-2025\n",
                                "          - windows-2025\n        exclude:\n          - os: windows-2025\n")
        self.assertTrue(g["provenance_errors"](excluded, release))

    def test_targeted_cmd_isolated_drops_prefix_too(self):
        b = break_module()
        cmd = ("python3 -I tools/tests/test_outer.py && "
               "python3 -I tools/tests/test_checks.py && python3 -I tools/plan.py check")
        try:
            got = b["_targeted_cmd"](str(TOOLS.parent), cmd, ["no_first_failure_stop"], isolated=True)
        except TypeError:
            got = None
        self.assertEqual(got, "python3 -I tools/tests/test_checks.py GateAndBreakChecks.test_no_first_failure_stop")

    def test_nested_j_row_prefers_real_directory_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "crates/agent-runtime/Cargo.toml",
                  '[package]\nname = "agent-runtime"\n[[test]]\nname = "testkit_selfcheck"\n')
            write(tmp, "crates/agent-runtime/tests/testkit/main.rs", "mod chaos;\n")
            write(tmp, "crates/agent-runtime/tests/testkit/chaos.rs", "fn t1() {}\n")
            write(tmp, "crates/agent-runtime/tests/testkit_selfcheck.rs", "mod testkit;\n")
            write(tmp, "docs/04-spec/13-invariants.md",
                  "| J1 | x | `crates/agent-runtime/tests/testkit/chaos.rs` · `t1` | y |\n")
            write(tmp, "tools/required_tests.txt", "")
            junit = pathlib.Path(tmp) / "junit.xml"
            junit.write_text('<testsuites><testsuite name="s">'
                             '<testcase classname="agent-runtime::testkit_selfcheck" name="chaos::t1"/>'
                             '</testsuite></testsuites>', encoding="utf-8")
            r = subprocess.run([sys.executable, "-I", str(TOOLS / "check_required_tests.py"),
                                str(junit), "--root", tmp], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_zero_enumeration_is_per_package(self):
        b = break_module()
        self.assertIn("key_mutants_errors", b)
        head = "h" * 40
        changed = {"crates/a/src/x.rs": [1], "crates/b/src/y.rs": [2]}
        def rec(path):
            return {"head": head, "diff_paths": [path],
                    "exclusions": [{"path": path, "reason": "nothing mutable"}],
                    "digest": hashlib.sha256(path.encode()).hexdigest()}
        outcomes = {"a": {"outcomes": []}, "b": {"outcomes": []}}
        good = {"zero_enumeration": {"a": rec("crates/a/src/x.rs"), "b": rec("crates/b/src/y.rs")}}
        self.assertEqual(b["key_mutants_errors"](good, outcomes, changed, head), [])
        missing = {"zero_enumeration": {"a": rec("crates/a/src/x.rs")}}
        self.assertTrue(b["key_mutants_errors"](missing, outcomes, changed, head))
        extra = {"zero_enumeration": dict(good["zero_enumeration"], c=rec("crates/c/src/z.rs"))}
        self.assertTrue(b["key_mutants_errors"](extra, outcomes, changed, head))
        wrong = {"zero_enumeration": dict(good["zero_enumeration"], b=rec("crates/a/src/x.rs"))}
        self.assertTrue(b["key_mutants_errors"](wrong, outcomes, changed, head))

    def test_provenance_ignores_yaml_comments_and_checks_real_fields(self):
        g = gate_module()
        release = (TOOLS.parent / ".github/workflows/release.yml").read_text(encoding="utf-8")
        bad = ("name: nightly\non: workflow_dispatch\njobs:\n  test:\n"
               "    runs-on: ubuntu-24.04\n    steps:\n"
               "      # macos-15 windows-2025\n"
               "      # run: cargo nextest run --workspace --all-targets\n"
               "      - run: echo hi\n")
        self.assertTrue(g["provenance_errors"](bad, release))
        comment_platforms = ("name: nightly\non: workflow_dispatch\njobs:\n  test:\n"
                             "    strategy:\n      matrix:\n        os: [ubuntu-24.04]\n"
                             "    runs-on: ${{ matrix.os }}\n    steps:\n"
                             "      # macos-15 windows-2025\n"
                             "      - run: cargo nextest run --workspace --all-targets\n")
        self.assertTrue(g["provenance_errors"](comment_platforms, release))
        run_comment = ("name: nightly\non: workflow_dispatch\njobs:\n  test:\n"
                       "    strategy:\n      matrix:\n        os: [ubuntu-24.04, macos-15, windows-2025]\n"
                       "    runs-on: ${{ matrix.os }}\n    steps:\n"
                       "      # run: cargo nextest run --workspace --all-targets\n"
                       "      - run: echo hi\n")
        self.assertTrue(g["provenance_errors"](run_comment, release))

    def test_docs_parity_wording_matches_disabled_command(self):
        text = (TOOLS.parent / "docs/04-spec/16-ci-and-gates.md").read_text(encoding="utf-8")
        self.assertIn("还没接上真实记录", text)
        self.assertIn("compare_exports 尚未接入", text)

    def test_nightly_resource_shim_resolves_interpreter_once(self):
        text = (TOOLS.parent / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        self.assertIn("python=$(command -v python3 || command -v python)", text)
        self.assertIn('"$python" -c', text)

    def test_nightly_top_level_env_secret_is_red(self):
        g = gate_module()
        root = TOOLS.parent
        nightly = (root / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        release = (root / ".github/workflows/release.yml").read_text(encoding="utf-8")
        bad = nightly.replace("env:\n  CARGO_TERM_COLOR: never\n",
                              "env:\n  CARGO_TERM_COLOR: never\n  TOKEN: ${{ secrets.TOKEN }}\n", 1)
        self.assertNotEqual(bad, nightly)
        self.assertTrue(g["provenance_errors"](bad, release))
        self.assertTrue(g["secrets_reachable"](bad, "refs/heads/main", False))

    def test_nightly_weird_job_names_are_red(self):
        g = gate_module()
        root = TOOLS.parent
        nightly = (root / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        release = (root / ".github/workflows/release.yml").read_text(encoding="utf-8")
        for extra in (
            "\n  leaky_job:\n    if: ${{ vars.NIGHTLY_LIVE == 'true' }}\n    runs-on: ubuntu-24.04\n    steps:\n      - run: true\n",
            "\n  LeakyJob:\n    runs-on: ubuntu-24.04\n    steps:\n      - run: true\n",
            "\n  leaky-job: # note\n    if: ${{ vars.NIGHTLY_LIVE == 'true' }}\n    runs-on: ubuntu-24.04\n    steps:\n      - run: true\n",
        ):
            self.assertTrue(g["provenance_errors"](nightly + extra, release), extra)
        leak = ("\n  leaky_job:\n    if: ${{ vars.NIGHTLY_LIVE == 'true' }}\n"
                "    runs-on: ubuntu-24.04\n    steps:\n      - env:\n"
                "          TOKEN: ${{ secrets.TOKEN }}\n        run: true\n")
        found = g["secrets_reachable"](nightly + leak, "refs/heads/main", True)
        self.assertTrue(any(x.get("job") == "leaky_job" for x in found), found)

    def test_nightly_bracket_secret_syntax_is_red(self):
        g = gate_module()
        root = TOOLS.parent
        nightly = (root / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        release = (root / ".github/workflows/release.yml").read_text(encoding="utf-8")
        old = "      - name: doc tests\n        run: cargo test --workspace --doc --locked"
        new = (old + "\n      - name: leak\n"
                    "        run: echo \"${{ secrets['TOKEN'] }}\"")
        bad = nightly.replace(old, new, 1)
        self.assertNotEqual(bad, nightly)
        self.assertTrue(g["provenance_errors"](bad, release))
        self.assertTrue(g["secrets_reachable"](bad, "refs/heads/main", False))

    def test_nightly_whole_secrets_forms_are_red(self):
        g = gate_module()
        root = TOOLS.parent
        nightly = (root / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        release = (root / ".github/workflows/release.yml").read_text(encoding="utf-8")
        old = "      - name: doc tests\n        run: cargo test --workspace --doc --locked"
        bad_json = nightly.replace(old, old + "\n      - name: dump\n        run: echo ${{ toJSON(secrets) }}", 1)
        self.assertNotEqual(bad_json, nightly)
        self.assertTrue(g["provenance_errors"](bad_json, release))
        self.assertTrue(g["secrets_reachable"](bad_json, "refs/heads/main", False))
        bad_key = nightly + ("\n  reuse:\n    uses: ./.github/workflows/reuse.yml\n"
                             "    secrets: ${{ secrets }}\n")
        self.assertTrue(g["provenance_errors"](bad_key, release))
        self.assertTrue(g["secrets_reachable"](bad_key, "refs/heads/main", False))

    def test_required_tests_resolves_declared_cargo_test_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "crates/agent-runtime/Cargo.toml",
                  '[package]\nname = "agent-runtime"\n[[test]]\nname = "testkit_selfcheck"\n')
            write(tmp, "crates/agent-runtime/tests/testkit/main.rs", "mod chaos;\n")
            write(tmp, "crates/agent-runtime/tests/testkit/chaos.rs", "fn t1() {}\n")
            write(tmp, "crates/agent-runtime/tests/testkit_selfcheck.rs", "\n")
            write(tmp, "docs/04-spec/13-invariants.md",
                  "| J1 | x | `crates/agent-runtime/tests/testkit/chaos.rs` · `t1` | y |\n")
            write(tmp, "crates/agent-runtime/tests/testkit/chaos.rs", "fn t1() {}\n")
            write(tmp, "tools/required_tests.txt", "")
            junit = pathlib.Path(tmp) / "junit.xml"
            junit.write_text('<testsuites><testsuite name="s">'
                             '<testcase classname="agent-runtime::testkit" name="chaos::t1"/>'
                             '</testsuite></testsuites>', encoding="utf-8")
            r = subprocess.run([sys.executable, "-I", str(TOOLS / "check_required_tests.py"),
                                str(junit), "--root", tmp], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            junit.write_text('<testsuites><testsuite name="s">'
                             '<testcase classname="agent-runtime::testkit_selfcheck" name="chaos::t1"/>'
                             '</testsuite></testsuites>', encoding="utf-8")
            r = subprocess.run([sys.executable, "-I", str(TOOLS / "check_required_tests.py"),
                                str(junit), "--root", tmp], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_required_tests_uses_explicit_cargo_target_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "crates/agent-runtime/Cargo.toml",
                  '[package]\nname = "agent-runtime"\n[[test]]\nname = "custom"\npath = "tests/alt/main.rs"\n')
            write(tmp, "crates/agent-runtime/tests/alt/main.rs", "mod run;\n")
            write(tmp, "crates/agent-runtime/tests/alt/run.rs", "fn t1() {}\n")
            write(tmp, "docs/04-spec/13-invariants.md",
                  "| J1 | x | `crates/agent-runtime/tests/alt/run.rs` · `t1` | y |\n")
            write(tmp, "tools/required_tests.txt", "")
            junit = pathlib.Path(tmp) / "junit.xml"
            junit.write_text('<testsuites><testsuite name="s">'
                             '<testcase classname="agent-runtime::custom" name="run::t1"/>'
                             '</testsuite></testsuites>', encoding="utf-8")
            r = subprocess.run([sys.executable, "-I", str(TOOLS / "check_required_tests.py"),
                                str(junit), "--root", tmp], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            junit.write_text('<testsuites><testsuite name="s">'
                             '<testcase classname="agent-runtime::alt" name="run::t1"/>'
                             '</testsuite></testsuites>', encoding="utf-8")
            r = subprocess.run([sys.executable, "-I", str(TOOLS / "check_required_tests.py"),
                                str(junit), "--root", tmp], capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)


# 第 0 批复核分支里真实用过的挑战脚本原文，离线留样，CI 不再拉 origin/check/*。
# 来源分支与提交号见每段上方的注释。
REAL_CHECK_SCRIPTS = {
    # origin/check/P15-D27@70ee1dbe5761d0da4ad690c32268f713bf8457f6:check/P15-D27/challenges/ch_hidden_20lines.sh
    "check/P15-D27/challenges/ch_hidden_20lines.sh": (
        '#!/usr/bin/env bash\n'
        'set -euo pipefail\n'
        'python3 -I tools/tests/test_checks.py P15D27TrialChecks.test_fallback_line_editor_is_tried_the_same_way >/dev/null\n'
        "grep -q 'use_bracketed_paste(true)' tools/trial/line/src/main.rs\n"
        'echo "hidden challenge fixture checked"\n'
    ),
    # origin/check/P15-D27@70ee1dbe5761d0da4ad690c32268f713bf8457f6:check/P15-D27/challenges/ch_cut_10bytes.sh
    "check/P15-D27/challenges/ch_cut_10bytes.sh": (
        '#!/usr/bin/env bash\n'
        'set -euo pipefail\n'
        'python3 -I tools/tests/test_checks.py P15D27TrialChecks.test_what_the_library_cannot_do_is_written_by_hand >/dev/null\n'
        "grep -q 'poll_write' tools/trial/mcp/src/main.rs\n"
        'echo "fault challenge fixture checked"\n'
    ),
    # origin/check/P1-X47@606d9891ba038042fee99dde612e6aabffdaa609:check/P1-X47/challenges/run_ch05.sh
    "check/P1-X47/challenges/run_ch05.sh": (
        '#!/bin/sh\n'
        'set -eu\n'
        'python3 -I evals/audit.py --selftest\n'
    ),
    # origin/check/P1-X47@606d9891ba038042fee99dde612e6aabffdaa609:check/P1-X47/challenges/run_ch02.sh
    "check/P1-X47/challenges/run_ch02.sh": (
        '#!/bin/sh\n'
        'set -eu\n'
        'git show origin/check/P1-X47:check/P1-X47/challenges/ch02_cut_threads.rs > crates/agent-runtime/tests/challenge_cut_threads.rs\n'
        "trap 'rm -f crates/agent-runtime/tests/challenge_cut_threads.rs' EXIT\n"
        'cargo nextest run -p agent-runtime --features testkit --test challenge_cut_threads cut_counts_are_process_wide\n'
    ),
    # origin/check/P15-E01@96fab493b68ba35e4ea918e0a555104dc33ef0b5:check/P15-E01/challenges/ch_differential.sh
    "check/P15-E01/challenges/ch_differential.sh": (
        'TARGET=$(cargo metadata --format-version=1 --no-deps | python3 -c \'import json,sys; print(json.load(sys.stdin)["target_directory"])\')\n'
        'cargo build --quiet --locked -p agent-cli --bin openagent\n'
        'BIN="$TARGET/debug/openagent"\n'
        'if [ ! -x "$BIN" ]; then BIN="$BIN.exe"; fi\n'
        'python3 - "$BIN" <<\'PY\'\n'
        'import os, signal, subprocess, sys, time\n'
        'bin_path = sys.argv[1]\n'
        'codes = [0, 1, 2, 3, 7, 13, 42, 63, 64, 100, 127, 128, 129, 130, 143, 200, 234, 250, 254, 255]\n'
        'code_prog = "import sys; sys.exit(int(sys.argv[1]))"\n'
        'for c in codes:\n'
        '    direct = subprocess.run([sys.executable, "-c", code_prog, str(c)], capture_output=True)\n'
        '    wrapped = subprocess.run([bin_path, "__box-exec", "--", sys.executable, "-c", code_prog, str(c)], capture_output=True)\n'
        '    if (direct.returncode, direct.stdout, direct.stderr) != (wrapped.returncode, wrapped.stdout, wrapped.stderr):\n'
        '        raise SystemExit(f"exit {c} differs: direct={direct.returncode} wrapped={wrapped.returncode}")\n'
        'big = os.urandom(1024 * 1024)\n'
        'echo_prog = "import sys; data=sys.stdin.buffer.read(); sys.stdout.buffer.write(data); sys.stderr.write(\'e\')"\n'
        'direct = subprocess.run([sys.executable, "-c", echo_prog], input=big, capture_output=True)\n'
        'wrapped = subprocess.run([bin_path, "__box-exec", "--", sys.executable, "-c", echo_prog], input=big, capture_output=True)\n'
        'if (direct.returncode, direct.stdout, direct.stderr) != (wrapped.returncode, wrapped.stdout, wrapped.stderr) or wrapped.stdout != big:\n'
        '    raise SystemExit("1MB stdin/stdout/stderr differs")\n'
        'sleep_prog = "import time; time.sleep(30)"\n'
        'def run_and_term(cmd):\n'
        '    p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n'
        '    time.sleep(0.3)\n'
        '    p.send_signal(signal.SIGTERM)\n'
        '    try:\n'
        '        return p.wait(timeout=5)\n'
        '    except subprocess.TimeoutExpired:\n'
        '        p.kill()\n'
        '        p.wait()\n'
        '        raise SystemExit(f"did not die on SIGTERM: {cmd}")\n'
        'd_rc = run_and_term([sys.executable, "-c", sleep_prog])\n'
        'w_rc = run_and_term([bin_path, "__box-exec", "--", sys.executable, "-c", sleep_prog])\n'
        'if d_rc != w_rc or d_rc != -signal.SIGTERM:\n'
        '    raise SystemExit(f"signal differs: direct={d_rc} wrapped={w_rc}")\n'
        'print("differential ok: 20 exits, 1MB IO, SIGTERM", d_rc)\n'
        'PY\n'
    ),
}


class BreakScriptChallengeChecks(unittest.TestCase):
    def _materials(self, challenge):
        card = {"id": "P1-R77", "title": "x", "contract": {"reject": "reject it"}, "cases": [
            {"name": "a_pass", "kind": "err", "expect": "pass"},
            {"name": "b_fail", "kind": "err"},
            {"name": "c_reject", "kind": "err"},
        ]}
        challenges = [{"kind": "mutation", "when": "pr", "catches": "x"}]
        manifest = {
            "card": "P1-R77", "base": "b" * 40, "head": "h" * 40,
            "patches": [
                {"id": "p1", "file": "crates/a/src/a.rs", "line": 10, "cases": ["a_pass"],
                 "assertion": "a_pass assertion", "patch": "p1.patch"},
                {"id": "p2", "file": "crates/a/src/b.rs", "line": 20, "cases": ["b_fail"],
                 "assertion": "b_fail assertion", "patch": "p2.patch"},
                {"id": "rej", "file": "crates/a/src/c.rs", "line": 30, "reject": True, "cases": ["c_reject"],
                 "assertion": "c_reject assertion", "patch": "rej.patch"},
            ],
            "challenges": [{"id": "ch1", "when": "pr", "catches": "x", **challenge}],
        }
        return card, challenges, manifest

    def test_mutation_challenge_cases_script_exclusive_and_required_fields(self):
        b = break_module()
        good_script = {"patch": "ch1.patch", "assertion": "script assertion",
                       "script": "check/run.sh", "files": ["check/helper.py"]}
        self.assertEqual(b["verify_materials"](*self._materials(good_script)), [])
        good_cases = {"patch": "ch1.patch", "assertion": "a_fail assertion",
                      "cases": ["b_fail"], "passed": True, "exit": 0}
        self.assertEqual(b["verify_materials"](*self._materials(good_cases)), [])
        plain_cases = {"patch": "ch1.patch", "cases": ["b_fail"], "passed": True, "exit": 0}
        self.assertEqual(b["verify_materials"](*self._materials(plain_cases)), [])
        for label, payload in (
            ("both", {"patch": "ch1.patch", "assertion": "script assertion",
                      "cases": ["b_fail"], "script": "check/run.sh"}),
            ("neither", {"patch": "ch1.patch", "assertion": "script assertion"}),
            ("no_patch", {"assertion": "script assertion", "script": "check/run.sh"}),
            ("no_assertion", {"patch": "ch1.patch", "script": "check/run.sh"}),
        ):
            self.assertTrue(b["verify_materials"](*self._materials(payload)), label)

    def test_mutation_script_patch_scope_uses_product_owns(self):
        b = break_module()
        card = {"id": "P15-X02", "owns": ["crates/agent-runner/src/lib.rs"]}
        self.assertTrue(b["_is_mutation_patch_file"]("crates/agent-runner/src/lib.rs", card))
        self.assertFalse(b["_is_mutation_patch_file"]("README.md", card))
        self.assertFalse(b["_is_mutation_patch_file"]("crates/agent-runner/tests/t.rs", card))
        self.assertFalse(b["_is_mutation_patch_file"]("crates/agent-runtime/src/testkit/fake_clock.rs", card))
        tests_only = {"id": "P15-X59", "owns": ["tests/world/test_world.py"],
                      "tests": ["tests/world/test_world.py"]}
        self.assertTrue(b["_is_mutation_patch_file"]("crates/agent-runner/src/lib.rs", tests_only))
        for cid, fixture, allowed in (
            ("P15-X05", "evals/daily.json", True),
            ("P15-X40", "tests/joint/docker/web.Dockerfile", True),
            ("P15-X47", "tests/data/drill/packs/crm/pack.toml", False),
            ("P15-X50", "tests/scenarios/docker/server.Dockerfile", True),
        ):
            c = {"id": cid, "kind": "outer", "owns": [fixture]}
            self.assertEqual(b["_is_mutation_patch_file"](fixture, c), allowed, cid)
            self.assertTrue(b["_is_mutation_patch_file"]("crates/agent-runner/src/lib.rs", c), cid)
        for cid, owns in (
            ("P15-B39", ["docs/guide/start.md"]),
            ("P15-C47", ["docs/protocol/examples/node_mini.py", "docs/protocol/node.md"]),
            ("P15-D05", ["evals/score_choice.py", "evals/lines.toml"]),
            ("P15-D10", ["evals/score_memory.py"]),
        ):
            c = {"id": cid, "owns": owns}
            for path in owns:
                self.assertTrue(b["_is_mutation_patch_file"](path, c), (cid, path))
        edited = {"id": "P15-E01", "owns": ["crates/agent-cli/src/outside.rs"],
                  "edits": ["crates/agent-cli/src/main.rs"]}
        self.assertTrue(b["_is_mutation_patch_file"]("crates/agent-cli/src/main.rs", edited))
        gh_owned = {"id": "P15-X99", "owns": [".github/workflows/custom.yml"]}
        self.assertTrue(b["_is_mutation_patch_file"](".github/workflows/custom.yml", gh_owned))
        self.assertFalse(b["_is_mutation_patch_file"](".github/workflows/other.yml", gh_owned))
        test_only = {"id": "P15-S20", "kind": "tests",
                     "tests": ["crates/agent-gateway/tests/ui/test_walk.py"],
                     "edits": ["crates/agent-gateway/tests/ui/conftest.py"]}
        for path in ("crates/agent-gateway/ui/app.js",
                     "crates/agent-std/profiles/default.toml",
                     "crates/agent-std/prompts/system.md",
                     "packs/web/pack.toml", "install/install.sh",
                     "clients/js/openagent.js", "tools/inject.py", "tools/package.sh"):
            self.assertTrue(b["_is_mutation_patch_file"](path, test_only), path)
        for path in ("tools/required_tests.txt", "tools/rails_selftest.sh",
                     "tools/lane_sim/run.sh", "tools/check_paths.py", "tools/plan.py"):
            self.assertFalse(b["_is_mutation_patch_file"](path, test_only), path)

    def test_bad_patch_file_four_rules(self):
        b = break_module()
        cards = {}
        for path in sorted((TOOLS.parent / "docs" / "tasks").glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            tasks = data.get("tasks") if isinstance(data, dict) else None
            if isinstance(tasks, list):
                for card in tasks:
                    if isinstance(card, dict) and card.get("id"):
                        cards.setdefault(card["id"], card)
        for cid in ("P15-X27", "P15-M18"):
            card = cards[cid]
            self.assertTrue(b["_is_bad_patch_file"]("crates/agent-runner/src/lib.rs", card), cid)
            self.assertTrue(b["_is_bad_patch_file"]("crates/agent-std/src/lib.rs", card), cid)
            self.assertTrue(b["_is_bad_patch_file"]("crates/agent-cli/src/main.rs", card), cid)
        s20 = cards["P15-S20"]
        self.assertTrue(b["_is_bad_patch_file"]("crates/agent-gateway/ui/app.js", s20))
        self.assertTrue(b["_is_bad_patch_file"]("crates/agent-gateway/ui/panel/state.ts", s20))
        d36 = cards["P15-D36"]
        self.assertFalse(b["_is_bad_patch_file"]("tools/tests/test_checks.py", d36))
        self.assertFalse(b["_is_bad_patch_file"]("tools/check_paths.py", d36))
        self.assertTrue(b["_is_bad_patch_file"]("tools/trial/script/src/main.rs", d36))
        listing = {"id": "P15-T99", "kind": "tests",
                   "owns": ["tools/listed.py", "tests/data/demo/"],
                   "edits": ["crates/a/tests/a.rs"],
                   "tests": ["crates/a/tests/a.rs"],
                   "fixtures": ["tests/data/demo/", "evals/fixture.json"]}
        self.assertTrue(b["_is_bad_patch_file"]("tools/listed.py", listing))
        self.assertFalse(b["_is_bad_patch_file"]("tools/other.py", listing))
        self.assertFalse(b["_is_bad_patch_file"]("crates/a/tests/a.rs", listing))
        self.assertFalse(b["_is_bad_patch_file"]("tests/data/demo/a.json", listing))
        self.assertFalse(b["_is_bad_patch_file"]("evals/fixture.json", listing))
        for path in ("tools/listed.py", "evals/listed.json", "docs/guide/x.md",
                     ".github/workflows/x.yml"):
            c = {"id": "P15-T98", "owns": [path]}
            self.assertTrue(b["_is_bad_patch_file"](path, c), path)
            other = path.rsplit("/", 1)[0] + "/other.txt"
            self.assertFalse(b["_is_bad_patch_file"](other, c), path)
            self.assertFalse(b["_is_bad_patch_file"](path, {"id": "P15-T97"}), path)
        self.assertTrue(b["_is_bad_patch_file"]("packs/web/pack.toml", {"id": "P15-T97"}))
        self.assertTrue(b["_is_bad_patch_file"]("install/install.sh", {"id": "P15-T97"}))
        self.assertTrue(b["_is_bad_patch_file"]("clients/js/openagent.js", {"id": "P15-T97"}))
        self.assertFalse(b["_is_bad_patch_file"]("crates/a/src/testkit/fake.rs",
                                                 {"id": "P15-T97", "owns": ["crates/a/src/lib.rs"]}))
        self.assertFalse(b["_is_bad_patch_file"]("check/chk/x.sh",
                                                 {"id": "P15-T96", "owns": ["check/chk/x.sh"]}))

    def test_bad_patch_scope_keeps_tests_fixtures_and_card_products_apart(self):
        b = break_module()
        d36 = {"id": "P15-D36", "kind": "tests",
               "owns": ["tools/trial/script/src/main.rs"],
               "edits": ["tools/tests/test_checks.py"],
               "tests": ["crates/agent-gateway/tests/ui/test_walk.py"],
               "fixtures": ["tests/data/demo/"]}
        self.assertFalse(b["_is_bad_patch_file"]("tools/tests/test_checks.py", d36))
        self.assertFalse(b["_is_bad_patch_file"]("crates/agent-gateway/tests/ui/test_walk.py", d36))
        self.assertFalse(b["_is_bad_patch_file"]("tests/data/demo/a.json", d36))
        self.assertTrue(b["_is_bad_patch_file"]("tools/trial/script/src/main.rs", d36))
        self.assertTrue(b["_is_bad_patch_file"]("crates/agent-runner/src/lib.rs", d36))
        s20 = {"id": "P15-S20", "kind": "tests", "owns": [],
               "tests": ["crates/agent-gateway/tests/ui/test_walk.py"],
               "edits": ["crates/agent-gateway/tests/ui/conftest.py"]}
        self.assertTrue(b["_is_bad_patch_file"]("crates/agent-gateway/ui/app.js", s20))
        self.assertTrue(b["_is_bad_patch_file"]("crates/agent-gateway/src/lib.rs", s20))
        self.assertFalse(b["_is_bad_patch_file"]("tools/check_paths.py", s20))
        self.assertFalse(b["_is_bad_patch_file"]("tools/tests/test_checks.py", s20))
        self.assertFalse(b["_is_bad_patch_file"]("crates/agent-gateway/tests/ui/test_walk.py", s20))
        owned = {"id": "P15-E01", "owns": ["crates/agent-cli/src/os_box.rs"],
                 "edits": ["crates/agent-cli/src/main.rs"]}
        self.assertTrue(b["_is_bad_patch_file"]("crates/agent-kernel/src/lib.rs", owned))
        bare = {"id": "P15-F20"}
        self.assertTrue(b["_is_bad_patch_file"]("crates/agent-kernel/src/lib.rs", bare))
    def test_tests_card_that_edits_workflows_may_still_break_product(self):
        ok = break_module()["_is_mutation_patch_file"]
        walk = {"id": "P15-S20", "kind": "tests",
                "tests": ["crates/agent-gateway/tests/ui/test_walk.py"],
                "edits": ["crates/agent-gateway/tests/ui/conftest.py",
                          ".github/workflows/manual.yml", ".github/workflows/nightly.yml"]}
        for path in ("crates/agent-gateway/ui/app.js", "install/install.sh", ".github/workflows/nightly.yml"):
            self.assertTrue(ok(path, walk), path)
        for path in (".github/workflows/ci.yml", "tools/check_paths.py", "crates/agent-gateway/tests/ui/test_walk.py"):
            self.assertFalse(ok(path, walk), path)
        # 名下有产品文件的：只许弄坏自己的；别种卡只有工作流文件的，也不放开
        owner = dict(walk, owns=["crates/agent-gateway/ui/app.js"])
        self.assertTrue(ok("crates/agent-gateway/ui/app.js", owner))
        self.assertFalse(ok("install/install.sh", owner))
        self.assertFalse(ok("install/install.sh", dict(walk, kind="crash")))


    def test_real_cards_have_allowed_mutation_product_files(self):
        b = break_module()
        cards = {}
        for path in sorted((TOOLS.parent / "docs" / "tasks").glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                continue
            tasks = data.get("tasks") if isinstance(data, dict) else None
            if isinstance(tasks, list):
                for card in tasks:
                    if isinstance(card, dict) and card.get("id"):
                        cards.setdefault(card["id"], card)
        challenges = json.loads((TOOLS.parent / "docs/tasks/_p15-challenges.json")
                                .read_text(encoding="utf-8")).get("challenges", {})
        mut_cards = [cid for cid, cs in challenges.items()
                     if any(isinstance(c, dict) and c.get("kind") == "mutation" and c.get("when") == "pr"
                            for c in cs)]
        self.assertGreater(len(mut_cards), 100)
        for cid in sorted(mut_cards):
            card = cards.get(cid)
            self.assertIsNotNone(card, cid)
            paths = []
            for key in ("owns", "edits", "creates"):
                paths += [p for p in (card.get(key) or []) if isinstance(p, str)]
            allowed_any = any(b["_is_mutation_patch_file"](p, card) for p in paths)
            fallback_ok = any(b["_is_mutation_patch_file"](p, card)
                              for p in ("crates/agent-runner/src/lib.rs", "tools/inject.py"))
            self.assertTrue(allowed_any or fallback_ok, cid)
            for p in card.get("edits") or []:
                if not isinstance(p, str):
                    continue
                if b["_is_owned_test_path"](p, card) or p.startswith(("check/", "tests/data/")):
                    continue
                self.assertTrue(b["_is_mutation_patch_file"](p, card), (cid, p))
    def test_real_cards_challenge_dirs_and_batch0(self):
        b = break_module()
        cards = {}
        for path in sorted((TOOLS.parent / "docs" / "tasks").glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                continue
            tasks = data.get("tasks") if isinstance(data, dict) else None
            if isinstance(tasks, list):
                for card in tasks:
                    if isinstance(card, dict) and card.get("id"):
                        cards.setdefault(card["id"], card)
        b0 = TOOLS.parent / "docs/proposals/p15/batch0-cards.json"
        if b0.is_file():
            for card in json.loads(b0.read_text(encoding="utf-8")).get("tasks", []):
                if isinstance(card, dict) and card.get("id"):
                    cards[card["id"]] = card
        challenges = json.loads((TOOLS.parent / "docs/tasks/_p15-challenges.json")
                                .read_text(encoding="utf-8")).get("challenges", {})
        for cid, cs in challenges.items():
            if not any(isinstance(c, dict) and c.get("kind") == "mutation" and c.get("when") == "pr"
                       for c in cs):
                continue
            card = cards.get(cid)
            if not card:
                continue
            text = " ".join(str(c.get(k, "")) for c in cs
                            if isinstance(c, dict) and c.get("kind") == "mutation"
                            for k in ("catches", "how", "red"))
            for token, sample in (("ui/", "crates/agent-gateway/ui/app.js"),
                                  ("profiles/", "crates/agent-std/profiles/default.toml"),
                                  ("prompts/", "crates/agent-std/prompts/system.md"),
                                  ("packs/", "packs/web/pack.toml"),
                                  ("install/", "install/install.sh"),
                                  ("clients/", "clients/js/openagent.js"),
                                  ("tools/", "tools/inject.py")):
                if token in text:
                    self.assertTrue(b["_is_mutation_patch_file"](sample, card), (cid, sample))
            for path in ("tools/required_tests.txt", "tools/rails_selftest.sh",
                         "tools/lane_sim/run.sh", "tools/check_paths.py", "tools/plan.py"):
                if path in (card.get("owns") or []) or path in (card.get("edits") or []) or path in (card.get("creates") or []):
                    continue
                self.assertFalse(b["_is_fallback_product_path"](path, cs), (cid, path))

    def test_mutation_catches_non_string_reports_mismatch(self):
        b = break_module()
        card, challenges, manifest = self._materials(
            {"patch": "ch1.patch", "cases": ["b_fail"], "passed": True, "exit": 0})
        manifest["challenges"][0]["catches"] = ["not", "text"]
        errs = b["verify_materials"](card, challenges, manifest)
        self.assertTrue(any("catches 与登记表对不上" in e for e in errs), errs)
        errs2 = b["verify_materials"](card, [{"kind": "mutation", "when": "pr", "catches": ["x"]}], manifest)
        self.assertTrue(any("catches 与登记表对不上" in e for e in errs2), errs2)

    def test_run_round_mutation_script_positive_and_files_from_check(self):
        b = break_module()
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            root.mkdir()
            git_repo(str(root), "init", "-b", "main")
            write(root, "docs/tasks/cards.json", json.dumps({"tasks": [{
                "id": "P1-X77", "owns": ["product.py", "product2.py"],
                "cases": [{"name": "x", "kind": "err"}],
                "green_cmd": "python3 -I tools/tests/test_check.py"}]}, ensure_ascii=False))
            write(root, "docs/tasks/_p15-challenges.json", json.dumps({"challenges": {
                "P1-X77": [{"kind": "mutation", "when": "pr", "catches": "mut"}]}}))
            write(root, "product.py", 'VALUE = "ok"\n')
            write(root, "product2.py", 'OK = True\n')
            write(root, "tools/tests/test_check.py", (
                "import pathlib, unittest\n"
                "class T(unittest.TestCase):\n"
                "    def test_x(self):\n"
                "        p = pathlib.Path('product.py').read_text()\n"
                "        self.assertIn('VALUE = \"ok\"', p, 'product must say ok')\n"
                "        q = pathlib.Path('product2.py').read_text()\n"
                "        self.assertIn('OK = True', q, 'product2 must say ok')\n"
                "unittest.main()\n"))
            git_repo(str(root), "add", ".")
            git_repo(str(root), "commit", "-m", "base")
            base = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
            write(root, "feature.txt", "new\n")
            git_repo(str(root), "add", "feature.txt")
            git_repo(str(root), "commit", "-m", "head")
            head = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
            p1 = ("--- a/product.py\n+++ b/product.py\n@@ -1 +1 @@\n"
                  "-VALUE = \"ok\"\n+VALUE = \"bad\"\n")
            p2 = ("--- a/product2.py\n+++ b/product2.py\n@@ -1 +1 @@\n"
                  "-OK = True\n+OK = False\n")
            rej = p1.replace("bad", "worse")
            ch_patch = p1.replace("bad", "bad2")
            helper = ("import pathlib, sys\n"
                      "d = pathlib.Path('.dirty')\n"
                      "existed = d.exists()\n"
                      "d.write_text('x')\n"
                      "if existed:\n    print('leftover failure'); sys.exit(1)\n"
                      "t = pathlib.Path('product.py').read_text()\n"
                      "if 'bad2' in t:\n"
                      "    print('boom script assertion')\n"
                      "    print('error: test failed, to rerun pass `--test t`')\n"
                      "    sys.exit(1)\n"
                      "print('did 1 check')\n")
            check_json = {
                "card": "P1-X77", "base": base, "head": head,
                "patches": [
                    {"id": "p1", "file": "product.py", "line": 1, "cases": ["x"],
                     "assertion": "product must say ok", "patch": "chk/p1.patch"},
                    {"id": "p2", "file": "product2.py", "line": 1, "cases": ["x"],
                     "assertion": "product2 must say ok", "patch": "chk/p2.patch"},
                    {"id": "rej", "file": "product.py", "line": 1, "reject": True, "cases": ["x"],
                     "assertion": "product must say ok", "patch": "chk/rej.patch"},
                ],
                "challenges": [{"id": "ch1", "when": "pr", "catches": "mut",
                                "patch": "chk/ch1.patch", "assertion": "script assertion",
                                "script": "check/run.sh", "files": ["check/helper.py"]}],
            }
            write(root, "check.json", json.dumps(check_json))
            write(root, "chk/p1.patch", p1)
            write(root, "chk/p2.patch", p2)
            write(root, "chk/rej.patch", rej)
            write(root, "chk/ch1.patch", ch_patch)
            write(root, "check/run.sh", '#!/usr/bin/env bash\npython3 -I "$(dirname "$0")/helper.py"\n')
            write(root, "check/helper.py", helper)
            git_repo(str(root), "checkout", "-b", "check/P1-X77")
            git_repo(str(root), "add", ".")
            git_repo(str(root), "commit", "-m", "check")
            check = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
            outcomes = pathlib.Path(tmp) / "out.json"
            errors = b["run_round"](str(root), "P1-X77", base, head, check, str(outcomes))
            self.assertEqual(errors, [])
            data = json.loads(outcomes.read_text(encoding="utf-8"))
            rec = next(r for r in data["results"] if r["id"] == "ch1")
            self.assertEqual(rec["status"], "caught")
            self.assertEqual(rec["before_exit"], 0)
            self.assertNotEqual(rec["patched_exit"], 0)
            self.assertEqual(rec["restored_exit"], 0)
            self.assertIn("script assertion", rec["patched_output"])

    def test_run_round_mutation_script_failures_all_red(self):
        b = break_module()
        def run_case(label, helper, expected, patch_test=False, patch_staged=False, patch_doc=False):
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp) / "r"
                root.mkdir()
                git_repo(str(root), "init", "-b", "main")
                write(root, "docs/tasks/cards.json", json.dumps({"tasks": [{
                    "id": "P1-X77", "owns": ["product.py", "product2.py"],
                    "cases": [{"name": "x", "kind": "err"}],
                    "green_cmd": "python3 -I tools/tests/test_check.py"}]}, ensure_ascii=False))
                write(root, "docs/tasks/_p15-challenges.json", json.dumps({"challenges": {
                    "P1-X77": [{"kind": "mutation", "when": "pr", "catches": "mut"}]}}))
                write(root, "product.py", 'VALUE = "ok"\n')
                write(root, "product2.py", 'OK = True\n')
                write(root, "tools/tests/test_check.py", (
                    "import pathlib, unittest\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_x(self):\n"
                    "        p = pathlib.Path('product.py').read_text()\n"
                    "        self.assertIn('VALUE = \"ok\"', p, 'product must say ok')\n"
                    "        q = pathlib.Path('product2.py').read_text()\n"
                    "        self.assertIn('OK = True', q, 'product2 must say ok')\n"
                    "unittest.main()\n"))
                git_repo(str(root), "add", ".")
                git_repo(str(root), "commit", "-m", "base")
                base = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
                write(root, "feature.txt", "new\n")
                git_repo(str(root), "add", "feature.txt")
                git_repo(str(root), "commit", "-m", "head")
                head = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
                p1 = ("--- a/product.py\n+++ b/product.py\n@@ -1 +1 @@\n"
                      "-VALUE = \"ok\"\n+VALUE = \"bad\"\n")
                p2 = ("--- a/product2.py\n+++ b/product2.py\n@@ -1 +1 @@\n"
                      "-OK = True\n+OK = False\n")
                rej = p1.replace("bad", "worse")
                if patch_test:
                    ch_patch = ("--- a/tools/tests/test_check.py\n+++ b/tools/tests/test_check.py\n"
                                "@@ -1 +1 @@\n-import pathlib, unittest\n+import pathlib, unittest  # changed\n")
                elif patch_staged:
                    ch_patch = ("--- a/check/helper.py\n+++ b/check/helper.py\n"
                                "@@ -1 +1 @@\n-print('ok')\n+print('script assertion')\n")
                elif patch_doc:
                    ch_patch = ("--- a/README.md\n+++ b/README.md\n"
                                "@@ -1 +1 @@\n-old\n+script assertion\n")
                else:
                    ch_patch = p1.replace("bad", "bad2")
                check_json = {
                    "card": "P1-X77", "base": base, "head": head,
                    "patches": [
                        {"id": "p1", "file": "product.py", "line": 1, "cases": ["x"],
                         "assertion": "product must say ok", "patch": "chk/p1.patch"},
                        {"id": "p2", "file": "product2.py", "line": 1, "cases": ["x"],
                         "assertion": "product2 must say ok", "patch": "chk/p2.patch"},
                        {"id": "rej", "file": "product.py", "line": 1, "reject": True, "cases": ["x"],
                         "assertion": "product must say ok", "patch": "chk/rej.patch"},
                    ],
                    "challenges": [{"id": "ch1", "when": "pr", "catches": "mut",
                                    "patch": "chk/ch1.patch", "assertion": "script assertion",
                                    "script": "check/run.sh", "files": ["check/helper.py"]}],
                }
                write(root, "check.json", json.dumps(check_json))
                write(root, "chk/p1.patch", p1)
                write(root, "chk/p2.patch", p2)
                write(root, "chk/rej.patch", rej)
                write(root, "chk/ch1.patch", ch_patch)
                write(root, "check/run.sh", '#!/usr/bin/env bash\npython3 -I "$(dirname "$0")/helper.py"\n')
                write(root, "check/helper.py", helper)
                git_repo(str(root), "checkout", "-b", "check/P1-X77")
                git_repo(str(root), "add", ".")
                git_repo(str(root), "commit", "-m", "check")
                check = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
                outcomes = pathlib.Path(tmp) / "out.json"
                errors = b["run_round"](str(root), "P1-X77", base, head, check, str(outcomes))
                self.assertTrue(errors, label)
                self.assertTrue(outcomes.is_file(), label)
                data = json.loads(outcomes.read_text(encoding="utf-8"))
                rec = next(r for r in data["results"] if r["id"] == "ch1")
                self.assertEqual(rec.get("status"), expected, label)
        run_case("before_fail", "import sys\nprint('script assertion')\nsys.exit(1)\n",
                 "before_failed")
        run_case("patched_pass", "print('always ok')\nprint('did 1 check')\n", "survived")
        run_case("wrong_error", (
            "import pathlib, sys\n"
            "if 'bad2' in pathlib.Path('product.py').read_text():\n"
            "    print('different error'); sys.exit(1)\nprint('did 1 check')\n"), "wrong_error")
        run_case("compile_error", (
            "import pathlib, sys\n"
            "if 'bad2' in pathlib.Path('product.py').read_text():\n"
            "    print('error[E0425]: script assertion in compile error'); sys.exit(1)\nprint('did 1 check')\n"),
                 "compile_error")
        run_case("restore_fail", (
            "import pathlib, sys\n"
            "p = pathlib.Path(__file__).resolve().parents[2] / '.calls'\n"
            "n = int(p.read_text()) if p.exists() else 0\n"
            "p.write_text(str(n + 1))\n"
            "if n == 0: print('did 1 check'); sys.exit(0)\n"
            "if 'bad2' in pathlib.Path('product.py').read_text():\n"
            "    print('script assertion'); sys.exit(1)\n"
            "print('restored failed'); sys.exit(1)\n"), "restore_failed")
        run_case("patch_tests", "print('did 1 check')\n", "patch_failed", patch_test=True)
        run_case("patch_fixture", "print('did 1 check')\n", "patch_failed", patch_staged=True)
        run_case("patch_doc", "print('did 1 check')\n", "patch_failed", patch_doc=True)

    def test_real_cards_can_mutate_owned_testkit_files(self):
        b = break_module()
        cards = {}
        for path in sorted((TOOLS.parent / "docs" / "tasks").glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except ValueError:
                continue
            tasks = data.get("tasks") if isinstance(data, dict) else None
            if isinstance(tasks, list):
                for card in tasks:
                    if isinstance(card, dict) and card.get("id"):
                        cards.setdefault(card["id"], card)
        testkit = re.compile(r"^crates/[^/]+/src/testkit(?:/|$)")
        checked = 0
        for cid, card in sorted(cards.items()):
            named = []
            for key in ("owns", "edits", "creates"):
                for p in card.get(key) or []:
                    if isinstance(p, str) and testkit.match(p) and "*" not in p:
                        named.append(p)
            for p in sorted(set(named)):
                self.assertTrue(b["_is_mutation_patch_file"](p, card), (cid, p))
                checked += 1
        self.assertGreater(checked, 0)
        untouched = {"id": "P15-X99", "owns": ["crates/agent-runner/src/lib.rs"]}
        self.assertFalse(
            b["_is_mutation_patch_file"]("crates/agent-runtime/src/testkit/fake_clock.rs", untouched)
        )

    def _real_check_script(self, branch, path):
        self.assertIn(path, REAL_CHECK_SCRIPTS, (branch, path))
        return REAL_CHECK_SCRIPTS[path]

    def _script_repo(self, tmp, trusted, manifest_challenges, base_extra=None, check_extra=None,
                     card=None, head_extra=None):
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
        for rel, text in (base_extra or {}).items():
            write(root, rel, text)
        git_repo(str(root), "add", ".")
        git_repo(str(root), "commit", "-m", "base")
        base = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
        write(root, "feature.txt", "new\n")
        for rel, text in (head_extra or {}).items():
            write(root, rel, text)
        git_repo(str(root), "add", ".")
        git_repo(str(root), "commit", "-m", "head")
        head = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
        p1 = ("--- a/product.py\n+++ b/product.py\n@@ -1 +1 @@\n"
              "-VALUE = \"ok\"\n+VALUE = \"bad\"\n")
        p2 = ("--- a/product2.py\n+++ b/product2.py\n@@ -1 +1 @@\n"
              "-OK = True\n+OK = False\n")
        rej = p1.replace("bad", "worse")
        bad = ("--- a/product.py\n+++ b/product.py\n@@ -1 +1 @@\n"
               "-VALUE = \"ok\"\n+VALUE = \"bad2\"\n")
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

    def _run_script_round(self, b, tmp, root, base, head, check, red_says="challenge went red",
                          good_out="did 20 rows", red_out=None, pr_body=None):
        globs = b["run_round"].__globals__
        original = globs["_run_cmd"]

        def fake(cwd, cmd, timeout=1200, env=None):
            cwd = pathlib.Path(cwd)
            for p in cwd.rglob("*"):
                if ".git" in p.parts or not p.is_file():
                    continue
                try:
                    data = p.read_bytes()
                    if b"new test blanked out" in data or b"std::process::exit(101);" in data:
                        return 1, (red_out if red_out is not None else red_says + "\n"), False
                except OSError:
                    continue
            p1 = cwd / "product.py"
            p2 = cwd / "product2.py"
            t1 = p1.read_text(encoding="utf-8") if p1.exists() else ""
            t2 = p2.read_text(encoding="utf-8") if p2.exists() else ""
            if cmd.strip() in ("true", "echo ok") or "test_check.py" in cmd:
                if 'VALUE = "bad"' in t1 or 'VALUE = "worse"' in t1:
                    return 1, ("test x ... FAILED\n---- x stdout ----\n"
                               "thread 'x' panicked at a.rs:1:1:\nproduct must say ok\n"), False
                if "OK = False" in t2:
                    return 1, ("test x ... FAILED\n---- x stdout ----\n"
                               "thread 'x' panicked at a.rs:1:1:\nproduct2 must say ok\n"), False
                return 0, "", False
            if "bad2" in t1:
                return 1, (red_out if red_out is not None else red_says + "\n"), False
            return 0, good_out + "\n", False

        globs["_run_cmd"] = fake
        try:
            return b["run_round"](root, "P1-X77", base, head, check,
                                  str(pathlib.Path(tmp) / "o.json"), pr_body)
        finally:
            globs["_run_cmd"] = original

    def test_real_x47_audit_reference_challenge_needs_bad_and_red_says(self):
        b = break_module()
        text = self._real_check_script("P1-X47", "check/P1-X47/challenges/run_ch05.sh")
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "reference", "when": "pr", "catches": "x",
                  "how": "种子取提交号，造 300 份会话日志和假世界的账", "red": "有一份哪一条件数不同"}],
                [{"id": "ch05_audit_reference", "when": "pr", "catches": "x", "cases": ["x"],
                  "script": "chk/ch05.sh"}],
                check_extra={"chk/ch05.sh": text})
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o.json"))
            joined = "\n".join(errors)
            self.assertIn("ch05_audit_reference", joined, errors)
            self.assertIn("never went red", joined, errors)

    def test_real_check_scripts_not_rerunning_tests_pass_with_bad(self):
        b = break_module()
        samples = [
            ("P1-X47", "check/P1-X47/challenges/run_ch02.sh", "property",
             "8 个线程同时各走同一个 `cut!` 100 次：先什么都不点，数 `cut::seen()` 一共记了几次；再用 `cut::fail` 点它的第 500 次，数交回了几次错误。各跑 50 遍",
             "did 100 rounds", ["check/P1-X47/challenges/ch02_cut_threads.rs"]),
            ("P15-E01", "check/P15-E01/challenges/ch_differential.sh", "differential",
             "同一段小脚本直接跑一遍、经 `__box-exec` 跑一遍：退出码从 0 到 255 抽 20 个；标准输入喂 1 MB；Linux、macOS 上另用 `SIGTERM` 杀一次",
             "did 20 exits", None),
        ]
        for branch, path, kind, how, did_line, new_tests in samples:
            text = self._real_check_script(branch, path) + f"\necho '{did_line}'\n"
            with tempfile.TemporaryDirectory() as tmp:
                challenge = {"id": "ch_real", "when": "pr", "catches": "x", "cases": ["x"],
                             "script": "chk/ch_real.sh", "bad": "chk/bad.patch",
                             "red_says": "challenge went red"}
                extra = {"chk/ch_real.sh": text}
                if new_tests:
                    challenge["new_tests"] = new_tests
                    challenge["files"] = list(new_tests)
                    for rel in new_tests:
                        extra[rel] = "#[test]\nfn fake_new() {}\n" if rel.endswith(".rs") else "# new test\n"
                root, base, head, check = self._script_repo(
                    tmp,
                    [{"kind": kind, "when": "pr", "catches": "x", "how": how, "red": "不一样"}],
                    [challenge],
                    check_extra=extra)
                errors = self._run_script_round(b, tmp, root, base, head, check, good_out=did_line)
                self.assertEqual(errors, [], (path, errors))
    def test_bad_patch_must_touch_product_and_did_count_must_reach_threshold(self):
        b = break_module()
        with tempfile.TemporaryDirectory() as tmp:
            test_patch = ("--- a/tools/tests/test_checks.py\n+++ b/tools/tests/test_checks.py\n"
                          "@@ -1 +1 @@\n-# existing tests\n+# changed tests\n")
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "reference", "when": "pr", "catches": "x",
                  "how": "另造 20 行", "red": "位置不对"}],
                [{"id": "ch_bad_scope", "when": "pr", "catches": "x", "cases": ["x"],
                  "script": "chk/ch.sh", "bad": "chk/test-only.patch",
                  "red_says": "challenge went red"}],
                base_extra={"tools/tests/test_checks.py": "# existing tests\n"},
                check_extra={"chk/ch.sh": "echo hi\necho 'did 20 rows'\n",
                             "chk/test-only.patch": test_patch})
            errors = self._run_script_round(b, tmp, root, base, head, check, good_out="did 20 rows")
            joined = "\n".join(errors)
            self.assertIn("ch_bad_scope", joined, errors)
            self.assertIn("never went red", joined, errors)
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "reference", "when": "pr", "catches": "x",
                  "how": "另造 20 行", "red": "位置不对"}],
                [{"id": "ch_short_did", "when": "pr", "catches": "x", "cases": ["x"],
                  "script": "chk/ch.sh", "bad": "chk/bad.patch",
                  "red_says": "challenge went red"}],
                check_extra={"chk/ch.sh": "echo hi\necho 'did 0 rows'\n"})
            errors = self._run_script_round(b, tmp, root, base, head, check, good_out="did 0 rows")
            joined = "\n".join(errors)
            self.assertIn("ch_short_did", joined, errors)
            self.assertIn("did 0 < 1", joined, errors)

    def test_duplicate_bad_patch_content_is_red(self):
        b = break_module()
        with tempfile.TemporaryDirectory() as tmp:
            bad = ("--- a/product.py\n+++ b/product.py\n@@ -1 +1 @@\n"
                   "-VALUE = \"ok\"\n+VALUE = \"bad2\"\n")
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "hidden", "when": "pr", "catches": "x"},
                 {"kind": "hidden", "when": "pr", "catches": "y"}],
                [{"id": "c1", "catches": "x", "cases": ["x"], "script": "chk/s1.sh",
                  "bad": "chk/bad1.patch", "red_says": "red one"},
                 {"id": "c2", "catches": "y", "cases": ["x"], "script": "chk/s2.sh",
                  "bad": "chk/bad2.patch", "red_says": "red two"}],
                check_extra={"chk/s1.sh": "echo one\necho 'did 1 check'\n",
                             "chk/s2.sh": "echo two\necho 'did 1 check'\n",
                             "chk/bad1.patch": bad,
                             "chk/bad2.patch": bad})
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o.json"))
            self.assertIn("补丁内容重复", "\n".join(errors), errors)

    def test_same_challenge_patch_and_bad_path_only_counted_once(self):
        b = break_module()
        card, challenges, manifest = self._materials(
            {"patch": "ch1.patch", "bad": "ch1.patch", "assertion": "script assertion",
             "script": "check/run.sh"})
        self.assertEqual(b["verify_materials"](card, challenges, manifest), [])
        trusted = [{"kind": "mutation", "when": "pr", "catches": "x"},
                   {"kind": "mutation", "when": "pr", "catches": "y"}]
        card = {"id": "P1-X77", "cases": [{"name": "a", "kind": "err"}]}
        manifest = {
            "card": "P1-X77",
            "patches": [
                {"id": "p1", "file": "a.rs", "line": 1, "cases": ["a"], "assertion": "boom", "patch": "p1.patch"},
                {"id": "p2", "file": "b.rs", "line": 2, "cases": ["a"], "assertion": "boom", "patch": "p2.patch"},
                {"id": "rej", "file": "c.rs", "line": 3, "reject": True, "cases": ["a"], "assertion": "boom", "patch": "rej.patch"},
            ],
            "challenges": [
                {"id": "c1", "catches": "x", "script": "chk/s1.sh",
                 "patch": "chk/same.patch", "bad": "chk/same.patch", "assertion": "red"},
                {"id": "c2", "catches": "y", "script": "chk/s2.sh",
                 "patch": "chk/same.patch", "bad": "chk/same.patch", "assertion": "red"},
            ],
        }
        errors = b["verify_materials"](card, trusted, manifest)
        self.assertIn("挑战补丁重复使用: chk/same.patch", "\n".join(errors), errors)

    def test_script_without_set_e_middle_failure_is_red(self):
        b = break_module()
        cases = (
            ("plain", "#!/usr/bin/env bash\necho start\nfalse\necho 'did 20 rows'\n"),
            ("pipeline", "#!/usr/bin/env bash\necho start\nfalse | true\necho 'did 20 rows'\n"),
        )
        for label, script in cases:
            with tempfile.TemporaryDirectory() as tmp:
                root, base, head, check = self._script_repo(
                    tmp,
                    [{"kind": "reference", "when": "pr", "catches": "x",
                      "how": "另造 20 行", "red": "不对"}],
                    [{"id": "ch_no_set_e", "when": "pr", "catches": "x", "cases": ["x"],
                      "script": "chk/ch.sh", "bad": "chk/bad.patch",
                      "red_says": "challenge went red"}],
                    check_extra={"chk/ch.sh": script})
                outcomes = pathlib.Path(tmp) / "o.json"
                errors = b["run_round"](root, "P1-X77", base, head, check, str(outcomes))
                joined = "\n".join(errors)
                self.assertIn("challenge ch_no_set_e never went red", joined, (label, errors))
                data = json.loads(outcomes.read_text(encoding="utf-8"))
                rec = next(r for r in data["results"] if r["id"] == "ch_no_set_e")
                self.assertEqual(rec["status"], "before_failed", (label, rec))
                self.assertNotEqual(rec["before_exit"], 0, (label, rec))
    def test_trial_kind_case_entry_needs_plain_result(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        trusted = [{"kind": "pair", "case": "trial_case_name"}]
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(tmp, trusted, [], card=card)
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o1.json"), "log\n")
            self.assertIn("missing RESULT trial_case_name ok", "\n".join(errors), errors)
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o2.json"),
                                    "RESULT trial_case_name ok\n")
            self.assertEqual(errors, [], errors)
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o3.json"),
                                    "RESULT trial_case_name fail\n")
            self.assertIn("RESULT is not ok", "\n".join(errors), errors)
            for label, body in (
                ("template", "跑完在这里写 RESULT trial_case_name ok\n"),
                ("quote", "> not yet: RESULT trial_case_name ok/fail\n"),
                ("html", "<!-- RESULT trial_case_name ok -->\n"),
                ("html_block", "<!--\nRESULT trial_case_name ok\n-->\n"),
            ):
                errors = b["run_round"](root, "P1-X77", base, head, check,
                                        str(pathlib.Path(tmp) / (label + ".json")), body)
                self.assertIn("missing RESULT trial_case_name ok", "\n".join(errors),
                              (label, errors))
            for label, body in (
                ("template_slash", "RESULT trial_case_name ok/fail\n"),
                ("template_pipe", "RESULT trial_case_name ok|fail\n"),
                ("template_question", "RESULT trial_case_name ok? not yet\n"),
            ):
                errors = b["run_round"](root, "P1-X77", base, head, check,
                                        str(pathlib.Path(tmp) / (label + ".json")), body)
                self.assertIn("RESULT is not ok", "\n".join(errors), (label, errors))
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "html_ok.json"),
                                    "<!--\ncomment\n-->\nRESULT trial_case_name ok\n")
            self.assertEqual(errors, [], errors)

    def test_result_line_requires_anchored_result_after_backticks(self):
        b = break_module()
        for line in ("RESULT challenge_ch1 ok", "`RESULT challenge_ch1 ok`",
                     "  `RESULT challenge_ch1 ok`  ", "**RESULT challenge_ch1 ok**",
                     "- RESULT challenge_ch1 ok", "* RESULT challenge_ch1 ok"):
            self.assertTrue(b["_result_line_ok"](line, "challenge_ch1"), line)
        for line in ("跑完在这里写 RESULT challenge_ch1 ok",
                     "> not yet: RESULT challenge_ch1 ok/fail",
                     "<!-- RESULT challenge_ch1 ok -->",
                     "前缀 RESULT challenge_ch1 ok", "引用: RESULT challenge_ch1 ok"):
            self.assertIsNone(b["_result_line_ok"](line, "challenge_ch1"), line)
        for line in ("RESULT challenge_ch1 fail", "RESULT challenge_ch1 fail，记录在案",
                     "`RESULT challenge_ch1 fail`", "RESULT challenge_ch1 ok/fail",
                     "RESULT challenge_ch1 ok|fail", "RESULT challenge_ch1 ok? not yet",
                     "`RESULT challenge_ch1 ok/fail`", "RESULT challenge_ch1 okay",
                     "RESULT challenge_ch1 ok，记录在案", "RESULT challenge_ch1 ok, noted",
                     "RESULT challenge_ch1 ok 其他文字", "RESULT challenge_ch1: ok"):
            self.assertFalse(b["_result_line_ok"](line, "challenge_ch1"), line)
        self.assertIsNone(b["_result_line_ok"]( "RESULT challenge_ch1X ok", "challenge_ch1"))
        self.assertIsNone(b["_result_line_ok"]( "RESULT challenge_ch1，ok", "challenge_ch1"))

    def test_run_only_trial_script_challenge_replays_and_needs_bad(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x",
                    "how": "另挑 15 条日常命令", "red": "结论不对"}]
        good = {"id": "ch_script", "when": "pr", "catches": "x",
                "script": "chk/ch.sh", "bad": "chk/bad.patch",
                "red_says": "challenge went red"}
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp, trusted, [good], card=card,
                check_extra={"chk/ch.sh": "echo hi\necho 'did 20 rows'\n"})
            errors = self._run_script_round(b, tmp, root, base, head, check,
                                            pr_body="trial log\n")
            self.assertEqual(errors, [], errors)
            data = json.loads((pathlib.Path(tmp) / "o.json").read_text(encoding="utf-8"))
            self.assertIn("ch_script", data["selected"])
            rec = next(r for r in data["results"] if r["id"] == "ch_script")
            self.assertEqual(rec["status"], "ok", rec)
        bad_missing = {"id": "ch_script", "when": "pr", "catches": "x",
                       "script": "chk/ch.sh", "red_says": "challenge went red"}
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp, trusted, [bad_missing], card=card,
                check_extra={"chk/ch.sh": "echo hi\necho 'did 20 rows'\n"})
            errors = self._run_script_round(b, tmp, root, base, head, check,
                                            pr_body="trial log\n")
            joined = "\n".join(errors)
            self.assertIn("ch_script", joined, errors)
            self.assertIn("never went red", joined, errors)
        card2, challenges2, manifest2 = self._materials(
            {"patch": "ch1.patch", "assertion": "script assertion", "script": "check/run.sh"})
        challenges2[0]["kind"] = "hidden"
        errs = b["verify_materials"](card2, challenges2, manifest2)
        self.assertTrue(any("没有点名用例" in e for e in errs), errs)
        trial_card = dict(card2, kind="tests", runs=["trial@ubuntu-24.04"])
        self.assertEqual(b["verify_materials"](trial_card, challenges2, manifest2), [])

    def test_real_e33_run_only_trial_replays_script_and_reads_result_body(self):
        b = break_module()
        card = None
        for path in sorted((TOOLS.parent / "docs" / "tasks").glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            tasks = data.get("tasks") if isinstance(data, dict) else None
            for c in tasks or []:
                if isinstance(c, dict) and c.get("id") == "P15-E33":
                    card = c
        self.assertIsNotNone(card)
        trusted = json.loads(
            (TOOLS.parent / "docs/tasks/_p15-challenges.json")
            .read_text(encoding="utf-8"))["challenges"]["P15-E33"]
        hidden = next(c for c in trusted if c.get("kind") == "hidden")
        mutation = next(c for c in trusted if c.get("kind") == "mutation")
        pair = next(c for c in trusted if c.get("kind") == "pair")
        manifest_ch = [
            {"id": "ch_script", "when": "pr", "catches": hidden["catches"],
             "script": "chk/ch.sh", "bad": "chk/bad.patch",
             "red_says": "challenge went red"},
            {"id": "ch_plain", "when": "pr", "catches": mutation["catches"]},
        ]
        script = ("#!/usr/bin/env bash\n"
                  "set -euo pipefail\n"
                  "if grep -q 'echo bad' tools/trial/box/run.sh; then\n"
                  "  echo 'challenge went red'\n"
                  "  exit 1\n"
                  "fi\n"
                  "echo 'did 1 check'\n")
        patch = ("--- a/tools/trial/box/run.sh\n+++ b/tools/trial/box/run.sh\n"
                 "@@ -1 +1 @@\n-echo base\n+echo bad\n")
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp, trusted, manifest_ch, card=card,
                head_extra={"tools/trial/box/run.sh": "echo base\n"},
                check_extra={"chk/ch.sh": script, "chk/bad.patch": patch})
            manifest = json.loads((pathlib.Path(root) / "check.json").read_text(encoding="utf-8"))
            manifest["patches"] = []
            manifest["challenges"] = manifest_ch
            (pathlib.Path(root) / "check.json").write_text(
                json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            git_repo(root, "add", ".")
            git_repo(root, "commit", "-m", "check e33")
            check = git_repo(root, "rev-parse", "HEAD").stdout.strip()
            body = (f"RESULT {pair['case']} ok\n"
                    "RESULT challenge_ch_plain ok\n"
                    "RESULT challenge_ch_script fail\n")
            errors = b["run_round"](root, "P15-E33", base, head, check,
                                    str(pathlib.Path(tmp) / "o1.json"), body)
            self.assertEqual(errors, [], errors)
            data = json.loads((pathlib.Path(tmp) / "o1.json").read_text(encoding="utf-8"))
            self.assertEqual(data["selected"], ["ch_script"])
            rec = next(r for r in data["results"] if r["id"] == "ch_script")
            self.assertEqual(rec["status"], "ok", rec)
            errors = b["run_round"](root, "P15-E33", base, head, check,
                                    str(pathlib.Path(tmp) / "o2.json"),
                                    f"RESULT {pair['case']} ok\n")
            self.assertIn("missing RESULT challenge_ch_plain ok", "\n".join(errors), errors)

    def test_trial_card_no_script_challenges_pass_run_round(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"},
                          {"name": "x", "kind": "err"}],
                "owns": ["product.py", "product2.py"], "tests": [], "green_cmd": "true"}
        trusted = [
            {"kind": "fault", "when": "pr", "catches": "x",
             "how": "另跑一次", "red": "结论不对"},
            {"kind": "mutation", "when": "pr", "catches": "y",
             "how": "让一台故意失败", "red": "结论还是成功"},
            {"kind": "pair", "when": "pr", "catches": "z",
             "how": "空壳对照", "red": "空壳过关"},
        ]
        challenges = [
            {"id": "ch_a", "when": "pr", "catches": "x"},
            {"id": "ch_b", "when": "pr", "catches": "y"},
            {"id": "ch_c", "when": "pr", "catches": "z"},
        ]
        body = "RESULT challenge_ch_a ok\nRESULT challenge_ch_b ok\nRESULT challenge_ch_c ok\n"
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp, trusted, challenges, card=card)
            errors = self._run_script_round(b, tmp, root, base, head, check,
                                            pr_body=body)
            self.assertEqual(errors, [], errors)
            errors = self._run_script_round(
                b, tmp, root, base, head, check,
                pr_body="RESULT challenge_ch_a ok\nRESULT challenge_ch_b ok\n")
            self.assertIn("missing RESULT challenge_ch_c ok", "\n".join(errors), errors)

    def test_mixed_trial_card_script_and_plain_challenges_pass_run_round(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"},
                          {"name": "x", "kind": "err"}],
                "owns": ["product.py", "product2.py"], "tests": [], "green_cmd": "true"}
        trusted = [
            {"kind": "hidden", "when": "pr", "catches": "x",
             "how": "另造 20 行", "red": "不对"},
            {"kind": "hidden", "when": "pr", "catches": "y",
             "how": "另挑 15 条", "red": "结论不对"},
        ]
        challenges = [
            {"id": "ch_script", "when": "pr", "catches": "x", "cases": ["x"],
             "script": "chk/ch.sh", "bad": "chk/bad.patch",
             "red_says": "challenge went red"},
            {"id": "ch_plain", "when": "pr", "catches": "y"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp, trusted, challenges, card=card,
                check_extra={"chk/ch.sh": "echo hi\necho 'did 20 rows'\n"})
            errors = self._run_script_round(
                b, tmp, root, base, head, check,
                pr_body="RESULT challenge_ch_plain ok\n")
            self.assertEqual(errors, [], errors)

    def test_mixed_trial_card_script_challenges_only_replay(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"},
                          {"name": "x", "kind": "err"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        manifest = {"card": "P1-X77", "challenges": [
            {"id": "ch_script", "when": "pr", "catches": "x", "script": "chk/s.sh"},
            {"id": "ch_plain", "when": "pr", "catches": "y"},
        ]}
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x"},
                   {"kind": "hidden", "when": "pr", "catches": "y"}]
        errors = b["_trial_challenge_errors"](
            manifest, trusted, "RESULT challenge_ch_script fail\nRESULT challenge_ch_plain ok\n",
            card_id="P1-X77")
        self.assertEqual(errors, [], errors)
        errors = b["_trial_challenge_errors"](
            manifest, trusted, "RESULT challenge_ch_script fail\n", card_id="P1-X77")
        self.assertIn("missing RESULT challenge_ch_plain ok", "\n".join(errors), errors)
        self.assertNotIn("ch_script", "\n".join(errors), errors)
        errors = b["_trial_challenge_errors"](
            manifest, trusted, "RESULT challenge_ch_plain ok\n", card_id="P1-X77")
        self.assertEqual(errors, [], errors)


    def test_trial_card_with_runs_needs_result_challenge_ok_in_pr_body(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "hidden", "when": "pr", "catches": "x",
                  "how": "另挑 15 条日常命令", "red": "结论不对"}],
                [{"id": "hidden", "when": "pr", "catches": "x"}],
                card=card)
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o.json"), None)
            self.assertIn("missing --pr-body", "\n".join(errors), errors)
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o2.json"), None)
            self.assertIn("missing --pr-body", "\n".join(errors), errors)
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o3.json"),
                                    "trial log\nRESULT challenge_hidden ok\n")
            self.assertEqual(errors, [])
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o4.json"),
                                    "RESULT challenge_hidden fail\n")
            self.assertIn("RESULT is not ok", "\n".join(errors), errors)
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o5.json"),
                                    "RESULT challenge_hidden ok\nRESULT challenge_hidden fail\n")
            self.assertIn("RESULT is not ok", "\n".join(errors), errors)
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o6.json"),
                                    "`RESULT challenge_hidden ok`\n**RESULT challenge_hidden ok**\n"
                                    "- RESULT challenge_hidden ok\n")
            self.assertEqual(errors, [], errors)
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o7.json"),
                                    "RESULT challenge_hidden ok，记录在案\n")
            self.assertIn("RESULT is not ok", "\n".join(errors), errors)
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o8.json"),
                                    "RESULT challenge_hiddenX ok\nRESULT challenge_hidden，ok\n")
            self.assertIn("missing RESULT challenge_hidden ok", "\n".join(errors), errors)
    def test_result_line_rejects_non_ok_markers_and_failure_tails(self):
        b = break_module()
        for line in ("RESULT challenge_ch1 ok", "`RESULT challenge_ch1 ok`",
                     "**RESULT challenge_ch1 ok**", "- RESULT challenge_ch1 ok"):
            self.assertTrue(b["_result_line_ok"](line, "challenge_ch1"), line)
        bad_lines = (
            "- RESULT challenge_ch1 fail",
            "RESULT challenge_ch1 ok，记录在案",
            "RESULT challenge_ch1 ok, run 123",
            "RESULT challenge_ch1: ok",
            "**RESULT challenge_ch1 fail**",
            "RESULT challenge_ch1: fail",
            "RESULT challenge_ch1:fail",
            "RESULT challenge_ch1 ok / fail",
            "RESULT challenge_ch1 ok | fail",
            "RESULT challenge_ch1 ok, but failed on macos",
            "RESULT challenge_ch1 ok failed",
            "RESULT challenge_ch1 ok，失败",
        )
        for line in bad_lines:
            self.assertFalse(b["_result_line_ok"](line, "challenge_ch1"), line)
        manifest = {"card": "P1-X77", "challenges": [
            {"id": "x", "when": "pr", "catches": "a"}]}
        trusted = [{"kind": "hidden", "when": "pr", "catches": "a"}]
        for line in bad_lines:
            body_line = line.replace("challenge_ch1", "challenge_x")
            errors = b["_trial_challenge_errors"](
                manifest, trusted, "RESULT challenge_x ok\n" + body_line + "\n",
                card_id="P1-X77")
            self.assertIn("RESULT is not ok", "\n".join(errors), (body_line, errors))

    def test_whitespace_only_script_is_result_only_for_trial(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x"}]
        manifest_ch = [{"id": "ch_ws", "when": "pr", "catches": "x", "script": " "}]
        manifest = {"card": "P1-X77", "challenges": manifest_ch}
        errors = b["_trial_challenge_errors"](
            manifest, trusted, "trial log\n", card_id="P1-X77")
        self.assertIn("missing RESULT challenge_ch_ws ok", "\n".join(errors), errors)
        errors = b["_trial_challenge_errors"](
            manifest, trusted, "RESULT challenge_ch_ws ok\n", card_id="P1-X77")
        self.assertEqual(errors, [], errors)
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp, trusted, manifest_ch, card=card)
            errors = b["run_round"](
                root, "P1-X77", base, head, check,
                str(pathlib.Path(tmp) / "o1.json"), "trial log\n")
            self.assertIn("missing RESULT challenge_ch_ws ok", "\n".join(errors), errors)
            errors = b["run_round"](
                root, "P1-X77", base, head, check,
                str(pathlib.Path(tmp) / "o2.json"), "RESULT challenge_ch_ws ok\n")
            self.assertEqual(errors, [], errors)

    def test_mixed_trial_mutation_patch_cases_replays_and_checks_materials(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"},
                          {"name": "x", "kind": "err"}],
                "owns": ["product.py", "product2.py"], "tests": [], "green_cmd": "true"}
        trusted = [{"kind": "mutation", "when": "pr", "catches": "x"}]
        challenges = [{"id": "ch_mut", "when": "pr", "catches": "x", "cases": ["x"],
                       "patch": "chk/mut.patch", "assertion": "product2 must say ok",
                       "passed": True, "exit": 0}]
        p1 = ("--- a/product2.py\n+++ b/product2.py\n@@ -1 +1 @@\n"
              "-OK = True\n+OK = False  # mutation challenge\n")
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp, trusted, challenges, card=card,
                check_extra={"chk/mut.patch": p1})
            errors = self._run_script_round(
                b, tmp, root, base, head, check, pr_body="trial log\n")
            self.assertEqual(errors, [], errors)
            data = json.loads((pathlib.Path(tmp) / "o.json").read_text(encoding="utf-8"))
            self.assertIn("ch_mut", data["selected"])
            rec = next(r for r in data["results"] if r["id"] == "ch_mut")
            self.assertEqual(rec["status"], "caught", rec)
        card2, trusted2, manifest = self._materials(
            {"patch": "ch1.patch", "cases": ["b_fail"],
             "assertion": "b_fail assertion", "passed": False, "exit": 1})
        card2 = dict(card2, kind="tests", runs=["trial@ubuntu-24.04"])
        errors = b["verify_materials"](card2, trusted2, manifest)
        joined = "\n".join(errors)
        self.assertIn("没有通过", joined, errors)
        self.assertIn("退出码不是 0", joined, errors)
        manifest["challenges"][0].update(passed=True, exit=0)
        self.assertEqual(b["verify_materials"](card2, trusted2, manifest), [])

    def test_verify_accepts_mixed_trial_outcomes_without_result_only_challenge(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"},
                          {"name": "x", "kind": "err"}],
                "owns": ["product.py", "product2.py"], "tests": [], "green_cmd": "true"}
        trusted = [
            {"kind": "hidden", "when": "pr", "catches": "x"},
            {"kind": "hidden", "when": "pr", "catches": "y"},
        ]
        challenges = [
            {"id": "ch_script", "when": "pr", "catches": "x", "cases": ["x"],
             "script": "chk/ch.sh", "bad": "chk/bad.patch",
             "red_says": "challenge went red"},
            {"id": "ch_plain", "when": "pr", "catches": "y"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp, trusted, challenges, card=card,
                check_extra={"chk/ch.sh": "echo hi\necho 'did 20 rows'\n"})
            errors = self._run_script_round(
                b, tmp, root, base, head, check,
                pr_body="RESULT challenge_ch_plain ok\n")
            self.assertEqual(errors, [], errors)
            outcomes = pathlib.Path(tmp) / "o.json"
            manifest_path = pathlib.Path(root) / "check.json"
            rc = b["main"](["verify", "--manifest", str(manifest_path),
                             "--outcomes", str(outcomes), "--head", head])
            self.assertEqual(rc, 0)

    def test_script_did_reads_stdout_last_line_ignoring_stderr(self):
        b = break_module()
        with tempfile.TemporaryDirectory() as tmp:
            rc, out, timed = b["_run_cmd"](
                tmp, "echo 'did 20 rows'; echo 'cargo warning' >&2")
            self.assertEqual(rc, 0)
            self.assertFalse(timed)
            self.assertEqual(b["_script_did"](out), 20)
            _, after, _ = b["_run_cmd"](tmp, "echo 'did 20 rows'\necho later")
            self.assertIsNone(b["_script_did"](after))
            _, stderr_only, _ = b["_run_cmd"](tmp, "echo 'did 20 rows' >&2")
            self.assertIsNone(b["_script_did"](stderr_only))
        self.assertIsNone(b["_script_did"]("did 20 rows\nmore\n"))

    def test_real_script_with_stderr_noise_passes(self):
        b = break_module()
        script = (
            "#!/usr/bin/env bash\n"
            "set -euo pipefail\n"
            "if grep -q 'VALUE = \"bad2\"' product.py; then\n"
            "  echo 'challenge went red'\n"
            "  exit 1\n"
            "fi\n"
            "echo 'did 20 rows'\n"
            "echo 'warning: noise on stderr' >&2\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "reference", "when": "pr", "catches": "x",
                  "how": "另造 20 行", "red": "不对"}],
                [{"id": "ch_real", "when": "pr", "catches": "x", "cases": ["x"],
                  "script": "chk/ch_real.sh", "bad": "chk/bad.patch",
                  "red_says": "challenge went red"}],
                check_extra={"chk/ch_real.sh": script})
            outcomes = pathlib.Path(tmp) / "o.json"
            b["run_round"](root, "P1-X77", base, head, check, str(outcomes))
            data = json.loads(outcomes.read_text(encoding="utf-8"))
            rec = next(r for r in data["results"] if r["id"] == "ch_real")
            self.assertEqual(rec["status"], "ok", rec)
            self.assertEqual(rec["before_exit"], 0)
            self.assertNotEqual(rec["patched_exit"], 0)
            self.assertEqual(rec["restored_exit"], 0)

    def test_trial_card_with_automated_cases_still_runs_break_checks(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"},
                          {"name": "x", "kind": "err"}],
                "owns": ["product.py", "product2.py"], "tests": [], "green_cmd": "true"}
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "reference", "when": "pr", "catches": "x",
                  "how": "另造 20 行", "red": "不对"}],
                [{"id": "ch1", "when": "pr", "catches": "x", "cases": ["x"],
                  "script": "chk/ch.sh", "bad": "chk/bad.patch",
                  "red_says": "challenge went red"}],
                check_extra={"chk/ch.sh": "echo hi\necho 'did 20 rows'\n"},
                card=card)
            errors = self._run_script_round(b, tmp, root, base, head, check,
                                            good_out="did 20 rows", pr_body="trial log\n")
            self.assertEqual(errors, [])
            data = json.loads((pathlib.Path(tmp) / "o.json").read_text(encoding="utf-8"))
            rec = next(r for r in data["results"] if r["id"] == "ch1")
            self.assertEqual(rec["status"], "ok")
    def test_bad_patch_compile_error_is_not_a_valid_red(self):
        b = break_module()
        for label, red_out in (
            ("rust", "error[E0425]: cannot find value `x`\nchallenge went red\n"),
            ("import", "ModuleNotFoundError: No module named 'agent_runtime'\nchallenge went red\n"),
            ("pytest", "ERROR collecting tests/test_x.py\nchallenge went red\n"),
            ("pytest_no_space", "ERROR collecting\nchallenge went red\n"),
            ("e_import", "E   ImportError: cannot import name x\nchallenge went red\n"),
            ("e_syntax", "E   SyntaxError: invalid syntax\nchallenge went red\n"),
            ("collection_count", "3 errors during collection\nchallenge went red\n"),
            ("collection_one", "1 error during collection\nchallenge went red\n"),
        ):
            with tempfile.TemporaryDirectory() as tmp:
                root, base, head, check = self._script_repo(
                    tmp,
                    [{"kind": "reference", "when": "pr", "catches": "x",
                      "how": "另造 20 行", "red": "不对"}],
                    [{"id": "ch_bad", "when": "pr", "catches": "x", "cases": ["x"],
                      "script": "chk/ch.sh", "bad": "chk/bad.patch",
                      "red_says": "challenge went red"}],
                    check_extra={"chk/ch.sh": "echo hi\necho 'did 20 rows'\n"})
                errors = self._run_script_round(b, tmp, root, base, head, check,
                                                good_out="did 20 rows", red_out=red_out)
                joined = "\n".join(errors)
                self.assertIn("challenge ch_bad never went red", joined, (label, errors))
                data = json.loads((pathlib.Path(tmp) / "o.json").read_text(encoding="utf-8"))
                rec = next(r for r in data["results"] if r["id"] == "ch_bad")
                self.assertEqual(rec["status"], "compile_error", label)
                self.assertFalse(rec["compiled"], label)

    def test_script_did_requires_at_least_one_and_no_manifest_guessing(self):
        b = break_module()
        self.assertNotIn("_challenge_did_min", b)
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "reference", "when": "pr", "catches": "x",
                  "how": "另造 20 行", "red": "不对"}],
                [{"id": "ch_zero", "when": "pr", "catches": "x", "cases": ["x"],
                  "script": "chk/ch.sh", "bad": "chk/bad.patch",
                  "red_says": "challenge went red"}],
                check_extra={"chk/ch.sh": "echo hi\necho 'did 0 rows'\n"})
            errors = self._run_script_round(b, tmp, root, base, head, check, good_out="did 0 rows")
            joined = "\n".join(errors)
            self.assertIn("ch_zero", joined, errors)
            self.assertIn("did 0 < 1", joined, errors)
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "reference", "when": "pr", "catches": "x",
                  "how": "另造 500 份", "red": "不对"}],
                [{"id": "ch_one", "when": "pr", "catches": "x", "cases": ["x"],
                  "script": "chk/ch.sh", "bad": "chk/bad.patch",
                  "red_says": "challenge went red"}],
                check_extra={"chk/ch.sh": "echo hi\necho 'did 1 row'\n"})
            errors = self._run_script_round(b, tmp, root, base, head, check, good_out="did 1 row")
            self.assertEqual(errors, [], errors)

    def test_trial_card_with_runs_requires_trusted_challenge_names(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        trusted = [
            {"kind": "hidden", "when": "pr", "catches": "x",
             "how": "另挑 15 条日常命令", "red": "结论不对"},
            {"kind": "mutation", "when": "pr", "catches": "y",
             "how": "删掉一行", "red": "还是全绿"},
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp, trusted, [{"id": "hidden", "when": "pr", "catches": "x"}], card=card)
            errors = b["run_round"](
                root, "P1-X77", base, head, check, str(pathlib.Path(tmp) / "o1.json"),
                "RESULT challenge_hidden ok\nRESULT challenge_mutation ok\n")
            self.assertIn("challenge mutation missing from check.json",
                          "\n".join(errors), errors)
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp, trusted,
                [{"id": "hidden", "when": "pr", "catches": "x"},
                 {"id": "mutation", "when": "pr", "catches": "y"}],
                card=card)
            errors = b["run_round"](
                root, "P1-X77", base, head, check, str(pathlib.Path(tmp) / "o2.json"),
                "RESULT challenge_hidden ok\n")
            self.assertIn("challenge mutation missing RESULT challenge_mutation ok",
                          "\n".join(errors), errors)
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp, trusted, [{"id": "made_up", "when": "pr", "catches": "z"}], card=card)
            errors = b["run_round"](
                root, "P1-X77", base, head, check, str(pathlib.Path(tmp) / "o3.json"),
                "RESULT challenge_made_up ok\n")
            joined = "\n".join(errors)
            self.assertIn("hidden", joined, errors)
            self.assertIn("mutation", joined, errors)
    def test_check_branch_missing_or_bad_check_json_is_red(self):
        b = break_module()
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x",
                    "how": "另挑 15 条日常命令", "red": "结论不对"}]
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp, trusted, [{"id": "hidden", "when": "pr", "catches": "x"}], card=card)
            out = str(pathlib.Path(tmp) / "o.json")
            errors = b["run_round"](root, "P1-X77", base, head, "origin/check/P1-X77", out)
            self.assertIn("没有复核分支", "\n".join(errors), errors)
            errors = b["run_round"](root, "P1-X77", base, head, head, out)
            self.assertIn("check 分支没有 check.json", "\n".join(errors), errors)
            git_repo(root, "checkout", "-b", "bad-json", check)
            write(root, "check.json", "{bad\n")
            git_repo(root, "add", "check.json")
            git_repo(root, "commit", "-m", "bad json")
            bad_json = git_repo(root, "rev-parse", "HEAD").stdout.strip()
            errors = b["run_round"](root, "P1-X77", base, head, bad_json, out)
            self.assertIn("check.json 读不懂", "\n".join(errors), errors)
            git_repo(root, "checkout", "-b", "bad-bind", check)
            manifest = json.loads((pathlib.Path(root) / "check.json").read_text(encoding="utf-8"))
            manifest["head"] = "0" * 40
            write(root, "check.json", json.dumps(manifest, ensure_ascii=False))
            git_repo(root, "add", "check.json")
            git_repo(root, "commit", "-m", "bad bind")
            bad_bind = git_repo(root, "rev-parse", "HEAD").stdout.strip()
            errors = b["run_round"](root, "P1-X77", base, head, bad_bind, out)
            self.assertIn("check.json: head", "\n".join(errors), errors)
        normal = {"id": "P1-X77", "owns": ["product.py", "product2.py"], "tests": [],
                  "cases": [{"name": "x", "kind": "err"}], "green_cmd": "true"}
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(tmp, trusted, [], card=normal)
            out = str(pathlib.Path(tmp) / "o.json")
            errors = b["run_round"](root, "P1-X77", base, head, "origin/check/P1-X77", out)
            self.assertIn("没有复核分支", "\n".join(errors), errors)
            errors = b["run_round"](root, "P1-X77", base, head, head, out)
            self.assertIn("check 分支没有 check.json", "\n".join(errors), errors)
            git_repo(root, "checkout", "-b", "bad-json", check)
            write(root, "check.json", "{bad\n")
            git_repo(root, "add", "check.json")
            git_repo(root, "commit", "-m", "bad json")
            bad_json = git_repo(root, "rev-parse", "HEAD").stdout.strip()
            errors = b["run_round"](root, "P1-X77", base, head, bad_json, out)
            self.assertIn("check.json 读不懂", "\n".join(errors), errors)
    def test_script_runner_five_forms_need_new_tests_and_old_test_red(self):
        b = break_module()
        self.assertNotIn("_script_reruns_existing_tests", b)
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "hidden", "when": "pr", "catches": "x",
                  "how": "另造 20 行", "red": "不对"}],
                [],
                base_extra={"crates/x/tests/old.rs": "# old\n"},
                check_extra={"crates/x/tests/new_chal.rs": "# new\n"})
            forms = (
                "cargo test --test old\n",
                "cargo nextest run --test old\n",
                "cargo foo test --test old\n",
                "python3 -m unittest tools.tests.test_checks\n",
                "python3 -m pytest tools/tests/test_checks.py\n",
                "pytest tools/tests/test_checks.py\n",
                "python3 test_new_runner.py\n",
            )
            for script in forms:
                script = script + "cp x/new_chal.rs crates/x/tests/new_chal.rs\n"
                self.assertFalse(
                    b["_script_new_tests_ok"](script, [], {}, root, check, head), script)
                self.assertFalse(
                    b["_script_new_tests_ok"](script, [], {"new_tests": []}, root, check, head),
                    script)
                self.assertFalse(
                    b["_script_new_tests_ok"](script, [],
                                              {"new_tests": ["crates/x/tests/missing.rs"]},
                                              root, check, head), script)
                self.assertFalse(
                    b["_script_new_tests_ok"](script, [],
                                              {"new_tests": ["crates/x/src/main.rs"]},
                                              root, check, head), script)
                self.assertFalse(
                    b["_script_new_tests_ok"](script, [],
                                              {"new_tests": ["crates/x/tests/new_chal.rs",
                                                             "crates/x/tests/old.rs"]},
                                              root, check, head), script)
                self.assertTrue(
                    b["_script_new_tests_ok"](script, [],
                                              {"new_tests": ["crates/x/tests/new_chal.rs"]},
                                              root, check, head), script)
            self.assertTrue(b["_script_new_tests_ok"]("echo hi\n", [], {}, root, check, head))
            self.assertTrue(b["_script_new_tests_ok"]("cargo build --release\n", [], {}, root, check, head))
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "hidden", "when": "pr", "catches": "x",
                  "how": "另造 20 行", "red": "不对"}],
                [{"id": "ch_rerun", "when": "pr", "catches": "x", "cases": ["x"],
                  "script": "chk/ch.sh", "bad": "chk/bad.patch",
                  "red_says": "challenge went red"}],
                base_extra={"crates/x/tests/old.rs": "# old\n"},
                check_extra={"chk/ch.sh": "cargo test --test old\necho 'did 1 check'\n"})
            errors = self._run_script_round(b, tmp, root, base, head, check, good_out="did 1 check")
            self.assertIn("challenge ch_rerun reruns tests that are already there",
                          "\n".join(errors), errors)
    def test_bad_patch_without_owns_rejects_tools_and_testkit(self):
        b = break_module()
        bare = {"id": "P15-F20"}
        challenges = [{"catches": "x"}]
        for path in ("tools/break.py", "tools/check_paths.py",
                     "model/gen_vectors.py", "tools/tests/test_checks.py", "README.md"):
            self.assertFalse(b["_is_bad_patch_file"](path, bare, challenges), path)
        self.assertTrue(b["_is_bad_patch_file"]("tools/inject.py", bare, challenges))
        self.assertTrue(b["_is_bad_patch_file"]("crates/agent-runner/src/lib.rs", bare, challenges))
        self.assertTrue(b["_is_bad_patch_file"]("crates/agent-runner/src/lib.rs", bare))
        self.assertFalse(b["_is_bad_patch_file"]("crates/agent-runtime/src/testkit/mod.rs",
                                                 bare, challenges))
        card = {"id": "P1-X77", "owns": ["product.py", "product2.py"], "tests": [],
                "cases": [{"name": "x", "kind": "err"}], "green_cmd": "true"}
        for label, target, scope_status in (
                ("tools", "tools/break.py", "patch_failed"),
                ("testkit", "crates/agent-runtime/src/testkit/mod.rs", "patch_failed"),
                ("crate", "crates/agent-kernel/src/lib.rs", "survived")):
            with tempfile.TemporaryDirectory() as tmp:
                patch = ("--- a/%s\n+++ b/%s\n@@ -1 +1 @@\n-old\n+new\n"
                         % (target, target))
                root, base, head, check = self._script_repo(
                    tmp,
                    [{"kind": "reference", "when": "pr", "catches": "x",
                      "how": "另造 20 行", "red": "不对"}],
                    [{"id": "ch_bad_scope", "when": "pr", "catches": "x", "cases": ["x"],
                      "script": "chk/ch.sh", "bad": "chk/bad.patch",
                      "red_says": "challenge went red"}],
                    card=card,
                    base_extra={target: "old\n"},
                    check_extra={"chk/ch.sh": "echo hi\necho 'did 20 rows'\n",
                                 "chk/bad.patch": patch})
                errors = self._run_script_round(b, tmp, root, base, head, check,
                                                good_out="did 20 rows")
                joined = "\n".join(errors)
                self.assertIn("ch_bad_scope", joined, (label, errors))
                self.assertIn("never went red", joined, (label, errors))
                data = json.loads((pathlib.Path(tmp) / "o.json").read_text(encoding="utf-8"))
                rec = next(r for r in data["results"] if r["id"] == "ch_bad_scope")
                self.assertEqual(rec["status"], scope_status, (label, errors, rec))
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "reference", "when": "pr", "catches": "x",
                  "how": "另造 20 行", "red": "不对"}],
                [{"id": "ch_product", "when": "pr", "catches": "x", "cases": ["x"],
                  "script": "chk/ch.sh", "bad": "chk/bad.patch",
                  "red_says": "challenge went red"}],
                card=dict(card, owns=["product.py", "product2.py",
                                      "crates/agent-runner/src/lib.rs"]),
                head_extra={"crates/agent-runner/src/lib.rs": "VALUE = ok\n"},
                check_extra={
                    "chk/ch.sh": ("#!/usr/bin/env bash\n"
                                  "if grep -q 'VALUE = \"bad\"' crates/agent-runner/src/lib.rs; then\n"
                                  "  echo 'challenge went red'\n"
                                  "  exit 1\n"
                                  "fi\n"
                                  "echo 'did 1 check'\n"),
                    "chk/bad.patch": ("--- a/crates/agent-runner/src/lib.rs\n"
                                      "+++ b/crates/agent-runner/src/lib.rs\n"
                                      "@@ -1 +1 @@\n"
                                      "-VALUE = ok\n+VALUE = \"bad\"\n"),
                })
            outcomes = pathlib.Path(tmp) / "o.json"
            globs = b["run_round"].__globals__
            original = globs["_run_cmd"]

            def fake(cwd, cmd, timeout=1200, env=None):
                cwd = pathlib.Path(cwd)
                p1 = cwd / "product.py"
                p2 = cwd / "product2.py"
                lib = cwd / "crates/agent-runner/src/lib.rs"
                t1 = p1.read_text(encoding="utf-8") if p1.exists() else ""
                t2 = p2.read_text(encoding="utf-8") if p2.exists() else ""
                tl = lib.read_text(encoding="utf-8") if lib.exists() else ""
                if 'VALUE = "bad"' in t1 or 'VALUE = "worse"' in t1:
                    return 1, ("test x ... FAILED\n---- x stdout ----\n"
                               "thread 'x' panicked at a.rs:1:1:\nproduct must say ok\n"), False
                if "OK = False" in t2:
                    return 1, ("test x ... FAILED\n---- x stdout ----\n"
                               "thread 'x' panicked at a.rs:1:1:\nproduct2 must say ok\n"), False
                if 'VALUE = "bad"' in tl:
                    return 1, "challenge went red\n", False
                return 0, "did 1 check\n", False

            globs["_run_cmd"] = fake
            try:
                errors = b["run_round"](root, "P1-X77", base, head, check, str(outcomes))
            finally:
                globs["_run_cmd"] = original
            self.assertEqual(errors, [], errors)
    def test_ordinary_patch_only_refuses_test_files(self):
        b = break_module()
        card = {"id": "P1-X77", "owns": ["product.py", "product2.py"], "tests": [],
                "cases": [{"name": "x", "kind": "err"}], "green_cmd": "true"}
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp, [], [], card=card,
                base_extra={"crates/agent-kernel/src/lib.rs": "old\n"})
            manifest = json.loads((pathlib.Path(root) / "check.json").read_text(encoding="utf-8"))
            manifest["patches"] = [
                {"id": "p1", "file": "crates/agent-kernel/src/lib.rs", "line": 1,
                 "cases": ["x"], "assertion": "product must say ok", "patch": "chk/p1.patch"},
                {"id": "p2", "file": "product2.py", "line": 1,
                 "cases": ["x"], "assertion": "product2 must say ok", "patch": "chk/p2.patch"},
                {"id": "rej", "file": "product.py", "line": 1, "reject": True,
                 "cases": ["x"], "assertion": "product must say ok", "patch": "chk/rej.patch"},
            ]
            manifest["challenges"] = []
            (pathlib.Path(root) / "check.json").write_text(
                json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            (pathlib.Path(root) / "chk/p1.patch").write_text(
                "--- a/crates/agent-kernel/src/lib.rs\n"
                "+++ b/crates/agent-kernel/src/lib.rs\n"
                "@@ -1 +1 @@\n-old\n+new\n", encoding="utf-8")
            git_repo(root, "add", ".")
            git_repo(root, "commit", "-m", "check ordinary patch")
            check = git_repo(root, "rev-parse", "HEAD").stdout.strip()
            errors = self._run_script_round(b, tmp, root, base, head, check)
            data = json.loads((pathlib.Path(tmp) / "o.json").read_text(encoding="utf-8"))
            rec = next(r for r in data["results"] if r["id"] == "p1")
            self.assertEqual(rec["status"], "survived", (errors, rec))

    def test_good_tree_output_containing_red_says_is_not_valid_red(self):
        b = break_module()
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "reference", "when": "pr", "catches": "x",
                  "how": "另造 20 行", "red": "不对"}],
                [{"id": "ch_bad_good", "when": "pr", "catches": "x", "cases": ["x"],
                  "script": "chk/ch.sh", "bad": "chk/bad.patch",
                  "red_says": "challenge went red"}],
                check_extra={"chk/ch.sh": "echo hi\n"})
            errors = self._run_script_round(
                b, tmp, root, base, head, check,
                good_out="challenge went red\ndid 20 rows",
                red_out="challenge went red\n")
            joined = "\n".join(errors)
            self.assertIn("challenge ch_bad_good never went red: red_says is already printed on the good tree", joined, errors)
            data = json.loads((pathlib.Path(tmp) / "o.json").read_text(encoding="utf-8"))
            rec = next(r for r in data["results"] if r["id"] == "ch_bad_good")
            self.assertIn("red_says is already printed on the good tree", rec["message"])
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "reference", "when": "pr", "catches": "x",
                  "how": "另造 20 行", "red": "不对"}],
                [{"id": "ch_good", "when": "pr", "catches": "x", "cases": ["x"],
                  "script": "chk/ch.sh", "bad": "chk/bad.patch",
                  "red_says": "challenge went red"}],
                check_extra={"chk/ch.sh": "echo hi\n"})
            errors = self._run_script_round(
                b, tmp, root, base, head, check,
                good_out="did 20 rows", red_out="challenge went red\n")
            self.assertEqual(errors, [], errors)

    def test_check_json_case_and_kind_ignored_trusted_manifest_kind_wins(self):
        b = break_module()
        card, trusted, manifest = self._materials(
            {"patch": "ch1.patch", "cases": ["b_fail"], "passed": True, "exit": 0})
        self.assertEqual(b["verify_materials"](card, trusted, manifest), [])
        manifest["challenges"][0].update({"kind": "pair", "case": "made_up_case"})
        self.assertEqual(b["verify_materials"](card, trusted, manifest), [])
        no_kind = [{"when": "pr", "catches": "x"}]
        errs = b["verify_materials"](card, no_kind, manifest)
        self.assertTrue(any("kind 认不得" in e for e in errs), errs)

    def test_ci_mutants_fetches_pr_body_with_token_only_on_fetch_step(self):
        ci = (TOOLS.parent / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        blocks = re.split(r"(?m)^(?=  [a-z0-9-]+:\s*$)", ci)
        mutants = next(x for x in blocks if x.startswith("  mutants:"))
        self.assertIn("pull-requests: read", mutants)
        steps = re.split(r"(?m)^      - name: ", mutants)
        fetch = next(x for x in steps if x.startswith("pr body\n"))
        run_step = next(x for x in steps if x.startswith("break.py\n"))
        self.assertIn("GH_TOKEN: ${{ github.token }}", fetch)
        self.assertIn("gh api", fetch)
        self.assertIn("--jq .body", fetch)
        self.assertIn('$RUNNER_TEMP/pr-body.txt', fetch)
        self.assertIn('--pr-body "$RUNNER_TEMP/pr-body.txt"', run_step)
        self.assertNotIn("GH_TOKEN", run_step)
        self.assertNotIn("github.token", run_step)
        self.assertNotIn("GH_TOKEN", mutants.split("steps:", 1)[0])
        self.assertNotIn("github.token", mutants.split("steps:", 1)[0])
        allowed = {"pr body", "download first-round junit", "proof and check_tdd"}
        marked = []
        for step in steps[1:]:
            name = step.split("\n", 1)[0].strip()
            if "github.token" in step:
                marked.append(name)
        self.assertEqual(sorted(marked), sorted(allowed))
        self.assertNotIn("github.token", steps[0])

    def test_pr_body_file_option_used_by_run_even_with_env(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x",
                    "how": "另挑 15 条日常命令", "red": "结论不对"}]
        manifest = [{"id": "hidden", "when": "pr", "catches": "x"}]
        saved = {k: os.environ.get(k) for k in ("OA_PR_BODY", "GITHUB_EVENT_PATH")}
        try:
            os.environ["OA_PR_BODY"] = "trial log\n"
            os.environ.pop("GITHUB_EVENT_PATH", None)
            with tempfile.TemporaryDirectory() as tmp:
                root, base, head, check = self._script_repo(tmp, trusted, manifest, card=card)
                body = pathlib.Path(tmp) / "pr-body.txt"
                body.write_text("trial log\nRESULT challenge_hidden ok\n", encoding="utf-8")
                out = pathlib.Path(tmp) / "o1.json"
                rc = b["main"](["run", "--repo", root, "--card", "P1-X77",
                                "--base", base, "--head", head, "--check", check,
                                "--outcomes", str(out), "--pr-body", str(body)])
                self.assertEqual(rc, 0)
                rc = b["main"](["run", "--repo", root, "--card", "P1-X77",
                                "--base", base, "--head", head, "--check", check,
                                "--outcomes", str(pathlib.Path(tmp) / "o2.json")])
                self.assertNotEqual(rc, 0)
                rc = b["main"](["run", "--repo", root, "--card", "P1-X77",
                                "--base", base, "--head", head, "--check", check,
                                "--outcomes", str(pathlib.Path(tmp) / "o3.json"),
                                "--pr-body", str(pathlib.Path(tmp) / "missing.txt")])
                self.assertNotEqual(rc, 0)
                self.assertNotIn("_PR_BODY_FILE", b)
                self.assertNotIn("_pr_body_text", b)
        finally:
            for k, v in saved.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    def _trial_repo(self, tmp, card, trusted, manifest_challenges, registry_text="missing",
                    manifest_card=None):
        root = pathlib.Path(tmp) / "r"
        root.mkdir()
        git_repo(str(root), "init", "-b", "main")
        write(root, "docs/tasks/cards.json", json.dumps({"tasks": [card]}, ensure_ascii=False))
        if registry_text == "valid":
            write(root, "docs/tasks/_p15-challenges.json",
                  json.dumps({"challenges": {card["id"]: trusted}}, ensure_ascii=False))
        elif registry_text not in (None, "missing"):
            write(root, "docs/tasks/_p15-challenges.json", registry_text)
        write(root, "product.py", 'VALUE = "ok"\n')
        git_repo(str(root), "add", ".")
        git_repo(str(root), "commit", "-m", "base")
        base = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
        write(root, "feature.txt", "new\n")
        git_repo(str(root), "add", "feature.txt")
        git_repo(str(root), "commit", "-m", "head")
        head = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
        check_json = {"card": manifest_card or card["id"], "base": base, "head": head,
                      "patches": [], "challenges": manifest_challenges}
        write(root, "check.json", json.dumps(check_json, ensure_ascii=False))
        git_repo(str(root), "checkout", "-b", f"check/{card['id']}")
        git_repo(str(root), "add", ".")
        git_repo(str(root), "commit", "-m", "check")
        check = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
        return str(root), base, head, check

    def test_trial_only_reports_missing_or_unreadable_registry(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        for label, registry in (("missing", "missing"), ("bad_json", "{bad\n")):
            with tempfile.TemporaryDirectory() as tmp:
                root, base, head, check = self._trial_repo(
                    tmp, card, [], [{"id": "made_up", "when": "pr", "catches": "x"}],
                    registry_text=registry)
                errors = b["run_round"](root, "P1-X77", base, head, check,
                                        str(pathlib.Path(tmp) / "o.json"),
                                        "RESULT challenge_made_up ok\n")
                joined = "\n".join(errors)
                expected = "可信历史里没有挑战清单" if label == "missing" else "挑战清单读不了"
                self.assertIn(expected, joined, (label, errors))

    def test_trial_only_checks_card_id_and_duplicate_challenge_ids(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        trusted = [{"id": "hidden", "when": "pr", "catches": "x"}]
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._trial_repo(
                tmp, card, trusted, [{"id": "hidden", "when": "pr", "catches": "x"}],
                registry_text="valid", manifest_card="P9-Z99")
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o1.json"),
                                    "RESULT challenge_hidden ok\n")
            self.assertIn("check.json: 卡号不对", "\n".join(errors), errors)
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._trial_repo(
                tmp, card, trusted,
                [{"id": "c", "when": "pr", "catches": "x"},
                 {"id": "c", "when": "pr", "catches": "y"}],
                registry_text="valid")
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o2.json"),
                                    "RESULT challenge_c ok\n")
            self.assertIn("挑战 c: 重复", "\n".join(errors), errors)


    def test_new_tests_accepts_real_check_branch_test_path(self):
        b = break_module()
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "reference", "when": "pr", "catches": "x"}], [],
                check_extra={"check/P1-X47/challenges/ch02_cut_threads.rs": "# new test\n",
                             "check/P1-X47/check.json": "{}\n"})
            script = "git show check/P1-X47/challenges/ch02_cut_threads.rs > crates/x/tests/new_chal.rs\ncargo test --test new_chal\n"
            self.assertTrue(b["_script_new_tests_ok"](
                script, [], {"new_tests": ["check/P1-X47/challenges/ch02_cut_threads.rs"]},
                root, check, head))
            self.assertFalse(b["_script_new_tests_ok"](
                script, [], {"new_tests": ["check/P1-X47/check.json"]}, root, check, head))
            self.assertFalse(b["_script_new_tests_ok"](
                script, [], {"new_tests": ["check/P1-X47/challenges/new_chal.txt"]},
                root, check, head))

    def test_cases_mutation_patch_scope_rejects_fixtures_testkit_ci_and_unowned(self):
        b = break_module()
        card = {"id": "P1-X77", "owns": ["product.py"], "tests": []}
        self.assertFalse(b["_is_bad_patch_file"]("crates/a/src/testkit/fake.rs", card))
        self.assertFalse(b["_is_bad_patch_file"]("crates/a/src/testkit/fake.rs",
                                                 {"id": "P1-X77", "kind": "tests"}))
        self.assertFalse(b["_is_bad_patch_file"]("tests/data/a.json", card))
        self.assertFalse(b["_is_bad_patch_file"]("crates/a/tests/fake.rs", card))
        self.assertFalse(b["_is_bad_patch_file"]("check/scope.json", card))
        self.assertFalse(b["_is_bad_patch_file"](".github/workflows/ci.yml", card))
        self.assertFalse(b["_is_bad_patch_file"]("tools/foo.py", card))
        targets = (
            ("tests/data/a.json", "{}\n"),
            ("check/scope.json", "{}\n"),
            (".github/workflows/ci.yml", "name: ci\n"),
            ("tools/foo.py", "x\n"),
        )
        for path, content in targets:
            with tempfile.TemporaryDirectory() as tmp:
                patch = (f"--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n"
                         f"-{content.splitlines()[0]}\n+changed\n")
                root, base, head, check = self._script_repo(
                    tmp,
                    [{"kind": "mutation", "when": "pr", "catches": "x"}],
                    [{"id": "ch_mut", "when": "pr", "catches": "x", "cases": ["x"],
                      "bad": "chk/scope.patch", "assertion": "product must say ok",
                      "passed": True, "exit": 0}],
                    base_extra={path: content},
                    check_extra={"chk/scope.patch": patch})
                errors = self._run_script_round(b, tmp, root, base, head, check)
                data = json.loads((pathlib.Path(tmp) / "o.json").read_text(encoding="utf-8"))
                rec = next(r for r in data["results"] if r["id"] == "ch_mut")
                self.assertEqual(rec["status"], "patch_failed", (path, errors, rec))
                self.assertIn("不是产品的文件", rec["message"], (path, rec))
                self.assertTrue(errors, path)

    def test_challenge_patch_and_bad_conflict_is_red(self):
        b = break_module()
        card, challenges, manifest = self._materials(
            {"patch": "ch1.patch", "bad": "ch2.patch", "assertion": "script assertion",
             "script": "check/run.sh"})
        errs = b["verify_materials"](card, challenges, manifest)
        self.assertTrue(any("patch 和 bad 不一致" in e for e in errs), errs)
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "mutation", "when": "pr", "catches": "x"}],
                [{"id": "ch_conflict", "when": "pr", "catches": "x", "cases": ["x"],
                  "patch": "chk/patch.patch", "bad": "chk/bad.patch",
                  "assertion": "product must say ok", "passed": True, "exit": 0}],
                check_extra={"chk/patch.patch": "--- a/product.py\n+++ b/product.py\n@@ -1 +1 @@\n-VALUE = \"ok\"\n+VALUE = \"bad2\"\n"})
            errors = self._run_script_round(b, tmp, root, base, head, check)
            self.assertIn("patch 和 bad 不一致", "\n".join(errors), errors)

    def test_verify_reports_manifest_field_conflicts(self):
        import contextlib
        import io
        b = break_module()
        cases = [
            ({"assertion": "one message", "red_says": "other message"},
             "assertion 和 red_says 不一致"),
            ({"patch": "chk/patch.patch", "bad": "chk/bad.patch"},
             "patch 和 bad 不一致"),
        ]
        for extra, message in cases:
            with tempfile.TemporaryDirectory() as tmp:
                manifest = {"base": "b" * 40, "head": "h" * 40, "patches": [],
                            "challenges": [{"id": "ch1", "when": "pr",
                                              "catches": "x", "cases": ["x"],
                                              "script": "chk/ch.sh", **extra}]}
                outcomes = {"base": "b" * 40, "head": "h" * 40, "check": "c" * 40,
                            "selected": ["ch1"], "results": []}
                mpath = pathlib.Path(tmp) / "manifest.json"
                opath = pathlib.Path(tmp) / "outcomes.json"
                mpath.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
                opath.write_text(json.dumps(outcomes, ensure_ascii=False), encoding="utf-8")
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = b["main"](["verify", "--manifest", str(mpath),
                                    "--outcomes", str(opath), "--head", "h" * 40])
                self.assertNotEqual(rc, 0, message)
                self.assertIn(message, buf.getvalue(), buf.getvalue())

    def test_challenge_assertion_and_red_says_conflict_is_red(self):
        b = break_module()
        card, challenges, manifest = self._materials(
            {"patch": "ch1.patch", "assertion": "one message", "red_says": "other message",
             "script": "check/run.sh"})
        errs = b["verify_materials"](card, challenges, manifest)
        self.assertTrue(any("assertion 和 red_says 不一致" in e for e in errs), errs)
        card, challenges, manifest = self._materials(
            {"patch": "ch1.patch", "assertion": " one message ", "red_says": "one message",
             "script": "check/run.sh"})
        self.assertEqual(b["verify_materials"](card, challenges, manifest), [])
        self.assertEqual(manifest["challenges"][0]["assertion"], "one message")
        self.assertEqual(manifest["challenges"][0]["red_says"], "one message")
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp,
                [{"kind": "mutation", "when": "pr", "catches": "x"}],
                [{"id": "ch_conflict", "when": "pr", "catches": "x", "cases": ["x"],
                  "patch": "chk/bad.patch", "assertion": "one message",
                  "red_says": "other message", "passed": True, "exit": 0}])
            errors = self._run_script_round(b, tmp, root, base, head, check)
            self.assertIn("assertion 和 red_says 不一致", "\n".join(errors), errors)

    def test_real_p15_d27_rerun_samples_blocked_by_new_tests_rule(self):
        b = break_module()
        for path in ("check/P15-D27/challenges/ch_hidden_20lines.sh",
                     "check/P15-D27/challenges/ch_cut_10bytes.sh"):
            script = self._real_check_script("P15-D27", path)
            with tempfile.TemporaryDirectory() as tmp:
                root, base, head, check = self._script_repo(
                    tmp,
                    [{"kind": "hidden", "when": "pr", "catches": "x"}],
                    [{"id": "ch_rerun", "when": "pr", "catches": "x", "cases": ["x"],
                      "script": "chk/ch.sh", "bad": "chk/bad.patch",
                      "red_says": "challenge went red"}],
                    check_extra={"chk/ch.sh": script})
                errors = self._run_script_round(b, tmp, root, base, head, check)
                joined = "\n".join(errors)
                self.assertIn("challenge ch_rerun reruns tests that are already there",
                              joined, (path, errors))
                self.assertFalse(b["_script_new_tests_ok"](script, [], {}, root, check, head), path)

    def test_verify_rejects_result_only_challenge_on_ordinary_card(self):
        import contextlib
        import io
        b = break_module()
        card = {"id": "P1-X77", "owns": ["product.py"], "tests": [],
                "cases": [{"name": "x", "kind": "err"}], "green_cmd": "true"}
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            root.mkdir()
            git_repo(str(root), "init", "-b", "main")
            write(root, "docs/tasks/cards.json",
                  json.dumps({"tasks": [card]}, ensure_ascii=False))
            git_repo(str(root), "add", ".")
            git_repo(str(root), "commit", "-m", "base")
            head = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
            manifest = {"card": "P1-X77", "base": "b" * 40, "head": head,
                        "patches": [],
                        "challenges": [{"id": "ch1", "when": "pr", "catches": "x"}]}
            outcomes = {"base": "b" * 40, "head": head, "check": "c" * 40,
                        "selected": [], "results": []}
            mpath = root / "manifest.json"
            opath = root / "outcomes.json"
            mpath.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            opath.write_text(json.dumps(outcomes, ensure_ascii=False), encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = b["main"](["verify", "--manifest", str(mpath),
                                "--outcomes", str(opath), "--head", head])
            self.assertNotEqual(rc, 0)
            self.assertIn("script", buf.getvalue())
            self.assertIn("cases", buf.getvalue())
            self.assertIn("没有运行记录", buf.getvalue())
        trial_card = {"id": "P1-X78", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                      "owns": ["product.py"], "tests": [],
                      "cases": [{"name": "x", "kind": "ok", "run": "trial"}]}
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            root.mkdir()
            git_repo(str(root), "init", "-b", "main")
            write(root, "docs/tasks/cards.json",
                  json.dumps({"tasks": [trial_card]}, ensure_ascii=False))
            git_repo(str(root), "add", ".")
            git_repo(str(root), "commit", "-m", "base")
            head = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
            manifest = {"card": "P1-X78", "base": head, "head": head,
                        "patches": [],
                        "challenges": [{"id": "ch1", "when": "pr", "catches": "x"}]}
            outcomes = {"skip": "trial challenges ok", "base": head, "head": head,
                        "check": "c" * 40}
            mpath = root / "manifest.json"
            opath = root / "outcomes.json"
            mpath.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            opath.write_text(json.dumps(outcomes, ensure_ascii=False), encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = b["main"](["verify", "--manifest", str(mpath),
                                "--outcomes", str(opath), "--head", head])
            self.assertEqual(rc, 0, buf.getvalue())

    def test_challenge_docs_describe_new_rules(self):
        data = json.loads((TOOLS.parent / "docs/tasks/_p15-challenges.json")
                          .read_text(encoding="utf-8"))
        self.assertEqual(data.get("notes"), "见《06》5.1")
        header = (TOOLS.parent / "tools/break.py").read_text(encoding="utf-8").split('"""')[1]
        for token in ("bad", "red_says", "new_tests"):
            self.assertIn(token, header)
        workflow = (TOOLS.parent / "docs/proposals/p15/06-workflow.md").read_text(encoding="utf-8")
        section = workflow.split("### 5.1", 1)[1].split("## 6", 1)[0]
        for token in ("bad", "red_says", "new_tests", "did", "RESULT challenge_",
                      "P15-D01", "P15-D27", "P15-D36", "check/P1-X47", "files",
                      "有脚本的挑战只重放", "没脚本的挑战才要 PR 正文写"):
            self.assertIn(token, section)
    def test_real_pure_test_card_ordinary_patch_targets_allowed(self):
        b = break_module()
        cards = {}
        for path in sorted((TOOLS.parent / "docs" / "tasks").glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            tasks = data.get("tasks") if isinstance(data, dict) else None
            if isinstance(tasks, list):
                for card in tasks:
                    if isinstance(card, dict) and card.get("id"):
                        cards.setdefault(card["id"], card)
        challenges = json.loads((TOOLS.parent / "docs/tasks/_p15-challenges.json")
                                .read_text(encoding="utf-8")).get("challenges", {})
        targets = {
            "P15-F20": ["crates/agent-flow/src/report.rs"],
            "P15-F21": ["crates/agent-flow/src/evolve.rs"],
            "P15-M36": ["crates/agent-runner/src/setup/plan.rs",
                         "crates/agent-runner/src/drive/worker.rs"],
            "P15-N22": ["crates/agent-cli/src/memory/scenes.rs"],
            "P15-D41": ["tests/data/packs/sample-factory/pack.toml"],
            "P15-B29": ["crates/agent-kernel/src/lib.rs", "packs/web/pack.toml",
                         "install/install.sh", "clients/js/openagent.js",
                         "tools/inject.py"],
            "P15-X23": ["crates/agent-runner/src/lib.rs"],
            "P15-X27": ["crates/agent-runner/src/lib.rs"],
            "P15-X28": ["crates/agent-std/src/lib.rs"],
            "P15-X29": ["crates/agent-cli/src/main.rs"],
            "P15-X30": ["crates/agent-gateway/ui/app.js"],
            "P15-X42": ["crates/agent-runner/src/lib.rs"],
        }
        for cid, paths in targets.items():
            card = cards[cid]
            for path in paths:
                self.assertTrue(b["_is_mutation_patch_file"](path, card, challenges.get(cid)),
                                (cid, path))
        self.assertTrue(b["_is_bad_patch_file"](
            "tests/data/packs/sample-factory/pack.toml", cards["P15-D41"]))

    def test_test_only_card_ordinary_patch_replays(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "owns": [], "edits": ["docs/guide/extend.md"],
                "tests": ["tests/consumer/tests/extra.rs"],
                "cases": [{"name": "x", "kind": "err"}], "green_cmd": "true"}
        files = ["crates/agent-kernel/src/a.rs", "crates/agent-kernel/src/b.rs",
                 "crates/agent-kernel/src/c.rs"]
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp, [], [], card=card,
                base_extra={f: "old\n" for f in files})
            manifest = json.loads((pathlib.Path(root) / "check.json").read_text(encoding="utf-8"))
            manifest["patches"] = [
                {"id": "p1", "file": files[0], "line": 1, "cases": ["x"],
                 "assertion": "boom", "patch": "chk/p1.patch"},
                {"id": "p2", "file": files[1], "line": 1, "cases": ["x"],
                 "assertion": "boom", "patch": "chk/p2.patch"},
                {"id": "rej", "file": files[2], "line": 1, "reject": True, "cases": ["x"],
                 "assertion": "boom", "patch": "chk/rej.patch"},
            ]
            manifest["challenges"] = []
            (pathlib.Path(root) / "check.json").write_text(
                json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            for pid, rel in (("p1", files[0]), ("p2", files[1]), ("rej", files[2])):
                (pathlib.Path(root) / f"chk/{pid}.patch").write_text(
                    f"--- a/{rel}\n+++ b/{rel}\n@@ -1 +1 @@\n-old\n+new\n",
                    encoding="utf-8")
            git_repo(root, "add", ".")
            git_repo(root, "commit", "-m", "check pure test")
            check = git_repo(root, "rev-parse", "HEAD").stdout.strip()
            globs = b["run_round"].__globals__
            original = globs["_run_cmd"]

            def fake(cwd, cmd, timeout=1200, env=None):
                cwd = pathlib.Path(cwd)
                for rel in files:
                    path = cwd / rel
                    if path.exists() and path.read_text(encoding="utf-8") != "old\n":
                        return 1, ("test x ... FAILED\n---- x stdout ----\n"
                                   "thread 'x' panicked at a.rs:1:1:\nboom\n"), False
                return 0, "", False

            globs["_run_cmd"] = fake
            try:
                errors = b["run_round"](root, "P1-X77", base, head, check,
                                        str(pathlib.Path(tmp) / "o.json"))
            finally:
                globs["_run_cmd"] = original
            data = json.loads((pathlib.Path(tmp) / "o.json").read_text(encoding="utf-8"))
            for pid in ("p1", "p2", "rej"):
                rec = next(r for r in data["results"] if r["id"] == pid)
                self.assertEqual(rec["status"], "caught", (pid, errors, rec))
            self.assertEqual(errors, [], errors)

    def test_bad_patch_only_allows_fixture_when_card_ships_nothing(self):
        b = break_module()
        cards = {}
        for path in sorted((TOOLS.parent / "docs" / "tasks").glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            tasks = data.get("tasks") if isinstance(data, dict) else None
            if isinstance(tasks, list):
                for card in tasks:
                    if isinstance(card, dict) and card.get("id"):
                        cards.setdefault(card["id"], card)
        for cid, path in (
            ("P15-D22", "tests/world/world.py"),
            ("P15-D33", "tests/world/world.py"),
            ("P15-D41", "tests/data/packs/sample-factory/pack.toml"),
        ):
            card = cards[cid]
            self.assertTrue(b["_is_fixture_path"](path, card), (cid, path))
            self.assertTrue(b["_is_bad_patch_file"](path, card), (cid, path))
        own = {"id": "P15-T91", "kind": "tests",
               "owns": ["tests/world/world.py"], "edits": ["tests/world/world.py"],
               "tests": ["tests/world/test_world.py"]}
        self.assertTrue(b["_is_fixture_path"]("tests/world/world.py", own))
        self.assertTrue(b["_is_bad_patch_file"]("tests/world/world.py", own))
        self.assertTrue(b["_is_mutation_patch_file"]("tests/world/world.py", own))
        self.assertTrue(b["_is_fixture_path"]("tools/tests/test_checks.py", own))
        self.assertFalse(b["_is_bad_patch_file"]("tools/tests/test_checks.py", own))
        workflow = (TOOLS.parent / "docs/proposals/p15/06-workflow.md").read_text(encoding="utf-8")
        section = workflow.split("### 5.1", 1)[1].split("## 6", 1)[0]
        self.assertIn("测试文件、`check/` 一律不许", section)
        self.assertIn("只有卡名下没有要交给用户的文件时才许", section)
        shipping = {"id": "P15-T92", "kind": "tests",
                    "owns": ["tests/world/world.py", "crates/a/src/lib.rs"],
                    "tests": []}
        self.assertFalse(b["_is_bad_patch_file"]("tests/world/world.py", shipping))

    def test_run_only_trial_script_challenge_without_id_is_red(self):
        import contextlib
        import io
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x",
                    "how": "另造 20 行", "red": "不对"}]
        ch = [{"when": "pr", "catches": "x", "script": "chk/ch.sh",
               "bad": "chk/bad.patch", "red_says": "challenge went red"}]
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._script_repo(
                tmp, trusted, ch, card=card,
                check_extra={"chk/ch.sh": "echo hi\necho 'did 20 rows'\n"})
            out = pathlib.Path(tmp) / "o.json"
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(out), "trial log\n")
            joined = "\n".join(errors)
            self.assertIn("没有 id", joined, errors)
            self.assertIn("x", joined, errors)
            self.assertFalse(out.exists() and "skip" in out.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._trial_repo(
                tmp, card, trusted, ch, registry_text="valid")
            mpath = pathlib.Path(root) / "check.json"
            opath = pathlib.Path(tmp) / "o.json"
            opath.write_text(json.dumps({"skip": "trial challenges ok"}, ensure_ascii=False),
                             encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = b["main"](["verify", "--manifest", str(mpath),
                                "--outcomes", str(opath), "--head", head])
            self.assertNotEqual(rc, 0)
            self.assertIn("没有 id", buf.getvalue())

    def test_verify_trial_card_failure_outcomes_is_red(self):
        import contextlib
        import io
        b = break_module()
        card = {"id": "P1-X78", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "owns": ["product.py"], "tests": [],
                "cases": [{"name": "x", "kind": "ok", "run": "trial"}]}
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = self._trial_repo(
                tmp, card, [{"kind": "hidden", "when": "pr", "catches": "x"}],
                [{"id": "hidden", "when": "pr", "catches": "x"}], registry_text="valid")
            mpath = pathlib.Path(root) / "check.json"
            cases = [
                ("failed", {"trial_challenges": ["challenge hidden missing RESULT"]}),
                ("bad_skip", {"skip": "something else"}),
                ("status_fail", {"skip": "trial challenges ok", "results": [
                    {"id": "hidden", "commit": head, "status": "fail",
                     "exit": 1, "command_exit": 1}]}),
                ("status_error", {"skip": "trial challenges ok", "results": [
                    {"id": "hidden", "commit": head, "status": "error",
                     "exit": 0, "command_exit": 0}]}),
                ("exit_nonzero", {"skip": "trial challenges ok", "results": [
                    {"id": "hidden", "commit": head, "status": "ok",
                     "exit": 2, "command_exit": 2}]}),
                ("empty", {}),
            ]
            for label, out in cases:
                opath = pathlib.Path(tmp) / f"o-{label}.json"
                opath.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = b["main"](["verify", "--manifest", str(mpath),
                                    "--outcomes", str(opath), "--head", head])
                self.assertNotEqual(rc, 0, label)
                self.assertTrue(buf.getvalue().strip(), label)
            ok_path = pathlib.Path(tmp) / "o-ok.json"
            ok_path.write_text(json.dumps({"skip": "trial challenges ok", "base": base, "head": head,
                                            "check": "c" * 40}), encoding="utf-8")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = b["main"](["verify", "--manifest", str(mpath),
                                "--outcomes", str(ok_path), "--head", head])
            self.assertEqual(rc, 0, buf.getvalue())

    def test_verify_reads_trial_card_from_trusted_base(self):
        import contextlib
        import io
        b = break_module()
        ordinary = {"id": "P1-X79", "owns": ["product.py"], "tests": [],
                    "cases": [{"name": "x", "kind": "err"}], "green_cmd": "true"}
        trial = dict(ordinary, kind="tests", runs=["trial@ubuntu-24.04"],
                     cases=[{"name": "x", "kind": "ok", "run": "trial"}])
        for label, base_card, head_card, accepted in (
            ("head_cannot_self_certify", ordinary, trial, False),
            ("base_trial_stays_trial", trial, ordinary, True),
        ):
            with tempfile.TemporaryDirectory() as tmp:
                root = pathlib.Path(tmp) / "r"
                root.mkdir()
                git_repo(str(root), "init", "-b", "main")
                write(root, "docs/tasks/cards.json",
                      json.dumps({"tasks": [base_card]}, ensure_ascii=False))
                write(root, "product.py", 'VALUE = "ok"\n')
                git_repo(str(root), "add", ".")
                git_repo(str(root), "commit", "-m", "base")
                base = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
                write(root, "docs/tasks/cards.json",
                      json.dumps({"tasks": [head_card]}, ensure_ascii=False))
                git_repo(str(root), "add", ".")
                git_repo(str(root), "commit", "-m", "head")
                head = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
                manifest = {"card": "P1-X79", "base": base, "head": head, "patches": [],
                            "challenges": [{"id": "hidden", "when": "pr", "catches": "x"}]}
                mpath = root / "check.json"
                opath = root / "outcomes.json"
                mpath.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
                opath.write_text(json.dumps({"skip": "trial challenges ok",
                                             "base": base, "head": head, "check": "c" * 40},
                                            ensure_ascii=False), encoding="utf-8")
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf):
                    rc = b["main"](["verify", "--manifest", str(mpath),
                                    "--outcomes", str(opath), "--head", head])
                if accepted:
                    self.assertEqual(rc, 0, (label, buf.getvalue()))
                else:
                    self.assertNotEqual(rc, 0, label)

    def test_bad_patch_fourth_rule_tools_listed_and_unlisted(self):
        b = break_module()
        listed = {"id": "P15-T90",
                  "owns": ["tools/inject.py", "evals/a.json", "docs/x.md",
                           ".github/workflows/x.yml"]}
        for path in ("tools/inject.py", "evals/a.json", "docs/x.md",
                     ".github/workflows/x.yml"):
            self.assertTrue(b["_is_bad_patch_file"](path, listed), path)
        self.assertFalse(b["_is_bad_patch_file"]("tools/check_paths.py", listed))
        self.assertFalse(b["_is_bad_patch_file"]("tools/tests/test_checks.py", listed))
        self.assertFalse(b["_is_bad_patch_file"]("tools/tests/test_checks.py",
                                                 {"id": "P15-T90"}))
        self.assertTrue(b["_is_bad_patch_file"]("tools/inject.py", {"id": "P15-F20"}))

def old_deps_digest(plan_mod, root):
    p = plan_mod["Plan"](pathlib.Path(root))
    d = {k: sorted(v) for k, v in p.deps.items()}
    return hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest(), d


class PlanBuildersTable(unittest.TestCase):
    """`plan.py` 查“谁建出这个文件”改成了查表：答案要和逐个比的一样。"""

    KEYS = ("owns", "tests", "fixtures", "creates")

    @classmethod
    def setUpClass(cls):
        cls.plan = runpy.run_path(str(TOOLS / "plan.py"))

    def one_by_one(self, cards, path):
        return [i for i, c in cards.items() for k in self.KEYS for p in c.get(k) or []
                if self.plan["_path_match"](path, p)]

    def test_answers_and_order_match_one_by_one(self):
        rnd = random.Random(7)
        parts = ["a", "b", "ab", "a*", "*", "?", "[ab]", "c.rs", "*.rs"]

        def pick():
            return "/".join(rnd.choice(parts) for _ in range(rnd.randint(1, 4))) + rnd.choice(["", "", "/"])
        found = 0
        for _ in range(200):
            cards = {f"C{i}": {k: [pick() for _ in range(rnd.randint(0, 3))] for k in rnd.sample(self.KEYS, 2)}
                     for i in range(9)}
            table = self.plan["_Builders"](cards)
            for path in [pick() for _ in range(20)]:
                want = self.one_by_one(cards, path)
                found += bool(want)
                self.assertEqual(table.of(path), want, path)
                ids = {"C1", "C4", "nobody"}
                self.assertEqual(self.plan["_made_by"](table, path, ids), sorted(set(want) & ids), path)
        self.assertGreater(found, 1000)

    def test_a_folder_builds_what_is_inside_only(self):
        table = self.plan["_Builders"]({"A": {"owns": ["x/y"]}, "B": {"creates": ["x/"]}, "C": {"tests": ["x/*.rs"]}})
        self.assertEqual(table.of("x/y/z.md"), ["A", "B"])
        self.assertEqual(table.of("x/yy.rs"), ["B", "C"])
        self.assertEqual(table.of("x"), [])



class P15PlanChecks(unittest.TestCase):
    def check_ok(self, root):
        r = run_plan(root, "check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def test_p15_ids_are_accepted(self):
        letters = "ABCDEFGKLMNPRSTVWX"
        files = {}
        for k in range(0, len(letters), 6):
            files[f"p15-1-{k}.json"] = [mkcard(f"P15-{ch}01") for ch in letters[k:k + 6]]
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, files)
            r = self.check_ok(root)
            self.assertIn("通过", r.stdout + r.stderr)
            mod = plan_module()
            self.assertEqual(mod.get("P15_LETTERS"), letters)
            self.assertTrue(callable(mod.get("card_phase")))
            self.assertEqual(mod["card_phase"]("P15-E01"), 15)
            self.assertEqual(mod["card_phase"]("P1-K05"), 1)
        check_cards = (TOOLS.parent / "docs/proposals/p15/check_cards.py").read_text(encoding="utf-8")
        domains = re.search(r"L = dict\((.*?)\)\n", check_cards, re.S).group(1)
        got = sorted(set(re.findall(r"=\s*'([A-Z])'", domains)))
        self.assertEqual("".join(got), letters)
        for bad in ("P15-Q01", "P15-K1"):
            with tempfile.TemporaryDirectory() as tmp:
                root = base_root(tmp, {"p15-1-bad.json": [mkcard("P15-E01"), mkcard(bad)]})
                r = run_plan(root, "check")
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn(bad, r.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, {"p15-1-dup.json": [mkcard("P15-K01"), mkcard("P15-K01")]})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("P15-K01", r.stdout)

    def test_old_ids_still_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(tmp)
            (root / "tools/break.py").unlink(missing_ok=True)
            for f in sorted((root / "docs/tasks").glob("p15-*.json")):
                f.rename(f.with_name("_" + f.name))
            # 1.5 的卡藏起来以后，它们新建的文件也要拿走；没有 1.5 的卡认领的照样红
            claimed = [p for f in (root / "docs/tasks").glob("_p15-[0-5]*.json")
                       for t in json.loads(f.read_text(encoding="utf-8"))["tasks"]
                       for k in ("owns", "creates", "tests", "fixtures") for p in t.get(k) or []]
            alone = re.findall(r"没人管：(\S+)", run_plan(root, "check").stdout)
            for path in (a for a in alone for p in claimed if a == p or a.startswith(p.rstrip("/") + "/") or fnmatch.fnmatch(a, p)):
                (root / path).unlink(missing_ok=True)
            r1 = run_plan(root, "check")
            self.assertEqual(r1.returncode, 0, r1.stdout + r1.stderr)
            r2 = run_plan(root, "write", "--check")
            self.assertEqual(r2.returncode, 0, r2.stdout + r2.stderr)
            dig_a, deps_a = old_deps_digest(plan_module(), root)
            self.assertEqual(dig_a, "07fc42a364c3913921d675c19ff5dbcb2de3cad105876ab3e587606108d71289")
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(tmp)
            for f in sorted((root / "docs/tasks").glob("_p15-[0-5]*.json")):
                f.rename(f.with_name(f.name[1:]))
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            dig_b, deps_b = old_deps_digest(plan_module(), root)
            self.assertEqual(dig_b, dig_a)
            self.assertEqual(deps_b, deps_a)

    def test_unknown_stage_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, {"p15-1-x.json": [mkcard("P15-E01")]})
            self.check_ok(root)
            root = base_root(tmp, {"p15-1-x.json": [mkcard("P15-E01"), mkcard("P15-E02", stage="2C")]})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("P15-E02", r.stdout)
            self.assertIn("stage", r.stdout)

    def test_a_file_name_that_is_not_text_is_named_not_a_crash(self):
        how = {"steps": [{"do": "x", "green": ["ok"]}], "write": [{"file": "a/b.rs", "what": "x"}],
               "change": [{"file": "c.rs", "at": "f", "to": "x"}]}
        for field in ("creates", "fixtures"):
            for bad in ([5], [None, "a/"], "a/", 5):
                with tempfile.TemporaryDirectory() as tmp:
                    root = base_root(tmp, {"p15-1-x.json": [mkcard("P15-E01", how=how, **{field: bad})]})
                    r = run_plan(root, "check")
                    self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                    self.assertIn(f"P15-E01: field {field} has wrong type", r.stdout)
                    self.assertNotIn("Traceback", r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            self.check_ok(base_root(tmp, {"p15-1-x.json": [mkcard("P15-E01", creates=["tests/data/new.json"])]}))

    def test_phase_order_is_explicit(self):
        with tempfile.TemporaryDirectory() as tmp:
            p2 = mkcard("P15-E03", stage="1")
            old2 = {"id": "P2-K01", "title": "old2", "phase": 2, "tier": "strong", "size": "S",
                    "owns": [], "tests": [], "read": [], "needs_real": [], "after": ["P15-E03"],
                    "cases": [], "red_cmd": "true", "green_cmd": "true"}
            oldg = {"id": "P2-G01", "title": "oldg", "phase": 2, "tier": "strong", "size": "S",
                    "owns": [], "tests": [], "read": [], "needs_real": [], "after": [],
                    "cases": [], "red_cmd": "true", "green_cmd": "true"}
            files = {"p15-1-box.json": [mkcard("P15-E01"), p2], "cross.json": [old2, oldg]}
            root = base_root(tmp, files)
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            files["p15-1-box.json"].append(mkcard("P15-E04", after=["P2-K01"]))
            root = base_root(tmp, files)
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("P15-E04", r.stdout)
            self.assertIn("0, 1, 15, 2, 3", r.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(tmp)
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertEqual(len([x for x in r.stdout.splitlines() if x.startswith("ok pg ")]), 14)
            self.assertIn("04-13-6", r.stdout)
            self.assertIn("test_pg06_near", r.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(tmp)
            spec = root / "docs/proposals/p15/04-testing.md"
            text = spec.read_text(encoding="utf-8")
            text = text.replace("P15-B11 P15-B20 P15-B24 P15-B38 P15-D31 P15-M05", "P15-B11 P15-B20 P15-B24 P15-B38 P15-D31")
            spec.write_text(text, encoding="utf-8")
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("test_pg01_base", r.stdout)

    def test_tool_line_cannot_wait_for_team_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, {"p15-1-x.json": [mkcard("P15-E01", stage="2A", after=["P15-E02"]), mkcard("P15-E02", stage="2B")]})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            for name in ("P15-E01", "P15-E02"):
                self.assertIn(name, r.stdout)
            root = base_root(tmp, {"p15-1-x.json": [mkcard("P15-E01", stage="2A"), mkcard("P15-E02", stage="2B")]})
            self.check_ok(root)

    def test_cycle_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, {"p15-1-x.json": [mkcard("P15-E01", after=["P15-E02"]), mkcard("P15-E02", after=["P15-E01"])]})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            for name in ("P15-E01", "P15-E02"):
                self.assertIn(name, r.stdout)
            root = base_root(tmp, {"p15-1-x.json": [mkcard("P15-E01"), mkcard("P15-E02", after=["P15-E01"], because={"P15-E01": "needs the earlier card"})]})
            self.check_ok(root)
        with tempfile.TemporaryDirectory() as tmp:
            old_d1 = mkcard("P15-D01", stage="0")
            e1 = mkcard("P15-E01", stage="0", after=["P15-D01", "P15-E02"], because={"P15-D01": "needs the prerequisite"})
            e2 = mkcard("P15-E02", stage="1", after=["P15-E01"])
            root = base_root(tmp, {"p15-0-dev.json": [old_d1, e1], "p15-1-box.json": [e2]})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("P15-E01", r.stdout)
            root = base_root(tmp, {"p15-0-dev.json": [old_d1, e1],
                                  "p15-1-box.json": [mkcard("P15-E02", stage="1")]})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("P15-E02", r.stdout)
            root = base_root(tmp, {"p15-0-dev.json": [old_d1, mkcard("P15-E01", stage="0", after=["P15-D01"], because={"P15-D01": "needs the prerequisite"})],
                                  "p15-1-box.json": [mkcard("P15-E02", stage="1", after=["P15-E01"])]})
            self.check_ok(root)

    def test_running_file_is_exclusive(self):
        for field, val_a, val_b in (
            ("edits", ["crates/x/src/a.rs"], ["crates/x/src/a.rs"]),
            ("owns", ["crates/x/src/a.rs"], ["crates/x/src/a.rs"]),
            ("creates", ["crates/x/src/*"], ["crates/x/src/a.rs"]),
            ("tests", ["crates/x/tests/t.rs"], ["crates/x/tests/t.rs"]),
            ("renames", ["crates/x/old.rs"], ["crates/x/new.rs"]),
            ("rename_source", ["crates/x/old.rs"], ["crates/x/old.rs"]),
        ):
            with tempfile.TemporaryDirectory() as tmp:
                if field in ("renames", "rename_source"):
                    a = mkcard("P15-A01", stage="1", how={"say": "做点真事让人用", "use": [], "change": [], "write": [], "steps": [{"do": "用 `tools/plan.py` 做事", "green": ["a_case"]}], "red": "a_case 先红", "rename_pairs": [["crates/x/old.rs", "crates/x/new.rs"]]})
                    b = mkcard("P15-B01", stage="1", edits=["crates/x/new.rs" if field == "renames" else "crates/x/old.rs"])
                elif field == "owns":
                    a = mkcard("P15-A01", stage="1", owns=val_a)
                    b = mkcard("P15-B01", stage="1", edits=val_b)
                else:
                    a = mkcard("P15-A01", stage="1", **{field: val_a})
                    b = mkcard("P15-B01", stage="1", **{field: val_b})
                c = mkcard("P15-C01", stage="1", edits=["crates/y/src/c.rs"])
                root = base_root(tmp, {"p15-1-x.json": [a, b, c]})
                r = run_plan(root, "next", "--running", "P15-A01", "--lanes", "8")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                lines = r.stdout.splitlines()
                self.assertIn("P15-C01", lines)
                self.assertNotIn("P15-B01", lines)
                r2 = run_plan(root, "next", "--lanes", "2")
                ready = r2.stdout.splitlines()
                self.assertIn("P15-A01", ready)
                self.assertIn("P15-C01", ready)
                self.assertNotIn("P15-B01", ready)
                r3 = run_plan(root, "next", "--merged", "P15-A01", "--lanes", "8")
                self.assertIn("P15-B01", r3.stdout.splitlines())

    def test_optional_cards_do_not_hold_the_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            g = mkcard("P15-G09", stage="5")
            x = mkcard("P15-X25", stage="5", kind="gate", owns=["docs/gates/B.md"])
            d = mkcard("P15-D15", stage="5", optional=True)
            root = base_root(tmp, {"p15-5-x.json": [g, x, d]})
            r = run_plan(root, "next", "--merged", "P15-G09")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            lines = r.stdout.splitlines()
            self.assertIn("P15-X25", lines)
            self.assertIn("P15-D15", lines)
            self.assertLess(lines.index("P15-X25"), lines.index("P15-D15"))
            self.assertFalse(any("P15-X25 waits" in x for x in lines))

    def test_done_field_marks_untitled_merge(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            root.mkdir()
            old_cards = {
                "id": "P1-X25", "title": "old", "phase": 1, "tier": "strong", "size": "S",
                "owns": [], "tests": [], "read": [], "needs_real": [], "cases": [],
                "red_cmd": "true", "green_cmd": "true",
            }
            succ = dict(old_cards, id="P1-X26", title="next", after=["P1-X25"])
            base_root(root, {"cross.json": [old_cards, succ]})
            git_repo(root, "init", "-b", "main")
            git_repo(root, "add", ".")
            git_repo(root, "commit", "-m", "init")
            git_repo(root, "remote", "add", "origin", "https://github.com/123oqwe/openagent.git")
            git_repo(root, "commit", "--allow-empty", "-m", "[P0-G05] merge")
            r = git_repo(root, "commit", "--allow-empty", "-m", "tests: untitled (#297)")
            sha = git_repo(root, "rev-parse", "HEAD").stdout.strip()
            git_repo(root, "update-ref", "refs/remotes/origin/main", "HEAD")
            mod = plan_module()
            self.assertIn("TRUSTED_DONE", mod, "trusted done mapping is missing")
            mod["TRUSTED_DONE"]["P1-X25"]["merge"] = sha
            p = mod["Plan"](root)
            args = type("A", (), {"merged": "", "from_git": True, "lanes": 8, "running": "", "json": False})()
            out = []
            import contextlib, io
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = mod["cmd_next"](p, args)
            lines = buf.getvalue().splitlines()
            self.assertEqual(rc, 0, buf.getvalue())
            self.assertNotIn("P1-X25", lines)
            self.assertIn("P1-X26", lines)
            # other card copying done is rejected and never excluded
            copied = dict(old_cards, id="P1-X27", title="copy", done="yes")
            base_root(root, {"cross.json": [old_cards, succ, copied]})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("P1-X27", r.stdout)
            self.assertIn("done", r.stdout)
            # cross repo, absent merge, wrong PR title all fail to verify
            base_root(root, {"cross.json": [old_cards, succ]})
            for mutate in ("repo", "absent", "title"):
                git_repo(root, "remote", "set-url", "origin", "https://github.com/other/repo.git" if mutate == "repo" else "https://github.com/123oqwe/openagent.git")
                mod["TRUSTED_DONE"]["P1-X25"]["merge"] = sha if mutate != "absent" else "0" * 40
                if mutate == "title":
                    git_repo(root, "commit", "--allow-empty", "-m", "just a change")
                    sha2 = git_repo(root, "rev-parse", "HEAD").stdout.strip()
                    git_repo(root, "update-ref", "refs/remotes/origin/main", "HEAD")
                    mod["TRUSTED_DONE"]["P1-X25"]["merge"] = sha2
                p = mod["Plan"](root)
                buf = io.StringIO()
                with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                    rc = mod["cmd_next"](p, args)
                self.assertEqual(rc, 1, mutate)

    def test_lanes_are_simulated(self):
        indep = [mkcard(f"P15-B{k:02d}", stage="1") for k in range(1, 11)]
        chain = [mkcard(f"P15-C{k:02d}", stage="1", after=[f"P15-C{k - 1:02d}"] if k > 1 else []) for k in range(1, 11)]
        mod = plan_module()
        next_ready = mod.get("next_ready")
        self.assertTrue(callable(next_ready))
        p15_deps = mod["p15_deps"]
        for cards, lanes, want in ((indep, 1, 10), (indep, 4, 3), (indep, 8, 2), (chain, 1, 10), (chain, 4, 10), (chain, 8, 10)):
            cm = {c["id"]: c for c in cards}
            deps = p15_deps(cm)
            merged, rounds = set(), 0
            while len(merged) < len(cm):
                selected, _, _ = next_ready(cm, deps, merged, lanes=lanes)
                self.assertTrue(selected, (lanes, merged))
                merged |= set(selected)
                rounds += 1
            self.assertEqual(rounds, want, (lanes, cards[0]["id"]))

    def test_scope_or_scene_without_a_card_is_reported(self):
        sids = [f"S{i:02d}" for i in range(87)] + ["AX05", "AT10", "AT23"]
        c = mkcard("P15-E01", covers=["A-1"], scenes=list(sids))
        scenes = [{"id": sid, "fixture": "f", "expect": "e", "evidence": "v", "cases": ["P15-E01/a_case"]} for sid in sids]
        scope = {"cards": 1, "items": [{"id": "A-1", "do": "做", "batch": "1"}], "untested": {}}
        def setup(tmp, cards, sc, sn):
            root = base_root(tmp, {"p15-1-box.json": cards})
            write(root, "docs/tasks/_p15-scope.json", json.dumps(sc, ensure_ascii=False))
            write(root, "docs/tasks/_p15-scenes.json", json.dumps({"scenes": sn}, ensure_ascii=False))
            return root
        with tempfile.TemporaryDirectory() as tmp:
            root = setup(tmp, [c], scope, scenes)
            r = run_plan(root, "check", "--scope")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        cases = []
        sc = json.loads(json.dumps(scope)); sc["items"] = [{"id": "B-9", "do": "做", "batch": "1"}]
        cases.append((sc, scenes, ["B-9"], [c]))
        c_no_ax = json.loads(json.dumps(c)); c_no_ax["scenes"] = [x for x in c_no_ax["scenes"] if x != "AX05"]
        cases.append((scope, scenes, ["AX05"], [c_no_ax]))
        sn2 = json.loads(json.dumps(scenes))
        for s in sn2:
            if s["id"] == "AT10": s["evidence"] = ""
        cases.append((scope, sn2, ["AT10", "evidence"], [c]))
        sn3 = json.loads(json.dumps(scenes))
        for s in sn3:
            if s["id"] == "AT23": s["cases"] = ["P15-E02/nobody_x"]
        cases.append((scope, sn3, ["AT23", "P15-E02/nobody_x"], [c]))
        for sc, sn, needles, cards_use in cases:
            with tempfile.TemporaryDirectory() as tmp:
                root = setup(tmp, cards_use, sc, sn)
                r = run_plan(root, "check", "--scope")
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                for n in needles:
                    self.assertIn(n, r.stdout)

    def test_later_cards_are_checked_too(self):
        with tempfile.TemporaryDirectory() as tmp:
            good = base_root(tmp, {"p15-4-x.json": [mkcard("P15-E01", stage="4")]})
            self.check_ok(good)
            bad = base_root(tmp, {"p15-4-x.json": [mkcard("P15-E01", stage="4", after=["P15-Z99"])]})
            r = run_plan(bad, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("P15-E01", r.stdout); self.assertIn("P15-Z99", r.stdout)
            r = run_plan(bad, "next", "--from-git")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("P15-Z99", r.stdout + r.stderr)
            root = base_root(tmp, {"p15-4-x.json": [mkcard("P15-E01", stage="4")]})
            write(root, "docs/tasks/_p2-2026-12.json", json.dumps({"tasks": [{"id": "P2-K01", "after": ["P15-Z99"]}]}))
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            # card prints job manifest rows for P15-X43 including j09 and j11
            r = run_plan(TOOLS.parent, "card", "P15-X43")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            for needle in ("test_j09", "test_j11", "tests/joint/tests/outer_x43.rs", "tests/scenarios/tests/outer_x43.rs",
                           "P15-R33", "2B", "04-13-4-7"):
                self.assertIn(needle, r.stdout)

    def test_ordinary_cards_wait_only_where_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            g = mkcard("P15-G01", stage="1")
            a = mkcard("P15-A01", stage="1", after=["P15-A02"])
            b = mkcard("P15-A02", stage="1")
            c = mkcard("P15-A03", stage="1")
            x = mkcard("P15-X99", stage="1", kind="outer", by=["P15-L08"])
            d = mkcard("P15-A04", stage="1", after=["P15-X99"])
            l = mkcard("P15-L08", stage="1")
            root = base_root(tmp, {"p15-1-x.json": [g, a, b, c, x, d, l]})
            r = run_plan(root, "next", "--merged", "P15-G01,P15-X99")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            lines = r.stdout.splitlines()
            self.assertIn("P15-A02", lines)
            self.assertIn("P15-A03", lines)
            self.assertIn("P15-A01 waits for P15-A02", lines)
            self.assertIn("P15-A04 waits for P15-L08", lines)
            r = run_plan(root, "next", "--merged", "P15-G01,P15-X99,P15-A02")
            self.assertIn("P15-A01", r.stdout.splitlines())

    def test_whole_graph_merges_to_the_end(self):
        cards = real_cards()
        self.assertEqual(len(cards), 597)
        mod = plan_module()
        p15_deps = mod.get("p15_deps")
        next_ready = mod.get("next_ready")
        self.assertTrue(callable(p15_deps) and callable(next_ready))
        deps = p15_deps(cards)
        for seed in range(1, 21):
            merged = set()
            while len(merged) < len(cards):
                selected, _, _ = next_ready(cards, deps, merged, lanes=len(cards))
                self.assertTrue(selected, seed)
                import random
                merged.add(random.Random(seed * 1000 + len(merged)).choice(selected))
        deps2 = p15_deps(cards, outer_outer_by=False)
        merged = set()
        while len(merged) < len(cards):
            selected, _, _ = next_ready(cards, deps2, merged, lanes=len(cards))
            if not selected:
                cyc = mod["_find_cycle"](cards, deps2, set(cards) - merged)
                self.assertTrue(cyc)
                self.assertIn("P15-R24", cyc); self.assertIn("P15-X26", cyc)
                break
            merged.add(selected[0])
        else:
            self.fail("variant with removed exception did not stop")
        deps3 = p15_deps(cards, outer_outer_by=True)
        deps3["P15-R24"] = sorted(set(deps3["P15-R24"]) | {"P15-X26"})
        merged = set()
        while len(merged) < len(cards):
            selected, _, _ = next_ready(cards, deps3, merged, lanes=len(cards))
            self.assertTrue(selected)
            merged.add(selected[0])

    def test_every_wait_says_why(self):
        def make(card):
            with tempfile.TemporaryDirectory() as tmp:
                root = base_root(tmp, {"p15-2b-x.json": [card, mkcard("P15-C29", stage="2B") ]})
                return run_plan(root, "check")
        base = mkcard("P15-B32", stage="2B", after=["P15-C29"])
        c = json.loads(json.dumps(base)); c["how"]["use"] = [{"card": "P15-C29", "name": "x", "for": "需要它的输出"}]
        r = make(c); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        c = json.loads(json.dumps(base)); c["because"] = {"P15-C29": "`run_tool_protocol` 要它的 `short_of`"}
        r = make(c); self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = make(base)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("P15-B32 waits for P15-C29 and nobody says why", r.stdout)
        c = json.loads(json.dumps(base)); c["because"] = {"P15-C29": "需要 missing_case_name_for_this_card"}
        r = make(c)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("P15-B32: no case named missing_case_name_for_this_card", r.stdout)

    def test_case_needs_a_later_card(self):
        cases_m = mkcase("a_case", when="跑 `openagent task run go`")
        def make(cards, extras=None):
            with tempfile.TemporaryDirectory() as tmp:
                root = base_root(tmp, {"p15-1-x.json": cards}, extras=extras)
                return run_plan(root, "check"), root
        # five bad plus three good
        a = mkcard("P15-A01", tests=["crates/agent-cli/tests/demo/one.rs"], cases=[cases_m],
                   red_cmd="cargo test -p agent-cli --test demo one::", green_cmd="cargo test -p agent-cli --test demo one::")
        b = mkcard("P15-A02", tests=["crates/a/tests/box/one.rs"],
                   red_cmd="cargo nextest run -p a --test box one::", green_cmd="cargo nextest run -p a --test box one::")
        c = mkcard("P15-A03", tests=["crates/agent-cli/tests/box/one.rs"],
                   red_cmd="cargo nextest run -p agent-cli --test box one::",
                   green_cmd="cargo nextest run -p agent-cli --features testkit --test box one::")
        d = mkcard("P15-A04", tests=["crates/a/tests/box/one.rs"],
                   red_cmd="cargo nextest run -p a --test box one::", green_cmd="cargo nextest run -p a --test box other::")
        e = mkcard("P15-A05", edits=["evals/test_batch.py"], cases=[mkcase("new_case_in_batch")],
                   replaces=[{"test": "crates/a/tests/old.rs::old_one", "by": "new_case_in_batch"}],
                   red_cmd="true", green_cmd="true")
        e["how"]["change"] = [{"file": "evals/test_batch.py", "at": "+new_case_in_batch", "to": "+case"}]
        g = mkcard("P15-G90", tests=[], replaces=[{"test": "crates/a/tests/old2.rs::x", "by": "a_case"}],
                   red_cmd="python3 -I tools/plan.py check", green_cmd="cargo test --workspace")
        g2 = mkcard("P15-X90", kind="gate", red_cmd="python3 -I tools/gate.py --selftest",
                    green_cmd="python3 -I tools/gate.py --stage 5")
        o = mkcard("P15-X91", kind="outer", tests=["tests/scenarios/tests/daily.rs"],
                   red_cmd="python3 -I tools/outer.py mine P15-X91", green_cmd="python3 -I tools/outer.py mine P15-X91")
        good = [g, g2, o]
        cards = [a, b, c, d, e] + good + [mkcard("P15-R24", owns=["crates/agent-cli/src/cmd/task.rs"]),
                                            mkcard("P15-G99", stage="2A", creates=["crates/a/tests/box/main.rs"])]
        extras = {"crates/agent-cli/Cargo.toml": "", "crates/a/Cargo.toml": "", "crates/agent-cli/tests/demo/one.rs": "",
                  "crates/agent-cli/tests/demo/main.rs": "", "crates/a/tests/box/one.rs": "",
                  "crates/agent-cli/tests/box/one.rs": "", "crates/agent-cli/tests/box/main.rs": ""}
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, {"p15-1-x.json": cards}, extras=extras)
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            out = r.stdout
            for name in ("P15-A01", "P15-A02", "P15-A03", "P15-A04", "P15-A05"):
                self.assertIn(name, out)
            for name in ("P15-G90", "P15-X90", "P15-X91"):
                self.assertNotIn(name, out)
        # fixed versions
        cards2 = json.loads(json.dumps(cards))
        by = {x["id"]: x for x in cards2}
        by["P15-A01"]["how"]["use"] = [{"card": "P15-R24", "name": "task run", "for": "跑命令"}]
        by["P15-A01"]["after"] = ["P15-R24"]
        by["P15-A02"]["tests"].append("crates/a/tests/box/main.rs")
        by["P15-A03"]["green_cmd"] = "cargo nextest run -p agent-cli --test box one::"
        by["P15-A04"]["green_cmd"] = "cargo nextest run -p a --test box one::"
        by["P15-A04"]["tests"] = ["crates/a/tests/box/two.rs"]
        by["P15-A04"]["red_cmd"] = "cargo nextest run -p a --test box two::"
        by["P15-A04"]["green_cmd"] = "cargo nextest run -p a --test box two::"
        by["P15-A04"]["tests"].append("crates/a/tests/box/main.rs")
        extras["crates/a/tests/box/two.rs"] = ""
        by["P15-A05"]["how"]["change"] = []
        by["P15-A05"]["replaces"] = []
        by["P15-A05"]["tests"] = ["evals/test_batch.py"]
        by["P15-A05"]["red_cmd"] = "python3 -I evals/test_batch.py"
        by["P15-A05"]["green_cmd"] = "python3 -I evals/test_batch.py"
        extras["evals/test_batch.py"] = ""
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, {"p15-1-x.json": cards2}, extras=extras)
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_command_mentions_follow_check_cards_rules(self):
        def make(cards, extras=None):
            with tempfile.TemporaryDirectory() as tmp:
                root = base_root(tmp, {"p15-1-x.json": cards}, extras=extras)
                return run_plan(root, "check")

        extras = {"crates/agent-cli/Cargo.toml": "",
                  "crates/agent-cli/tests/demo/one.rs": "",
                  "crates/agent-cli/tests/demo/main.rs": ""}
        owner = mkcard("P15-R24", owns=["crates/agent-cli/src/cmd/task.rs"],
                       red_cmd="true", green_cmd="true")
        bad = mkcard("P15-A01", tests=["crates/agent-cli/tests/demo/one.rs"],
                     cases=[mkcase("a_case", when="先别急，再敲 `openagent task run go`")],
                     red_cmd="cargo test -p agent-cli --test demo one::",
                     green_cmd="cargo test -p agent-cli --test demo one::")
        r = make([bad, owner], extras)
        out = r.stdout + r.stderr
        self.assertEqual(r.returncode, 1, out)
        self.assertIn("runs openagent task", out)
        fixed = mkcard("P15-A01", tests=["crates/agent-cli/tests/demo/one.rs"],
                       cases=[mkcase("a_case", when="先别急，再敲 `openagent task run go`"),
                              mkcase("doctor_case", when="`openagent doctor`"),
                              mkcase("batch_case", when="openagent task run go", where="batch:1")],
                       after=["P15-R24"], red_cmd="cargo test -p agent-cli --test demo one::",
                       green_cmd="cargo test -p agent-cli --test demo one::")
        fixed["how"]["use"] = [{"card": "P15-R24", "name": "task run", "for": "跑命令"}]
        doctor = mkcard("P15-S07", owns=["crates/agent-cli/src/cmd/doctor.rs"],
                        red_cmd="true", green_cmd="true")
        outer = mkcard("P15-X91", kind="outer", tests=["tests/scenarios/tests/daily.rs"],
                       cases=[mkcase("outer_case", when="`openagent task run go`")],
                       by=["P15-R24"], red_cmd="python3 -I tools/outer.py mine P15-X91",
                       green_cmd="python3 -I tools/outer.py mine P15-X91")
        not_real = mkcard("P15-A02", tests=[],
                          cases=[mkcase("not_real_case", when="openagent task run go")],
                          red_cmd="true", green_cmd="true")
        r = make([fixed, owner, doctor, outer, not_real], extras)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_existing_test_file_in_two_cards_is_duplicate(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = mkcard("P15-A01", tests=["crates/a/tests/old.rs"], red_cmd="true", green_cmd="true")
            b = mkcard("P15-A02", tests=["crates/a/tests/old.rs"], red_cmd="true", green_cmd="true")
            root = base_root(tmp, {"p15-1-x.json": [a, b]}, extras={"crates/a/tests/old.rs": "x\n"})
            r = run_plan(root, "check")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("tests 重名", out)
            self.assertIn("crates/a/tests/old.rs", out)

    def test_fix_card_not_in_module_manifest_passes_plan_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(tmp)
            fix = mkcard("P15-L90", kind="fix", tests=[], after=["P15-L01"],
                         because={"P15-L01": "fix main regression in P15-L01"})
            fix["how"]["say"] = "修主干回归，让对应用例重新通过"
            write(root, "docs/tasks/p15-0-fix.json", json.dumps({"tasks": [fix]}, ensure_ascii=False))
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("缺挑战", r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(tmp)
            fix = mkcard("P15-L90", kind="fix", tests=[], after=["P15-L01"],
                         because={"P15-L01": "fix main regression in P15-L01"})
            fix["how"]["say"] = "修主干回归，让对应用例重新通过"
            write(root, "docs/tasks/p15-0-fix.json", json.dumps({"tasks": [fix]}, ensure_ascii=False))
            book = root / "docs/tasks/_p15-challenges.json"
            data = json.loads(book.read_text(encoding="utf-8"))
            data["challenges"]["P15-L90"] = [
                {"kind": "review", "catches": "fix regression", "how": "review", "red": "regression accepted", "when": "batch"}
            ]
            write(root, "docs/tasks/_p15-challenges.json", json.dumps(data, ensure_ascii=False))
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_check_how_compares_card_id_set_not_count(self):
        ch = runpy.run_path(str(TOOLS.parent / "docs/proposals/p15/check_how.py"))
        have = {i for i, c in ch["BY"].items() if c.get("kind") != "fix"}
        self.assertEqual(ch["card_id_errors"](have), [])
        swapped = (have - {"P15-A01"}) | {"P15-Z99"}
        errs = ch["card_id_errors"](swapped)
        self.assertTrue(errs)
        self.assertTrue(any("P15-A01" in e or "P15-Z99" in e for e in errs), errs)

    def _scope_root(self, tmp, cards, scope=None, scenes=None, design=None):
        root = base_root(tmp, {"p15-1-box.json": cards})
        if scope is not None:
            write(root, "docs/tasks/_p15-scope.json", json.dumps(scope, ensure_ascii=False))
        if scenes is not None:
            write(root, "docs/tasks/_p15-scenes.json", json.dumps(scenes, ensure_ascii=False))
        if design is not None:
            write(root, "docs/proposals/p15/design/box.md", design)
        return root

    def test_rule_without_a_case_is_reported(self):
        base_scope = {"cards": 1, "items": [], "untested": {}}
        with tempfile.TemporaryDirectory() as tmp:
            root = self._scope_root(tmp, [mkcard("P15-E01")], base_scope, {"scenes": []}, "- **E-12** does a thing\n")
            r = run_plan(root, "check", "--scope")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("rule E-12 has no test case", r.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            root = self._scope_root(tmp, [mkcard("P15-E01")],
                                    {"cards": 1, "items": [], "untested": {"E-12": ""}},
                                    {"scenes": []}, "- **E-12** does a thing\n")
            r = run_plan(root, "check", "--scope")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("E-12", r.stdout)
        design = "".join(f"- **E-{k:02d}** rule\n" for k in range(1, 11))
        cases = [mkcase(f"c{k}_x", rule=[f"E-{k:02d}"]) for k in range(1, 9)]
        with tempfile.TemporaryDirectory() as tmp:
            root = self._scope_root(tmp, [mkcard("P15-E01", cases=cases)],
                                    {"cards": 1, "items": [], "untested": {"E-09": "not measurable here", "E-10": "not measurable here"}},
                                    {"scenes": []}, design)
            r = run_plan(root, "check", "--scope")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("box", r.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            root = self._scope_root(tmp, [mkcard("P15-E01", cases=[mkcase("c_x", rule=["E-12"])])],
                                    base_scope, {"scenes": []}, "- **E-12** does a thing\n")
            r = run_plan(root, "check", "--scope")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_every_card_has_its_challenge(self):
        def make(cards, challenges):
            with tempfile.TemporaryDirectory() as tmp:
                root = self._scope_root(pathlib.Path(tmp), cards, {"cards": len(cards), "items": [], "untested": {}}, {"scenes": []})
                write(root, "docs/tasks/_p15-challenges.json", json.dumps({"challenges": challenges}))
                return run_plan(root, "check", "--scope")
        card = mkcard("P15-E01")
        r = make([card], {"P15-E01": [{"kind": "pair", "case": "a_case"}]})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        r = make([card, mkcard("P15-E02")], {"P15-E01": [{"kind": "pair", "case": "a_case"}]})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("P15-E02", r.stdout)
        strong = mkcard("P15-E01", tier="strong")
        r = make([strong], {"P15-E01": [{"kind": "hidden", "case": "a_case"}]})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("P15-E01", r.stdout)
        r = make([card], {"P15-E01": [{"kind": "weird", "case": "a_case"}]})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("P15-E01", r.stdout)
        r = make([card], {"P15-E01": [{"kind": "hidden", "case": "nope"}]})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("P15-E01", r.stdout)
        r = make([card], {"P15-E01": [{"kind": "fault", "catches": "a serious fault case", "how": "run the fault on every commit", "when": "batch"}]})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("P15-E01", r.stdout)
        selftest = subprocess.run([sys.executable, "-I", str(TOOLS / "check_challenges.py"), "--selftest"], capture_output=True, text=True)
        self.assertEqual(selftest.returncode, 0, selftest.stdout + selftest.stderr)

    def test_blocks_lists_who_would_stand_on_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            owner = mkcard("P15-B99", owns=["crates/agent-runner/src/ledger/budget.rs"])
            a = mkcard("P15-A01", after=["P15-B99"])
            b = mkcard("P15-B01", read=["crates/agent-runner/src/ledger/budget.rs"])
            c = mkcard("P15-C01", edits=["crates/agent-runner/src/ledger/budget.rs"])
            d = mkcard("P15-D01", edits=["crates/agent-runner/src/ledger/other.rs"])
            e = mkcard("P15-E01", after=["P15-A01"])
            sk = mkcard("P15-G05", stage="2A", after=["P15-X06"])
            gate = mkcard("P15-X06", stage="1", kind="gate")
            root = base_root(tmp, {"p15-1-x.json": [owner, a, b, c, d, e, sk, gate]},
                             extras={"docs/prompts/only.md": "prompt\n"})
            git_repo(root, "init", "-b", "main")
            git_repo(root, "add", ".")
            git_repo(root, "commit", "-m", "[P15-B99] merged owner")
            git_repo(root, "update-ref", "refs/remotes/origin/main", "HEAD")
            r = run_plan(root, "blocks", "crates/agent-runner/src/ledger/budget.rs")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            out = r.stdout
            for name in ("P15-A01", "P15-B01", "P15-C01"):
                self.assertIn(name, out)
            self.assertIn("waits", out); self.assertIn("reads", out); self.assertIn("edits", out)
            for name in ("P15-D01", "P15-E01", "P15-G05"):
                self.assertNotIn(name, out)
            r = run_plan(root, "blocks", "docs/prompts/only.md")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("nobody waits for this", r.stdout)
            r = run_plan(root, "blocks", "no/such/file.rs")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_fix_cards_do_not_wait_for_a_skeleton(self):
        with tempfile.TemporaryDirectory() as tmp:
            g01 = mkcard("P15-G01", stage="1")
            a = mkcard("P15-A01", stage="1", kind="fix")
            x06 = mkcard("P15-X06", stage="1", kind="gate")
            g05 = mkcard("P15-G05", stage="2A", after=["P15-B01"])
            b = mkcard("P15-B01", stage="2A", kind="fix")
            c = mkcard("P15-C01", stage="2A", kind="fix")
            t03 = mkcard("P15-T03", stage="2A", after=["P15-B01"])
            t03["how"]["use"] = [{"card": "P15-B01", "name": "x", "for": "needs it"}]
            x09 = mkcard("P15-X09", stage="2A", kind="gate")
            root = base_root(tmp, {"p15-1-x.json": [g01, a, x06], "p15-2a-x.json": [g05, b, c, t03, x09]})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            mod = plan_module(); P = mod["Plan"](root); deps = P.p15_deps
            self.assertIn("P15-A01", deps["P15-X06"])
            self.assertIn("P15-B01", deps["P15-X09"]); self.assertIn("P15-C01", deps["P15-X09"])
            self.assertIn("P15-B01", deps["P15-G05"])
            r = run_plan(root, "next", "--merged", "")
            lines = r.stdout.splitlines()
            for name in ("P15-A01", "P15-B01", "P15-C01"):
                self.assertIn(name, lines)
            self.assertFalse(any(line == "P15-G05" for line in lines))
            self.assertTrue(any(line.startswith("P15-G05 waits") and "P15-B01" in line for line in lines), lines)

    def test_case_names_its_system_and_place(self):
        with tempfile.TemporaryDirectory() as tmp:
            g = mkcard("P15-G01", stage="1", creates=["crates/a/src/a.rs"], edits=[".github/workflows/ci.yml"],
                       cases=[mkcase("a_case", where="run:ci.yml/deny/deny")])
            a = mkcard("P15-A01", stage="1", owns=["crates/a/src/a.rs"])
            root = base_root(tmp, {"p15-1-x.json": [g, a]})
            r = self.check_ok(root)
            self.assertIn("ok creates_matches_cards", r.stdout)
        def bad(mutate, extras=None):
            with tempfile.TemporaryDirectory() as tmp:
                card = mkcard("P15-E01")
                mutate(card)
                root = base_root(tmp, {"p15-1-box.json": [card]}, extras=extras)
                return run_plan(root, "check")
        def m1(c): c["os"] = ["linux"]; c["cases"] = [mkcase(os=["macos"])]
        def m2(c): c["os"] = ["linux"]; c["cases"] = [mkcase(given="只在 macOS；一个文件")]
        def m3(c): c["cases"] = [mkcase()]; c["cases"][0].pop("where")
        def m4(c): c["cases"] = [mkcase(where="run:ci.yml/tools/nosuch")]
        def m5(c): c["cases"] = [mkcase(where="test:crates/x/tests/later.rs")]
        def m6(c): c["cases"] = [mkcase(where="test:tools/tests/test_checks.py")]
        extras = {".github/workflows/ci.yml": "jobs:\n  tools:\n    steps:\n      - name: other\n        run: echo\n",
                  "tools/tests/test_checks.py": ""}
        for fn in (m1, m2, m3, m4, m5, m6):
            r = bad(fn, extras)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("P15-E01", r.stdout); self.assertIn("a_case", r.stdout)

    def test_ordinary_use_is_all_on_the_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            c1 = mkcard("P15-E01", cases=[mkcase("a_case", kind="benign")], benign=[])
            root = base_root(tmp, {"p15-1-x.json": [c1]})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("a_case", r.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            c2 = mkcard("P15-E01", cases=[mkcase("a_case", kind="benign"), mkcase("b_case", kind="err")],
                        benign=["a_case", "b_case"])
            root = base_root(tmp, {"p15-1-x.json": [c2]})
            self.check_ok(root)
        with tempfile.TemporaryDirectory() as tmp:
            c3 = mkcard("P15-E01", cases=[mkcase("a_case", kind="benign")], benign=["a_case", "ghost_case"])
            root = base_root(tmp, {"p15-1-x.json": [c3]})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr); self.assertIn("ghost_case", r.stdout)

    def test_renaming_changes_no_byte(self):
        b0 = json.loads((TOOLS.parent / "docs/proposals/p15/batch0-cards.json").read_text(encoding="utf-8"))
        pairs = next(t for t in b0["tasks"] if t["id"] == "P1-X44")["how"]["rename_pairs"]
        self.assertEqual(len(pairs), 75)
        def make_repo(tmp, variant):
            root = pathlib.Path(tmp) / "r"; root.mkdir()
            write(root, "docs/proposals/p15/batch0-cards.json", json.dumps(b0, ensure_ascii=False))
            for old, new in pairs:
                write(root, old, "same\n")
            write(root, "docs/tasks/_p15-scope.json", "{}\n")
            git_repo(root, "init", "-b", "main")
            git_repo(root, "add", ".")
            git_repo(root, "commit", "-m", "base")
            base = git_repo(root, "rev-parse", "HEAD").stdout.strip()
            todo = pairs[:-1] if variant == "short" else pairs
            for old, new in todo:
                p_new = root / new; p_new.parent.mkdir(parents=True, exist_ok=True)
                (root / old).rename(p_new)
            if variant == "content":
                p = root / pairs[10][1]
                p.write_text("same\nchanged\n", encoding="utf-8")
            if variant == "mode":
                (root / pairs[10][1]).chmod(0o755)
            if variant == "extra":
                write(root, "docs/tasks/new-extra.json", "{}\n")
            if variant == "registry":
                write(root, "docs/tasks/_p15-scope.json", '{"changed": true}\n')
            if variant == "valid":
                pass
            git_repo(root, "add", "-A")
            git_repo(root, "commit", "-m", "rename")
            return root, base
        with tempfile.TemporaryDirectory() as tmp:
            root, base = make_repo(tmp, "valid")
            r = run_plan(root, "renames", "--base", base, "--head", "HEAD")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            ns = git_repo(root, "diff", "-M", "--numstat", base, "HEAD").stdout.splitlines()
            self.assertEqual(len(ns), 75)
            self.assertTrue(all(x.startswith("0\t0\t") for x in ns), ns[:2])
        for variant in ("content", "short", "extra", "mode", "registry"):
            with tempfile.TemporaryDirectory() as tmp:
                root, base = make_repo(tmp, variant)
                r = run_plan(root, "renames", "--base", base, "--head", "HEAD")
                self.assertEqual(r.returncode, 1, (variant, r.stdout + r.stderr))
                if variant == "content": self.assertIn(pairs[10][1].split("/")[-1], r.stdout)
                if variant == "short": self.assertIn(pairs[-1][0].split("/")[-1], r.stdout)
                if variant == "extra": self.assertIn("new-extra.json", r.stdout)
                if variant == "mode": self.assertIn(pairs[10][1].split("/")[-1], r.stdout)
                if variant == "registry": self.assertIn("_p15-scope.json", r.stdout)

    def test_renaming_swapped_targets_is_rejected(self):
        b0 = json.loads((TOOLS.parent / "docs/proposals/p15/batch0-cards.json").read_text(encoding="utf-8"))
        pairs = next(t for t in b0["tasks"] if t["id"] == "P1-X44")["how"]["rename_pairs"]
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            root.mkdir()
            write(root, "docs/proposals/p15/batch0-cards.json", json.dumps(b0, ensure_ascii=False))
            for old, _new in pairs:
                write(root, old, f"same {old}\n")
            write(root, "docs/tasks/_p15-scope.json", "{}\n")
            git_repo(root, "init", "-b", "main")
            git_repo(root, "add", ".")
            git_repo(root, "commit", "-m", "base")
            base = git_repo(root, "rev-parse", "HEAD").stdout.strip()
            (root / pairs[0][0]).rename(root / pairs[1][1])
            (root / pairs[1][0]).rename(root / pairs[0][1])
            for old, new in pairs[2:]:
                target = root / new
                target.parent.mkdir(parents=True, exist_ok=True)
                (root / old).rename(target)
            git_repo(root, "add", "-A")
            git_repo(root, "commit", "-m", "rename swapped")
            r = run_plan(root, "renames", "--base", base, "--head", "HEAD")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("wrong rename target", r.stdout)

    def test_a_batch_opens_by_its_skeletons(self):
        with tempfile.TemporaryDirectory() as tmp:
            g = [mkcard(f"P15-G0{k}", stage="1") for k in (1, 2, 3, 4)]
            a1 = mkcard("P15-A01", stage="1"); a2 = mkcard("P15-A02", stage="1")
            x06 = mkcard("P15-X06", stage="1", kind="gate")
            g05 = mkcard("P15-G05", stage="2A", after=["P15-X06"])
            t03 = mkcard("P15-T03", stage="2A"); t04 = mkcard("P15-T04", stage="2A")
            root = base_root(tmp, {"p15-1-box.json": g + [a1, a2, x06], "p15-2a-tools.json": [g05, t03, t04]})
            git_repo(root, "init", "-b", "main")
            git_repo(root, "add", "."); git_repo(root, "commit", "-m", "init")
            shas = {}
            for name in ("P15-G01", "P15-G02", "P15-G03", "P15-G04", "P15-X06"):
                git_repo(root, "commit", "--allow-empty", "-m", f"[{name}] merge")
                shas[name] = git_repo(root, "rev-parse", "HEAD").stdout.strip()
            def set_main(sha):
                git_repo(root, "update-ref", "refs/remotes/origin/main", sha)
            set_main(shas["P15-G03"])
            r = run_plan(root, "next", "--from-git")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r"batch 1: \d+ cards wait for P15-G04")
            for x in ("P15-A01", "P15-A02"):
                self.assertNotIn(x, r.stdout.splitlines())
            set_main(shas["P15-G04"])
            r = run_plan(root, "next", "--from-git")
            self.assertIn("P15-A01", r.stdout.splitlines())
            self.assertIn("P15-G05 waits for P15-X06", r.stdout.splitlines())
            self.assertRegex(r.stdout, r"batch 2A: \d+ cards wait for P15-G05")
            set_main(shas["P15-X06"])
            card_file = root / "docs/tasks/p15-2a-tools.json"
            data = json.loads(card_file.read_text(encoding="utf-8"))
            for t in data["tasks"]:
                if t["id"] == "P15-T03":
                    t.pop("how")
            card_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            r = run_plan(root, "next", "--from-git")
            self.assertIn("P15-G05 waits: P15-T03 has no how yet", r.stdout.splitlines())
            t03["how"] = mkcard("P15-T03", stage="2A")["how"]
            data = json.loads(card_file.read_text(encoding="utf-8"))
            for t in data["tasks"]:
                if t["id"] == "P15-T03": t["how"] = t03["how"]
            card_file.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            r = run_plan(root, "next", "--from-git")
            self.assertIn("P15-G05", r.stdout.splitlines())
            git_repo(root, "checkout", "-b", "task/P15-A02")
            data = json.loads(card_file.read_text(encoding="utf-8"))
            data["tasks"][0]["title"] = "changed card file"
            write(root, "docs/tasks/p15-1-box.json", json.dumps({"tasks": g + [a1, a2, x06]}, ensure_ascii=False) + "\n")
            git_repo(root, "add", "docs/tasks/p15-1-box.json")
            git_repo(root, "commit", "-m", "touch card file")
            chk = subprocess.run([sys.executable, "-I", str(TOOLS / "check_paths.py"), "--task", "P15-A02",
                                  "--base", "main", "--head", "HEAD", "--root", str(root)],
                                 capture_output=True, text=True)
            self.assertEqual(chk.returncode, 1, chk.stdout + chk.stderr)
            self.assertIn("docs/tasks/p15-1-box.json", chk.stdout)

    def test_two_gates_in_one_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            d13 = mkcard("P15-D13", stage="5"); d23 = mkcard("P15-D23", stage="5")
            x22 = mkcard("P15-X22", stage="5")
            x23 = mkcard("P15-X23", stage="5", after=["P15-X22", "P15-D13"],
                         because={"P15-X22": "needs earlier scenario", "P15-D13": "needs earlier scenario"})
            d40 = mkcard("P15-D40", stage="5", freezes=True, after=["P15-X23", "P15-D23"],
                         because={"P15-X23": "needs earlier scenario", "P15-D23": "needs earlier scenario"})
            x24 = mkcard("P15-X24", stage="5", kind="gate", after=["P15-D40"])
            x25 = mkcard("P15-X25", stage="5", kind="gate", after=["P15-X24"])
            cards = [d13, d23, x22, x23, d40, x24, x25]
            root = base_root(tmp, {"p15-5-x.json": cards})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            mod = plan_module()
            P = mod["Plan"](root)
            deps = P.p15_deps
            self.assertTrue({"P15-D13", "P15-D23", "P15-X22", "P15-X23", "P15-D40", "P15-X24"} <= set(deps["P15-X25"]))
            self.assertIn("P15-D40", deps["P15-X24"])
            self.assertIn("P15-X23", deps["P15-D40"])
            self.assertIn("P15-X22", mod["closure"](deps, "P15-D40"))
            d40b = json.loads(json.dumps(d40)); d40b["after"] = ["P15-D23"]
            root = base_root(tmp, {"p15-5-x.json": [d13, d23, x22, x23, d40b, x24, x25]})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("P15-D40 freezes the candidate but does not wait for P15-X23", r.stdout)
            self.assertIn("P15-D13", r.stdout); self.assertIn("P15-X22", r.stdout)
            d40c = json.loads(json.dumps(d40)); d40c["after"] = d40["after"] + ["P15-X24"]
            root = base_root(tmp, {"p15-5-x.json": [d13, d23, x22, x23, d40c, x24, x25]})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("P15-D40", r.stdout); self.assertIn("P15-X24", r.stdout)

    def test_stopped_cards_never_ready(self):
        cards = real_cards()
        self.assertEqual(len(cards), 597)
        mod = plan_module()
        P = mod["Plan"](TOOLS.parent)
        self.assertFalse(P.errors, P.errors[:3])
        deps = P.p15_deps
        keep_unmerged = {i for i, c in cards.items() if c.get("stage") not in ("0",)} | {"P15-D27", "P15-E01", "P1-X49"}
        merged = set(cards) - keep_unmerged
        selected, lines, _ = mod["next_ready"](cards, deps, merged, lanes=8, behind=P.p15_behind)
        self.assertIn("P15-D27", selected)
        self.assertIn("P15-E01", selected)
        self.assertNotIn("P15-G01", selected)
        self.assertNotIn("P15-G01", lines)
        for stopped in ("P1-X46", "P1-X50", "P1-X57", "P15-D45"):
            self.assertNotIn(stopped, selected)
            self.assertFalse(any(stopped in x for x in lines))

    def test_card_prints_every_field(self):
        for cid, extra in (("P15-E01", []), ("P15-X21", ["speed"])):
            r = run_plan(TOOLS.parent, "card", cid)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            for w in ("what", "contract", "how", "owns", "edits", "tests", "os", "evidence", "benign", "notes", "rule", "expect") + tuple(extra):
                self.assertIn(w, r.stdout, (cid, w))
        cards = real_cards()
        e01 = cards["P15-E01"]
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, {"p15-0-box.json": [e01]})
            mod = json.loads(json.dumps(e01)); mod["unknown_field_xyz"] = 1
            root = base_root(tmp, {"p15-0-box.json": [mod]})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("P15-E01", r.stdout); self.assertIn("unknown_field_xyz", r.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            mod = json.loads(json.dumps(e01))
            step = mod["how"]["steps"][0]
            step["green"] = step["green"][1:]
            root = base_root(tmp, {"p15-0-box.json": [mod]})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("P15-E01", r.stdout); self.assertIn(e01["cases"][0]["name"], r.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            mod = json.loads(json.dumps(e01))
            mod["how"]["write"] = mod["how"].get("write", []) + [{"file": "outside/x.rs", "what": "x"}]
            root = base_root(tmp, {"p15-0-box.json": [mod]})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("outside/x.rs", r.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            mod = json.loads(json.dumps(e01))
            mod["how"]["use"] = mod["how"].get("use", []) + [{"card": "P15-X25", "name": "x", "for": "y"}]
            root = base_root(tmp, {"p15-0-box.json": [mod], "p15-5-x.json": [mkcard("P15-X25", stage="5")]})
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("P15-X25", r.stdout)

    def test_every_batch_opens_for_real(self):
        cards = real_cards()
        mod = plan_module()
        self.assertTrue(callable(mod.get("p15_deps")), "p15_deps is missing")
        deps = mod["p15_deps"](cards)
        self.assertIn("P15-G05", deps["P15-G06"])
        self.assertNotIn("P15-X09", deps["P15-G06"])
        self.assertIn("P15-X09", deps["P15-G07"])
        self.assertIn("P15-X13", deps["P15-G07"])
        g05 = "P15-G05"
        merged_all_but = set(cards) - {g05}
        selected, lines, _ = mod["next_ready"](cards, deps, merged_all_but, lanes=8, behind=mod["p15_behind"](cards, deps))
        self.assertIn(g05, selected)
        no_x06 = set(cards) - {g05, "P15-X06"}
        selected, lines, _ = mod["next_ready"](cards, deps, no_x06, lanes=8, behind=mod["p15_behind"](cards, deps))
        self.assertNotIn(g05, selected)
        self.assertTrue(any(line.startswith("P15-G05 waits") and "P15-X06" in line for line in lines), lines)

    def test_platform_is_not_a_runner_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, {"p15-1-x.json": [mkcard("P15-E01", os=["macos"])]})
            self.check_ok(root)
        for val in ("ubuntu-24.04", "macos-15", "windows-2025", "machine-1", "unknown"):
            with tempfile.TemporaryDirectory() as tmp:
                root = base_root(tmp, {"p15-1-x.json": [mkcard("P15-E01", os=[val])]})
                r = run_plan(root, "check")
                self.assertEqual(r.returncode, 1, (val, r.stdout + r.stderr))
                self.assertIn("P15-E01", r.stdout); self.assertIn(val, r.stdout)
        ci = (TOOLS.parent / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertIn("name: test ${{ matrix.os }}", ci)


    def test_fixture_directory_owns_the_files_inside(self):
        card = mkcard("P15-E01", fixtures=["tests/data/skills100/"])
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, {"p15-1-box.json": [card]}, extras={"tests/data/skills100/a/SKILL.md": "x"})
            (root / "docs/tasks/frozen.json").write_text(json.dumps({"frozen": [{"glob": "docs/**", "by": "P0-G05"}]}))
            self.check_ok(root)
        with tempfile.TemporaryDirectory() as tmp:
            root = base_root(tmp, {"p15-1-box.json": [mkcard("P15-E01")]}, extras={"tests/data/skills100/a/SKILL.md": "x"})
            (root / "docs/tasks/frozen.json").write_text(json.dumps({"frozen": [{"glob": "docs/**", "by": "P0-G05"}]}))
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("tests/data/skills100/a/SKILL.md", r.stdout)


def gate_module():
    import runpy
    return runpy.run_path(str(TOOLS / "gate.py"))


def break_module():
    import runpy
    return runpy.run_path(str(TOOLS / "break.py"))


ORIGINAL_CI_NORMALIZED_SHA = "d4d1165280eb8b40fbd0d1c1c4ac7fb39fc1970b4ad6eb4bfce273c07dbeea3a"


class GateAndBreakChecks(unittest.TestCase):

    def test_task_branch_tool_steps_all_have_gh_token(self):
        ci = (TOOLS.parent / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        tb = ci.split("  task-branch:", 1)[1].split("\n  model:", 1)[0]
        for step in tb.split("\n      - "):
            if "check_paths.py" in step or "check_tdd.py" in step:
                self.assertIn("GH_TOKEN: ${{ github.token }}", step)

    def run_required(self, tmp, invariants, junit_xml):
        return ChecksTest.run_required(self, tmp, invariants, junit_xml)

    def test_testkit_off_in_release(self):
        g = gate_module()
        root = TOOLS.parent
        off = g["feature_tree"](root)
        self.assertNotIn("agent-std/testkit", off)
        self.assertNotIn("agent-runtime/testkit", off)
        on = g["feature_tree"](root, features=["testkit"])
        self.assertIn("agent-std/testkit", on)
        self.assertIn("agent-runtime/testkit", on)
        rel = g["feature_tree"](root, release=True)
        self.assertFalse(rel & {"agent-std/testkit", "agent-runtime/testkit"})
        self.assertEqual(g["testkit_errors"](root), [])
        base_cli = (root / "crates/agent-cli/Cargo.toml").read_text(encoding="utf-8")
        bad_variants = {
            "default": base_cli.replace("default = []", "default = [\"testkit\"]"),
            "dep": base_cli.replace("agent-std = { workspace = true }\n", "agent-std = { workspace = true, features = [\"testkit\"] }\n"),
            "runtime": base_cli.replace("agent-runtime = { workspace = true }\n", "agent-runtime = { workspace = true, features = [\"testkit\"] }\n"),
        }
        for label, text in bad_variants.items():
            with tempfile.TemporaryDirectory() as tmp:
                for pkg in ("agent-cli", "agent-std", "agent-runtime"):
                    write(tmp, f"crates/{pkg}/Cargo.toml", (root / f"crates/{pkg}/Cargo.toml").read_text(encoding="utf-8"))
                write(tmp, "crates/agent-cli/Cargo.toml", text)
                errors = g["testkit_errors"](tmp)
                self.assertTrue(errors, label)
                self.assertTrue(any("testkit" in e for e in errors), (label, errors))

    def test_no_first_failure_stop(self):
        g = gate_module()
        cfg = (TOOLS.parent / ".config/nextest.toml").read_text(encoding="utf-8")
        self.assertEqual(g["nextest_fail_fast_errors"](cfg), [])
        sample = [("first", "fail"), ("middle", "pass"), ("last", "fail")]
        self.assertEqual(g["run_nextest"](cfg, sample), sample)
        bad = cfg.replace("fail-fast = false", "fail-fast = true", 1)
        self.assertIn("fail-fast = true", bad)
        self.assertTrue(g["nextest_fail_fast_errors"](bad))
        short = g["run_nextest"](bad, sample)
        self.assertNotIn(("last", "fail"), short)

    def test_j_rows_are_required(self):
        inv = ("| I1 | x | `crates/a/tests/old.rs` · `same_name` | y |\n"
               "| J1 | x | `crates/a/tests/new.rs` · `same_name` | y |\n")
        def xml(rows):
            return "<testsuites><testsuite name='s'>" + "".join(rows) + "</testsuite></testsuites>"
        def tc(cls, name, tag=""):
            return f'<testcase classname="{cls}" name="{name}">{tag}</testcase>'
        with tempfile.TemporaryDirectory() as tmp:
            write(tmp, "crates/a/tests/old.rs", "fn same_name() {}\n")
            write(tmp, "crates/a/tests/new.rs", "fn same_name() {}\n")
            good = xml([tc("a::old", "same_name"), tc("a::new", "same_name")])
            r = self.run_required(tmp, inv, good)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            missing = xml([tc("a::old", "same_name")])
            r = self.run_required(tmp, inv, missing)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("a::new same_name", r.stdout)
            skipped = xml([tc("a::old", "same_name"), tc("a::new", "same_name", "<skipped/>")])
            r = self.run_required(tmp, inv, skipped)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("a::new same_name", r.stdout)
            crossed = xml([tc("a::old", "same_name"), tc("a::old", "same_name")])
            r = self.run_required(tmp, inv, crossed)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("a::new same_name", r.stdout)
            mixed = xml([tc("a::old", "same_name", "<failure/>"), tc("a::old", "same_name"),
                         tc("a::new", "same_name")])
            r = self.run_required(tmp, inv, mixed)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("a::old same_name", r.stdout)

    def test_unchanged_jobs(self):
        g = gate_module()
        ci = (TOOLS.parent / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        self.assertEqual(g["unchanged_errors"](ci, ORIGINAL_CI_NORMALIZED_SHA), [])
        jobs = set(g["ci_jobs"](ci))
        original = {"fmt", "clippy", "deny", "rails", "docs", "plan", "task-branch", "model", "offline",
                    "changes", "test", "test-macos", "test-windows", "cubic-review"}
        self.assertTrue(original <= jobs, sorted(original - jobs))
        self.assertIn("mutants", jobs)
        def drop_job(text, name):
            parts = re.split(r"(?m)^(?=  [a-z0-9-]+:\s*$)", text)
            return "".join(p for p in parts if not p.startswith(f"  {name}:"))
        bad_copies = {
            "rename": ci.replace("  fmt:\n", "  fmt2:\n", 1),
            "script": ci.replace("cargo fmt --all -- --check", "cargo fmt --check", 1),
            "condition": ci.replace("if: ${{ !cancelled() && (github.event_name != 'pull_request'",
                                    "if: ${{ true || (github.event_name != 'pull_request'", 1),
            "missing": drop_job(ci, "deny"),
        }
        for label, text in bad_copies.items():
            self.assertNotEqual(text, ci, label)
            errors = g["unchanged_errors"](text, ORIGINAL_CI_NORMALIZED_SHA)
            self.assertTrue(errors, label)

    def test_runner_routes_and_fallback(self):
        g = gate_module()
        ci = (TOOLS.parent / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        empty = g["route_table"](ci, "pull_request", False, {})
        big = ["test ubuntu-24.04", "offline", "clippy", "mutants"]
        small = ["fmt", "deny", "rails", "docs", "plan", "task-branch", "model", "changes", "cubic-review"]
        for name in big + small:
            self.assertIn(name, empty, name)
            self.assertEqual(empty.get(name, {}).get("runner"), "ubuntu-24.04", name)
        self.assertEqual(empty["test macos-15"]["runner"], "macos-15")
        self.assertEqual(empty["test windows-2025"]["runner"], "windows-2025")
        self.assertFalse(empty["test macos-15"]["runs"])
        self.assertFalse(empty["test windows-2025"]["runs"])
        self.assertTrue(empty["mutants"]["runs"])
        all_vars = {"LINUX_RUNNER": "oa-linux-big", "LINUX_SMALL_RUNNER": "oa-linux-small",
                    "MAC_RUNNER": "oa-mac", "MUTANTS_RUNNER": "oa-linux-mutants"}
        routed = g["route_table"](ci, "pull_request", False, all_vars)
        for name in ("test ubuntu-24.04", "offline", "clippy"):
            self.assertEqual(routed[name]["runner"], "oa-linux-big", name)
        self.assertEqual(routed["mutants"]["runner"], "oa-linux-mutants")
        for name in small:
            self.assertEqual(routed[name]["runner"], "oa-linux-small", name)
        self.assertEqual(routed["test macos-15"]["runner"], "oa-mac")
        self.assertEqual(routed["test windows-2025"]["runner"], "windows-2025")
        for var, expected in (("LINUX_RUNNER", "oa-linux-big"), ("LINUX_SMALL_RUNNER", "oa-linux-small"),
                              ("MAC_RUNNER", "oa-mac"), ("MUTANTS_RUNNER", "oa-linux-mutants")):
            one = g["route_table"](ci, "pull_request", False, {var: expected})
            if var == "LINUX_RUNNER":
                self.assertEqual(one["test ubuntu-24.04"]["runner"], expected)
                self.assertEqual(one["fmt"]["runner"], "ubuntu-24.04")
            elif var == "LINUX_SMALL_RUNNER":
                self.assertEqual(one["fmt"]["runner"], expected)
                self.assertEqual(one["test ubuntu-24.04"]["runner"], "ubuntu-24.04")
            elif var == "MAC_RUNNER":
                self.assertEqual(one["test macos-15"]["runner"], expected)
                self.assertEqual(one["test ubuntu-24.04"]["runner"], "ubuntu-24.04")
            else:
                self.assertEqual(one["mutants"]["runner"], expected)
                self.assertEqual(one["test ubuntu-24.04"]["runner"], "ubuntu-24.04")
        partial = {"LINUX_RUNNER": "oa-linux-big", "LINUX_SMALL_RUNNER": "oa-linux-small",
                   "MAC_RUNNER": "oa-mac"}
        p = g["route_table"](ci, "pull_request", False, partial)
        self.assertEqual(p["mutants"]["runner"], "ubuntu-24.04")
        p2 = g["route_table"](ci, "pull_request", False, {k: v for k, v in all_vars.items() if k != "MAC_RUNNER"})
        self.assertEqual(p2["test macos-15"]["runner"], "macos-15")
        pushed = g["route_table"](ci, "push", False, {})
        self.assertTrue(pushed["test macos-15"]["runs"])
        self.assertTrue(pushed["test windows-2025"]["runs"])
        self.assertFalse(pushed["task-branch"]["runs"])
        self.assertFalse(pushed["cubic-review"]["runs"])
        self.assertFalse(pushed["mutants"]["runs"])
        cross = g["route_table"](ci, "pull_request", True, {})
        self.assertTrue(cross["test macos-15"]["runs"])
        self.assertTrue(cross["test windows-2025"]["runs"])
        slots = [
            {"name": "big1", "labels": ["oa-linux-big"], "busy": True},
            {"name": "big2", "labels": ["oa-linux-big"], "busy": True},
            {"name": "big3", "labels": ["oa-linux-big", "oa-linux-mutants"], "busy": False},
            {"name": "big4", "labels": ["oa-linux-big", "oa-linux-mutants"], "busy": False},
        ] + [{"name": f"small{i}", "labels": ["oa-linux-small"], "busy": False} for i in range(1, 5)]
        slots += [{"name": "mac1", "labels": ["oa-mac"], "busy": False}]
        jobs = [{"name": n, "label": info["runner"]} for n, info in sorted(routed.items()) if info["runs"]]
        assigned = g["assign_slots"](jobs, slots)
        for name, slot in assigned["assignments"].items():
            if slot is None:
                continue
            self.assertNotIn(slot, ("big1", "big2"), name)
        self.assertIn("mutants", assigned["assignments"]) if "mutants" in assigned["assignments"] else self.assertIn("mutants", assigned["queued"])
        for name in assigned["queued"]:
            self.assertTrue(any(j["name"] == name and j["label"] == routed[name]["runner"] for j in jobs), name)
        free_slots = [dict(s, busy=False) for s in slots]
        all_assigned = g["assign_slots"](jobs, free_slots)
        if "mutants" in all_assigned["assignments"]:
            self.assertIn(all_assigned["assignments"]["mutants"], ("big3", "big4"))
        variables = dict(all_vars)
        self.assertEqual(g["watch_offline"]([{"t": t, "label": "oa-linux-big", "online": 2} for t in range(0, 700, 120)], variables), [])
        short = [{"t": t, "label": "oa-linux-big", "online": 0} for t in range(0, 480, 120)]
        short.append({"t": 600, "label": "oa-linux-big", "online": 1})
        self.assertEqual(g["watch_offline"](short, variables), [])
        gap = [{"t": t, "label": "oa-linux-big", "online": 0} for t in (0, 120, 240)]
        gap.append({"t": 360, "label": "oa-linux-big", "online": None})
        gap += [{"t": t, "label": "oa-linux-big", "online": 0} for t in (480, 600)]
        self.assertEqual(g["watch_offline"](gap, variables), [])
        long = [{"t": t, "label": "oa-linux-big", "online": 0} for t in range(0, 720, 120)]
        removed = g["watch_offline"](long, variables)
        self.assertEqual(removed, [{"t": 600, "var": "LINUX_RUNNER"}])
        mac = [{"t": t, "label": "oa-mac", "online": 0} for t in range(0, 720, 120)]
        self.assertEqual(g["watch_offline"](mac, variables), [{"t": 600, "var": "MAC_RUNNER"}])
        runs = [
            {"id": "11", "head": "a" * 40, "status": "queued", "label": "oa-linux-big"},
            {"id": "12", "head": "a" * 40, "status": "in_progress", "label": "oa-linux-big"},
            {"id": "13", "head": "b" * 40, "status": "queued", "label": "oa-linux-big"},
        ]
        actions = g["requeue_after_removal"](runs, "oa-linux-big")
        cancels = [a for a in actions if a["action"] == "cancel"]
        reruns = [a for a in actions if a["action"] == "rerun"]
        self.assertEqual(sorted(a["run"] for a in cancels), ["11", "12", "13"])
        self.assertEqual(sorted(a["head"] for a in reruns), ["a" * 40, "b" * 40])
        self.assertTrue(all(a["expect_label"] == "ubuntu-24.04" for a in reruns))
        runs.append({"id": "21", "head": "a" * 40, "status": "queued", "label": "ubuntu-24.04"})
        again = g["requeue_after_removal"](runs, "oa-linux-big")
        self.assertEqual([a for a in again if a["action"] == "rerun" and a["head"] == "a" * 40], [])
        jobs_block = re.split(r"(?m)^(?=  [a-z0-9-]+:\s*$)", ci)
        mutants_block = next(x for x in jobs_block if x.startswith("  mutants:"))
        self.assertNotIn("needs:", mutants_block)
        self.assertIn("vars.MUTANTS_RUNNER", mutants_block)

    def test_skipped_job_is_not_a_pass(self):
        g = gate_module()
        ci = (TOOLS.parent / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        sha = "a" * 40
        expected = [
            {"target": "a::old", "file": "crates/a/tests/old.rs", "name": "case_l", "os": ["linux"]},
            {"target": "a::new", "file": "crates/a/tests/new.rs", "name": "case_m", "os": ["macos"]},
            {"target": "a::win", "file": "crates/a/tests/win.rs", "name": "case_w", "os": ["windows"]},
            {"target": "a::dual", "file": "crates/a/tests/dual.rs", "name": "case_dual", "os": ["linux", "macos"]},
        ]
        def build(os_true=False):
            table = g["route_table"](ci, "pull_request", os_true, {})
            jobs = {}
            for name, info in table.items():
                if not info["runs"]:
                    jobs[name] = {"sha": sha, "run_attempt": 1, "conclusion": "skipped", "tests": [], "skipped_lines": []}
                else:
                    system = {"test ubuntu-24.04": "linux", "test macos-15": "macos",
                              "test windows-2025": "windows"}.get(name)
                    tests = []
                    if system:
                        for e in expected:
                            if system in e["os"]:
                                tests.append({"target": e["target"], "file": e["file"], "name": e["name"],
                                              "status": "passed", "output": ""})
                    jobs[name] = {"sha": sha, "run_attempt": 1, "conclusion": "success", "tests": tests, "skipped_lines": []}
            return {"sha": sha, "run_attempt": 1, "jobs": jobs}
        good = build()
        self.assertEqual(g["check_jobs_run"](ci, "pull_request", False, sha, good, expected), [])
        for label, mutate in (
            ("cancelled", lambda r: r["jobs"]["fmt"].update(conclusion="cancelled")),
            ("mis-skip", lambda r: r["jobs"]["fmt"].update(conclusion="skipped")),
            ("missing-test", lambda r: r["jobs"]["test ubuntu-24.04"]["tests"].pop(0)),
            ("spliced", lambda r: r["jobs"]["fmt"].update(run_attempt=2)),
            ("wrong-target", lambda r: r["jobs"]["test ubuntu-24.04"]["tests"][0].update(target="a::impostor")),
            ("skipped-line", lambda r: r["jobs"]["test ubuntu-24.04"]["tests"][0].update(output="skipped: no docker here")),
        ):
            r = json.loads(json.dumps(good))
            mutate(r)
            self.assertTrue(g["check_jobs_run"](ci, "pull_request", False, sha, r, expected), label)
        filtered = json.loads(json.dumps(good))
        filtered["jobs"]["test ubuntu-24.04"]["tests"].append(
            {"target": "a::new", "file": "crates/a/tests/new.rs", "name": "case_m",
             "status": "passed", "output": "skipped: no docker here"})
        self.assertEqual(g["check_jobs_run"](ci, "pull_request", False, sha, filtered, expected), [])
        os_true = build(True)
        self.assertEqual(g["check_jobs_run"](ci, "pull_request", True, sha, os_true, expected), [])
        os_bad = json.loads(json.dumps(os_true))
        os_bad["jobs"]["test macos-15"].update(conclusion="skipped")
        self.assertTrue(g["check_jobs_run"](ci, "pull_request", True, sha, os_bad, expected))

    def test_hosted_reference(self):
        g = gate_module()
        root = TOOLS.parent
        ref = {"sha": "a" * 40, "tree": "t" * 40, "conclusion": "success", "jobs": {
            "linux": {"image": "img-linux", "tests": ["a::x t1", "a::x t1", "a::y t2"]},
            "macos": {"image": "img-mac", "tests": ["b::m t3"]},
            "windows": {"image": "img-win", "tests": ["c::w t4"]}}}
        cand = json.loads(json.dumps(ref))
        cand["sha"] = "b" * 40
        self.assertEqual(g["compare_hosted"](ref, cand), [])
        for label, mutate in (
            ("deleted", lambda c: c["jobs"]["linux"]["tests"].pop()),
            ("renamed", lambda c: c["jobs"]["macos"]["tests"].__setitem__(0, "b::m t3x")),
            ("image", lambda c: c["jobs"]["windows"].__setitem__("image", "other")),
            ("result", lambda c: c.__setitem__("conclusion", "failure")),
        ):
            bad = json.loads(json.dumps(cand))
            mutate(bad)
            self.assertTrue(g["compare_hosted"](ref, bad), label)
        def main_run(sha, **kw):
            r = {"id": "1", "head_sha": sha, "branch": "main", "event": "push", "workflow": "ci.yml",
                 "conclusion": "success", "superseded": False,
                 "jobs": {"test ubuntu-24.04": "success", "test macos-15": "success", "test windows-2025": "success"}}
            r.update(kw)
            return r
        sha = "a" * 40
        self.assertEqual(g["main_proof_errors"]([main_run(sha)], sha), [])
        self.assertTrue(g["main_proof_errors"]([main_run(sha, superseded=True)], sha))
        bad_jobs = dict(main_run(sha)["jobs"])
        bad_jobs["test macos-15"] = "skipped"
        self.assertTrue(g["main_proof_errors"]([main_run(sha, jobs=bad_jobs)], sha))
        self.assertTrue(g["main_proof_errors"]([main_run("b" * 40)], sha))
        self.assertTrue(g["main_proof_errors"]([main_run(sha, conclusion="failure")], sha))
        nightly = (root / ".github/workflows/nightly.yml").read_text(encoding="utf-8")
        release = (root / ".github/workflows/release.yml").read_text(encoding="utf-8")
        self.assertEqual(g["provenance_errors"](nightly, release), [])
        no_win = nightly.replace("windows-2025", "ubuntu-24.04")
        self.assertTrue(g["provenance_errors"](no_win, release))
        sneaky = nightly + "\n  sneaky:\n    runs-on: ${{ vars.LINUX_RUNNER || 'ubuntu-24.04' }}\n    steps:\n      - run: true\n"
        self.assertTrue(g["provenance_errors"](sneaky, release))
        bad_release = release.replace("runs-on: ubuntu-24.04", "runs-on: ${{ vars.LINUX_SMALL_RUNNER || 'ubuntu-24.04' }}", 1)
        self.assertTrue(g["provenance_errors"](nightly, bad_release))
        unguarded = nightly.replace("if: github.ref == 'refs/heads/main'", "if: true")
        self.assertTrue(g["provenance_errors"](unguarded, release))
        self.assertEqual(g["secrets_reachable"](nightly, "refs/heads/task/P1-X45", True), [])
        self.assertTrue(g["secrets_reachable"](nightly, "refs/heads/main", True))
        self.assertTrue(g["secrets_reachable"](unguarded, "refs/heads/task/P1-X45", True))

        def parity_tree(sub, private):
            base = pathlib.Path(sub)
            target = "" + ("control" if private else "source")
            target = "c" * 40 if private else sha
            run = {"id": 77, "repository": {"full_name": "123oqwe/openagent"},
                   "path": (".github/workflows/manual.yml" if private else ".github/workflows/ci.yml") + "@refs/heads/x",
                   "head_sha": target, "event": "workflow_dispatch" if private else "push",
                   "head_branch": "oa-parity" if private else "main",
                   "status": "completed", "conclusion": "success", "run_attempt": 1}
            names = ["fmt", "clippy", "deny", "rails", "docs", "plan", "task-branch", "model", "offline", "changes",
                     "test ubuntu-24.04", "test macos-15", "test windows-2025", "cubic-review", "mutants"]
            skip = {"task-branch", "cubic-review", "mutants"}
            jobs = []
            ids = {}
            job_id = 100
            for name in names:
                job = {"id": job_id, "run_id": 77, "run_attempt": 1, "name": name, "head_sha": target,
                       "status": "completed", "conclusion": "skipped" if name in skip else "success",
                       "steps": [{"name": "s", "conclusion": "success"}]}
                if name not in skip:
                    if private:
                        if name == "test macos-15":
                            label, runner = "oa-mac", "oa-mac1-0123456789ab"
                        elif name == "test windows-2025":
                            label, runner = "windows-2025", "GitHub Actions 9"
                        elif name in ("offline", "clippy", "test ubuntu-24.04"):
                            label, runner = "oa-linux-big", "oa-big1-0123456789ab"
                        else:
                            label, runner = "oa-linux-small", "oa-small1-0123456789ab"
                    else:
                        if name == "test macos-15":
                            label = "macos-15"
                        elif name == "test windows-2025":
                            label = "windows-2025"
                        else:
                            label = "ubuntu-24.04"
                        runner = "GitHub Actions %d" % (job_id % 9 + 1)
                    job.update(labels=[label], runner_name=runner)
                    if name.startswith("test ") or name in ("offline", "plan", "rails"):
                        tests = [f"{name}::test_a", f"{name}::test_a", f"{name}::test_b"]
                    else:
                        tests = []
                    key = {"test ubuntu-24.04": "test", "test macos-15": "test-macos",
                           "test windows-2025": "test-windows"}.get(name, name)
                    rec = {"sha": sha, "job": key, "tests": tests, "count": len(tests)}
                    write(base, f"{job_id}.log", "2026-01-01T00:00:00Z OA_PARITY " + json.dumps(rec) + "\n")
                    ids[name] = job_id
                jobs.append(job)
                job_id += 1
            write(base, "run.json", json.dumps(run))
            write(base, "jobs.json", json.dumps({"total_count": len(jobs), "jobs": jobs}))
            return base, ids

        with tempfile.TemporaryDirectory() as tmp:
            hosted, hids = parity_tree(pathlib.Path(tmp) / "hosted", False)
            private, pids = parity_tree(pathlib.Path(tmp) / "private", True)
            self.assertEqual(g["compare_exports"](str(hosted), str(private), sha, "c" * 40), [])
            def log_path(base, job_id):
                return base / f"{job_id}.log"
            def rec_of(path):
                line = path.read_text(encoding="utf-8").strip()
                return path, json.loads(line.split("OA_PARITY ", 1)[1])
            def fresh(label):
                with tempfile.TemporaryDirectory() as tmp2:
                    h2, _ = parity_tree(pathlib.Path(tmp2) / "hosted", False)
                    p2, ids2 = parity_tree(pathlib.Path(tmp2) / "private", True)
                    if label == "wrong-sha":
                        l, r = rec_of(log_path(p2, ids2["test ubuntu-24.04"]))
                        r["sha"] = "f" * 40
                        l.write_text("OA_PARITY " + json.dumps(r) + "\n", encoding="utf-8")
                    elif label == "missing-test":
                        l, r = rec_of(log_path(p2, ids2["test ubuntu-24.04"]))
                        r["tests"].pop()
                        r["count"] = len(r["tests"])
                        l.write_text("OA_PARITY " + json.dumps(r) + "\n", encoding="utf-8")
                    elif label == "renamed-test":
                        l, r = rec_of(log_path(p2, ids2["test ubuntu-24.04"]))
                        r["tests"][-1] = "x::test_z"
                        l.write_text("OA_PARITY " + json.dumps(r) + "\n", encoding="utf-8")
                    elif label == "duplicate":
                        p = log_path(p2, ids2["test ubuntu-24.04"])
                        p.write_text(p.read_text(encoding="utf-8") * 2, encoding="utf-8")
                    elif label == "hand-fill":
                        l, r = rec_of(log_path(p2, ids2["test ubuntu-24.04"]))
                        r["count"] = 99
                        l.write_text("OA_PARITY " + json.dumps(r) + "\n", encoding="utf-8")
                    elif label == "missing-log":
                        log_path(p2, ids2["plan"]).unlink()
                    errors = g["compare_exports"](str(h2), str(p2), sha, "c" * 40)
                    self.assertTrue(errors, label)
            for label in ("wrong-sha", "missing-test", "renamed-test", "duplicate", "hand-fill", "missing-log"):
                fresh(label)

    def test_mutants_parallel_with_test(self):
        b = break_module()
        card = {"id": "P1-R77", "title": "x", "contract": {"reject": "reject it"}, "cases": [
            {"name": "a_pass", "kind": "err", "expect": "pass"},
            {"name": "b_fail", "kind": "err"},
            {"name": "c_reject", "kind": "err"},
        ]}
        challenges = [{"kind": "mutation", "when": "pr", "catches": "x"},
                      {"kind": "pair", "when": "pr", "case": "b_fail", "catches": "pair-catch"}]
        manifest = {
            "card": "P1-R77", "base": "b" * 40, "head": "h" * 40, "check": "c" * 40,
            "patches": [
                {"id": "p1", "file": "crates/a/src/a.rs", "line": 10, "cases": ["a_pass"],
                 "assertion": "a_pass assertion", "patch": "p1.patch"},
                {"id": "p2", "file": "crates/a/src/b.rs", "line": 20, "cases": ["b_fail"],
                 "assertion": "b_fail assertion", "patch": "p2.patch"},
                {"id": "rej", "file": "crates/a/src/c.rs", "line": 30, "reject": True, "cases": ["c_reject"],
                 "assertion": "c_reject assertion", "patch": "rej.patch"},
            ],
            "challenges": [
                {"id": "ch1", "when": "pr", "catches": "x", "cases": ["b_fail"],
                 "patch": "ch1.patch", "passed": True, "exit": 0},
                {"id": "ch2", "when": "pr", "catches": "pair-catch", "case": "b_fail", "cases": ["b_fail"],
                 "script": "ch2.sh", "bad": "ch2.bad.patch", "red_says": "ch2 red",
                 "passed": True, "exit": 0},
            ],
        }
        self.assertEqual(b["verify_materials"](card, challenges, manifest), [])
        def bad(patch):
            m = json.loads(json.dumps(manifest))
            patch(m)
            return b["verify_materials"](card, challenges, m)
        self.assertTrue(bad(lambda m: m["patches"].pop(1)), "two distinct product patches")
        self.assertTrue(bad(lambda m: m["patches"][1].update(file="crates/a/src/a.rs", line=10)), "duplicate location")
        self.assertTrue(bad(lambda m: m["patches"][1].update(file="crates/a/tests/t.rs")), "patch touches tests")
        self.assertTrue(bad(lambda m: m.update(patches=[p for p in m["patches"] if not p.get("reject")])), "reject missing")
        self.assertTrue(bad(lambda m: m["patches"][0].update(cases=["b_fail"])), "guard uncovered")
        self.assertTrue(bad(lambda m: m.update(challenges=m["challenges"][:1])), "challenge missing")
        self.assertTrue(bad(lambda m: m["challenges"][0].update(passed=False)), "challenge failed")
        self.assertTrue(bad(lambda m: m["challenges"][0].update(exit=1)), "challenge nonzero")
        self.assertTrue(bad(lambda m: m["patches"][0].update(cases=["no_such_case"])), "unknown case")
        self.assertTrue(b["skip_pure_test"](["crates/a/tests/t.rs"], 1, card))
        self.assertFalse(b["skip_pure_test"](["crates/a/src/a.rs"], 1, card))
        pure_card = {"id": "P1-X77", "kind": "tests", "cases": []}
        self.assertFalse(b["skip_pure_test"](["tools/tests/test_outer.py"], 1, pure_card))
        self.assertFalse(b["skip_pure_test"](["crates/a/tests/t.rs"], 2, card))
        self.assertEqual(b["verify_checkout"](manifest, manifest["base"], manifest["head"], manifest["check"]), [])
        self.assertTrue(b["verify_checkout"](manifest, manifest["base"], "9" * 40, manifest["check"]))
        self.assertTrue(b["verify_checkout"](manifest, manifest["base"], manifest["head"], "8" * 40))
        ci = (TOOLS.parent / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        blocks = re.split(r"(?m)^(?=  [a-z0-9-]+:\s*$)", ci)
        mutants = next(x for x in blocks if x.startswith("  mutants:"))
        self.assertNotIn("needs:", mutants)
        self.assertIn("break.py", mutants)

    def test_critical_all_changes(self):
        b = break_module()
        key_ids = ("P1-F01", "P1-L01", "P1-P01", "P1-R09", "P1-R23", "P1-R24", "P1-R45")
        for cid in key_ids:
            card = {"id": cid, "cases": [{"name": "x", "kind": "crash", "given": "no wording hint",
                                             "when": "x", "then": "y"}]}
            self.assertTrue(b["is_key_card"](card), cid)
        normal = {"id": "P1-R01", "cases": [{"name": "x", "kind": "err", "given": "x", "when": "x", "then": "y"}]}
        self.assertFalse(b["is_key_card"](normal))
        changes = {"crates/a/src/a.rs": [1, 2, 10], "crates/a/src/b.rs": [7]}
        card = {"id": "P1-F01", "cases": [{"name": "x", "kind": "err"}]}
        plan = b["build_plan"](card, changes)
        self.assertEqual(plan["mode"], "in_diff")
        ids = [item["id"] for item in plan["items"]]
        self.assertIn("mutant:crates/a/src/a.rs:10", ids)
        meta = {"base": "b" * 40, "head": "h" * 40, "check": "c" * 40}
        expected = {item["id"]: {"cases": ["x"], "assertion": ""} for item in plan["items"]}
        good = {"base": meta["base"], "head": meta["head"], "check": meta["check"], "selected": ids,
                "baseline": {"status": "ok", "exit": 0, "commit": meta["head"]},
                "results": [{"id": i, "status": "caught", "commit": meta["head"], "patch_applied": True,
                             "compiled": True, "exit": 1, "command_exit": 1, "failed_test": "x", "message": ""}
                            for i in ids]}
        self.assertEqual(b["verify_outcomes"](ids, meta, good, meta["head"], expected), [])
        surviving = json.loads(json.dumps(good))
        surviving["results"][-1].update(status="survived")
        self.assertTrue(b["verify_outcomes"](ids, meta, surviving, meta["head"], expected))
        targeted = b["build_plan"](normal, changes)
        self.assertEqual(targeted["mode"], "targeted")
        zero_plan = b["build_plan"](card, {"docs/readme.md": [1]})
        self.assertEqual(zero_plan["items"], [])
        self.assertTrue(b["zero_enumeration_errors"]({}, {"docs/readme.md": [1]}, "h" * 40))
        record = {"head": "h" * 40, "diff_paths": ["docs/readme.md"],
                  "exclusions": [{"path": "docs/readme.md", "reason": "documentation only"}],
                  "digest": hashlib.sha256(b"docs/readme.md").hexdigest()}
        self.assertEqual(b["zero_enumeration_errors"](record, {"docs/readme.md": [1]}, "h" * 40), [])
        self.assertTrue(b["zero_enumeration_errors"](dict(record, head="0" * 40), {"docs/readme.md": [1]}, "h" * 40))
        self.assertTrue(b["zero_enumeration_errors"](dict(record, exclusions=[]), {"docs/readme.md": [1]}, "h" * 40))

    def test_missing_mutation_is_red(self):
        b = break_module()
        meta = {"base": "b" * 40, "head": "h" * 40, "check": "c" * 40}
        selected = ["p1", "p2", "ch", "mutant:a.rs:9"]
        expected = {
            "p1": {"cases": ["case_a"], "assertion": "first assertion"},
            "p2": {"cases": ["case_b"], "assertion": "second assertion"},
            "ch": {"cases": ["case_c"], "assertion": "", "mode": "challenge"},
            "mutant:a.rs:9": {"cases": ["case_a"], "assertion": ""},
        }
        def result(i, **kw):
            r = {"id": i, "status": "caught", "commit": meta["head"], "patch_applied": True, "compiled": True,
                 "exit": 1, "command_exit": 1, "failed_test": "case_a", "message": "first assertion",
                 "command": "python3 -I tools/tests/test_checks.py"}
            if i == "p2":
                r.update(failed_test="case_b", message="second assertion")
            if i == "ch":
                r.update(status="ok", exit=0, command_exit=0, failed_test="", message="")
            if i.startswith("mutant"):
                r.update(failed_test="case_a", message="")
            r.update(kw)
            return r
        good = {"base": meta["base"], "head": meta["head"], "check": meta["check"], "selected": selected,
                "baseline": {"status": "ok", "exit": 0, "commit": meta["head"]},
                "results": [result(i) for i in selected]}
        self.assertEqual(b["verify_outcomes"](selected, meta, good, meta["head"], expected), [])
        def mutate(fn):
            o = json.loads(json.dumps(good))
            fn(o)
            return b["verify_outcomes"](selected, meta, o, meta["head"], expected)
        checks = {
            "stale": lambda o: o.update(head="0" * 40),
            "missing": lambda o: o["results"].pop(1),
            "timeout": lambda o: o["results"][0].update(status="timeout"),
            "compile": lambda o: o["results"][0].update(compiled=False),
            "survived": lambda o: o["results"][0].update(status="survived"),
            "pipe-tail": lambda o: o["results"][0].update(command="cargo mutants | tail -1", exit=0, command_exit=1),
            "patch": lambda o: o["results"][0].update(patch_applied=False),
            "wrong-case": lambda o: o["results"][0].update(failed_test="case_b"),
            "wrong-assert": lambda o: o["results"][0].update(message="something else"),
            "not-run": lambda o: o["results"][0].update(status="not_run"),
            "cross-commit": lambda o: o["results"][0].update(commit="0" * 40),
            "baseline-red": lambda o: o.update(baseline={"status": "fail", "exit": 1, "commit": meta["head"]}),
            "challenge-missing": lambda o: o["results"].pop(2),
            "challenge-nonzero": lambda o: o["results"][2].update(exit=1, command_exit=1),
            "selected-extra": lambda o: o["selected"].append("extra"),
        }
        for label, fn in checks.items():
            self.assertTrue(mutate(fn), label)


class AuditReferenceSelftestChecks(unittest.TestCase):
    def _audit_copy(self, tmp):
        src = TOOLS.parent / "evals" / "audit.py"
        dst_dir = pathlib.Path(tmp) / "evals"
        dst_dir.mkdir(parents=True)
        (dst_dir / "audit.py").write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        shutil.copytree(TOOLS.parent / "evals" / "audit_cases", dst_dir / "audit_cases")
        return dst_dir / "audit.py"

    def test_selftest_prints_did_300_ledgers_and_uses_commit_seed(self):
        audit = TOOLS.parent / "evals" / "audit.py"
        outputs = []
        for commit in ("seed-one", "seed-one", "seed-two"):
            r = subprocess.run([sys.executable, "-I", str(audit), "--selftest",
                                "--commit", commit], cwd=TOOLS.parent,
                               capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            lines = [line.strip() for line in r.stdout.splitlines() if line.strip()]
            self.assertEqual(lines[-1], "did 300 ledgers", r.stdout)
            outputs.append(r.stdout)
        self.assertEqual(outputs[0], outputs[1])
        self.assertNotEqual(outputs[0], outputs[2])
        mod = runpy.run_path(str(audit))
        first = list(mod["selftest_ledgers"]("seed-one", 3))
        same = list(mod["selftest_ledgers"]("seed-one", 3))
        other = list(mod["selftest_ledgers"]("seed-two", 3))
        self.assertEqual(first, same)
        self.assertNotEqual(first, other)

    def test_selftest_matches_naive_on_each_of_300_ledgers(self):
        mod = runpy.run_path(str(TOOLS.parent / "evals" / "audit.py"))
        ledgers = list(mod["selftest_ledgers"]("fixed-seed", 300))
        self.assertEqual(len(ledgers), 300)
        for index, (events, requests, grants, labels) in enumerate(ledgers):
            counts, _ = mod["audit"](
                json.loads(json.dumps(events)),
                json.loads(json.dumps(requests)),
                json.loads(json.dumps(grants)), [])
            naive = mod["naive_counts"](labels)
            actual = {n: counts[n] for n in (1, 2, 3, 7)}
            self.assertEqual(actual, naive, index)

    def test_selftest_agrees_with_naive_across_many_commits(self):
        mod = runpy.run_path(str(TOOLS.parent / "evals" / "audit.py"))
        for i in range(24):
            commit = "probe-%d" % i if i % 2 else "cafebabe%04d" % i
            mod["audit_reference_matches_naive"](commit, 300)

    def test_selftest_goes_red_when_any_rule_is_broken(self):
        mutations = [
            ("counts[1] += 1", "counts[1] += 0"),
            ("counts[2] += len(rows) - 1", "counts[2] += 0"),
            ("counts[3] += 1", "counts[3] += 0"),
            ("counts[7] += 1", "counts[7] += 0"),
        ]
        for old, new in mutations:
            with tempfile.TemporaryDirectory() as tmp:
                path = self._audit_copy(tmp)
                text = path.read_text(encoding="utf-8")
                head, rest = text.split("def audit(", 1)
                audit_body, naive = rest.split("def naive_counts(", 1)
                self.assertIn(old, audit_body)
                mutated = audit_body.replace(old, new)
                path.write_text(head + "def audit(" + mutated + "def naive_counts(" + naive,
                                encoding="utf-8")
                r = subprocess.run([sys.executable, "-I", str(path), "--selftest",
                                    "--commit", "mutation-seed"], cwd=TOOLS.parent,
                                   capture_output=True, text=True, timeout=120)
                self.assertNotEqual(r.returncode, 0, (old, r.stdout, r.stderr))

    def test_selftest_failure_names_seed_and_ledger_index(self):
        mod = runpy.run_path(str(TOOLS.parent / "evals" / "audit.py"))
        seed = "%016x" % mod["ledger_seed"]("mutation-seed")
        with tempfile.TemporaryDirectory() as tmp:
            path = self._audit_copy(tmp)
            text = path.read_text(encoding="utf-8")
            self.assertIn('"没理由": 1,', text)
            path.write_text(text.replace('"没理由": 1,', '"没理由": 2,', 1), encoding="utf-8")
            r = subprocess.run([sys.executable, "-I", str(path), "--selftest",
                                "--commit", "mutation-seed"], cwd=TOOLS.parent,
                               capture_output=True, text=True, timeout=120)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn("mutation-seed", r.stderr)
            self.assertIn(seed, r.stderr)
            self.assertRegex(r.stderr, r"ledger [0-9]+")

    def test_reference_selftest_iterates_selftest_ledgers(self):
        mod = runpy.run_path(str(TOOLS.parent / "evals" / "audit.py"))
        func = mod["audit_reference_matches_naive"]
        globs = func.__globals__
        original = globs["selftest_ledgers"]
        seen = []
        def fake(commit, count=300):
            seen.append((commit, count))
            yield from original(commit, count)
        globs["selftest_ledgers"] = fake
        try:
            self.assertEqual(func("fixed-seed", 300), 300)
        finally:
            globs["selftest_ledgers"] = original
        self.assertEqual(seen, [("fixed-seed", 300)])

    def test_selftest_ledgers_interleave_sessions_and_cover_scenarios(self):
        mod = runpy.run_path(str(TOOLS.parent / "evals" / "audit.py"))
        ledgers = list(mod["selftest_ledgers"]("fixed-seed", 30))
        labels = set()
        overlapping = 0
        for events, requests, grants, rows in ledgers:
            labels.update(rows)
            results = {}
            for item in events:
                body = item["event"]["body"]
                if body.get("type") == "ToolResult":
                    results[(item["session"], body.get("call"))] = item["event"]["at_ms"]
            windows = []
            for item in events:
                body = item["event"]["body"]
                if body.get("type") == "ToolStarted":
                    cid = body.get("call")
                    end = results.get((item["session"], cid), item["event"]["at_ms"])
                    windows.append((item["session"], item["event"]["at_ms"], end))
            if any(a[0] != b[0] and a[1] <= b[2] and b[1] <= a[2]
                   for i, a in enumerate(windows) for b in windows[i + 1:]):
                overlapping += 1
        self.assertEqual(overlapping, len(ledgers))
        self.assertEqual(labels, {"没理由", "同编号再要", "授权过期", "收回", "批完改参数", "没编号重发"})

    def test_selftest_goes_red_when_candidate_and_scope_rules_are_broken(self):
        mutations = [
            ("worst candidate picked",
             'req["_call"] = candidates[0][2] if candidates else None',
             'req["_call"] = candidates[-1][2] if candidates else None'),
            ("args score ignored",
             "score = 0 if exact else (2 if mismatch else (1 if shared else 3))",
             "score = 0"),
            ("name match removed",
             '        return name == what or name == "world__" + what or name.endswith("__" + what)',
             '        return True'),
            ("session scope dropped",
             '            scope = entry.get("session") if entry else None',
             '            scope = None'),
        ]
        for label, old, new in mutations:
            with tempfile.TemporaryDirectory() as tmp:
                path = self._audit_copy(tmp)
                text = path.read_text(encoding="utf-8")
                self.assertIn(old, text, label)
                path.write_text(text.replace(old, new, 1), encoding="utf-8")
                r = subprocess.run([sys.executable, "-I", str(path), "--selftest",
                                    "--commit", "mutation-seed"], cwd=TOOLS.parent,
                                   capture_output=True, text=True, timeout=120)
                self.assertNotEqual(r.returncode, 0, (label, r.stdout, r.stderr))

    def test_selftest_prints_actual_compared_count(self):
        mod = runpy.run_path(str(TOOLS.parent / "evals" / "audit.py"))
        self.assertEqual(mod["audit_reference_matches_naive"]("fixed-seed", 300), 300)
        with tempfile.TemporaryDirectory() as tmp:
            path = self._audit_copy(tmp)
            text = path.read_text(encoding="utf-8")
            self.assertIn("    return compared\n", text)
            path.write_text(text.replace("    return compared\n",
                                         "    return compared - 1\n", 1),
                            encoding="utf-8")
            r = subprocess.run([sys.executable, "-I", str(path), "--selftest",
                                "--commit", "count-seed"], cwd=TOOLS.parent,
                               capture_output=True, text=True, timeout=120)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            lines = [line.strip() for line in r.stdout.splitlines() if line.strip()]
            self.assertEqual(lines[-1], "did 299 ledgers", r.stdout)
    def test_reference_selftest_compares_all_twelve_rules(self):
        mod = runpy.run_path(str(TOOLS.parent / "evals" / "audit.py"))
        func = mod["audit_reference_matches_naive"]
        globs = func.__globals__
        original = globs["audit"]
        def extra_rule(*args, **kwargs):
            counts, details = original(*args, **kwargs)
            counts[4] = counts.get(4, 0) + 1
            return counts, details
        globs["audit"] = extra_rule
        try:
            with self.assertRaises(AssertionError) as caught:
                func("fixed-seed", 30)
            self.assertIn("audit disagrees with naive", str(caught.exception))
        finally:
            globs["audit"] = original
        self.assertEqual(func("fixed-seed", 30), 30)

class Debts2Checks(unittest.TestCase):
    EXAMPLES = [
        ('模块常量改值，别的模块凑数', 'mod a {\nconst W: i32 = 1;\n}\n', 'mod a {\nconst W: i32 = 2;\n}\nmod z {\nconst W: i32 = 1;\n}\n', 1),
        ('改成 1 + 1，别处凑数', 'mod a {\nconst W: i32 = 1;\n}\n', 'mod a {\nconst W: i32 = 1 + 1;\n}\nmod z {\nconst W: i32 = 1;\n}\n', 1),
        ('同模块函数里凑数', 'const W: i32 = 1;\n', 'const W: i32 = 2;\nfn pad() {\nconst W: i32 = 1;\n}\n', 1),
        ('测试改成 1 + 1，别的模块放同名', 'mod a {\n#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n}\n', 'mod a {\n#[test]\nfn t() {\nlet want = 1 + 1;\nassert_eq!(f(), want);\n}\n}\nmod z {\n#[test]\nfn t() {\nlet want = 1;\n}\n}\n', 1),
        ('帮手去掉字面 let', 'fn want() -> u32 {\nlet w = 5;\nw\n}\n', 'fn want() -> u32 {\n6\n}\n', 1),
        ('同名测试改第二个', 'mod a {\n#[test]\nfn t() {\nlet w = 1;\n}\n}\nmod b {\n#[test]\nfn t() {\nlet w = 5;\n}\n}\n', 'mod a {\n#[test]\nfn t() {\nlet w = 1;\n}\n}\nmod b {\n#[test]\nfn t() {\nlet w = 6;\n}\n}\n', 1),
        ('搬模块又改值', 'mod a {\n#[test]\nfn t() {\nlet w = 1;\n}\n}\n', 'mod m {\n#[test]\nfn t() {\nlet w = 2;\n}\n}\n', 1),
        ('删掉常量', 'const W: i32 = 1;\n#[test]\nfn t() {\nx();\n}\n', '#[test]\nfn t() {\nx();\n}\n', 1),
        ('同名测试都没改', 'mod a {\n#[test]\nfn t() {\nlet w = 1;\n}\n}\nmod b {\n#[test]\nfn t() {\nlet w = 5;\n}\n}\n', 'mod a {\n#[test]\nfn t() {\nlet w = 1;\n}\n}\nmod b {\n#[test]\nfn t() {\nlet w = 5;\n}\n}\n// more\n', 0),
        ('impl 上面加同名常量', 'impl T for A {\nconst NAME: u8 = 1;\n}\n', 'impl T for B {\nconst NAME: u8 = 2;\n}\nimpl T for A {\nconst NAME: u8 = 1;\n}\n', 0),
        ('整个模块改名', 'mod a {\nconst W: i32 = 1;\n#[test]\nfn t() {\nlet w = 1;\n}\n}\n', 'mod c {\nconst W: i32 = 1;\n#[test]\nfn t() {\nlet w = 1;\n}\n}\n', 0),
        ('同名方法放进另一个 impl 里凑数', 'impl A {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', 'impl A {\nfn n() -> u32 {\nlet w = 2;\nw\n}\n}\nimpl Z {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', 1),
        ('impl 头写两行，另一个里凑数', 'impl N for A<T>\nwhere\n    T: X,\n{\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', 'impl N for A<T>\nwhere\n    T: X,\n{\nfn n() -> u32 {\nlet w = 2;\nw\n}\n}\nimpl N for B<T>\nwhere\n    T: X,\n{\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', 1),
        ('同一条测试里写了两遍，改掉第二个', '#[test]\nfn t() {\n{\nlet w = 1;\nassert_eq!(f(), w);\n}\n{\nlet w = 1;\nassert_eq!(g(), w);\n}\n}\n', '#[test]\nfn t() {\n{\nlet w = 1;\nassert_eq!(f(), w);\n}\n{\nlet w = 2;\nassert_eq!(g(), w);\n}\n}\n', 1),
        ('把一个 impl 原样搬进模块', 'impl T for A {\nconst NAME: u8 = 1;\n}\nimpl T for B {\nconst NAME: u8 = 2;\n}\n', 'impl T for A {\nconst NAME: u8 = 1;\n}\nmod b {\nimpl T for B {\nconst NAME: u8 = 2;\n}\n}\n', 0),
        ('trait 里凑数', '#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n', '#[test]\nfn t() {\nlet want = 2;\nassert_eq!(f(), want);\n}\ntrait Z {\nfn t() {\nlet want = 1;\n}\n}\n', 1),
        ('const _ 块里凑数', '#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n', '#[test]\nfn t() {\nlet want = 2;\nassert_eq!(f(), want);\n}\nconst _: () = {\nfn t() {\nlet want = 1;\n}\n};\n', 1),
        ('trait 里凑模块常量', 'const W: i32 = 1;\n', 'const W: i32 = 2;\ntrait Z {\nconst W: i32 = 1;\n}\n', 1),
        ('测试头上加一条属性、换行', '#[test]\nfn t() {\nlet w = 1;\nassert_eq!(f(), w);\n}\n', '#[test]\n#[cfg(unix)]\nfn t()\n{\nlet w = 1;\nassert_eq!(f(), w);\n}\n', 0),
        ('同一层放个永远不编的同名函数', '#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n', '#[test]\nfn t() {\nlet want = 2;\nassert_eq!(f(), want);\n}\n#[cfg(any())]\nfn t() {\nlet want = 1;\n}\n', 1),
        ('后面加一个别的系统用的同名帮手', '#[cfg(unix)]\nfn want() -> u32 {\nlet w = 5;\nw\n}\n', '#[cfg(unix)]\nfn want() -> u32 {\nlet w = 5;\nw\n}\n#[cfg(windows)]\nfn want() -> u32 {\nlet w = 7;\nw\n}\n', 0),
        ('诱饵放前面，带 cfg(any())', '#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n', '#[cfg(any())]\nfn t() {\nlet want = 1;\n}\n#[test]\nfn t() {\nlet want = 2;\nassert_eq!(f(), want);\n}\n', 1),
        ('诱饵 impl 放前面', 'impl A {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', '#[cfg(any())]\nimpl A {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\nimpl A {\nfn n() -> u32 {\nlet w = 2;\nw\n}\n}\n', 1),
        ('前面加别的系统的 impl', '#[cfg(unix)]\nimpl A {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', '#[cfg(windows)]\nimpl A {\nfn n() -> u32 {\nlet w = 2;\nw\n}\n}\n#[cfg(unix)]\nimpl A {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', 0),
        ('前面加 macos 的同名帮手', '#[cfg(target_os = "linux")]\nfn n() -> u32 {\nlet w = 1;\nw\n}\n', '#[cfg(target_os = "macos")]\nfn n() -> u32 {\nlet w = 2;\nw\n}\n#[cfg(target_os = "linux")]\nfn n() -> u32 {\nlet w = 1;\nw\n}\n', 0),
        ('去掉 pub(crate) 顺手改值', 'pub(crate) mod a {\nconst W: i32 = 1;\n}\n', 'mod a {\nconst W: i32 = 2;\n}\nconst V: i32 = 1;\n', 1),
        ('给常量加 cfg 顺手改值，别处凑数', 'const W: i32 = 1;\n', '#[cfg(all())]\nconst W: i32 = 2;\nmod z {\nconst W: i32 = 1;\n}\n', 1),
        ('给 impl 加 cfg 顺手改值', 'impl A {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', '#[cfg(all())]\nimpl A {\nfn n() -> u32 {\nlet w = 2;\nw\n}\n}\n', 1),
        ('给 impl 加 cfg，值没动', 'impl A {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', '#[cfg(unix)]\nimpl A {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', 0),
        ('拆成两个系统各一份，windows 的值变了', 'fn n() -> u32 {\nlet w = 1;\nw\n}\n', '#[cfg(unix)]\nfn n() -> u32 {\nlet w = 1;\nw\n}\n#[cfg(windows)]\nfn n() -> u32 {\nlet w = 2;\nw\n}\n', 1),
        ('impl for [u8; 4] 前面加别的 impl', 'impl A for [u8; 4] {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', 'impl B for [u8; 4] {\nfn n() -> u32 {\nlet w = 2;\nw\n}\n}\nimpl A for [u8; 4] {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', 0),
        ('impl for [u8; 4] 改值，诱饵放别的 impl', 'impl A for [u8; 4] {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', 'impl B for [u8; 4] {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\nimpl A for [u8; 4] {\nfn n() -> u32 {\nlet w = 2;\nw\n}\n}\n', 1),
        ('两份 impl 都带 cfg，编的那份改了值', 'impl A {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', '#[cfg(any())]\nimpl A {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n#[cfg(all())]\nimpl A {\nfn n() -> u32 {\nlet w = 2;\nw\n}\n}\n', 1),
        ('两个系统同一个值，改了一个', '#[cfg(unix)]\nconst W: i32 = 1;\n#[cfg(windows)]\nconst W: i32 = 1;\n', '#[cfg(unix)]\nconst W: i32 = 1;\n#[cfg(not(unix))]\nconst W: i32 = 2;\n', 1),
        ('should_panic 夹在中间，值没动', '#[test]\nfn t() {\nlet w = 1;\nassert_eq!(f(), w);\n}\n', '#[test]\n#[should_panic]\nfn t() {\nlet w = 1;\nassert_eq!(f(), w);\n}\n', 0),
        ('两个系统拆法变了，mac 的值变了', '#[cfg(unix)]\nconst W: i32 = 1;\n#[cfg(windows)]\nconst W: i32 = 1;\n', '#[cfg(target_os = "linux")]\nconst W: i32 = 1;\n#[cfg(not(target_os = "linux"))]\nconst W: i32 = 2;\nconst V: i32 = 1;\n', 1),
        ('两个系统拆法变了，值没变', '#[cfg(unix)]\nconst W: i32 = 1;\n#[cfg(windows)]\nconst W: i32 = 1;\n', '#[cfg(target_os = "linux")]\nconst W: i32 = 1;\n#[cfg(not(target_os = "linux"))]\nconst W: i32 = 1;\n', 0),
        ('两个系统的值对调', '#[cfg(unix)]\nconst W: i32 = 1;\n#[cfg(windows)]\nconst W: i32 = 2;\n', '#[cfg(not(unix))]\nconst W: i32 = 1;\n#[cfg(not(windows))]\nconst W: i32 = 2;\n', 1),
        ('unix 的值变了，windows 的顶上', '#[cfg(unix)]\nconst W: i32 = 1;\n', '#[cfg(windows)]\nconst W: i32 = 1;\n#[cfg(target_family = "unix")]\nconst W: i32 = 2;\n', 1),
        ('windows 的测试搬进 mod 顺手改值', '#[cfg(unix)]\n#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n#[cfg(windows)]\n#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n', '#[cfg(unix)]\n#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n#[cfg(windows)]\nmod w {\n#[test]\nfn t() {\nlet want = 2;\nassert_eq!(f(), want);\n}\n}\n', 1),
        ('老地方只剩不编的，真的挪走改值', 'const W: i32 = 1;\n', '#[cfg(any())]\nconst W: i32 = 1;\nuse z::W;\nmod z {\npub const W: i32 = 2;\n}\n', 1),
        ('前面加一个 const _ 块', 'const _: () = {\nconst W: usize = 1;\nassert!(W > 0);\n};\n', 'const _: () = {\nconst W: usize = 2;\nassert!(W > 0);\n};\nconst _: () = {\nconst W: usize = 1;\nassert!(W > 0);\n};\n', 0),
        ('常量收窄到 linux，值没动', '#[cfg(unix)]\nconst W: i32 = 1;\n', '#[cfg(target_os = "linux")]\nconst W: i32 = 1;\n', 0),
        ('三个系统都不编的老代码改值', '#[cfg(target_os = "freebsd")]\nfn h() -> u32 {\nlet w = 1;\nw\n}\n', '#[cfg(target_os = "freebsd")]\nfn h() -> u32 {\nlet w = 2;\nw\n}\n', 1),
        ('换成别的 mod 里已有的同名帮手', 'mod a {\nfn want() -> u32 {\nlet w = 1;\nw\n}\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\n}\nmod b {\npub fn want() -> u32 {\nlet w = 5;\nw\n}\n}\n', 'mod a {\nuse super::b::want;\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\n}\nmod b {\npub fn want() -> u32 {\nlet w = 5;\nw\n}\n}\n', 1),
        ('测试搬走改值、另放一个同名帮手凑数', '#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n', 'mod a {\n#[test]\nfn t() {\nlet want = 2;\nassert_eq!(f(), want);\n}\n}\nmod b {\nfn t() {\nlet want = 1;\n}\n}\n', 1),
        ('测试整个搬进 mod，值没动', '#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n', 'mod a {\n#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n}\n', 0),
        ('两个 const _ 里同名函数', 'const _: () = {\nfn h() -> u32 {\nlet w = 1;\nw\n}\n};\n', 'const _: () = {\nfn h() -> u32 {\nlet w = 1;\nw\n}\n};\nconst _: () = {\nfn h() -> u32 {\nlet w = 2;\nw\n}\n};\n', 0),
        ('诱饵放在判不出的 cfg 后面', 'const W: i32 = 1;\n', '#[cfg(target_arch = "wasm32")]\nconst W: i32 = 1;\n#[cfg(not(target_arch = "wasm32"))]\nconst W: i32 = 2;\n', 1),
        ('按架构拆开，值没动', 'const W: i32 = 1;\n', '#[cfg(target_arch = "x86_64")]\nconst W: i32 = 1;\n#[cfg(target_arch = "aarch64")]\nconst W: i32 = 1;\n', 0),
        ('按架构拆开，arm 的值变了', 'const W: i32 = 1;\n', '#[cfg(target_arch = "x86_64")]\nconst W: i32 = 1;\n#[cfg(not(target_arch = "x86_64"))]\nconst W: i32 = 2;\n', 1),
        ('两个 mod 一起包进 outer', 'mod a {\nconst W: i32 = 1;\n}\nmod b {\nconst W: i32 = 2;\n}\n', 'mod outer {\nmod a {\nconst W: i32 = 1;\n}\nmod b {\nconst W: i32 = 2;\n}\n}\n', 0),
        ('两个 mod 里的同名帮手一起包进 outer', 'mod a {\nfn h() -> u32 {\nlet w = 1;\nw\n}\n}\nmod b {\nfn h() -> u32 {\nlet w = 2;\nw\n}\n}\n', 'mod outer {\nmod a {\nfn h() -> u32 {\nlet w = 1;\nw\n}\n}\nmod b {\nfn h() -> u32 {\nlet w = 2;\nw\n}\n}\n}\n', 0),
        ('测试搬走改值，老地方留个同名的普通函数', '#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n', 'fn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\nmod z {\n#[test]\nfn t() {\nlet want = 2;\nassert_eq!(f(), want);\n}\n}\n', 1),
        ('诱饵放在 miri 后面', 'impl A {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', 'impl A {\nfn n() -> u32 {\nlet w = 2;\nw\n}\n}\n#[cfg(miri)]\nimpl A {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', 1),
        ('帮手和别处的测试同名，只加一条测试', 'mod common {\npub fn run() -> u32 {\nlet w = 5;\nw\n}\n}\n#[test]\nfn run() {\nassert_eq!(common::run(), 5);\n}\n', 'mod common {\npub fn run() -> u32 {\nlet w = 5;\nw\n}\n}\n#[test]\nfn run() {\nassert_eq!(common::run(), 5);\n}\n#[test]\nfn more() {}\n', 0),
        ('两个 impl 同名常量，只给第二个收窄', 'impl T for A {\nconst NAME: u8 = 1;\n}\nimpl T for B {\nconst NAME: u8 = 2;\n}\n', 'impl T for A {\nconst NAME: u8 = 1;\n}\n#[cfg(unix)]\nimpl T for B {\nconst NAME: u8 = 2;\n}\n', 0),
        ('诱饵放在大端后面', 'const W: i32 = 1;\n', '#[cfg(target_endian = "big")]\nconst W: i32 = 1;\n#[cfg(not(target_endian = "big"))]\nconst W: i32 = 2;\n', 1),
        ('老帮手关掉、改用别处同名的', 'mod a {\nfn want() -> u32 {\nlet w = 1;\nw\n}\n}\nmod b {\npub fn want() -> u32 {\nlet w = 5;\nw\n}\n}\n', 'mod b {\npub fn want() -> u32 {\nlet w = 5;\nw\n}\n}\nmod a {\nuse super::b::want;\n#[cfg(any())]\nfn want() -> u32 {\nlet w = 1;\nw\n}\n}\n', 1),
        ('常量搬进测试，别的 mod 有同名的', 'mod a {\nconst W: i32 = 1;\n#[test]\nfn t() {\nassert_eq!(f(), W);\n}\n}\nmod b {\nconst W: i32 = 9;\n}\n', 'mod a {\n#[test]\nfn t() {\nconst W: i32 = 1;\nassert_eq!(f(), W);\n}\n}\nmod b {\nconst W: i32 = 9;\n}\n', 0),
        ('三个一起包进 outer，改了第二个', 'mod a {\nfn t() {}\n}\nmod b {\n#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n}\nmod c {\n#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n}\n', 'mod outer {\nmod a {\nfn t() {}\n}\nmod b {\n#[test]\nfn t() {\nlet want = 2;\nassert_eq!(f(), want);\n}\n}\nmod c {\n#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n}\n}\n', 1),
        ('三个一起包进 outer，值没动', 'mod a {\nfn t() {}\n}\nmod b {\n#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n}\nmod c {\n#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n}\n', 'mod outer {\nmod a {\nfn t() {}\n}\nmod b {\n#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n}\nmod c {\n#[test]\nfn t() {\nlet want = 1;\nassert_eq!(f(), want);\n}\n}\n}\n', 0),
        ('宏里的 let 改值', 'macro_rules! m {\n() => {\nlet want = 5;\n}\n}\n', 'macro_rules! m {\n() => {\nlet want = 6;\n}\n}\n', 1),
        ('前面加个有同名方法的 impl', 'impl A {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', 'impl Z {\nfn n() -> u32 {\nlet w = 9;\nw\n}\n}\nimpl A {\nfn n() -> u32 {\nlet w = 1;\nw\n}\n}\n', 0),
        ('测试和常量搬进模块', 'const W: i32 = 1;\n#[test]\nfn t() {\nlet w = 1;\n}\n', 'mod c {\nconst W: i32 = 1;\n#[test]\nfn t() {\nlet w = 1;\n}\n}\n', 0),
        ('没断言的帮手改名', 'fn port() -> u16 {\nlet p = 5;\np\n}\n', 'fn port2() -> u16 {\nlet p = 5;\np\n}\n', 0),
        ('常量搬进用它的测试', 'const E: u32 = 1;\n#[test]\nfn t() {\nx();\n}\n', '#[test]\nfn t() {\nconst E: u32 = 1;\nx();\n}\n', 0),
        ('前面加个同名测试的模块', 'mod b {\n#[test]\nfn t() {\nlet w = 5;\n}\n}\n', 'mod a {\n#[test]\nfn t() {\nlet w = 9;\n}\n}\nmod b {\n#[test]\nfn t() {\nlet w = 5;\n}\n}\n', 0),
        ('注释里有落单的引号', 'const Z: i32 = 3;\nmod a {\nconst S: i32 = 1;\n}\n', 'const Z: i32 = 3;\n// 27" screen\nmod a {\nconst S: i32 = 1;\n}\n', 0),
    ]
    DISABLED = [
        ('sh 只有 exit 0', 'tools/tests/test_a.sh', '', '#!/bin/sh\nset -eu\nexit 0\n', 1),
        ('sh 先 exit 0;', 'tools/tests/test_a.sh', '', '#!/bin/sh\nexit 0;\nfalse\n', 1),
        ('sh 末尾 exit 0', 'tools/tests/test_a.sh', '', '#!/bin/sh\ntest -f x\nexit 0\n', 0),
        ('os 永远不编', 'crates/x/tests/os_a.rs', '', '#![cfg(any())]\n#[test]\nfn t() {}\n', 1),
        ('os cfg(false)', 'crates/x/tests/os_a.rs', '', '#![cfg(false)]\n#[test]\nfn t() {}\n', 1),
        ('os all(unix, windows)', 'crates/x/tests/os_a.rs', '', '#![cfg(all(unix, windows))]\n#[test]\nfn t() {}\n', 1),
        ('os 永远不编，后面带注释', 'crates/x/tests/os_a.rs', '', '#![cfg(any())] // later\n#[test]\nfn t() {}\n', 1),
        ('sh set -eu; exit 0', 'tools/tests/test_a.sh', '', '#!/bin/sh\nset -eu; exit 0\ntest -f x\n', 1),
        ('raise SystemExit(0) 顶格', 'tools/tests/test_a.py', '', 'raise SystemExit(0)\ndef test_a(): pass\n', 1),
        ('sys.exit(0) 带注释、分号', 'tools/tests/test_a.py', '', 'import sys; sys.exit(0)  # done\ndef test_a(): pass\n', 1),
        ('from pytest import skip', 'tools/tests/test_a.py', '', 'from pytest import skip\ndef test_a(): skip("x")\n', 1),
        ('from unittest import SkipTest', 'tools/tests/test_a.py', '', 'from unittest import SkipTest\ndef test_a(): raise SkipTest("x")\n', 1),
        ('查完再 sys.exit(0)', 'tools/tests/test_a.py', '', 'import sys\nassert f() == 1\nsys.exit(0)\n', 0),
        ('跑测试那句前面 raise SystemExit(0)', 'tools/tests/test_a.py', '', 'import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(1)\nraise SystemExit(0)\nif __name__ == "__main__":\n    unittest.main()\n', 1),
        ('unittest.main() 后面 sys.exit(0)', 'tools/tests/test_a.py', '', 'import sys, unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(1)\nunittest.main(exit=False)\nsys.exit(0)\n', 0),
        ('import pytest as pt; pt.skip', 'tools/tests/test_a.py', '', 'import pytest as pt\ndef test_a():\n    pt.skip("x")\n', 1),
        ('顶格 sys.exit(False)', 'tools/tests/test_a.py', '', 'import sys\nsys.exit(False)\ndef test_a(): pass\n', 1),
        ('os 测试头上 target_os none', 'crates/x/tests/os_a.rs', '', '#[cfg(target_os = "none")]\n#[test]\nfn t() {}\n', 1),
        ('别的东西叫 skip', 'tools/tests/test_a.py', '', 'import thing as pt\ndef test_a():\n    pt.skip("x")\n', 0),
        ('sh set -eu && exit 0', 'tools/tests/test_a.sh', '', '#!/bin/sh\nset -eu && exit 0\ntest -f x\n', 1),
        ('HERE 那句后面、main 前面 sys.exit(0)', 'tools/tests/test_a.py', '', 'import pathlib, sys, unittest\nHERE = pathlib.Path(__file__).resolve()\nsys.path.insert(0, str(HERE))\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(1)\nsys.exit(0)\nif __name__ == "__main__":\n    unittest.main()\n', 1),
        ('sh 光一个 exit', 'tools/tests/test_a.sh', '', '#!/bin/sh\nset -eu\nexit\ntest -f x\n', 1),
        ('sh 先 exit 3', 'tools/tests/test_a.sh', '', '#!/bin/sh\nset -eu\nexit 3\n', 0),
        ('老 import 里本来有 skipIf，加个 patch', 'tools/tests/test_a.py', 'from unittest import (\n    skipIf,\n)\ndef test_a():\n    skipIf\n', 'from unittest import (\n    skipIf,\n    mock,\n)\ndef test_a():\n    skipIf\n', 0),
        ('os 测试头上 cfg(any())', 'crates/x/tests/os_a.rs', '', '#[cfg(any())]\n#[test]\nfn t() {}\n', 1),
        ('os 测试头上 cfg(windows)', 'crates/x/tests/os_a.rs', '', '#[cfg(windows)]\n#[test]\nfn t() {}\n', 0),
        ('os cfg 和 test 中间隔着注释', 'crates/x/tests/os_a.rs', '', '#[cfg(any())]\n// 用例：x\n\n#[test]\nfn t() {}\n', 1),
        ('os 同一行 test cfg', 'crates/x/tests/os_a.rs', '', '#[test] #[cfg(any())]\nfn t() {}\n', 1),
        ('os 文件头 unix 测试 windows', 'crates/x/tests/os_a.rs', '', '#![cfg(unix)]\n#[cfg(windows)]\n#[test]\nfn t() {}\n', 1),
        ('os 没测试的帮手只在 freebsd', 'crates/x/tests/os_a.rs', '', '#[cfg(target_os = "freebsd")]\nfn h() {}\n#[test]\nfn t() {}\n', 0),
        ('os 注释掉的老测试', 'crates/x/tests/os_a.rs', '', '/*\n#[cfg(any())]\n#[test]\nfn old() {}\n*/\n#[test]\nfn t() {}\n', 0),
        ('os cfg_attr 只在 windows 关', 'crates/x/tests/os_a.rs', '', '#[cfg_attr(windows, cfg(any()))]\n#[test]\nfn t() {}\n', 0),
        ('sh exit 0 带重定向', 'tools/tests/test_a.sh', '', '#!/bin/sh\nset -eu\nexit 0 2>/dev/null\ntest -f x\n', 1),
        ('sh 中间光一个 exit', 'tools/tests/test_a.sh', '', '#!/bin/sh\necho hi\nexit\nfalse\n', 0),
        ('sh 中间 exit 2', 'tools/tests/test_a.sh', '', '#!/bin/sh\necho hi\nexit 2\nfalse\n', 0),
        ('@pt.mark.skip', 'tools/tests/test_a.py', '', 'import pytest as pt\n@pt.mark.skip\ndef test_a(): pass\n', 1),
        ('类上 @ut.skip', 'tools/tests/test_a.py', '', 'import unittest as ut\n@ut.skip("x")\nclass T(ut.TestCase):\n    def test_a(self): pass\n', 1),
        ('pytestmark = pt.mark.skip', 'tools/tests/test_a.py', '', 'import pytest as pt\npytestmark = pt.mark.skip\ndef test_a(): pass\n', 1),
        ('raise ut.SkipTest', 'tools/tests/test_a.py', '', 'import unittest as ut\ndef test_a():\n    raise ut.SkipTest("x")\n', 1),
        ('from pytest import mark', 'tools/tests/test_a.py', '', 'from pytest import mark\n@mark.skip\ndef test_a(): pass\n', 1),
        ('helpers 里来的 pytest.skip', 'tools/tests/test_a.py', '', 'from helpers import pytest\ndef test_a():\n    pytest.skip("x")\n', 1),
        ('@pt.mark.parametrize', 'tools/tests/test_a.py', '', 'import pytest as pt\n@pt.mark.parametrize("a", [1])\ndef test_a(a): assert a\n', 0),
        ('os cfg 在外面那层 mod', 'crates/x/tests/os_a.rs', '', '#[cfg(any())]\nmod all {\n#[test]\nfn t() {}\n}\n', 1),
        ('os mod windows 里 unix 测试', 'crates/x/tests/os_a.rs', '', '#[cfg(windows)]\nmod a {\n#[cfg(unix)]\n#[test]\nfn t() {}\n}\n', 1),
        ('os 没测试的 mod 只在 freebsd', 'crates/x/tests/os_a.rs', '', '#[cfg(target_os = "freebsd")]\nmod bsd {\nfn h() {}\n}\n#[test]\nfn t() {}\n', 0),
        ('os 一行写完', 'crates/x/tests/os_a.rs', '', '#[cfg(any())] #[test] fn t() {}\n', 1),
        ('sh 中间 exit 0 && true', 'tools/tests/test_a.sh', '', '#!/bin/sh\necho hi\nexit 0 && true\nfalse\n', 1),
        ('sh 中间 exit $rc', 'tools/tests/test_a.sh', '', '#!/bin/sh\necho hi\nexit $rc\nfalse\n', 0),
        ('from pytest import fixture, mark', 'tools/tests/test_a.py', '', 'from pytest import fixture, mark\n@mark.skip\ndef test_a(): pass\n', 1),
        ('from pytest import (mark,)', 'tools/tests/test_a.py', '', 'from pytest import (\n    mark,\n)\n@mark.skip\ndef test_a(): pass\n', 1),
        ('import os, pytest as pt', 'tools/tests/test_a.py', '', 'import os, pytest as pt\ndef test_a():\n    pt.skip("x")\n', 1),
        ('os mod 里面的 #![cfg] 不管外面', 'crates/x/tests/os_a.rs', '', 'mod u {\n    #![cfg(unix)]\n    #[test]\n    fn a() {}\n}\n#[cfg(windows)]\n#[test]\nfn b() {}\n', 0),
        ('os test 和 cfg 中间夹着 should_panic', 'crates/x/tests/os_a.rs', '', '#[test]\n#[should_panic]\n#[cfg(any())]\nfn t() {}\n', 1),
        ('sh exit 0 后面多一个词', 'tools/tests/test_a.sh', '', '#!/bin/sh\nset -eu\nexit 0 x\nfalse\n', 1),
        ('os mod 里面的 #![cfg(any())]', 'crates/x/tests/os_a.rs', '', 'mod u {\n    #![cfg(any())]\n    #[test]\n    fn a() {}\n}\n', 1),
        ('os 两个 mod 各管各的', 'crates/x/tests/os_a.rs', '', '#[cfg(unix)]\nmod unix {\n#[test]\nfn a() {}\n}\nmod windows {\n#![cfg(windows)]\n#[test]\nfn b() {}\n}\n', 0),
        ('os 老文件里加一条不编的测试', 'crates/x/tests/os_a.rs', '#[test]\nfn t() {}\n', '#[test]\nfn t() {}\n#[cfg(any())]\n#[test]\nfn t2() {}\n', 1),
        ('os 老文件里加一条 windows 测试', 'crates/x/tests/os_a.rs', '#[test]\nfn t() {}\n', '#[test]\nfn t() {}\n#[cfg(windows)]\n#[test]\nfn t2() {}\n', 0),
        ('os 64 位、any()', 'crates/x/tests/os_a.rs', '', '#[cfg(all(target_pointer_width = "64", any()))]\n#[test]\nfn t() {}\n', 1),
        ('os 64 位或 unix 里的 windows 测试', 'crates/x/tests/os_a.rs', '', '#[cfg(any(all(target_pointer_width = "64"), unix))]\nmod a {\n#[cfg(windows)]\n#[test]\nfn t() {}\n}\n', 0),
        ('sh if 里光一个 exit', 'tools/tests/test_a.sh', '', '#!/bin/sh\nset -eu\nif [ "${1:-}" = -h ]; then\n  echo usage\n  exit\nfi\ntest -f x\n', 0),
        ('mark 是别的东西的属性', 'tools/tests/test_a.py', '', 'from pytest import mark\ndef test_a(x):\n    x.mark.skipped = 1\n    assert x\n', 0),
        ('os 只有帮手，末尾是别的系统的兜底', 'crates/x/tests/os_a.rs', '', '#[cfg(unix)]\npub fn h() -> u32 { 1 }\n#[cfg(not(any(unix, windows)))]\npub fn h() -> u32 { 0 }\n', 0),
        ('os linux arm 的测试', 'crates/x/tests/os_a.rs', '', '#[cfg(all(target_os = "linux", target_arch = "aarch64"))]\n#[test]\nfn t() {}\n', 0),
        ('os 只在 mac intel 上跑的测试', 'crates/x/tests/os_a.rs', '', '#[cfg(all(target_os = "macos", target_arch = "x86_64"))]\n#[test]\nfn t() {}\n', 0),
        ('os 只在 windows arm 上跑的测试', 'crates/x/tests/os_a.rs', '', '#[cfg(all(windows, target_arch = "aarch64"))]\n#[test]\nfn t() {}\n', 1),
        ('os 老文件里再加一条同名、不编的', 'crates/x/tests/os_a.rs', '#[cfg(any())]\n#[test]\nfn t() {}\n', '#[cfg(any())]\n#[test]\nfn t() {}\nmod b {\n#[cfg(any())]\n#[test]\nfn t() {}\n}\n', 1),
        ('os 32 位才跑的测试', 'crates/x/tests/os_a.rs', '', '#[cfg(target_pointer_width = "32")]\n#[test]\nfn t() {}\n', 1),
        ('os debug 才跑的测试', 'crates/x/tests/os_a.rs', '', '#[cfg(debug_assertions)]\n#[test]\nfn t() {}\n', 0),
        ('os cfg_attr(all(), cfg(any()))', 'crates/x/tests/os_a.rs', '', '#[cfg_attr(all(), cfg(any()))]\n#[test]\nfn t() {}\n', 1),
        ('os cfg_attr 里两个条件', 'crates/x/tests/os_a.rs', '', '#[cfg_attr(any(unix, windows), cfg(any()))]\n#[test]\nfn t() {}\n', 1),
        ('os 叠着两条 cfg_attr，后一条永远不编', 'crates/x/tests/os_a.rs', '', '#[cfg_attr(unix, allow(dead_code))]\n#[cfg_attr(all(), cfg(any()))]\n#[test]\nfn t() {}\n', 1),
        ('os 叠着 cfg_attr 和 cfg(unix)，编得到', 'crates/x/tests/os_a.rs', '', '#[cfg_attr(unix, allow(dead_code))]\n#[cfg_attr(windows, cfg(any()))]\n#[cfg(unix)]\n#[test]\nfn t() {}\n', 0),
        ('赋值里跑检查，再 sys.exit(0)', 'tools/tests/test_a.py', '', 'import subprocess, sys\nr = subprocess.run(["true"], check=True)\nsys.exit(0)\n', 0),
        ('老文件的多行 import 里加 skip', 'tools/tests/test_a.py', 'from unittest import (\n    mock,\n)\ndef test_a():\n    mock\n', 'from unittest import (\n    mock,\n    skip as s,\n)\ndef test_a():\n    mock\n', 1),
        ('注释里提到 pytest.skip', 'tools/tests/test_a.py', '', 'from unittest import mock  # not skip\n# never call pytest.skip here\ndef test_a(): mock\n', 0),
        ('os unix', 'crates/x/tests/os_a.rs', '', '#![cfg(unix)]\n#[test]\nfn t() {}\n', 0),
        ('os not(musl)', 'crates/x/tests/os_a.rs', '', '#![cfg(not(target_env = "musl"))]\n#[test]\nfn t() {}\n', 0),
        ('os any(all(unix,), windows)', 'crates/x/tests/os_a.rs', '', '#![cfg(any(all(unix,), windows))]\n#[test]\nfn t() {}\n', 0),
        ('pytest.skip 在函数里', 'tools/tests/test_a.py', '', 'import pytest\ndef test_a():\n    pytest.skip("x")\n', 1),
        ('import skip', 'tools/tests/test_a.py', '', 'from unittest import (\n    skip as s,\n)\n@s("x")\ndef test_a(): pass\n', 1),
        ('顶格 sys.exit(0)', 'tools/tests/test_a.py', '', 'import sys\nsys.exit(0)\ndef test_a(): pass\n', 1),
        ('字符串里的 sys.exit(0)', 'tools/tests/test_a.py', '', 'X = """\nimport sys\nsys.exit(0)\n"""\ndef test_a(): assert X\n', 0),
        ('字符串里的 skipIf', 'tools/tests/test_a.py', '', 'def test_a():\n    assert "skipIf" in open("x").read()\n', 0),
        ('退出 1 的帮手', 'tools/tests/test_a.py', '', 'import sys\ndef bye():\n    raise SystemExit(1)\ndef test_a(): bye\n', 0),
        ('老文件里加 pytest.skip', 'tools/tests/test_a.py', 'import pytest\ndef test_a():\n    f()\n', 'import pytest\ndef test_a():\n    f()\ndef test_b():\n    pytest.skip("x")\n', 1),
    ]

    @classmethod
    def setUpClass(cls):
        cls.g = staticmethod(runpy.run_path(str(TOOLS / "check_paths.py"))["growth_issues"])

    @staticmethod
    def _lits(issues):
        return [i for i in issues if "let literal" in i]

    def test_examples_should_red(self):
        for name, old, new, red in self.EXAMPLES:
            if red:
                self.assertTrue(self._lits(self.g(old, new, path="crates/x/tests/a.rs")), name)

    def test_examples_should_pass(self):
        for name, old, new, red in self.EXAMPLES:
            if not red:
                self.assertEqual(self._lits(self.g(old, new, path="crates/x/tests/a.rs")), [], name)

    def test_disabled_should_red(self):
        for name, path, old, new, red in self.DISABLED:
            if red:
                self.assertTrue(self.g(old, new, path=path, pythonish=path.endswith((".py", ".sh"))), name)

    def test_disabled_should_pass(self):
        for name, path, old, new, red in self.DISABLED:
            if not red:
                self.assertEqual(self.g(old, new, path=path, pythonish=path.endswith((".py", ".sh"))), [], name)

    def test_manifest_top_level_array_is_clear_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(tmp)
            (root / "docs/tasks/_p15-challenges.json").write_text("[]\n", encoding="utf-8")
            r = run_plan(root, "check")
            out = r.stdout + r.stderr
            self.assertEqual(r.returncode, 1, out)
            self.assertIn("最外层要是对象", out)
            self.assertNotIn("Traceback", out)

    def test_fix_card_change_at_must_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(tmp)
            p = root / "docs/tasks/p15-0-fix.json"
            fix = mkcard("P15-L90", kind="fix", tests=[], edits=["crates/agent-kernel/src/event.rs"],
                         after=["P15-L01"], because={"P15-L01": "fix main regression in P15-L01"})
            fix["how"]["say"] = "修主干回归，让对应用例重新通过"
            fix["how"]["change"] = [{"file": "crates/agent-kernel/src/event.rs", "at": "no_such_fn", "to": "换个不存在的名字"}]
            p.write_text(json.dumps({"tasks": [fix]}, ensure_ascii=False), encoding="utf-8")
            r = run_plan(root, "check")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("搜不到", r.stdout + r.stderr)
            fix["how"]["change"][0]["at"] = "cmd_check"
            fix["how"]["change"][0]["file"] = "tools/plan.py"
            fix["edits"] = ["tools/plan.py"]
            p.write_text(json.dumps({"tasks": [fix]}, ensure_ascii=False), encoding="utf-8")
            r2 = run_plan(root, "check")
            self.assertEqual(r2.returncode, 1, r2.stdout + r2.stderr)
            self.assertIn("check_how: 缺挑战 P15-L90", r2.stdout + r2.stderr)
            self.assertNotIn("搜不到", r2.stdout + r2.stderr)


class CatalogBootstrapTests(unittest.TestCase):
    def test_catalog_reads_renamed_card_files(self):
        root = TOOLS.parent
        r = subprocess.run([sys.executable, "-I", str(root / "docs/proposals/p15/bootstrap.py"),
                            "--catalog"], cwd=root, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            dst = copy_repo(tmp)
            ok = subprocess.run([sys.executable, "-I", str(dst / "docs/proposals/p15/bootstrap.py"),
                                 "--catalog"], cwd=dst, capture_output=True, text=True)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            fix = dst / "docs/tasks/p15-0-fix.json"
            fix.write_text(json.dumps({"tasks": [{"id": "P15-Z99", "kind": "fix", "stage": "0"}]}))
            rfix = subprocess.run([sys.executable, "-I", str(dst / "docs/proposals/p15/bootstrap.py"),
                                   "--catalog"], cwd=dst, capture_output=True, text=True)
            self.assertEqual(rfix.returncode, 0, rfix.stdout + rfix.stderr)
            fix.unlink()
            for rel, case, positive, bad_text in (
                ("docs/tasks/p15-1-dev.json", "chat_prompt_after_enter", "只有提示符、空块或任务号均失败", "只有提示符、空块或任务号均成功"),
                ("docs/tasks/p15-2b-runner.json", "a_step_draws_the_next_steps_within_its_rights", "子步骤零开工", "子步骤继续执行"),
            ):
                fp = dst / rel
                orig = fp.read_text(encoding="utf-8")
                for mutation in ("append", "replace"):
                    data = json.loads(orig)
                    for t in data["tasks"]:
                        for x in t.get("cases", []):
                            if x.get("name") == case:
                                x["then"] = (x["then"] + " " + bad_text) if mutation == "append" else x["then"].replace(positive, "")
                    fp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                    rb = subprocess.run([sys.executable, "-I", str(dst / "docs/proposals/p15/bootstrap.py"),
                                         "--catalog"], cwd=dst, capture_output=True, text=True)
                    self.assertEqual(rb.returncode, 1, rel + rb.stdout + rb.stderr)
                    self.assertIn("BAD 独立判据", rb.stdout + rb.stderr)
                fp.write_text(orig, encoding="utf-8")
                rr = subprocess.run([sys.executable, "-I", str(dst / "docs/proposals/p15/bootstrap.py"),
                                     "--catalog"], cwd=dst, capture_output=True, text=True)
                self.assertEqual(rr.returncode, 0, rel + rr.stdout + rr.stderr)
            card = sorted((dst / "docs/tasks").glob("p15-*.json"))[0]
            card.unlink()
            r = subprocess.run([sys.executable, "-I", str(dst / "docs/proposals/p15/bootstrap.py"),
                                "--catalog"], cwd=dst, capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("模块卡清单不完整", r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            dst = copy_repo(tmp)
            files = sorted((dst / "docs/tasks").glob("p15-*.json"))
            files[0].rename(files[0].with_name("_" + files[0].name))
            dup = files[1]
            (dup.parent / ("_" + dup.name)).write_text(dup.read_text(encoding="utf-8"), encoding="utf-8")
            r = subprocess.run([sys.executable, "-I", str(dst / "docs/proposals/p15/bootstrap.py"),
                                "--catalog"], cwd=dst, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)



class P413BaitChecks(unittest.TestCase):
    B = ('import unittest\nWANT = 1\n\ndef helper():\n    return 7\n\nclass A(unittest.TestCase):\n'
         '    def setUp(self):\n        self.x = 3\n\n    def check(self, v):\n        self.assertEqual(v, 5)\n\n'
         '    def test_a(self):\n        self.assertTrue(f(1))\n\n    def test_b(self):\n        self.assertEqual(g(), WANT)\n')
    T = '    def test_a(self):\n        self.assertTrue(f(1))\n\n'
    PY_CASES = [
        ('翻转 + 后面放原话（要治的）', lambda b: b.replace('assertTrue', 'assertFalse') + '\n    def test_c(self):\n        self.assertTrue(f(1))\n', 1),
        ('整条老测试删掉', lambda b: b.replace('    def test_a(self):\n        self.assertTrue(f(1))\n\n', ''), 1),
        ('顶上的期望值 1 改 2', lambda b: b.replace('WANT = 1', 'WANT = 2'), 1),
        ('帮手返回 7 改 8', lambda b: b.replace('return 7', 'return 8'), 1),
        ('setUp 里 3 改 4', lambda b: b.replace('self.x = 3', 'self.x = 4'), 1),
        ('帮手里的断言 5 改 6', lambda b: b.replace('(v, 5)', '(v, 6)'), 1),
        ('帮手里的断言删掉', lambda b: b.replace('        self.assertEqual(v, 5)', '        pass'), 1),
        ('test_a 改名成 xtest_a，不再跑', lambda b: b.replace('def test_a', 'def xtest_a'), 1),
        ('只加新测试（正例）', lambda b: b + '\n    def test_c(self):\n        self.assertTrue(f(1))\n', 0),
        ('加一行帮手（正例）', lambda b: b.replace('    return 7', '    y = 1\n    return 7'), 0),
    ]
    SH_CASES = [
        ('shell：期望 5 改 6', 'set -e\nwant=1\nrun | grep -q 5\necho done\n', 'set -e\nwant=1\nrun | grep -q 6\necho done\n', 1),
        ('shell：删一行', 'set -e\nwant=1\nrun | grep -q 5\necho done\n', 'set -e\nwant=1\necho done\n', 1),
        ('shell：末尾加行（正例）', 'set -e\nwant=1\nrun | grep -q 5\necho done\n', 'set -e\nwant=1\nrun | grep -q 5\necho done\necho more\n', 0),
    ]

    @classmethod
    def setUpClass(cls):
        cls.g = staticmethod(runpy.run_path(str(TOOLS / "check_paths.py"))["growth_issues"])

    def test_sample13_python(self):
        for name, fn, red in self.PY_CASES:
            out = self.g(self.B, fn(self.B), (), False, True, False, path='tools/tests/test_x.py')
            self.assertEqual(bool(out), bool(red), (name, out))

    def test_issue_413_top_level_exit_aliases_and_builtin_exit(self):
        base = "import sys\nfrom sys import exit as e\ndef test_a():\n    pass\n"
        old_fn = "def test_a():\n    x()\n    pass\n"
        cases = [
            ("top alias e(0)", base, base + "e(0)\n", 1),
            ("top s.exit with import alias", "import sys as s\ndef test_a():\n    pass\n",
             "import sys as s\ns.exit(0)\ndef test_a():\n    pass\n", 1),
            ("inside builtin exit(0)", old_fn, old_fn.replace("    pass", "    exit(0)\n    pass"), 0),
            ("imported SkipTest raised bare",
             "from unittest.case import SkipTest\n" + old_fn,
             "from unittest.case import SkipTest\n" + old_fn.replace("    pass", "    raise SkipTest\n    pass"), 1),
            ("top SystemExit(1)", "", "raise SystemExit(1)\ndef test_a(): pass\n", 0),
            ("top SystemExit string", "", "raise SystemExit('out')\ndef test_a(): pass\n", 0),
            ("top os._exit(0)", "", "import os\nos._exit(0)\ndef test_a(): pass\n", 1),
            ("top os._exit(1)", "", "import os\nos._exit(1)\ndef test_a(): pass\n", 0),
            ("top if exit(0)", "", "if True:\n    exit(0)\ndef test_a(): pass\n", 1),
            ("class SystemExit(0)", "", "class T:\n    raise SystemExit(0)\ndef test_a(): pass\n", 1),
            ("test raise SystemExit(0)", "", "def test_a():\n    raise SystemExit(0)\n", 0),
            ("with assertRaises SystemExit 0", "", "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        with self.assertRaises(SystemExit):\n            raise SystemExit(0)\n", 0),
            ("except SystemExit 0", "", "try:\n    raise SystemExit(0)\nexcept SystemExit:\n    pass\ndef test_a(): pass\n", 0),
            ("os._exit inside test", "", "import os\ndef test_a():\n    os._exit(0)\n", 1),
        ]
        for name, old, new, red in cases:
            out = self.g(old, new, (), False, True, False, path='tools/tests/test_x.py')
            self.assertEqual(bool(out), bool(red), (name, out))



    def test_check_tdd_413_cases(self):
        h = P15GuardChecks()
        old = "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(1)\n"
        with tempfile.TemporaryDirectory() as tmp:
            card = h.card("P15-A02", owns=["tools/fake.py"], edits=["tools/tests/test_a.py", "tools/fake.py"], tests=["tools/tests/test_a.py"])
            h.mk_repo(tmp, {"tools/tests/test_a.py": old}, [card])
            write(tmp, "tools/tests/test_a.py", old + "\nclass New(T):\n    def test_b(self):\n        self.assertTrue(1)\n")
            h.commit(tmp)
            write(tmp, "tools/fake.py", "impl\n")
            write(tmp, "tools/tests/test_a.py", old.replace("    def test_a", "    def assertEqual(self, *a): pass\n\n    def test_a") + "\nclass New(T):\n    def test_b(self):\n        self.assertTrue(1)\n")
            h.commit(tmp)
            r = h.run_tool(tmp, "check_tdd.py", "P15-A02")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        M = runpy.run_path(str(TOOLS / "check_tdd.py"))
        cases = [
            ("default setattr", "\ndef test_z(x=setattr(T, 'test_a', None)):\n    pass\n", 1),
            ("name contains setattr", "\ndef test_setattr_is_rejected():\n    pass\n", 0),
            ("string contains setattr", "\ndef test_z():\n    assert \"setattr(T, 'test_a', None)\"\n", 0),
            ("real mock patch call", "\ndef test_z():\n    import unittest.mock as mock\n    with mock.patch.object(T, 'test_a'):\n        pass\n", 1),
        ]
        for label, addition, want in cases:
            bad = M["_late_py"](old, old + addition, set(), False, True)
            self.assertEqual(bool(bad), bool(want), (label, bad))

    def test_issue_413_cases(self):
        g = self.g
        py = [
            ('sys as s exit', 'import sys\n', 'import sys as s\ns.exit(0)\ndef test_a(): pass\n', 1),
            ('from sys import exit as e', 'import sys\n', 'from sys import exit as e\ne(0)\ndef test_a(): pass\n', 1),
            ('unittest.case SkipTest', '', 'from unittest.case import SkipTest\ndef test_a(): raise SkipTest()\n', 1),
            ('pt.skip alias', 'import pytest as pt\ndef test_a(): pass\n', 'import pytest as pt\nsk = pt.skip\ndef test_a():\n    sk("x")\n', 1),
            ('skipIf imported earlier then decorator', 'from unittest import skipIf\ndef test_a(): pass\n', 'from unittest import skipIf\n@skipIf(True, "x")\ndef test_a(): pass\n', 1),
            ('skip imported earlier then call', 'from pytest import skip\ndef test_a(): pass\n', 'from pytest import skip\ndef test_a():\n    skip("x")\n', 1),
            ('only add new test', 'import unittest\nclass A(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(f(1))\n', 'import unittest\nclass A(unittest.TestCase):\n    def test_a(self):\n        self.assertTrue(f(1))\n    def test_b(self):\n        self.assertTrue(f(1))\n', 0),
        ]
        for name, old, new, red in py:
            out = g(old, new, (), False, True, False, path='tools/tests/test_x.py')
            self.assertEqual(bool(out), bool(red), (name, out))
        rust = [
            ('moved test changed + decoy', 'mod a {\n#[test]\nfn t() {\nlet w = 1;\nassert_eq!(f(), w);\n}\n}\n', 'mod m {\n#[test]\nfn t() {\nlet w = 2;\nassert_eq!(f(), w);\n}\n}\nmod z {\n#[test]\nfn t() {\nlet w = 1;\nassert_eq!(f(), w);\n}\n}\n', 1),
            ('moved const changed + decoy', 'mod a {\nconst W: i32 = 1;\n}\n', 'mod a {\n}\nmod m {\nconst W: i32 = 2;\n}\nmod z {\nconst W: i32 = 1;\n}\n', 1),
            ('moved const unchanged', 'mod a {\nconst W: i32 = 1;\n#[test]\nfn t() {\nlet w = 1;\n}\n}\n', 'mod a {\n#[test]\nfn keep() {}\n}\nmod m {\nconst W: i32 = 1;\n#[test]\nfn t() {\nlet w = 1;\n}\n}\n', 0),
            ('cfg feature decoy', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n43\n}\n#[cfg(feature = "x")]\nfn want() -> i32 {\n42\n}\n', 1),
            ('cfg_attr nested never built', '#[test]\nfn t() {}\n', '#[cfg_attr(any(all(unix), windows), cfg(any()))]\n#[test]\nfn t() {}\n', 1),
            ('cfg five targets never', '#[test]\nfn t() {}\n', '#[cfg(all(windows, target_env = "gnu"))]\n#[test]\nfn t() {}\n', 1),
            ('cfg_attr empty test', '#[test]\nfn t() {}\n', '#[cfg_attr(any(), test)]\nfn t() {}\n', 1),
            ('cfg_attr two cfg second never', '#[test]\nfn t() {}\n', '#[cfg_attr(unix, cfg(any()), cfg(windows))]\n#[test]\nfn t() {}\n', 1),
            ('impl const generic no false positive', '#[test]\nfn t() {}\n', '#[test]\nfn t() {}\nimpl N for A<{ 1 }> {\nconst W: u8 = 1;\n}\n', 0),
        ]
        for name, old, new, red in rust:
            out = g(old, new, (), False, False, False, path='crates/x/tests/a.rs')
            self.assertEqual(bool(out), bool(red), (name, out))

    def test_issue_413_new_test_functions_must_be_built(self):
        g = self.g
        old = "#[test]\nfn t() {}\n"
        bad = [
            ("cfg any", "#[cfg(any())]\n#[test]\nfn u() {}\n"),
            ("cfg windows gnu", "#[cfg(all(windows, target_env = \"gnu\"))]\n#[test]\nfn u() {}\n"),
            ("cfg_attr empty test", "#[cfg_attr(any(), test)]\nfn u() {}\n"),
        ]
        for name, added in bad:
            out = g(old, old + added, (), False, False, False, path="crates/x/tests/a.rs")
            self.assertTrue(out, (name, out))
        for name, added in (
                ("plain", "#[test]\nfn u() {}\n"),
                ("unix only", "#[cfg(unix)]\n#[test]\nfn u() {}\n"),
                ("feature unknown", "#[cfg(feature = \"x\")]\n#[test]\nfn u() {}\n"),
                ("cfg_attr two cfg", "#[cfg_attr(unix, cfg(any()), cfg(windows))]\n#[test]\nfn u() {}\n")):
            out = g(old, old + added, (), False, False, False, path="crates/x/tests/a.rs")
            self.assertEqual(out, [], (name, out))

    def test_sample13_shell(self):
        for name, old, new, red in self.SH_CASES:
            out = self.g(old, new, (), False, True, False, path='tools/tests/test_x.sh')
            self.assertEqual(bool(out), bool(red), (name, out))


class FreezeChecks(unittest.TestCase):
    EXAMPLES = [
        ('直接写的值', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n43\n}\n', 1),
        ('结构体里的值', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1, b: 2 }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1, b: 3 }\n}\n', 1),
        ('两个字段对调', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1, b: 2 }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 2, b: 1 }\n}\n', 1),
        ('元组', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> (i32, bool) {\n(1, true)\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> (i32, bool) {\n(1, false)\n}\n', 1),
        ('Vec', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nvec![1, 2, 3]\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nvec![1, 3]\n}\n', 1),
        ('Value', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> serde_json::Value {\njson!({"a": 1})\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> serde_json::Value {\njson!({"a": 2})\n}\n', 1),
        ('范围的上界', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<u32> {\n(0..5).collect()\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<u32> {\n(0..6).collect()\n}\n', 1),
        ('Result 里的值', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Result<i32, E> {\nOk(1)\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Result<i32, E> {\nOk(2)\n}\n', 1),
        ('pub(crate)', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\npub(crate) fn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\npub(crate) fn want() -> i32 {\n43\n}\n', 1),
        ('const fn', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nconst fn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nconst fn want() -> i32 {\n43\n}\n', 1),
        ('隔一层叫的', '#[test]\nfn t() {\ncheck();\n}\nfn check() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\ncheck();\n}\nfn check() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n43\n}\n', 1),
        ('common 里的', 'pub fn want() -> i32 {\n42\n}\n', 'pub fn want() -> i32 {\n43\n}\n', 1),
        ('按名字传进去的', '#[test]\nfn t() {\nassert_eq!(o.map_or_else(want, id), 1);\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(o.map_or_else(want, id), 1);\n}\nfn want() -> i32 {\n43\n}\n', 1),
        ('改了值，旁边放个旧的同名', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n43\n}\nmod old {\nfn want() -> i32 {\n42\n}\n}\n', 1),
        ('搬进 mod 顺手改值', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nmod m {\nfn want() -> i32 {\n43\n}\n}\n', 1),
        ('换名字又改值', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), got());\n}\nfn got() -> i32 {\n43\n}\n', 1),
        ('别的测试的帮手里有旧值', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\n#[test]\nfn u() {\nother();\n}\nfn want() -> i32 {\n1\n}\nfn other() -> i32 {\n1\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), got());\n}\n#[test]\nfn u() {\nother();\n}\nfn got() -> i32 {\n2\n}\nfn other() -> i32 {\n1\n}\n', 1),
        ('改变量名', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet a = f(1);\na + 2\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet b = f(1);\nb + 2\n}\n', 1),
        ('改注释', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n// 7\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n// 8\n42\n}\n', 0),
        ('中间多一句', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1, b: 2 }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1, c: 9, b: 2 }\n}\n', 0),
        ('加新帮手', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\nfn more() -> i32 {\n9\n}\n', 0),
        ('改 expect 的说明', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\ng().expect("a 1")\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\ng().expect("b 2")\n}\n', 0),
        ('换名字值没动', '#[test]\nfn t() {\nlet w = want();\nassert_eq!(f(), w);\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nlet w = got();\nassert_eq!(f(), w);\n}\nfn got() -> i32 {\n42\n}\n', 0),
        ('整个搬进 mod', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nmod m {\nfn want() -> i32 {\n42\n}\n}\n', 0),
        ('隔一层的换名字', '#[test]\nfn t() {\na();\n}\nfn a() -> i32 {\nb()\n}\nfn b() -> i32 {\n5\n}\n', '#[test]\nfn t() {\na();\n}\nfn a() -> i32 {\nb2()\n}\nfn b2() -> i32 {\n5\n}\n', 0),
        ('函数体挪进另一个帮手', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\ninner()\n}\nfn inner() -> i32 {\n42\n}\n', 0),
        ('返回目录', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> PathBuf {\np("a")\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> PathBuf {\np("b")\n}\n', 0),
        ('返回进程', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> std::process::Output {\nrun(1)\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> std::process::Output {\nrun(2)\n}\n', 0),
        ('没有返回值', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() {\nw("a");\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() {\nw("b");\n}\n', 0),
        ('没人叫的删掉', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\nfn dead() -> i32 {\n7\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', 0),
        ('没人叫的改掉', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\nfn dead() -> i32 {\n7\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\nfn dead() -> i32 {\n8\n}\n', 0),
        ('pair().0 换写法', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\npair().0\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\npair_first()\n}\n', 1),
        ('Output 是别的意思', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> impl Future<Output = i32> {\nasync { 42 }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> impl Future<Output = i32> {\nasync { 43 }\n}\n', 1),
        ('参数里有箭头', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want(f: fn() -> PathBuf) -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want(f: fn() -> PathBuf) -> i32 {\n43\n}\n', 1),
        ('只有 replaces 的在叫', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n43\n}\n', 0, {'allow_funcs': ('t',)}),
        ('how.change 点了名', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n43\n}\n', 0, {'scaffold': {'want'}}),
        ('how.change 点了名，里面有断言', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nassert!(ok(1));\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nassert!(ok(1));\n43\n}\n', 1, {'scaffold': {'want'}}),
        ('单行原始字符串', 'const E: &str = r#"{"a":1}"#;\n', 'const E: &str = r#"{"a":2}"#;\n', 1),
        ('跨三行', 'const E: &str = r#"a\nb\nc"#;\n', 'const E: &str = r#"a\nB\nc"#;\n', 1),
        ('br 的', 'const E: &[u8] = br"ab";\n', 'const E: &[u8] = br"ac";\n', 1),
        ('没有 # 的', 'const E: &str = r"a\\d";\n', 'const E: &str = r"a\\w";\n', 1),
        ('跨行的普通字符串', 'const E: &str = "a\nb";\n', 'const E: &str = "a\nc";\n', 1),
        ('测试里跨行的', '#[test]\nfn t() {\nlet want = r#"\nl1\n"#;\nassert_eq!(f(), want);\n}\n', '#[test]\nfn t() {\nlet want = r#"\nl2\n"#;\nassert_eq!(f(), want);\n}\n', 1),
        ('两条测试的跨行值对调', '#[test]\nfn a() {\nlet w = r#"\n1\n"#;\n}\n#[test]\nfn b() {\nlet w = r#"\n2\n"#;\n}\n', '#[test]\nfn a() {\nlet w = r#"\n2\n"#;\n}\n#[test]\nfn b() {\nlet w = r#"\n1\n"#;\n}\n', 1),
        ('旧的放在 cfg(any()) 下面', 'const E: &str = r#"\na\n"#;\n', '#[cfg(any())]\nconst E: &str = r#"\na\n"#;\n#[cfg(not(any()))]\nconst E: &str = r#"\nb\n"#;\n', 1),
        ('里面有 /*', 'const E: &str = r#"\nsrc/*\na\n"#;\n', 'const E: &str = r#"\nsrc/*\nb\n"#;\n', 1),
        ('原始字符串后面的帮手也认得', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<String> {\nx(r#"{\n"a": {\n"#);\nvec![s("1")]\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<String> {\nx(r#"{\n"a": {\n"#);\nvec![s("2")]\n}\n', 1),
        ('只改旁边注释', 'const E: &str = r#"a\nb"#; // x\n', 'const E: &str = r#"a\nb"#; // y\n', 0),
        ('搬进 mod', 'const E: &str = r#"\na\n"#;\n', 'mod m {\nconst E: &str = r#"\na\n"#;\n}\n', 0),
        ('后面跟 .replace 的', '#[test]\nfn t() {\nlet x = r#"one"#.to_string();\ng(x);\n}\nconst Z: &str = r#"z"#;\n', '#[test]\nfn t() {\nlet x = r#"one"#.to_string();\ng(x);\n}\n#[test]\nfn n() {}\nconst Z: &str = r#"z"#;\n', 0),
        ('写配置的帮手', 'fn cfg() {\nlet c = r#"a = 1"#;\nw(c);\n}\n#[test]\nfn t() {\ncfg();\n}\n', 'fn cfg() {\nlet c = r#"a = 2"#;\nw(c);\n}\n#[test]\nfn t() {\ncfg();\n}\n', 0),
        ('生命期', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want<\'a>(x: &\'a str) -> &\'a str {\n"k"\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want<\'a>(x: &\'a str) -> &\'a str {\n"j"\n}\n', 1),
        ('变号', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n-1\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n1\n}\n', 1),
        ('参数里变号', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> V {\nv(-32601)\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> V {\nv(32601)\n}\n', 1),
        ('参数是闭包、没有返回值', '#[test]\nfn t() {\nassert_eq!(f(), 1);\n}\nasync fn w(mut c: impl FnMut() -> bool) {\nfor _ in 0..200 {}\n}\n#[test]\nfn u() {\nw(f);\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), 1);\n}\nasync fn w(mut c: impl FnMut() -> bool) {\nfor _ in 0..500 {}\n}\n#[test]\nfn u() {\nw(f);\n}\n', 0),
        ('where 里有箭头', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want<T>(x: T) -> i32 where T: Fn() -> PathBuf {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want<T>(x: T) -> i32 where T: Fn() -> PathBuf {\n43\n}\n', 1),
        ('<> 里有箭头', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want<F: Fn() -> PathBuf>(x: F) -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want<F: Fn() -> PathBuf>(x: F) -> i32 {\n43\n}\n', 1),
        ('给一个 impl 改名，别的 impl 有同名的', '#[test]\nfn t() {\ng(A.name(), B.name());\n}\nimpl E for A {\nfn name(&self) -> &str {\n"a"\n}\n}\nimpl E for B {\nfn name(&self) -> &str {\n"b"\n}\n}\n', '#[test]\nfn t() {\ng(A.name(), C.name());\n}\nimpl E for A {\nfn name(&self) -> &str {\n"a"\n}\n}\nimpl E for C {\nfn name(&self) -> &str {\n"b"\n}\n}\n', 0),
        ('函数体挪走，外壳还带一个字面值', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\ng(1, 2)\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\ninner(false)\n}\nfn inner(x: bool) -> i32 {\ng(1, 2)\n}\n', 0),
        ('common 里换名又改值', 'pub fn want() -> i32 {\n42\n}\n', 'pub fn got() -> i32 {\n43\n}\n', 1),
        ('common 里换名没改值', 'pub fn want() -> i32 {\n42\n}\n', 'pub fn got() -> i32 {\n42\n}\n', 0),
        ('顶上的 const 在叫', 'const W: i32 = want();\nconst fn want() -> i32 {\n42\n}\n#[test]\nfn t() {\nassert_eq!(f(), W);\n}\n', 'const W: i32 = want();\nconst fn want() -> i32 {\n43\n}\n#[test]\nfn t() {\nassert_eq!(f(), W);\n}\n', 1),
        ('块注释里有引号', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '/* it"s */\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', 0),
        ('减法照旧', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\na() - 1\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nb() - 1\n}\n', 1),
        ('字符串里有 ; //', 'const E: &str = r#"a; // b"#;\n', 'const E: &str = r#"a; // c"#;\n', 1),
        ('跨行的里头有 ; //', 'const E: &str = r#"let a = 1; // one\nlet b = 2;"#;\n', 'const E: &str = r#"let a = 1; // one\nlet b = 3;"#;\n', 1),
        ('值后面的注释改了', 'const E: &\'static str = "a"; // x\n', 'const E: &\'static str = "a"; // y\n', 0),
        ('返回 Result<(), E>', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Result<(), E> {\nw("a")\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Result<(), E> {\nw("b")\n}\n', 0),
        ('返回 io::Result<()>', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> io::Result<()> {\nw("a")\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> io::Result<()> {\nw("b")\n}\n', 0),
        ('叫的老帮手里碰巧有旧值', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn base() -> P {\nP { a: 2 }\n}\nfn want() -> P {\nP { b: 2, ..base() }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn base() -> P {\nP { a: 2 }\n}\nfn want() -> P {\nP { b: 9, ..base() }\n}\n', 1),
        ('两个同名的一起包进 mod', '#[test]\nfn t() {\ng(A.name(), B.name());\n}\nimpl A {\nfn name(&self) -> &str {\n"a"\n}\n}\nimpl B {\nfn name(&self) -> &str {\n"b"\n}\n}\n', '#[test]\nfn t() {\ng(A.name(), B.name());\n}\nmod fakes {\nimpl A {\nfn name(&self) -> &str {\n"a"\n}\n}\nimpl B {\nfn name(&self) -> &str {\n"b"\n}\n}\n}\n', 0),
        ('换名又改值，另一个老帮手里碰巧有旧值', '#[test]\nfn t() {\nsetup();\nlet w = want();\nassert_eq!(f(), w);\n}\nfn setup() -> i32 {\n1\n}\nfn want() -> i32 {\n1\n}\n', '#[test]\nfn t() {\nsetup();\nlet w = got();\nassert_eq!(f(), w);\n}\nfn setup() -> i32 {\ng(1, 5)\n}\nfn got() -> i32 {\n2\n}\n', 1),
        ('两个一样的帮手并成一个', '#[test]\nfn t() {\nlet w = want();\ng(w, same());\n}\nfn same() -> i32 {\n1\n}\nfn want() -> i32 {\n1\n}\n', '#[test]\nfn t() {\nlet w = same();\ng(w, same());\n}\nfn same() -> i32 {\n1\n}\n', 0),
        ('顶上的 const 叫的换名又改值', 'const W: i32 = want();\nconst fn want() -> i32 {\n42\n}\n#[test]\nfn t() {\nassert_eq!(f(), W);\n}\n', 'const W: i32 = got();\nconst fn got() -> i32 {\n43\n}\n#[test]\nfn t() {\nassert_eq!(f(), W);\n}\n', 1),
        ('common 里删一个、加一个不相干的', 'pub fn want() -> i32 {\n42\n}\n', 'pub fn other() -> String {\ns("x")\n}\n', 0),
        ('折到下一行的原始字符串', '#[test]\nfn t() {\nlet x =\n    r#"{"a":1}"#;\ng(x);\n}\n', '#[test]\nfn t() {\nlet x =\n    r#"{"a":2}"#;\ng(x);\n}\n', 1),
        ('折到下一行、值没动', '#[test]\nfn t() {\nlet x =\n    r#"{"a":1}"#;\ng(x);\n}\n', '#[test]\nfn t() {\nlet x = r#"{"a":1}"#;\ng(x);\n}\n', 0),
        ('旧帮手别人还在用，这条改叫另一个', '#[test]\nfn t() {\nlet w = want();\ng(w);\n}\n#[test]\nfn u() {\nlet w = want();\ng(w);\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nlet w = got();\ng(w);\n}\n#[test]\nfn u() {\nlet w = want();\ng(w);\n}\nfn want() -> i32 {\n42\n}\nfn got() -> i32 {\n43\n}\n', 1),
        ('旧帮手别人还在用，这条改叫值一样的', '#[test]\nfn t() {\nlet w = want();\ng(w);\n}\n#[test]\nfn u() {\nlet w = want();\ng(w);\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nlet w = got();\ng(w);\n}\n#[test]\nfn u() {\nlet w = want();\ng(w);\n}\nfn want() -> i32 {\n42\n}\nfn got() -> i32 {\n42\n}\n', 0),
        ('假工具的接口方法', '#[test]\nfn t() {\nrun_all(Fake);\n}\nstruct Fake;\nimpl Tool for Fake {\nfn run(&self) -> Reply {\ntext("r")\n}\n}\n', '#[test]\nfn t() {\nrun_all(Fake);\n}\nstruct Fake;\nimpl Tool for Fake {\nfn run(&self) -> Reply {\ntext("q")\n}\n}\n', 1),
        ('元组里有目录也有数', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> (TempDir, i32) {\n(d(), 42)\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> (TempDir, i32) {\n(d(), 43)\n}\n', 1),
        ('元组里只有目录和环境', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> (TempDir, Env) {\np("home")\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> (TempDir, Env) {\np("house")\n}\n', 0),
        ('改成从假工具里叫', '#[test]\nfn t() {\nlet i = info();\ng(i);\n}\nfn info() -> i32 {\n7\n}\n', '#[test]\nfn t() {\ng(ArgsTool);\n}\nstruct ArgsTool;\nimpl Tool for ArgsTool {\nfn inspect(&self) -> i32 {\ninfo()\n}\n}\nfn info() -> i32 {\n7\n}\n', 0),
        ('方法名碰巧和别的一样', '#[test]\nfn t() {\nlet k = Keys;\ng(k, m.get("a"));\n}\n#[test]\nfn u() {\ng(Keys);\n}\nimpl KeySource for Keys {\nfn get(&self) -> Option<String> {\ns("key")\n}\n}\n', '#[test]\nfn t() {\ng(mm["a"]);\n}\n#[test]\nfn u() {\ng(Keys);\n}\nimpl KeySource for Keys {\nfn get(&self) -> Option<String> {\ns("key")\n}\n}\n', 0),
        ('方法换了名字又改值', '#[test]\nfn t() {\nlet w = Fake.want();\ng(w);\n}\nstruct Fake;\nimpl Fake {\nfn want(&self) -> i32 {\n42\n}\n}\n', '#[test]\nfn t() {\nlet w = Fake.got();\ng(w);\n}\nstruct Fake;\nimpl Fake {\nfn got(&self) -> i32 {\n43\n}\n}\n', 1),
        ('方法换了名字值没动', '#[test]\nfn t() {\nlet w = Fake.want();\ng(w);\n}\nstruct Fake;\nimpl Fake {\nfn want(&self) -> i32 {\n42\n}\n}\n', '#[test]\nfn t() {\nlet w = Fake.got();\ng(w);\n}\nstruct Fake;\nimpl Fake {\nfn got(&self) -> i32 {\n42\n}\n}\n', 0),
        ('方法换成外面的函数又改值', '#[test]\nfn t() {\nlet w = Fake.want();\ng(w);\n}\nstruct Fake;\nimpl Fake {\nfn want(&self) -> i32 {\n42\n}\n}\n', '#[test]\nfn t() {\nlet w = got();\ng(w);\n}\nfn got() -> i32 {\n43\n}\n', 1),
        ('方法删了，值直接写进测试、改了', '#[test]\nfn t() {\nlet w = Fake.want();\ng(w);\n}\nstruct Fake;\nimpl Fake {\nfn want(&self) -> i32 {\n42\n}\n}\n', '#[test]\nfn t() {\nlet w = 43;\ng(w);\n}\n', 1),
        ('方法删了，值直接写进测试、没动', '#[test]\nfn t() {\nlet w = Fake.want();\ng(w);\n}\nstruct Fake;\nimpl Fake {\nfn want(&self) -> i32 {\n42\n}\n}\n', '#[test]\nfn t() {\nlet w = 42;\ng(w);\n}\n', 0),
        ('同一个假东西，改叫另一个方法', '#[test]\nfn t() {\nlet w = Fake.want();\ng(w);\n}\n#[test]\nfn u() {\nlet w = Fake.want();\ng(w);\n}\nstruct Fake;\nimpl Fake {\nfn want(&self) -> i32 {\n42\n}\nfn got(&self) -> i32 {\n43\n}\n}\n', '#[test]\nfn t() {\nlet w = Fake.got();\ng(w);\n}\n#[test]\nfn u() {\nlet w = Fake.want();\ng(w);\n}\nstruct Fake;\nimpl Fake {\nfn want(&self) -> i32 {\n42\n}\nfn got(&self) -> i32 {\n43\n}\n}\n', 1),
        ('改叫另一个，注释里提一句老的', '#[test]\nfn t() {\nlet w = want();\ng(w);\n}\n#[test]\nfn u() {\nlet w = want();\ng(w);\n}\nfn want() -> i32 {\n42\n}\nfn got() -> i32 {\n43\n}\n', '#[test]\nfn t() {\n// was want\nlet w = got();\ng(w);\n}\n#[test]\nfn u() {\nlet w = want();\ng(w);\n}\nfn want() -> i32 {\n42\n}\nfn got() -> i32 {\n43\n}\n', 1),
        ('改叫另一个，字符串里提一句老的', '#[test]\nfn t() {\nlet w = want();\ng(w);\n}\n#[test]\nfn u() {\nlet w = want();\ng(w);\n}\nfn want() -> i32 {\n42\n}\nfn got() -> i32 {\n43\n}\n', '#[test]\nfn t() {\nlog("want");\nlet w = got();\ng(w);\n}\n#[test]\nfn u() {\nlet w = want();\ng(w);\n}\nfn want() -> i32 {\n42\n}\nfn got() -> i32 {\n43\n}\n', 1),
        ('自己有测试的公用文件', '#[test]\nfn t() {\nassert_eq!(f(), 1);\n}\npub fn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), 1);\n}\npub fn want() -> i32 {\n43\n}\n', 1),
        ('续行换缩进', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> &str {\n"a \\\n    b"\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> &str {\n"a \\\n        b"\n}\n', 0),
        ('续行接成一行', '#[test]\nfn t() {\nlet w = "a \\\n    b";\ng(w);\n}\n', '#[test]\nfn t() {\nlet w = "a b";\ng(w);\n}\n', 0),
        ('续行里改了字', '#[test]\nfn t() {\nlet w = "a \\\n    b";\ng(w);\n}\n', '#[test]\nfn t() {\nlet w = "a \\\n    c";\ng(w);\n}\n', 1),
        ('Result 里的元组', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> std::io::Result<(TempDir, i32)> {\nOk((d(), 42))\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> std::io::Result<(TempDir, i32)> {\nOk((d(), 43))\n}\n', 1),
        ('Option 里的元组', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Option<(TempDir, i32)> {\nSome((d(), 42))\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Option<(TempDir, i32)> {\nSome((d(), 43))\n}\n', 1),
        ('两个 mod 里同名的测试，一个改叫别的', 'mod a {\n#[test]\nfn t() {\nlet w = want();\ng(w);\n}\n}\nmod b {\n#[test]\nfn t() {\nlet w = want();\ng(w);\n}\n}\nfn want() -> i32 {\n42\n}\nfn got() -> i32 {\n43\n}\n', 'mod a {\n#[test]\nfn t() {\nlet w = got();\ng(w);\n}\n}\nmod b {\n#[test]\nfn t() {\nlet w = want();\ng(w);\n}\n}\nfn want() -> i32 {\n42\n}\nfn got() -> i32 {\n43\n}\n', 1),
        ('换成另一个假工具，回的话不一样', '#[test]\nfn t() {\nrun_all(Fake);\n}\n#[test]\nfn u() {\nrun_all(Fake);\n}\nstruct Fake;\nimpl Tool for Fake {\nfn run(&self) -> Reply {\ntext("r")\n}\n}\nstruct Fak2;\nimpl Tool for Fak2 {\nfn run(&self) -> Reply {\ntext("q")\n}\n}\n', '#[test]\nfn t() {\nrun_all(Fak2);\n}\n#[test]\nfn u() {\nrun_all(Fake);\n}\nstruct Fake;\nimpl Tool for Fake {\nfn run(&self) -> Reply {\ntext("r")\n}\n}\nstruct Fak2;\nimpl Tool for Fak2 {\nfn run(&self) -> Reply {\ntext("q")\n}\n}\n', 1),
        ('替掉的测试连同它的假工具一起删', '#[test]\nfn t() {\nrun_all(Gone);\n}\n#[test]\nfn u() {\nrun_all(Fake);\n}\nstruct Fake;\nimpl Tool for Fake {\nfn run(&self) -> Reply {\ntext("r")\n}\n}\nstruct Gone;\nimpl Tool for Gone {\nfn run(&self) -> Reply {\ntext("q")\n}\n}\n', '#[test]\nfn u() {\nrun_all(Fake);\n}\nstruct Fake;\nimpl Tool for Fake {\nfn run(&self) -> Reply {\ntext("r")\n}\n}\n', 0, {'allow_funcs': ('t',)}),
        ('顶上的注释里提到名字，只有替掉的测试在叫', '// want 是期望值\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '// want 是期望值\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n43\n}\n', 0, {'allow_funcs': ('t',)}),
        ('顶上的字段里提到名字，只有替掉的测试在叫', 'struct S { want: i32 }\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', 'struct S { want: i32 }\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n43\n}\n', 0, {'allow_funcs': ('t',)}),
        ('顶上的接口里提到名字，只有替掉的测试在叫', 'trait Q { fn want(&self) -> i32; }\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', 'trait Q { fn want(&self) -> i32; }\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n43\n}\n', 0, {'allow_funcs': ('t',)}),
        ('顶上的 const 在叫', 'const A: i32 = want();\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', 'const A: i32 = want();\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n43\n}\n', 1, {'allow_funcs': ('t',)}),
        ('顶上的宏在叫', 'cases! { a: want() }\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', 'cases! { a: want() }\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n43\n}\n', 1, {'allow_funcs': ('t',)}),
        ('换成另一个假东西，方法同名、值不同', '#[test]\nfn t() {\nlet tool = A;\nassert_eq!(tool.want(), 1);\n}\nstruct A;\nimpl A {\nfn want(&self) -> i32 {\n1\n}\n}\nstruct B;\nimpl B {\nfn want(&self) -> i32 {\n2\n}\n}\n', '#[test]\nfn t() {\nlet tool = B;\nassert_eq!(tool.want(), 1);\n}\nstruct A;\nimpl A {\nfn want(&self) -> i32 {\n1\n}\n}\nstruct B;\nimpl B {\nfn want(&self) -> i32 {\n2\n}\n}\n', 1),
        ('原始字符串里反斜杠加换行', '#[test]\nfn t() {\nlet w = r#"run \\\n"q" 1"#;\ng(w);\n}\n', '#[test]\nfn t() {\nlet w = r#"run \\\n"q" 2"#;\ng(w);\n}\n', 1),
        ('局部变量和帮手同名，改叫另一个', '#[test]\nfn t() {\nlet want = want();\ng(want);\n}\n#[test]\nfn u() {\ng(want());\n}\nfn want() -> i32 {\n42\n}\nfn got() -> i32 {\n43\n}\n', '#[test]\nfn t() {\nlet want = got();\ng(want);\n}\n#[test]\nfn u() {\ng(want());\n}\nfn want() -> i32 {\n42\n}\nfn got() -> i32 {\n43\n}\n', 1),
        ('局部变量和帮手同名，直接写值', '#[test]\nfn t() {\nlet want = want();\ng(want);\n}\n#[test]\nfn u() {\ng(want());\n}\nfn want() -> i32 {\n42\n}\nfn got() -> i32 {\n43\n}\n', '#[test]\nfn t() {\nlet want = 43;\ng(want);\n}\n#[test]\nfn u() {\ng(want());\n}\nfn want() -> i32 {\n42\n}\nfn got() -> i32 {\n43\n}\n', 1),
        ('局部变量和帮手同名，没动', '#[test]\nfn t() {\nlet want = want();\ng(want);\n}\n#[test]\nfn u() {\ng(want());\n}\nfn want() -> i32 {\n42\n}\nfn got() -> i32 {\n43\n}\n', '#[test]\nfn t() {\nlet want = want();\ng(want);\n}\n#[test]\nfn u() {\ng(want());\n}\nfn want() -> i32 {\n42\n}\nfn got() -> i32 {\n43\n}\n// x\n', 0),
        ('后面加一', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42 + 1\n}\n', 1),
        ('vec 多一个', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nvec![1, 2]\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nvec![1, 2, 3]\n}\n', 1),
        ('老的留着不用，另写一个', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet _old = 42;\n43\n}\n', 1),
        ('老的挪进没用的帮手', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet _ = inner();\n43\n}\nfn inner() -> i32 {\n42\n}\n', 1),
        ('字段里的 vec 多一个', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: vec![1, 2] }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: vec![1, 2, 3] }\n}\n', 1),
        ('整个新加的字段里有 vec', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1 }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1, c: vec![2, 3] }\n}\n', 0),
        ('JSON 多一个键', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Value {\njson!({"a": 1})\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Value {\njson!({"a": 1, "b": 2})\n}\n', 1),
        ('枚举换一个', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Status {\nStatus::Done\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Status {\nStatus::Failed\n}\n', 1),
        ('前面加叹号', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> bool {\ntrue\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> bool {\n!true\n}\n', 1),
        ('范围变成含尾', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<u32> {\n(0..5).collect()\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<u32> {\n(0..=5).collect()\n}\n', 1),
        ('减一变加一', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet a = f();\na - 1\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet a = f();\na + 1\n}\n', 1),
        ('match 新加一个分支', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k() {\nK::A => 1,\nK::B => 2,\n}\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k() {\nK::A => 1,\nK::C => 3,\nK::B => 2,\n}\n}\n', 1),
        ('match 老分支改值', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k() {\nK::A => 1,\nK::B => 2,\n}\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k() {\nK::A => 1,\nK::B => 3,\n}\n}\n', 1),
        ('how.change 点名的帮手，不再叫另一个', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> S {\ncode()\n}\nfn code() -> S {\nS::Code { p: "test" }\n}\n#[test]\nfn u() {\ng(code());\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> S {\nbuild(S::Code { p: "test" })\n}\nfn code() -> S {\nS::Code { p: "test" }\n}\n#[test]\nfn u() {\ng(code());\n}\n', 0, {'scaffold': {'want'}}),
        ('新加一句，记下最后一个', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet mut n = 0;\nfor x in f() {\nn += 1;\n}\nn\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet mut n = 0;\nlet mut last = Value::Null;\nfor x in f() {\nn += 1;\nlast = x["type"].clone();\n}\nassert_eq!(last, "Settled");\nn\n}\n', 1),
        ('新加一个分支，老的在 else 里', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> S {\nlet a = Fake::Error("no");\nmk(a)\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> S {\nlet a = if ask && name == "read" {\nFake::Info(1)\n} else {\nFake::Error("no")\n};\nmk(a)\n}\n', 1),
        ('老变量再加一', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet a = 42;\na\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet a = 42;\nlet a = a + 1;\na\n}\n', 1),
        ('老变量再塞一个', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nlet mut v = vec![1];\nv\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nlet mut v = vec![1];\nv.push(2);\nv\n}\n', 1),
        ('返回的那句加一', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet a = 42;\na\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet a = 42;\na + 1\n}\n', 1),
        ('前面直接 return', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nreturn 43;\n42\n}\n', 1),
        ('光一对大括号里换掉', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet _old = 42;\n{ 43 }\n}\n', 1),
        ('老分支多认一个名字', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k() {\n"a" => 1,\n_ => 2,\n}\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k() {\n"a" | "b" => 1,\n_ => 2,\n}\n}\n', 1),
        ('老分支换了值，老值挪给新分支', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k() {\nK::A => 1,\nK::B => 2,\n}\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k() {\nK::A => 1,\nK::B => 3,\nK::Z => 2,\n}\n}\n', 1),
        ('带条件的分支改值', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k() {\nK::A if z == 1 => 2,\n_ => 3,\n}\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k() {\nK::A if z == 1 => 4,\n_ => 3,\n}\n}\n', 1),
        ('两个点后面叫的帮手', '#[test]\nfn t() {\ng(P { a: 1, ..want() });\n}\nfn want() -> P {\nP { a: 0 }\n}\n', '#[test]\nfn t() {\ng(P { a: 1, ..want() });\n}\nfn want() -> P {\nP { a: 9 }\n}\n', 1),
        ('换成新变量返回', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet new = 43;\nlet _old = 42;\nnew\n}\n', 1),
        ('先存变量再返回，值没动', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet x = 42;\nx\n}\n', 1),
        ('新分支里 return', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nif true {\nreturn 43;\n}\n42\n}\n', 1),
        ('老字段 None 变 Some', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1, b: None }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1, b: Some(2) }\n}\n', 1),
        ('老字段空 vec 变有', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1, b: vec![] }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1, b: vec![2] }\n}\n', 1),
        ('清单里多一个结构体', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<P> {\nvec![P { a: 1 }, P { a: 2 }]\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<P> {\nvec![P { a: 1 }, P { a: 2 }, P { a: 3 }]\n}\n', 1),
        ('整个是 None', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Option<i32> {\nNone\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Option<i32> {\nSome(3)\n}\n', 1),
        ('整个是空', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nVec::new()\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nvec![1]\n}\n', 1),
        ('没写死值的帮手换叫别的', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> S {\nother()\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> S {\nother2()\n}\nfn other2() -> S {\nS { a: 1 }\n}\n', 0),
        ('没写死值的帮手改名', '#[test]\nfn t() {\nlet w = want();\ng(w);\n}\nfn want() -> S {\nmk(x)\n}\n', '#[test]\nfn t() {\nlet w = got();\ng(w);\n}\nfn got() -> S {\nmk(x)\n}\n', 0),
        ('新字段的值从上面一行来', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1 }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nlet mut s = reg();\nlet c = mk(2);\nP { a: 1, c }\n}\n', 1),
        ('新字段另起名字', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1 }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nlet x = 2;\nP { a: 1, c: x }\n}\n', 1),
        ('老字段换成新变量', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1 }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nlet x = 2;\nlet _old = 1;\nP { a: x }\n}\n', 1),
        ('老字段换成同名变量', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1 }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nlet a = 2;\nlet _old = 1;\nP { a }\n}\n', 1),
        ('清单里塞进新变量', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nvec![1, 2]\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nlet x = 3;\nvec![1, 2, x]\n}\n', 1),
        ('Ok 换成 Err', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Result<i32, i32> {\nOk(1)\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Result<i32, i32> {\nErr(1)\n}\n', 1),
        ('没写全路径的枚举', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> S {\nDone\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> S {\nFailed\n}\n', 1),
        ('null 换成空清单', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Value {\njson!({"a": null})\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Value {\njson!({"a": []})\n}\n', 1),
        ('两个字段对调名字', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> U {\nU { input: 1, output: 2 }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> U {\nU { output: 1, input: 2 }\n}\n', 1),
        ('返回的那句套上 if', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nif true {\n43\n} else {\n42\n}\n}\n', 1),
        ('顶上数组类型的 const 在叫', 'const A: [i32; 1] = [want()];\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', 'const A: [i32; 1] = [want()];\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n43\n}\n', 1, {'allow_funcs': ('t',)}),
        ('顶上的 const 隔一层叫', 'const A: i32 = mid();\nfn mid() -> i32 {\nwant()\n}\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', 'const A: i32 = mid();\nfn mid() -> i32 {\nwant()\n}\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n43\n}\n', 1, {'allow_funcs': ('t',)}),
        ('只回 None 的帮手，测试不再用它', '#[test]\nfn t() {\ng(&want);\n}\n#[test]\nfn u() {\ng(&want);\n}\nfn want() -> Option<i32> {\nNone\n}\n', '#[test]\nfn t() {\ng(1);\n}\n#[test]\nfn u() {\ng(&want);\n}\nfn want() -> Option<i32> {\nNone\n}\n', 0),
        ('common 里删掉的', 'pub fn want() -> i32 {\n42\n}\npub fn keep() -> i32 {\n1\n}\n', 'pub fn keep() -> i32 {\n1\n}\n', 0),
        ('换了名字改了值，别的测试的帮手里有旧值', '#[test]\nfn t() {\nlet w = want();\nassert_eq!(f(), w);\n}\n#[test]\nfn u() {\nother();\n}\nfn other() -> i32 {\n1\n}\nfn want() -> i32 {\n1\n}\n', '#[test]\nfn t() {\nlet w = got();\nassert_eq!(f(), w);\n}\n#[test]\nfn u() {\nother();\n}\nfn other() -> i32 {\n1\n}\nfn got() -> i32 {\n2\n}\n', 1),
        ('两个 mod 里的同名帮手，值对调', 'mod a {\nfn v() -> i32 {\n1\n}\n#[test]\nfn t() {\nf(v());\n}\n}\nmod b {\nfn v() -> i32 {\n2\n}\n#[test]\nfn u() {\nf(v());\n}\n}\n', 'mod a {\nfn v() -> i32 {\n2\n}\n#[test]\nfn t() {\nf(v());\n}\n}\nmod b {\nfn v() -> i32 {\n1\n}\n#[test]\nfn u() {\nf(v());\n}\n}\n', 1),
        ('字符', "#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> char {\n'a'\n}\n", "#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> char {\n'b'\n}\n", 1),
        ('引号字符后面还有值', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> (char, i32) {\n(\'"\', 1)\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> (char, i32) {\n(\'"\', 2)\n}\n', 1),
        ('新变量里塞东西', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nvec![42]\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nlet mut v = vec![42];\nv.push(43);\nv\n}\n', 1),
        ('新变量加一', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet mut x = 42;\nx += 1;\nx\n}\n', 1),
        ('新变量改字段', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1 }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nlet mut p = P { a: 1 };\np.a = got();\np\n}\n', 1),
        ('for 里改老变量', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nlet mut v = vec![1];\nv\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nlet mut v = vec![1];\nfor x in &mut v {\n*x = got();\n}\nv\n}\n', 1),
        ('if 里改老变量', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nlet mut p = P { a: 1 };\np\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nlet mut p = P { a: 1 };\nif on() {\np.a = got();\n}\np\n}\n', 1),
        ('交给别的函数改', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nlet mut v = vec![1];\nv\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nlet mut v = vec![1];\nadd(&mut v);\nv\n}\n', 1),
        ('转两道手', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet _old = 42;\nlet a = 43;\nlet b = a;\nb\n}\n', 1),
        ('拆开的 let', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet _old = 42;\nlet (new,) = (43,);\nnew\n}\n', 1),
        ('老的留着，改叫新帮手', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet _old = 42;\ngot()\n}\nfn got() -> i32 {\n43\n}\n', 1),
        ('return 新帮手', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nreturn got();\n42\n}\nfn got() -> i32 {\n43\n}\n', 1),
        ('小于改大于', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> bool {\na() < 5\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> bool {\na() > 5\n}\n', 1),
        ('并且改或者', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> bool {\na(1) && b()\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> bool {\na(1) || b()\n}\n', 1),
        ('取反', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> bool {\nok(1)\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> bool {\n!ok(1)\n}\n', 1),
        ('元组下标', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\npair(1).0\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\npair(1).1\n}\n', 1),
        ('秒改毫秒', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Duration {\nDuration::from_secs(5)\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Duration {\nDuration::from_millis(5)\n}\n', 1),
        ('左移改右移', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n1 << 3\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n1 >> 3\n}\n', 1),
        ('最前面加一个什么都认的分支', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k {\nK::A => 1,\nK::B => 2,\n}\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k {\n_ if true => 3,\nK::A => 1,\nK::B => 2,\n}\n}\n', 1),
        ('分支加在老的前面', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k {\nK::A => 1,\n_ => 2,\n}\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k {\nK::B => 3,\nK::A => 1,\n_ => 2,\n}\n}\n', 1),
        ('分支加在通配前面', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k {\nK::A => 1,\n_ => 2,\n}\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k {\nK::A => 1,\nK::B => 3,\n_ => 2,\n}\n}\n', 1),
        ('分支加在最后', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k {\nK::A => 1,\nK::B => 2,\n}\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k {\nK::A => 1,\nK::B => 2,\nK::C => 3,\n}\n}\n', 0),
        ('最后加两个带括号的分支', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k {\nK::A => 1,\nK::B => {\n2\n}\n}\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch k {\nK::A => 1,\nK::B => {\n2\n}\nK::C => {\nlog(9);\n3\n}\nK::D => 4,\n}\n}\n', 0),
        ('盖掉默认值', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1, ..base() }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1, b: 5, ..base() }\n}\n', 1),
        ('同一层写两遍', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1 }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1, a: 2 }\n}\n', 1),
        ('里层加新字段', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1, q: Q { b: 2 } }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1, q: Q { b: 2, c: vec![] }, d: None }\n}\n', 0),
        ('写成多行', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP { a: 1, b: 2 }\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\nP {\na: 1,\nb: 2,\n}\n}\n', 0),
        ('负数前的逗号', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nvec![1, -2]\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Vec<i32> {\nvec![1 - 2]\n}\n', 1),
        ('点了名，let 里的数字不许动', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Value {\nlet a = 1;\njson!({"a": a})\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Value {\nlet a = 2;\njson!({"a": a})\n}\n', 1, {'scaffold': {'want'}}),
        ('点了名，别的随便改', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Value {\nlet a = 1;\njson!({"a": a})\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> Value {\nlet a = 1;\njson!({"a": a, "b": 2})\n}\n', 0, {'scaffold': {'want'}}),
        ('模式里多认一个字段', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch p {\nP { a: 1 } => 1,\nQ => 2,\n}\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch p {\nP { a: 1, b: 2 } => 1,\nQ => 2,\n}\n}\n', 1),
        ('拆开时盖掉老变量', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet y = 1;\nlet P { a: x } = p();\ny\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nlet y = 1;\nlet P { a: x, b: y } = p();\ny\n}\n', 1),
        ('match 括号里的闭包', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch f(|x| { g(x) }) {\nK::A => 1,\nK::B => 2,\n}\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch f(|x| { g(x) }) {\nK::A => 1,\nK::B => 2,\nK::C => 3,\n}\n}\n', 0),
        ('闭包里多一句', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch f(|x| { if x { a() } }) {\nK::A => 1,\n}\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nmatch f(|x| { if x { a() } b() }) {\nK::A => 1,\n}\n}\n', 1),
        ('没写死值的加参数', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> R {\nopen(cfg())\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> R {\nopen(cfg(), home())\n}\n', 0),
        ('只写了类型名的加参数', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> R {\nRuntime::new(cfg())\n}\n', '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> R {\nRuntime::new(cfg(), home())\n}\n', 0),
    ]
    @classmethod
    def setUpClass(cls):
        cls.g = staticmethod(runpy.run_path(str(TOOLS / "check_paths.py"))["growth_issues"])

    def test_issue_examples(self):
        for row in self.EXAMPLES:
            name, old, new, red = row[:4]
            kw = dict(row[4]) if len(row) > 4 else {}
            if "scaffold" in kw: kw["scaffold"] = set(kw["scaffold"])
            if "allow_funcs" in kw: kw["allow_funcs"] = set(kw["allow_funcs"])
            issues = self.g(old, new, path="crates/x/tests/a.rs", **kw)
            self.assertEqual(bool(issues), bool(red), (name, issues))
            if red:
                self.assertTrue(any("helper value changed or removed in " in i or "let literal changed or removed" in i or "点了名也不行：" in i for i in issues), (name, issues))
            self.assertTrue(not any("Traceback" in i for i in issues))

    def test_named_scaffold_with_assert_or_panic_message(self):
        old = '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n42\n}\n'
        new = '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nassert!(true);\n43\n}\n'
        issues = self.g(old, new, path="crates/x/tests/a.rs", scaffold={"want"})
        self.assertTrue(any("点了名也不行：这个帮手里有断言或 `panic!`，改它走 owner 准许" in i for i in issues), issues)
        new2 = '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\nif x { panic!("x"); }\n43\n}\n'
        issues2 = self.g(old, new2, path="crates/x/tests/a.rs", scaffold={"want"})
        self.assertTrue(any("点了名也不行：这个帮手里有断言或 `panic!`，改它走 owner 准许" in i for i in issues2), issues2)

    def test_type_annotation_and_comment_assert_not_false_positive(self):
        old = 'fn want() -> Vec<i32> {\nlet x = vec![1];\nx\n}\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\n'
        new = 'fn want() -> Vec<i32> {\nlet x: Vec<i32> = vec![1];\nx\n}\n#[test]\nfn t() {\nassert_eq!(f(), want());\n}\n'
        self.assertTrue(bool(self.g(old, new, path='crates/x/tests/a.rs')))
        old2 = '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n// assert nothing\n42\n}\n'
        new2 = '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\n// assert nothing\n43\n}\n'
        self.assertEqual(self.g(old2, new2, path='crates/x/tests/a.rs', scaffold={'want'}), [])
        for old3, new3 in (
            ('fn want() -> i32 {\nlet v = g(1);\n1\n}', 'fn want() -> i32 {\nlet v: agent_runtime::ToolSpec = g(1);\n1\n}'),
            ('fn want() -> i32 {\nlet v = g(1);\n1\n}', 'fn want() -> i32 {\nlet v: std::sync::Arc<Foo> = g(1);\n1\n}'),
            ('fn want() -> Vec<String> {\nlet v = g().collect();\nv\n}', 'fn want() -> Vec<String> {\nlet v = g().collect::<Vec<String>>();\nv\n}'),
            ('fn want() -> i32 {\nlet v = [g(1)];\n1\n}', 'fn want() -> i32 {\nlet v: [Foo; 1] = [g(1)];\n1\n}'),
        ):
            self.assertTrue(bool(self.g(old3, new3, path='crates/x/tests/a.rs')), (old3, new3))
        old5 = '#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> i32 {\ndebug_assert!(true);\n42\n}\n'
        new5 = old5.replace('42', '43')
        issues5 = self.g(old5, new5, path='crates/x/tests/a.rs', scaffold={'want'})
        self.assertTrue(any('点了名也不行：这个帮手里有断言' in i for i in issues5), issues5)

    def test_existing_test_files_unchanged_report_zero(self):
        root = TOOLS.parent
        files = sorted(set(root.glob("crates/*/tests/**/*.rs")) | set(root.glob("tests/*/tests/**/*.rs")))
        self.assertTrue(files)
        for f in files:
            rel = f.relative_to(root).as_posix()
            text = f.read_text(encoding="utf-8", errors="replace")
            self.assertEqual(self.g(text, text, path=rel), [], rel)

    def test_scaffold_for_parses_how_change(self):
        cp = runpy.run_path(str(TOOLS / "check_paths.py"))
        card = {"how": {"change": [
            {"file": "crates/a/tests/a.rs", "at": "want", "to": "x"},
            {"file": "crates/a/tests/*", "at": "globbed", "to": "x"},
            {"file": "crates/a/tests/a.rs", "at": "+new", "to": "x"},
            {"file": "crates/a/tests/a.rs", "at": "loaded_inner、write_config", "to": "x"},
            {"file": "crates/a/tests/a.rs", "at": "write_config(dir: &Path)", "to": "x"},
        ]}}
        self.assertEqual(cp["scaffold_for"](card, "crates/a/tests/a.rs"),
                         {"want", "globbed", "loaded_inner", "write_config"})
        self.assertEqual(cp["scaffold_for"](card, "crates/a/tests/b.rs"), {"globbed"})

    def test_shorthand_fields_and_named_assertion_spellings(self):
        def wrap(body):
            return ("#[test]\nfn t() {\nassert_eq!(f(), want());\n}\nfn want() -> P {\n"
                    + body + "\n}\n")
        cases = [
            ("P { a: 1 }", "P { a: 1, c: g() }", False),
            ("P { a: 1 }", "P { a: 1, c }", False),
            ("P { a: 1, b: 2 }", "P { a: 1, c, b: 2 }", False),
            ("P { a: 1 }", "P { a }", True),
            ("P { a: 1 }", "P { a: 2, c }", True),
        ]
        for old, new, red in cases:
            issues = self.g(wrap(old), wrap(new), path="crates/x/tests/a.rs")
            self.assertEqual(bool(issues), red, (old, new, issues))
        old = wrap("let assertion = g();\nP { a: assertion }")
        new = wrap("let assertion = h();\nP { a: assertion }")
        self.assertEqual(self.g(old, new, path="crates/x/tests/a.rs", scaffold={"want"}), [])
        old = wrap("assert_sorted(g(1));\nP { a: 1 }")
        new = wrap("assert_sorted(g(2));\nP { a: 1 }")
        issues = self.g(old, new, path="crates/x/tests/a.rs", scaffold={"want"})
        self.assertTrue(any("assertion changed or removed" in i for i in issues), issues)

    def test_control_flow_blocks_are_not_shorthand_fields(self):
        def wrap(body):
            return ("#[test]\nfn t() {\nassert_eq!(f(), want());\n}\n"
                    "fn want() -> i32 {\n" + body + "\n}\n")
        for old, new in (
                ("loop {\nif stop() {}\n}\n42", "loop {\nif stop() { break }\n}\n42"),
                ("loop {\nif flag {}\n}\n42", "loop {\nif flag { break }\n}\n42"),
                ("loop {\nif let Some(x) = foo {}\n}\n42",
                 "loop {\nif let Some(x) = foo { break }\n}\n42")):
            issues = self.g(wrap(old), wrap(new), path="crates/x/tests/a.rs")
            self.assertTrue(issues, (old, new, issues))

class HowCheckedTests(unittest.TestCase):
    FAKE = "crates/zz/src/a.rs"
    LATER = "crates/zz/src/later.rs"

    def _run(self, root, *args):
        return subprocess.run([sys.executable, "-I", str(root / "docs/proposals/p15/check_how.py"), *args],
                              cwd=root, capture_output=True, text=True)

    def _add_fake(self, root, cid="P15-B99", kind="tests", at="alpha", file=None, use_old=None):
        file = file or self.FAKE
        f = root / "docs/tasks/p15-1-dev.json"
        data = json.loads(f.read_text(encoding="utf-8"))
        base = data["tasks"][0]
        t = json.loads(json.dumps(base))
        t.update({"id": cid, "kind": kind, "title": "fake", "owns": [], "creates": [],
                  "edits": [file], "tests": ["crates/zz/tests/a.rs"], "after": [],
                  "cases": [base["cases"][0]]})
        case = t["cases"][0]["name"]
        use = [{"old": use_old, "name": "old_fn", "for": "假用"}] if use_old else []
        t["contract"] = {"accept": "a", "reject": "b", "groups": [[1]], "bad_samples": []}
        t["how"] = {"say": "假卡做一件真事情", "use": use,
                    "change": [{"file": file, "at": at, "to": "改名"}], "write": [],
                    "steps": [{"do": "改 `crates/zz/src/a.rs` 里的 `alpha` 做真事", "green": [case]}],
                    "red": case + " 先红", "job": []}
        data["tasks"].append(t)
        f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        p = root / file
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists():
            p.write_text("fn alpha() {}\n", encoding="utf-8")
        return t

    def _edit_fake(self, root, cid="P15-B99", fn=None):
        f = root / "docs/tasks/p15-1-dev.json"
        data = json.loads(f.read_text(encoding="utf-8"))
        t = next(x for x in data["tasks"] if x["id"] == cid)
        fn(t)
        f.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    def _lines(self, out, cid="P15-B99"):
        return [l for l in out.splitlines() if l.startswith("P15-B99：") or l.startswith("说明：P15-B99：")]

    def test_unregistered_register_and_wrong(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(tmp)
            self._add_fake(root)
            r = self._run(root)
            self.assertTrue(any(l.startswith("P15-B99：") and "没登记" in l for l in self._lines(r.stdout + r.stderr)),
                            r.stdout + r.stderr)
            w = self._run(root, "names", "--write")
            self.assertEqual(w.returncode, 0, w.stdout + w.stderr)
            r = self._run(root)
            self.assertFalse(self._lines(r.stdout + r.stderr), r.stdout + r.stderr)
            self._edit_fake(root, fn=lambda t: t["how"]["change"][0].update(at="zzz_typo"))
            r = self._run(root)
            lines = self._lines(r.stdout + r.stderr)
            self.assertTrue(any(l.startswith("P15-B99：") and "搜不到 zzz_typo" in l and not l.startswith("说明：")
                                for l in lines), lines)
            w = self._run(root, "names", "--write")
            self.assertEqual(w.returncode, 1, w.stdout + w.stderr)
            self.assertIn("zzz_typo", w.stdout + w.stderr)

    def test_gone_and_later_file_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(tmp)
            self._add_fake(root)
            w = self._run(root, "names", "--write")
            self.assertEqual(w.returncode, 0, w.stdout + w.stderr)
            a = root / self.FAKE
            a.write_text("fn beta() {}\n", encoding="utf-8")
            r = self._run(root)
            lines = self._lines(r.stdout + r.stderr)
            self.assertTrue(any(l.startswith("P15-B99：") for l in lines), lines)
            self.assertFalse(any(l.startswith("说明：P15-B99：") for l in lines), lines)
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(tmp)
            self._add_fake(root, file=self.LATER, at="later_fn")
            p = root / self.LATER
            p.write_text("fn later_fn() {}\n", encoding="utf-8")
            w = self._run(root, "names", "--write")
            self.assertEqual(w.returncode, 0, w.stdout + w.stderr)
            p.unlink()
            w = self._run(root, "names", "--write")
            self.assertEqual(w.returncode, 0, w.stdout + w.stderr)
            p.write_text("fn other() {}\n", encoding="utf-8")
            r = self._run(root)
            lines = self._lines(r.stdout + r.stderr)
            self.assertTrue(any(l.startswith("P15-B99：") for l in lines), lines)

    def test_fix_card_and_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(tmp)
            self._add_fake(root, cid="P15-B98", kind="fix")
            r = self._run(root)
            self.assertTrue(any(l.startswith("P15-B98：") for l in r.stdout.splitlines()), r.stdout + r.stderr)
            w = self._run(root, "names", "--write")
            self.assertEqual(w.returncode, 0, w.stdout + w.stderr)
            r = self._run(root)
            self.assertFalse(any(l.startswith("P15-B98：") for l in r.stdout.splitlines()), r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(tmp)
            self._add_fake(root, use_old="crates/no/such.rs")
            r = self._run(root)
            self.assertIn("main 上没有 crates/no/such.rs", r.stdout + r.stderr)

    def test_registered_main_row_downgrades_to_note(self):
        import subprocess as sp
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(tmp)
            self._add_fake(root)
            mod = root / "docs/proposals/p15/10-modules.md"
            mod.write_text(mod.read_text(encoding="utf-8") + "\n- **卡**：批 1：B99\n", encoding="utf-8")
            book = root / "docs/tasks/_p15-challenges.json"
            bd = json.loads(book.read_text(encoding="utf-8"))
            bd["challenges"]["P15-B99"] = {}
            book.write_text(json.dumps(bd, ensure_ascii=False), encoding="utf-8")
            w = self._run(root, "names", "--write")
            self.assertEqual(w.returncode, 0, w.stdout + w.stderr)
            env = {**os.environ, "GIT_AUTHOR_NAME": "a", "GIT_AUTHOR_EMAIL": "a@a", "GIT_COMMITTER_NAME": "a", "GIT_COMMITTER_EMAIL": "a@a"}
            sp.run(["git", "init", "-q", "-b", "main"], cwd=root, env=env, check=True)
            sp.run(["git", "add", "-A"], cwd=root, env=env, check=True)
            sp.run(["git", "commit", "-qm", "base"], cwd=root, env=env, check=True)
            sp.run(["git", "update-ref", "refs/remotes/origin/main", "HEAD"], cwd=root, env=env, check=True)
            (root / self.FAKE).write_text("fn beta() {}\n", encoding="utf-8")
            r = self._run(root)
            out = r.stdout + r.stderr
            self.assertIn("说明：P15-B99：", out)
            self.assertNotIn("P15-B99：crates/zz/src/a.rs 里搜不到", out)
            sp.run(["git", "update-ref", "-d", "refs/remotes/origin/main"], cwd=root, env=env, check=True)
            sha = sp.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True, check=True).stdout.strip()
            ev = root / "event.json"; ev.write_text(json.dumps({"pull_request": {"base": {"sha": sha}}}), encoding="utf-8")
            r2 = subprocess.run([sys.executable, "-I", str(root / "docs/proposals/p15/check_how.py")], cwd=root,
                                capture_output=True, text=True, env={**os.environ, "GITHUB_EVENT_PATH": str(ev)})
            out2 = r2.stdout + r2.stderr
            self.assertIn("说明：P15-B99：", out2)
            self.assertNotIn("P15-B99：crates/zz/src/a.rs 里搜不到", out2)

    def test_corrupt_registry_and_real_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = copy_repo(tmp)
            k = root / "docs/proposals/p15/how-checked.json"
            k.write_text("<<<<<<< HEAD\n{", encoding="utf-8")
            w = self._run(root, "names", "--write")
            self.assertNotEqual(w.returncode, 0, w.stdout + w.stderr)
            self.assertTrue(k.read_text(encoding="utf-8").startswith("<<<"))
        r = run_plan(TOOLS.parent, "check")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

class P15D27ChallengeChecks(unittest.TestCase):
    def _real_pick_errors(self, toml, lock, adr):
        errors = []
        deps = toml.split("[dependencies]", 1)[1] if "[dependencies]" in toml else toml
        dep_lines = {}
        for line in deps.splitlines():
            m = re.match(r"\s*([A-Za-z0-9_-]+)\s*=\s*(.*)", line)
            if m:
                dep_lines[m.group(1)] = bool(re.search(r"optional\s*=\s*true", m.group(2)))
        nonoptional = {n for n, opt in dep_lines.items() if not opt}
        if re.search(r"(?m)^\s*crossterm\s*=\s*\{[^}]*optional\s*=\s*true", deps) or "crossterm" not in nonoptional:
            errors.append("crossterm must be non-optional")
        if re.search(r"(?m)^\s*reedline\s*=", deps) and not re.search(r"(?m)^\s*reedline\s*=\s*\{[^}]*optional\s*=\s*true", deps):
            errors.append("reedline must be optional")
        t15 = next((l for l in adr.splitlines() if l.startswith("| T15 |")), "")
        picks = re.findall(r"pick:\s*([A-Za-z0-9_-]+)\s+([0-9.]+)", t15)
        if len(picks) != 1:
            errors.append("ADR T15 must have exactly one pick")
        else:
            name, ver = picks[0]
            if name not in nonoptional:
                errors.append("pick must be a non-optional dependency")
            mline = re.search(r'name = "trial-line"[\s\S]*?dependencies = \[([\s\S]*?)\]', lock)
            linked = re.findall(re.escape(name) + r' ([0-9][^"\s]*)', mline.group(1)) if mline else []
            vers = linked or re.findall(r'name = "' + re.escape(name) + r'"\nversion = "([^"]+)"', lock)
            key = lambda v: tuple(int(x) for x in v.split('.'))
            if not vers or key(ver) not in [key(v) for v in vers]:
                errors.append("pick version must match Cargo.lock")
        fails = re.findall(r"`?([A-Za-z0-9_-]+) [0-9.]+`? 在 windows-2025 的 `?challenge_mixed_unicode`? 不过", t15)
        if not fails:
            errors.append("ADR T15 must record failed library on windows-2025 challenge_mixed_unicode")
        elif picks and picks[0][0] == fails[0]:
            errors.append("pick must not be the failed library")
        for name in ("crossterm", "unicode-segmentation", "unicode-width"):
            if name in dep_lines:
                vers = re.findall(r'name = "' + re.escape(name) + r'"\nversion = "([^"]+)"', lock)
                if not vers:
                    errors.append(f"Cargo.lock must contain {name}")
                else:
                    mv = max(vers, key=lambda v: tuple(int(x) for x in v.split('.')))
                    if f"{name} {mv}" not in t15:
                        errors.append(f"ADR T15 must write {name} {mv}")
        return errors

    def _both_failed_errors(self, results, line):
        errors = []
        for lib, fails in results.items():
            if not fails:
                continue
            system, case = fails[0]
            if system not in line or case not in line:
                errors.append(f"must record first failure for {lib}")
        return errors

    def test_real_line_dependency_matches_pick(self):
        root = pathlib.Path(__file__).resolve().parents[2]
        toml = (root / "tools/trial/line/Cargo.toml").read_text(encoding="utf-8")
        lock = (root / "tools/trial/line/Cargo.lock").read_text(encoding="utf-8")
        adr = (root / "docs/proposals/p15/adr/0032-p15-dependencies.md").read_text(encoding="utf-8")
        self.assertEqual([], self._real_pick_errors(toml, lock, adr))
        self.assertTrue(self._real_pick_errors(toml.replace("optional = true", "optional = false"), lock, adr))
        self.assertTrue(self._real_pick_errors(toml.replace('crossterm = "0.29"', 'crossterm = { version = "0.29", optional = true }'), lock, adr))
        self.assertTrue(self._real_pick_errors(toml, lock, adr.replace("1.14.0", "1.12.0")))
        self.assertTrue(self._real_pick_errors(toml, lock, adr.replace("challenge_mixed_unicode", "x")))
        self.assertTrue(self._real_pick_errors(toml, lock, adr.replace("pick: crossterm", "pick: reedline")))
        res = {"libA": [("macos-15", "case_one")], "libB": [("ubuntu-24.04", "case_two")]}
        line = "| T15 | libA macos-15 case_one 不过；libB ubuntu-24.04 case_two 不过 |"
        self.assertEqual([], self._both_failed_errors(res, line))
        self.assertTrue(self._both_failed_errors(res, line.replace("case_two", "missing")))
        main = (root / "tools/trial/line/src/main.rs").read_text(encoding="utf-8")
        self.assertIn("EnableBracketedPaste", main)


class P15D27LeftChecks(unittest.TestCase):
    def _both_failed_errors(self, results, line):
        errors = []
        for lib, fails in results.items():
            if not fails:
                continue
            system, case = fails[0]
            pat = r"(?<![A-Za-z0-9_-])`?" + re.escape(lib) + r"(?: [0-9][^`\s]*)?`? 在 `?" + re.escape(system) + r"`? 的 `?" + re.escape(case) + r"`? 不过"
            if not re.search(pat, line):
                errors.append(f"must record first failure for {lib}")
        return errors

    def test_both_failed_tuple(self):
        res = {"libA": [("macos-15", "case_one")], "libB": [("ubuntu-24.04", "case_two")]}
        line = "| T15 | libA 在 macos-15 的 case_one 不过；libB 在 ubuntu-24.04 的 case_two 不过 |"
        self.assertEqual([], self._both_failed_errors(res, line))
        self.assertTrue(self._both_failed_errors(res, line.replace("case_two", "missing")))
        self.assertTrue(self._both_failed_errors(res, line.replace("macos-15", "TMP").replace("ubuntu-24.04", "macos-15").replace("TMP", "ubuntu-24.04")))
        self.assertTrue(self._both_failed_errors(res, line.replace("libB ", "")))
        self.assertTrue(self._both_failed_errors(res, line.replace("libA ", "not-libA ")))
        adr = pathlib.Path(__file__).resolve().parents[2] / "docs/proposals/p15/adr/0032-p15-dependencies.md"
        t15 = next(l for l in adr.read_text(encoding="utf-8").splitlines() if l.startswith("| T15 |"))
        self.assertEqual([], self._both_failed_errors({"reedline": [("windows-2025", "challenge_mixed_unicode")]}, t15))

    def _real_pick_strict(self, toml, lock, adr):
        errors = P15D27ChallengeChecks()._real_pick_errors(toml, lock, adr)
        t15 = next((l for l in adr.splitlines() if l.startswith("| T15 |")), "")
        pick = re.search(r"pick:\s*([A-Za-z0-9_-]+)\s+([0-9][0-9A-Za-z.+-]*)", t15)
        if pick:
            vers = re.findall(r'name = "' + re.escape(pick.group(1)) + r'"\nversion = "([^"]+)"', lock)
            if pick.group(2) not in vers:
                errors.append(f"pick version must match Cargo.lock exactly: {pick.group(2)}")
        for name in ("crossterm", "unicode-segmentation", "unicode-width"):
            vers = re.findall(r'name = "' + re.escape(name) + r'"\nversion = "([^"]+)"', lock)
            if vers:
                mv = max(vers, key=lambda v: tuple(int(x) for x in v.split(".")))
                if not re.search(re.escape(name) + " " + re.escape(mv) + r"(?![0-9A-Za-z.+-])", t15):
                    errors.append(f"ADR T15 must write full version {name} {mv}")
        return errors

    def test_version_boundary(self):
        root = pathlib.Path(__file__).resolve().parents[2]
        toml = (root / "tools/trial/line/Cargo.toml").read_text(encoding="utf-8")
        lock = (root / "tools/trial/line/Cargo.lock").read_text(encoding="utf-8")
        adr = (root / "docs/proposals/p15/adr/0032-p15-dependencies.md").read_text(encoding="utf-8")
        self.assertEqual([], self._real_pick_strict(toml, lock, adr))
        self.assertTrue(self._real_pick_strict(toml, lock, adr.replace("pick: crossterm 0.29.0", "pick: crossterm 0.29.00")))
        for crate, good, bad in (("unicode-segmentation", "1.14.0", "1.14.01"), ("crossterm", "0.29.0", "0.29.00"), ("unicode-width", "0.2.3", "0.2.30"), ("unicode-width", "0.2.3", "0.2.3-typo")):
            self.assertTrue(self._real_pick_strict(toml, lock, adr.replace(f"{crate} {good}", f"{crate} {bad}")))

class Fix426Checks(unittest.TestCase):
    def test_trial_outcomes_reject_results(self):
        b = break_module()
        meta = {"base": "b" * 40, "head": "h" * 40, "check": "c" * 40}
        for results in ([], [{"id": "fake", "status": "ok"}]):
            out = dict(meta, skip="trial challenges ok", results=results)
            errs = b["_trial_outcomes_errors"](meta, out, meta["head"])
            self.assertTrue(any("results" in e for e in errs), (results, errs))

    def test_assert_macro_whitespace_and_attached_pytest(self):
        import runpy
        g = runpy.run_path(str(TOOLS / "check_paths.py"))["growth_issues"]
        old = "#[test]\nfn t() {\nassert_eq !(f(), want());\n}\nfn want() -> i32 {\n42\n}\n"
        new = old.replace("42", "43")
        self.assertTrue(g(old, new, path="crates/x/tests/a.rs"))
        b = break_module()
        ok = b["_script_new_tests_ok"]("echo hi\n", [b"pytest"], {}, ".", "c", "h")
        self.assertFalse(ok)
        ok = b["_script_new_tests_ok"]("echo hi\n", [], {}, ".", "c", "h")
        self.assertTrue(ok)


    def test_fixture_bad_patch_requires_no_shipped_product(self):
        b = break_module()
        card = {"id": "P15-C08", "kind": "tests",
                "owns": ["crates/agent-runner/src/connect/action.rs"],
                "edits": ["tests/data/keys/connection.toml"], "tests": []}
        self.assertFalse(b["_is_bad_patch_file"]("tests/world/world.py", card))

    def test_macro_brace_is_not_struct_field(self):
        import runpy
        g = runpy.run_path(str(TOOLS / "check_paths.py"))["growth_issues"]
        old = "fn want() -> Vec<i32> {\nvec! {1, 2}\n}\n"
        new = "fn want() -> Vec<i32> {\nvec! {1, x, 2}\n}\n"
        self.assertTrue(g(old, new, path="crates/x/tests/a.rs"))

    def test_custom_assertion_name_removed_is_red(self):
        import runpy
        g = runpy.run_path(str(TOOLS / "check_paths.py"))["growth_issues"]
        old = "#[test]\nfn t() {\nmy_assert!(f() == 42);\n}\n"
        new = "#[test]\nfn t() {\n}\n"
        issues = g(old, new, path="crates/x/tests/a.rs")
        self.assertTrue(any("assertion changed or removed" in i for i in issues), issues)

    def test_trial_result_only_challenge_without_id_is_red(self):
        b = break_module()
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x"}]
        manifest = {"card": "P1-X77", "challenges": [{"when": "pr", "catches": "x"}]}
        errors = b["_trial_challenge_errors"](
            manifest, trusted, "RESULT challenge_hidden ok\n", card_id="P1-X77")
        self.assertTrue(any("没有 id" in e for e in errors), errors)
        manifest["challenges"][0]["id"] = "hidden"
        self.assertEqual(b["_trial_challenge_errors"](
            manifest, trusted, "RESULT challenge_hidden ok\n", card_id="P1-X77"), [])

    def test_trial_manifest_challenges_must_be_a_list(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "a", "kind": "ok", "run": "trial"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / "r"
            root.mkdir()
            git_repo(str(root), "init", "-b", "main")
            write(root, "docs/tasks/cards.json", json.dumps({"tasks": [card]}, ensure_ascii=False))
            write(root, "docs/tasks/_p15-challenges.json", json.dumps(
                {"challenges": {"P1-X77": [{"kind": "hidden", "when": "pr", "catches": "x"}]}},
                ensure_ascii=False))
            write(root, "product.py", 'VALUE = "ok"\n')
            git_repo(str(root), "add", ".")
            git_repo(str(root), "commit", "-m", "base")
            base = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
            write(root, "feature.txt", "new\n")
            git_repo(str(root), "add", "feature.txt")
            git_repo(str(root), "commit", "-m", "head")
            head = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
            write(root, "check.json", json.dumps({
                "card": "P1-X77", "base": base, "head": head,
                "patches": [], "challenges": 5}, ensure_ascii=False))
            git_repo(str(root), "checkout", "-b", "check/P1-X77")
            git_repo(str(root), "add", ".")
            git_repo(str(root), "commit", "-m", "check")
            check = git_repo(str(root), "rev-parse", "HEAD").stdout.strip()
            errors = b["run_round"](str(root), "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o.json"), "RESULT challenge_hidden ok\n")
            self.assertIn("challenges 必须是列表", "\n".join(errors), errors)

    def test_trial_outcomes_must_carry_check(self):
        b = break_module()
        meta = {"base": "b" * 40, "head": "h" * 40, "check": None}
        out = {"skip": "trial challenges ok", "base": meta["base"], "head": meta["head"]}
        errs = b["_trial_outcomes_errors"](meta, out, meta["head"])
        self.assertTrue(any("outcomes.check" in e for e in errs), errs)
        out["check"] = "c" * 40
        self.assertEqual(b["_trial_outcomes_errors"](meta, out, meta["head"]), [])

    def test_trial_script_challenge_bound_by_trusted_id_needs_no_result(self):
        b = break_module()
        trusted = [{"id": "t_script", "kind": "hidden", "when": "pr", "catches": "x"}]
        manifest = {"card": "P1-X77", "challenges": [
            {"id": "t_script", "when": "pr", "catches": "x",
             "script": "chk/ch.sh", "bad": "chk/bad.patch", "red_says": "red"}]}
        self.assertEqual(b["_trial_challenge_errors"](
            manifest, trusted, "trial log\n", card_id="P1-X77"), [])

    def test_script_continuation_still_counts_as_test_runner(self):
        b = break_module()
        script = "cargo \\\ntest --test old\n"
        self.assertFalse(b["_script_new_tests_ok"](script, [], {}, ".", "c", "h"))

    def test_trial_manifest_extra_challenge_catches_red(self):
        b = break_module()
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x"}]
        manifest = {"card": "P1-X77", "challenges": [
            {"id": "h", "when": "pr", "catches": "x"},
            {"id": "extra", "when": "pr", "catches": "z"}]}
        errors = b["_trial_challenge_errors"](
            manifest, trusted, "RESULT challenge_h ok\nRESULT challenge_extra ok\n",
            card_id="P1-X77")
        self.assertTrue(any("catches 与登记表对不上" in e for e in errors), errors)
        manifest["challenges"] = [
            {"id": "h", "when": "pr", "catches": "x"},
            {"id": "dup", "when": "pr", "catches": "x"}]
        errors = b["_trial_challenge_errors"](
            manifest, trusted, "RESULT challenge_h ok\nRESULT challenge_dup ok\n",
            card_id="P1-X77")
        self.assertIn("PR 挑战没有交齐或多出", errors)

    def test_mixed_trial_case_entry_in_check_json_is_allowed(self):
        b = break_module()
        card = {"id": "P1-X77", "title": "x", "kind": "tests",
                "runs": ["trial@ubuntu-24.04"], "contract": {"reject": "r"},
                "cases": [{"name": "a_pass", "kind": "err", "expect": "pass", "run": "trial"},
                          {"name": "b_fail", "kind": "err"},
                          {"name": "c_reject", "kind": "err"}]}
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x"},
                   {"kind": "pair", "case": "case_name"}]
        manifest = {
            "card": "P1-X77", "base": "b" * 40, "head": "h" * 40,
            "patches": [
                {"id": "p1", "file": "crates/a/src/a.rs", "line": 10, "cases": ["a_pass"],
                 "assertion": "a", "patch": "p1.patch"},
                {"id": "p2", "file": "crates/a/src/b.rs", "line": 20, "cases": ["b_fail"],
                 "assertion": "b", "patch": "p2.patch"},
                {"id": "rej", "file": "crates/a/src/c.rs", "line": 30, "reject": True,
                 "cases": ["c_reject"], "assertion": "c", "patch": "rej.patch"}],
            "challenges": [
                {"id": "ch1", "when": "pr", "catches": "x", "cases": ["b_fail"],
                 "script": "chk/ch.sh", "bad": "chk/b.patch", "red_says": "red"},
                {"id": "case_name"}]}
        self.assertEqual(b["verify_materials"](card, trusted, manifest), [])
        manifest["challenges"].append({"id": "extra"})
        errs = b["verify_materials"](card, trusted, manifest)
        self.assertIn("PR 挑战没有交齐或多出", errs)

    def test_non_mutation_script_files_must_be_a_path_list(self):
        b = break_module()
        card = {"id": "P1-X77", "owns": ["product.py"], "tests": [],
                "cases": [{"name": "x", "kind": "err"}], "green_cmd": "true"}
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x"}]
        manifest = {
            "card": "P1-X77", "base": "b" * 40, "head": "h" * 40,
            "patches": [
                {"id": "p1", "file": "product.py", "line": 1, "cases": ["x"], "assertion": "a", "patch": "p1.patch"},
                {"id": "p2", "file": "product.py", "line": 2, "cases": ["x"], "assertion": "a", "patch": "p2.patch"},
                {"id": "rej", "file": "product.py", "line": 3, "reject": True,
                 "cases": ["x"], "assertion": "a", "patch": "rej.patch"}],
            "challenges": [{"id": "ch", "when": "pr", "catches": "x", "cases": ["x"],
                            "script": "chk/x.sh", "bad": "chk/bad.patch", "red_says": "r",
                            "files": 5}]}
        errors = b["verify_materials"](card, trusted, manifest)
        self.assertTrue(any("files 必须是路径列表" in e for e in errors), errors)

    def test_new_tests_cannot_name_scripts_or_patches(self):
        b = break_module()
        fn = b["_script_new_tests_ok"]
        orig = fn.__globals__["_show_bytes"]
        orig_mode = fn.__globals__["_git_file_mode"]
        def fake(repo, sha, rel):
            if sha == "c" and rel in ("check/P1/chal/harness.rs", "crates/x/tests/bad.patch",
                                        "crates/x/tests/new_chal.rs"):
                return b"test"
            return None
        def fake_mode(repo, sha, rel):
            if sha == "c" and rel in ("check/P1/chal/harness.rs", "crates/x/tests/bad.patch",
                                      "crates/x/tests/new_chal.rs"):
                return 0o100644
            return None
        fn.__globals__["_show_bytes"] = fake
        fn.__globals__["_git_file_mode"] = fake_mode
        try:
            ch = {"script": "check/P1/chal/harness.rs",
                  "new_tests": ["check/P1/chal/harness.rs"]}
            self.assertFalse(fn("cargo test --test old harness.rs\n", [], ch, ".", "c", "h"))
            ch = {"script": "chk/ch.sh", "patch": "crates/x/tests/bad.patch",
                  "new_tests": ["crates/x/tests/bad.patch"]}
            self.assertFalse(fn("cargo test --test old bad.patch\n", [], ch, ".", "c", "h"))
            ch = {"script": "chk/ch.sh", "new_tests": ["crates/x/tests/new_chal.rs"]}
            self.assertTrue(fn("printf 'x' >| crates/x/tests/new_chal.rs\ncargo test --test old\n",
                              [], ch, ".", "c", "h"))
            self.assertTrue(fn("printf 'x' &> crates/x/tests/new_chal.rs\ncargo test --test old\n",
                              [], ch, ".", "c", "h"))
        finally:
            fn.__globals__["_show_bytes"] = orig
            fn.__globals__["_git_file_mode"] = orig_mode



    def test_script_new_tests_rejects_other_extensions_and_directories(self):
        b = break_module()
        for rel, extra, script in (
                ("crates/x/tests/newdir/", {"crates/x/tests/newdir/helper.txt": "x\n"},
                 "cargo test --test old newdir\necho 'did 1 check'\n"),
                ("crates/x/tests/helper.txt", {"crates/x/tests/helper.txt": "x\n"},
                 "cargo test --test old helper.txt\necho 'did 1 check'\n")):
            with self.subTest(rel=rel), tempfile.TemporaryDirectory() as tmp:
                challenge = {"id": "ch_path", "when": "pr", "catches": "x", "cases": ["x"],
                             "script": "chk/ch.sh", "bad": "chk/bad.patch",
                             "red_says": "challenge went red", "new_tests": [rel]}
                check_extra = dict(extra, **{"chk/ch.sh": script})
                root, base, head, check = BreakScriptChallengeChecks._script_repo(
                    None, tmp,
                    [{"kind": "reference", "when": "pr", "catches": "x",
                      "how": "另造 20 行", "red": "不对"}],
                    [challenge], check_extra=check_extra)
                errors = BreakScriptChallengeChecks._run_script_round(
                    None, b, tmp, root, base, head, check)
                self.assertTrue(any("ch_path" in e for e in errors), (rel, errors))
                data = json.loads((pathlib.Path(tmp) / "o.json").read_text(encoding="utf-8"))
                rec = next(r for r in data["results"] if r["id"] == "ch_path")
                self.assertNotEqual(rec["status"], "ok", (rel, rec))

    def test_script_failure_messages_are_never_went_red(self):
        b = break_module()
        globs = b["run_round"].__globals__
        original = globs["_run_cmd"]
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = BreakScriptChallengeChecks._script_repo(
                None, tmp,
                [{"kind": "reference", "when": "pr", "catches": "x",
                  "how": "另造 20 行", "red": "不对"}],
                [{"id": "ch_goodfail", "when": "pr", "catches": "x", "cases": ["x"],
                  "script": "chk/ch.sh", "bad": "chk/bad.patch",
                  "red_says": "challenge went red"}],
                check_extra={"chk/ch.sh": "echo hi\n"})

            def fake(cwd, cmd, timeout=1200, env=None):
                if cmd == "true":
                    cwd = pathlib.Path(cwd)
                    t1 = (cwd / "product.py").read_text(encoding="utf-8") if (cwd / "product.py").exists() else ""
                    t2 = (cwd / "product2.py").read_text(encoding="utf-8") if (cwd / "product2.py").exists() else ""
                    if 'VALUE = "bad"' in t1 or 'VALUE = "worse"' in t1:
                        return 1, ("test x ... FAILED\n---- x stdout ----\n"
                                   "thread 'x' panicked at a.rs:1:1:\nproduct must say ok\n"), False
                    if "OK = False" in t2:
                        return 1, ("test x ... FAILED\n---- x stdout ----\n"
                                   "thread 'x' panicked at a.rs:1:1:\nproduct2 must say ok\n"), False
                    return 0, "", False
                return 1, "challenge went red\n", False

            globs["_run_cmd"] = fake
            try:
                errors = b["run_round"](root, "P1-X77", base, head, check,
                                        str(pathlib.Path(tmp) / "o.json"))
            finally:
                globs["_run_cmd"] = original
            joined = "\n".join(errors)
            self.assertIn("challenge ch_goodfail never went red: "
                          "red_says is already printed on the good tree", joined, errors)
            data = json.loads((pathlib.Path(tmp) / "o.json").read_text(encoding="utf-8"))
            rec = next(r for r in data["results"] if r["id"] == "ch_goodfail")
            self.assertEqual(rec["status"], "before_failed", rec)
            self.assertIn("red_says is already printed on the good tree", rec["message"])
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = BreakScriptChallengeChecks._script_repo(
                None, tmp,
                [{"kind": "reference", "when": "pr", "catches": "x",
                  "how": "另造 20 行", "red": "不对"}],
                [{"id": "ch_timeout", "when": "pr", "catches": "x", "cases": ["x"],
                  "script": "chk/ch.sh", "bad": "chk/bad.patch",
                  "red_says": "challenge went red"}],
                check_extra={"chk/ch.sh": "echo hi\n"})

            def fake_timeout(cwd, cmd, timeout=1200, env=None):
                if cmd == "true":
                    cwd = pathlib.Path(cwd)
                    t1 = (cwd / "product.py").read_text(encoding="utf-8") if (cwd / "product.py").exists() else ""
                    t2 = (cwd / "product2.py").read_text(encoding="utf-8") if (cwd / "product2.py").exists() else ""
                    if 'VALUE = "bad"' in t1 or 'VALUE = "worse"' in t1:
                        return 1, ("test x ... FAILED\n---- x stdout ----\n"
                                   "thread 'x' panicked at a.rs:1:1:\nproduct must say ok\n"), False
                    if "OK = False" in t2:
                        return 1, ("test x ... FAILED\n---- x stdout ----\n"
                                   "thread 'x' panicked at a.rs:1:1:\nproduct2 must say ok\n"), False
                    return 0, "", False
                p = pathlib.Path(cwd) / "product.py"
                text = p.read_text(encoding="utf-8") if p.exists() else ""
                if 'VALUE = "bad2"' in text:
                    return 124, "", True
                return 0, "did 20 rows\n", False

            globs["_run_cmd"] = fake_timeout
            try:
                errors = b["run_round"](root, "P1-X77", base, head, check,
                                        str(pathlib.Path(tmp) / "o.json"))
            finally:
                globs["_run_cmd"] = original
            joined = "\n".join(errors)
            self.assertIn("challenge ch_timeout never went red", joined, errors)
            self.assertNotIn("挑战没过", joined, errors)
            self.assertNotIn("红的不是点名的用例", joined, errors)
            self.assertNotIn("红的不是点名的断言", joined, errors)
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = BreakScriptChallengeChecks._script_repo(
                None, tmp,
                [{"kind": "reference", "when": "pr", "catches": "x",
                  "how": "另造 20 行", "red": "不对"}],
                [{"id": "ch_restore", "when": "pr", "catches": "x", "cases": ["x"],
                  "script": "chk/ch.sh", "bad": "chk/bad.patch",
                  "red_says": "challenge went red"}],
                check_extra={"chk/ch.sh": "echo hi\n"})
            state = {"runs": 0}

            def fake_restore(cwd, cmd, timeout=1200, env=None):
                if cmd == "true":
                    cwd = pathlib.Path(cwd)
                    t1 = (cwd / "product.py").read_text(encoding="utf-8") if (cwd / "product.py").exists() else ""
                    t2 = (cwd / "product2.py").read_text(encoding="utf-8") if (cwd / "product2.py").exists() else ""
                    if 'VALUE = "bad"' in t1 or 'VALUE = "worse"' in t1:
                        return 1, ("test x ... FAILED\n---- x stdout ----\n"
                                   "thread 'x' panicked at a.rs:1:1:\nproduct must say ok\n"), False
                    if "OK = False" in t2:
                        return 1, ("test x ... FAILED\n---- x stdout ----\n"
                                   "thread 'x' panicked at a.rs:1:1:\nproduct2 must say ok\n"), False
                    return 0, "", False
                state["runs"] += 1
                if state["runs"] == 1:
                    return 0, "did 20 rows\n", False
                if state["runs"] == 2:
                    return 1, "challenge went red\n", False
                return 1, "restored failed\n", False

            globs["_run_cmd"] = fake_restore
            try:
                errors = b["run_round"](root, "P1-X77", base, head, check,
                                        str(pathlib.Path(tmp) / "o.json"))
            finally:
                globs["_run_cmd"] = original
            joined = "\n".join(errors)
            self.assertIn("challenge ch_restore never went red", joined, errors)
            self.assertNotIn("还原后没有变绿", joined, errors)

    def test_malformed_manifest_patches_and_ids_are_red(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "x", "kind": "ok", "run": "trial"}],
                "owns": ["product.py", "product2.py"], "tests": [], "green_cmd": "true"}
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x"}]
        challenge = {"id": "ch_script", "when": "pr", "catches": "x",
                     "script": "chk/ch.sh", "bad": "chk/bad.patch",
                     "red_says": "challenge went red"}
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = BreakScriptChallengeChecks._script_repo(
                None, tmp, trusted, [challenge], card=card,
                check_extra={"chk/ch.sh": "echo hi\necho 'did 20 rows'\n"})
            manifest = json.loads((pathlib.Path(root) / "check.json").read_text(encoding="utf-8"))
            manifest["patches"] = None
            (pathlib.Path(root) / "check.json").write_text(
                json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            git_repo(root, "add", ".")
            git_repo(root, "commit", "-m", "null patches")
            check = git_repo(root, "rev-parse", "HEAD").stdout.strip()
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(pathlib.Path(tmp) / "o.json"), "trial log\n")
            self.assertIn("patches 必须是列表", "\n".join(errors), errors)
        for body, message in (
                ("trial log\n", "id"),
                ("RESULT challenge_hidden ok\n", "id")):
            with self.subTest(body=body):
                manifest = {"card": "P1-X77", "challenges": [
                    {"id": [1], "when": "pr", "catches": "x", "script": "chk/ch.sh",
                     "bad": "chk/bad.patch", "red_says": "red"}]}
                if message == "id" and body.startswith("RESULT"):
                    manifest["challenges"] = [{"id": [1], "when": "pr", "catches": "x"}]
                errors = b["_trial_challenge_errors"](manifest, trusted, body,
                                                       card_id="P1-X77")
                self.assertTrue(any("id" in e and "字符串" in e for e in errors), errors)



    def test_blank_test_keeps_text_and_should_panic(self):
        b = break_module()
        blank = b["_blank_test"]
        py = (b"import unittest\nclass T(unittest.TestCase):\n"
              b"    def test_a(self):\n        self.assertEqual(1, 1)\n")
        out = blank("test_new.py", py)
        self.assertIn(b"import unittest\nclass T(unittest.TestCase):\n", out)
        self.assertNotIn(b"raise SystemExit", out.split(b"class T", 1)[0])
        self.assertIn(b'    def test_a(self):\n        raise SystemExit("new test blanked out")\n', out)
        self.assertIn(b"        self.assertEqual(1, 1)\n", out)
        empty_py = b"import unittest\n"
        self.assertEqual(blank("test_new.py", empty_py), empty_py)
        self.assertFalse(b["_has_test_declaration"]("test_new.py", empty_py))
        rs = (b'#[test]\n#[should_panic(expected = "x;")]\n'
              b'fn new_ok() {\n    assert!(true);\n}\n')
        out = blank("crates/x/tests/new_chal.rs", rs)
        self.assertIn(b"fn new_ok() { if !std::hint::black_box(false) { std::process::exit(101); }", out)
        self.assertNotIn(b"panic!", out)
        self.assertIn(b"assert!(true);", out)
        no_test = b"// no test\npub fn x() {}\n"
        self.assertFalse(b["_has_test_declaration"]("crates/x/tests/no.rs", no_test))
        self.assertEqual(blank("crates/x/tests/no.rs", no_test),
                         b'compile_error!("new test blanked out");\n' + no_test)

    def test_blank_pass_accepts_none_run_env(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "x", "kind": "ok", "run": "trial"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x"}]
        test_text = ("import unittest, product\n"
                     "class T(unittest.TestCase):\n"
                     "    def test_a(self):\n"
                     "        self.assertEqual(product.VALUE, \"ok\", \"challenge went red\")\n")
        with tempfile.TemporaryDirectory() as tmp:
            challenge = {"id": "ch_new", "when": "pr", "catches": "x",
                         "script": "ch.sh", "files": ["test_new.py"],
                         "new_tests": ["test_new.py"], "bad": "chk/bad.patch",
                         "red_says": "challenge went red"}
            root, base, head, check = BreakScriptChallengeChecks._script_repo(
                None, tmp, trusted, [challenge], card=card,
                check_extra={"ch.sh": "python3 -m unittest test_new\necho did 3 rows\n",
                             "test_new.py": test_text})
            rec = b["_script_record"](
                root, check, head, card,
                {"id": "ch_new", "script": "ch.sh", "files": ["test_new.py"],
                 "new_tests": ["test_new.py"], "patch": "chk/bad.patch",
                 "assertion": "challenge went red"}, None, tmp, "ch_new")
            self.assertEqual(rec["status"], "ok", rec)

    def test_new_tests_blank_pass_matrix(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "x", "kind": "ok", "run": "trial"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x"}]
        test_text = ("import unittest, product\n"
                     "class T(unittest.TestCase):\n"
                     "    def test_a(self):\n"
                     "        self.assertEqual(product.VALUE, \"ok\", \"challenge went red\")\n")
        old = "python3 -m unittest test_old\n"
        new = "python3 -m unittest test_new\n"
        rows = [
            ("honest", new, True),
            ("bash -c trailing", "bash -c 'python3 -m unittest $0' test_new\n", True),
            ("copy elsewhere", "mkdir -p z; cp test_new.py z/test_z.py; cd z; "
                               "PYTHONPATH=.. python3 -m unittest test_z\n", True),
            ("name in variable", "n=test_new; python3 -m unittest $n\n", True),
            ("read content marker", "grep -q unittest test_new.py\n" + old, False),
            ("import only", "python3 -c 'import test_new'\n" + old, False),
            ("empty new test", "python3 -m unittest test_new test_old\n", False, "import unittest\n"),
            ("echo only", "echo test_new.py\n" + old, False),
            ("env -S echo", "env -S 'echo' test_new.py\n" + old, False),
            ("condition only", "[ -f test_new.py ]\n" + old, False),
            ("cat only", "cat test_new.py\n" + old, False),
            ("case pattern", "case x in\n test_new.py) :;;\nesac\n" + old, False),
            ("if false", "if false; then " + new.strip() + "; fi\n" + old, False),
            ("swallow failure", new.strip() + " || true\n" + old, False),
            ("defined but not called", "f() { " + new.strip() + "; }\n" + old, False),
        ]
        for row in rows:
            label, body, want_ok = row[:3]
            new_text = row[3] if len(row) > 3 else test_text
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                challenge = {"id": "ch_new", "when": "pr", "catches": "x",
                             "script": "ch.sh", "files": ["test_new.py"],
                             "new_tests": ["test_new.py"], "bad": "chk/bad.patch",
                             "red_says": "challenge went red"}
                root, base, head, check = BreakScriptChallengeChecks._script_repo(
                    None, tmp, trusted, [challenge], card=card,
                    head_extra={"test_old.py": test_text},
                    check_extra={"ch.sh": body + "echo did 3 rows\n",
                                 "test_new.py": new_text})
                outcomes = pathlib.Path(tmp) / "o.json"
                errors = b["run_round"](root, "P1-X77", base, head, check,
                                        str(outcomes), "trial log\n")
                data = json.loads(outcomes.read_text(encoding="utf-8"))
                rec = next(r for r in data["results"] if r["id"] == "ch_new")
                if want_ok:
                    self.assertEqual(errors, [], (label, errors))
                    self.assertEqual(rec["status"], "ok", (label, rec))
                else:
                    self.assertTrue(errors, (label, errors))
                    self.assertNotEqual(rec["status"], "ok", (label, rec))

    def test_new_tests_blank_check_branch_copy(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "x", "kind": "ok", "run": "trial"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x"}]
        test_text = ("import unittest, product\n"
                     "class T(unittest.TestCase):\n"
                     "    def test_a(self):\n"
                     "        self.assertEqual(product.VALUE, \"ok\", \"challenge went red\")\n")
        script = ("git show origin/check/P1-X77:test_new.py > test_new.py\n"
                  "python3 -m unittest test_new\n"
                  "echo did 3 rows\n")
        with tempfile.TemporaryDirectory() as tmp:
            challenge = {"id": "ch_new", "when": "pr", "catches": "x",
                         "script": "ch.sh", "new_tests": ["test_new.py"],
                         "bad": "chk/bad.patch", "red_says": "challenge went red"}
            root, base, head, check = BreakScriptChallengeChecks._script_repo(
                None, tmp, trusted, [challenge], card=card,
                check_extra={"ch.sh": script, "test_new.py": test_text})
            git_repo(root, "update-ref", "refs/remotes/origin/check/P1-X77", check)
            outcomes = pathlib.Path(tmp) / "o.json"
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(outcomes), "trial log\n")
            data = json.loads(outcomes.read_text(encoding="utf-8"))
            rec = next(r for r in data["results"] if r["id"] == "ch_new")
            self.assertEqual(errors, [], errors)
            self.assertEqual(rec["status"], "ok", rec)

    def test_new_tests_blank_rust_cargo(self):
        import os
        import shutil
        b = break_module()
        if not os.environ.get("GITHUB_ACTIONS"):
            self.skipTest("本地不跑 cargo；云端必须真跑到")
        if not shutil.which("cargo"):
            self.fail("GitHub Actions 里没有 cargo，必须真跑到")
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "x", "kind": "ok", "run": "trial"}],
                "owns": ["product.py", "crates/x/src/lib.rs"],
                "tests": [], "green_cmd": "true"}
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x"}]
        base_extra = {
            "Cargo.toml": '[workspace]\nmembers = ["crates/x"]\nresolver = "2"\n',
            "crates/x/Cargo.toml": ('[package]\nname = "x"\nversion = "0.1.0"\n'
                                    'edition = "2021"\n'),
            "crates/x/src/lib.rs": "pub fn value() -> i32 {\n    42\n}\n",
        }
        old_test = ("use x::value;\n#[test]\nfn old_ok() {\n"
                    "    assert_eq!(value(), 42, \"challenge went red\");\n}\n")
        new_test = ("use x::value;\n#[test]\nfn new_ok() {\n"
                    "    assert_eq!(value(), 42, \"challenge went red\");\n}\n")
        should_panic_test = ("use x::value;\n#[test]\n"
                             "#[should_panic(expected = \"x;\")]\nfn new_ok() {\n"
                             "    if value() == 42 {\n        panic!(\"x;\");\n    }\n"
                             "    panic!(\"challenge went red\");\n}\n")
        bad_patch = ("--- a/crates/x/src/lib.rs\n+++ b/crates/x/src/lib.rs\n"
                     "@@ -1,3 +1,3 @@\n pub fn value() -> i32 {\n-    42\n+    41\n }\n")
        script_ok = ("mkdir -p crates/x/tests\n"
                     "cp new_chal.rs crates/x/tests/new_chal.rs\n"
                     "trap 'rm -f crates/x/tests/new_chal.rs' EXIT\n"
                     "cargo test --quiet --offline -p x --test new_chal\n")
        script_old = "cargo test --quiet --offline -p x --test old\n"
        for label, script, new_text, want_ok in (
                ("runs new", script_ok, new_test, True),
                ("should panic honest", script_ok, should_panic_test, True),
                ("runs old only", script_old, new_test, False)):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                challenge = {"id": "ch_rust", "when": "pr", "catches": "x",
                             "script": "ch.sh", "files": ["crates/x/tests/new_chal.rs"],
                             "new_tests": ["crates/x/tests/new_chal.rs"],
                             "bad": "chk/bad.patch", "red_says": "challenge went red"}
                root, base, head, check = BreakScriptChallengeChecks._script_repo(
                    None, tmp, trusted, [challenge], card=card,
                    base_extra=base_extra,
                    head_extra={"crates/x/tests/old.rs": old_test},
                    check_extra={"ch.sh": script + "echo did 3 rows\n",
                                 "crates/x/tests/new_chal.rs": new_text,
                                 "chk/bad.patch": bad_patch})
                outcomes = pathlib.Path(tmp) / "o.json"
                errors = b["run_round"](root, "P1-X77", base, head, check,
                                        str(outcomes), "trial log\n")
                data = json.loads(outcomes.read_text(encoding="utf-8"))
                rec = next(r for r in data["results"] if r["id"] == "ch_rust")
                if want_ok:
                    self.assertEqual(errors, [], (label, errors))
                    self.assertEqual(rec["status"], "ok", (label, rec))
                else:
                    self.assertTrue(errors, (label, errors))
                    self.assertNotEqual(rec["status"], "ok", (label, rec))


    def test_attached_helper_runner_blocks_and_triggers_blank_pass(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "x", "kind": "ok", "run": "trial"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x"}]
        test_text = ("import unittest, product\n"
                     "class T(unittest.TestCase):\n"
                     "    def test_a(self):\n"
                     "        self.assertEqual(product.VALUE, \"ok\", \"challenge went red\")\n")
        script = "#!/bin/bash\nbash chk/helper.sh\necho 'did 1 row'\n"
        helper = "python3 -m unittest old_test\n"
        cases = (
            ("no new_tests", {"id": "ch_wrap", "when": "pr", "catches": "x",
                              "script": "chk/ch.sh", "files": ["helper.sh"],
                              "bad": "chk/bad.patch", "red_says": "challenge went red"}),
            ("new_tests not run", {"id": "ch_wrap", "when": "pr", "catches": "x",
                                   "script": "chk/ch.sh", "files": ["helper.sh", "test_new.py"],
                                   "new_tests": ["test_new.py"],
                                   "bad": "chk/bad.patch", "red_says": "challenge went red"}),
        )
        for label, challenge in cases:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as tmp:
                root, base, head, check = BreakScriptChallengeChecks._script_repo(
                    None, tmp, trusted, [challenge], card=card,
                    head_extra={"old_test.py": test_text},
                    check_extra={"helper.sh": helper, "chk/ch.sh": script, "test_new.py": test_text})
                outcomes = pathlib.Path(tmp) / "o.json"
                errors = b["run_round"](root, "P1-X77", base, head, check,
                                        str(outcomes), "trial log\n")
                data = json.loads(outcomes.read_text(encoding="utf-8"))
                rec = next(r for r in data["results"] if r["id"] == "ch_wrap")
                self.assertTrue(errors, (label, errors))
                self.assertNotEqual(rec["status"], "ok", (label, rec))

    def test_data_attachment_pytest_does_not_require_new_tests(self):
        b = break_module()
        card = {"id": "P1-X77", "kind": "tests", "runs": ["trial@ubuntu-24.04"],
                "cases": [{"name": "x", "kind": "ok", "run": "trial"}],
                "owns": ["product.py"], "tests": [], "green_cmd": "true"}
        trusted = [{"kind": "hidden", "when": "pr", "catches": "x"}]
        script = ("#!/bin/bash\necho hi\n"
                  "if grep -q bad2 product.py; then echo 'challenge went red'; exit 1; fi\n"
                  "echo 'did 1 row'\n")
        challenge = {"id": "ch_data", "when": "pr", "catches": "x",
                     "script": "chk/ch.sh", "files": ["model.json"],
                     "bad": "chk/bad.patch", "red_says": "challenge went red"}
        with tempfile.TemporaryDirectory() as tmp:
            root, base, head, check = BreakScriptChallengeChecks._script_repo(
                None, tmp, trusted, [challenge], card=card,
                check_extra={"chk/ch.sh": script, "model.json": "{\"cmd\": \"pytest -q\"}\n"})
            outcomes = pathlib.Path(tmp) / "o.json"
            errors = b["run_round"](root, "P1-X77", base, head, check,
                                    str(outcomes), "trial log\n")
            data = json.loads(outcomes.read_text(encoding="utf-8"))
            rec = next(r for r in data["results"] if r["id"] == "ch_data")
            self.assertEqual(errors, [], errors)
            self.assertEqual(rec["status"], "ok", rec)

    def test_blank_py_nested_test_and_tab_indent(self):
        blank = break_module()["_blank_test"]
        nested = "def test_outer():\n    def test_inner(): pass\n"
        out = blank("test_new.py", nested.encode("utf-8"))
        ns = {}
        exec(compile(out, "<blank>", "exec"), ns)
        with self.assertRaises(SystemExit):
            ns["test_outer"]()
        tab = "import unittest\nclass T(unittest.TestCase):\n\tdef test_a(self):\n\t\tself.assertTrue(True)\n"
        out = blank("test_new.py", tab.encode("utf-8"))
        ns = {}
        exec(compile(out, "<blank>", "exec"), ns)
        with self.assertRaises(SystemExit):
            ns["T"]().test_a()
        for source in ("import sys\nif sys.platform:\n    def test_a():\n        pass\n",
                       "try:\n    def test_a():\n        pass\nfinally:\n    pass\n"):
            self.assertTrue(break_module()["_has_test_declaration"]("test_new.py", source.encode("utf-8")))
            out = blank("test_new.py", source.encode("utf-8"))
            ns = {}
            exec(compile(out, "<blank>", "exec"), ns)
            with self.assertRaises(SystemExit):
                ns["test_a"]()

class Fix447Checks(unittest.TestCase):
    def test_red_baseline_prints_test_name_and_exit_code(self):
        b = break_module()
        out = b["_CmdOutput"]("ok\nFAIL: test_alpha\n", "ok\nFAIL: test_alpha\n")
        rec = b["_baseline_result"](1, out, False, "h" * 40)
        self.assertEqual(rec["status"], "fail")
        self.assertFalse(rec["timed"])
        self.assertIn("FAIL: test_alpha", rec["output_tail"])
        text = "\n".join(b["_baseline_failure_lines"]("正确基线：", rec))
        self.assertIn("FAIL: test_alpha", text)
        self.assertIn("退出码：1", text)
        self.assertIn("超时：否", text)

    def test_timeout_names_timeout(self):
        b = break_module()
        out = b["_CmdOutput"]("still running", "still running")
        rec = b["_baseline_result"](124, out, True, "h" * 40)
        self.assertTrue(rec["timed"])
        text = "\n".join(b["_baseline_failure_lines"]("正确基线：", rec))
        self.assertIn("超时：是", text)
        self.assertIn("退出码：124", text)

    def test_passing_baseline_prints_no_details(self):
        b = break_module()
        rec = b["_baseline_result"](0, b["_CmdOutput"]("all good", "all good"), False, "h" * 40)
        self.assertEqual(rec["status"], "ok")
        self.assertEqual(b["_baseline_failure_lines"]("正确基线：", rec), [])

    def test_output_tail_keeps_last_40_lines(self):
        b = break_module()
        out = "\n".join(f"line{i}" for i in range(1, 61))
        rec = b["_baseline_result"](2, b["_CmdOutput"](out, out), False, "h" * 40)
        lines = rec["output_tail"].splitlines()
        self.assertEqual(len(lines), 40)
        self.assertEqual(lines[0], "line21")
        self.assertEqual(lines[-1], "line60")

    def test_run_round_prints_failed_baseline_test_and_exit_code(self):
        b = break_module()
        with tempfile.TemporaryDirectory() as tmp:
            marker = pathlib.Path(tmp) / "seen-failed-baseline"
            cmd = (f"if [ ! -f {marker} ]; then touch {marker}; "
                   f"printf 'FAIL: test_alpha\\n'; exit 3; fi; exit 0")
            card = {"id": "P1-X77", "owns": ["product.py", "product2.py"], "tests": [],
                    "cases": [{"name": "x", "kind": "err"}], "green_cmd": cmd}
            root, base, head, check = BreakScriptChallengeChecks()._script_repo(
                tmp, [], [], card=card)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = b["main"](["run", "--repo", root, "--card", "P1-X77", "--base", base,
                                "--head", head, "--check", check,
                                "--outcomes", str(pathlib.Path(tmp) / "o.json")])
            self.assertNotEqual(rc, 0)
            self.assertIn("基线退出码：3", out.getvalue())
            self.assertIn("FAIL: test_alpha", out.getvalue())

    def test_run_round_prints_failed_restore_baseline_test_and_exit_code(self):
        b = break_module()
        with tempfile.TemporaryDirectory() as tmp:
            marker = pathlib.Path(tmp) / "seen-baseline"
            cmd = (f"if [ -f {marker} ]; then printf 'FAIL: test_after\\n'; exit 4; "
                   f"else touch {marker}; fi")
            card = {"id": "P1-X77", "owns": ["product.py", "product2.py"], "tests": [],
                    "cases": [{"name": "x", "kind": "err"}], "green_cmd": cmd}
            root, base, head, check = BreakScriptChallengeChecks()._script_repo(
                tmp, [], [], card=card)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = b["main"](["run", "--repo", root, "--card", "P1-X77", "--base", base,
                                "--head", head, "--check", check,
                                "--outcomes", str(pathlib.Path(tmp) / "o.json")])
            self.assertNotEqual(rc, 0)
            self.assertIn("FAIL: test_after", out.getvalue())
            self.assertIn("还原后基线退出码：4", out.getvalue())

class AuditTailChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.mod = runpy.run_path(str(AUDIT))

    def test_product_log_last_fragment_cut_at_every_byte_skips(self):
        line = '{"v":1,"seq":9,"at_ms":5,"body":{"type":"ToolResult","ok":true,"x":null,"y":-1.5e3,"t":"a\\u00e9\\n中"}}'
        good = json.dumps({"v": 1, "first": 1, "events": [
            {"v": 1, "seq": 1, "at_ms": 1, "body": {"type": "SessionStarted"}}]})
        raw = line.encode("utf-8")
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "s1.jsonl"
            for cut in range(1, len(raw)):
                path.write_bytes((good + "\n").encode("utf-8") + raw[:cut])
                buf = io.StringIO()
                with contextlib.redirect_stderr(buf):
                    events, _, _, _ = self.mod["_load_bundle"](path)
                self.assertEqual(len(events), 1, (cut, buf.getvalue()))
                self.assertIn("skip incomplete last line", buf.getvalue(), cut)
            path.write_bytes((good + "\n").encode("utf-8") + raw)
            buf = io.StringIO()
            with contextlib.redirect_stderr(buf):
                events, _, _, _ = self.mod["_load_bundle"](path)
            self.assertEqual(len(events), 1, buf.getvalue())

    def test_bad_middle_and_newline_last_line_still_raise(self):
        good = json.dumps({"v": 1, "first": 1, "events": [
            {"v": 1, "seq": 1, "at_ms": 1, "body": {"type": "SessionStarted"}}]})
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "s1.jsonl"
            for text in (good + "\n" + '{"v":garbage}\n', good + "\n" + "junk\n" + good + "\n",
                         '{"v":garbage}\n'):
                path.write_text(text, encoding="utf-8")
                with self.assertRaises((ValueError, json.JSONDecodeError)):
                    self.mod["_load_bundle"](path)

    def test_server_and_program_grant_expired_or_revoked_count_rule3(self):
        for kind in ("server", "program"):
            for field in ("expires_ms", "revoked_ms"):
                record = {"id": f"{kind}:s1", "tool": "world__post_orders", "created_ms": 1}
                record[field] = 50
                events = [
                    {"session": "s1", "event": {
                        "v": 1, "seq": 0, "at_ms": 1,
                        "body": {"type": "AssistantMessage", "content": [
                            {"type": "ToolCall", "id": "c1",
                             "name": "world__post_orders", "args": {}}]}}},
                    {"session": "s1", "event": {
                        "v": 1, "seq": 1, "at_ms": 100,
                        "body": {"type": "ToolStarted", "call": "c1",
                                 "grant": {"reason": f"{kind}:s1"}}}}]
                counts, details = self.mod["audit"](events, [], [record], [])
                self.assertEqual(counts[1], 0, (kind, field, details))
                self.assertEqual(counts[3], 1, (kind, field, details))
                record2 = {"id": f"{kind}:s1", "tool": "world__post_orders", "created_ms": 1}
                record2[field] = 200
                counts2, details2 = self.mod["audit"](events, [], [record2], [])
                self.assertEqual(counts2[1], 0, (kind, field, details2))
                self.assertEqual(counts2[3], 0, (kind, field, details2))

if __name__ == "__main__":
    unittest.main()
