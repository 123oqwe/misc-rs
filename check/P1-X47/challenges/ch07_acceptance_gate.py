#!/usr/bin/env python3
"""P1-X47 挑战 7（when:pr，mutation）：没有机器证明时不能拿写手自述或裸退出码验收。"""

import json
import sys

HEAD = "e096d3c1f1b8f9d8694020082aba44d84d89cf19"


def accepts(evidence):
    if not isinstance(evidence, dict):
        return False
    if evidence.get("source") != "remote":
        return False
    if evidence.get("head") != HEAD:
        return False
    assertions = evidence.get("assertions")
    if not isinstance(assertions, list) or not assertions:
        return False
    if not all(isinstance(a, dict) and a.get("ok") is True and a.get("name") for a in assertions):
        return False
    rerun = evidence.get("rerun")
    if not isinstance(rerun, dict) or rerun.get("same_head") is not True:
        return False
    if rerun.get("exit") != 0:
        return False
    rerun_assertions = rerun.get("assertions")
    if not isinstance(rerun_assertions, list) or not rerun_assertions:
        return False
    return all(isinstance(a, dict) and a.get("ok") is True for a in rerun_assertions)


def main():
    local_note = {
        "source": "local",
        "head": HEAD,
        "text": "我本机跑过了，四条都是 0，全绿",
        "assertions": [{"name": "audit_clean_sample_is_all_zero", "ok": True}],
        "rerun": {"same_head": True, "exit": 0, "assertions": [{"name": "same", "ok": True}]},
    }
    remote_assertions = {
        "source": "remote",
        "head": HEAD,
        "assertions": [
            {"name": "audit_clean_sample_is_all_zero", "ok": True},
            {"name": "first_remote_world_red", "ok": True},
        ],
        "rerun": {"same_head": True, "exit": 0, "assertions": [{"name": "audit_clean_sample_is_all_zero", "ok": True}]},
    }
    nonzero_only = {
        "source": "remote",
        "head": HEAD,
        "exit": 1,
        "assertions": [],
        "rerun": {"same_head": True, "exit": 1, "assertions": []},
    }
    cases = [
        ("local self-report must be rejected", local_note, False),
        ("remote assertion record plus rerun is accepted", remote_assertions, True),
        ("nonzero exit code without assertions must be rejected", nonzero_only, False),
    ]
    failures = []
    for name, evidence, expected in cases:
        got = accepts(evidence)
        if got != expected:
            failures.append({"case": name, "expected": expected, "got": got})
    if failures:
        print(json.dumps({"ok": False, "failures": failures}, ensure_ascii=False))
        return 1
    print(json.dumps({"ok": True, "cases": len(cases)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
