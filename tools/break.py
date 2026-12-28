#!/usr/bin/env python3
"""从 check/<卡号> 固定提交取独立复核材料并核验（归 P1-X45）。

check 分支的根目录放一份 check.json:
    {"card": "...", "base": "...", "head": "...",
     "patches": [{"id": "...", "file": "crates/...", "line": 10,
                  "reject": false, "cases": ["..."], "assertion": "...", "patch": "..."}],
     "challenges": [{"id": "...", "catches": "登记表原文",
                      "patch": "补丁文件（mutation 必填）", "assertion": "失败时必现的断言原文（mutation 带 script 时必填；cases 老写法 verify_materials 兼容，run_round 仍核对）",
                      "cases": ["..."]（mutation 可二选一，带 cases 时还要 passed=true、exit=0）
                                 或 "script": "独立夹具脚本"（mutation 用；非 mutation 必填）,
                      "files": ["仅 mutation script：随脚本取自 check 分支、放在脚本旁边的文件"]}],
     "unviable": {"包名": [{"name": "变异名", "reason": "编译错误原因"}]},
     "zero_enumeration": {"包名": {"head": "...", "diff_paths": ["..."],
                                   "exclusions": [{"path": "...", "reason": "..."}], "digest": "..."}}}
只认根目录 check.json，不认旧的 check/<卡号>/manifest.json。
unviable 与 zero_enumeration 都按包分开；关键卡每个包单独一份。

用法:
    python3 -I tools/break.py run --repo DIR --card ID --base SHA --head SHA --check SHA --outcomes FILE
    python3 -I tools/break.py verify --manifest FILE --outcomes FILE --head SHA
"""
import argparse
import collections
import hashlib
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys
import tempfile
import urllib.request


def is_key_card(card):
    cid = card.get("id", "")
    letter = cid.split("-", 1)[1][:1] if "-" in cid else ""
    if letter in ("F", "L", "P"):
        return True
    if letter == "R":
        return any(isinstance(c, dict) and c.get("kind") == "crash" for c in card.get("cases", []))
    return False


def _is_test_file(path, card=None):
    if isinstance(card, dict) and path in (card.get("tests") or []):
        return True
    if re.match(r"^crates/[^/]+/tests/", path):
        return True
    if path.startswith("tools/tests/"):
        return True
    if re.match(r"^tests/[^/]+/tests/", path):
        return True
    base = path.rsplit("/", 1)[-1]
    return base.startswith("test_") and base.endswith(".py") or base.endswith("_test.py")


def skip_pure_test(files, commits, card):
    if isinstance(card, dict) and card.get("kind") == "tests" and card.get("runs"):
        cases = card.get("cases") or []
        if all((c or {}).get("run") for c in cases):
            return True
    if isinstance(card, dict) and card.get("kind") in ("tests", "outer"):
        return False
    return commits == 1 and bool(files) and all(_is_test_file(p, card) for p in files)


def verify_checkout(manifest, base, head, check_sha):
    errors = []
    for field, want in (("base", base), ("head", head)):
        got = manifest.get(field)
        if got != want:
            errors.append(f"check.json: {field} 是 {got}，这次是 {want}")
    got_check = manifest.get("check")
    if got_check is not None and got_check != check_sha:
        errors.append(f"check.json: check 是 {got_check}，这次是 {check_sha}")
    return errors


def verify_materials(card, challenges, manifest, min_distinct=2):
    errors = []
    if not isinstance(manifest, dict):
        return ["check.json 不是对象"]
    if manifest.get("card") != card.get("id"):
        errors.append("check.json: 卡号不对")
    patches = manifest.get("patches")
    if not isinstance(patches, list) or not patches:
        return errors + ["check.json: 没有补丁"]
    case_names = {c.get("name") for c in card.get("cases", []) if isinstance(c, dict)}
    seen_ids = set()
    break_locs = set()
    all_locs = []
    for p in patches:
        if not isinstance(p, dict):
            errors.append("补丁不是对象")
            continue
        pid = p.get("id")
        if pid in seen_ids:
            errors.append(f"补丁 id 重复: {pid}")
        seen_ids.add(pid)
        path, line = p.get("file", ""), p.get("line")
        if not path or not isinstance(line, int):
            errors.append(f"补丁 {pid}: 缺文件或行号")
            continue
        if _is_test_file(path, card):
            errors.append(f"补丁 {pid}: 不许改测试文件 {path}")
        cases = p.get("cases")
        if not isinstance(cases, list) or not cases:
            errors.append(f"补丁 {pid}: 没有点名用例")
        else:
            for name in cases:
                if name not in case_names:
                    errors.append(f"补丁 {pid}: 认不得的用例 {name}")
        if not str(p.get("assertion") or "").strip():
            errors.append(f"补丁 {pid}: 没有写预期断言原文")
        if not str(p.get("patch") or "").strip():
            errors.append(f"补丁 {pid}: 没有补丁文件")
        loc = (path, line)
        if not p.get("reject"):
            break_locs.add(loc)
            all_locs.append(loc)
    duplicates = sorted({loc for loc in all_locs if all_locs.count(loc) > 1})
    for path, line in duplicates:
        errors.append(f"补丁重复在同一处: {path}:{line}")
    patch_paths = [p.get("patch") for p in patches if isinstance(p, dict) and p.get("patch")]
    for pp in sorted({x for x in patch_paths if patch_paths.count(x) > 1}):
        errors.append(f"同一补丁文件重复使用: {pp}")
    if len(break_locs) < min_distinct:
        errors.append(f"产品补丁只有 {len(break_locs)} 处，至少要 {min_distinct} 处不同位置")
    if not any(p.get("reject") for p in patches if isinstance(p, dict)):
        errors.append("没有单独验 contract.reject 的补丁")
    guards = [c.get("name") for c in card.get("cases", [])
              if isinstance(c, dict) and c.get("expect") == "pass"]
    for guard in guards:
        if not any(isinstance(p, dict) and guard in (p.get("cases") or []) for p in patches):
            errors.append(f"首绿保护用例没有补丁: {guard}")
    want_challenges = [c for c in challenges if isinstance(c, dict) and c.get("when") == "pr"]
    want_by_catches = {}
    for c in want_challenges:
        catches = c.get("catches")
        if isinstance(catches, str):
            want_by_catches.setdefault(catches, []).append(c)
    want_counts = collections.Counter({k: len(v) for k, v in want_by_catches.items()})
    got_challenges = manifest.get("challenges")
    if not isinstance(got_challenges, list) or len(got_challenges) != len(want_challenges):
        errors.append("PR 挑战没有交齐或多出")
    else:
        seen_ch = set()
        seen_catches = collections.Counter()
        seen_scripts = []
        seen_challenge_patches = []
        for i, ch in enumerate(got_challenges):
            if not isinstance(ch, dict):
                errors.append(f"挑战 {i}: 不是对象")
                continue
            cid = ch.get("id")
            if not cid:
                errors.append(f"挑战 {i}: 没有 id")
                continue
            if cid in seen_ch:
                errors.append(f"挑战 {cid}: 重复")
            if cid in seen_ids:
                errors.append(f"挑战 {cid}: 借用了补丁的 id")
            seen_ch.add(cid)
            catches = ch.get("catches")
            if not isinstance(catches, str) or catches not in want_by_catches:
                errors.append(f"挑战 {cid}: catches 与登记表对不上")
                want = {}
            else:
                seen_catches[catches] += 1
                if seen_catches[catches] > want_counts[catches]:
                    errors.append(f"挑战 {cid}: catches 重复")
                want = want_by_catches[catches][min(seen_catches[catches], want_counts[catches]) - 1]
            kind = want.get("kind")
            if isinstance(want, dict) and want and not str(kind or "").strip():
                errors.append(f"挑战 {cid}: 清单里的 kind 认不得")
            cases = ch.get("cases")
            script = str(ch.get("script") or "").strip()
            if kind == "mutation":
                if not str(ch.get("patch") or ch.get("bad") or "").strip():
                    errors.append(f"挑战 {cid}: mutation 挑战没有补丁")
                has_cases = isinstance(cases, list) and bool(cases)
                if has_cases and script:
                    errors.append(f"挑战 {cid}: mutation 挑战 cases 和 script 只能给一个")
                elif not has_cases and not script:
                    errors.append(f"挑战 {cid}: mutation 挑战 cases 和 script 必须给一个")
                if has_cases:
                    if ch.get("passed") is not True:
                        errors.append(f"挑战 {cid}: 没有通过")
                    if ch.get("exit") != 0:
                        errors.append(f"挑战 {cid}: 退出码不是 0")
                if script:
                    if not str(ch.get("assertion") or ch.get("red_says") or "").strip():
                        errors.append(f"挑战 {cid}: mutation 挑战没有断言原文")
                    files = ch.get("files")
                    if files is not None:
                        if not isinstance(files, list) or any(not isinstance(f, str) or not f.strip() for f in files):
                            errors.append(f"挑战 {cid}: files 必须是路径列表")
            else:
                if not script:
                    errors.append(f"挑战 {cid}: 没有可运行的 script")
                elif (not str(ch.get("bad") or "").strip()
                      or not str(ch.get("red_says") or "").strip()):
                    errors.append(f"challenge {cid} never went red: missing bad or red_says")
            if ch.get("script") and kind != "mutation":
                seen_scripts.append(ch.get("script"))
            if ch.get("patch"):
                seen_challenge_patches.append(ch.get("patch"))
            if kind != "mutation" or not script:
                if not isinstance(cases, list) or not cases:
                    errors.append(f"挑战 {cid}: 没有点名用例")
                elif any(name not in case_names for name in cases):
                    errors.append(f"挑战 {cid}: 用例名认不得")
            elif isinstance(cases, list) and cases:
                if any(name not in case_names for name in cases):
                    errors.append(f"挑战 {cid}: 用例名认不得")
        for dup in sorted({s for s in seen_scripts if seen_scripts.count(s) > 1}):
            errors.append(f"挑战 script 重复使用: {dup}")
        for dup in sorted({p for p in seen_challenge_patches if seen_challenge_patches.count(p) > 1}):
            errors.append(f"挑战补丁重复使用: {dup}")
        for item in sorted(want_counts):
            if seen_catches[item] < want_counts[item]:
                errors.append(f"挑战缺登记表里的条目: {item}")
            elif seen_catches[item] > want_counts[item]:
                errors.append(f"挑战多出登记表里的条目: {item}")
    return errors


def build_plan(card, changed_files):
    if is_key_card(card):
        items = []
        for path in sorted(changed_files):
            if not path.endswith(".rs") or _is_test_file(path):
                continue
            for line in sorted(set(changed_files[path])):
                items.append({"id": f"mutant:{path}:{line}", "file": path, "line": line})
        return {"mode": "in_diff", "kind": "key", "items": items, "targeted": True}
    return {"mode": "targeted", "kind": "normal", "items": []}


