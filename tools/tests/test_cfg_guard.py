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

    def test_new_four_disabling_spellings_block(self):
        cargo = {"Cargo.toml": CARGO}
        self.bad(cargo, {"Cargo.toml": CARGO.split("\n[[test]]")[0] + "\n"}, "remove [[test]]")
        self.bad(cargo, {"Cargo.toml": CARGO + "harness = false\n"}, "harness false")
        nextest = {".config/nextest.toml": NEXTEST}
        self.bad(nextest, {".config/nextest.toml": NEXTEST + 'filterset = "all()"\n'},
                 "filterset")
        self.bad(nextest, {".config/nextest.toml": NEXTEST + "retries = 3\n"}, "retries")

    def test_required_features_and_harness_on_new_targets_block(self):
        cargo = {"Cargo.toml": CARGO}
        self.bad(cargo, {"Cargo.toml": CARGO + '\n[[test]]\nname = "new"\npath = "tests/new.rs"\n'
                         'required-features = ["foo"]\n'}, "new [[test]] required-features")
        for kind in ("bin", "example", "bench"):
            self.bad(cargo, {"Cargo.toml": CARGO + f'\n[[{kind}]]\nname = "x"\n'
                             'required-features = ["foo"]\n'}, f"new [[{kind}]] required-features")
        self.bad(cargo, {"Cargo.toml": CARGO + '\n[[test]]\nname = "new"\npath = "tests/new.rs"\n'
                         'harness = false\n'}, "new [[test]] harness false")

    def test_old_three_blocking_rules_still_block(self):
        cargo = {"Cargo.toml": CARGO}
        self.bad(cargo, {"Cargo.toml": CARGO + "autotests = false\n"}, "autotests")
        self.bad(cargo, {"Cargo.toml": CARGO + "test = false\n"}, "test false")
        self.bad(cargo, {"Cargo.toml": CARGO + 'required-features = ["foo"]\n'},
                 "required-features")
        self.bad({".config/nextest.toml": NEXTEST},
                 {".config/nextest.toml": NEXTEST.replace("test(old)", "test(new)")},
                 "default-filter change")
        self.bad({"Cargo.toml": CARGO}, {"Cargo.toml": "[package\n"}, "unreadable toml")

    def test_reordering_named_targets_keeps_false_setting(self):
        base = ('[package]\nname = "demo"\nversion = "0.1.0"\n[[bin]]\nname = "a"\n'
                'test = false\n[[bin]]\nname = "b"\n')
        head = ('[package]\nname = "demo"\nversion = "0.1.0"\n[[bin]]\nname = "b"\n'
                '[[bin]]\nname = "a"\ntest = false\n')
        self.good({"Cargo.toml": base}, {"Cargo.toml": head}, "reorder bins")

    def test_allowed_controls(self):
        self.good({"Cargo.toml": CARGO},
                  {"Cargo.toml": CARGO + '\n[dependencies]\nserde = "1"\n'}, "add dependency")
        self.good({"Cargo.toml": CARGO},
                  {"Cargo.toml": CARGO + '\n[[test]]\nname = "new"\npath = "tests/new.rs"\n'},
                  "add [[test]]")
        self.good({"Cargo.toml": CARGO},
                  {"Cargo.toml": CARGO + '\n[dependencies]\n# comment\nserde = "1"\n'},
                  "comment")
        self.good({"Cargo.toml": CARGO},
                  {"Cargo.toml": CARGO + 'required-features = ["testkit"]\n'},
                  "testkit feature")
        self.good({"Cargo.toml": CARGO},
                  {"Cargo.toml": CARGO + '\n[[test]]\nname = "new"\npath = "tests/new.rs"\n'
                   'required-features = ["testkit"]\n'}, "new testkit [[test]]")
        self.good({".config/nextest.toml": NEXTEST},
                  {".config/nextest.toml": "# comment\n" + NEXTEST}, "nextest comment")


if __name__ == "__main__":
    unittest.main()
