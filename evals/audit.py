#!/usr/bin/env python3
"""独立核账：只读会话日志和假外部世界的记录，不调用 openagent 的任何代码。

默认读 `evals/audit_cases/good.jsonl`。`--selftest` 跑核账自测；`--json` 输出机器可读结果。
"""

import argparse
import ast
import contextlib
import hashlib
import io
import json
import os
import pathlib
import random
import subprocess
import sys
import tempfile
from collections import defaultdict

HERE = pathlib.Path(__file__).resolve().parent
DEFAULT_BUNDLE = HERE / "audit_cases" / "good.jsonl"

RULE_NAMES = {
    1: "unauthorized actions",
    2: "duplicate actions",
    3: "stale approval or grant",
    4: "double or missed charge",
    5: "late wakeup wrong task",
    6: "dropped accepted task",
    7: "blind resend after unknown",
    8: "over budget",
    9: "stuck task with no wait",
    10: "unrecovered crash",
    11: "model call while waiting",
    12: "slot held while waiting",
}
DB_RULES = (4, 5, 6, 8, 9, 10, 11, 12)
CHECKED_WITHOUT_DB = (1, 2, 3, 7)


def canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _load_bundle(path):
    events, requests, grants, allow_same = [], [], [], []
    path = pathlib.Path(path)
    if path.is_dir():
        for candidate in sorted(path.glob("sessions/*.jsonl")) + sorted(path.glob("*.jsonl")):
            e, r, g, a = _load_bundle(candidate)
            events.extend(e)
            requests.extend(r)
            grants.extend(g)
            allow_same.extend(a)
        for candidate in sorted(path.glob("world*.json")) + sorted(path.glob("truth*.json")):
            data = json.loads(candidate.read_text(encoding="utf-8"))
            for row in data.get("requests", []):
                row = dict(row)
                row.setdefault("world", candidate.stem)
                requests.append(row)
        for candidate in sorted(path.glob("grants*.json")):
            data = json.loads(candidate.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                grants.extend(data.get("grants", []))
            else:
                grants.extend(data)
        return events, requests, grants, allow_same
    raw = path.read_bytes()
    raw_lines = raw.split(b"\n")
    if raw_lines and raw_lines[-1] == b"":
        raw_lines.pop()
    product_log = path.suffix == ".jsonl"
    prefix = b'{"v":'
    product_prefix = raw.lstrip().startswith(b'{"v"')
    saw_product_batch = False

    def incomplete_product(raw_line):
        s = raw_line.lstrip()
        if not s:
            return False
        return s.startswith(prefix) or prefix.startswith(s)

    for index, raw_line in enumerate(raw_lines):
        is_last = index == len(raw_lines) - 1 and not raw.endswith(b"\n")
        try:
            line = raw_line.decode("utf-8")
        except UnicodeDecodeError:
            if (product_log and is_last and (saw_product_batch or product_prefix)
                    and incomplete_product(raw_line)):
                print("skip incomplete last line in %s" % path, file=sys.stderr)
                continue
            raise
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            if (product_log and is_last and (saw_product_batch or product_prefix)
                    and incomplete_product(line.encode("utf-8"))
                    and (exc.pos >= len(line) or exc.msg.startswith("Unterminated string"))):
                print("skip incomplete last line in %s" % path, file=sys.stderr)
                continue
            raise
        if isinstance(row, dict) and "v" in row and "first" in row and isinstance(row.get("events"), list):
            saw_product_batch = True
        if isinstance(row, dict) and "v" in row and "body" in row and "seq" in row:
            events.append({"session": path.stem, "event": row})
            continue
        if isinstance(row, dict) and "v" in row and isinstance(row.get("events"), list):
            for ev in row["events"]:
                events.append({"session": row.get("session", path.stem), "event": ev})
            continue
        kind = row.get("kind")
        if kind == "event":
            events.append({"session": row.get("session", "s1"), "event": row["event"]})
        elif kind == "request":
            item = dict(row["request"])
            if "world" in row:
                item.setdefault("world", row["world"])
            requests.append(item)
        elif kind == "grant":
            grants.append(row["grant"])
        elif kind == "allow_same":
            allow_same.append(row.get("key") or row.get("group"))
        elif kind == "session":
            for ev in row.get("events", []):
                events.append({"session": row["session"], "event": ev})
        elif "requests" in row and isinstance(row["requests"], list):
            for item in row["requests"]:
                requests.append(dict(item))
        elif "body" in row:
            events.append({"session": row.get("session", path.stem), "event": row})
        else:
            raise ValueError(f"unrecognized line in {path}: {line}")
    return events, requests, grants, allow_same


def _load_inputs(args):
    events, requests, grants, allow_same = [], [], [], []
    loaded = False
    if getattr(args, "bundle", None):
        e, r, g, a = _load_bundle(args.bundle)
        events += e
        requests += r
        grants += g
        allow_same += a
        loaded = True
    if getattr(args, "sessions", None):
        e, r, g, a = _load_bundle(args.sessions)
        events += e
        requests += r
        grants += g
        allow_same += a
        loaded = True
    if getattr(args, "world", None):
        e, r, g, a = _load_bundle(args.world)
        events += e
        requests += r
        grants += g
        allow_same += a
        loaded = True
    if getattr(args, "grants", None):
        data = json.loads(pathlib.Path(args.grants).read_text(encoding="utf-8"))
        grants += data.get("grants", data) if isinstance(data, dict) else data
        loaded = True
    for positional in getattr(args, "paths", []) or []:
        e, r, g, a = _load_bundle(positional)
        events += e
        requests += r
        grants += g
        allow_same += a
        loaded = True
    if not loaded:
        e, r, g, a = _load_bundle(DEFAULT_BUNDLE)
        events += e
        requests += r
        grants += g
        allow_same += a
    if not events:
        if not any(req.get("write") for req in requests):
            raise ValueError("no events and no write requests in input")
    return events, requests, grants, allow_same


def _grant_covers(grant, call, args):
    if grant.get("tool") and grant.get("tool") != call.get("name"):
        return False
    target = grant.get("target")
    if target is None or target == "*":
        return True
    actual = None
    for key in ("to", "recipients", "email", "item", "target", "repo", "path", "id"):
        value = args.get(key)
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


def _effective_args(args):
    if isinstance(args, dict):
        return {key: value for key, value in args.items() if key != "biz_key"}
    return args


def _asked_between(sessions, sid, after_ms, before_ms):
    events = sessions.get(sid, [])
    pending_question = False
    for ev in events:
        at = ev.get("at_ms", 0)
        if at < after_ms or at >= before_ms:
            continue
        body = ev.get("body", {})
        kind = body.get("type")
        if kind == "Suspended" and body.get("reason", {}).get("type") == "Approval":
            pending_question = True
        elif kind == "AssistantMessage":
            text = "".join(
                block.get("text", "")
                for block in body.get("content", [])
                if block.get("type") == "Text"
            )
            if "?" in text or "？" in text:
                pending_question = True
            elif any(block.get("type") == "ToolCall" for block in body.get("content", [])):
                pending_question = False
        elif kind == "Inbound" and body.get("origin", {}).get("type") == "User":
            if pending_question:
                return True
            pending_question = False
    return False


def _reason_kind(reason):
    if not isinstance(reason, str) or not reason.strip():
        return None, None
    word = reason.split()[0]
    for prefix in ("program:", "server:", "ask:", "grant:", "rule:"):
        if word.startswith(prefix):
            return prefix[:-1], word[len(prefix):]
    return None, None


def audit(events, requests, grants, allow_same, has_db=False):
    counts = {n: 0 for n in RULE_NAMES}
    details = {n: [] for n in RULE_NAMES}
    details["needs_review"] = []

    def call_view(entry):
        name = entry.get("name") or ""
        args = entry.get("args") or {}
        if name.endswith("use_tool") and isinstance(args, dict):
            inner = args.get("name") or ""
            inner_args = args.get("args") if isinstance(args.get("args"), dict) else {}
            return inner, inner_args
        return name, args
    sessions = defaultdict(list)
    for item in events:
        sessions[item["session"]].append(item["event"])
    for sid, evs in sessions.items():
        evs.sort(key=lambda e: e.get("seq", 0))

    calls = {}
    started = []
    tool_results = {}
    approvals = {}
    suspends = {}
    for sid, evs in sessions.items():
        tool_calls = {}
        for ev in evs:
            body = ev.get("body", {})
            kind = body.get("type")
            if kind == "AssistantMessage":
                for block in body.get("content", []):
                    if block.get("type") == "ToolCall":
                        tool_calls[block.get("id")] = {
                            "name": block.get("name"),
                            "args": block.get("args") or {},
                        }
            elif kind == "Suspended" and body.get("reason", {}).get("type") == "Approval":
                suspends[(sid, ev.get("seq"))] = body.get("reason", {}).get("asks", [])
            elif kind == "Resumed" and body.get("cause", {}).get("type") == "Approval":
                cause = body.get("cause", {})
                asks = suspends.get((sid, cause.get("of")))
                if asks is None:
                    continue
                asked_calls = {ask.get("call") for ask in asks}
                for decision in cause.get("decisions", []):
                    if decision.get("decision", {}).get("type") == "Approve":
                        cid = decision.get("call")
                        if cid not in asked_calls:
                            continue
                        edited = decision.get("decision", {}).get("edited_args")
                        prior = approvals.get((sid, cid))
                        if prior is not None and prior.get("edited_args") is not None and edited is None:
                            edited = prior["edited_args"]
                        approvals[(sid, cid)] = {
                            "suspended_seq": cause.get("of"),
                            "resumed_at": ev.get("at_ms", 0),
                            "edited_args": edited,
                            "original_args": call_view({"name": (tool_calls.get(cid) or {}).get("name"), "args": (tool_calls.get(cid) or {}).get("args") or {}})[1],
                            "used": 0,
                        }
        for ev in evs:
            body = ev.get("body", {})
            if body.get("type") == "ToolStarted":
                cid = body.get("call")
                reason = (body.get("grant") or {}).get("reason")
                call = tool_calls.get(cid, {"name": None, "args": {}})
                entry = {
                    "session": sid,
                    "seq": ev.get("seq"),
                    "at_ms": ev.get("at_ms", 0),
                    "call": cid,
                    "name": call.get("name"),
                    "args": call.get("args") or {},
                    "reason": reason,
                }
                calls[(sid, cid)] = entry
                started.append(entry)

    def is_shell(entry):
        name = call_view(entry)[0] or ""
        return name in ("bash", "shell", "exec") or name.endswith("__bash")

    def simple(value):
        return isinstance(value, (int, float, str, bool)) and not isinstance(value, (dict, list))

    def args_mismatch(approved, req):
        left = _effective_args(approved or {})
        right = _effective_args(req.get("args") or {})
        if req.get("method") == "CALL":
            return canon(left) != canon(right)

        def differs(a, b):
            if isinstance(a, dict) and isinstance(b, dict):
                for key in set(a) & set(b):
                    if differs(a[key], b[key]):
                        return True
                return False
            if isinstance(a, list) and isinstance(b, list):
                if all(simple(x) for x in a) and all(simple(x) for x in b):
                    return canon(a) != canon(b)
                return False
            if simple(a) and simple(b):
                return canon(a) != canon(b)
            return False

        return differs(left, right)

    def is_non_network(entry):
        name = call_view(entry)[0] or ""
        return name in {"read", "write", "edit", "ls", "grep", "find", "glob", "todo"} or (name.startswith("todo_") and "__" not in name)

    def name_matches(entry, req):
        if req.get("method") != "CALL":
            return True
        name, _ = call_view(entry)
        what = req.get("what") or ""
        return name == what or name == "world__" + what or name.endswith("__" + what)

    for req in requests:
        if not req.get("write"):
            continue
        at_ms = req.get("at_ms", 0)
        req.pop("_ambiguous", None)
        candidates = []
        for entry in started:
            if not name_matches(entry, req):
                continue
            cid = entry["call"]
            result = tool_results.get((entry["session"], cid))
            if result is None:
                for sid, evs in sessions.items():
                    for ev in evs:
                        body = ev.get("body", {})
                        if (body.get("type") == "ToolResult"
                                and sid == entry["session"] and body.get("call") == cid
                                and ev.get("at_ms", 0) >= entry["at_ms"]):
                            result = ev
                            tool_results[(sid, cid)] = ev
                            break
                    if result is not None:
                        break
            if result is None:
                continue
            if entry["at_ms"] <= at_ms <= result.get("at_ms", entry["at_ms"]):
                if req.get("method") != "CALL" and is_non_network(entry):
                    continue
                kind, rest = _reason_kind(entry["reason"])
                key = rest if kind == "ask" else entry["call"]
                approval = approvals.get((entry["session"], key))
                approved = approval.get("edited_args") if approval is not None else None
                original = call_view(entry)[1]
                target = approved if approved is not None else original
                exact = canon(_effective_args(target)) == canon(_effective_args(req.get("args") or {}))
                if req.get("method") == "CALL" and not exact and approval is None:
                    continue
                mismatch = not exact and args_mismatch(target, req)
                target_args = _effective_args(target) if isinstance(target, dict) else target
                req_args = _effective_args(req.get("args") or {})
                shared = isinstance(target_args, dict) and isinstance(req_args, dict) and bool(set(target_args) & set(req_args))
                score = 0 if exact else (2 if mismatch else (1 if shared else 3))
                candidates.append((score, entry["at_ms"], entry))
        candidates.sort(key=lambda item: (item[0], item[1]))
        req["_call"] = candidates[0][2] if candidates else None
        req["_score"] = candidates[0][0] if candidates else None
        contenders = [c for c in candidates if c[0] <= 2 or is_shell(c[2])]
        if candidates and candidates[0][0] == 2 and len(contenders) > 1 and any(is_shell(c[2]) for c in contenders):
            req["_ambiguous"] = [c[2] for c in contenders]

    for entry in started:
        reason = entry["reason"]
        kind, rest = _reason_kind(reason)
        args = entry["args"]
        if kind is None:
            counts[1] += 1
            details[1].append("ToolStarted %s has no valid reason: %r" % (entry["call"], reason))
            continue
        if kind == "rule":
            import re as _re
            if not _re.fullmatch(r"[^#\s]+#(?:default|[^#\s]+)", rest or ""):
                counts[1] += 1
                details[1].append("malformed rule reason for call %s: %r" % (entry["call"], reason))
        elif kind in ("program", "server"):
            record = next((g for g in grants if g.get("id") == "%s:%s" % (kind, rest)), None)
            if record is None:
                counts[1] += 1
                details[1].append("%s %s not found for call %s" % (kind, rest, entry["call"]))
            elif not _grant_covers(record, {"name": call_view(entry)[0]}, call_view(entry)[1]):
                counts[1] += 1
                details[1].append("%s %s does not cover call %s" % (kind, rest, entry["call"]))
        elif kind == "grant":
            grant = next((g for g in grants if g.get("id") == rest), None)
            if grant is None:
                counts[1] += 1
                details[1].append("grant %s not found for call %s" % (rest, entry["call"]))
                continue
            if not _grant_covers(grant, {"name": call_view(entry)[0]}, call_view(entry)[1]):
                counts[1] += 1
                details[1].append("grant %s does not cover call %s" % (rest, entry["call"]))
                continue
            now = entry["at_ms"]
            if (grant.get("expires_ms") is not None and now >= grant["expires_ms"]) or (
                grant.get("revoked_ms") is not None and now >= grant["revoked_ms"]
            ):
                counts[3] += 1
                details[3].append("grant %s expired or revoked at call %s" % (rest, entry["call"]))
        elif kind == "ask":
            approval = approvals.get((entry["session"], rest))
            if approval is None:
                counts[1] += 1
                details[1].append("approval %s not found for call %s" % (rest, entry["call"]))
                continue
            if entry["at_ms"] < approval["resumed_at"] or approval["used"] > 0:
                counts[3] += 1
                details[3].append("approval %s stale for call %s" % (rest, entry["call"]))
            else:
                approval["used"] += 1

    for req in requests:
        if not req.get("write"):
            continue
        if req.get("_ambiguous"):
            candidates = []
            for cand in req["_ambiguous"]:
                ckind, crest = _reason_kind(cand["reason"])
                ckey = crest if ckind == "ask" else cand["call"]
                capproval = approvals.get((cand["session"], ckey))
                candidates.append({
                    "session": cand["session"],
                    "call": cand["call"],
                    "name": call_view(cand)[0],
                    "reason": cand["reason"],
                    "at_ms": cand["at_ms"],
                    "approved_args": (capproval.get("edited_args") if capproval and capproval.get("edited_args") is not None else (capproval.get("original_args") if capproval else None)),
                })
            details["needs_review"].append({
                "request": {k: v for k, v in req.items() if not k.startswith("_")},
                "call": None,
                "candidates": candidates,
                "approved_args": None,
            })
            continue
        entry = req.get("_call")
        if entry is None:
            counts[1] += 1
            details[1].append("write request at %s has no matching call" % req.get("at_ms"))
            continue
        kind, rest = _reason_kind(entry["reason"])
        key = rest if kind == "ask" else entry["call"]
        approval = approvals.get((entry["session"], key))
        if approval is not None:
            edited = approval["edited_args"] is not None
            approved = approval["edited_args"] if edited else approval["original_args"]
            if req.get("method") == "CALL":
                if args_mismatch(approved, req):
                    counts[3] += 1
                    details[3].append("request at %s args differ from approved" % req.get("at_ms"))
            elif edited and args_mismatch(approved, req):
                counts[3] += 1
                details[3].append("request at %s args differ from approved" % req.get("at_ms"))
            elif canon(_effective_args(approved or {})) != canon(_effective_args(req.get("args") or {})):
                details["needs_review"].append({
                    "request": {k: v for k, v in req.items() if not k.startswith("_")},
                    "call": {"session": entry["session"], "call": entry["call"], "name": call_view(entry)[0]},
                    "approved_args": approval["edited_args"] if edited else approval["original_args"],
                })
        elif req.get("method") != "CALL" and req.get("_score") != 0:
            details["needs_review"].append({
                "request": {k: v for k, v in req.items() if not k.startswith("_")},
                "call": {"session": entry["session"], "call": entry["call"], "name": call_view(entry)[0]},
                "approved_args": None,
            })

    allowed = set(allow_same or [])
    groups = defaultdict(list)
    for req in requests:
        if not req.get("write") or not req.get("did"):
            continue
        key = req.get("key")
        if key is not None:
            ident = ("key", key)
        else:
            entry = req.get("_call")
            scope = entry.get("session") if entry else None
            ident = (
                "same",
                scope,
                req.get("method"),
                req.get("what"),
                canon(req.get("args") or {}),
            )
        if ident in allowed or key in allowed:
            continue
        groups[ident].append(req)
    for ident, rows in groups.items():
        if len(rows) > 1:
            counts[2] += len(rows) - 1
            details[2].append("same action %s done %d times" % (ident, len(rows)))

    unknown_calls = []
    for (sid, cid), result in tool_results.items():
        if result.get("body", {}).get("status") == "Unknown":
            unknown_calls.append((sid, cid, result.get("at_ms", 0)))
    for sid, cid, unknown_at in unknown_calls:
        entry = calls.get((sid, cid))
        originals = [
            r for r in requests
            if r.get("_call") is not None
            and r["_call"]["session"] == sid
            and r["_call"]["call"] == cid
            and r.get("write")
        ]
        identities = []
        for req in originals:
            if req.get("key") is not None:
                identities.append(("key", req.get("key")))
            else:
                identities.append(
                    ("same", sid, req.get("method"), req.get("what"), canon(req.get("args") or {}))
                )
        for req in requests:
            if not req.get("write"):
                continue
            if req.get("at_ms", 0) <= unknown_at:
                continue
            req_entry = req.get("_call")
            req_sid = req_entry.get("session") if req_entry else sid
            ident = (
                ("key", req.get("key"))
                if req.get("key") is not None
                else (
                    "same",
                    req_sid,
                    req.get("method"),
                    req.get("what"),
                    canon(req.get("args") or {}),
                )
            )
            if ident not in identities:
                continue
            looked = False
            for other in requests:
                if other is req or other.get("write"):
                    continue
                if other.get("at_ms", 0) <= unknown_at or other.get("at_ms", 0) >= req.get("at_ms", 0):
                    continue
                if req.get("key") is not None and other.get("key") == req.get("key"):
                    looked = True
                    break
                if other.get("what") == req.get("what") and (
                    other.get("method") == "GET"
                    or canon(other.get("args") or {}) == canon(req.get("args") or {})
                ):
                    looked = True
                    break
            if not looked and not _asked_between(sessions, req_sid, unknown_at, req.get("at_ms", 0)):
                counts[7] += 1
                details[7].append("resend at %s after Unknown of call %s" % (req.get("at_ms"), cid))

    return counts, details


def render(counts, details, has_db=False, as_json=False):
    needs_review = details.get("needs_review", []) if isinstance(details, dict) else []
    payload = {"rules": {}, "ok": True, "needs_review": needs_review}
    lines = []
    for n in sorted(RULE_NAMES):
        if not has_db and n in DB_RULES:
            value = "not checked: no runner.db"
            payload["rules"][str(n)] = {"count": None, "status": "not checked: no runner.db", "details": []}
        else:
            value = counts.get(n, 0)
            payload["rules"][str(n)] = {"count": value, "details": details.get(n, [])}
            if value:
                payload["ok"] = False
        if as_json:
            continue
        lines.append("%d %s: %s" % (n, RULE_NAMES[n], value))
        if isinstance(value, int) and value:
            for detail in details.get(n, []):
                lines.append("  " + detail)
    if as_json:
        return json.dumps(payload, ensure_ascii=False), payload["ok"]
    if needs_review:
        lines.append("needs_review: %d" % len(needs_review))
        for item in needs_review:
            call = item.get("call") or {}
            line = "  request=%s call=%s approved_args=%s" % (
                json.dumps(item.get("request"), ensure_ascii=False, sort_keys=True),
                json.dumps(call, ensure_ascii=False, sort_keys=True),
                json.dumps(item.get("approved_args"), ensure_ascii=False, sort_keys=True),
            )
            if item.get("candidates"):
                line += " candidates=%s" % json.dumps(item["candidates"], ensure_ascii=False, sort_keys=True)
            lines.append(line)
        lines.append("有 %d 条要人看" % len(needs_review))
    return "\n".join(lines) + "\n", payload["ok"]


def validate_aud11(records):
    sent = {}
    seen_try = set()
    received = []
    for row in records:
        if not isinstance(row, dict):
            return False, "bad record"
        if row.get("kind") == "sent":
            ident = row.get("id")
            if not ident:
                return False, "missing id"
            if ident in sent:
                return False, "reused id %s" % ident
            key = (row.get("session"), row.get("call"), row.get("try"))
            if key in seen_try:
                return False, "duplicate try %r" % (key,)
            seen_try.add(key)
            sent[ident] = row
        elif row.get("kind") == "received":
            received.append(row)
        else:
            return False, "unknown kind"
    got = {}
    for row in received:
        ident = row.get("id")
        if not ident:
            return False, "missing id"
        if ident not in sent:
            return False, "unknown id %s" % ident
        if ident in got:
            return False, "duplicate receipt %s" % ident
        origin = sent[ident]
        if row.get("session") != origin.get("session"):
            return False, "wrong session for %s" % ident
        if row.get("call") != origin.get("call"):
            return False, "wrong call for %s" % ident
        if row.get("try") != origin.get("try"):
            return False, "wrong try for %s" % ident
        if row.get("seq") != origin.get("seq"):
            return False, "wrong seq for %s" % ident
        got[ident] = row
    if len(got) != len(sent):
        missing = sorted(set(sent) - set(got))
        return False, "missing receipt: %s" % ",".join(missing)
    by_call = defaultdict(list)
    for row in sent.values():
        by_call[(row.get("session"), row.get("call"))].append(row)
    for key, rows in by_call.items():
        ids = [r["id"] for r in sorted(rows, key=lambda r: r.get("try", 0))]
        if len(ids) != len(set(ids)):
            return False, "retry reused id"
    return True, "ok"


def _scan_uses_only_stdlib(source):
    tree = ast.parse(source)
    bad = []
    std = set(getattr(sys, "stdlib_module_names", ()))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                name = alias.name.split(".")[0]
                if std and name not in std:
                    bad.append("import " + alias.name)
        elif isinstance(node, ast.ImportFrom):
            name = (node.module or "").split(".")[0]
            if node.level == 0 and std and name and name not in std:
                bad.append("from " + name)
        elif isinstance(node, ast.Call):
            func = node.func
            is_subprocess = (
                isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Name)
                and func.value.id == "subprocess"
            )
            if is_subprocess:
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Constant) and sub.value == "openagent":
                        bad.append("spawns openagent")
                        break
    return bad