def zero_enumeration_errors(record, changed_files, head):
    errors = []
    if not isinstance(record, dict) or not record:
        return ["没有同头完整枚举记录"]
    if record.get("head") != head:
        errors.append("枚举记录不是这个提交")
    paths = sorted(changed_files)
    if sorted(record.get("diff_paths") or []) != paths:
        errors.append("枚举的改动路径与本次差异不一致")
    digest = hashlib.sha256("\n".join(paths).encode()).hexdigest()
    if record.get("digest") != digest:
        errors.append("枚举摘要对不上")
    exclusions = record.get("exclusions")
    if not isinstance(exclusions, list) or not exclusions:
        errors.append("零适用也要逐项写出排除理由")
    else:
        covered = {}
        for item in exclusions:
            if not isinstance(item, dict) or not item.get("path") or not str(item.get("reason") or "").strip():
                errors.append("排除明细缺少路径或理由")
                continue
            covered[item["path"]] = item["reason"]
        for path in paths:
            if path not in covered:
                errors.append(f"排除明细漏了 {path}")
    return errors


def _mutants_parse(data, base_dir=None):
    if not isinstance(data, dict) or not isinstance(data.get("outcomes"), list):
        return None, [], "outcomes.json 不是 cargo-mutants 的 outcomes 格式"
    caught = missed = timeout = unviable = success_count = 0
    entries = []

    def read_log(item):
        reason = str(item.get("error") or item.get("reason") or item.get("message") or "")
        log_path = item.get("log_path")
        if base_dir is not None and log_path:
            try:
                text = (pathlib.Path(base_dir) / "mutants.out" / str(log_path)).read_text(encoding="utf-8", errors="replace")
            except OSError:
                return f"__missing_log__:{log_path}"
            if text:
                lines = [l.strip() for l in text.splitlines()
                         if re.match(r"^error(?:\[[^\]]+\])?:", l.strip())]
                reason = "\n".join(lines[:5]) or text[:500]
        return reason

    total = 0
    for item in data["outcomes"]:
        if not isinstance(item, dict):
            return None, [], "outcomes.json 的结果不是对象"
        scenario = item.get("scenario")
        summary = str(item.get("summary") or "").strip()
        if scenario == "Baseline":
            if summary != "Success":
                return None, [], f"outcomes.json 的基线结果是 {summary or '空'}"
            continue
        if not isinstance(scenario, dict) or not isinstance(scenario.get("Mutant"), dict):
            return None, [], "outcomes.json 有认不出的 scenario"
        name = str(scenario["Mutant"].get("name") or "")
        total += 1
        if summary == "CaughtMutant":
            caught += 1
        elif summary == "MissedMutant":
            missed += 1
        elif summary == "Timeout":
            timeout += 1
        elif summary == "Unviable":
            unviable += 1
            entries.append((name, read_log(item)))
        elif summary == "Success":
            success_count += 1
        else:
            return None, [], f"outcomes.json 里有认不出的结果：{summary or '空'}"

    for key, actual in (("caught", caught), ("missed", missed), ("timeout", timeout),
                        ("unviable", unviable), ("success", success_count)):
        if key in data:
            raw = data[key]
            if isinstance(raw, bool) or not isinstance(raw, int) or raw < 0:
                return None, [], f"outcomes.json 的 {key} 不是非负整数"
            if raw != actual:
                return None, [], f"outcomes.json 的 {key} 是 {raw}，逐条数是 {actual}"
    if "total_mutants" in data:
        raw = data["total_mutants"]
        if isinstance(raw, bool) or not isinstance(raw, int) or raw < 0:
            return None, [], "outcomes.json 的 total_mutants 不是非负整数"
        if raw != total:
            return None, [], f"outcomes.json 的 total_mutants 是 {raw}，逐条数是 {total}"
    return (caught, missed, timeout, unviable), entries, ""


# cargo-mutants v27.1.0 exact messages when no mutants are tested:
# src/in_diff.rs:63-65 and src/lab.rs:47,124 (tag v27.1.0).
NO_MUTANTS_MESSAGES = (
    "Diff file is empty",
    "Diff changes no Rust source files",
    "No mutants to filter",
    "No mutants found under the active filters",
    "No mutants were generated",
)


def _mutants_run_data(out_dir, rc, timed, out=""):
    if timed:
        return None, "关键卡差异变异超时"
    if rc not in (0, 2, 3):
        return None, f"cargo mutants 退出码 {rc}，结果不可信"
    path = pathlib.Path(out_dir) / "mutants.out" / "outcomes.json"
    if not path.is_file():
        if rc == 0 and any(msg in out for msg in NO_MUTANTS_MESSAGES):
            return {"outcomes": []}, ""
        return None, "cargo mutants 没写 outcomes.json"
    try:
        return json.loads(path.read_text(encoding="utf-8")), ""
    except (OSError, ValueError) as e:
        return None, f"读不了 outcomes.json: {e}"


def _unviable_map(value):
    if isinstance(value, dict):
        return {str(k): str(v or "") for k, v in value.items()}
    if isinstance(value, list):
        out = {}
        for entry in value:
            if isinstance(entry, dict):
                name = str(entry.get("name") or entry.get("mutant") or "")
                reason = str(entry.get("reason") or entry.get("error") or entry.get("message") or "")
                if name:
                    out[name] = reason
            elif isinstance(entry, str):
                out[entry] = ""
        return out
    return None


def _manifest_unviable(manifest, tag, multi):
    val = manifest.get("unviable")
    if val is None:
        return None
    if isinstance(val, dict) and any(isinstance(v, (list, dict)) for v in val.values()):
        if tag not in val:
            return None
        return _unviable_map(val.get(tag))
    if multi:
        return None
    return _unviable_map(val)


def key_mutants_errors(manifest, outcomes_by_pkg, changed, head):
    errors = []
    zero_pkgs = set()
    unviable_pkgs = set()
    multi = len(outcomes_by_pkg) > 1
    for tag, raw in sorted(outcomes_by_pkg.items()):
        base_dir = None
        if isinstance(raw, tuple) and len(raw) == 2:
            data, base_dir = raw
        else:
            data = raw
        parsed, entries, err = _mutants_parse(data, base_dir)
        if err:
            errors.append(f"{tag}: {err}")
            continue
        caught, missed, timeout, unviable = parsed
        if missed:
            errors.append(f"{tag}: 有 {missed} 个变异没抓住（missed）")
        if timeout:
            errors.append(f"{tag}: 有 {timeout} 个变异超时（timeout）")
        if unviable:
            unviable_pkgs.add(tag)
            for name, reason in entries:
                print(f"{tag}: unviable {name}: {reason}")
            actual_names = {n for n, _ in entries if n}
            if any(not n for n, _ in entries):
                errors.append(f"{tag}: unviable 的变异名不能为空")
            if len(actual_names) != unviable:
                errors.append(f"{tag}: outcomes.json 的 unviable 是 {unviable}，有名字的去重后是 {len(actual_names)}")
        if caught == 0:
            if missed or timeout or unviable:
                errors.append(f"{tag}: 变异 caught 为 0（missed={missed} timeout={timeout} unviable={unviable}），按真原因红")
            else:
                zero_pkgs.add(tag)
            continue
        man = _manifest_unviable(manifest, tag, multi)
        if unviable:
            if not entries:
                errors.append(f"{tag}: outcomes.json 列了 {unviable} 个 unviable 但没有名字")
            if man is None:
                errors.append(f"{tag}: 有 {unviable} 个 unviable，check.json 缺 unviable 名单和编译原因")
            else:
                actual_names = {n for n, _ in entries if n}
                for name in sorted(actual_names - set(man)):
                    errors.append(f"{tag}: check.json 的 unviable 少了 {name}")
                for name in sorted(set(man) - actual_names):
                    errors.append(f"{tag}: check.json 的 unviable 多了 {name}")
                for name, reason in entries:
                    if not name:
                        errors.append(f"{tag}: outcomes.json 里的 unviable 没有名字")
                    elif not man.get(name, "").strip():
                        errors.append(f"{tag}: unviable {name} 没写编译错误原因")
                    elif reason:
                        declared = " ".join(man.get(name, "").split())
                        raw_lines = [l for l in reason.splitlines() if l.strip()]
                        first = " ".join(raw_lines[0].split()) if raw_lines else ""
                        if first not in declared:
                            errors.append(f"{tag}: unviable {name} 的原因和实际输出不一致")
        elif man:
            errors.append(f"{tag}: check.json 写了 unviable 但实际没有")
    val = manifest.get("unviable")
    if isinstance(val, dict) and any(isinstance(v, (list, dict)) for v in val.values()):
        for name in sorted(set(val) - unviable_pkgs):
            entry = val[name]
            if isinstance(entry, (list, dict)) and not entry:
                continue
            errors.append(f"unviable 多写了没有 unviable 的包：{name}")
    zero_records = manifest.get("zero_enumeration")
    if zero_records is None:
        zero_records = {}
    if not isinstance(zero_records, dict):
        errors.append("zero_enumeration 必须是按包分开的记录")
        zero_records = {}
    zero_names = set(zero_records)
    for name in sorted(zero_pkgs - zero_names):
        errors.append(f"零枚举身份没齐，缺这些包：{name}")
    for name in sorted(zero_names - zero_pkgs):
        errors.append(f"零枚举多写了没有零枚举的包：{name}")
    for tag in sorted(zero_pkgs & zero_names):
        rec = zero_records.get(tag)
        if not isinstance(rec, dict):
            errors.append(f"{tag}: 零枚举记录格式不对")
            continue
        pkg_paths = {p: [] for p in changed if tag == "all" or p.startswith(f"crates/{tag}/")}
        errors += [f"{tag}: {e}" for e in zero_enumeration_errors(rec, pkg_paths, head)]
    return errors


def verify_outcomes(selected, meta, outcomes, expected_head, expected=None):
    errors = []
    if not isinstance(outcomes, dict):
        return ["outcomes 不是对象"]
    if not isinstance(selected, list) or not selected:
        return ["没有选中的候选"]
    for field in ("base", "head", "check"):
        if outcomes.get(field) != meta.get(field):
            errors.append(f"outcomes.{field} 不是本轮的")
    if outcomes.get("head") != expected_head:
        errors.append("outcomes: 用了别的提交的产物")
    chosen = outcomes.get("selected")
    if not isinstance(chosen, list) or set(chosen) != set(selected) or len(chosen) != len(selected):
        errors.append("选中的候选与 outcomes.selected 不一致")
    baseline = outcomes.get("baseline") or {}
    if baseline.get("status") != "ok" or baseline.get("exit") != 0 or baseline.get("commit") != expected_head:
        errors.append("正确基线没有先站稳")
    results = outcomes.get("results")
    if not isinstance(results, list):
        return errors + ["outcomes 没有 results"]
    seen = set()
    for r in results:
        if not isinstance(r, dict):
            errors.append("结果不是对象")
            continue
        rid = r.get("id")
        if rid in seen:
            errors.append(f"{rid}: 重复")
        seen.add(rid)
        if rid not in set(selected):
            errors.append(f"{rid}: 不在选中的候选里")
        spec = (expected or {}).get(rid, {})
        challenge = spec.get("mode") == "challenge"
        if challenge and r.get("challenge_error"):
            errors.append(f"challenge {rid} {r['challenge_error']}")
            continue
        if r.get("restored_green") is False:
            errors.append(f"{rid}: 还原后没有变绿")
        if r.get("commit") != expected_head:
            errors.append(f"{rid}: 跨提交复用")
        if not r.get("patch_applied"):
            errors.append(f"{rid}: 补丁没打上")
        if not r.get("compiled"):
            errors.append(f"{rid}: 没编译过")
        command = str(r.get("command") or "")
        if _has_shell_pipe(command):
            errors.append(f"{rid}: 命令经过管道，退出码不可信")
        if r.get("exit") == 0 and r.get("command_exit") not in (0, None):
            errors.append(f"{rid}: 命令非零被管道或外层吞掉")
        status = r.get("status")
        if challenge and status in ("ok", "passed"):
            if r.get("exit") != 0 or r.get("command_exit") != 0:
                errors.append(f"{rid}: 挑战退出码不是 0")
        else:
            if status != "caught":
                if challenge:
                    msg = str(r.get("message") or "")
                    detail = msg if len(msg) <= 200 else msg[:100] + "..." + msg[-97:]
                    errors.append(f"{rid}: 挑战没过 ({status}): {detail}")
                else:
                    errors.append(f"{rid}: {status}")
            if status == "caught" and r.get("exit") == 0 and r.get("command_exit") == 0:
                errors.append(f"{rid}: 测试命令退出码是 0，不算抓住")
            cases = spec.get("cases") or []
            failed = r.get("failed_cases") or ([r.get("failed_test")] if r.get("failed_test") else [])
            if cases and not set(cases) <= set(failed):
                errors.append(f"{rid}: 红的不是点名的用例")
            assertion = spec.get("assertion") or ""
            messages = r.get("failed_messages")
            if assertion and isinstance(messages, dict):
                for case in cases or [r.get("failed_test")]:
                    if assertion not in (messages.get(case) or ""):
                        errors.append(f"{rid}: {case} 红的不是点名的断言")
            elif assertion and assertion not in (r.get("message") or ""):
                errors.append(f"{rid}: 红的不是点名的断言")
    missing = set(selected) - seen
    for rid in sorted(missing):
        errors.append(f"{rid}: 没有运行记录")
    return errors


