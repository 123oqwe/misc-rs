"""bootstrap.py --catalog 自测：仓库卡文件用新名，删一张卡要红。"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent


def run_catalog(root):
    code = ("import runpy,sys; p=sys.argv[1]; "
            "m=runpy.run_path(p+'/docs/proposals/p15/bootstrap.py'); m['catalog']()")
    return subprocess.run([sys.executable, "-I", "-c", code, str(root)],
                          cwd=root, capture_output=True, text=True)


class CatalogBootstrapTests(unittest.TestCase):
    def test_catalog_reads_renamed_card_files(self):
        r = run_catalog(ROOT)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with tempfile.TemporaryDirectory() as tmp:
            dst = pathlib.Path(tmp) / "repo"
            shutil.copytree(ROOT, dst, ignore=shutil.ignore_patterns(
                ".git", "target", ".pi", "__pycache__", "*.pyc"))
            ok = run_catalog(dst)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
            card = sorted((dst / "docs/tasks").glob("p15-*.json"))[0]
            card.unlink()
            r = run_catalog(dst)
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("模块卡清单不完整", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
