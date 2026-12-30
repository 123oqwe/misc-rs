import contextlib
import copy
import ctypes
import io
import os
import pathlib
import runpy
import sys
import types
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
AUDIT = ROOT / "evals" / "audit.py"
BOX = ROOT / "tools" / "trial" / "box" / "run.sh"


def load_audit():
    return runpy.run_path(str(AUDIT))


def valid_records():
    rows = []
    for session, call, attempt, seq, ident in (
        ("A", "cA", 1, 1, "q1"),
        ("B", "cB", 1, 1, "q2"),
        ("A", "cA", 2, 2, "q3"),
        ("B", "cB", 2, 2, "q4"),
    ):
        rows.append({"kind": "sent", "session": session, "call": call,
                     "try": attempt, "seq": seq, "id": ident})
        rows.append({"kind": "received", "session": session, "call": call,
                     "try": attempt, "seq": seq, "id": ident})
    return rows


class AuditLeftChecks(unittest.TestCase):
    def test_validate_aud11_requires_all_five_fields(self):
        mod = load_audit()
        validate = mod["validate_aud11"]
        for key in ("session", "call", "try", "seq", "id"):
            for side in ("both", "sent", "received"):
                with self.subTest(missing=key, side=side):
                    rows = valid_records()
                    if side in ("both", "sent"):
                        rows[0].pop(key)
                    if side in ("both", "received"):
                        rows[1].pop(key)
                    ok, why = validate(rows)
                    self.assertFalse(ok)
                    self.assertEqual(why, f"missing {key}")

    def test_validate_aud11_checks_types_and_never_crashes(self):
        mod = load_audit()
        validate = mod["validate_aud11"]
        cases = (
            ("session", 7, "session is not a string"),
            ("call", [], "call is not a string"),
            ("id", [1], "id is not a string"),
            ("try", "1", "try is not an integer"),
            ("try", True, "try is not an integer"),
            ("seq", "1", "seq is not an integer"),
            ("seq", False, "seq is not an integer"),
            ("session", "", "missing session"),
            ("call", "  ", "missing call"),
            ("id", "", "missing id"),
        )
        for key, bad, want in cases:
            with self.subTest(key=key, bad=bad):
                rows = valid_records()
                rows[0][key] = bad
                rows[1][key] = bad
                ok, why = validate(rows)
                self.assertFalse(ok)
                self.assertEqual(why, want)
        rows = valid_records()
        ok, why = validate(rows)
        self.assertTrue(ok, why)

    def test_validate_aud11_existing_selftest_samples(self):
        mod = load_audit()
        validate = mod["validate_aud11"]
        valid = valid_records()
        ok, why = validate(valid)
        self.assertTrue(ok, why)
        mixed = copy.deepcopy(valid)
        mixed[3]["session"] = "A"
        ok, why = validate(mixed)
        self.assertFalse(ok)
        self.assertIn("session", why)
        missing = copy.deepcopy(valid)
        missing[1]["id"] = ""
        ok, why = validate(missing)
        self.assertFalse(ok)
        self.assertEqual(why, "missing id")
        reused = copy.deepcopy(valid)
        reused[4]["id"] = "q1"
        ok, why = validate(reused)
        self.assertFalse(ok)
        self.assertEqual(why, "reused id q1")

    def test_box_seccomp_picks_arch_and_rejects_unknown(self):
        box = BOX.read_text(encoding="utf-8")
        marker = 'cat > "$TRIAL/seccomp_exec.py" <<\'PY\'\n'
        start = box.index(marker) + len(marker)
        code = box[start:box.index("\nPY\n", start)]

        def run_arch(arch):
            ns = {"__name__": "seccomp_under_test"}
            orig_uname = getattr(os, "uname", None)
            orig_cdll, orig_execvp = ctypes.CDLL, os.execvp

            class Lib:
                def prctl(self, *args):
                    return 0

            orig_argv = sys.argv
            os.uname = lambda: types.SimpleNamespace(machine=arch)
            ctypes.CDLL = lambda *a, **k: Lib()
            os.execvp = lambda *a: None
            sys.argv = ["seccomp_exec.py", "true"]
            err = io.StringIO()
            try:
                with contextlib.redirect_stderr(err):
                    exec(compile(code, "seccomp_exec.py", "exec"), ns)
            except SystemExit as exc:
                return ns, exc.code, err.getvalue()
            finally:
                if orig_uname is None:
                    delattr(os, "uname")
                else:
                    os.uname = orig_uname
                ctypes.CDLL = orig_cdll
                os.execvp = orig_execvp
                sys.argv = orig_argv
            return ns, None, err.getvalue()

        ns, rc, _err = run_arch("x86_64")
        self.assertIsNone(rc)
        self.assertEqual((ns["nr_socket"], ns["nr_pair"]), (41, 53))
        ns, rc, _err = run_arch("aarch64")
        self.assertIsNone(rc)
        self.assertEqual((ns["nr_socket"], ns["nr_pair"]), (198, 199))
        _ns, rc, err = run_arch("riscv64")
        self.assertEqual(rc, 113)
        self.assertIn("不认识", err)
        self.assertLessEqual(len(box.splitlines()), 868)


if __name__ == "__main__":
    unittest.main()