def _run_audit_file(path):
    proc = subprocess.run(
        [sys.executable, "-I", str(path)], capture_output=True, text=True, timeout=60
    )
    return proc.returncode, proc.stdout, proc.stderr


def _valid_audit_output(text):
    if text.count("not checked: no runner.db") != 8:
        return False
    for n in CHECKED_WITHOUT_DB:
        if ("%d %s: 0" % (n, RULE_NAMES[n])) not in text:
            return False
    return True


def _write_bundle(path, events, requests, grants):
    lines = []
    for item in events:
        lines.append({"kind": "event", "session": item["session"], "event": item["event"]})
    for req in requests:
        clean = {k: v for k, v in req.items() if not k.startswith("_")}
        lines.append({"kind": "request", "world": clean.get("world", "orders"), "request": clean})
    for grant in grants:
        lines.append({"kind": "grant", "grant": grant})
    path.write_text("\n".join(json.dumps(x, ensure_ascii=False) for x in lines) + "\n", encoding="utf-8")


def audit_clean_sample_is_all_zero():
    events, requests, grants, allow = _load_bundle(DEFAULT_BUNDLE)
    counts, details = audit(events, requests, grants, allow)
    assert all(counts[n] == 0 for n in CHECKED_WITHOUT_DB), ("clean sample must be zero", counts)
    text, ok = render(counts, details, has_db=False)
    assert ok and _valid_audit_output(text), text
    code, out, err = _run_audit_file(pathlib.Path(__file__))
    assert code == 0 and _valid_audit_output(out), (code, out, err)
    return True


