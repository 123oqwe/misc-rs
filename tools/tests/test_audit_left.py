import copy
import pathlib
import runpy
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
        for kind in ("sent", "received"):
            for key in ("session", "call", "try", "seq", "id"):
                with self.subTest(kind=kind, missing=key):
                    rows = valid_records()
                    rows[0 if kind == "sent" else 1].pop(key)
                    ok, why = validate(rows)
                    self.assertFalse(ok)
                    self.assertIn(key, why)

    def test_validate_aud11_checks_types_and_never_crashes(self):
        mod = load_audit()
        validate = mod["validate_aud11"]
        cases = (
            ("session", 7), ("call", []), ("id", [1]),
            ("try", "1"), ("try", True), ("seq", "1"), ("seq", False),
            ("session", ""), ("call", "  "), ("id", ""),
        )
        for key, bad in cases:
            with self.subTest(key=key, bad=bad):
                rows = valid_records()
                rows[0][key] = bad
                ok, why = validate(rows)
                self.assertFalse(ok)
                self.assertIn(key, why)
        rows = valid_records()
        rows[1]["id"] = [1]
        ok, why = validate(rows)
        self.assertFalse(ok)
        self.assertIn("id", why)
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
        self.assertIn("missing id", why)
        reused = copy.deepcopy(valid)
        reused[4]["id"] = "q1"
        ok, why = validate(reused)
        self.assertFalse(ok)
        self.assertIn("reused id", why)

    def test_box_seccomp_picks_arch_and_rejects_unknown(self):
        box = BOX.read_text(encoding="utf-8")
        self.assertIn("os.uname().machine", box)
        self.assertIn("41, 53", box)
        self.assertIn("198, 199", box)
        self.assertIn("不认识", box)
        self.assertNotIn("jeq(41", box)
        self.assertNotIn("jeq(53", box)
        self.assertLessEqual(len(box.splitlines()), 868)


if __name__ == "__main__":
    unittest.main()
