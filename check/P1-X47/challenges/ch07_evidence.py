#!/usr/bin/env python3
"""P1-X47 挑战 7（when:pr，mutation）：复核结果必须来自本轮，不接受写手自述和裸退出码。"""

import importlib.util
import json
import pathlib
import sys


def load_break():
    path = pathlib.Path.cwd() / "tools" / "break.py"
    spec = importlib.util.spec_from_file_location("x47_break_under_test", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    mod = load_break()
    selected = ["p1"]
    expected = {"p1": {"cases": ["case1"], "assertion": "boom"}}
    base = {"base": "b", "head": "h", "check": "c"}
    real = {
        "base": "b",
        "head": "h",
        "check": "c",
        "selected": ["p1"],
        "baseline": {"status": "ok", "exit": 0, "commit": "h"},
        "results": [{
            "id": "p1",
            "commit": "h",
            "command": "cargo nextest run",
            "patch_applied": True,
            "compiled": True,
            "status": "caught",
            "exit": 1,
            "command_exit": 1,
            "failed_cases": ["case1"],
            "failed_messages": {"case1": "boom"},
            "restored_green": True,
        }],
    }
    writer = json.loads(json.dumps(real))
    writer["head"] = "other"
    nonzero = json.loads(json.dumps(real))
    nonzero["baseline"] = {"status": "fail", "exit": 1, "commit": "h"}

    def rejects(meta, outcomes):
        return bool(mod.verify_outcomes(selected, meta, outcomes, "h", expected))

    if not rejects(base, real):
        print("real evidence must be accepted")
        return 1
    if not rejects({**base, "head": "other"}, writer) or not rejects(base, nonzero):
        print("fake evidence must be rejected")
        return 1
    print("three evidence cases ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