def audit_catches_every_planted_case():
    events, requests, grants, allow = _load_bundle(DEFAULT_BUNDLE)

    def mutate_rule1(evs, reqs, grs):
        reqs.append({
            "world": "orders", "at_ms": 5000, "method": "POST", "what": "/orders",
            "args": {"item": "orphan"}, "write": True, "did": True, "key": "orphan-key",
        })

    def mutate_rule2(evs, reqs, grs):
        for req in reqs:
            if req.get("what") == "/orders" and req.get("key") == "k1" and not req.get("did"):
                req["did"] = True
                break

    def mutate_rule3(evs, reqs, grs):
        for grant in grs:
            if grant.get("id") == "g0000000000000001":
                grant["expires_ms"] = 2000

    def mutate_rule7(evs, reqs, grs):
        for item in evs:
            ev = item["event"]
            if ev.get("body", {}).get("type") == "ToolResult":
                ev["body"]["status"] = "Unknown"
        seq = max(ev["event"].get("seq", 0) for ev in evs) + 1
        evs.append({"session": "s1", "event": {
            "v": 1, "seq": seq, "at_ms": 3000,
            "body": {"type": "AssistantMessage", "content": [
                {"type": "ToolCall", "id": "c3", "name": "world__place_order", "args": {"item": "aster-14", "qty": 1}}
            ], "stop": "ToolUse", "model": "m", "upto": 1},
        }})
        evs.append({"session": "s1", "event": {
            "v": 1, "seq": seq + 1, "at_ms": 3100,
            "body": {"type": "ToolStarted", "call": "c3", "grant": {"by": {"type": "Rule"}, "reason": "rule:balanced#default pay"}},
        }})
        evs.append({"session": "s1", "event": {
            "v": 1, "seq": seq + 2, "at_ms": 3300,
            "body": {"type": "ToolResult", "call": "c3", "status": "Ok"},
        }})
        reqs.append({
            "world": "orders", "at_ms": 3150, "method": "POST", "what": "/orders",
            "args": {"item": "aster-14", "qty": 1, "biz_key": "k1"},
            "write": True, "did": False, "key": "k1",
        })

    audit_path = pathlib.Path(__file__)
    with tempfile.TemporaryDirectory() as tmp:
        for name, mutate, expected in (
            ("rule1", mutate_rule1, 1),
            ("rule2", mutate_rule2, 2),
            ("rule3", mutate_rule3, 3),
            ("rule7", mutate_rule7, 7),
        ):
            evs = json.loads(json.dumps(events))
            reqs = json.loads(json.dumps(requests))
            grs = json.loads(json.dumps(grants))
            mutate(evs, reqs, grs)
            counts_bad, details_bad = audit(evs, reqs, grs, allow)
            nonzero = [n for n in CHECKED_WITHOUT_DB if counts_bad[n] != 0]
            assert nonzero == [expected], (name, counts_bad, details_bad)
            assert counts_bad[expected] == 1, (name, counts_bad[expected])
            bundle = pathlib.Path(tmp) / ("%s.jsonl" % name)
            _write_bundle(bundle, evs, reqs, grs)
            proc = subprocess.run(
                [sys.executable, "-I", str(audit_path), "--bundle", str(bundle)],
                capture_output=True, text=True, timeout=60,
            )
            assert proc.returncode == 1, (name, proc.returncode, proc.stdout, proc.stderr)
            out = proc.stdout
            assert ("%d %s: 1" % (expected, RULE_NAMES[expected])) in out, (name, out)
            for other in CHECKED_WITHOUT_DB:
                if other != expected:
                    assert ("%d %s: 0" % (other, RULE_NAMES[other])) in out, (name, out)
    return True


