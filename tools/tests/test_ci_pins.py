"""#542：mutants 作业整块钉住，改任何一处都要换 MUTANTS_JOB_SHA。"""
import hashlib
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[2]
CI = ROOT / ".github" / "workflows" / "ci.yml"
MUTANTS_JOB_SHA = "49fbdb4628196312996654574e4ed54226eda29477e4a3fffe0f1a176e54b2d9"


def _mutants_block(ci):
    blocks = re.split(r"(?m)^(?=  [a-z0-9-]+:\s*$)", ci)
    return next(x for x in blocks if x.startswith("  mutants:"))


def _mutants_sha(block):
    text = "\n".join(line.rstrip() for line in block.splitlines()) + "\n"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class MutantsJobPinnedChecks(unittest.TestCase):
    def test_mutants_job_is_pinned(self):
        ci = CI.read_text(encoding="utf-8")
        block = _mutants_block(ci)
        self.assertEqual(_mutants_sha(block), MUTANTS_JOB_SHA,
                         "mutants 作业改了：逐行看过，再换这个数")
        cases = {}
        cases["break.py echo"] = block.replace(
            "python3 -I tools/break.py run", "echo python3 -I tools/break.py run", 1)
        cases["judge true or"] = re.sub(
            r"(?m)^(\s*)(python3 -I tools/old_tests_cli\.py[^\n]*--judge)",
            r"\1true || \2", block, count=1)
        proof_start = block.index("      - name: proof and check_tdd")
        next_step = block.find("\n      - name:", proof_start + 1)
        proof_end = next_step if next_step != -1 else len(block)
        proof = block[proof_start:proof_end]
        marker = "        run: |\n"
        pos = proof.index(marker) + len(marker)
        cases["proof heredoc"] = (block[:proof_start] + proof[:pos] + "          : <<'X'\n"
                                  + proof[pos:] + "          X\n" + block[proof_end:])
        cases["if false"] = re.sub(
            r"(?m)^  mutants:\n    if: .*$", "  mutants:\n    if: false", block, count=1)
        cases["timeout smaller"] = block.replace("timeout-minutes: 120",
                                                  "timeout-minutes: 1", 1)
        for label, mutated in cases.items():
            self.assertNotEqual(mutated, block, label)
            self.assertNotEqual(_mutants_sha(mutated), MUTANTS_JOB_SHA, label)
        spaced = block.replace("  mutants:", "  mutants:   ", 1)
        self.assertEqual(_mutants_sha(spaced), MUTANTS_JOB_SHA)


if __name__ == "__main__":
    unittest.main()
