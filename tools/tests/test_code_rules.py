"""写代码规矩、出卡印规矩和 check_code 名单/CI 接线的自测。"""
import json
import pathlib
import re
import runpy
import subprocess
import sys
import tempfile
import textwrap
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


def make_repo(tmp, baseline=None, base_files=None):
    git(tmp, "init", "-b", "main")
    write(tmp, "tools/check_code.py", CHECK.read_text(encoding="utf-8"))
    write(tmp, "tools/check_paths.py", (ROOT / "tools/check_paths.py").read_text(encoding="utf-8"))
    if baseline is not None:
        write(tmp, BASELINE, json.dumps(baseline))
    for rel, text in (base_files or {}).items():
        write(tmp, rel, text)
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
            base = "x\n" * 1002
            make_repo(tmp, {"files": {"tools/old.py": 1002}, "functions": {}},
                      base_files={"tools/old.py": base})
            commit(tmp, "tools/old.py", "y\n" + "x\n" * 1001)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            commit(tmp, "tools/old.py", "x\n" * 1003)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("名单上限 1002", r.stdout)

    def test_baseline_old_function_does_not_grow_past_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            key = "crates/a/src/a.rs::big"
            body = "fn big() {\n" + "    let x = 1;\n" * 100 + "}\n"
            make_repo(tmp, {"files": {}, "functions": {key: 102}},
                      base_files={"crates/a/src/a.rs": body})
            commit(tmp, "crates/a/src/a.rs", body.replace("let x = 1;", "let x = 2;", 1))
            r = run_check(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            commit(tmp, "crates/a/src/a.rs",
                   body.replace("}\n", "    let y = 2;\n}\n"))
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("名单上限 102", r.stdout)

    def test_long_function_comment_reason_is_printed(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}})
            body = "// 长：每种情况一条的 match\nfn big() {\n" + "    let x = 1;\n" * 99 + "}\n"
            commit(tmp, "crates/a/src/a.rs", body)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("每种情况一条的 match", r.stdout)

    def test_baseline_still_applies_growth_rules_under_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            key = "crates/a/src/a.rs::run"
            body = "fn run() {\n" + "    let x = 1;\n" * 118 + "}\n"
            make_repo(tmp, {"files": {"tools/old.py": 1200}, "functions": {key: 150}},
                      base_files={"crates/a/src/a.rs": body, "tools/old.py": "x\n" * 1100})
            grown = "fn run() {\n" + "    let x = 1;\n" * 138 + "}\n"
            commit(tmp, "crates/a/src/a.rs", grown)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("function too long", r.stdout)
            self.assertNotIn("名单上限 150", r.stdout)
            commit(tmp, "crates/a/src/a.rs", body)
            commit(tmp, "tools/old.py", "x\n" * 1150)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("file too long", r.stdout)
            self.assertNotIn("名单上限 1200", r.stdout)

    def test_first_baseline_allows_growth_up_to_registered_limit(self):
        for kind in ("file", "function"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                if kind == "file":
                    make_repo(tmp, None, base_files={"tools/old.py": "x\n" * 1001})
                    commit(tmp, "tools/old.py", "x\n" * 1002)
                    baseline = {"files": {"tools/old.py": 1002}, "functions": {}}
                else:
                    old = "fn big() {\n" + "    let x = 1;\n" * 99 + "}\n"
                    new = "fn big() {\n" + "    let x = 1;\n" * 100 + "}\n"
                    key = "crates/a/src/a.rs::big"
                    make_repo(tmp, None, base_files={"crates/a/src/a.rs": old})
                    commit(tmp, "crates/a/src/a.rs", new)
                    baseline = {"files": {}, "functions": {key: 102}}
                commit(tmp, BASELINE, json.dumps(baseline))
                r = run_check(tmp)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_first_baseline_rejects_over_limit_or_unregistered_growth(self):
        for kind in ("file", "function"):
            for case in ("over", "missing"):
                with self.subTest(kind=kind, case=case), tempfile.TemporaryDirectory() as tmp:
                    if kind == "file":
                        make_repo(tmp, None, base_files={"tools/old.py": "x\n" * 1001})
                        commit(tmp, "tools/old.py", "x\n" * (1003 if case == "over" else 1002))
                        baseline = ({"files": {"tools/old.py": 1002}, "functions": {}}
                                    if case == "over" else {"files": {}, "functions": {}})
                    else:
                        old = "fn big() {\n" + "    let x = 1;\n" * 99 + "}\n"
                        new = "fn big() {\n" + "    let x = 1;\n" * (101 if case == "over" else 100) + "}\n"
                        key = "crates/a/src/a.rs::big"
                        make_repo(tmp, None, base_files={"crates/a/src/a.rs": old})
                        commit(tmp, "crates/a/src/a.rs", new)
                        baseline = ({"files": {}, "functions": {key: 102}}
                                    if case == "over" else {"files": {}, "functions": {}})
                    commit(tmp, BASELINE, json.dumps(baseline))
                    r = run_check(tmp)
                    self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_existing_baseline_still_rejects_growth_under_limit(self):
        for kind in ("file", "function"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                if kind == "file":
                    baseline = {"files": {"tools/old.py": 1002}, "functions": {}}
                    make_repo(tmp, baseline, base_files={"tools/old.py": "x\n" * 1001})
                    commit(tmp, "tools/old.py", "x\n" * 1002)
                else:
                    old = "fn big() {\n" + "    let x = 1;\n" * 99 + "}\n"
                    new = "fn big() {\n" + "    let x = 1;\n" * 100 + "}\n"
                    key = "crates/a/src/a.rs::big"
                    baseline = {"files": {}, "functions": {key: 102}}
                    make_repo(tmp, baseline, base_files={"crates/a/src/a.rs": old})
                    commit(tmp, "crates/a/src/a.rs", new)
                r = run_check(tmp)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_duplicate_same_name_extra_function_is_new(self):
        def impl_block(outer, name, extra):
            return (f"impl {outer} {{\n    fn {name}() {{\n"
                    + "        let x = 1;\n" * extra + "    }\n}\n")
        with tempfile.TemporaryDirectory() as tmp:
            old = impl_block("Display for X", "fmt", 148)
            key = "crates/a/src/a.rs::X.fmt"
            make_repo(tmp, {"files": {}, "functions": {key: 150}},
                      base_files={"crates/a/src/a.rs": old})
            commit(tmp, "crates/a/src/a.rs",
                   old + impl_block("Debug for X", "fmt", 118))
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("function too long（120 行）", r.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            old_run = "#[cfg(unix)]\n" + "fn run() {\n" + "    let x = 1;\n" * 148 + "}\n"
            make_repo(tmp, {"files": {}, "functions": {"crates/a/src/a.rs::run": 150}},
                      base_files={"crates/a/src/a.rs": old_run})
            new_run = ("#[cfg(unix)]\n" + "fn run() {\n" + "    let x = 1;\n" * 148 + "}\n"
                       + "#[cfg(windows)]\n" + "fn run() {\n" + "    let x = 1;\n" * 118 + "}\n")
            commit(tmp, "crates/a/src/a.rs", new_run)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("function too long（120 行）", r.stdout)

    def test_changed_handles_modified_then_deleted_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}},
                      base_files={"crates/a/src/a.rs": "fn a() {}\n",
                                  "crates/b/src/b.rs": "fn b() {}\n"})
            commit(tmp, "crates/a/src/a.rs", "fn a() {\n    let x = 1;\n}\n")
            subprocess.run(["git", *GIT, "rm", "crates/b/src/b.rs"], cwd=tmp, check=True,
                           capture_output=True, text=True)
            git(tmp, "commit", "-m", "delete b")
            r = run_check(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_changed_handles_only_rs_rename(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}},
                      base_files={"crates/a/src/a.rs": "fn a() {}\n"})
            subprocess.run(["git", *GIT, "mv", "crates/a/src/a.rs", "crates/a/src/b.rs"],
                           cwd=tmp, check=True, capture_output=True, text=True)
            git(tmp, "commit", "-m", "rename")
            r = run_check(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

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

    def test_missing_baseline_at_head_is_red(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {"tools/old.py": 1002}, "functions": {}})
            commit(tmp, "README.md", "x\n")
            git(tmp, "rm", BASELINE)
            git(tmp, "commit", "-m", "delete baseline")
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("少了 docs/proposals/p15/12-coding-baseline.json", r.stdout + r.stderr)

    def test_empty_base_baseline_still_rejects_new_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}})
            commit(tmp, "tools/new.py", "x\n" * 1001)
            commit(tmp, BASELINE, json.dumps({"files": {"tools/new.py": 1001}, "functions": {}}))
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("名单只许减", r.stdout)

    def test_new_same_name_in_other_outer_type_does_not_use_baseline(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {"crates/a/src/a.rs::run": 150}})
            body = ("pub fn run() {\n    let x = 1;\n}\n"
                    "impl Added {\n    fn run() {\n" + "        let x = 1;\n" * 113 + "    }\n}\n")
            commit(tmp, "crates/a/src/a.rs", body)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("function too long", r.stdout)
            self.assertNotIn("名单上限 150", r.stdout)

    def test_baseline_lookup_uses_outer_type_key(self):
        for key in ("crates/a/src/a.rs::Added.run", "crates/a/src/a.rs::Added::run"):
            with self.subTest(key=key), tempfile.TemporaryDirectory() as tmp:
                body = ("impl Added {\n    fn run() {\n" + "        let x = 1;\n" * 107
                        + "    }\n}\n")
                make_repo(tmp, {"files": {}, "functions": {key: 120}},
                          base_files={"crates/a/src/a.rs": body})
                changed = ("impl Added {\n    fn run() {\n"
                           + "        let x = 2;\n" + "        let x = 1;\n" * 106
                           + "    }\n}\n")
                commit(tmp, "crates/a/src/a.rs", changed)
                r = run_check(tmp)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                grow = ("impl Added {\n    fn run() {\n" + "        let x = 1;\n" * 119
                        + "    }\n}\n")
                commit(tmp, "crates/a/src/a.rs", grow)
                r = run_check(tmp)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("名单上限 120", r.stdout)

    def test_card_rules_include_crate_aliases_and_multi_area_paths(self):
        r = subprocess.run([sys.executable, "-I", str(PLAN), "card", "P15-G01"],
                           cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for phrase in ("图规则", "运行器", "服务和界面"):
            self.assertIn(phrase, r.stdout)
        r = subprocess.run([sys.executable, "-I", str(PLAN), "card", "P15-B01"],
                           cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for phrase in ("配置", "运行时", "存储"):
            self.assertIn(phrase, r.stdout)

    def test_ci_runs_check_code_on_pr_diff(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        tb = ci.split("  task-branch:", 1)[1].split("\n  model:", 1)[0]
        self.assertIn('python3 -I tools/check_code.py --base "origin/$BASE_REF" --head HEAD', tb)
        spec = (ROOT / "docs/04-spec/16-ci-and-gates.md").read_text(encoding="utf-8")
        self.assertIn("tools/check_code.py", spec)

    def test_bot_review_check_runs_paginates_by_total_count(self):
        text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        marker = "          def check_runs_for(row):\n"
        block = marker + text.split(marker, 1)[1].split("\n          def code_check_error", 1)[0]
        code = textwrap.dedent(block)
        first = [{"id": i, "app": {"slug": "other"}, "name": "other"} for i in range(1, 101)]
        second = [{"id": 101, "app": {"slug": "coderabbitai"}, "name": "CodeRabbit",
                   "status": "completed", "conclusion": "success",
                   "output": {"title": "Finished"}}]
        calls = []

        def api_one(path):
            calls.append(path)
            page = path.rsplit("page=", 1)[1]
            if page == "1":
                return {"total_count": 101, "check_runs": first}
            if page == "2":
                return {"total_count": 101, "check_runs": second}
            raise AssertionError("unexpected path " + path)

        env = {"api_one": api_one, "head": "a" * 40}
        exec(code, env)
        runs = env["check_runs_for"]({"app": "coderabbitai"})
        self.assertEqual([r["id"] for r in runs], [101])
        self.assertEqual(len(calls), 2)
        self.assertTrue(calls[0].endswith("page=1"))
        self.assertTrue(calls[1].endswith("page=2"))

    def fn_spans(self, src, via_code=False):
        cp = runpy.run_path(str(ROOT / "tools/check_paths.py"))
        lines = src.splitlines()
        if via_code:
            cc = runpy.run_path(str(ROOT / "tools/check_code.py"))
            lines = cc["_strip_lines"](lines, "rs")
            lines = [re.sub(r'^(\s*(?:pub(?:\([^)]*\))?\s+)?)extern\s+(?:"[^"]*"\s+)?(fn\b)',
                            r'\1\2', x) for x in lines]
        out = {}
        for name, segs in cp["_fn_blocks"](lines).items():
            out[name] = [(s, len(ls)) for s, ls, _t in segs]
        return out

    def crossline_lines(self):
        return [
            "fn write_models() {",
            "    let text = format!(",
            "        \"[models.fake]\\n\\",
            "         key = {{ env = \\\"X\\\" }}\\n\\",
            "         caps = {{ a = true }}\\n\",",
            "    );",
            "}",
            "fn after_one() {",
            "    let x = 1;",
            "}",
            "fn after_two() {",
            "    let y = 2;",
            "}",
        ]

    def test_crossline_string_keeps_functions_and_lengths(self):
        src = "\n".join(self.crossline_lines())
        for via_code in (False, True):
            with self.subTest(via_code=via_code):
                spans = self.fn_spans(src, via_code=via_code)
                self.assertEqual(spans.get("write_models"), [(0, 7)])
                self.assertEqual(spans.get("after_one"), [(7, 3)])
                self.assertEqual(spans.get("after_two"), [(10, 3)])
        split = "\n".join(["fn split_braces() {", '    let s = "a {{\\', 'b }";',
                            "    let x = 1;", "}"])
        self.assertEqual(self.fn_spans(split).get("split_braces"), [(0, 5)])

    def test_swallowed_long_function_is_named(self):
        lines = [
            *self.crossline_lines()[:7],
            "fn big_after_string() {",
            *["    let x = 1;"] * 99,
            "}",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp)
            commit(tmp, "crates/a/src/a.rs", "\n".join(lines) + "\n")
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn(f"crates/a/src/a.rs:{len(lines) - 101 + 1}: function too long", r.stdout)

    def test_bc_prefixed_raw_strings_keep_function_lengths(self):
        for prefix in ("b", "c"):
            with self.subTest(prefix=prefix):
                head = '    let prefix = ' + prefix + 'r#"{"jsonrpc":"2.0","id":1,"result":""#;'
                suffix = '    let suffix = ' + prefix + 'r#""}}"#;'
                lines = ["fn raw_prefix() {", head, suffix, *["    let x = 1;"] * 16,
                         "}", "fn after_raw() {", "    let y = 2;", "}"]
                spans = self.fn_spans("\n".join(lines))
                self.assertEqual(spans.get("raw_prefix"), [(0, 20)])
                self.assertEqual(spans.get("after_raw"), [(20, 3)])


class Issue500Checks(unittest.TestCase):
    def test_changed_hunk_context_config_does_not_shift_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}},
                      base_files={"README.md": "x=1\n\nz=1\n", "tools/a.py": "# old\n"})
            git(tmp, "config", "diff.interHunkContext", "3")
            git(tmp, "config", "diff.suppressBlankEmpty", "true")
            write(tmp, "README.md", "x=2\n\nz=2\n")
            write(tmp, "tools/a.py", 'y = "' + "a" * 130 + '"\n')
            git(tmp, "add", "-A")
            git(tmp, "commit", "-m", "change")
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("tools/a.py:1: line too long", r.stdout)

    def test_changed_crlf_terminator_not_counted_in_width(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}})
            rel = "crates/a/tests/data/a.py"
            path = pathlib.Path(tmp) / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(("#" + "a" * 119 + "\r\n").encode("ascii"))
            git(tmp, "add", rel)
            git(tmp, "commit", "-m", "add crlf")
            r = run_check(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_rust_outer_ignores_macro_scope_suffix(self):
        key = "crates/a/src/a.rs::Foo.run"
        head = "macro_rules! forward { ($($i:item)*) => { $($i)* }; }\n" + "struct Foo;\n"
        base = head + "impl Foo {\n    fn run() {\n" + "        let x = 1;\n" * 110 + "    }\n}\n"
        wrapped = (head + "impl Foo {\n    forward! {\n        fn run() {\n"
                   + "            let x = 1;\n" * 110 + "        }\n    }\n}\n")
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {key: 120}},
                      base_files={"crates/a/src/a.rs": base})
            commit(tmp, "crates/a/src/a.rs", wrapped)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_changed_preserves_cr_in_diff_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}},
                      base_files={"tools/a.py": "# base\n"})
            text = '# a\r # b\nx = 1\ny = "' + "a" * 130 + '"\n'
            commit(tmp, "tools/a.py", text)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("tools/a.py:3: line too long", r.stdout)

    def test_changed_splits_records_only_on_lf(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}})
            text = 's = "a\u2028 b"\nx = 1\ny = "' + "a" * 130 + '"\n'
            commit(tmp, "tools/a.py", text)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("tools/a.py:3: line too long", r.stdout)

    def test_header_like_content_line_does_not_hide_later_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}})
            text = "++ looks like a header\nx = \"" + "a" * 130 + "\"\n"
            commit(tmp, "tools/a.py", text)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("tools/a.py:2: line too long", r.stdout)

    def test_rust_outer_ignores_return_impl_in_function_scope(self):
        cc = runpy.run_path(str(CHECK))
        self.assertEqual(cc["_rust_outer"]("mod m::fn f() -> impl Foo"), "m")
        self.assertEqual(cc["_rust_outer"]("mod m::impl crate::Foo"), "crate::Foo")
        self.assertEqual(cc["_rust_outer"]("impl a::Foo"), "a::Foo")
        self.assertEqual(cc["_rust_outer"]("impl Foo<fn() -> u8>"), "Foo")
        self.assertEqual(cc["_rust_outer"]("impl Foo<fn()->u8>"), "Foo")
        self.assertEqual(cc["_rust_outer"]("impl Foo<fn() -> Vec<u8>>"), "Foo")

    def test_rust_outer_handles_path_and_nested_generics(self):
        cc = runpy.run_path(str(CHECK))
        key = "crates/a/src/a.rs::Foo.run"
        base = "impl Foo {\n    fn run() {\n" + "        let x = 1;\n" * 110 + "    }\n}\n"
        for decl, label in (
            ("impl crate::Foo", "crate::Foo.run"),
            ("impl<T: Into<String>> Foo<T>", "Foo.run"),
            ("impl<T: Fn() -> u8> Foo<T>", "Foo.run"),
            ("impl Foo::<u8>", "Foo.run"),
            ("impl crate::Foo::<u8>", "crate::Foo.run"),
            ("impl Foo<fn() -> u8>", "Foo.run"),
            ("impl Foo<fn()->u8>", "Foo.run"),
        ):
            head = base.replace("impl Foo", decl, 1)
            self.assertIn(label, cc["_rust_funcs"](head.splitlines()))
            with self.subTest(head=decl), tempfile.TemporaryDirectory() as tmp:
                make_repo(tmp, {"files": {}, "functions": {key: 120}},
                          base_files={"crates/a/src/a.rs": base})
                commit(tmp, "crates/a/src/a.rs", head)
                r = run_check(tmp)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class Issue513Checks(unittest.TestCase):
    def test_qualified_self_types_stay_distinct(self):
        def run_block(name, n):
            return (f"impl {name}::Foo {{\n    fn run()\n    {{\n"
                    + "        let x = 1;\n" * n + "    }\n}\n")
        head = ("mod a { pub struct Foo; }\nmod b { pub struct Foo; }\n"
                + run_block("a", 120) + run_block("b", 90))
        changed = ("mod a { pub struct Foo; }\nmod b { pub struct Foo; }\n"
                   + run_block("a", 120) + run_block("b", 110))
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}},
                      base_files={"crates/a/src/a.rs": head})
            commit(tmp, "crates/a/src/a.rs", changed)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("function too long", r.stdout)

    def test_source_lines_lf_only_for_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}}, base_files={"tools/a.py": "# old\n"})
            commit(tmp, "tools/a.py", 's = "a\u2028 b"\ntry: raise ValueError()\nexcept ValueError: pass\n')
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("tools/a.py:3: dropped error without reason", r.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}}, base_files={"crates/a/src/a.rs": "// old\n"})
            commit(tmp, "crates/a/src/a.rs", 'let s = "a\u2028 b";\npanic!("boom");\n')
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("crates/a/src/a.rs:2: crash-prone `panic!`", r.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}}, base_files={"tools/tests/test_x.py": "# old\n"})
            commit(tmp, "tools/tests/test_x.py", 's = "a\u2028 b"\nimport time\ntime.sleep(1)\n')
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("tools/tests/test_x.py:3: sleep in test without reason", r.stdout)

    def test_source_lines_lf_only_file_len_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}}, base_files={"tools/a.py": "# old\n"})
            commit(tmp, "tools/a.py", "# \u2028\n" + "x = 1\n" * 999)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}}, base_files={"tools/a.py": "# old\n"})
            commit(tmp, "tools/a.py", "# \u2028\n" + "x = 1\n" * 1000)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("file too long", r.stdout)

    def test_source_lines_lf_only_function_len_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}}, base_files={"crates/a/src/a.rs": "fn run() {}\n"})
            commit(tmp, "crates/a/src/a.rs", 'fn run() {\n    let s = "a\u2028b";\n' + "    let x = 1;\n" * 97 + "}\n")
            r = run_check(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}}, base_files={"crates/a/src/a.rs": "fn run() {}\n"})
            commit(tmp, "crates/a/src/a.rs", 'fn run() {\n    let s = "a\u2028b";\n' + "    let x = 1;\n" * 98 + "}\n")
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("function too long", r.stdout)

    def test_rust_outer_strips_reference_lifetimes(self):
        cc = runpy.run_path(str(CHECK))
        self.assertEqual(cc["_rust_outer"]("impl Trait for &_a Foo"), "Foo")
        self.assertEqual(cc["_rust_outer"]("impl Trait for &_a mut Foo"), "Foo")
        self.assertEqual(cc["_rust_outer"]("impl<_a> T for &_a crate::Foo<T>"), "crate::Foo")
        self.assertEqual(cc["_rust_outer"]("impl &_Foo"), "_Foo")
        self.assertEqual(cc["_rust_outer"]("impl &_Bar"), "_Bar")
        self.assertEqual(cc["_rust_outer"]("impl &mut _Foo"), "_Foo")
        self.assertEqual(cc["_rust_outer"]("impl Trait for &'a _Foo"), "_Foo")
        self.assertEqual(cc["_rust_outer"]("impl Trait for &'a mut _Foo"), "_Foo")

    def test_mut_and_shared_impl_allowances_do_not_swap(self):
        def block(trait, ref, n):
            return (f"impl {trait} for {ref}Foo {{\n    fn run()\n    {{\n"
                    + "        let x = 1;\n" * n + "    }\n}\n")
        base = "struct Foo;\n" + block("TraitA", "&mut ", 120) + block("TraitB", "&", 90)
        head = "struct Foo;\n" + block("TraitA", "&mut ", 90) + block("TraitB", "&", 110)
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}},
                      base_files={"crates/a/src/a.rs": base})
            commit(tmp, "crates/a/src/a.rs", head)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("function too long", r.stdout)

    def test_exempt_duplicate_method_does_not_steal_unchanged_match(self):
        def block(trait, n, exempt=False):
            comment = "    // 长：generated compatibility adapter\n" if exempt else ""
            return (f"impl {trait} for Foo {{\n{comment}    fn run()\n    {{\n"
                    + "        let x = 1;\n" * n + "    }\n}\n")
        decl = "struct Foo;\ntrait TraitA { fn run(); }\ntrait TraitB { fn run(); }\n"
        base = decl + block("TraitA", 10) + block("TraitB", 110)
        head = decl + block("TraitA", 110, True) + block("TraitB", 110)
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}},
                      base_files={"crates/a/src/a.rs": base})
            commit(tmp, "crates/a/src/a.rs", head)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_baseline_cap_survives_qualified_outer_identity(self):
        body = "struct Foo;\nimpl crate::Foo {\n    fn run() {\n" + "        let x = 1;\n" * 120 + "    }\n}\n"
        head = body.replace("let x = 1;", "let x = 2;", 1)
        key = "crates/a/src/a.rs::Foo.run"
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {key: 130}},
                      base_files={"crates/a/src/a.rs": body})
            commit(tmp, "crates/a/src/a.rs", head)
            commit(tmp, BASELINE, json.dumps({"files": {}, "functions": {key: 110}}))
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("名单上限 110", r.stdout)

    def test_unchanged_duplicate_method_not_flagged_when_peer_shrinks(self):
        def block(trait, n):
            return (f"impl {trait} for Foo {{\n    fn run(&self)\n    {{\n"
                    + "        let x = 1;\n" * n + "    }\n}\n")
        base = ("struct Foo;\ntrait A { fn run(&self); }\ntrait B { fn run(&self); }\n"
                + block("A", 300) + block("B", 110))
        head = ("// A was simplified.\nstruct Foo;\ntrait A { fn run(&self); }\n"
                "trait B { fn run(&self); }\n" + block("A", 110) + block("B", 110))
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}},
                      base_files={"crates/a/src/a.rs": base})
            commit(tmp, "crates/a/src/a.rs", head)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_duplicate_outer_methods_do_not_borrow_longer_old_length(self):
        def block(trait, n):
            return (f"impl {trait} for &crate::Foo {{\n    fn run()\n    {{\n"
                    + "        let x = 1;\n" * n + "    }\n}\n")
        base = block("TraitA", 120) + block("TraitB", 90)
        head = block("TraitA", 120) + block("TraitB", 110)
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}},
                      base_files={"crates/a/src/a.rs": base})
            commit(tmp, "crates/a/src/a.rs", head)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("function too long", r.stdout)
        keep_base = block("TraitA", 120) + block("TraitB", 110)
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}},
                      base_files={"crates/a/src/a.rs": keep_base})
            commit(tmp, "crates/a/src/a.rs", "// touch\n" + keep_base)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_rust_outer_keeps_underscore_referenced_types_distinct(self):
        def block(name, n):
            return (f"impl &_{name} {{\n    fn run()\n    {{\n"
                    + "        let x = 1;\n" * n + "    }\n}\n")
        base = "struct _Foo;\nstruct _Bar;\n" + block("Foo", 120) + block("Bar", 90)
        head = "struct _Foo;\nstruct _Bar;\n" + block("Foo", 120) + block("Bar", 110)
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}},
                      base_files={"crates/a/src/a.rs": base})
            commit(tmp, "crates/a/src/a.rs", head)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("function too long", r.stdout)

    def test_baseline_cap_covers_short_double_colon_alias(self):
        body = ("struct Foo;\nimpl crate::Foo {\n    fn run()\n    {\n"
                + "        let x = 1;\n" * 119 + "    }\n}\n")
        head = body.replace("let x = 1", "let x = 2", 1)
        k = "crates/a/src/a.rs::Foo::run"
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {k: 130}},
                      base_files={"crates/a/src/a.rs": body})
            commit(tmp, "crates/a/src/a.rs", head)
            commit(tmp, BASELINE, json.dumps({"files": {}, "functions": {k: 110}}))
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("名单上限 110", r.stdout)

    def test_underscore_type_before_spaced_generic_keeps_cap(self):
        cc = runpy.run_path(str(CHECK))
        self.assertEqual(cc["_rust_outer"]("impl Trait for &_Foo <u8>"), "_Foo")
        self.assertEqual(cc["_rust_outer"]("impl Trait for &_Foo <T>"), "_Foo")
        body = ("struct _Foo<T>(T);\ntrait Trait { fn run(); }\n"
                "impl Trait for &_Foo <u8> {\n    fn run()\n    {\n"
                + "    let x = 1;\n" * 119 + "    }\n}\n")
        head = body.replace("let x = 1", "let x = 2", 1)
        k = "crates/a/src/a.rs::_Foo.run"
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {k: 130}},
                      base_files={"crates/a/src/a.rs": body})
            commit(tmp, "crates/a/src/a.rs", head)
            commit(tmp, BASELINE, json.dumps({"files": {}, "functions": {k: 110}}))
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("名单上限 110", r.stdout)

    def test_cfg_rewrite_blocks_but_unchanged_peer_allowed(self):
        base = ("#[cfg(unix)]\nfn run()\n{\n" + "    let x = 2;\n" * 300 + "}\n"
                + "#[cfg(windows)]\nfn run()\n{\n" + "    let x = 1;\n" * 110 + "}\n")
        head = ("// Unix was simplified.\n#[cfg(unix)]\nfn run()\n{\n"
                + "    let x = 1;\n" * 110 + "}\n"
                + "#[cfg(windows)]\nfn run()\n{\n" + "    let x = 1;\n" * 110 + "}\n")
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}},
                      base_files={"crates/a/src/a.rs": base})
            commit(tmp, "crates/a/src/a.rs", head)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("function too long", r.stdout)
        shrink = ("// Unix was simplified.\n#[cfg(unix)]\nfn run()\n{\n"
                  + "    let x = 2;\n" * 110 + "}\n"
                  + "#[cfg(windows)]\nfn run()\n{\n" + "    let x = 1;\n" * 110 + "}\n")
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": {}},
                      base_files={"crates/a/src/a.rs": base})
            commit(tmp, "crates/a/src/a.rs", shrink)
            r = run_check(tmp)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class Issue514Checks(unittest.TestCase):
    @staticmethod
    def fn(n):
        return "fn run()\n{\n" + "    let x = 1;\n" * n + "}\n"

    @staticmethod
    def impl(header, n, pre=""):
        return f"impl {header} {{\n{pre}" + Issue514Checks.fn(n) + "}\n"

    def check(self, before, after, base=None, head=None):
        with tempfile.TemporaryDirectory() as tmp:
            make_repo(tmp, {"files": {}, "functions": base or {}},
                      base_files={"crates/a/src/a.rs": before})
            commit(tmp, "crates/a/src/a.rs", after)
            if head is not None:
                commit(tmp, BASELINE, json.dumps({"files": {}, "functions": head}))
            return run_check(tmp)

    def test_514_shrink_a_keep_b_allowed(self):
        p = "struct Foo;\n"
        r = self.check(p + self.impl("A for Foo", 300) + self.impl("B for Foo", 110),
                       "// A was simplified.\n" + p + self.impl("A for Foo", 110)
                       + self.impl("B for Foo", 110))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_514_mut_and_shared_swap_blocked(self):
        p = "struct Foo;\n"
        r = self.check(p + self.impl("TraitA for &mut Foo", 120) + self.impl("TraitA for &Foo", 90),
                       p + self.impl("TraitA for &mut Foo", 90) + self.impl("TraitA for &Foo", 110))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_514_unchanged_exempt_does_not_lend_match(self):
        base = ("#[cfg(unix)]\n// 长：platform adapter\n" + self.fn(110))
        old = base
        new = base + "#[cfg(windows)]\n" + self.fn(110)
        r = self.check(old, new)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("function too long", r.stdout)

    def test_514_newly_exempt_does_not_lend_match(self):
        base = "#[cfg(unix)]\n" + self.fn(110)
        new = ("#[cfg(unix)]\n// 长：platform adapter\n" + self.fn(110)
               + "#[cfg(windows)]\n" + self.fn(110))
        r = self.check(base, new)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("function too long", r.stdout)

    def test_514_exempt_reservation_order_cases(self):
        x = "#[cfg(unix)]\n"
        y = "#[cfg(windows)]\n"
        mark = "// 长：platform adapter\n"
        cases = (
            ("24 reason above cfg", x + self.fn(110), mark + x + self.fn(110) + y + self.fn(110), 1),
            ("25 reason plus cfg all", x + self.fn(110),
             "#[cfg(all(unix))]\n" + mark + self.fn(110) + y + self.fn(110), 1),
            ("26 one becomes exempt", x + self.fn(110) + y + self.fn(110),
             x + mark + self.fn(110) + y + self.fn(110), 0),
            ("27 copied before exempt", x + self.fn(110),
             y + self.fn(110) + x + mark + self.fn(110), 1),
            ("28 exempt moved after peers", x + self.fn(10) + y + self.fn(110),
             y + self.fn(110) + x + mark + self.fn(110), 0),
        )
        for name, before, after, rc in cases:
            with self.subTest(name=name):
                r = self.check(before, after)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)

    def test_514_cfg_impl_peer_matches_preserved(self):
        def block(attr, n, first=1):
            body = "    let x = 1;\n" * n
            if first != 1:
                body = f"    let x = {first};\n" + body[len("    let x = 1;\n"):]
            return attr + "impl Foo {\nfn run()\n{\n" + body + "}\n}\n"
        old = "struct Foo;\n" + block("#[cfg(unix)]\n", 300) + block("#[cfg(windows)]\n", 110)
        new = ("struct Foo;\n" + block("#[cfg(unix)]\n", 110)
               + block("#[cfg(windows)]\n", 110, 2))
        r = self.check(old, new)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_514_enclosing_cfg_quoted_and_first_baseline(self):
        b = lambda c, n: ("#[cfg(" + c + ")]\nimpl Foo {\nfn run()\n{\n"
                          + "    let x = 1;\n" * n + "}\n}\n")
        pairs = (("unix", "windows"), ('target_os = "linux"', 'target_os = "windows"'),
                 ('feature = "a"', 'feature = "b"'),
                 ('target_arch = "x86_64"', 'target_arch = "aarch64"'))
        for a, c in pairs:
            old = "struct Foo;\n" + b(a, 300) + b(c, 110)
            new = "struct Foo;\n" + b(a, 110) + b(c, 110).replace("let x = 1", "let x = 2", 1)
            r = self.check(old, new)
            self.assertEqual(r.returncode, 0, (a, c, r.stdout, r.stderr))
            old2 = "struct Foo;\n" + b(a, 110)
            new2 = old2 + b(c, 110)
            r = self.check(old2, new2)
            self.assertEqual(r.returncode, 1, (a, c, r.stdout, r.stderr))
            self.assertIn("function too long", r.stdout)
        x, y = "#[cfg(unix)]\n", "#[cfg(windows)]\n"
        for before, after, lim, rc in ((x + self.fn(120), x + self.fn(120) + y + self.fn(110), 150, 1),
                                       (x + self.fn(105), x + self.fn(120), 150, 0),
                                       (x + self.fn(105), x + self.fn(160), 150, 1)):
            with tempfile.TemporaryDirectory() as tmp:
                make_repo(tmp, None, base_files={"crates/a/src/a.rs": before})
                commit(tmp, "crates/a/src/a.rs", after)
                commit(tmp, BASELINE, json.dumps({"files": {}, "functions": {"crates/a/src/a.rs::run": lim}}))
                r = run_check(tmp)
                self.assertEqual(r.returncode, rc, (lim, before.count("let x"), after.count("let x"), r.stdout))

    def test_514_cfg_identity_cases(self):
        x = "#[cfg(unix)]\n"
        y = "#[cfg(windows)]\n"
        mark = "// 长：platform adapter\n"
        cases = (
            ("29 both reasons removed and windows grows",
             x + mark + self.fn(120) + y + mark + self.fn(110),
             x + self.fn(91) + y + self.fn(118), 1),
            ("30 cfg spelling only", x + self.fn(110), "#[cfg(all(unix))]\n" + self.fn(110), 0),
            ("31 swapped cfg contents", x + self.fn(120) + y + self.fn(105),
             x + self.fn(105) + y + self.fn(120), 1),
        )
        for name, before, after, rc in cases:
            with self.subTest(name=name):
                r = self.check(before, after)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)

    def test_514_exempt_growth_keeps_unchanged_allowed(self):
        p = "struct Foo;\n"
        r = self.check(p + self.impl("TraitA for Foo", 10) + self.impl("TraitB for Foo", 110),
                       p + self.impl("TraitA for Foo", 110, "// 长：generated compatibility adapter\n")
                       + self.impl("TraitB for Foo", 110))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def _baseline_case(self, header):
        p = "struct Foo;\n"
        k = "crates/a/src/a.rs::Foo.run"
        before = p + self.impl(header, 119)
        after = before.replace("let x = 1", "let x = 2", 1)
        return self.check(before, after, {k: 130}, {k: 110})

    def test_514_15_changed_owner_unchanged_body_allowed(self):
        pre = "fn send(_: &str) {}\nstruct Foo;\nstruct Bar;\n"
        s = "fn run()\n{\n" + '    send("GET");\n' * 110 + "}\n"
        r = self.check(pre + "impl Foo {\n" + s + "}\n",
                       pre + "impl Bar {\n" + s + "}\n")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_514_17_short_cfg_growth_blocked(self):
        def two(a, b):
            return ("#[cfg(unix)]\n" + self.fn(a) + "#[cfg(windows)]\n" + self.fn(b))
        r = self.check(two(120, 90), two(120, 110))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("function too long", r.stdout)

    def test_514_18_cfg_order_swap_allowed(self):
        old = "#[cfg(unix)]\n" + self.fn(120) + "#[cfg(windows)]\n" + self.fn(110)
        new = "#[cfg(windows)]\n" + self.fn(110) + "#[cfg(unix)]\n" + self.fn(120)
        r = self.check(old, new)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_514_19_exempt_does_not_consume_peer_match(self):
        old = "#[cfg(unix)]\n" + self.fn(10) + "#[cfg(windows)]\n" + self.fn(110)
        new = ("#[cfg(unix)]\n// 长：generated compatibility adapter\n" + self.fn(110)
               + "#[cfg(windows)]\n" + self.fn(110))
        r = self.check(old, new)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_514_20_moved_multiline_literal_whitespace_blocked(self):
        def raw(pad, header):
            lines = ["fn run()", "{", '  let s = r#"hello', 'world"#;']
            lines += ["  let x = 1;"] * 106 + ["}"]
            return ("struct Foo;\nstruct Bar;\n" + header + " {\n"
                    + "".join(pad + line + "\n" for line in lines) + "}\n")
        r = self.check(raw("  ", "impl Foo"), raw("    ", "impl Bar"))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("function too long", r.stdout)

    def test_514_21_cfg_peer_growth_without_reason_blocked(self):
        old = "#[cfg(unix)]\n" + self.fn(10) + "#[cfg(windows)]\n" + self.fn(110)
        new = "#[cfg(unix)]\n" + self.fn(110) + "#[cfg(windows)]\n" + self.fn(110)
        r = self.check(old, new)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("function too long", r.stdout)

    def test_514_baseline_cap_crate_path(self):
        r = self._baseline_case("crate::Foo")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("名单上限 110", r.stdout)

    def test_514_baseline_cap_self_path(self):
        r = self._baseline_case("self::Foo")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("名单上限 110", r.stdout)

    def test_514_baseline_cap_a_path(self):
        r = self._baseline_case("a::Foo")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("名单上限 110", r.stdout)

    def test_514_plain_to_crate_path_cap(self):
        p = "struct Foo;\n"
        k = "crates/a/src/a.rs::Foo.run"
        r = self.check(p + self.impl("Foo", 119), p + self.impl("crate::Foo", 119), {k: 130}, {k: 110})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("名单上限 110", r.stdout)

    def test_514_move_function_a_to_b_allowed(self):
        p = "struct Foo;\n"
        r = self.check(p + self.impl("A for Foo", 110) + "impl B for Foo {\n}\n",
                       p + "impl A for Foo {\n}\n" + self.impl("B for Foo", 110))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_514_duplicate_function_copy_blocked(self):
        p = "struct Foo;\n"
        r = self.check(p + self.impl("A for Foo", 110) + "impl B for Foo {\n}\n",
                       p + self.impl("A for Foo", 110) + self.impl("B for Foo", 110))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)

    def test_514_rewrite_whole_body_blocked(self):
        p = "struct Foo;\n"
        before = p + self.impl("Foo", 112)
        body = "".join(f'    call_{i}(alpha[{i}], "q{i}").unwrap_or_default();\n'
                       for i in range(110))
        after = p + "impl Foo {\nfn run()\n{\n" + body + "}\n}\n"
        r = self.check(before, after)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("function too long", r.stdout)

    def test_514_changed_line_same_length_allowed(self):
        p = "struct Foo;\n"
        before = p + self.impl("Foo", 112)
        after = before.replace("let x = 1", "let x = 2", 1)
        r = self.check(before, after)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_514_13_cfg_peer_both_valid_matches_allowed(self):
        u = "#[cfg(unix)]\n" + self.fn(300)
        w = "#[cfg(windows)]\n" + self.fn(110)
        hu = "#[cfg(unix)]\n" + self.fn(110)
        hw = "#[cfg(windows)]\n" + self.fn(110).replace("let x = 1", "let x = 2", 1)
        r = self.check(u + w, hu + hw)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_514_14_changed_owner_literal_rewrite_blocked(self):
        pre = "fn send(_: &str) {}\nstruct Foo;\nstruct Bar;\n"
        f = lambda own, lit: (f"impl {own}\n{{\nfn run()\n{{\n"
                              + f'    send("{lit}");\n' * 110 + "}\n}\n")
        r = self.check(pre + f("Foo", "GET"), pre + f("Bar", "PUT"))
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("function too long", r.stdout)

    def test_514_16_competing_baseline_aliases_take_min(self):
        p = "struct Foo;\n"
        k = "crates/a/src/a.rs::"
        before = p + self.impl("crate::Foo", 117)
        after = before.replace("let x = 1", "let x = 2", 1)
        r = self.check(before, after, {k + "Foo.run": 130, k + "crate::Foo.run": 110})
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("名单上限 110", r.stdout)


if __name__ == "__main__":
    unittest.main()