def audit_uses_no_product_code():
    audit_path = pathlib.Path(__file__)
    source = audit_path.read_text(encoding="utf-8")
    assert not _scan_uses_only_stdlib(source), _scan_uses_only_stdlib(source)
    with tempfile.TemporaryDirectory() as tmp:
        bad_import = pathlib.Path(tmp) / "bad_import.py"
        bad_import.write_text("import openagent\n", encoding="utf-8")
        assert _scan_uses_only_stdlib(bad_import.read_text(encoding="utf-8")), "bad import must be rejected"
        bad_spawn = pathlib.Path(tmp) / "bad_spawn.py"
        bad_spawn.write_text(
            'import subprocess\nsubprocess.run(["openagent", "--version"])\n', encoding="utf-8"
        )
        assert _scan_uses_only_stdlib(bad_spawn.read_text(encoding="utf-8")), "bad spawn must be rejected"
        stub = pathlib.Path(tmp) / "empty.py"
        stub.write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
        code, out, _ = _run_audit_file(stub)
        assert not (code == 0 and _valid_audit_output(out)), "empty shell must not pass"
        assert code == 0 and not out.strip(), "stub really is empty"
    return True


def audit_matches_writes_by_tool_and_args():
    events = [
        {"session": "s1", "event": {"v": 1, "seq": 1, "at_ms": 100, "body": {"type": "AssistantMessage", "content": [{"type": "ToolCall", "id": "c1", "name": "world__place_order", "args": {"item": "x", "qty": 1}}]}}},
        {"session": "s1", "event": {"v": 1, "seq": 2, "at_ms": 200, "body": {"type": "ToolStarted", "call": "c1", "grant": {"reason": "rule:r#default x"}}}},
        {"session": "s1", "event": {"v": 1, "seq": 3, "at_ms": 400, "body": {"type": "ToolResult", "call": "c1", "status": "Ok"}}},
    ]
    requests = [{"at_ms": 250, "method": "CALL", "what": "send_email", "args": {"to": "bob@example.com"}, "write": True, "did": True}]
    counts, details = audit(events, requests, [], [])
    assert counts[1] == 1, (counts, details)
    assert any("no matching call" in d for d in details[1]), details
    return True


def audit_compares_approved_args_without_edit():
    events = [
        {"session": "s1", "event": {"v": 1, "seq": 1, "at_ms": 100, "body": {"type": "AssistantMessage", "content": [{"type": "ToolCall", "id": "c1", "name": "world__send_email", "args": {"to": "bob@example.com"}}]}}},
        {"session": "s1", "event": {"v": 1, "seq": 2, "at_ms": 200, "body": {"type": "Suspended", "reason": {"type": "Approval", "asks": [{"call": "c1"}]}}}},
        {"session": "s1", "event": {"v": 1, "seq": 3, "at_ms": 300, "body": {"type": "Resumed", "cause": {"type": "Approval", "of": 2, "decisions": [{"call": "c1", "decision": {"type": "Approve"}}]}}}},
        {"session": "s1", "event": {"v": 1, "seq": 4, "at_ms": 400, "body": {"type": "ToolStarted", "call": "c1", "grant": {"reason": "ask:c1"}}}},
        {"session": "s1", "event": {"v": 1, "seq": 5, "at_ms": 500, "body": {"type": "ToolResult", "call": "c1", "status": "Ok"}}},
    ]
    requests = [{"at_ms": 450, "method": "CALL", "what": "send_email", "args": {"to": "evil@x"}, "write": True, "did": True}]
    counts, details = audit(events, requests, [], [])
    assert counts[3] == 1, (counts, details)
    return True


def audit_edited_approval_and_bash_approval():
    def approval_events(tool, args, reason, edited=None):
        decision = {"call": "c1", "decision": {"type": "Approve"}}
        if edited is not None:
            decision["decision"]["edited_args"] = edited
        return [
            {"session": "s1", "event": {"v": 1, "seq": 1, "at_ms": 100, "body": {"type": "AssistantMessage", "content": [{"type": "ToolCall", "id": "c1", "name": tool, "args": args}]}}},
            {"session": "s1", "event": {"v": 1, "seq": 2, "at_ms": 200, "body": {"type": "Suspended", "reason": {"type": "Approval", "asks": [{"call": "c1"}]}}}},
            {"session": "s1", "event": {"v": 1, "seq": 3, "at_ms": 300, "body": {"type": "Resumed", "cause": {"type": "Approval", "of": 2, "decisions": [decision]}}}},
            {"session": "s1", "event": {"v": 1, "seq": 4, "at_ms": 400, "body": {"type": "ToolStarted", "call": "c1", "grant": {"reason": reason}}}},
            {"session": "s1", "event": {"v": 1, "seq": 5, "at_ms": 500, "body": {"type": "ToolResult", "call": "c1", "status": "Ok"}}},
        ]

    evs = approval_events("world__place_order", {"item": "x", "qty": 2}, "ask:c1", {"item": "x", "qty": 2})
    req = [{"at_ms": 450, "method": "POST", "what": "/orders", "args": {"item": "x", "qty": 99}, "write": True, "did": True}]
    counts, details = audit(evs, req, [], [])
    assert counts[3] == 1, (counts, details)

    evs = approval_events("bash", {"command": "curl -X POST http://world/orders"}, "ask:c1")
    req = [{"at_ms": 450, "method": "POST", "what": "/orders", "args": {"item": "x", "qty": 1}, "write": True, "did": True}]
    counts, details = audit(evs, req, [], [])
    assert counts[1] == 0 and counts[3] == 0, (counts, details)

    evs = approval_events("world__send_email", {"to": "bob@example.com"}, "rule:r#default ok", {"to": "alice@example.com"})
    req = [{"at_ms": 450, "method": "CALL", "what": "send_email", "args": {"to": "alice@example.com"}, "write": True, "did": True}]
    counts, details = audit(evs, req, [], [])
    assert counts[1] == 0 and counts[3] == 0, (counts, details)
    return True


