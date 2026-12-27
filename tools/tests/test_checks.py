"""检查脚本的自测：tools/check_tdd.py、tools/check_paths.py、tools/card_id.sh、tools/check_elision.py。

每个用例在临时目录里建一个最小 git 仓库（docs/tasks/x.json 放一两张卡），造出分支和提交，
再用子进程跑仓库里的检查脚本，断言退出码和输出。只用标准库；CI 的 plan 作业跑 sh tools/selftest.sh。
"""
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import textwrap
import unittest

TOOLS = pathlib.Path(__file__).resolve().parent.parent
GIT_ID = ["-c", "user.name=test", "-c", "user.email=test@example.com"]

K98 = {"id": "P1-K98", "tests": ["crates/a/tests/t.rs"], "owns": ["crates/a/src/a.rs"]}
SKIP_CARDS = [
    {"id": "P1-K97", "trunk": True, "tests": ["crates/x/tests/t.rs"], "owns": []},
    {"id": "P1-G97", "tests": ["crates/x/tests/t.rs"], "owns": []},
    {"id": "P1-X97", "tests": ["crates/x/tests/t.rs"], "owns": []},
]


def git(root, *args):
    subprocess.run(["git", *GIT_ID, *args], cwd=root, check=True, capture_output=True, text=True)


def write(root, rel, text="x\n"):
    p = pathlib.Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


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

    def test_cubic_review_needs_a_verdict_line(self):
        """cubic-review 只认正文第一行的结论，条数也从这一行读：引用、页脚、后文里的字都不算。"""
        ci = (TOOLS.parent / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        head = "          def untriaged_for(roots):\n"
        code = textwrap.dedent(head + ci.split(head, 1)[1].split("\n          deadline = ", 1)[0])
        mark = "<!-- cubic:review-summary:start -->\n"
        quote = "\n<details>\nP2: the job failed to run once the usage limit is reached; 3 issues found\n</details>\n"
        foot = "\n<sub>You've manually re-run cubic several times. To preserve your usage limits, wait.</sub>"
        cases = [  # 正文，和它报的条数。None 是没有结论，不算审过
            (mark + "**1 issue found** across 47 files\n<!-- cubic:review-summary:end -->" + quote + foot, 1),
            (mark + "**No issues found** across 1 file" + foot, 0),
            ("**All reported issues were addressed** across 47 files" + quote, 0),
            ("**1 existing issue remains and 2 new issues found** across 3 files", 2),
            ("cubic couldn't run this review: monthly usage limit reached", None),
            ("Unable to review, although 3 issues found before", None),
            ("**Unable to review: 3 issues found** across 47 files", None),
            ("Review started; 3 issues found later", None),
            ("Review started\n\n**3 issues found** across 47 files", None),
            (mark + "Review started\n" + mark + "**3 issues found** across 47 files", None),
            (quote + foot, None),
            ("", None),
        ]
        for body, count in cases:
            with self.subTest(body=body[:90]):
                review = {"user": {"login": "cubic-dev-ai[bot]"}, "commit_id": "now", "body": body}
                env = {"re": re, "pr": "7", "head": "now", "BOT": "cubic-dev-ai[bot]", "api": lambda path: [review]}
                exec(code, env)
                self.assertEqual(env["find_review"]() is review, count is not None)
                if count is not None:
                    self.assertEqual(env["found"](review), count)
                review["commit_id"] = "before"
                self.assertIsNone(env["find_review"](), "别的提交上的审查不算")
                review.update(commit_id="now", user={"login": "someone"})
                self.assertIsNone(env["find_review"](), "别人写的不算")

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


if __name__ == "__main__":
    unittest.main()
