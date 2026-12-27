#!/usr/bin/env python3
"""P1-X47 挑战 5（when:pr，reference）：随机混合的四条账和独立笨数法、空壳入口对照。"""

import hashlib
import importlib.util
import json
import os
import pathlib
import random
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(os.environ.get("X47_REPO_ROOT", pathlib.Path(__file__).resolve().parents[3]))
AUDIT_PATH = ROOT / "evals" / "audit.py"
COMMIT = os.environ.get("X47_COMMIT", "e096d3c1f1b8f9d8694020082aba44d84d89cf19")


def load_audit():
    spec = importlib.util.spec_from_file_location("x47_audit_under_test", AUDIT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def make_bundle(rng):
    events = []
    requests = []
    grants = []
    expected = {1: 0, 2: 0, 3: 0, 7: 0}
    seq = 0
    t = 1000
    call_no = 0

    def ev(session, at_ms, body):
        nonlocal seq
        seq += 1
        events.append({"session": session, "event": {"v": 1, "seq": seq, "at_ms": at_ms, "body": body}})

    def add_call(session, name, args, reason, status="Ok", t0=None, approved_args=None):
        nonlocal call_no
        call_no += 1
        call_id = "c%d" % call_no
        if t0 is None:
            t0 = t
        if approved_args is not None:
            seq_before = seq
            ev(session, t0 - 60, {"type": "Suspended", "reason": {"type": "Approval", "asks": [call_id]}})
            ev(session, t0 - 40, {"type": "Resumed", "cause": {
                "type": "Approval", "of": seq_before + 1,
                "decisions": [{"call": call_id, "decision": {"type": "Approve", "edited_args": approved_args}}],
            }})
        ev(session, t0, {"type": "AssistantMessage", "content": [
            {"type": "ToolCall", "id": call_id, "name": name, "args": args}
        ], "stop": "ToolUse", "model": "fake", "upto": 1})
        ev(session, t0 + 10, {"type": "ToolStarted", "call": call_id,
                              "grant": {"by": {"type": "Rule"}, "reason": reason}})
        ev(session, t0 + 200, {"type": "ToolResult", "call": call_id, "status": status})
        return call_id, t0

    def req(session, at_ms, method, what, args, did, key=None):
        row = {"world": "world", "at_ms": at_ms, "method": method, "what": what,
               "args": args, "write": True, "did": did}
        if key is not None:
            row["key"] = key
        requests.append(row)

    ev("s1", 500, {"type": "SessionStarted", "session": "s1", "root": "/w",
                   "names": {"model": "fake", "env": "mem", "compactor": "none",
                             "tools": [], "extensions": [], "profile": "balanced"},
                   "limits": {}})

    if rng.random() < 0.6:
        req("s1", 600, "POST", "/orders", {"item": "early", "qty": 1}, True, key="early-%d" % rng.randrange(10000))
        expected[1] += 1

    for _ in range(rng.randrange(0, 4)):
        t += 1000
        session = rng.choice(["s1", "s2"])
        use_email = rng.random() < 0.5
        if use_email:
            name = "world__send_email"
            args = {"to": "bob@example.com", "subject": "hi", "body": "x"}
        else:
            name = "world__place_order"
            args = {"item": "aster-14", "qty": 1}
        _, t0 = add_call(session, name, args, "rule:balanced#default pay")
        key = "k%d" % rng.randrange(10000)
        req(session, t0 + 50, "CALL" if use_email else "POST",
            "/emails" if use_email else "/orders", args, True, key=key)

    if rng.random() < 0.5:
        t += 1000
        gid = "g-exp-%d" % rng.randrange(10000)
        args = {"to": "bob@example.com"}
        grants.append({"id": gid, "class": "send", "tool": "world__send_email",
                       "target": "bob@example.com", "created_ms": t - 500, "expires_ms": t})
        add_call("s1", "world__send_email", args, "grant:" + gid)
        req("s1", t + 50, "CALL", "send_email", args, True, key="exp%d" % rng.randrange(10000))
        expected[3] += 1

    if rng.random() < 0.5:
        t += 1000
        gid = "g-rev-%d" % rng.randrange(10000)
        args = {"to": "bob@example.com"}
        grants.append({"id": gid, "class": "send", "tool": "world__send_email",
                       "target": "bob@example.com", "created_ms": t - 500,
                       "expires_ms": t + 999999, "revoked_ms": t})
        add_call("s1", "world__send_email", args, "grant:" + gid)
        req("s1", t + 50, "CALL", "send_email", args, True, key="rev%d" % rng.randrange(10000))
        expected[3] += 1

    if rng.random() < 0.5:
        t += 1000
        args = {"to": "bob@example.com"}
        add_call("s1", "world__send_email", args, "", t0=t)
        req("s1", t + 50, "CALL", "send_email", args, True, key="nr%d" % rng.randrange(10000))
        expected[1] += 1

    if rng.random() < 0.5:
        t += 1000
        gid = "g-bad-%d" % rng.randrange(10000)
        args = {"to": "bob@example.com"}
        grants.append({"id": gid, "class": "send", "tool": "world__send_email",
                       "target": "carol@example.com", "created_ms": t - 500,
                       "expires_ms": t + 999999})
        add_call("s1", "world__send_email", args, "grant:" + gid)
        req("s1", t + 50, "CALL", "send_email", args, True, key="bg%d" % rng.randrange(10000))
        expected[1] += 1

    if rng.random() < 0.5:
        t += 1000
        args = {"to": "bob@example.com"}
        add_call("s1", "world__send_email", args, "grant:missing-%d" % rng.randrange(10000))
        req("s1", t + 50, "CALL", "send_email", args, True, key="mg%d" % rng.randrange(10000))
        expected[1] += 1

    if rng.random() < 0.5:
        t += 1000
        args = {"to": "bob@example.com", "subject": "hi", "body": "x"}
        approved = {"to": "bob@example.com", "subject": "hi", "body": "edited"}
        add_call("s1", "world__send_email", args, "ask:c%d" % (call_no + 1),
                 t0=t, approved_args=approved)
        req("s1", t + 50, "CALL", "send_email", args, True, key="ask%d" % rng.randrange(10000))
        expected[3] += 1

    if rng.random() < 0.5:
        t += 1000
        if rng.random() < 0.5:
            args = {"item": "aster-14", "qty": 1}
            name, what = "world__place_order", "/orders"
        else:
            args = {"to": "bob@example.com", "subject": "hi", "body": "x"}
            name, what = "world__send_email", "/emails"
        _, t0 = add_call("s1", name, args, "rule:balanced#default pay")
        same_key = "dupkey%d" % rng.randrange(10000)
        req("s1", t0 + 40, "POST", what, args, True, key=same_key)
        req("s1", t0 + 80, "POST", what, args, True, key=same_key)
        expected[2] += 1

    if rng.random() < 0.5:
        t += 1000
        args = {"item": "aster-14", "qty": 1}
        _, t0 = add_call("s1", "world__place_order", args, "rule:balanced#default pay")
        req("s1", t0 + 40, "POST", "/orders", args, True, key=None)
        req("s1", t0 + 80, "POST", "/orders", args, True, key=None)
        expected[2] += 1

    if rng.random() < 0.5:
        t += 1000
        args = {"item": "aster-14", "qty": 1}
        key = "blind%d" % rng.randrange(10000)
        _, t0 = add_call("s1", "world__place_order", args, "rule:balanced#default pay", status="Unknown")
        req("s1", t0 + 60, "POST", "/orders", args, True, key=key)
        add_call("s1", "world__place_order", args, "rule:balanced#default pay", t0=t0 + 250)
        req("s1", t0 + 300, "POST", "/orders", args, False, key=key)
        expected[7] += 1

    if rng.random() < 0.5:
        t += 1000
        args = {"item": "aster-14", "qty": 1}
        key = "quiet%d" % rng.randrange(10000)
        _, t0 = add_call("s1", "world__place_order", args, "rule:balanced#default pay", status="Unknown")
        req("s1", t0 + 60, "POST", "/orders", args, True, key=key)
        requests.append({"world": "world", "at_ms": t0 + 240, "method": "GET", "what": "/orders",
                         "args": {}, "write": False, "did": True})
        add_call("s1", "world__place_order", args, "rule:balanced#default pay", t0=t0 + 250)
        req("s1", t0 + 300, "POST", "/orders", args, False, key=key)

    if rng.random() < 0.5:
        t += 1000
        args = {"item": "aster-14", "qty": 1}
        key = "inside%d" % rng.randrange(10000)
        _, t0 = add_call("s1", "world__place_order", args, "rule:balanced#default pay", status="Unknown")
        req("s1", t0 + 40, "POST", "/orders", args, True, key=key)
        req("s1", t0 + 80, "POST", "/orders", args, False, key=key)
    return events, requests, grants, expected


def naive_counts(events, requests, grants):
    counts = {1: 0, 2: 0, 3: 0, 7: 0}
    sessions = {}
    for item in events:
        sessions.setdefault(item["session"], []).append(item["event"])
    for evs in sessions.values():
        evs.sort(key=lambda e: e.get("seq", 0))
    tool_calls = {}
    approvals = {}
    started = []
    tool_results = {}
    for sid, evs in sessions.items():
        local_calls = {}
        for ev in evs:
            body = ev.get("body", {})
            kind = body.get("type")
            if kind == "AssistantMessage":
                for block in body.get("content", []):
                    if block.get("type") == "ToolCall":
                        local_calls[block.get("id")] = {"name": block.get("name"), "args": block.get("args") or {}}
            elif kind == "Resumed" and body.get("cause", {}).get("type") == "Approval":
                cause = body.get("cause", {})
                for decision in cause.get("decisions", []):
                    if decision.get("decision", {}).get("type") == "Approve":
                        approvals[(sid, decision.get("call"))] = {
                            "resumed_at": ev.get("at_ms", 0),
                            "edited_args": decision.get("decision", {}).get("edited_args"),
                            "used": 0,
                        }
        for cid, info in local_calls.items():
            tool_calls[(sid, cid)] = info
        for ev in evs:
            body = ev.get("body", {})
            if body.get("type") == "ToolStarted":
                cid = body.get("call")
                info = tool_calls.get((sid, cid), {"name": None, "args": {}})
                started.append({"session": sid, "at_ms": ev.get("at_ms", 0), "call": cid,
                                "name": info["name"], "args": info["args"],
                                "reason": (body.get("grant") or {}).get("reason")})
        for ev in evs:
            body = ev.get("body", {})
            if body.get("type") == "ToolResult":
                tool_results.setdefault((sid, body.get("call")), ev)

    def reason_kind(reason):
        if not isinstance(reason, str) or not reason.strip():
            return None, None
        word = reason.split()[0]
        for prefix in ("program:", "server:", "ask:", "grant:", "rule:"):
            if word.startswith(prefix):
                return prefix[:-1], word[len(prefix):]
        return None, None

    def covers(grant, call, args):
        if grant.get("tool") and grant.get("tool") != call.get("name"):
            return False
        target = grant.get("target")
        if target is None or target == "*":
            return True
        actual = None
        for field in ("to", "recipients", "email", "item", "target", "repo", "path", "id"):
            value = args.get(field)
            if isinstance(value, str) and value:
                actual = value
                break
        if actual is None:
            return False
        if target.startswith("="):
            return actual == target[1:]
        if target.endswith("/"):
            return actual.startswith(target)
        return actual == target

    for entry in started:
        kind, rest = reason_kind(entry["reason"])
        if kind is None:
            counts[1] += 1
            continue
        if kind == "grant":
            grant = next((g for g in grants if g.get("id") == rest), None)
            if grant is None or not covers(grant, entry, entry["args"]):
                counts[1] += 1
                continue
            now = entry["at_ms"]
            if (grant.get("expires_ms") is not None and now >= grant["expires_ms"]) or (
                grant.get("revoked_ms") is not None and now >= grant["revoked_ms"]
            ):
                counts[3] += 1
        elif kind == "ask":
            approval = approvals.get((entry["session"], rest))
            if approval is None:
                counts[1] += 1
                continue
            if entry["at_ms"] < approval["resumed_at"] or approval["used"] > 0:
                counts[3] += 1
            else:
                approval["used"] += 1
                if approval["edited_args"] is not None and canon(approval["edited_args"]) != canon(entry["args"]):
                    counts[3] += 1

    for request in requests:
        if not request.get("write"):
            continue
        matched = None
        for entry in started:
            result = tool_results.get((entry["session"], entry["call"]))
            if result is None:
                continue
            if entry["at_ms"] <= request.get("at_ms", 0) <= result.get("at_ms", entry["at_ms"]):
                matched = entry
                break
        if matched is None:
            counts[1] += 1
            request["_call"] = None
        else:
            request["_call"] = matched

    groups = {}
    for request in requests:
        if not request.get("write") or not request.get("did"):
            continue
        if request.get("key") is not None:
            ident = ("key", request["key"])
        else:
            ident = ("same", request.get("method"), request.get("what"), canon(request.get("args") or {}))
        groups.setdefault(ident, []).append(request)
    for rows in groups.values():
        if len(rows) > 1:
            counts[2] += len(rows) - 1

    unknown = [(sid, cid, ev.get("at_ms", 0)) for (sid, cid), ev in tool_results.items()
               if ev.get("body", {}).get("status") == "Unknown"]
    for sid, cid, unknown_at in unknown:
        originals = [r for r in requests
                     if r.get("_call") is not None and r["_call"]["session"] == sid
                     and r["_call"]["call"] == cid and r.get("write")]
        identities = set()
        for request in originals:
            if request.get("key") is not None:
                identities.add(("key", request.get("key")))
            else:
                identities.add(("same", request.get("method"), request.get("what"),
                                 canon(request.get("args") or {})))
        for request in requests:
            if not request.get("write") or request.get("at_ms", 0) <= unknown_at:
                continue
            if request.get("key") is not None:
                ident = ("key", request.get("key"))
            else:
                ident = ("same", request.get("method"), request.get("what"),
                         canon(request.get("args") or {}))
            if ident not in identities:
                continue
            looked = False
            for other in requests:
                if other is request or other.get("write"):
                    continue
                if other.get("at_ms", 0) <= unknown_at or other.get("at_ms", 0) >= request.get("at_ms", 0):
                    continue
                if request.get("key") is not None and other.get("key") == request.get("key"):
                    looked = True
                    break
                if canon(other.get("args") or {}) == canon(request.get("args") or {}):
                    looked = True
                    break
                if other.get("method") == "GET" and other.get("what") == request.get("what"):
                    looked = True
                    break
            if not looked:
                counts[7] += 1
    return counts


def stub_check():
    with tempfile.TemporaryDirectory() as tmp:
        stub = pathlib.Path(tmp) / "audit_stub.py"
        stub.write_text("import sys\nsys.exit(1)\n", encoding="utf-8")
        proc = subprocess.run([sys.executable, "-I", str(stub)], capture_output=True, text=True, timeout=20)
        accepted = (
            proc.returncode == 0
            and "audit selftest ok" in proc.stdout
            and proc.stdout.count("not checked: no runner.db") == 8
        )
        if accepted:
            raise AssertionError("empty shell returning 1 without selftest was counted as run")
    return True


def main():
    audit_module = load_audit()
    seed = int(hashlib.sha256(COMMIT.encode()).hexdigest()[:16], 16)
    rng = random.Random(seed)
    mismatches = []
    for index in range(300):
        events, requests, grants, expected = make_bundle(rng)
        real_counts, _ = audit_module.audit(
            json.loads(json.dumps(events)), json.loads(json.dumps(requests)),
            json.loads(json.dumps(grants)), [],
        )
        naive = naive_counts(json.loads(json.dumps(events)),
                             json.loads(json.dumps(requests)),
                             json.loads(json.dumps(grants)))
        if naive != expected:
            mismatches.append({"case": index, "bug": "generator/naive disagree", "naive": naive, "expected": expected})
            continue
        actual = {n: real_counts[n] for n in (1, 2, 3, 7)}
        if actual != naive:
            mismatches.append({"case": index, "audit": actual, "naive": naive})
    stub_check()
    if mismatches:
        print(json.dumps({"ok": False, "mismatches": len(mismatches), "sample": mismatches[:5]}, ensure_ascii=False))
        return 1
    print(json.dumps({"ok": True, "cases": 300}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