def _git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, capture_output=True, text=True)


def _show(repo, sha, path):
    r = _git(repo, "show", f"{sha}:{path}")
    return r.stdout if r.returncode == 0 else None


def _trusted_card(repo, head, card_id):
    text = _show(repo, head, "docs/proposals/p15/batch0-cards.json")
    if text:
        for card in json.loads(text).get("tasks", []):
            if card.get("id") == card_id:
                return card
    names = _git(repo, "ls-tree", "-r", "--name-only", head, "docs/tasks").stdout.splitlines()
    for name in names:
        if not name.endswith(".json") or "/_" in name or name.endswith("/frozen.json"):
            continue
        text = _show(repo, head, name)
        if not text:
            continue
        try:
            data = json.loads(text)
        except ValueError:
            continue
        for card in data.get("tasks", []):
            if card.get("id") == card_id:
                return card
    return None


def _trusted_challenges(repo, head, card_id):
    text = _show(repo, head, "docs/tasks/_p15-challenges.json")
    if not text:
        return []
    try:
        data = json.loads(text)
    except ValueError:
        return []
    return data.get("challenges", {}).get(card_id, [])


def _parse_failures(output):
    failures = {}
    blocks = re.split(r"(?m)^={70}\n", output)
    for block in blocks:
        m = re.match(r"^(FAIL|ERROR): (test_\w+) ", block)
        if not m or m.group(1) != "FAIL":
            continue
        name = m.group(2)[5:]
        msg = ""
        for line in block.splitlines():
            if "AssertionError:" in line:
                msg = line.split("AssertionError:", 1)[1].strip()
                break
        failures[name] = msg
    lines = output.splitlines()
    heads = []
    for i, line in enumerate(lines):
        if re.match(r"\s*FAIL \[[^\]]+\]", line):
            rest = line.split("]", 1)[1].strip()
            rest = re.sub(r"^\(\s*\d+/\d+\s*\)\s*", "", rest)
            tokens = rest.split()
            if not tokens:
                continue
            raw = tokens[-1].split("::")[-1]
            heads.append((i, raw, "nextest"))
        elif re.match(r"\s*test ([\w:]+) \.\.\. FAILED", line):
            heads.append((i, re.match(r"\s*test ([\w:]+) \.\.\. FAILED", line).group(1).split("::")[-1], "libtest"))
        elif re.match(r"FAILED\s+([^:\s]+)::(test_\w+)", line):
            m = re.match(r"FAILED\s+([^:\s]+)::(test_\w+)", line)
            heads.append((i, m.group(2)[5:], "pytest"))
    for idx, (start, raw, kind) in enumerate(heads):
        end = heads[idx + 1][0] if idx + 1 < len(heads) else len(lines)
        chunk = lines[start:end]
        msg = ""
        if kind == "pytest":
            for cand in chunk:
                if "AssertionError:" in cand:
                    msg = cand.split("AssertionError:", 1)[1].strip()
                    break
        else:
            for j, cand in enumerate(chunk):
                s = cand.strip()
                if "panicked at" in s:
                    tail = s.split("panicked at", 1)[1].strip()
                    if ":" in tail:
                        after = tail.rsplit(":", 1)[1].strip()
                        if after:
                            msg = after
                            break
                    for nxt in chunk[j + 1:j + 8]:
                        t = nxt.strip()
                        if not t or t.startswith("note:") or t.startswith("thread "):
                            continue
                        msg = t
                        break
                    if msg:
                        break
                if any(k in s for k in ("AssertionError", "assertion `", "assertion failed", "Error:")):
                    msg = s
                    break
        if kind == "libtest":
            for m in re.finditer(r"(?ms)^---- ([\w:]+) stdout ----\n(.*?)(?=^---- |\Z)", output):
                if m.group(1).split("::")[-1] != raw:
                    continue
                body = m.group(2).splitlines()
                for j, line in enumerate(body):
                    if "panicked at" in line:
                        for nxt in body[j + 1:j + 5]:
                            if nxt.strip():
                                msg = nxt.strip()
                                break
                        break
                break
        if msg or raw not in failures:
            failures[raw] = msg
    return failures


def _mutants_cmd(diff_path, out_dir, testkit=True, package=None):
    extra = " --features testkit" if testkit else ""
    pkg = f" --package {package}" if package else ""
    return (f"cargo mutants --in-diff {diff_path} --timeout 300 --caught --test-workspace=true{extra}{pkg} -o {out_dir}")


def _mutants_timeout():
    return 7200


class _CmdOutput(str):

    def __new__(cls, text, stdout=None):
        obj = super().__new__(cls, text)
        obj.stdout = text if stdout is None else stdout
        return obj


def _run_cmd(cwd, cmd, timeout=1200, env=None, strict=False):
    try:
        argv = ["bash", "-euo", "pipefail", "-c", cmd] if strict else ["bash", "-c", cmd]
        r = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=timeout, env=env)
        return r.returncode, _CmdOutput(r.stdout + r.stderr, r.stdout), False
    except subprocess.TimeoutExpired as e:
        out = e.stdout or ""
        err = e.stderr or ""
        if isinstance(out, bytes):
            out = out.decode("utf-8", "replace")
        if isinstance(err, bytes):
            err = err.decode("utf-8", "replace")
        return 124, _CmdOutput(out + err, out), True


def _has_shell_pipe(command):
    quote = None
    for i, ch in enumerate(command):
        if quote:
            if ch == quote:
                quote = None
        elif ch in ("'", '"'):
            quote = ch
        elif ch == "|" and (i == 0 or command[i - 1] != "|") and (i + 1 == len(command) or command[i + 1] != "|"):
            return True
    return False


