"""#491：跨行 cfg 护栏与 spec_include 围栏长度。"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
CHECK_RAILS = ROOT / "tools" / "check_rails.sh"
SPEC_INCLUDE = ROOT / "tools" / "spec_include.py"

FAKE_CARGO = """#!/bin/sh
case "$1" in
  tree)
    case "$*" in
      *"-p agent-kernel"*) echo "agent-kernel v0.1.0" ;;
    esac
    exit 0 ;;
esac
exit 0
"""


def make_rails_repo(tmp):
    root = pathlib.Path(tmp)
    (root / "tools").mkdir()
    shutil.copy(CHECK_RAILS, root / "tools" / "check_rails.sh")
    (root / "crates" / "a" / "src").mkdir(parents=True)
    (root / "crates" / "agent-kernel" / "src").mkdir(parents=True)
    (root / "crates" / "agent-kernel" / "deps.allow").write_text("", encoding="utf-8")
    bindir = root / "bin"
    bindir.mkdir()
    cargo = bindir / "cargo"
    cargo.write_text(FAKE_CARGO, encoding="utf-8")
    cargo.chmod(0o755)
    return root, bindir


def _clean_env():
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def run_rails(tmp, files, env_extra=None):
    root, bindir = make_rails_repo(tmp)
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(text, bytes):
            p.write_bytes(text)
        else:
            p.write_text(text, encoding="utf-8")
    env = _clean_env()
    env["PATH"] = str(bindir) + os.pathsep + env.get("PATH", "")
    if env_extra:
        env.update(env_extra)
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, env=env)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True, env=env)
    return subprocess.run(["sh", "tools/check_rails.sh"], cwd=root, env=env,
                          capture_output=True, text=True, timeout=120)


def make_spec_repo(tmp, source, existing_doc=None):
    root = pathlib.Path(tmp)
    (root / "tools").mkdir()
    shutil.copy(SPEC_INCLUDE, root / "tools" / "spec_include.py")
    (root / "docs" / "04-spec").mkdir(parents=True)
    (root / "docs" / "04-spec" / "doc.md").write_text(
        existing_doc if existing_doc is not None else "<!-- include: note.md -->\n",
        encoding="utf-8")
    (root / "note.md").write_text(source, encoding="utf-8")
    return root


class RailsCrossLineChecks(unittest.TestCase):
    def test_os_only_catches_multiline_cfg_and_cfg_attr(self):
        bad = {
            "multiline-cfg": "#[cfg(\n    windows\n)]\nfn f() {}\n",
            "cargo-fmt-all-any": (
                "#[cfg(all(\n    any(target_arch = \"x86_64\", target_arch = \"aarch64\"),\n"
                "    target_os = \"macos\"\n))]\nfn f() {}\n"),
            "multiline-cfg-attr": (
                "#[cfg_attr(\n    target_os = \"macos\",\n    allow(dead_code)\n)]\n"
                "fn f() {}\n"),
            "line-comment-between": (
                "#[cfg(\n    // note\n    all(unix, feature = \"x\")\n)]\nfn f() {}\n"),
            "block-comment-between": (
                "#[cfg(\n    /* note */\n    all(unix, feature = \"x\")\n)]\nfn f() {}\n"),
            "cfg-macro": "fn f() { let _ = cfg!(\n    windows\n); }\n",
            "nested-cfg-in-cfg-attr": (
                "#[cfg_attr(\n    feature = \"x\",\n    cfg(\n        windows\n    )\n)]\n"
                "fn f() {}\n"),
        }
        for name, body in bad.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                r = run_rails(tmp, {"crates/a/src/lib.rs": body})
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("violation [os-only]", r.stdout)
                self.assertIn("crates/a/src/lib.rs:", r.stdout)

    def test_os_only_good_samples_pass_and_keep_single_line_rule(self):
        good = {
            "crates/a/src/lib.rs": (
                "const S: &str = \"cfg(\nwindows)\";\n"
                "const R: &str = r#\"cfg(\nwindows)\"#;\n"
                "/* cfg(\nwindows) */\n"
                "// cfg(\n// windows)\n"
                "#[cfg(\n    feature = \"windows\"\n)]\n"
                "fn f() {}\n"),
            "crates/a/src/os.rs": "#[cfg(\n    windows\n)]\nfn p() {}\n",
            "crates/a/src/os_extra.rs": "#[cfg(\n    windows\n)]\nfn q() {}\n",
            "crates/a/src/not_cfg.rs": (
                "fn cfg(flag: bool) -> bool { flag }\n"
                "fn call() {\n    let windows = true;\n    cfg(\n        windows\n    );\n}\n"),
        }
        with tempfile.TemporaryDirectory() as tmp:
            r = run_rails(tmp, good)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            r = run_rails(tmp, {"crates/a/src/lib.rs": "#[cfg(windows)]\nfn f() {}\n"})
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("violation [os-only]", r.stdout)

    def test_no_cfg_test_catches_multiline_cfg_and_cfg_attr(self):
        bad = {
            "multiline-cfg": "#[cfg(\n    test\n)]\nmod t {}\n",
            "cargo-fmt-all": (
                "#[cfg(all(\n    test,\n    feature = \"testkit\"\n))]\nmod t {}\n"),
            "multiline-cfg-attr": (
                "#[cfg_attr(\n    not(test),\n    allow(dead_code)\n)]\nfn f() {}\n"),
            "nested-cfg-in-cfg-attr": (
                "#[cfg_attr(\n    feature = \"x\",\n    cfg(\n        test\n    )\n)]\n"
                "fn f() {}\n"),
        }
        for name, body in bad.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                r = run_rails(tmp, {"crates/a/src/lib.rs": body})
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("violation [no-cfg-test]", r.stdout)
                self.assertIn("crates/a/src/lib.rs:", r.stdout)

    def test_no_cfg_test_good_samples_pass_and_keep_single_line_rule(self):
        good = (
            "#[cfg(\n    feature = \"testkit\"\n)]\n"
            "#[cfg(\n    feature = \"test\"\n)]\n"
            "#![cfg_attr(\n    feature = \"doctests\",\n    doc(test(no_crate_inject))\n)]\n"
            "const S: &str = \"cfg(\ntest)\";\n"
            "// cfg(\n// test)\n"
            "fn cfg(flag: bool) -> bool { flag }\n"
            "fn call() {\n    let test = true;\n    cfg(\n        test\n    );\n}\n")
        with tempfile.TemporaryDirectory() as tmp:
            r = run_rails(tmp, {"crates/a/src/lib.rs": good})
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            r = run_rails(tmp, {"crates/a/src/lib.rs": "#[cfg(test)]\nmod t {}\n"})
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("violation [no-cfg-test]", r.stdout)


class SpecIncludeFenceChecks(unittest.TestCase):
    def test_fence_is_longer_than_longest_backtick_run(self):
        for count in (4, 5):
            with self.subTest(count=count), tempfile.TemporaryDirectory() as tmp:
                body = "before\n" + "`" * count + "\nafter\n"
                root = make_spec_repo(tmp, body)
                script = root / "tools" / "spec_include.py"
                r = subprocess.run([sys.executable, "-I", str(script)], cwd=root,
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                doc = (root / "docs" / "04-spec" / "doc.md").read_text(encoding="utf-8")
                fence = "`" * (count + 1)
                self.assertIn(fence + "markdown\n", doc)
                self.assertIn("\n" + fence + "\n", doc)
                r = subprocess.run([sys.executable, "-I", str(script), "--check"], cwd=root,
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                r = subprocess.run([sys.executable, "-I", str(script)], cwd=root,
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(
                    (root / "docs" / "04-spec" / "doc.md").read_text(encoding="utf-8"), doc)

    def test_rewrites_keeps_adjacent_code_block_after_closing_fence(self):
        with tempfile.TemporaryDirectory() as tmp:
            old_doc = (
                "# t\n"
                "<!-- include: note.md -->\n"
                "```\n"
                "old\n"
                "```\n"
                "```rust\n"
                "fn a() {}\n"
                "```\n"
                "尾\n")
            root = make_spec_repo(tmp, "new\n", existing_doc=old_doc)
            script = root / "tools" / "spec_include.py"
            r = subprocess.run([sys.executable, "-I", str(script)], cwd=root,
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            doc = (root / "docs" / "04-spec" / "doc.md").read_text(encoding="utf-8")
            self.assertEqual(
                doc,
                "# t\n<!-- include: note.md -->\n```markdown\nnew\n```\n"
                "```rust\nfn a() {}\n```\n尾\n")
            r = subprocess.run([sys.executable, "-I", str(script), "--check"], cwd=root,
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class TailRails491Checks(unittest.TestCase):
    def test_os_only_catches_raw_ident_cfg_multiline(self):
        bad = {
            "r-cfg": "#[r#cfg(\n    windows\n)]\nfn f() {}\n",
            "r-cfg-attr": ("#[r#cfg_attr(\n    target_os = \"macos\",\n    allow(dead_code)\n)]\n"
                           "fn f() {}\n"),
        }
        for name, body in bad.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                r = run_rails(tmp, {"crates/a/src/lib.rs": body})
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("violation [os-only]", r.stdout)
        with tempfile.TemporaryDirectory() as tmp:
            r = run_rails(tmp, {"crates/a/src/lib.rs":
                                "#[r#cfg(\n    feature = \"ok\"\n)]\nfn f() {}\n"})
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_no_cfg_test_catches_raw_ident_cfg_multiline(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = run_rails(tmp, {"crates/a/src/lib.rs":
                                "#[r#cfg(\n    test\n)]\nmod t {}\n"})
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("violation [no-cfg-test]", r.stdout)

    def test_closing_fence_with_four_spaces_does_not_close_include_block(self):
        old_doc = (
            "<!-- include: note.md -->\n"
            "```\n"
            "old\n"
            "    ```\n"
            "still old\n"
            "```\n"
            "after\n")
        with tempfile.TemporaryDirectory() as tmp:
            root = make_spec_repo(tmp, "new\n", existing_doc=old_doc)
            script = root / "tools" / "spec_include.py"
            r = subprocess.run([sys.executable, "-I", str(script)], cwd=root,
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            doc = (root / "docs" / "04-spec" / "doc.md").read_text(encoding="utf-8")
            self.assertEqual(doc, "<!-- include: note.md -->\n```markdown\nnew\n```\nafter\n")


class Rail12FakeAssertChecks(unittest.TestCase):
    def test_fake_assert_macro_and_alias_are_rejected(self):
        bad = {
            "crates/a/src/lib.rs": "macro_rules! assert_eq { ($($t:tt)*) => {} }\n",
            "tests/x.rs": "macro_rules !\n  r#panic { ($($t:tt)*) => {} }\n",
            "evals/y.rs": "use crate::x::assert as r#assert_ne;\n",
            "tests/raw_as.rs": "use r#as as assert_eq;\n",
        }
        for rel, body in bad.items():
            with self.subTest(rel=rel), tempfile.TemporaryDirectory() as tmp:
                r = run_rails(tmp, {rel: body})
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("violation [no-fake-assert]", r.stdout)
                self.assertIn(rel + ":", r.stdout)

    def test_comments_strings_and_suffixed_assert_macros_are_allowed(self):
        good = (
            "// macro_rules! assert { ($($t:tt)*) => {} }\n"
            "const S: &str = \"use x as assert_eq;\";\n"
            "macro_rules! assert_sorted { ($($t:tt)*) => {} }\n"
            "macro_rules! assert_eqé { ($($t:tt)*) => {} }\n"
            "use crate::x::assert_ok as assert_sorted_ok;\n")
        with tempfile.TemporaryDirectory() as tmp:
            r = run_rails(tmp, {"tests/x.rs": good})
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class NoSecretsRailsChecks(unittest.TestCase):
    def test_each_format_blocks(self):
        cases = {
            "sk-ant": "sk-" + "ant-" + "A" * 24,
            "sk-proj": "sk-" + "proj-" + "B" * 24,
            "sk-hex": "sk-" + "0123456789abcdef" * 2,
            "ghp": "ghp_" + "C" * 36,
            "gho": "gho_" + "D" * 36,
            "ghs": "ghs_" + "E" * 36,
            "github_pat": "github_pat_" + "F" * 24,
            "AKIA": "AKIA" + "ABCDEFGHIJKLMNOP",
            "AIza": "AIza" + "G" * 35,
            "xox": "xoxb-" + "H" * 24,
            "pem": "-----BEGIN " + "RSA " + "PRIVATE KEY-----",
        }
        for name, value in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                r = run_rails(tmp, {"notes/leak.txt": "key = " + value + "\n"})
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("violation [no-secrets]", r.stdout)
                self.assertIn("notes/leak.txt:", r.stdout)
                self.assertNotIn(value, r.stdout + r.stderr)

    def test_short_examples_pass(self):
        short = "\n".join([
            "sk-ant-test",
            "sk-proj-test",
            "sk-" + "a" * 31,
            "ghp_short",
            "gho_short",
            "ghs_short",
            "github_pat_short",
            "AKIA123",
            "AIzaShort",
            "xoxb-short",
            "-----BEGIN " + "PRIVATE",
        ])
        with tempfile.TemporaryDirectory() as tmp:
            r = run_rails(tmp, {"notes/readme.txt": short + "\n"})
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


    def test_binary_tracked_file_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            value = "sk-" + "ant-" + "A" * 24
            r = run_rails(tmp, {"notes/blob.bin": "\x00key = " + value + "\n"})
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("violation [no-secrets]", r.stdout)
            self.assertIn("notes/blob.bin:", r.stdout)
            self.assertNotIn(value, r.stdout + r.stderr)

    def test_credential_in_filename_is_redacted(self):
        with tempfile.TemporaryDirectory() as tmp:
            value = "sk-" + "ant-" + "A" * 24
            r = run_rails(tmp, {"notes/" + value + ".txt": "key = " + value + "\n"})
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("violation [no-secrets]", r.stdout)
            self.assertNotIn(value, r.stdout + r.stderr)

    def test_two_credentials_in_filename_are_redacted(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = "sk-" + "ant-" + "A" * 24
            b = "sk-" + "ant-" + "B" * 24
            r = run_rails(tmp, {"notes/" + a + "/" + b + ".txt": "key = " + a + "\n"})
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("violation [no-secrets]", r.stdout)
            self.assertNotIn(a, r.stdout + r.stderr)
            self.assertNotIn(b, r.stdout + r.stderr)

    def test_bad_utf8_file_blocks_under_utf8_locale(self):
        with tempfile.TemporaryDirectory() as tmp:
            value = "sk-" + "ant-" + "A" * 24
            data = b"\xff\xfe k=" + value.encode("ascii") + b"\n"
            r = run_rails(tmp, {"notes/bad.txt": data}, {"LC_ALL": "en_US.UTF-8"})
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("violation [no-secrets]", r.stdout)
            self.assertNotIn(value, r.stdout + r.stderr)


class RailsFixtureGitIsolationChecks(unittest.TestCase):
    def test_fixture_does_not_touch_caller_repo(self):
        with tempfile.TemporaryDirectory() as ctmp, tempfile.TemporaryDirectory() as ftmp:
            caller = pathlib.Path(ctmp)
            g = ["git", "-c", "user.name=t", "-c", "user.email=t@t"]
            env = _clean_env()
            subprocess.run(g + ["init", "-q", "-b", "main"], cwd=caller, check=True, env=env)
            (caller / "keep.txt").write_text("keep\n", encoding="utf-8")
            subprocess.run(g + ["add", "keep.txt"], cwd=caller, check=True, env=env)
            subprocess.run(g + ["commit", "-qm", "base"], cwd=caller, check=True, env=env)
            saved = {k: os.environ.get(k) for k in ("GIT_DIR", "GIT_INDEX_FILE")}
            os.environ["GIT_DIR"] = str(caller / ".git")
            os.environ["GIT_INDEX_FILE"] = str(caller / ".git" / "index")
            try:
                r = run_rails(ftmp, {"crates/a/src/lib.rs":
                                     "#[cfg(feature = \"testkit\")]\nfn f() {}\n"})
            finally:
                for k, v in saved.items():
                    if v is None:
                        os.environ.pop(k, None)
                    else:
                        os.environ[k] = v
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            out = subprocess.run(["git", "ls-files"], cwd=caller, capture_output=True,
                                 text=True, env=env)
            self.assertEqual(out.stdout.splitlines(), ["keep.txt"])


if __name__ == "__main__":
    unittest.main()