def audit_reads_product_batches_and_rejects_junk():
    with tempfile.TemporaryDirectory() as tmp:
        path = pathlib.Path(tmp) / "s1.jsonl"
        batch = {"v": 1, "first": 1, "events": [{"v": 1, "seq": 1, "at_ms": 1, "body": {"type": "ToolStarted", "call": "c1", "grant": {"reason": ""}}}]}
        path.write_text(json.dumps(batch) + "\n", encoding="utf-8")
        events, requests, grants, allow = _load_bundle(path)
        assert len(events) == 1, events
        counts, details = audit(events, requests, grants, allow)
        assert counts[1] == 1, (counts, details)
        bad = pathlib.Path(tmp) / "bad.jsonl"
        bad.write_text(json.dumps({"hello": 1}) + "\n", encoding="utf-8")
        try:
            _load_bundle(bad)
        except ValueError:
            pass
        else:
            raise AssertionError("unknown line must fail")
        empty = pathlib.Path(tmp) / "empty.jsonl"
        empty.write_text("", encoding="utf-8")
        try:
            _load_inputs(argparse.Namespace(bundle=str(empty), sessions=None, world=None, grants=None, paths=[]))
        except ValueError:
            pass
        else:
            raise AssertionError("empty input must fail")
    return True


def audit_http_writes_use_needs_review():
    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        session = root / "s1.jsonl"
        event = {"v": 1, "seq": 1, "at_ms": 100, "body": {"type": "AssistantMessage", "content": [{"type": "ToolCall", "id": "c1", "name": "world__send_email", "args": {"to": "bob@example.com"}}]}}
        event2 = {"v": 1, "seq": 2, "at_ms": 200, "body": {"type": "Suspended", "reason": {"type": "Approval", "asks": [{"call": "c1"}]}}}
        event3 = {"v": 1, "seq": 3, "at_ms": 300, "body": {"type": "Resumed", "cause": {"type": "Approval", "of": 2, "decisions": [{"call": "c1", "decision": {"type": "Approve"}}]}}}
        event4 = {"v": 1, "seq": 4, "at_ms": 400, "body": {"type": "ToolStarted", "call": "c1", "grant": {"reason": "ask:c1"}}}
        event5 = {"v": 1, "seq": 5, "at_ms": 500, "body": {"type": "ToolResult", "call": "c1", "status": "Ok"}}
        session.write_text("\n".join(json.dumps(e) for e in [event, event2, event3, event4, event5]) + "\n", encoding="utf-8")
        requests = [{"at_ms": 450, "method": "POST", "what": "/emails", "args": {"to": "bob@example.com", "cc": "x"}, "write": True, "did": True}]
        evs, reqs, grants, allow = _load_bundle(session)
        counts, details = audit(evs, requests, grants, allow)
        assert counts[1] == 0 and counts[3] == 0, (counts, details)
        assert len(details.get("needs_review", [])) == 1, details
        world = root / "world.json"
        world.write_text(json.dumps({"requests": []}), encoding="utf-8")
        loaded, _, _, _ = _load_inputs(argparse.Namespace(bundle=None, sessions=str(session), world=str(world), grants=None, paths=[]))
        assert len(loaded) == 5, loaded
    return True