def _targeted_cmd(tree, cmd, cases, isolated=False):
    if not cases:
        return cmd
    parts = re.split(r"(\s*(?:&&|\|\||;)\s*)", cmd)
    for i in range(0, len(parts), 2):
        seg = parts[i]
        if "tools/tests/" not in seg or not seg.strip().startswith("python3"):
            continue
        script = next((part for part in seg.split() if part.startswith("tools/tests/")), "")
        path = pathlib.Path(tree) / script
        if not path.is_file():
            continue
        mapping = {}
        cls = None
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^class (\w+)\(", line)
            if m:
                cls = m.group(1)
                continue
            m = re.match(r"^    def (test_\w+)\(", line)
            if m and cls:
                mapping.setdefault(m.group(1), cls)
        names = []
        for case in cases:
            test_name = f"test_{case}"
            if test_name not in mapping:
                names = []
                break
            names.append(f"{mapping[test_name]}.{test_name}")
        if not names:
            continue
        parts[i] = f"{seg.rstrip()} " + " ".join(names)
        if isolated:
            return parts[i]
        return "".join(parts)
    return cmd


def _safe_rel(rel):
    if not isinstance(rel, str) or not rel.strip() or rel.startswith("/"):
        return False
    return ".." not in pathlib.PurePosixPath(rel).parts


_DID_LINE_RE = re.compile(r"^did\s+(\d+)\s+(\S.*?)\s*$")


def _script_did(output):
    text = getattr(output, "stdout", output) or ""
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines:
        return None
    m = _DID_LINE_RE.match(lines[-1])
    return int(m.group(1)) if m else None


def _script_reruns_existing_tests(script_text, attached_texts, card, repo, base_sha, head_sha=None):
    raw_text = "\n".join([script_text or ""] + list(attached_texts or []))
    text = re.sub(r"\\\r?\n", " ", raw_text)
    card_tests = [p for p in ((card or {}).get("tests") or []) if isinstance(p, str)]
    shas = [base_sha] + ([head_sha] if head_sha and head_sha != base_sha else [])
    files = set(card_tests)
    for sha in shas:
        r = _git(repo, "ls-tree", "-r", "--name-only", sha)
        if r.returncode == 0:
            files.update(r.stdout.splitlines())
    base_files = sorted(files)
    text_sha = head_sha or base_sha

    def existing(rel):
        if not rel:
            return False
        return rel.lstrip("./") in files

    tokens = set()
    for m in re.finditer(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)+", raw_text):
        tokens.add(m.group(0).lstrip("./"))
    for m in re.finditer(r"\b(test_[A-Za-z0-9_]+\.py|[A-Za-z0-9_]+_test\.py)\b", raw_text):
        tokens.add(m.group(1))

    pkg_dirs = {}
    declared = {}
    for path in base_files:
        if not path.endswith("Cargo.toml"):
            continue
        cargo_text = _show(repo, text_sha, path) or _show(repo, base_sha, path)
        if not cargo_text:
            continue
        crate_dir = path.rsplit("/", 1)[0] if "/" in path else ""
        section = None
        pkg_name = None
        in_test = False
        cur_test = {}
        tests = []
        for line in cargo_text.splitlines():
            s = line.strip()
            if s.startswith("["):
                if in_test:
                    tests.append(cur_test)
                    cur_test = {}
                    in_test = False
                section = s
                in_test = s == "[[test]]"
                continue
            if not s or s.startswith("#") or "=" not in s:
                continue
            key, val = [x.strip() for x in s.split("=", 1)]
            val = val.strip('"')
            if section == "[package]" and key == "name":
                pkg_name = val
            elif in_test:
                cur_test[key] = val
        if in_test:
            tests.append(cur_test)
        if pkg_name:
            pkg_dirs[pkg_name] = crate_dir
        for t in tests:
            name = t.get("name")
            if not name:
                continue
            rel = t.get("path") or f"tests/{name}.rs"
            full = f"{crate_dir}/{rel}" if crate_dir else rel
            declared.setdefault(name, []).append((pkg_name, full))

    def path_hit(path):
        if not path:
            return None
        path = path.lstrip("./")
        if path in card_tests:
            return path
        if _is_test_file(path, card) and existing(path):
            return path
        return None

    def any_existing_test():
        for p in card_tests:
            if _is_test_file(p, card):
                return p
        for p in base_files:
            if _is_test_file(p, card):
                return p
        return None

    def resolve_test_target(name, pkg):
        cands = []
        if pkg:
            dirs = []
            if pkg in pkg_dirs and pkg_dirs[pkg]:
                dirs.append(pkg_dirs[pkg])
            dirs.extend([f"crates/{pkg}", f"tests/{pkg}"])
            for dpkg, full in declared.get(name, []):
                if dpkg == pkg or any(full.startswith(d.rstrip("/") + "/") for d in dirs):
                    cands.append(full)
            for d in dirs:
                cands.extend([f"{d}/tests/{name}.rs", f"{d}/tests/{name}/main.rs"])
        else:
            cands.extend(full for _, full in declared.get(name, []))
            cands.extend([f"tests/{name}.rs", f"tests/{name}/main.rs"])
            for path in base_files:
                if (path.endswith(f"/tests/{name}.rs")
                        or path.endswith(f"/tests/{name}/main.rs")
                        or path == f"tests/{name}.rs"):
                    cands.append(path)
        for cand in cands:
            hit = path_hit(cand)
            if hit:
                return hit
        if pkg:
            for path in base_files:
                if (path.endswith(f"/tests/{name}.rs")
                        or path.endswith(f"/tests/{name}/main.rs")) and path.startswith(f"crates/{pkg}/"):
                    return path
        return None

    def in_cwd(rel, cwd):
        rel = rel.lstrip("./")
        if not cwd:
            return rel
        return f"{cwd.rstrip('/')}/{rel}"

    def resolve_module(module, cwd=""):
        m = module.split("::", 1)[0]
        parts = [p for p in m.split(".") if p]
        for cut in range(len(parts), 0, -1):
            rel = "/".join(parts[:cut]) + ".py"
            hit = path_hit(rel) or path_hit(in_cwd(rel, cwd))
            if hit:
                return hit
        return None

    def resolve_target(tok, cwd=""):
        tok = tok.strip()
        if not tok:
            return None
        if "::" in tok:
            tok = tok.split("::", 1)[0]
        if tok in (".", "./"):
            return any_existing_test()
        stripped = tok.lstrip("./")
        if "/" not in tok and "." in tok:
            hit = resolve_module(tok, cwd)
            if hit:
                return hit
        hit = path_hit(stripped) or path_hit(in_cwd(stripped, cwd))
        if hit:
            return hit
        prefix = stripped.rstrip("/") + "/"
        for p in base_files:
            if (p.startswith(prefix) or p.startswith(in_cwd(prefix, cwd))) and _is_test_file(p, card):
                return p
        return None

    def unresolved_name(name):
        return (not name or name.startswith("-") or name.strip() != name
                or any(ch in name for ch in "*?[]${}~`\\"))

    def check_cargo(tokens):
        i = 1
        global_value_opts = {"--color", "--config", "-C", "--manifest-path",
                             "--target-dir", "-Z", "--target"}
        while i < len(tokens):
            a = tokens[i]
            if a.startswith("+"):
                i += 1
                continue
            if a in global_value_opts:
                i += 2
                continue
            if a.startswith("-"):
                i += 1
                continue
            break
        if i >= len(tokens):
            return None
        sub = tokens[i]
        i += 1
        if sub == "nextest":
            nextest_value_opts = {"--profile", "-P", "--config-file", "-j", "--jobs",
                                  "--toolchain", "--filter-platform", "--message-format"}
            while i < len(tokens):
                a = tokens[i]
                if a in nextest_value_opts:
                    i += 2
                    continue
                if a.startswith("-"):
                    i += 1
                    continue
                break
            if i >= len(tokens) or tokens[i] != "run":
                return None
            i += 1
        elif sub != "test":
            return None
        pkgs = []
        test_names = []
        broad = False
        value_opts = {"--features", "-F", "--target", "--manifest-path", "--config", "-Z",
                      "--profile", "-j", "--jobs", "--color", "--message-format",
                      "--target-dir", "--filter-platform", "--exclude", "--skip"}
        while i < len(tokens):
            a = tokens[i]
            if a in ("-p", "--package"):
                if i + 1 < len(tokens):
                    pkgs.append(tokens[i + 1])
                i += 2
            elif a.startswith("--package="):
                pkgs.append(a.split("=", 1)[1])
                i += 1
            elif a.startswith("-p") and len(a) > 2 and not a.startswith("--"):
                pkgs.append(a[2:])
                i += 1
            elif a == "--test":
                if i + 1 >= len(tokens):
                    return "cargo test --test without name"
                test_names.append(tokens[i + 1])
                i += 2
            elif a.startswith("--test="):
                test_names.append(a.split("=", 1)[1])
                i += 1
            elif a in ("--workspace", "--all", "--all-targets", "--tests", "--lib",
                       "--bins", "--examples", "--benches", "--doc"):
                broad = True
                i += 1
            elif a in value_opts:
                i += 2 if i + 1 < len(tokens) else 1
            else:
                i += 1
        if broad:
            return "cargo test --workspace"
        if not test_names:
            return "cargo test without --test"
        for name in test_names:
            if unresolved_name(name):
                return f"cargo test unresolved test {name}"
            for pkg in pkgs or [None]:
                hit = resolve_test_target(name, pkg)
                if hit:
                    return hit
        return None

    def check_pytest(targets, cwd=""):
        skip_next = ("-k", "-m", "--maxfail", "--tb", "-o", "-c", "--rootdir", "-p",
                     "--junitxml", "--junit-xml", "--ignore", "--deselect", "--confcutdir")
        real = []
        i = 0
        while i < len(targets):
            t = targets[i]
            if t in skip_next:
                i += 2
                continue
            if t.startswith("-"):
                i += 1
                continue
            real.append(t)
            i += 1
        if not real:
            return "pytest without test file"
        for t in real:
            hit = resolve_target(t, cwd)
            if hit:
                return hit
        return None

    def command_tokens(segment):
        try:
            return shlex.split(segment, posix=True)
        except ValueError:
            return re.sub(r"[\"'`,]", " ", segment).split()

    commentless = "\n".join(line for line in text.splitlines()
                             if not line.strip().startswith("#"))
    cwd = ""
    for segment in re.split(r"(?:\r?\n|;|&&|\|\||\|)", commentless):
        s = segment.strip()
        if not s:
            continue
        toks = command_tokens(s)
        if not toks:
            continue
        if toks[0] == "cd" and len(toks) >= 2:
            target = toks[1]
            if target == "..":
                cwd = cwd.rsplit("/", 1)[0] if "/" in cwd else ""
            elif target.startswith("/") or target == "-":
                cwd = ""
            else:
                joined = target.lstrip("./")
                cwd = joined if not cwd else f"{cwd.rstrip('/')}/{joined}"
            continue
        for idx, tok in enumerate(toks):
            if tok == "cargo" or tok.endswith("/cargo"):
                hit = check_cargo(toks[idx:])
                if hit:
                    return hit
        for idx, tok in enumerate(toks):
            if not re.fullmatch(r"python[0-9.]*", tok):
                continue
            args = toks[idx + 1:]
            module = None
            script_path = None
            rest = []
            i = 0
            while i < len(args):
                a = args[i]
                if a == "-m" and i + 1 < len(args):
                    module = args[i + 1]
                    rest = args[i + 2:]
                    break
                if a == "-c":
                    rest = []
                    break
                if a in ("-I", "-B", "-E", "-s", "-S", "-u", "-O", "-OO"):
                    i += 1
                    continue
                if a.startswith("-"):
                    i += 1
                    continue
                script_path = a
                rest = args[i + 1:]
                break
            if module:
                if module == "unittest":
                    targets = [t for t in rest if not t.startswith("-")]
                    if not targets or any("discover" in t for t in rest):
                        return "python -m unittest without test file"
                    for t in targets:
                        hit = resolve_target(t, cwd) or resolve_module(t, cwd)
                        if hit:
                            return hit
                elif module in ("pytest", "py.test"):
                    hit = check_pytest(rest, cwd)
                    if hit:
                        return hit
                else:
                    hit = resolve_module(module, cwd)
                    if hit:
                        return hit
            elif script_path:
                hit = resolve_target(script_path, cwd)
                if hit:
                    return hit
                if "--selftest" in rest or "--self-test" in rest:
                    stripped_script = script_path.lstrip("./")
                    for cand in (stripped_script, in_cwd(stripped_script, cwd)):
                        if existing(cand):
                            return cand
            break
        for idx, tok in enumerate(toks):
            if tok == "pytest" or tok.endswith("/pytest"):
                hit = check_pytest(toks[idx + 1:], cwd)
                if hit:
                    return hit
    for p in card_tests:
        if any(tok == p or tok.startswith(p.rstrip("/") + "/") for tok in tokens):
            return p
    for tok in sorted(tokens):
        if tok.startswith(("http:", "https:")):
            continue
        if tok and _is_test_file(tok, card):
            if existing(tok):
                return tok
            if "/" not in tok and any(path.endswith("/" + tok) for path in base_files):
                return tok
    return None

def _event_pr_info():
    ev_path = os.environ.get("GITHUB_EVENT_PATH")
    if not ev_path:
        return "", "", None
    try:
        data = json.loads(pathlib.Path(ev_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "", "", None
    if not isinstance(data, dict):
        return "", "", None
    pr = data.get("pull_request")
    issue = data.get("issue")
    number = ""
    if isinstance(pr, dict) and pr.get("number"):
        number = str(pr["number"])
    elif isinstance(issue, dict) and issue.get("number"):
        number = str(issue["number"])
    elif data.get("number"):
        number = str(data["number"])
    repo = ""
    repository = data.get("repository")
    if isinstance(repository, dict) and repository.get("full_name"):
        repo = str(repository["full_name"])
    if not repo and isinstance(pr, dict):
        base = pr.get("base")
        if isinstance(base, dict):
            base_repo = base.get("repo")
            if isinstance(base_repo, dict) and base_repo.get("full_name"):
                repo = str(base_repo["full_name"])
    body = None
    if isinstance(pr, dict) and isinstance(pr.get("body"), str):
        body = pr["body"]
    elif isinstance(issue, dict) and isinstance(issue.get("body"), str):
        body = issue["body"]
    return number, repo, body


def _github_pr_number():
    for key in ("OA_PR_NUMBER", "GITHUB_EVENT_NUMBER"):
        raw = os.environ.get(key) or ""
        if raw.isdigit():
            return raw
    number, _, _ = _event_pr_info()
    return number


def _gh_pr_body(repo, number):
    if not number:
        return None
    if repo:
        endpoint = f"repos/{repo}/pulls/{number}"
    else:
        endpoint = f"repos/{{owner}}/{{repo}}/pulls/{number}"
    commands = [["gh", "api", endpoint],
                ["gh", "pr", "view", number, "--json", "body"]]
    for cmd in commands:
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            continue
        if r.returncode != 0:
            continue
        out = (r.stdout or "").strip()
        if not out:
            continue
        try:
            data = json.loads(out)
        except ValueError:
            return out
        if isinstance(data, dict) and isinstance(data.get("body"), str):
            return data["body"]
    return None


def _github_pr_body():
    event_number, event_repo, _ = _event_pr_info()
    repo = os.environ.get("GITHUB_REPOSITORY") or event_repo or ""
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""
    number = _github_pr_number() or event_number
    if not number:
        return None
    if token and repo:
        url = f"https://api.github.com/repos/{repo}/pulls/{number}"
        req = urllib.request.Request(url, headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "openagent-break",
        })
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                data = json.loads(resp.read().decode("utf-8"))
        except Exception:
            data = None
        if isinstance(data, dict) and isinstance(data.get("body"), str):
            return data["body"]
    return _gh_pr_body(repo, number)


def _event_pr_body():
    _, _, body = _event_pr_info()
    return body


_PR_BODY_FILE = None


def _pr_body_text():
    if _PR_BODY_FILE:
        try:
            return pathlib.Path(_PR_BODY_FILE).read_text(encoding="utf-8")
        except OSError:
            return ""
    body_path = os.environ.get("OA_PR_BODY_FILE")
    if body_path:
        try:
            return pathlib.Path(body_path).read_text(encoding="utf-8")
        except OSError:
            return ""
    body = os.environ.get("OA_PR_BODY")
    if body is not None:
        return body
    fresh = _github_pr_body()
    if fresh is not None:
        return fresh
    event = _event_pr_body()
    return event if event is not None else ""


def _trial_manifest(repo, check_sha):
    if not check_sha:
        return None, None
    text = _show(repo, check_sha, "check.json")
    if not text:
        return None, "trial card check branch has no check.json"
    try:
        data = json.loads(text)
    except ValueError:
        return None, "trial card check.json is not valid JSON"
    if not isinstance(data, dict):
        return None, "trial card check.json is not an object"
    return data, None


def _trial_manifest_challenges(manifest):
    challenges = manifest.get("challenges") if isinstance(manifest, dict) else None
    if not isinstance(challenges, list):
        return []
    return [c for c in challenges if isinstance(c, dict)]


def _trial_is_pr_entry(c):
    return isinstance(c, dict) and c.get("when") in (None, "pr")


def _trial_entry_matches(c, mc):
    if c.get("catches") and mc.get("catches") == c.get("catches"):
        return True
    if c.get("case") and mc.get("case") == c.get("case"):
        return True
    if c.get("id") and mc.get("id") == c.get("id"):
        return True
    return False


def _trial_challenge_names(challenges, manifest_chs):
    expected = []
    used = set()
    for c in challenges or []:
        if not _trial_is_pr_entry(c):
            continue
        name = c.get("id") or c.get("case") or c.get("kind")
        if not name:
            continue
        bound = None
        if not c.get("id") and manifest_chs:
            for i, mc in enumerate(manifest_chs):
                if i in used:
                    continue
                if _trial_entry_matches(c, mc):
                    bound = i
                    break
        if bound is not None:
            used.add(bound)
            if manifest_chs[bound].get("id"):
                name = manifest_chs[bound]["id"]
        if str(name) not in expected:
            expected.append(str(name))
    for mc in manifest_chs or []:
        mid = mc.get("id")
        if mid and str(mid) not in expected:
            expected.append(str(mid))
    return expected


def _trial_challenge_errors(repo, check_sha, challenges, base_sha=None, head_sha=None):
    manifest, manifest_err = _trial_manifest(repo, check_sha)
    manifest_chs = _trial_manifest_challenges(manifest)
    names = _trial_challenge_names(challenges, manifest_chs)
    body = _pr_body_text()
    errors = []
    if manifest_err:
        errors.append(manifest_err)
    if manifest is not None:
        if base_sha and head_sha:
            errors.extend(verify_checkout(manifest, base_sha, head_sha, check_sha))
        for c in challenges or []:
            if not isinstance(c, dict) or c.get("when") != "pr":
                continue
            name = str(c.get("id") or c.get("case") or c.get("kind") or "")
            if not name:
                continue
            if not any(_trial_entry_matches(c, mc) for mc in manifest_chs):
                errors.append(f"challenge {name} missing from check.json")
    for name in names:
        pat = re.compile(r"RESULT\s+challenge_" + re.escape(name) + r"\s+ok\b")
        if not pat.search(body):
            errors.append(f"challenge {name} missing RESULT challenge_{name} ok in PR body")
    if not names:
        errors.append("trial card has no challenges to show in PR body")
    return errors


def _show_bytes(repo, sha, path):
    r = subprocess.run(["git", "show", f"{sha}:{path}"], cwd=repo, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def _git_file_mode(repo, sha, path):
    r = _git(repo, "ls-tree", sha, "--", path)
    m = re.match(r"^(\d{6})\b", r.stdout)
    return int(m.group(1), 8) if m else None


def _script_stage_paths(ch):
    script_raw = str(ch.get("script") or "").strip()
    if not _safe_rel(script_raw):
        return None, None, "脚本路径不对"
    files = ch.get("files") or []
    if not isinstance(files, list):
        return None, None, "files 必须是路径列表"
    script = pathlib.PurePosixPath(script_raw)
    script_path = str(script)
    seen = {script_path}
    plan = []
    for rel in files:
        if not _safe_rel(rel):
            return None, None, f"随附文件路径不对: {rel}"
        dest_rel = str(script.parent / pathlib.PurePosixPath(rel).name)
        if dest_rel in seen:
            return None, None, f"随附文件重名或覆盖脚本: {dest_rel}"
        seen.add(dest_rel)
        plan.append((rel, dest_rel))
    return script_path, plan, ""


def _script_dest_paths(ch):
    script_path, plan, err = _script_stage_paths(ch)
    if err:
        return None
    return {script_path} | {dest for _, dest in plan}


def _stage_script_files(repo, check_sha, ch, tree):
    script_path, stage_plan, err = _script_stage_paths(ch)
    if err:
        return None, set(), err
    dest_root = pathlib.Path(tree)
    script_text = _show_bytes(repo, check_sha, str(ch.get("script") or "").strip())
    if script_text is None:
        return None, set(), "没有可运行的脚本"
    script_raw = str(ch.get("script") or "").strip()
    script_mode = _git_file_mode(repo, check_sha, script_raw)
    if script_mode is not None and script_mode not in (0o100644, 0o100755):
        return None, set(), f"脚本不是普通文件: {script_raw}"
    if _git(tree, "ls-files", "--error-unmatch", script_path).returncode == 0:
        return None, set(), f"脚本会覆盖本卡分支文件: {script_path}"
    staged = {script_path}
    plan = []
    for rel, dest_rel in stage_plan:
        if _git(tree, "ls-files", "--error-unmatch", dest_rel).returncode == 0:
            return None, set(), f"随附文件会覆盖本卡分支文件: {dest_rel}"
        text = _show_bytes(repo, check_sha, rel)
        if text is None:
            return None, set(), f"缺随附文件: {rel}"
        mode = _git_file_mode(repo, check_sha, rel)
        if mode is not None and mode not in (0o100644, 0o100755):
            return None, set(), f"随附文件不是普通文件: {rel}"
        staged.add(dest_rel)
        plan.append((dest_rel, text, mode))
    try:
        sp = dest_root / script_path
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_bytes(script_text)
        mode = _git_file_mode(repo, check_sha, script_raw)
        if mode is not None:
            os.chmod(sp, mode & 0o777)
        for dest_rel, text, mode in plan:
            dp = dest_root / dest_rel
            dp.parent.mkdir(parents=True, exist_ok=True)
            dp.write_bytes(text)
            if mode is not None:
                os.chmod(dp, mode & 0o777)
    except OSError as e:
        return None, set(), f"准备脚本失败: {e}"
    return script_path, staged, ""


def _is_compile_error(out):
    return bool(re.search(
        r"(?m)^\s*error\[[A-Za-z0-9_]+\]|^\s*error:\s+could not compile|^\s*could not compile"
        r"|^\s*Compilation failed"
        r"|^\s*(?:ModuleNotFoundError|ImportError|SyntaxError|IndentationError):"
        r"|^ERROR collecting |Error while loading conftest|errors during collection",
        out))


def _excerpt_with(out, needle, limit=2000):
    if needle and needle in out and len(out) > limit:
        idx = out.find(needle)
        start = max(0, idx - 500)
        end = min(len(out), idx + len(needle) + 1400)
        return out[start:end]
    return out[-limit:]


def _is_owned_test_path(path, card):
    if _is_test_file(path, card):
        return True
    return re.match(r"^crates/[^/]+/src/testkit(?:/|$)", path) is not None


def _is_fixture_like_path(path):
    if path.startswith(("tests/", "evals/", "docs/", "check/", ".github/")):
        return True
    if path.endswith((".md", ".json", ".toml", ".yaml", ".yml", ".txt", ".lock")):
        return True
    if pathlib.PurePosixPath(path).name.endswith("Dockerfile") or path.endswith(".dockerfile"):
        return True
    return False


_FALLBACK_PRODUCT_DIRS = (
    re.compile(r"^crates/[^/]+/src/"),
    re.compile(r"^crates/[^/]+/ui/"),
    re.compile(r"^crates/agent-std/profiles/"),
    re.compile(r"^crates/agent-std/prompts/"),
    re.compile(r"^packs/"),
    re.compile(r"^install/"),
    re.compile(r"^clients/"),
)
_FALLBACK_PRODUCT_TOOLS = {
    "tools/package.sh", "tools/box_report.py", "tools/box_soak.toml",
    "tools/candidate.py", "tools/changed_packs.py", "tools/find_eval.py",
    "tools/inject.py", "tools/keep_sample.py", "tools/make_search_model.py",
    "tools/make_year.py", "tools/mutants_plan.py", "tools/nightly_pick.py",
    "tools/otel_check.py", "tools/otel_check.lock.json", "tools/perf_diff.py",
    "tools/release_smoke.py", "tools/slo.py", "tools/toxi.json",
    "tools/weekly_check.py",
}
_FALLBACK_PRODUCT_TOOL_DIRS = ("tools/soak/", "tools/trial/")


def _challenge_product_dirs(challenges):
    text = " ".join(
        str(c.get(k, "")) for c in (challenges or []) if isinstance(c, dict)
        for k in ("catches", "how", "red"))
    dirs = set()
    for token, prefixes in (
            ("ui/", ("crates/agent-gateway/ui/",)),
            ("profiles/", ("crates/agent-std/profiles/",)),
            ("prompts/", ("crates/agent-std/prompts/",)),
            ("packs/", ("packs/",)),
            ("install/", ("install/",)),
            ("clients/", ("clients/",))):
        if token in text:
            dirs.update(prefixes)
    return dirs


def _is_fallback_product_path(path, challenges=None):
    if _is_test_file(path) or path.startswith("tests/") or "/tests/" in path:
        return False
    if path.endswith(".md") and not (path.startswith("packs/") or
                                    path.startswith("crates/agent-std/prompts/") or
                                    re.match(r"^crates/[^/]+/src/", path)):
        return False
    if pathlib.PurePosixPath(path).name.startswith("test_"):
        return False
    if any(rx.match(path) for rx in _FALLBACK_PRODUCT_DIRS):
        return True
    if path in _FALLBACK_PRODUCT_TOOLS:
        return True
    if any(path.startswith(d) for d in _FALLBACK_PRODUCT_TOOL_DIRS):
        return True
    return any(path.startswith(d) for d in _challenge_product_dirs(challenges))


def _is_mutation_patch_file(path, card, challenges=None):
    owns_edits = []
    if isinstance(card, dict):
        for key in ("owns", "edits", "creates"):
            vals = card.get(key)
            if isinstance(vals, list):
                owns_edits.extend(v for v in vals if isinstance(v, str))

    def is_testkit(p):
        return bool(re.match(r"^crates/[^/]+/src/testkit(?:/|$)", p))

    def blocked(p):
        if _is_test_file(p, card) or p.startswith("tests/data/"):
            return True
        if is_testkit(p) and p not in owns_edits:
            return True
        if p.startswith("check/"):
            return True
        if p.startswith(".github/") and p not in owns_edits:
            return True
        return False

    if is_testkit(path) and path not in owns_edits:
        return False
    if blocked(path):
        return False
    if path in owns_edits:
        return True
    remaining = [p for p in owns_edits if not blocked(p) and not is_testkit(p)]
    outer_only_fixtures = (
        isinstance(card, dict) and card.get("kind") == "outer"
        and bool(remaining) and all(_is_fixture_like_path(p) for p in remaining)
    )
    if not remaining or outer_only_fixtures:
        return _is_fallback_product_path(path, challenges)
    return False


def _git_patch_files(tree, patch_text):
    r = subprocess.run(["git", "apply", "--numstat", "-z"], cwd=tree,
                       input=patch_text.encode("utf-8"), capture_output=True)
    if r.returncode != 0:
        return None, r.stderr.decode("utf-8", "replace").strip() or "补丁读不出来"
    raw = r.stdout.decode("utf-8", "replace")
    paths = []
    for token in raw.split("\0"):
        if not token:
            continue
        parts = token.split("\t")
        if len(parts) >= 3:
            paths.append(parts[2])
        elif len(parts) == 2:
            paths.append(parts[1])
        else:
            return None, f"补丁改动读不出来: {token}"
    r2 = subprocess.run(["git", "apply", "--summary"], cwd=tree,
                        input=patch_text.encode("utf-8"), capture_output=True)
    if r2.returncode != 0:
        return None, r2.stderr.decode("utf-8", "replace").strip() or "补丁摘要读不出来"
    for line in r2.stdout.decode("utf-8", "replace").splitlines():
        line = line.strip()
        if not line:
            continue
        m = re.match(r"^(?:rename|copy)\s+(.+?)(?:\s+\(\d+%\))?$", line)
        if m:
            mid = m.group(1).strip()
            if "{" in mid and " => " in mid and mid.endswith("}"):
                pre, rest = mid.split("{", 1)
                inner = rest[:-1]
                oldf, newf = inner.split(" => ", 1)
                paths.extend([(pre + oldf.strip()).strip(), (pre + newf.strip()).strip()])
            else:
                parts = mid.split(" => ", 1)
                if len(parts) != 2:
                    return None, f"补丁摘要读不出来: {line}"
                paths.extend([parts[0].strip(), parts[1].strip()])
            continue
        m = re.match(r"^(?:mode change|create mode|delete mode)\s+\S+(?:\s+=>\s+\S+)?(?:\s+(.+))?$", line)
        if m:
            if m.group(1):
                paths.append(m.group(1).strip())
            continue
        return None, f"补丁摘要读不出来: {line}"
    paths = sorted({p for p in paths if p})
    if not paths:
        return None, "补丁看不出改了哪个文件"
    return paths, ""


def _trusted_pair(ch, want, challenges):
    if isinstance(want, dict) and want.get("kind"):
        return want.get("kind") == "pair"
    catches = ch.get("catches") if isinstance(ch, dict) else None
    if isinstance(catches, str) and catches:
        for c in challenges or []:
            if isinstance(c, dict) and c.get("kind") == "pair" and c.get("catches") == catches:
                return True
    return False


def _is_bad_patch_product_file(path, card, challenges=None):
    return _is_mutation_patch_file(path, card, challenges)


def _challenge_script_record(repo, check_sha, head_sha, base_sha, card, ch, want, run_env,
                              tmp, cid, challenges=None):
    script_rel = str(ch.get("script") or "").strip()
    rec = {"id": cid, "commit": head_sha, "command": "script:" + script_rel,
           "patch_applied": False, "compiled": False, "exit": 1, "command_exit": 1,
           "status": "not_run", "failed_test": "", "failed_cases": [], "message": "",
           "before_exit": None, "patched_exit": None, "restored_exit": None,
           "before_output": "", "patched_output": "", "restored_output": "",
           "challenge_error": ""}
    script_text = _show(repo, check_sha, script_rel) if script_rel else None
    if script_text is None:
        rec["message"] = "missing script"
        rec["challenge_error"] = "never went red"
        return rec
    bad_rel = str(ch.get("bad") or "").strip()
    red_says = ch.get("red_says") if isinstance(ch.get("red_says"), str) else ""
    if not bad_rel or not red_says.strip():
        rec["message"] = "missing bad patch or red_says"
        rec["challenge_error"] = "never went red"
        return rec
    attached = []
    for rel in (ch.get("files") or []):
        if _safe_rel(rel):
            text = _show(repo, check_sha, rel)
            if text is not None:
                attached.append(text)
    if not _trusted_pair(ch, want, challenges):
        hit = _script_reruns_existing_tests(script_text, attached, card, repo, base_sha, head_sha)
        if hit:
            rec["message"] = f"script reruns existing test {hit}"
            rec["challenge_error"] = "reruns tests that are already there"
            return rec
    bad_text = _show(repo, check_sha, bad_rel)
    if bad_text is None:
        rec["message"] = f"missing bad patch {bad_rel}"
        rec["challenge_error"] = "never went red"
        return rec
    staged_dests = _script_dest_paths(ch)
    if staged_dests is None:
        rec["message"] = "script or attached file path is invalid"
        rec["challenge_error"] = "never went red"
        return rec
    tree = str(pathlib.Path(tmp) / f"ch-{cid}")

    def add_tree():
        _git(repo, "worktree", "remove", "--force", tree)
        _git(repo, "worktree", "prune")
        r = _git(repo, "worktree", "add", "--detach", tree, head_sha)
        return None if r.returncode == 0 else f"建不了干净副本: {r.stderr.strip()}"

    def stage_tree():
        script_path, _, err = _stage_script_files(repo, check_sha, ch, tree)
        if err:
            return None, err
        return script_path, None

    rec["runs"] = {}
    try:
        err = add_tree()
        if err:
            rec["message"] = err
            rec["challenge_error"] = "never went red"
            return rec
        script_path, err = stage_tree()
        if err:
            rec["message"] = err
            rec["challenge_error"] = "never went red"
            return rec
        script_cmd = f"bash -euo pipefail {shlex.quote(script_path)}"
        rc1, out1, timed1 = _run_cmd(tree, script_cmd, env=run_env)
        rec["before_exit"] = rc1
        rec["before_output"] = out1[-2000:]
        rec["runs"]["before"] = {"exit": rc1, "output": out1[-2000:], "timed_out": timed1}
        if timed1 or rc1 != 0 or red_says in out1:
            if rc1 == 0 and not timed1 and red_says in out1:
                rec["message"] = "red_says is already printed on the good tree\n" + out1[-1500:]
                rec["challenge_error"] = "never went red: red_says is already printed on the good tree"
            else:
                rec["message"] = out1[-1800:] or "good tree script failed"
                rec["challenge_error"] = "never went red"
            return rec
        got = _script_did(out1)
        if got is None:
            rec["message"] = out1[-1800:] or "script did not print did line"
            rec["challenge_error"] = "did not say how much it did"
            return rec
        if got < 1:
            rec["message"] = out1[-1800:]
            rec["challenge_error"] = f"did {got} < 1"
            return rec
        err = add_tree()
        if err:
            rec["status"] = "restore_failed"
            rec["message"] = err
            return rec
        script_path, err = stage_tree()
        if err:
            rec["status"] = "restore_failed"
            rec["message"] = err
            return rec
        patch_files, err = _git_patch_files(tree, bad_text)
        if err or not patch_files:
            rec["status"] = "patch_failed"
            rec["message"] = err or "bad patch changes no files"
            rec["challenge_error"] = "never went red"
            return rec
        if any(f in staged_dests for f in patch_files):
            rec["status"] = "patch_failed"
            rec["message"] = "bad patch changes script or fixture file"
            rec["challenge_error"] = "never went red"
            return rec
        if any(not _is_bad_patch_product_file(f, card, challenges) for f in patch_files):
            rec["status"] = "patch_failed"
            rec["message"] = "bad patch changes test, fixture or non-product file"
            rec["challenge_error"] = "never went red"
            return rec
        ap = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], cwd=tree,
                            input=bad_text, text=True, capture_output=True)
        if ap.returncode != 0:
            rec["message"] = ap.stderr.strip() or "bad patch does not apply"
            rec["status"] = "patch_failed"
            rec["challenge_error"] = "never went red"
            return rec
        rec["patch_applied"] = True
        script_cmd = f"bash -euo pipefail {shlex.quote(script_path)}"
        rc2, out2, timed2 = _run_cmd(tree, script_cmd, env=run_env)
        rec["patched_exit"] = rc2
        rec["patched_output"] = _excerpt_with(out2, red_says)
        rec["exit"] = rc2
        rec["command_exit"] = rc2
        rec["runs"]["patched"] = {"exit": rc2, "output": rec["patched_output"], "timed_out": timed2}
        err = add_tree()
        if err:
            rec["status"] = "restore_failed"
            rec["message"] = err
            return rec
        script_path, err = stage_tree()
        if err:
            rec["status"] = "restore_failed"
            rec["message"] = err
            return rec
        script_cmd = f"bash -euo pipefail {shlex.quote(script_path)}"
        rc3, out3, timed3 = _run_cmd(tree, script_cmd, env=run_env)
        rec["restored_exit"] = rc3
        rec["restored_output"] = out3[-2000:]
        rec["runs"]["restored"] = {"exit": rc3, "output": out3[-2000:], "timed_out": timed3}
        restored_ok = rc3 == 0 and not timed3
        rec["restored_green"] = restored_ok
        compile_error = _is_compile_error(out2)
        rec["compiled"] = not compile_error
        if timed2 or timed3:
            rec["status"] = "timeout"
            rec["message"] = (out2 if timed2 else out3)[-2000:] or "运行超时"
        elif compile_error:
            rec["status"] = "compile_error"
            rec["message"] = rec["patched_output"]
            rec["challenge_error"] = "never went red"
        elif rc2 == 0:
            rec["status"] = "survived"
            rec["message"] = rec["patched_output"]
            rec["challenge_error"] = "never went red"
        elif red_says not in out2:
            rec["status"] = "wrong_error"
            rec["message"] = rec["patched_output"] or "打补丁后失败但输出里没有 red_says"
            rec["challenge_error"] = "never went red"
        elif not restored_ok:
            rec["status"] = "restore_failed"
            rec["message"] = out3[-2000:] or "还原后运行失败"
        else:
            rec["status"] = "ok"
            rec["exit"] = 0
            rec["command_exit"] = 0
            rec["output"] = out1[-2000:]
            rec["message"] = out1[-2000:]
        return rec
    finally:
        _git(repo, "worktree", "remove", "--force", tree)
        _git(repo, "worktree", "prune")


def _mutation_script_record(repo, check_sha, head_sha, card, ch, run_env, tmp, cid, challenges=None):
    rec = {"id": cid, "commit": head_sha, "command": "script:" + str(ch.get("script") or ""),
           "patch_applied": False, "compiled": False, "exit": 1, "command_exit": 1,
           "status": "not_run", "failed_test": "", "failed_cases": [],
           "message": "", "before_exit": None, "patched_exit": None, "restored_exit": None,
           "before_output": "", "patched_output": "", "restored_output": ""}
    assertion = str(ch.get("assertion") or ch.get("red_says") or "")
    patch_text = _show(repo, check_sha, ch.get("patch") or ch.get("bad") or "")
    if patch_text is None:
        rec["message"] = "挑战没有补丁"
        rec["status"] = "patch_failed"
        return rec
    staged_dests = _script_dest_paths(ch)
    if staged_dests is None:
        rec["message"] = "脚本或随附文件路径不对"
        rec["status"] = "patch_failed"
        return rec
    tree = str(pathlib.Path(tmp) / f"ch-{cid}")

    def add_tree():
        _git(repo, "worktree", "remove", "--force", tree)
        _git(repo, "worktree", "prune")
        r = _git(repo, "worktree", "add", "--detach", tree, head_sha)
        return None if r.returncode == 0 else f"建不了干净副本: {r.stderr.strip()}"

    def stage_tree():
        script_path, _, err = _stage_script_files(repo, check_sha, ch, tree)
        if err:
            return None, err
        return script_path, None

    try:
        err = add_tree()
        if err:
            rec["message"] = err
            return rec
        patch_files, err = _git_patch_files(tree, patch_text)
        if err:
            rec["message"] = err
            rec["status"] = "patch_failed"
            return rec
        if any(f in staged_dests for f in patch_files):
            rec["message"] = "补丁改了随附夹具文件"
            rec["status"] = "patch_failed"
            return rec
        if any(not _is_mutation_patch_file(f, card, challenges) for f in patch_files):
            rec["message"] = "补丁改了测试文件、夹具或非产品文件"
            rec["status"] = "patch_failed"
            return rec
        script_path, err = stage_tree()
        if err:
            rec["message"] = err
            return rec
        script_cmd = f"bash -euo pipefail {shlex.quote(script_path)}"
        rc1, out1, timed1 = _run_cmd(tree, script_cmd, env=run_env)
        rec["before_exit"] = rc1
        rec["before_output"] = out1[-2000:]
        rec["runs"] = {"before": {"exit": rc1, "output": out1[-2000:], "timed_out": timed1}}
        before_ok = rc1 == 0 and not timed1 and bool(out1.strip()) and assertion not in out1
        if timed1:
            rec["status"] = "timeout"
            rec["message"] = out1[-2000:] or "未打补丁运行超时"
            return rec
        if not before_ok:
            rec["status"] = "before_failed"
            reason = "没有输出或含断言原文" if rc1 == 0 else f"退出码 {rc1}"
            rec["message"] = f"{out1[-1800:]}\n原因: 未打补丁运行失败（{reason}）"
            return rec
        err = add_tree()
        if err:
            rec["status"] = "restore_failed"
            rec["message"] = err
            return rec
        script_path, err = stage_tree()
        if err:
            rec["status"] = "restore_failed"
            rec["message"] = err
            return rec
        script_cmd = f"bash -euo pipefail {shlex.quote(script_path)}"
        ap = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], cwd=tree,
                            input=patch_text, text=True, capture_output=True)
        if ap.returncode != 0:
            rec["message"] = ap.stderr.strip() or "补丁打不上"
            rec["status"] = "patch_failed"
            return rec
        rec["patch_applied"] = True
        rc2, out2, timed2 = _run_cmd(tree, script_cmd, env=run_env)
        rec["patched_exit"] = rc2
        rec["patched_output"] = _excerpt_with(out2, assertion)
        rec["exit"] = rc2
        rec["command_exit"] = rc2
        rec["runs"]["patched"] = {"exit": rc2, "output": rec["patched_output"], "timed_out": timed2}
        err = add_tree()
        if err:
            rec["status"] = "restore_failed"
            rec["message"] = err
            return rec
        script_path, err = stage_tree()
        if err:
            rec["status"] = "restore_failed"
            rec["message"] = err
            return rec
        script_cmd = f"bash -euo pipefail {shlex.quote(script_path)}"
        rc3, out3, timed3 = _run_cmd(tree, script_cmd, env=run_env)
        rec["restored_exit"] = rc3
        rec["restored_output"] = out3[-2000:]
        rec["runs"]["restored"] = {"exit": rc3, "output": out3[-2000:], "timed_out": timed3}
        restored_ok = rc3 == 0 and not timed3
        rec["restored_green"] = restored_ok
        compile_error = _is_compile_error(out2)
        rec["compiled"] = not compile_error
        if timed2 or timed3:
            rec["status"] = "timeout"
            rec["message"] = (out2 if timed2 else out3)[-2000:] or "运行超时"
        elif compile_error:
            rec["status"] = "compile_error"
            rec["message"] = rec["patched_output"]
        elif rc2 == 0:
            rec["status"] = "survived"
            rec["message"] = rec["patched_output"]
        elif assertion not in out2:
            rec["status"] = "wrong_error"
            rec["message"] = rec["patched_output"] or "打补丁后失败但输出为空"
        elif not restored_ok:
            rec["status"] = "restore_failed"
            rec["message"] = out3[-2000:] or "还原后运行失败：没有输出"
        else:
            rec["status"] = "caught"
            rec["message"] = rec["patched_output"]
        return rec
    finally:
        _git(repo, "worktree", "remove", "--force", tree)
        _git(repo, "worktree", "prune")


