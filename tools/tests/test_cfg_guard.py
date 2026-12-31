"""#524 第 3 条：只改 Cargo.toml / nextest.toml 关老测试的 4 种写法。"""
import pathlib
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
CHECK = ROOT / "tools" / "check_paths.py"
GIT = ["-c", "user.name=t", "-c", "user.email=t@example.com"]
CARGO = ('[package]\nname = "demo"\nversion = "0.1.0"\nedition = "2021"\n'
         '\n[[test]]\nname = "old"\npath = "tests/old.rs"\n')
NEXTEST = '[profile.default]\nfail-fast = false\ndefault-filter = "test(old)"\n'


def _run(base, changed):
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        for rel, text in base.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        subprocess.run(["git", *GIT, "init", "-q", "-b", "main"], cwd=root, check=True)
        subprocess.run(["git", *GIT, "add", "."], cwd=root, check=True)
        subprocess.run(["git", *GIT, "commit", "-qm", "base"], cwd=root, check=True)
        subprocess.run(["git", *GIT, "checkout", "-qb", "change"], cwd=root, check=True)
        for rel, text in changed.items():
            p = root / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text, encoding="utf-8")
        subprocess.run(["git", *GIT, "add", "-A"], cwd=root, check=True)
        subprocess.run(["git", *GIT, "commit", "-qm", "head"], cwd=root, check=True)
        r = subprocess.run([sys.executable, "-I", str(CHECK), "--no-card", "--base", "main",
                            "--head", "change", "--root", str(root)],
                           capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr


class CfgGuardChecks(unittest.TestCase):
    def bad(self, base, changed, what):
        rc, out = _run(base, changed)
        self.assertEqual(rc, 1, what + "\n" + out)
        self.assertIn("disabling tests is not allowed", out, what)

    def good(self, base, changed, what):
        rc, out = _run(base, changed)
        self.assertEqual(rc, 0, what + "\n" + out)

    def test_remove_test_target_blocks(self):
        cargo = {"Cargo.toml": CARGO}
        self.bad(cargo, {"Cargo.toml": CARGO.split("\n[[test]]")[0] + "\n"}, "remove [[test]]")

    def test_harness_false_blocks(self):
        cargo = {"Cargo.toml": CARGO}
        self.bad(cargo, {"Cargo.toml": CARGO + "harness = false\n"}, "harness false")

    def test_nextest_filterset_blocks(self):
        nextest = {".config/nextest.toml": NEXTEST}
        self.bad(nextest, {".config/nextest.toml": NEXTEST + 'filterset = "all()"\n'},
                 "filterset")

    def test_nextest_retries_blocks(self):
        nextest = {".config/nextest.toml": NEXTEST}
        self.bad(nextest, {".config/nextest.toml": NEXTEST + "retries = 3\n"}, "retries")

    def test_new_test_required_features_blocks(self):
        cargo = {"Cargo.toml": CARGO}
        self.bad(cargo, {"Cargo.toml": CARGO + '\n[[test]]\nname = "new"\npath = "tests/new.rs"\n'
                         'required-features = ["foo"]\n'}, "new [[test]] required-features")

    def test_new_bin_required_features_blocks(self):
        cargo = {"Cargo.toml": CARGO}
        self.bad(cargo, {"Cargo.toml": CARGO + '\n[[bin]]\nname = "x"\n'
                         'required-features = ["foo"]\n'}, "new [[bin]] required-features")

    def test_new_example_required_features_blocks(self):
        cargo = {"Cargo.toml": CARGO}
        self.bad(cargo, {"Cargo.toml": CARGO + '\n[[example]]\nname = "x"\n'
                         'required-features = ["foo"]\n'}, "new [[example]] required-features")

    def test_new_bench_required_features_blocks(self):
        cargo = {"Cargo.toml": CARGO}
        self.bad(cargo, {"Cargo.toml": CARGO + '\n[[bench]]\nname = "x"\n'
                         'required-features = ["foo"]\n'}, "new [[bench]] required-features")

    def test_new_test_harness_false_blocks(self):
        cargo = {"Cargo.toml": CARGO}
        self.bad(cargo, {"Cargo.toml": CARGO + '\n[[test]]\nname = "new"\npath = "tests/new.rs"\n'
                         'harness = false\n'}, "new [[test]] harness false")

    def test_autotests_false_in_test_target_blocks(self):
        cargo = {"Cargo.toml": CARGO}
        self.bad(cargo, {"Cargo.toml": CARGO + "autotests = false\n"}, "autotests")

    def test_package_autotests_false_blocks(self):
        cargo = {"Cargo.toml": CARGO}
        head = CARGO.replace('edition = "2021"\n', 'edition = "2021"\nautotests = false\n')
        rc, out = _run(cargo, {"Cargo.toml": head})
        self.assertEqual(rc, 1, out)
        self.assertIn("disabling tests is not allowed", out)
        self.assertIn("package.autotests = false", out)

    def test_test_false_blocks(self):
        cargo = {"Cargo.toml": CARGO}
        self.bad(cargo, {"Cargo.toml": CARGO + "test = false\n"}, "test false")

    def test_required_features_blocks(self):
        cargo = {"Cargo.toml": CARGO}
        self.bad(cargo, {"Cargo.toml": CARGO + 'required-features = ["foo"]\n'},
                 "required-features")

    def test_nextest_default_filter_change_blocks(self):
        nextest = {".config/nextest.toml": NEXTEST}
        self.bad(nextest,
                 {".config/nextest.toml": NEXTEST.replace("test(old)", "test(new)")},
                 "default-filter change")

    def test_unreadable_toml_blocks(self):
        cargo = {"Cargo.toml": CARGO}
        self.bad(cargo, {"Cargo.toml": "[package\n"}, "unreadable toml")

    def test_reordering_named_targets_keeps_false_setting(self):
        base = ('[package]\nname = "demo"\nversion = "0.1.0"\n[[bin]]\nname = "a"\n'
                'test = false\n[[bin]]\nname = "b"\n')
        head = ('[package]\nname = "demo"\nversion = "0.1.0"\n[[bin]]\nname = "b"\n'
                '[[bin]]\nname = "a"\ntest = false\n')
        self.good({"Cargo.toml": base}, {"Cargo.toml": head}, "reorder bins")

    def test_add_dependency_allowed(self):
        self.good({"Cargo.toml": CARGO},
                  {"Cargo.toml": CARGO + '\n[dependencies]\nserde = "1"\n'}, "add dependency")

    def test_add_test_target_allowed(self):
        self.good({"Cargo.toml": CARGO},
                  {"Cargo.toml": CARGO + '\n[[test]]\nname = "new"\npath = "tests/new.rs"\n'},
                  "add [[test]]")

    def test_comment_allowed(self):
        self.good({"Cargo.toml": CARGO},
                  {"Cargo.toml": CARGO + '\n[dependencies]\n# comment\nserde = "1"\n'},
                  "comment")

    def test_testkit_feature_allowed(self):
        self.good({"Cargo.toml": CARGO},
                  {"Cargo.toml": CARGO + 'required-features = ["testkit"]\n'},
                  "testkit feature")

    def test_new_testkit_target_allowed(self):
        self.good({"Cargo.toml": CARGO},
                  {"Cargo.toml": CARGO + '\n[[test]]\nname = "new"\npath = "tests/new.rs"\n'
                   'required-features = ["testkit"]\n'}, "new testkit [[test]]")

    def test_nextest_comment_allowed(self):
        self.good({".config/nextest.toml": NEXTEST},
                  {".config/nextest.toml": "# comment\n" + NEXTEST}, "nextest comment")


if __name__ == "__main__":
    unittest.main()