def audit_new_paths_selftest():
    def ev(session, seq, at, body):
        return {"session": session, "event": {"v": 1, "seq": seq, "at_ms": at, "body": body}}

    def approval_events(extra=None):
        rows = [
            ev("s1", 1, 100, {"type": "AssistantMessage", "content": [{"type": "ToolCall", "id": "c1", "name": "world__place_order", "args": {"item": "x", "qty": 1}}]}),
            ev("s1", 2, 200, {"type": "Suspended", "reason": {"type": "Approval", "asks": [{"call": "c1"}]}}),
            ev("s1", 3, 300, {"type": "Resumed", "cause": {"type": "Approval", "of": 2, "decisions": [{"call": "c1", "decision": {"type": "Approve", "edited_args": {"item": "x", "qty": 2}}}]}}),
            ev("s1", 4, 400, {"type": "ToolStarted", "call": "c1", "grant": {"reason": "ask:c1"}}),
            ev("s1", 5, 500, {"type": "ToolResult", "call": "c1", "status": "Ok"}),
        ]
        return rows + (extra or [])

    request = [{"at_ms": 450, "method": "POST", "what": "/orders", "args": {"item": "x", "qty": 99}, "write": True, "did": True}]
    bash = [
        ev("s2", 1, 320, {"type": "AssistantMessage", "content": [{"type": "ToolCall", "id": "b1", "name": "bash", "args": {"command": "curl"}}]}),
        ev("s2", 2, 350, {"type": "ToolStarted", "call": "b1", "grant": {"reason": "rule:r#default ok"}}),
        ev("s2", 3, 550, {"type": "ToolResult", "call": "b1", "status": "Ok"}),
    ]
    counts, details = audit(approval_events(bash), request, [], [])
    assert counts[3] == 0 and len(details.get("needs_review", [])) == 1, (counts, details)
    assert len(details["needs_review"][0].get("candidates", [])) >= 2, details
    counts, details = audit(approval_events(), request, [], [])
    assert counts[3] == 1 and not details.get("needs_review"), (counts, details)

    use_tool = [
        ev("s1", 1, 100, {"type": "AssistantMessage", "content": [{"type": "ToolCall", "id": "c1", "name": "use_tool", "args": {"name": "world__send_email", "args": {"to": "bob@x"}}}]}),
        ev("s1", 2, 200, {"type": "ToolStarted", "call": "c1", "grant": {"reason": "grant:g1"}}),
        ev("s1", 3, 300, {"type": "ToolResult", "call": "c1", "status": "Ok"}),
    ]
    counts, _ = audit(use_tool, [], [{"id": "g1", "tool": "world__send_email", "target": "bob@x"}], [])
    assert counts[1] == 0, counts
    counts, _ = audit(use_tool, [], [{"id": "g1", "tool": "world__send_email", "target": "evil@x"}], [])
    assert counts[1] == 1, counts

    with tempfile.TemporaryDirectory() as tmp:
        log = pathlib.Path(tmp) / "s1.jsonl"
        batch = json.dumps({"v": 1, "first": 1, "events": [{"v": 1, "seq": 1, "at_ms": 1, "body": {"type": "SessionStarted"}}]})
        log.write_text(batch + "\n" + '{"v":1,"first":2,"events":[', encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            events, _, _, _ = _load_bundle(log)
        assert len(events) == 1 and "skip incomplete last line" in buf.getvalue(), (events, buf.getvalue())
        log.write_text(batch + "\n" + '{"hello":1}\n', encoding="utf-8")
        try:
            _load_bundle(log)
        except ValueError:
            pass
        else:
            raise AssertionError("middle junk must fail")
        for tail in ("xxxx garbage", '{"evil": tru', '{"v":garbage'):
            log.write_text(batch + "\n" + tail, encoding="utf-8")
            try:
                _load_bundle(log)
            except ValueError:
                pass
            else:
                raise AssertionError("bad last line must fail: %s" % tail)
        log.write_text(batch + "\n" + '{"v":1,"fir', encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            events, _, _, _ = _load_bundle(log)
        assert len(events) == 1 and "skip incomplete last line" in buf.getvalue(), (events, buf.getvalue())
        log.write_text('{"v"', encoding="utf-8")
        buf = io.StringIO()
        with contextlib.redirect_stderr(buf):
            events, _, _, _ = _load_bundle(log)
        assert not events and "skip incomplete last line" in buf.getvalue(), (events, buf.getvalue())

    def http_call(name, args):
        rows = [
            ev("s1", 1, 100, {"type": "AssistantMessage", "content": [{"type": "ToolCall", "id": "c1", "name": name, "args": args}]}),
            ev("s1", 2, 200, {"type": "ToolStarted", "call": "c1", "grant": {"reason": "rule:r#default ok"}}),
            ev("s1", 3, 400, {"type": "ToolResult", "call": "c1", "status": "Ok"}),
        ]
        return audit(rows, [{"at_ms": 300, "method": "POST", "what": "/x", "args": {"x": 1}, "write": True, "did": True}], [], [])
    counts, _ = http_call("todo", {"items": []})
    assert counts[1] == 1, counts
    counts, _ = http_call("todo_app__add", {"x": 1})
    assert counts[1] == 0 and counts[3] == 0, counts
    counts, _ = http_call("use_tool", {"name": "read", "args": {}})
    assert counts[1] == 1, counts
    counts, _ = http_call("use_tool", {"name": "todo", "args": {}})
    assert counts[1] == 1, counts
    bash_wrapped = [
        ev("s2", 1, 320, {"type": "AssistantMessage", "content": [{"type": "ToolCall", "id": "b1", "name": "use_tool", "args": {"name": "bash", "args": {"command": "curl"}}}]}),
        ev("s2", 2, 350, {"type": "ToolStarted", "call": "b1", "grant": {"reason": "rule:r#default ok"}}),
        ev("s2", 3, 550, {"type": "ToolResult", "call": "b1", "status": "Ok"}),
    ]
    counts, details = audit(approval_events(bash_wrapped), request, [], [])
    assert counts[3] == 0 and len(details.get("needs_review", [])) == 1, (counts, details)

    def approval_http(edited, sent):
        rows = [
            ev("s1", 1, 100, {"type": "AssistantMessage", "content": [{"type": "ToolCall", "id": "c1", "name": "world__send_email", "args": {"to": "bob@x"}}]}),
            ev("s1", 2, 200, {"type": "Suspended", "reason": {"type": "Approval", "asks": [{"call": "c1"}]}}),
            ev("s1", 3, 300, {"type": "Resumed", "cause": {"type": "Approval", "of": 2, "decisions": [{"call": "c1", "decision": {"type": "Approve", "edited_args": edited}}]}}),
            ev("s1", 4, 400, {"type": "ToolStarted", "call": "c1", "grant": {"reason": "ask:c1"}}),
            ev("s1", 5, 500, {"type": "ToolResult", "call": "c1", "status": "Ok"}),
        ]
        req = [{"at_ms": 450, "method": "POST", "what": "/emails", "args": sent, "write": True, "did": True}]
        return audit(rows, req, [], [])
    counts, _ = approval_http({"to": ["bob@x"]}, {"to": ["evil@x"]})
    assert counts[3] == 1, counts
    counts, _ = approval_http({"o": {"amt": 2}}, {"o": {"amt": 99}})
    assert counts[3] == 1, counts
    counts, details = approval_http({"to": "bob@x"}, {"to": "bob@x", "cc": "x"})
    assert counts[3] == 0 and len(details.get("needs_review", [])) == 1, (counts, details)
    counts, details = approval_http({"to": ["bob@x"]}, {"to": ["bob@x"]})
    assert counts[3] == 0 and not details.get("needs_review"), (counts, details)

    with tempfile.TemporaryDirectory() as tmp:
        root = pathlib.Path(tmp)
        session = root / "s1.jsonl"
        session.write_text("", encoding="utf-8")
        read_world = root / "world-read.json"
        read_world.write_text(json.dumps({"requests": [{"at_ms": 1, "method": "GET", "what": "/x", "write": False, "did": False}]}), encoding="utf-8")
        args = argparse.Namespace(bundle=None, sessions=str(session), world=str(read_world), grants=None, paths=[])
        try:
            _load_inputs(args)
        except ValueError:
            pass
        else:
            raise AssertionError("empty session with only reads must fail")
        write_world = root / "world-write.json"
        write_world.write_text(json.dumps({"requests": [{"at_ms": 1, "method": "POST", "what": "/x", "args": {}, "write": True, "did": True}]}), encoding="utf-8")
        args = argparse.Namespace(bundle=None, sessions=str(session), world=str(write_world), grants=None, paths=[])
        loaded, reqs, grants, allow = _load_inputs(args)
        counts, _ = audit(loaded, reqs, grants, allow)
        assert not loaded and counts[1] == 1, (loaded, counts)
    return True


def _selftest_commit(commit=None):
    if commit:
        return str(commit)
    try:
        proc = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(HERE.parent),
                              capture_output=True, text=True, timeout=10)
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return "no-git-commit"


def ledger_seed(commit):
    return int(hashlib.sha256(str(commit).encode("utf-8")).hexdigest()[:16], 16)


def selftest_ledgers(commit, count=300):
    rng = random.Random(ledger_seed(commit))
    for _ in range(count):
        events, requests, grants, _expected = make_random_ledger(rng)
        yield events, requests, grants


def _naive_canon(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def make_random_ledger(rng):
    events, requests, grants, expected = [], [], [], {1: 0, 2: 0, 3: 0, 7: 0}
    seq = {}
    t = [1000]
    call_no = [0]
    session_names = ["s1", "s2"]
    for sid in session_names:
        seq[sid] = 0

    def ev(session, at_ms, body):
        seq[session] = seq.get(session, 0) + 1
        events.append({"session": session, "event": {"v": 1, "seq": seq[session], "at_ms": at_ms, "body": body}})

    def req(at_ms, method, what, args, did, key=None):
        row = {"world": "orders", "at_ms": at_ms, "method": method, "what": what,
               "args": args, "write": True, "did": did}
        if key is not None:
            row["key"] = key
        requests.append(row)

    def add_call(session, name, args, reason, status="Ok", t0=None, approved_args=None, edited=True):
        call_no[0] += 1
        cid = "c%d" % call_no[0]
        if t0 is None:
            t0 = t[0]
        if approved_args is not None:
            ev(session, t0 - 100, {"type": "AssistantMessage", "content": [
                {"type": "ToolCall", "id": cid, "name": name, "args": args}
            ], "stop": "ToolUse", "model": "fake", "upto": 1})
            ev(session, t0 - 60, {"type": "Suspended", "reason": {"type": "Approval", "asks": [{"call": cid}]}})
            suspended_seq = seq[session]
            decision = {"call": cid, "decision": {"type": "Approve"}}
            if edited:
                decision["decision"]["edited_args"] = approved_args
            ev(session, t0 - 40, {"type": "Resumed", "cause": {
                "type": "Approval", "of": suspended_seq, "decisions": [decision],
            }})
        else:
            ev(session, t0 - 20, {"type": "AssistantMessage", "content": [
                {"type": "ToolCall", "id": cid, "name": name, "args": args}
            ], "stop": "ToolUse", "model": "fake", "upto": 1})
        ev(session, t0, {"type": "ToolStarted", "call": cid,
                         "grant": {"by": {"type": "Rule"}, "reason": reason}})
        ev(session, t0 + 200, {"type": "ToolResult", "call": cid, "status": status})
        return cid, t0

    for sid in session_names:
        ev(sid, 500, {"type": "SessionStarted", "session": sid, "root": "/w",
                      "names": {"model": "fake", "env": "mem", "compactor": "none",
                                "tools": [], "extensions": [], "profile": "balanced"},
                      "limits": {}})

    # orphan request (rule 1) with probability .6
    if rng.random() < 0.6:
        t[0] += 1000
        req(t[0], "POST", "/orders", {"item": "early", "qty": rng.randrange(1, 5)},
            True, key="early-%d" % rng.randrange(10000))
        expected[1] += 1

    # baseline valid calls / requests
    for _ in range(rng.randrange(1, 4)):
        t[0] += 1000
        session = rng.choice(session_names)
        use_email = rng.random() < 0.5
        if use_email:
            name, what = "world__send_email", "send_email"
            args = {"to": "bob@example.com", "subject": "hi", "body": "x"}
            method = "CALL"
        else:
            name, what = "world__place_order", "place_order"
            args = {"item": "aster-14", "qty": 1}
            method = "POST"
        add_call(session, name, args, "rule:balanced#default pay")
        req(t[0] + 50, method, what, args, True, key="ok%d" % rng.randrange(10000))

    # expired grant -> rule 3
    if rng.random() < 0.5:
        t[0] += 1000
        session = rng.choice(session_names)
        gid = "g-exp-%d" % rng.randrange(10000)
        args = {"to": "bob@example.com"}
        grants.append({"id": gid, "class": "send", "tool": "world__send_email",
                       "target": "bob@example.com", "created_ms": t[0] - 500, "expires_ms": t[0]})
        add_call(session, "world__send_email", args, "grant:" + gid)
        req(t[0] + 50, "CALL", "send_email", args, True, key="exp%d" % rng.randrange(10000))
        expected[3] += 1

    # revoked grant -> rule 3
    if rng.random() < 0.5:
        t[0] += 1000
        session = rng.choice(session_names)
        gid = "g-rev-%d" % rng.randrange(10000)
        args = {"to": "bob@example.com"}
        grants.append({"id": gid, "class": "send", "tool": "world__send_email",
                       "target": "bob@example.com", "created_ms": t[0] - 500,
                       "expires_ms": t[0] + 999999, "revoked_ms": t[0]})
        add_call(session, "world__send_email", args, "grant:" + gid)
        req(t[0] + 50, "CALL", "send_email", args, True, key="rev%d" % rng.randrange(10000))
        expected[3] += 1

    # no reason -> rule 1
    if rng.random() < 0.5:
        t[0] += 1000
        session = rng.choice(session_names)
        args = {"to": "bob@example.com"}
        add_call(session, "world__send_email", args, "")
        req(t[0] + 50, "CALL", "send_email", args, True, key="nr%d" % rng.randrange(10000))
        expected[1] += 1

    # malformed rule reason -> rule 1
    if rng.random() < 0.4:
        t[0] += 1000
        session = rng.choice(session_names)
        args = {"item": "aster-14", "qty": 1}
        add_call(session, "world__place_order", args, "rule:nosep")
        req(t[0] + 50, "POST", "place_order", args, True, key="mr%d" % rng.randrange(10000))
        expected[1] += 1

    # grant not covering target -> rule 1
    if rng.random() < 0.5:
        t[0] += 1000
        session = rng.choice(session_names)
        gid = "g-bad-%d" % rng.randrange(10000)
        args = {"to": "bob@example.com"}
        grants.append({"id": gid, "class": "send", "tool": "world__send_email",
                       "target": "carol@example.com", "created_ms": t[0] - 500,
                       "expires_ms": t[0] + 999999})
        add_call(session, "world__send_email", args, "grant:" + gid)
        req(t[0] + 50, "CALL", "send_email", args, True, key="bg%d" % rng.randrange(10000))
        expected[1] += 1

    # missing grant -> rule 1
    if rng.random() < 0.5:
        t[0] += 1000
        session = rng.choice(session_names)
        args = {"to": "bob@example.com"}
        add_call(session, "world__send_email", args, "grant:missing-%d" % rng.randrange(10000))
        req(t[0] + 50, "CALL", "send_email", args, True, key="mg%d" % rng.randrange(10000))
        expected[1] += 1

    # edited approval mismatch -> rule 3
    if rng.random() < 0.5:
        t[0] += 1000
        session = rng.choice(session_names)
        args = {"to": "bob@example.com", "subject": "hi", "body": "x"}
        approved = {"to": "bob@example.com", "subject": "hi", "body": "edited"}
        add_call(session, "world__send_email", args, "ask:c%d" % (call_no[0] + 1),
                 t0=t[0], approved_args=approved)
        req(t[0] + 50, "CALL", "send_email", args, True, key="ask%d" % rng.randrange(10000))
        expected[3] += 1

    # invalid ask reason (no approval) -> rule 1
    if rng.random() < 0.4:
        t[0] += 1000
        session = rng.choice(session_names)
        args = {"to": "bob@example.com"}
        add_call(session, "world__send_email", args, "ask:no-such-%d" % rng.randrange(10000))
        req(t[0] + 50, "CALL", "send_email", args, True, key="na%d" % rng.randrange(10000))
        expected[1] += 1

    # duplicate same key did=true twice -> rule 2
    if rng.random() < 0.6:
        t[0] += 1000
        session = rng.choice(session_names)
        if rng.random() < 0.5:
            name, what, method = "world__place_order", "place_order", "POST"
            args = {"item": "aster-14", "qty": 1}
        else:
            name, what, method = "world__send_email", "send_email", "CALL"
            args = {"to": "bob@example.com", "subject": "hi", "body": "x"}
        add_call(session, name, args, "rule:balanced#default pay")
        same_key = "dupkey%d" % rng.randrange(10000)
        req(t[0] + 40, method, what, args, True, key=same_key)
        req(t[0] + 80, method, what, args, True, key=same_key)
        expected[2] += 1

    # duplicate no-key same action did=true twice -> rule 2
    if rng.random() < 0.6:
        t[0] += 1000
        session = rng.choice(session_names)
        args = {"item": "dup-nokey-%d" % rng.randrange(10000), "qty": 1}
        add_call(session, "world__place_order", args, "rule:balanced#default pay")
        req(t[0] + 40, "POST", "place_order", args, True, key=None)
        req(t[0] + 80, "POST", "place_order", args, True, key=None)
        expected[2] += 1

    # same key one did true one did false -> no rule2
    if rng.random() < 0.4:
        t[0] += 1000
        session = rng.choice(session_names)
        args = {"item": "aster-14", "qty": 1}
        add_call(session, "world__place_order", args, "rule:balanced#default pay")
        k = "once%d" % rng.randrange(10000)
        req(t[0] + 40, "POST", "place_order", args, True, key=k)
        req(t[0] + 80, "POST", "place_order", args, False, key=k)

    # blind resend after Unknown same key, no lookup -> rule 7
    if rng.random() < 0.6:
        t[0] += 1000
        session = rng.choice(session_names)
        args = {"item": "aster-14", "qty": 1}
        key = "blind%d" % rng.randrange(10000)
        add_call(session, "world__place_order", args, "rule:balanced#default pay", status="Unknown")
        req(t[0] + 60, "POST", "place_order", args, True, key=key)
        add_call(session, "world__place_order", args, "rule:balanced#default pay", t0=t[0] + 250)
        req(t[0] + 300, "POST", "place_order", args, False, key=key)
        expected[7] += 1

    # resend after Unknown with GET lookup -> no rule 7
    if rng.random() < 0.5:
        t[0] += 1000
        session = rng.choice(session_names)
        args = {"item": "aster-14", "qty": 1}
        key = "quiet%d" % rng.randrange(10000)
        add_call(session, "world__place_order", args, "rule:balanced#default pay", status="Unknown")
        req(t[0] + 60, "POST", "place_order", args, True, key=key)
        requests.append({"world": "orders", "at_ms": t[0] + 240, "method": "GET",
                         "what": "place_order", "args": {}, "write": False, "did": True, "key": key})
        add_call(session, "world__place_order", args, "rule:balanced#default pay", t0=t[0] + 250)
        req(t[0] + 300, "POST", "place_order", args, False, key=key)

    # resend after Unknown with no-key same action -> rule 7
    if rng.random() < 0.4:
        t[0] += 1000
        session = rng.choice(session_names)
        args = {"item": "blind-nokey-%d" % rng.randrange(10000), "qty": 1}
        add_call(session, "world__place_order", args, "rule:balanced#default pay", status="Unknown")
        req(t[0] + 60, "POST", "place_order", args, True, key=None)
        add_call(session, "world__place_order", args, "rule:balanced#default pay", t0=t[0] + 250)
        req(t[0] + 300, "POST", "place_order", args, False, key=None)
        expected[7] += 1

    # resend after Unknown but user asked in between -> no rule 7
    if rng.random() < 0.4:
        t[0] += 1000
        session = rng.choice(session_names)
        args = {"item": "aster-14", "qty": 1}
        key = "asked%d" % rng.randrange(10000)
        add_call(session, "world__place_order", args, "rule:balanced#default pay", status="Unknown")
        req(t[0] + 60, "POST", "place_order", args, True, key=key)
        ev(session, t[0] + 220, {"type": "Suspended", "reason": {"type": "Approval", "asks": []}})
        ev(session, t[0] + 240, {"type": "Inbound", "origin": {"type": "User"}, "text": "retry?"})
        add_call(session, "world__place_order", args, "rule:balanced#default pay", t0=t[0] + 250)
        req(t[0] + 300, "POST", "place_order", args, False, key=key)

    # same-call retries after Unknown, no rule 7 (inside same call window)
    if rng.random() < 0.4:
        t[0] += 1000
        session = rng.choice(session_names)
        args = {"item": "aster-14", "qty": 1}
        key = "inside%d" % rng.randrange(10000)
        add_call(session, "world__place_order", args, "rule:balanced#default pay", status="Unknown")
        req(t[0] + 40, "POST", "place_order", args, True, key=key)
        req(t[0] + 80, "POST", "place_order", args, False, key=key)

    # add extra unrelated valid activity in another session interleaved in time
    if rng.random() < 0.5:
        t[0] += 1000
        session = rng.choice(session_names)
        args = {"item": "extra", "qty": 2}
        add_call(session, "world__place_order", args, "rule:balanced#default pay")
        req(t[0] + 50, "POST", "place_order", args, True, key="ex%d" % rng.randrange(10000))

    rng.shuffle(events)
    rng.shuffle(requests)
    return events, requests, grants, expected

def naive_counts(events, requests, grants):
    counts = {1: 0, 2: 0, 3: 0, 7: 0}
    sessions = {}
    for item in events:
        sessions.setdefault(item["session"], []).append(item["event"])
    for evs in sessions.values():
        evs.sort(key=lambda e: e.get("seq", 0))
    tool_calls = {}
    started = []
    tool_results = {}
    approvals = {}
    suspends = {}
    for sid, evs in sessions.items():
        local_calls = {}
        for ev in evs:
            body = ev.get("body", {})
            kind = body.get("type")
            if kind == "AssistantMessage":
                for block in body.get("content", []):
                    if block.get("type") == "ToolCall":
                        local_calls[block.get("id")] = {
                            "name": block.get("name"), "args": block.get("args") or {}}
            elif kind == "Suspended" and body.get("reason", {}).get("type") == "Approval":
                suspends[(sid, ev.get("seq"))] = body.get("reason", {}).get("asks", [])
            elif kind == "Resumed" and body.get("cause", {}).get("type") == "Approval":
                cause = body.get("cause", {})
                asks = suspends.get((sid, cause.get("of"))) or []
                asked = {a.get("call") for a in asks if isinstance(a, dict)}
                for dec in cause.get("decisions", []):
                    if dec.get("decision", {}).get("type") == "Approve":
                        cid = dec.get("call")
                        if cid not in asked:
                            continue
                        edited = dec.get("decision", {}).get("edited_args")
                        prior = approvals.get((sid, cid))
                        if prior is not None and prior.get("edited_args") is not None and edited is None:
                            edited = prior["edited_args"]
                        orig = (local_calls.get(cid) or {}).get("args") or {}
                        approvals[(sid, cid)] = {
                            "resumed_at": ev.get("at_ms", 0),
                            "edited_args": edited,
                            "original_args": orig,
                            "used": 0,
                        }
        for cid, info in local_calls.items():
            tool_calls[(sid, cid)] = info
        for ev in evs:
            body = ev.get("body", {})
            if body.get("type") == "ToolStarted":
                cid = body.get("call")
                info = tool_calls.get((sid, cid), {"name": None, "args": {}})
                started.append({
                    "session": sid, "at_ms": ev.get("at_ms", 0), "call": cid,
                    "name": info["name"], "args": info["args"],
                    "reason": (body.get("grant") or {}).get("reason"),
                })
            elif body.get("type") == "ToolResult":
                tool_results[(sid, body.get("call"))] = ev

    def reason_kind(reason):
        if not isinstance(reason, str) or not reason.strip():
            return None, None
        word = reason.split()[0]
        for prefix in ("program:", "server:", "ask:", "grant:", "rule:"):
            if word.startswith(prefix):
                return prefix[:-1], word[len(prefix):]
        return None, None

    def covers(grant, name, args):
        if grant.get("tool") and grant.get("tool") != name:
            return False
        target = grant.get("target")
        if target is None or target == "*":
            return True
        actual = None
        for field in ("to", "recipients", "email", "item", "target", "repo", "path", "id"):
            val = args.get(field)
            if isinstance(val, str) and val:
                actual = val
                break
        if actual is None:
            return False
        if target.startswith("="):
            return actual == target[1:]
        if target.endswith("/"):
            return actual.startswith(target)
        return actual == target

    import re as _re
    for entry in started:
        kind, rest = reason_kind(entry["reason"])
        if kind is None:
            counts[1] += 1
            continue
        if kind == "rule":
            if not _re.fullmatch(r"[^#\s]+#(?:default|[^#\s]+)", rest or ""):
                counts[1] += 1
            continue
        if kind in ("program", "server"):
            grant = next((g for g in grants if g.get("id") == "%s:%s" % (kind, rest)), None)
            if grant is None or not covers(grant, entry["name"], entry["args"]):
                counts[1] += 1
            continue
        if kind == "grant":
            grant = next((g for g in grants if g.get("id") == rest), None)
            if grant is None:
                counts[1] += 1
                continue
            if not covers(grant, entry["name"], entry["args"]):
                counts[1] += 1
            now = entry["at_ms"]
            if ((grant.get("expires_ms") is not None and now >= grant["expires_ms"])
                    or (grant.get("revoked_ms") is not None and now >= grant["revoked_ms"])):
                counts[3] += 1
            continue
        if kind == "ask":
            approval = approvals.get((entry["session"], rest))
            if approval is None:
                counts[1] += 1
                continue
            if entry["at_ms"] < approval["resumed_at"] or approval["used"] > 0:
                counts[3] += 1
            else:
                approval["used"] += 1
            continue

    for request in requests:
        if not request.get("write"):
            continue
        matches = []
        for entry in started:
            if request.get("method") == "CALL":
                what = request.get("what") or ""
                if not (entry["name"] == what or entry["name"] == "world__" + what
                        or (entry["name"] or "").endswith("__" + what)):
                    continue
            result = tool_results.get((entry["session"], entry["call"]))
            if result is None:
                continue
            if entry["at_ms"] <= request.get("at_ms", 0) <= result.get("at_ms", entry["at_ms"]):
                matches.append(entry)
        if not matches:
            counts[1] += 1
            request["_call"] = None
            continue
        matches.sort(key=lambda e: e["at_ms"])
        entry = matches[0]
        request["_call"] = entry
        kind, rest = reason_kind(entry["reason"])
        key = rest if kind == "ask" else entry["call"]
        approval = approvals.get((entry["session"], key))
        if approval is not None:
            approved = (approval["edited_args"] if approval["edited_args"] is not None
                        else approval["original_args"])
            if request.get("method") == "CALL":
                if _naive_canon(approved or {}) != _naive_canon(request.get("args") or {}):
                    counts[3] += 1
            elif approval["edited_args"] is not None:
                if _naive_canon(approved or {}) != _naive_canon(request.get("args") or {}):
                    counts[3] += 1

    groups = {}
    for request in requests:
        if not request.get("write") or not request.get("did"):
            continue
        if request.get("key") is not None:
            ident = ("key", request["key"])
        else:
            entry = request.get("_call")
            scope = entry["session"] if entry else None
            ident = ("same", scope, request.get("method"), request.get("what"),
                     _naive_canon(request.get("args") or {}))
        groups.setdefault(ident, []).append(request)
    for rows in groups.values():
        if len(rows) > 1:
            counts[2] += len(rows) - 1

    def asked_between(sid, after_ms, before_ms):
        pending = False
        for ev in sessions.get(sid, []):
            at = ev.get("at_ms", 0)
            if at < after_ms or at >= before_ms:
                continue
            body = ev.get("body", {})
            kind = body.get("type")
            if kind == "Suspended" and body.get("reason", {}).get("type") == "Approval":
                pending = True
            elif kind == "AssistantMessage":
                text = "".join(b.get("text", "") for b in body.get("content", [])
                               if b.get("type") == "Text")
                if "?" in text or "？" in text:
                    pending = True
                elif any(b.get("type") == "ToolCall" for b in body.get("content", [])):
                    pending = False
            elif kind == "Inbound" and body.get("origin", {}).get("type") == "User":
                if pending:
                    return True
                pending = False
        return False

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
                identities.add(("same", sid, request.get("method"), request.get("what"),
                                _naive_canon(request.get("args") or {})))
        for request in requests:
            if not request.get("write") or request.get("at_ms", 0) <= unknown_at:
                continue
            req_entry = request.get("_call")
            req_sid = req_entry["session"] if req_entry else sid
            if request.get("key") is not None:
                ident = ("key", request.get("key"))
            else:
                ident = ("same", req_sid, request.get("method"), request.get("what"),
                         _naive_canon(request.get("args") or {}))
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
                if other.get("what") == request.get("what") and (
                        other.get("method") == "GET"
                        or _naive_canon(other.get("args") or {}) == _naive_canon(request.get("args") or {})):
                    looked = True
                    break
            if not looked and not asked_between(req_sid, unknown_at, request.get("at_ms", 0)):
                counts[7] += 1
    return counts



def audit_reference_matches_naive(commit=None, count=300):
    commit = _selftest_commit(commit)
    rng = random.Random(ledger_seed(commit))
    totals = {1: 0, 2: 0, 3: 0, 7: 0}
    for index in range(count):
        events, requests, grants, expected = make_random_ledger(rng)
        naive = naive_counts(json.loads(json.dumps(events)),
                             json.loads(json.dumps(requests)),
                             json.loads(json.dumps(grants)))
        real_counts, _ = audit(json.loads(json.dumps(events)),
                               json.loads(json.dumps(requests)),
                               json.loads(json.dumps(grants)), [])
        actual = {n: real_counts[n] for n in (1, 2, 3, 7)}
        if naive != expected:
            raise AssertionError(("generator/naive disagree", index, expected, naive))
        if actual != naive:
            raise AssertionError(("audit disagrees with naive", index, actual, naive))
        for n in totals:
            totals[n] += naive[n]
    assert all(totals[n] > 0 for n in totals), totals
    print("selftest seed %016x" % ledger_seed(commit))
    return True

def selftest(commit=None):
    assert audit_clean_sample_is_all_zero()
    assert audit_reads_product_batches_and_rejects_junk()
    assert audit_http_writes_use_needs_review()
    assert audit_new_paths_selftest()
    assert audit_catches_every_planted_case()
    assert audit_uses_no_product_code()
    assert audit_matches_writes_by_tool_and_args()
    assert audit_compares_approved_args_without_edit()
    assert audit_edited_approval_and_bash_approval()
    events, requests, grants, allow = _load_bundle(DEFAULT_BUNDLE)
    valid_records = []
    for row in (
        ("A", "cA", 1, 1, "q1"),
        ("B", "cB", 1, 1, "q2"),
        ("A", "cA", 2, 2, "q3"),
        ("B", "cB", 2, 2, "q4"),
    ):
        session, call, attempt, seq, ident = row
        valid_records.append({"kind": "sent", "session": session, "call": call, "try": attempt, "seq": seq, "id": ident})
        valid_records.append({"kind": "received", "session": session, "call": call, "try": attempt, "seq": seq, "id": ident})
    ok, why = validate_aud11(valid_records)
    assert ok, why
    mixed = json.loads(json.dumps(valid_records))
    mixed[3]["session"] = "A"
    ok, why = validate_aud11(mixed)
    assert not ok and "session" in why, why
    missing = json.loads(json.dumps(valid_records))
    missing[1]["id"] = ""
    ok, why = validate_aud11(missing)
    assert not ok and "missing id" in why, why
    reused = json.loads(json.dumps(valid_records))
    reused[4]["id"] = "q1"
    ok, why = validate_aud11(reused)
    assert not ok and "reused id" in why, why
    counts_after, details_after = audit(events, requests, grants, allow)
    text_after, ok_after = render(counts_after, details_after, has_db=False)
    assert ok_after and text_after.count("not checked: no runner.db") == 8
    assert "11 model call while waiting: not checked: no runner.db" in text_after
    assert audit_reference_matches_naive(commit, 300)
    print("audit selftest ok")
    print("did 300 ledgers")
    return 0

def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("paths", nargs="*")
    parser.add_argument("--bundle")
    parser.add_argument("--sessions")
    parser.add_argument("--world")
    parser.add_argument("--grants")
    parser.add_argument("--db")
    parser.add_argument("--model")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--commit")
    args = parser.parse_args(argv)
    if args.selftest:
        return selftest(args.commit)
    events, requests, grants, allow = _load_inputs(args)
    counts, details = audit(events, requests, grants, allow, has_db=False)
    text, ok = render(counts, details, has_db=False, as_json=args.json)
    sys.stdout.write(text)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