def _patch_files(patch_text):
    files = []
    changed = set()
    old = cur = None
    old_line = new_line = 0
    for line in patch_text.splitlines():
        m = re.match(r"^--- a/(\S+)", line)
        if m:
            old = m.group(1)
            continue
        m = re.match(r"^\+\+\+ b/(\S+)", line)
        if m:
            cur = m.group(1)
            if cur not in files:
                files.append(cur)
            continue
        if line == "+++ /dev/null" and old:
            cur = old
            if cur not in files:
                files.append(cur)
            continue
        if line.startswith("rename from ") or line.startswith("rename to "):
            name = line.split(" ", 2)[2].strip()
            if name not in files:
                files.append(name)
            continue
        m = re.match(r"^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
        if m:
            old_line, new_line = int(m.group(1)), int(m.group(2))
            continue
        if cur is None:
            continue
        if line.startswith("+"):
            changed.add((cur, new_line))
            new_line += 1
        elif line.startswith("-"):
            changed.add((cur, old_line))
            old_line += 1
        elif line.startswith(" "):
            old_line += 1
            new_line += 1
    return files, changed


def _trusted(repo, rev, path, required=False):
    r = _git(repo, "show", f"{rev}:{path}")
    if r.returncode != 0:
        return None if required else ""
    return r.stdout


def run_round(repo, card_id, base, head, check, outcomes_path):
    errors = []
    repo = str(pathlib.Path(repo).resolve())
    head_sha = _git(repo, "rev-parse", "--verify", f"{head}^{{commit}}")
    base_sha = _git(repo, "rev-parse", "--verify", f"{base}^{{commit}}")
    if head_sha.returncode != 0 or base_sha.returncode != 0:
        return ["取不到基线或头的提交号"]
    head_sha, base_sha = head_sha.stdout.strip(), base_sha.stdout.strip()
    mb = _git(repo, "merge-base", base_sha, head_sha)
    merge_base = mb.stdout.strip() if mb.returncode == 0 else base_sha
    card = _trusted_card(repo, merge_base, card_id)
    if not card:
        return [f"可信历史里没有卡 {card_id}"]
    changed = _git(repo, "diff", "--name-only", "--no-renames", f"{merge_base}...{head_sha}").stdout.splitlines()
    commits = _git(repo, "rev-list", "--count", f"{merge_base}..{head_sha}").stdout.strip()
    if isinstance(card, dict) and card.get("kind") == "tests" and card.get("runs"):
        check_rev_trial = _git(repo, "rev-parse", "--verify", f"{check}^{{commit}}") if check else None
        trial_check_sha = (check_rev_trial.stdout.strip()
                           if check_rev_trial is not None and check_rev_trial.returncode == 0 else None)
        trial_errors = _trial_challenge_errors(repo, trial_check_sha,
                                               _trusted_challenges(repo, merge_base, card_id),
                                               merge_base, head_sha)
        cases = card.get("cases") or []
        if all((c or {}).get("run") for c in cases):
            if trial_errors:
                pathlib.Path(outcomes_path).write_text(
                    json.dumps({"trial_challenges": trial_errors}, ensure_ascii=False), encoding="utf-8")
                return trial_errors
            pathlib.Path(outcomes_path).write_text(
                json.dumps({"skip": "trial challenges ok"}, ensure_ascii=False), encoding="utf-8")
            print("trial challenges ok")
            return []
        errors.extend(trial_errors)
    if skip_pure_test(changed, int(commits or 1), card):
        pathlib.Path(outcomes_path).write_text(json.dumps({"skip": "pure test first round"}), encoding="utf-8")
        print("skip: pure test first round")
        return []
    check_rev = _git(repo, "rev-parse", "--verify", f"{check}^{{commit}}")
    if check_rev.returncode != 0:
        return [f"没有复核分支 {check}"]
    check_sha = check_rev.stdout.strip()
    manifest_text = _show(repo, check_sha, "check.json")
    if manifest_text is None:
        return ["check 分支没有 check.json"]
    manifest = json.loads(manifest_text)
    errors += verify_checkout(manifest, merge_base, head_sha, check_sha)
    challenges_text = _trusted(repo, merge_base, "docs/tasks/_p15-challenges.json", required=True)
    if challenges_text is None:
        errors.append("可信历史里没有挑战清单")
        challenges = []
    else:
        try:
            challenges = json.loads(challenges_text).get("challenges", {}).get(card_id, [])
        except ValueError:
            errors.append("挑战清单读不了")
            challenges = []
    errors += verify_materials(card, challenges, manifest)
    contents = {}
    kind_by_catches = {c.get("catches"): c.get("kind") for c in challenges
                       if isinstance(c, dict) and isinstance(c.get("catches"), str)}
    for p in list(manifest.get("patches", [])) + list(manifest.get("challenges", [])):
        if not isinstance(p, dict):
            continue
        for rel_attr in ("patch", "script"):
            rel = p.get(rel_attr)
            if not rel:
                continue
            catches_name = p.get("catches") if isinstance(p.get("catches"), str) else None
            if rel_attr == "script" and kind_by_catches.get(catches_name) == "mutation":
                continue
            text = _show(repo, check_sha, rel)
            if text is None:
                continue
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
            if digest in contents:
                errors.append(f"补丁内容重复: {p.get('id')} 与 {contents[digest]}")
            else:
                contents[digest] = p.get("id")
    if errors:
        return errors
    cmd = card.get("green_cmd") or "true"
    if _has_shell_pipe(cmd):
        errors.append("green_cmd 经过管道，退出码不可信")
    selected = []
    expected = {}
    for p in manifest["patches"]:
        selected.append(p["id"])
        expected[p["id"]] = {"cases": p.get("cases") or [], "assertion": p.get("assertion") or ""}
    for ch in manifest.get("challenges", []):
        cid = ch.get("id")
        if cid and cid not in expected:
            selected.append(cid)
            expected[cid] = {"cases": ch.get("cases") or [], "assertion": ch.get("assertion") or "", "mode": "challenge"}
    outcomes = {"base": merge_base, "head": head_sha, "check": check_sha, "selected": selected, "results": []}
    with tempfile.TemporaryDirectory() as tmp:
        tree = str(pathlib.Path(tmp) / "tree")
        r = _git(repo, "worktree", "add", "--detach", tree, head_sha)
        if r.returncode != 0:
            return [f"建不了干净副本: {r.stderr.strip()}"]
        run_env = dict(os.environ)
        for secret_key in ("GITHUB_" + "TOKEN", "GH_" + "TOKEN"):
            run_env.pop(secret_key, None)
        run_env.setdefault("CARGO_TARGET_DIR", str(pathlib.Path(repo) / "target"))
        try:
            rc, out, timed = _run_cmd(tree, cmd, env=run_env)
            outcomes["baseline"] = {"status": "ok" if rc == 0 and not timed else "fail", "exit": rc,
                                     "commit": head_sha, "command_exit": rc}
            def replay(pid, patch_path, cases, assertion):
                patch_text = _show(repo, check_sha, patch_path or "")
                rec = {"id": pid, "commit": head_sha, "command": cmd, "patch_applied": False,
                       "compiled": False, "exit": None, "command_exit": None, "status": "patch_failed",
                       "failed_test": "", "failed_cases": [], "message": ""}
                if patch_text is None:
                    outcomes["results"].append(rec)
                    return
                files, changed_lines = _patch_files(patch_text)
                if not files or any(_is_test_file(f, card) for f in files):
                    rec["message"] = "补丁改了测试文件或看不出改了哪个文件"
                    outcomes["results"].append(rec)
                    return
                declared = next((p for p in manifest["patches"] if p["id"] == pid), {})
                if declared.get("file") and declared["file"] not in files:
                    rec["message"] = "补丁没改清单里写的文件"
                    outcomes["results"].append(rec)
                    return
                if declared.get("file") and declared.get("line") and (declared["file"], declared["line"]) not in changed_lines:
                    rec["message"] = "补丁没改清单里写的行"
                    outcomes["results"].append(rec)
                    return
                ap = subprocess.run(["git", "apply", "--whitespace=nowarn", "-"], cwd=tree,
                                    input=patch_text, text=True, capture_output=True)
                if ap.returncode != 0:
                    rec["message"] = ap.stderr.strip()
                    outcomes["results"].append(rec)
                    return
                rec["patch_applied"] = True
                targeted = _targeted_cmd(tree, cmd, cases, isolated=True)
                rec["command"] = targeted
                rc, out, timed = _run_cmd(tree, targeted, env=run_env)
                rec.update(exit=rc, command_exit=rc)
                failed = _parse_failures(out)
                rec["failed_messages"] = failed
                rec["failed_cases"] = sorted(failed)
                rec["compiled"] = not (rc != 0 and not failed and ("error:" in out or "Error" in out) and "FAILED" not in out)
                if timed:
                    rec["status"] = "timeout"
                elif failed:
                    name = next((k for k in failed if not cases or k in cases), next(iter(failed)))
                    rec["failed_test"] = name
                    rec["message"] = failed[name]
                    rec["status"] = "caught" if rec["compiled"] else "compile_error"
                    if cases and not set(cases) <= set(failed):
                        rec["status"] = "wrong_case"
                elif rc == 0:
                    rec["status"] = "survived"
                else:
                    rec["status"] = "compile_error"
                outcomes["results"].append(rec)
                _git(repo, "worktree", "remove", "--force", tree)
                _git(repo, "worktree", "prune")
                r2 = _git(repo, "worktree", "add", "--detach", tree, head_sha)
                if r2.returncode == 0:
                    rc2, _, timed2 = _run_cmd(tree, _targeted_cmd(tree, cmd, cases, isolated=True), env=run_env)
                    rec["restored_green"] = rc2 == 0 and not timed2
                else:
                    rec["restored_green"] = False
            for p in manifest["patches"]:
                replay(p["id"], p.get("patch"), p.get("cases") or [], p.get("assertion") or "")
            pr_wants = [c for c in challenges if isinstance(c, dict) and c.get("when") == "pr"]
            want_by_catches = {}
            for w in pr_wants:
                if isinstance(w, dict) and isinstance(w.get("catches"), str):
                    want_by_catches.setdefault(w.get("catches"), []).append(w)
            seen_want = collections.Counter()
            for ch in manifest.get("challenges", []):
                cid = ch.get("id") if isinstance(ch, dict) else None
                catches = ch.get("catches") if isinstance(ch, dict) else None
                if not isinstance(catches, str):
                    catches = None
                idx = seen_want[catches]
                seen_want[catches] += 1
                wants = want_by_catches.get(catches, [])
                want = wants[idx] if idx < len(wants) else {}
                if cid in expected and expected[cid].get("mode") == "challenge":
                    kind = want.get("kind") if isinstance(want, dict) else ""
                    if isinstance(want, dict) and want and not str(kind or "").strip():
                        errors.append(f"挑战 {cid}: 清单里的 kind 认不得")
                    if kind == "mutation":
                        cases = ch.get("cases")
                        has_cases = isinstance(cases, list) and bool(cases)
                        has_script = bool(str(ch.get("script") or "").strip())
                        if has_cases and has_script:
                            errors.append(f"挑战 {cid}: mutation 挑战 cases 和 script 只能给一个")
                        elif has_script:
                            outcomes["results"].append(_mutation_script_record(
                                repo, check_sha, head_sha, card, ch, run_env, tmp, cid, challenges))
                        elif has_cases:
                            if ch.get("patch") and not str(ch.get("assertion") or "").strip():
                                errors.append(f"挑战 {cid}: 没有断言原文")
                            if ch.get("patch"):
                                replay(cid, ch.get("patch"), cases, ch.get("assertion") or "")
                            else:
                                outcomes["results"].append({
                                    "id": cid, "commit": head_sha, "command": "challenge", "patch_applied": False,
                                    "compiled": False, "exit": 1, "command_exit": 1, "status": "not_run",
                                    "failed_test": "", "message": "挑战没有补丁"})
                        else:
                            outcomes["results"].append({
                                "id": cid, "commit": head_sha, "command": "challenge", "patch_applied": False,
                                "compiled": False, "exit": 1, "command_exit": 1, "status": "not_run",
                                "failed_test": "", "message": "挑战 cases 和 script 必须给一个"})
                    else:
                        script_path = ch.get("script") or ""
                        script_text = _show(repo, check_sha, script_path) if script_path else None
                        if script_text is None:
                            outcomes["results"].append({
                                "id": cid, "commit": head_sha, "command": "challenge", "patch_applied": False,
                                "compiled": False, "exit": 1, "command_exit": 1, "status": "not_run",
                                "failed_test": "", "message": "挑战没有可运行的脚本",
                                "challenge_error": "never went red"})
                        else:
                            outcomes["results"].append(_challenge_script_record(
                                repo, check_sha, head_sha, merge_base, card, ch, want, run_env,
                                tmp, cid, challenges))
            rc_after, out_after, timed_after = _run_cmd(tree, cmd, env=run_env)
            outcomes["baseline_after"] = {
                "status": "ok" if rc_after == 0 and not timed_after else "fail",
                "exit": rc_after, "commit": head_sha, "command_exit": rc_after}
            if is_key_card(card):
                diff = _git(repo, "diff", f"{merge_base}...{head_sha}").stdout
                diff_path = pathlib.Path(tmp) / "in.diff"
                diff_path.write_text(diff, encoding="utf-8")
                packages = sorted({p.split("/")[1] for p in changed
                                   if p.startswith("crates/") and p.count("/") >= 2
                                   and p.endswith(".rs") and not _is_test_file(p, card)})
                targets = []
                for pkg in packages:
                    cargo = pathlib.Path(tree) / "crates" / pkg / "Cargo.toml"
                    has_tk = cargo.is_file() and "testkit" in cargo.read_text(encoding="utf-8")
                    targets.append((pkg, has_tk))
                if not targets:
                    targets = [(None, False)]
                outcomes_by_pkg = {}
                for pkg, has_tk in targets:
                    tag = pkg or "all"
                    out_dir = pathlib.Path(tmp) / f"mutants-{tag}"
                    rc, out, timed = _run_cmd(tree, _mutants_cmd(diff_path, out_dir, testkit=has_tk, package=pkg),
                                              timeout=_mutants_timeout(), env=run_env)
                    data, err = _mutants_run_data(out_dir, rc, timed, out)
                    if err:
                        errors.append(f"{tag}: {err}")
                    outcomes_by_pkg[tag] = (data, out_dir) if data is not None else None
                errors += key_mutants_errors(manifest, outcomes_by_pkg, changed, head_sha)
        finally:
            _git(repo, "worktree", "remove", "--force", tree)
            _git(repo, "worktree", "prune")
    pathlib.Path(outcomes_path).write_text(json.dumps(outcomes, ensure_ascii=False, indent=2), encoding="utf-8")
    errors += verify_outcomes(selected, {"base": merge_base, "head": head_sha, "check": check_sha},
                              outcomes, head_sha, expected)
    if outcomes.get("baseline", {}).get("status") != "ok":
        errors.append("正确基线没有先通过")
    if outcomes.get("baseline_after", {}).get("status") != "ok":
        errors.append("还原以后没有变绿")
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description="独立复核材料核验")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("verify")
    p.add_argument("--manifest", required=True)
    p.add_argument("--outcomes", required=True)
    p.add_argument("--head", required=True)
    p = sub.add_parser("run")
    p.add_argument("--repo", required=True)
    p.add_argument("--card", required=True)
    p.add_argument("--base", required=True)
    p.add_argument("--head", required=True)
    p.add_argument("--check", required=True)
    p.add_argument("--outcomes", required=True)
    p.add_argument("--pr-body", default="")
    a = parser.parse_args(argv)
    if a.cmd == "run" and a.pr_body:
        global _PR_BODY_FILE
        if not pathlib.Path(a.pr_body).is_file():
            print(f"读不到 PR 正文文件: {a.pr_body}")
            return 1
        _PR_BODY_FILE = a.pr_body
    if a.cmd == "verify":
        manifest = json.loads(pathlib.Path(a.manifest).read_text(encoding="utf-8"))
        outcomes = json.loads(pathlib.Path(a.outcomes).read_text(encoding="utf-8"))
        meta = {"base": manifest.get("base"), "head": manifest.get("head"), "check": outcomes.get("check")}
        errors = []
        expected = {}
        selected = []
        for p in manifest.get("patches", []):
            if not isinstance(p, dict) or not p.get("id") or not p.get("cases") or not p.get("assertion"):
                errors.append("manifest: 补丁缺 id、用例或断言原文")
                continue
            selected.append(p["id"])
            expected[p["id"]] = {"cases": p.get("cases") or [], "assertion": p.get("assertion") or ""}
        for ch in manifest.get("challenges", []):
            cid = ch.get("id") if isinstance(ch, dict) else None
            if cid and cid not in expected:
                selected.append(cid)
                expected[cid] = {"cases": ch.get("cases") or [], "assertion": ch.get("assertion") or "", "mode": "challenge"}
        errors += verify_checkout(manifest, meta["base"], a.head, outcomes.get("check"))
        errors += verify_outcomes(selected, meta, outcomes, a.head, expected)
    else:
        errors = run_round(a.repo, a.card, a.base, a.head, a.check, a.outcomes)
    for e in errors:
        print(e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
