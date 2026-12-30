#!/usr/bin/env python3
"""CI 结果核验、执行机路由、批门核验和发版检查（归 P1-X45，X56 扩展）。
用法:
    python3 -I tools/gate.py jobs --ci CI --event EVENT --os true|false --sha SHA --results FILE [--expected FILE]
    python3 -I tools/gate.py routes --ci CI --event EVENT --os true|false --vars FILE
    python3 -I tools/gate.py compare --reference FILE --candidate FILE
    python3 -I tools/gate.py parity --hosted DIR --private DIR --sha SHA --control SHA
    python3 -I tools/gate.py unchanged --ci CI --digest SHA256
    python3 -I tools/gate.py main-proof --runs FILE --commit SHA
    python3 -I tools/gate.py provenance --nightly FILE --release FILE
    python3 -I tools/gate.py digest COMMIT [--root DIR]
    python3 -I tools/gate.py --stage STAGE [--root DIR]
    python3 -I tools/gate.py --selftest [SELECTOR ...]
    python3 -I tools/gate.py release-check --tag TAG --commit SHA [--root DIR] [--repo OWNER/REPO]
    python3 -I tools/gate.py fetch-candidate --tag TAG [--root DIR] [--repo OWNER/REPO]
前几条只读文件；--stage、release-check 和 fetch-candidate 会调用 gh 接口核对
产物、夜间结果、验收 issue 和台架状态，--stage 全过时写出 docs/gates/<批>.md。
"""
import argparse
import collections
import datetime
import hashlib
import importlib.util
import io
import json
import os
import os
import pathlib
import re
import runpy
import subprocess
import sys
import threading
import tomllib
import zipfile
PACKAGES = ("agent-cli", "agent-std", "agent-runtime")
BIG = {"offline", "clippy", "mutants", "test ubuntu-24.04"}
SMALL = {"fmt", "deny", "rails", "docs", "plan", "model", "changes", "cubic-review", "task-branch"}
MAC, WIN = "test macos-15", "test windows-2025"
SKIP_PARITY = {"task-branch", "cubic-review", "mutants"}
JOBS_PARITY = BIG | SMALL | {MAC, WIN}
_AUDIT_MOD = None
def _audit_mod():
    global _AUDIT_MOD
    p = pathlib.Path(__file__).with_name("gate_audit.py")
    if _AUDIT_MOD is None and p.is_file():
        try:
            s = importlib.util.spec_from_file_location("gate_audit", str(p)); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); _AUDIT_MOD = m
        except Exception:
            return None
    return _AUDIT_MOD
def _toml(path):
    with open(path, "rb") as f:
        return tomllib.load(f)
def feature_tree(root, package="agent-cli", features=(), release=False):
    root = pathlib.Path(root)
    pkgs = {p: _toml(root / "crates" / p / "Cargo.toml") for p in PACKAGES}
    ws = {}
    if (root / "Cargo.toml").is_file():
        ws = _toml(root / "Cargo.toml").get("workspace", {}).get("dependencies", {})
    enabled = set()
    active = set()
    def enable(pkg, feat):
        enabled.add(f"{pkg}/{feat}")
    def activate(pkg, initial=()):
        if pkg not in pkgs:
            return
        if pkg not in active:
            active.add(pkg)
            for feat in pkgs[pkg].get("features", {}).get("default", []):
                enable(pkg, feat)
            for dep, spec in pkgs[pkg].get("dependencies", {}).items():
                if dep not in pkgs or not isinstance(spec, dict):
                    continue
                merged = spec
                if spec.get("workspace"):
                    base = ws.get(dep, {})
                    merged = dict(base) if isinstance(base, dict) else {}
                    merged.update(spec)
                    if isinstance(base, dict) and "features" in base and "features" in spec:
                        merged["features"] = list(base["features"]) + list(spec["features"])
                activate(dep)
                for feat in merged.get("features", []):
                    enable(dep, feat)
                if merged.get("default-features") is False:
                    continue
        for feat in initial:
            enable(pkg, feat)
    activate(package)
    for feat in features:
        enable(package, feat)
    changed = True
    while changed:
        before = (len(enabled), len(active))
        for key in list(enabled):
            pkg, feat = key.split("/", 1)
            for value in pkgs[pkg].get("features", {}).get(feat, []):
                if "/" in value:
                    dep, df = value.split("/", 1)
                    if dep in pkgs:
                        activate(dep, [df])
                elif value in pkgs[pkg].get("features", {}):
                    enable(pkg, value)
        changed = (len(enabled), len(active)) != before
    return enabled
def testkit_errors(root):
    errors = []
    cli = _toml(pathlib.Path(root) / "crates/agent-cli/Cargo.toml")
    if "testkit" not in cli.get("features", {}):
        errors.append("agent-cli: 缺少 testkit 特性")
    off = feature_tree(root)
    for name in ("agent-std/testkit", "agent-runtime/testkit"):
        if name in off:
            errors.append(f"agent-cli: 默认构建混入 {name}")
    on = feature_tree(root, features=["testkit"])
    for name in ("agent-std/testkit", "agent-runtime/testkit"):
        if name not in on:
            errors.append(f"agent-cli: 显式 --features testkit 没有打开 {name}")
    rel = feature_tree(root, release=True)
    for name in ("agent-std/testkit", "agent-runtime/testkit"):
        if name in rel:
            errors.append(f"agent-cli: 发布构建混入 {name}")
    release = pathlib.Path(root) / ".github/workflows/release.yml"
    if release.is_file():
        for line in release.read_text(encoding="utf-8").splitlines():
            if "cargo build" in line and ("testkit" in line or "--all-features" in line):
                errors.append("release.yml: 发布构建打开了 testkit 或 all-features")
    return errors
def nextest_fail_fast_errors(text):
    errors = []
    try:
        doc = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        return [f"nextest.toml: {e}"]
    profiles = doc.get("profile", {})
    for name in ("default", "ci"):
        value = profiles.get(name, {}).get("fail-fast")
        if value is not False:
            errors.append(f"nextest.toml: profile.{name} 必须写 fail-fast = false")
    for name, prof in profiles.items():
        if not isinstance(prof, dict):
            continue
        if "fail-fast" in prof and prof["fail-fast"] is not False:
            errors.append(f"nextest.toml: profile.{name} 的 fail-fast 会遇首错即停")
    return errors
def run_nextest(text, results):
    doc = tomllib.loads(text)
    default = doc.get("profile", {}).get("default", {})
    fail_fast = default.get("fail-fast", True)
    out = []
    for item in results:
        out.append(item)
        if item[1] == "fail" and fail_fast is not False:
            break
    return out
def _job_blocks(text):
    lines = text.splitlines()
    jobs_idx = next((i for i, line in enumerate(lines) if re.match(r"^jobs:\s*(?:#.*)?$", line)), None)
    if jobs_idx is None:
        return [], []
    prefix = lines[: jobs_idx + 1]
    blocks = []
    cur = None
    after_jobs = False
    for line in lines[jobs_idx + 1 :]:
        if after_jobs:
            prefix.append(line)
            continue
        if line and not line.startswith(" "):
            if line.lstrip().startswith("#") or not line.strip():
                if cur is not None:
                    cur[1].append(line)
                else:
                    prefix.append(line)
                continue
            after_jobs = True
            prefix.append(line)
            continue
        m = re.match(r"^  ([^\s#][^:]*?):(?:\s*(?:#.*)?)?$", line)
        if m and m.group(1).strip():
            if cur is not None:
                blocks.append(cur)
            cur = [m.group(1).strip(), [line]]
        elif cur is not None:
            cur[1].append(line)
        else:
            prefix.append(line)
    if cur is not None:
        blocks.append(cur)
    return prefix, blocks
def ci_jobs(ci_text):
    _, blocks = _job_blocks(ci_text)
    return [name for name, _ in blocks]
def normalize_ci(text):
    out = []
    skip = False
    for line in text.splitlines():
        m = re.match(r"^  ([^\s#][^:]*?):(?:\s*(?:#.*)?)?$", line)
        if m and m.group(1).strip():
            skip = m.group(1).strip() == "mutants"
        if skip:
            continue
        if re.match(r"^    runs-on:\s", line):
            continue
        out.append(line)
    return "\n".join(out).strip() + "\n"
def unchanged_errors(ci_text, original_digest):
    errors = []
    got = hashlib.sha256(normalize_ci(ci_text).encode()).hexdigest()
    if got != original_digest:
        errors.append("ci.yml: 去掉 mutants 和 runs-on 后与已合首片原文不同")
    required = {"fmt", "clippy", "deny", "rails", "docs", "plan", "task-branch", "model", "offline", "changes", "test", "test-macos", "test-windows", "cubic-review"}
    missing = sorted(required - set(ci_jobs(ci_text)))
    if missing:
        errors.append("ci.yml: 少了作业 " + ", ".join(missing))
    return errors
def _eval_runner(value, variables):
    m = re.fullmatch(r"\$\{\{\s*vars\.([A-Z0-9_]+)\s*\|\|\s*'([^']+)'\s*\}\}", value.strip())
    if m:
        return variables.get(m.group(1)) or m.group(2)
    return value.strip()
def _display_name(key, lines):
    matrix = None
    name_line = None
    for line in lines:
        m = re.match(r"^    name:\s*(.+?)\s*$", line)
        if m:
            name_line = m.group(1)
        stripped = line.strip()
        if stripped.startswith("os:") and "[" in stripped and matrix is None:
            raw = stripped.split("[", 1)[1].split("]", 1)[0]
            matrix = [x.strip().strip("'\"") for x in raw.split(",")]
    if name_line is None:
        return key
    if "matrix.os" in name_line and matrix:
        return name_line.replace("${{ matrix.os }}", matrix[0])
    return name_line
def route_table(ci_text, event, os_true, variables, ref=None):
    _, blocks = _job_blocks(ci_text)
    out = {}
    for key, lines in blocks:
        name = _display_name(key, lines)
        runner = None
        for line in lines:
            m = re.match(r"^    runs-on:\s*(.+?)\s*$", line)
            if m:
                runner = _eval_runner(m.group(1), variables)
                break
        runs = True
        if key in ("task-branch", "cubic-review"):
            runs = event == "pull_request"
        elif key == "mutants":
            runs = event == "pull_request"
        elif key == "block-status":
            runs = event == "push" and (ref is None or ref == "refs/heads/main")
        elif key in ("test-macos", "test-windows"):
            runs = event != "pull_request" or bool(os_true)
        out[name] = {"key": key, "runner": runner, "runs": runs}
    return out | {"cubic-review": out["bot-review"]} if "bot-review" in out and "cubic-review" not in out else out
def assign_slots(jobs, slots):
    free = [s for s in sorted(slots, key=lambda s: s["name"]) if not s.get("busy")]
    used = set()
    assignments = {}
    queued = []
    labels = {}
    for job in sorted(jobs, key=lambda j: j["name"]):
        labels[job["name"]] = job["label"]
        chosen = None
        for slot in free:
            if slot["name"] in used:
                continue
            if job["label"] in slot.get("labels", []):
                chosen = slot["name"]
                used.add(chosen)
                break
        assignments[job["name"]] = chosen
        if chosen is None:
            queued.append(job["name"])
    return {"assignments": assignments, "queued": queued, "labels": labels}
def watch_offline(samples, variables):
    starts = {}
    removed = set()
    out = []
    for sample in samples:
        label = sample["label"]
        online = sample.get("online")
        t = sample["t"]
        if online is None or online > 0:
            starts[label] = None
            continue
        if starts.get(label) is None:
            starts[label] = t
        if t - starts[label] >= 600:
            for var, value in sorted(variables.items()):
                if value == label and var not in removed:
                    removed.add(var)
                    out.append({"t": t, "var": var})
    return out
def requeue_after_removal(runs, removed_label):
    fallback = {"oa-linux-big": "ubuntu-24.04", "oa-linux-small": "ubuntu-24.04",
                "oa-linux-mutants": "ubuntu-24.04", "oa-mac": "macos-15"}.get(removed_label, "ubuntu-24.04")
    actions = []
    active = [r for r in runs if r.get("label") == removed_label and r.get("status") in ("queued", "in_progress")]
    for r in active:
        actions.append({"action": "cancel", "run": r["id"], "head": r["head"]})
    seen = set()
    for r in active:
        head = r["head"]
        if head in seen:
            continue
        seen.add(head)
        already = any(x.get("head") == head and x.get("label") == fallback and x.get("status") in ("queued", "in_progress", "completed") for x in runs)
        if not already:
            actions.append({"action": "rerun", "run": r["id"], "head": head, "expect_label": fallback})
    return actions
def check_jobs_run(ci_text, event, os_true, sha, results, expected=None, pure_test=False, ref=None):
    if event == "push" and not ref: return ["推送要写 --ref"]
    errors = []
    table = route_table(ci_text, event, os_true, {}, ref=ref)
    if results.get("sha") != sha: errors.append("results: 提交号与要核的提交不同")
    attempt = results.get("run_attempt", 1)
    got = results.get("jobs", {})
    all_os = ["linux", "macos", "windows"]
    for name, info in sorted(table.items()):
        entry = got.get(name) or got.get({"cubic-review": "bot-review", "bot-review": "cubic-review"}.get(name, name))
        if entry is None:
            if info["runs"]:
                errors.append(f"{name}: 缺少这一项")
            continue
        if entry.get("sha") != sha:
            errors.append(f"{name}: 提交号不对")
        if entry.get("run_attempt") != attempt:
            errors.append(f"{name}: 不同尝试拼接")
        concl = entry.get("conclusion")
        if concl == "success":
            pass
        elif concl == "skipped":
            allowed = not info["runs"]
            if info["key"] == "mutants" and (pure_test or event == "push"):
                allowed = True
            if not allowed:
                errors.append(f"{name}: 条件误跳")
        else:
            errors.append(f"{name}: {concl}")
        system = {"test ubuntu-24.04": "linux", "test macos-15": "macos", "test windows-2025": "windows"}.get(name)
        if concl == "success" and system and expected is None:
            errors.append(f"{name}: 缺少必需测试清单")
        if concl == "success" and expected is not None and system:
            keyed = {(e.get("target"), e.get("file"), e.get("name")): e for e in expected}
            applicable = [e for e in expected if system in e.get("os", all_os)]
            actual = []
            for t in entry.get("tests", []):
                key = (t.get("target"), t.get("file"), t.get("name"))
                e = keyed.get(key)
                if e is not None and system not in e.get("os", all_os):
                    if t.get("status") == "failed":
                        errors.append(f"{name}: 不适用系统的测试红了 {key}")
                    continue
                actual.append(t)
            exp_keys = sorted((e.get("target"), e.get("file"), e.get("name")) for e in applicable)
            act_keys = sorted((t.get("target"), t.get("file"), t.get("name")) for t in actual)
            if exp_keys != act_keys:
                missing = [k for k in exp_keys if k not in act_keys]
                extra = [k for k in act_keys if k not in exp_keys]
                if missing:
                    errors.append(f"{name}: 缺少测试 {missing}")
                if extra:
                    errors.append(f"{name}: 多出测试 {extra}")
                if not missing and not extra:
                    errors.append(f"{name}: 同一测试的重复数不对")
            for t in actual:
                key = (t.get("target"), t.get("file"), t.get("name"))
                if key not in exp_keys:
                    continue
                if t.get("status") != "passed":
                    errors.append(f"{name}: {key} {t.get('status')}")
                for line in (t.get("output") or "").splitlines():
                    if line.strip().startswith("skipped: no"):
                        errors.append(f"{name}: {key} skipped")
                        break
    for name in got:
        if name not in table:
            errors.append(f"{name}: 不认识的作业")
    return errors
def compare_hosted(reference, candidate):
    errors = []
    for side, value in (("reference", reference), ("candidate", candidate)):
        if value.get("conclusion") != "success":
            errors.append(f"{side}: 结论不是 success")
    if reference.get("tree") != candidate.get("tree"):
        errors.append("reference 与 candidate 不是同一棵树")
    if not reference.get("tree") or reference.get("tree") != candidate.get("tree"):
        errors.append("没有同一棵树的记录")
    rj, cj = reference.get("jobs", {}), candidate.get("jobs", {})
    if set(rj) != set(cj):
        errors.append("系统集合不同: " + ", ".join(sorted(set(rj) ^ set(cj))))
    for required in ("linux", "macos", "windows"):
        if required not in rj or required not in cj:
            errors.append(f"缺少 {required} 的结果")
    for system in sorted(set(rj) & set(cj)):
        ref_image, cand_image = rj[system].get("image"), cj[system].get("image")
        if not ref_image or not cand_image:
            errors.append(f"{system}: 缺 runner 镜像")
        elif ref_image != cand_image:
            errors.append(f"{system}: 镜像不同")
        rt, ct = rj[system].get("tests", []), cj[system].get("tests", [])
        if not rt or not ct:
            errors.append(f"{system}: 测试名单是空的")
        elif sorted(rt) != sorted(ct):
            errors.append(f"{system}: 测试名、多重数或数量不同")
    return errors
def main_proof_errors(runs, commit):
    notes = []
    for run in runs:
        why = []
        if run.get("event") != "push":
            why.append("event")
        if run.get("branch") != "main":
            why.append("branch")
        if run.get("head_sha") != commit:
            why.append("head")
        if run.get("workflow") != "ci.yml":
            why.append("workflow")
        if run.get("conclusion") != "success":
            why.append("conclusion")
        if "superseded" not in run or run.get("superseded"):
            why.append("superseded")
        jobs = run.get("jobs", {})
        for name in ("test ubuntu-24.04", "test macos-15", "test windows-2025"):
            if jobs.get(name) != "success":
                why.append(name)
        if not why:
            return []
        notes.append(f"run {run.get('id')}: " + ", ".join(why))
    return notes or [f"没有能证明 {commit} 的主干运行"]
def _nightly_jobs(text):
    prefix, blocks = _job_blocks(text)
    return prefix, blocks
def _steps(lines):
    steps = []
    cur = None
    in_steps = False
    for line in lines:
        if re.match(r"^    steps:\s*$", line):
            in_steps = True
            continue
        if in_steps and re.match(r"^    [^\s#]", line):
            if cur is not None:
                steps.append(cur)
                cur = None
            in_steps = False
            continue
        if not in_steps:
            continue
        if re.match(r"^      - ", line):
            if cur is not None:
                steps.append(cur)
            cur = [line]
        elif cur is not None:
            cur.append(line)
    if cur is not None:
        steps.append(cur)
    return steps
def _job_parts(lines):
    steps = _steps(lines)
    step_line_ids = set()
    for step in steps:
        for line in step:
            step_line_ids.add(id(line))
    step_text = ["\n".join(step) for step in steps]
    # Recompute non-step lines by walking once with positional accounting.
    non_step = []
    in_steps = False
    cur = None
    for line in lines:
        if re.match(r"^    steps:\s*$", line):
            in_steps = True
            non_step.append(line)
            continue
        if in_steps and re.match(r"^    [^\s#]", line):
            if cur is not None:
                cur = None
            in_steps = False
            non_step.append(line)
            continue
        if in_steps and re.match(r"^      - ", line):
            cur = [line]
            continue
        if in_steps and cur is not None:
            cur.append(line)
            continue
        if in_steps and cur is None:
            non_step.append(line)
            continue
        non_step.append(line)
    return "\n".join(non_step), step_text
def _github_expressions(text):
    out = []
    i = 0
    while True:
        start = text.find("${{", i)
        if start < 0:
            break
        j = start + 3
        quote = None
        buf = []
        closed = False
        while j < len(text):
            ch = text[j]
            if ch == "\n":
                quote = None
                buf.append(ch)
                j += 1
                continue
            if quote:
                buf.append(ch)
                if quote == '"' and ch == "\\" and j + 1 < len(text):
                    buf.append(text[j + 1])
                    j += 2
                    continue
                if ch == quote:
                    quote = None
                j += 1
                continue
            if ch in ("'", '"'):
                quote = ch
                buf.append(ch)
                j += 1
                continue
            if text.startswith("}}", j):
                out.append("".join(buf))
                j += 2
                closed = True
                break
            buf.append(ch)
            j += 1
        if not closed:
            out.append("".join(buf))
        i = j
    return out
def _if_value(value):
    v = value.strip()
    if v.startswith("if:"):
        v = v.split("if:", 1)[1].strip()
    m = re.fullmatch(r"\$\{\{\s*(.+?)\s*\}\}", v)
    if m:
        v = m.group(1).strip()
    return v
def _live_guard(value):
    return _if_value(value) == "vars.NIGHTLY_LIVE == 'true'"
def _main_guarded(text, job_if=""):
    conds = [_if_value(job_if)] if job_if else []
    conds += [_if_value(m.group(0)) for m in re.finditer(r"(?m)^\s+if:\s*.+$", text)]
    return "github.ref == 'refs/heads/main'" in conds
def _has_secret_usage(text):
    for expr in _github_expressions(text):
        if re.search(r"(?i)\bsecrets\b", expr):
            return True
    if re.search(r"(?m)^\s*(?:secrets|['\"]secrets['\"])\s*:", text):
        return True
    return False
def _secret_names(text):
    names = set(re.findall(r"(?i)secrets\s*\.\s*([A-Za-z0-9_]+)", text))
    names.update(re.findall(r"(?i)secrets\s*\[\s*['\"]([^'\"]+)['\"]\s*\]", text))
    if re.search(r"(?i)toJSON\s*\(\s*secrets\b", text) or re.search(r"\$\{\{\s*secrets\s*\}\}", text, re.I):
        names.add("*")
    if re.search(r"(?m)^\s*(?:secrets|['\"]secrets['\"])\s*:\s*inherit\b", text):
        names.add("*")
    if _has_secret_usage(text) and not names:
        names.add("*")
    return sorted(names)
def _strip_yaml_comments(text):
    out = []
    block_indent = None
    continued_quote = None
    for line in text.splitlines():
        indent = len(line) - len(line.lstrip(" "))
        if block_indent is not None:
            if line.strip() == "" or indent > block_indent:
                out.append(line)
                continue
            block_indent = None
        quote = continued_quote
        continued_quote = None
        buf = []
        i = 0
        if quote is None:
            # Only a YAML value that begins with a quote starts quote mode.
            m = re.match(r"^\s*(?:-\s+)?[^:#]+:\s*", line)
            if m and m.end() < len(line) and line[m.end()] in ("'", '"'):
                quote = line[m.end()]
                buf.append(line[: m.end() + 1])
                i = m.end() + 1
        while i < len(line):
            ch = line[i]
            if quote:
                buf.append(ch)
                if quote == '"' and ch == "\\" and i + 1 < len(line):
                    buf.append(line[i + 1])
                    i += 2
                    continue
                if ch == quote:
                    quote = None
            elif ch in ("'", '"'):
                buf.append(ch)
            elif ch == "#" and (i == 0 or line[i - 1].isspace()):
                break
            else:
                buf.append(ch)
            i += 1
        stripped = "".join(buf).rstrip()
        out.append(stripped)
        if quote:
            continued_quote = quote
        if re.search(r":\s*(?:!!\w+\s+)?[|>][0-9+-]*\s*$", stripped):
            dm = re.match(r"^\s*-\s+", line)
            block_indent = dm.end() if dm else indent
    return "\n".join(out)
def _run_contains(lines, needle):
    pattern = re.compile( r"^(?: {6}- run:| {8}run:)\s*" + re.escape(needle) + r"(?:\s+--locked)?(?:\s+--no-tests=fail)?(?:\s+--profile ci)?(?:\s+--config-file\s+\S+)?(?:\s+\|\|\s+echo\s+\"OA_SUITE_RED=yes\"\s+>>\s+\"\$GITHUB_ENV\")?\s*$")
    return any(pattern.match(line) for line in lines)
def _parse_yaml_list(lines, start, key_indent, rest):
    rest = rest.strip()
    vals = []
    if rest.startswith("[") and rest.endswith("]"):
        for part in rest[1:-1].split(","):
            part = part.strip().strip("'\"")
            if part:
                vals.append(part)
        return vals, start + 1
    if rest:
        vals.append(rest.strip("'\""))
        return vals, start + 1
    j = start + 1
    while j < len(lines):
        line = lines[j]
        if not line.strip():
            j += 1
            continue
        indent = len(line) - len(line.lstrip(" "))
        if indent < key_indent:
            break
        m = re.match(r"^\s*-\s*(.+?)\s*$", line)
        if m and indent >= key_indent:
            vals.append(m.group(1).strip().strip("'\""))
            j += 1
            continue
        break
    return vals, j
def _job_matrix_oses(lines):
    oses = set()
    excludes = set()
    i = 0
    while i < len(lines):
        line = lines[i]
        m_strategy = re.match(r"^(\s+)strategy:\s*$", line)
        if not m_strategy:
            i += 1
            continue
        strategy_indent = len(m_strategy.group(1))
        j = i + 1
        while j < len(lines):
            l = lines[j]
            if not l.strip():
                j += 1
                continue
            indent = len(l) - len(l.lstrip(" "))
            if indent <= strategy_indent:
                break
            m_matrix = re.match(r"^(\s+)matrix:\s*$", l)
            if not m_matrix:
                j += 1
                continue
            matrix_indent = len(m_matrix.group(1))
            k = j + 1
            while k < len(lines):
                ml = lines[k]
                if not ml.strip():
                    k += 1
                    continue
                mind = len(ml) - len(ml.lstrip(" "))
                if mind <= matrix_indent:
                    break
                mo = re.match(r"^(\s+)os:\s*(.*)$", ml)
                if mo:
                    vals, k = _parse_yaml_list(lines, k, len(mo.group(1)), mo.group(2))
                    oses.update(vals)
                    continue
                me = re.match(r"^(\s+)exclude:\s*(.*)$", ml)
                if me:
                    ein = len(me.group(1))
                    erest = me.group(2).strip()
                    if erest.startswith("[") and erest.endswith("]"):
                        for item in erest[1:-1].split(","):
                            item = item.strip().strip("'\"")
                            if item:
                                excludes.add(item)
                            mm = re.search(r"os:\s*([^,}\s]+)", item)
                            if mm:
                                excludes.add(mm.group(1).strip("'\""))
                        k += 1
                        continue
                    ek = k + 1
                    while ek < len(lines):
                        el = lines[ek]
                        if not el.strip():
                            ek += 1
                            continue
                        eind = len(el) - len(el.lstrip(" "))
                        if eind < ein or (eind == ein and not el.lstrip().startswith("-")):
                            break
                        mm = re.search(r"(?:^|[{,\s])os:\s*([^,}\s]+)", el)
                        if mm:
                            excludes.add(mm.group(1).strip("'\""))
                        moo = re.match(r"^\s+-\s*os:\s*$", el)
                        if moo:
                            vals, ek = _parse_yaml_list(lines, ek, eind, "")
                            excludes.update(vals)
                            continue
                        ek += 1
                    k = ek
                    continue
                k += 1
            j = k
        i = j + 1
    return oses - excludes
def provenance_errors(nightly_text, release_text):
    errors = []
    clean_nightly = _strip_yaml_comments(nightly_text)
    clean_release = _strip_yaml_comments(release_text)
    raw_lines = nightly_text.splitlines()
    in_jobs = False
    for raw in raw_lines:
        if re.match(r"^jobs:\s*(?:#.*)?$", raw):
            in_jobs = True
            continue
        if not in_jobs:
            continue
        if raw and not raw.startswith(" "):
            if raw.lstrip().startswith("#"):
                continue
            break
        if re.match(r"^  [^\s#]", raw) and ":" in raw:
            if not re.match(r"^  [a-z0-9-]+:\s*$", raw):
                errors.append(f"nightly.yml: 认不出的作业名或写法：{raw.strip()}")
    for label, text in (("nightly.yml", clean_nightly), ("release.yml", clean_release)):
        if re.search(r"vars\.[A-Z0-9_]*RUNNER\b", text): errors.append(f"{label}: 读了执行机变量")
        if label == "nightly.yml" and re.search(r"(?m)^[ \t]*shell:(?![ \t]*bash[ \t]*$)", text): errors.append(f"{label}: shell 必须正好是 bash")
    clean_prefix, clean_blocks = _nightly_jobs(clean_nightly)
    raw_prefix, raw_blocks = _nightly_jobs(nightly_text)
    if _has_secret_usage("\n".join(raw_prefix)):
        errors.append("nightly.yml: 顶层 env/字段暴露了密钥")
    required = ("ubuntu-24.04", "macos-15", "windows-2025")
    suite_jobs = [(k, v) for k, v in clean_blocks if _run_contains(v, "cargo nextest run --workspace --all-targets")]
    if not suite_jobs:
        errors.append("nightly.yml: 缺三系统全套测试命令")
    else:
        for key, lines in suite_jobs:
            steps = _steps(lines)
            for si, step in enumerate(steps):
                if not _run_contains(step, "cargo nextest run --workspace --all-targets"):
                    continue
                if any(re.match(r"^\s*(?:-\s+)?(?:if|continue-on-error):", l) for l in step) or any(re.match(r"^    continue-on-error:", l) for l in lines):
                    errors.append(f"nightly.yml: {key} 的全套测试步骤带了 if: 或 continue-on-error: 只在一个系统上跑")
                    continue
                if any("OA_SUITE_RED=yes" in l for l in step):
                    guard = next((st for st in steps[si + 1:] if [re.sub(r"\s+#.*$", "", l.strip()) for l in st if l.strip() and not l.strip().startswith("#")] == ['- name: outer.py gate (nightly)', 'run: |', 'if [ "${{ matrix.os }}" = "macos-15" ]; then sys=macos; elif [ "${{ matrix.os }}" = "windows-2025" ]; then sys=windows; else sys=linux; fi', 'python3 -I tools/outer.py gate --on nightly --runner-os "$sys" --results "$RUNNER_TEMP/junit-nightly" --seam-log "$OA_SEAM_LOG"', '[ "${OA_SUITE_RED:-no}" = no ]', 'shell: bash']), None)
                    if guard is None:
                        errors.append(f"nightly.yml: {key} 的全套失败后没有无条件的判红步骤")
        for platform in required:
            if not any(platform in _job_matrix_oses(v) for _, v in suite_jobs):
                errors.append(f"nightly.yml: 缺 {platform} 全套")
        good = False
        for key, lines in suite_jobs:
            body = "\n".join(lines)
            oses = _job_matrix_oses(lines)
            runs_on = any(re.match(r"^\s+runs-on:\s*\$\{\{\s*matrix\.os\s*\}\}\s*$", l) for l in lines)
            if "matrix:" in body and set(required).issubset(oses) and runs_on:
                good = True
        if not good:
            errors.append("nightly.yml: 全套测试作业没有真实 matrix.os 三平台和 runs-on matrix.os")
    for key, lines in raw_blocks:
        body = "\n".join(lines)
        if not _has_secret_usage(body):
            continue
        non_step, steps = _job_parts(lines)
        job_if = next((l for l in lines if re.match(r"^    if:", l)), "")
        if _has_secret_usage(non_step) and not _main_guarded("", job_if):
            errors.append(f"nightly.yml: {key} 的作业级 env 暴露了密钥")
        if not _live_guard(job_if):
            errors.append(f"nightly.yml: {key} 持密钥却没有严格的 NIGHTLY_LIVE 条件")
        for stext in steps:
            if _has_secret_usage(stext) and not _main_guarded(stext, job_if):
                errors.append(f"nightly.yml: {key} 的持密钥步骤没有严格限定 main")
    for line in clean_release.splitlines():
        if re.match(r"^\s+runs-on:", line) and "vars." in line:
            errors.append("release.yml: runs-on 读了变量")
    return errors
def secrets_reachable(nightly_text, ref, nightly_live):
    found = []
    prefix, blocks = _nightly_jobs(nightly_text)
    if _has_secret_usage("\n".join(prefix)):
        found.append({"job": "(top-level)", "secrets": _secret_names("\n".join(prefix))})
    for key, lines in blocks:
        body = "\n".join(lines)
        if not _has_secret_usage(body):
            continue
        non_step, steps = _job_parts(lines)
        job_if = next((l for l in lines if re.match(r"^    if:", l)), "")
        job_live = _live_guard(job_if)
        job_main = _main_guarded("", job_if)
        if _has_secret_usage(non_step):
            if not (job_live and not nightly_live) and not (job_main and ref != "refs/heads/main"):
                found.append({"job": key, "secrets": _secret_names(non_step)})
        for stext in steps:
            if not _has_secret_usage(stext):
                continue
            if job_live and not nightly_live:
                continue
            guarded = job_main or _main_guarded(stext)
            if guarded and ref != "refs/heads/main":
                continue
            found.append({"job": key, "secrets": _secret_names(stext)})
    return found
def _parity_inspect(root, source_sha, ref, private):
    root = pathlib.Path(root)
    errors = []
    try:
        run = json.loads((root / "run.json").read_text(encoding="utf-8"))
        doc = json.loads((root / "jobs.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return {}, [f"读不了导出: {e}"]
    if run.get("repository", {}).get("full_name") not in ("123oqwe/misc-rs", "123oqwe/openagent"):
        errors.append("run.json: 仓库不对")
    want_path = ".github/workflows/manual.yml" if private else ".github/workflows/ci.yml"
    if run.get("path", "").split("@", 1)[0] != want_path:
        errors.append("run.json: 工作流不对")
    if run.get("head_sha") != ref:
        errors.append("run.json: head_sha 不对")
    if run.get("event") != ("workflow_dispatch" if private else "push"):
        errors.append("run.json: 事件不对")
    if run.get("head_branch") != ("oa-parity" if private else "main"):
        errors.append("run.json: 分支不对")
    if run.get("status") != "completed" or run.get("conclusion") != "success":
        errors.append("run.json: 运行没有成功结束")
    jobs = doc.get("jobs", [])
    if len(jobs) != doc.get("total_count") or len(jobs) != len(JOBS_PARITY):
        errors.append("jobs.json: 作业数量不对")
    names = {"cubic-review" if j.get("name") == "bot-review" else j.get("name") for j in jobs}
    if names != JOBS_PARITY:
        errors.append("jobs.json: 作业名单不对")
    if len({j.get("id") for j in jobs}) != len(jobs):
        errors.append("jobs.json: 作业编号重复")
    observed = {}
    for job in jobs:
        name = "cubic-review" if job.get("name") == "bot-review" else job.get("name")
        if (job.get("run_id") != run.get("id") or job.get("run_attempt") != run.get("run_attempt") or job.get("head_sha") != ref or job.get("status") != "completed"
                or type(job.get("id")) is not int):
            errors.append(f"{name}: run 或结果字段不对")
        want = "skipped" if name in SKIP_PARITY else "success"
        if job.get("conclusion") != want:
            errors.append(f"{name}: 结论不是 {want}")
        if name in SKIP_PARITY:
            observed[name] = ("skipped", collections.Counter())
            continue
        if private:
            if name == MAC:
                label, pattern = "oa-mac", r"oa-mac1-[a-f0-9]{12}"
            elif name == WIN:
                label, pattern = "windows-2025", r"(?!oa-).+"
            elif name == "mutants":
                label, pattern = "oa-linux-mutants", r"oa-big[34]-[a-f0-9]{12}"
            elif name in BIG:
                label, pattern = "oa-linux-big", r"oa-big[1-4]-[a-f0-9]{12}"
            else:
                label, pattern = "oa-linux-small", r"oa-small[1-4]-[a-f0-9]{12}"
        else:
            label = "windows-2025" if name == WIN else "macos-15" if name == MAC else "ubuntu-24.04"
            pattern = r"(?!oa-).+"
        if job.get("labels") != [label] or not re.fullmatch(pattern, job.get("runner_name", "")):
            errors.append(f"{name}: 执行机标签或名字不对")
        steps = [(s.get("name"), s.get("conclusion")) for s in job.get("steps", [])]
        if not steps or not all(v in ("success", "skipped") for _, v in steps):
            errors.append(f"{name}: 步骤没全过")
        try:
            log = (root / f"{job.get('id')}.log").read_text(encoding="utf-8-sig")
        except OSError:
            errors.append(f"{name}: 缺日志")
            continue
        records = re.findall(r"^(?:[0-9T:.+-]+Z )?OA_PARITY (.+)$", log, re.M)
        if len(records) != 1:
            errors.append(f"{name}: OA_PARITY 记录应恰好一条")
            continue
        try:
            rec = json.loads(records[0])
        except ValueError:
            errors.append(f"{name}: OA_PARITY 不是 JSON")
            continue
        key = {"test ubuntu-24.04": "test", MAC: "test-macos", WIN: "test-windows"}.get(name, name)
        tests = rec.get("tests")
        if rec.get("sha") != source_sha or rec.get("job") != key:
            errors.append(f"{name}: 记录里的提交或作业名不对")
        if not isinstance(tests, list) or type(rec.get("count")) is not int or len(tests) != rec["count"]:
            errors.append(f"{name}: 记录的条数和名单对不上")
            continue
        if not all(isinstance(t, str) and t.strip() for t in tests):
            errors.append(f"{name}: 记录里有空测试名")
        if (name.startswith("test ") or name in ("offline", "plan", "rails")) and not tests:
            errors.append(f"{name}: 应有测试名却给了空表")
        observed[name] = (tuple(steps), collections.Counter(tests))
    return observed, errors
def compare_exports(hosted, private, sha, control):
    errors = []
    if not re.fullmatch(r"[a-f0-9]{40}", sha or "") or not re.fullmatch(r"[a-f0-9]{40}", control or ""):
        return ["sha 和 control 必须是完整 40 位提交号"]
    if sha == control:
        return ["sha 和 control 不能相同"]
    left, errs = _parity_inspect(hosted, sha, sha, False)
    errors += errs
    right, errs = _parity_inspect(private, sha, control, True)
    errors += errs
    if not errors:
        for job in sorted(JOBS_PARITY):
            if job not in left or job not in right:
                errors.append(f"{job}: 两边缺项")
            elif left[job] != right[job]:
                errors.append(f"{job}: 步骤或测试名单/多重数对不上")
    return errors
STAGES_ORDER = ["0", "1", "2A", "2B", "3", "4", "A", "B"]
UX_BY_STAGE = { "0": [], "1": ["UX01", "UX02", "UX03", "UX07"], "2A": ["UX01", "UX02", "UX03", "UX05", "UX07"], "2B": ["UX01", "UX02", "UX03", "UX04", "UX05", "UX07"],
    "3": ["UX01", "UX02", "UX03", "UX04", "UX05", "UX07"],
    "4": ["UX01", "UX02", "UX03", "UX04", "UX05", "UX06", "UX07"],
    "A": ["UX01", "UX02", "UX03", "UX04", "UX05", "UX06", "UX07", "UX08"],
    "B": ["UX01", "UX02", "UX03", "UX04", "UX05", "UX06", "UX07", "UX08"],
}
J_DUE_COUNTS = {"0": 0, "1": 3, "2A": 6, "2B": 12, "3": 14, "4": 15, "A": 16, "B": 16}
PROGRESSIVE_ROWS = [ ("test_pg01_base", "1", "X34", "scenarios", "linux", "clean cached"), ("test_pg01_catalog", "2A", "X41", "scenarios", "linux", "A B C D"),
    ("test_pg01_full", "4", "X46", "scenarios", "linux", "A B C D"),
    ("test_pg02_light", "2B", "X44", "scenarios", "linux", "chat submit"),
    ("test_pg03_branch", "2B", "X49", "joint", "linux", "exception review tool_entry child_entry dynamic_entry durable_wait"),
    ("test_pg03_reuse", "3", "X45", "scenarios", "linux macos windows", "draft publish pinned_flow"),
    ("test_pg04_cold", "2A", "X35", "joint", "linux windows", "mcp skill browser"),
    ("test_pg04_vendor", "2B", "X43", "joint", "linux windows", "deny allow"),
    ("test_pg04_remote", "3", "X45", "joint", "linux windows", "provider remote"),
    ("test_pg04_memory", "4", "X46", "joint", "linux macos", "irrelevant required"),
    ("test_pg05_release", "2B", "X44", "joint", "linux", "finish cancel keep"),
    ("test_pg05_chat", "4", "X50", "scenarios", "linux", "same fresh"),
    ("test_pg06_near", "2A", "X41", "joint", "linux windows", "zh en"),
    ("test_pg01_paired", "A", "D14", "evals/test_four_ways.py", "linux", "A B C D"),
]
STAGE_FILES = { 2: ["drill.json"], 3: ["usability.json"], 4: ["audit.json"], 5: ["coverage.json"], 6: ["mutants.json"], 7: ["perf.json"], }
RESULT_LABELS = { "drill.json": "drill", "usability.json": "usability", "audit.json": "audit", "daily.json": "daily", "coverage.json": "coverage",
    "mutants.json": "mutants",
    "perf.json": "perf",
    "finish-1.json": "finish-1",
    "finish-2A.json": "finish-2A",
    "finish-2B.json": "finish-2B",
    "finish-3.json": "finish-3",
    "finish-4.json": "finish-4",
    "finish-A.json": "finish-A",
    "finish-B.json": "finish-B",
    "judge-all.json": "judge-all",
    "jobs.json": "jobs",
}
EXCLUDED_PREFIXES = ("docs/", "evals/evidence/", "tests/data/compat/")
EXCLUDED_FILES = ("README.md", "README.txt", "README.rst")
STAGE_RANK = {"0": 0, "1": 1, "2A": 2, "2B": 3, "3": 4, "4": 5, "A": 6, "5": 7, "B": 8}
B_ONLY_SCENES = frozenset({"PT21", "PT22", "PT23", "PT24"})
REAL_EVIDENCE_FILES = frozenset({"real.json", "real.jsonl", "real.txt"})
GATE_STAGE_BY_VERSION = { (0, 2): "1", (0, 3): "2B", (0, 4): "3", (0, 5): "4", (1, 0): "A", }
GATE_SELFTEST_CLASSES = ("GateAndBreakChecks", "X45FixForwardChecks", "X45ReviewFixChecks", "X56BatchGateChecks")
def _parse_tag(tag):
    m = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)(?:-.*)?", tag or "")
    return tuple(int(x) for x in m.groups()) if m else None
def gate_stage_for_tag(tag):
    parsed = _parse_tag(tag)
    if parsed is None:
        return None
    major, minor = parsed[0], parsed[1]
    stage = GATE_STAGE_BY_VERSION.get((major, minor))
    if (major, minor) == (1, 0):
        stage = "A" if "-" in tag else "B"
    return stage
def report_step_errors(text, label):
    errors = []
    found = []
    for line in text.splitlines():
        m = re.match(r"^\s*step\s+(\d+)\s*:\s*(.*?)\s*$", line)
        if m:
            found.append((int(m.group(1)), m.group(2).strip()))
    counts = collections.Counter(n for n, _ in found)
    for n in sorted(counts):
        if n < 1 or n > 10:
            errors.append(f"{label}: step {n}: unexpected step line")
        elif counts[n] > 1:
            errors.append(f"{label}: step {n}: duplicate step line")
        elif not next(d for k, d in found if k == n):
            errors.append(f"{label}: step {n}: no content")
    for i in range(1, 10):
        if counts.get(i, 0) == 0:
            errors.append(f"{label}: step {i}: no result")
    if not errors:
        expected = list(range(1, 10)) + ([10] if counts.get(10) else [])
        if [n for n, _ in found] != expected:
            errors.append(f"{label}: step lines out of order")
    return errors
_BOOTSTRAP_CACHE = {}
def _bootstrap_module(root):
    path = pathlib.Path(root) / "docs/proposals/p15/bootstrap.py"
    if not path.is_file():
        return None
    key = str(path.resolve())
    if key in _BOOTSTRAP_CACHE:
        return _BOOTSTRAP_CACHE[key]
    try:
        spec = importlib.util.spec_from_file_location("p15_bootstrap", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception:
        mod = None
    _BOOTSTRAP_CACHE[key] = mod
    return mod
def progressive_manifest(root):
    mod = _bootstrap_module(root)
    if mod is not None:
        try:
            return mod.progressive_manifest()
        except Exception:
            return None
    return None
def job_manifest(root):
    mod = _bootstrap_module(root)
    if mod is not None:
        try:
            return mod.job_manifest("")
        except Exception:
            return None
    return None
def _stage_index(stage):
    return STAGES_ORDER.index(stage) if stage in STAGES_ORDER else -1
def _due(stage, first):
    a, b = _stage_index(stage), _stage_index(first)
    return a >= 0 and b >= 0 and a >= b
def _load_result(path):
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None, ""
    if not text.strip():
        return None, text
    try:
        doc = json.loads(text)
        if isinstance(doc, dict):
            return doc, text
    except ValueError:
        pass
    if str(path).endswith((".raw.log", ".stdout.log")):
        return None, text
    doc = {}
    for i, line in enumerate(text.splitlines()):
        if not line.strip():
            continue
        m = re.match(r"^\s*(?:commit|Commit)\s*[:=]\s*([0-9a-fA-F]{7,40})\s*$", line)
        if m:
            doc["commit"] = m.group(1)
            continue
        if i == 0 and re.fullmatch(r"\s*[0-9a-fA-F]{7,40}\s*", line):
            doc["commit"] = line.strip()
            continue
        m = re.match(r"^\s*([A-Za-z0-9_-]+)\s*:\s*(.*?)\s*$", line)
        if m:
            doc[m.group(1).lower()] = m.group(2)
    return (doc if doc else None), text
def _commit_of(doc):
    if not isinstance(doc, dict):
        return ""
    for key in ("commit", "Commit", "candidate", "head_sha", "sha"):
        value = doc.get(key)
        if isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{7,40}", value.strip()):
            return value.strip()
    return ""
def _items_of(doc):
    if not isinstance(doc, dict):
        return None
    for key in ("scenes", "results", "rows", "items", "cases", "entries", "checks", "questions", "runs", "files"):
        value = doc.get(key)
        if isinstance(value, (list, dict)):
            return value
    return None
def _is_pass(value):
    if value is True:
        return True
    if isinstance(value, dict):
        value = value.get("status", value.get("result"))
    return str(value).strip().lower() in ("pass", "passed", "ok", "success", "green", "done")
def _gh(root, args, timeout=60):
    try:
        proc = subprocess.run(["gh", *args], cwd=root, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None, None
    if proc.returncode != 0:
        return proc.returncode, None
    return 0, proc.stdout
def _gh_bytes(root, args, timeout=120):
    try:
        proc = subprocess.run(["gh", *args], cwd=root, capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None, "gh unavailable or timed out"
    if proc.returncode != 0:
        msg = proc.stderr.decode("utf-8", "replace").strip()[-300:]
        return None, f"gh exit {proc.returncode}: {msg}"
    return proc.stdout, ""
_REPO_OVERRIDE = None
def set_repo_override(repo):
    global _REPO_OVERRIDE
    _REPO_OVERRIDE = repo or None
def _repo_name(root):
    if _REPO_OVERRIDE:
        return _REPO_OVERRIDE
    return os.environ.get("GH_REPO") or os.environ.get("GITHUB_REPOSITORY") or ""
def _gh_api_result(root, endpoint):
    repo = _repo_name(root)
    if not repo:
        return None, "GH_REPO/GITHUB_REPOSITORY is not set"
    rc, out = _gh(root, ["api", f"repos/{repo}/{endpoint}"])
    if rc is None:
        return None, "gh is not available"
    if rc != 0 or out is None:
        return None, f"gh api {endpoint} failed (exit {rc})"
    try:
        return json.loads(out), ""
    except ValueError as e:
        return None, f"gh api {endpoint}: invalid JSON: {e}"
def _gh_api(root, endpoint):
    data, _ = _gh_api_result(root, endpoint)
    return data
def _load_artifacts_mapping(path):
    """返回 (mapping, duplicate_keys)；重复键不静默合并。"""
    if not path.is_file():
        return None, []
    duplicates = []
    def hook(pairs):
        out = {}
        for key, value in pairs:
            if key in out:
                duplicates.append(key)
            out[key] = value
        return out
    try:
        data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=hook)
    except (OSError, ValueError):
        return None, duplicates
    if not isinstance(data, dict):
        return None, duplicates
    return data, duplicates
def _artifact_id(root, stage_dir, filename, doc):
    """只按精确相对路径认 artifact id，同一 basename 的别的路径不算。"""
    data, _dups = _load_artifacts_mapping(stage_dir / "artifacts.json")
    rel = str(filename).replace("\\", "/")
    value = None
    if isinstance(data, dict):
        for key, val in data.items():
            if str(key).replace("\\", "/") == rel:
                value = val
                break
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return str(value)
def _step_for_name(name):
    rel = str(name).replace("\\", "/")
    base = pathlib.Path(rel).name
    sm = re.match(r"^step(\d+)[.-]", base)
    if sm:
        return min(10, int(sm.group(1)))
    if base in ("linux.json", "macos.json", "windows.json"):
        return 1
    if base.startswith("step1-"):
        return 1
    if base == "drill.json" or base.startswith("step2-"):
        return 2
    if base in ("usability.json", "daily.json") or base.startswith("step3-"):
        return 3
    if base in ("audit.json", "nightly.json", "verdicts.json") or base.startswith("step4-"):
        return 4
    if base == "coverage.json" or base.startswith("step5-"):
        return 5
    if base == "mutants.json" or base.startswith("step6-"):
        return 6
    if base == "perf.json" or base.startswith("step7-"):
        return 7
    if base.startswith("finish-") or base in ("judge-all.json", "jobs.json") or base.startswith("step9-"):
        return 9
    if base.startswith("step8-"):
        return 8
    if base.startswith("step10-"):
        return 10
    return 9
def _parse_review(text, path):
    doc = {"path": path, "text": text, "commit": "", "round": None, "token": "", "issue": None, "result": ""}
    m = re.search(r"(?m)^\s*Commit\s*:\s*([0-9a-fA-F]{7,40})\s*$", text)
    if m:
        doc["commit"] = m.group(1).strip()
    m = re.search(r"(?m)^\s*Round\s*:\s*(\d+)\s*$", text)
    doc["round_explicit"] = bool(m)
    if m:
        doc["round"] = int(m.group(1))
    if doc["round"] is None:
        fm = re.search(r"-review-(\d+)\.md$", path.name)
        if fm:
            doc["round"] = int(fm.group(1))
    m = re.search(r"(?m)^\s*Token\s*:\s*(\S+)\s*$", text)
    if m:
        doc["token"] = m.group(1).strip()
    m = re.search(r"(?m)^\s*Issue\s*:\s*#?(\d+)\s*$", text)
    if m:
        doc["issue"] = int(m.group(1))
    m = re.search(r"(?m)^\s*Result\s*:\s*(\S+)\s*$", text)
    if m:
        doc["result"] = m.group(1).strip().lower()
    return doc
def _read_acceptance(path):
    try:
        return path.read_text(encoding="utf-8"), ""
    except UnicodeDecodeError:
        return None, f"bad acceptance file {path.name}: not utf-8"
    except OSError:
        return None, f"bad acceptance file {path.name}: cannot read"
def _review_file_errors(path):
    text, err = _read_acceptance(path)
    if err:
        return [err]
    missing = []
    if not re.search(r"(?m)^\s*Commit\s*:\s*[0-9a-fA-F]{40}\s*$", text):
        missing.append("commit is not 40 hex")
    if not re.search(r"(?m)^\s*Round\s*:\s*\d+\s*$", text):
        missing.append("no Round")
    if not re.search(r"(?m)^\s*Result\s*:\s*\S+\s*$", text):
        missing.append("no Result")
    return [f"bad acceptance file {path.name}: {', '.join(missing)}"] if missing else []
def _issue_lookup(root, stage, candidate):
    repo = _repo_name(root)
    owner = repo.split("/", 1)[0] if "/" in repo else ""
    issues = []
    page = 1
    while page <= 50:
        data, err = _gh_api_result(root, f"issues?state=all&per_page=100&page={page}")
        if err:
            return None, f"acceptance issue lookup failed: {err}"
        if not isinstance(data, list):
            return None, "acceptance issue lookup returned no list"
        for item in data:
            if not isinstance(item, dict) or item.get("pull_request"):
                continue
            body = item.get("body") or ""
            info = {"number": item.get("number"), "body": body, "state": item.get("state"), "round": None, "token": "", "commit": "", "batch": "", "author": ""}
            user = item.get("user") if isinstance(item.get("user"), dict) else {}
            info["author"] = str(user.get("login") or "")
            m = re.search(r"(?m)^\s*Round\s*:\s*(\d+)\s*$", body)
            if m:
                info["round"] = int(m.group(1))
            m = re.search(r"(?m)^\s*Token\s*:\s*(\S+)\s*$", body)
            if m:
                info["token"] = m.group(1).strip()
            m = re.search(r"(?m)^\s*Commit\s*:\s*([0-9a-fA-F]{7,40})\s*$", body)
            if m:
                info["commit"] = m.group(1).strip()
            m = re.search(r"(?m)^\s*Batch\s*:\s*(\S+)\s*$", body)
            if m:
                info["batch"] = m.group(1).strip()
            if info["author"] and owner and info["author"] != owner:
                continue
            if candidate and info["commit"] and info["commit"] != candidate:
                continue
            if candidate and not info["commit"] and candidate not in body:
                continue
            if info["batch"] and info["batch"] != stage:
                continue
            issues.append(info)
        if len(data) < 100:
            break
        page += 1
    if not issues:
        return None, ""
    issues.sort(key=lambda x: (x.get("round") or 0, x.get("number") or 0))
    return issues[-1], ""
def _task_cards(root):
    tasks_dir = pathlib.Path(root) / "docs" / "tasks"
    if not tasks_dir.is_dir():
        return None
    cards = {}
    for card_file in sorted(tasks_dir.glob("*.json")):
        try:
            doc = json.loads(card_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(doc, dict):
            continue
        for card in doc.get("tasks", []):
            if isinstance(card, dict) and card.get("id"):
                cards[str(card["id"])] = card
    return cards or None
def _stage_review_cards(cards, stage):
    mapped = {"A": "5", "B": "5"}.get(str(stage), str(stage))
    skeleton = {cid for cid, card in cards.items() if str(cid).startswith("P15-G") and str(card.get("stage") or "") == mapped}
    critical = set()
    for cid, card in cards.items():
        if str(card.get("stage") or "") != mapped:
            continue
        parts = str(cid).split("-")
        letter = parts[1][0] if len(parts) > 1 and parts[1] else ""
        crashes = any(isinstance(case, dict) and case.get("kind") == "crash" for case in (card.get("cases") or []))
        if letter in ("F", "L", "P") or (letter == "R" and crashes):
            critical.add(str(cid))
    return skeleton | critical
def _section_value(body, key, others):
    for line in body.splitlines():
        m = re.search(r"\b" + key + r"\s*:\s*(.*)$", line)
        if not m:
            continue
        value = m.group(1)
        for other in others:
            value = re.split(r"\s+" + other + r"\s*:", value, maxsplit=1)[0]
        return value.strip()
    return ""
def _field_valid(value):
    if not value or len(value) <= 1:
        return False
    return value.strip().lower() not in ("x", "?", "-", "none", "null", "todo", "tbd", "n/a")
def _normalize_model(value):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", str(value or "").lower())).strip()
def _model_recorded(model, models):
    if not isinstance(models, dict):
        return False
    wanted = _normalize_model(model)
    if not wanted:
        return False
    for key, count in models.items():
        try:
            if int(count) <= 0:
                continue
        except (TypeError, ValueError):
            continue
        name = _normalize_model(key)
        if name and (wanted == name or wanted in name or name in wanted):
            return True
    return False
def _session_record_for(root, stage, session):
    if root is None or not re.fullmatch(r"[A-Za-z0-9._-]+", str(session or "")):
        return None
    dirs = [str(stage)] + (["5"] if str(stage) in ("A", "B") else [])
    for name in dirs:
        path = pathlib.Path(root) / "docs" / "evidence" / "gates" / name / f"{session}.json"
        if not path.is_file():
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None
        return doc if isinstance(doc, dict) else None
    return None
def _sections_ok(text, root=None, stage=None, candidate=None):
    lines = text.splitlines()
    headings = []
    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s*(.*)$", line)
        if m:
            headings.append((i, len(m.group(1)), m.group(2).strip()))
    wanted = [ ("总体通读", r"^总体通读(?:（Opus 5\.6）)?$", ("Opus 5.6",), False), ("状态机", r"^(?:状态机、事务、权限通读|状态机/事务/权限通读)(?:（Fable 5\.2）)?$", ("Fable 5.2",), True),
        ("管得太死的", r"^校验[“\"']管得太死(?:的)?[”\"']?(?:（不过度限制）的通读)?$", ("Opus 5.6", "Fable 5.2"), False),
        ("证据与未运行项", r"^证据与未运行项$", (), False),
    ]
    checks = {name: False for name, _, _, _ in wanted}
    card_sets = {}
    found = {}
    for name, pattern, models, need_cards in wanted:
        for idx, (line_no, level, title) in enumerate(headings):
            if not re.match(pattern, title):
                continue
            end = len(lines)
            for next_no, next_level, _ in headings[idx + 1:]:
                if next_level <= level:
                    end = next_no
                    break
            body = "\n".join(lines[line_no + 1:end])
            if name == "证据与未运行项" and body.strip().lower() == "none":
                checks[name] = True
                break
            session = _section_value(body, "Session", ("Model", "Cards"))
            model = _section_value(body, "Model", ("Session", "Cards"))
            if not _field_valid(session) or not _field_valid(model):
                continue
            if models and model.strip() not in models:
                continue
            cm = re.search(r"(?m)\bCards\s*:\s*(.+)$", body)
            cards = set(re.findall(r"\bP1\d*-[A-Z]\d+\b", cm.group(1))) if cm else set()
            if need_cards:
                if not cards:
                    continue
                card_sets[name] = cards
            found[name] = (session, model, cards)
            checks[name] = True
            break
    if candidate:
        m = re.search(r"(?m)^\s*Commit\s*:\s*([0-9a-fA-F]{40})\s*$", text)
        commit = m.group(1).strip() if m else ""
        if not commit or commit != candidate:
            checks["总体通读"] = False
    if root is not None and stage is not None:
        cards = _task_cards(root)
        if cards is None:
            checks["状态机"] = False
        else:
            expected = _stage_review_cards(cards, stage)
            if expected and not expected.issubset(card_sets.get("状态机", set())):
                checks["状态机"] = False
        for name, ok in list(checks.items()):
            if not ok or name not in found:
                continue
            session, model, section_cards = found[name]
            record = _session_record_for(root, stage, session)
            if not isinstance(record, dict) or str(record.get("session") or "") != session:
                checks[name] = False
                continue
            if not _model_recorded(model, record.get("models")):
                checks[name] = False
                continue
            rec_cards = {str(x) for x in (record.get("cards") or [])}
            if section_cards and not section_cards.issubset(rec_cards):
                checks[name] = False
                continue
            rec_commit = str(record.get("commit") or "")
            if not rec_commit or (candidate and rec_commit != candidate):
                checks[name] = False
    return checks
def _jobs_due(stage, root=None):
    due = []
    rows = job_manifest(root) if root is not None else None
    ordered = []
    if rows:
        for row in rows:
            if _due(stage, str(row.get("first_due") or "")):
                jid = str(row.get("id") or "")
                if jid and jid not in ordered:
                    ordered.append(jid)
    if ordered:
        for jid in ordered:
            due.append((jid, "job"))
    else:
        n = J_DUE_COUNTS.get(stage, 0)
        for i in range(1, n + 1):
            due.append(("J%02d" % i, "job"))
    for cid, (first, _owners) in sorted(_ca_manifest(root).items()):
        if _due(stage, str(first or "")):
            due.append((cid, "job"))
    return due
def _ca_manifest(root=None):
    mod = _bootstrap_module(root) if root is not None else None
    jobs = getattr(mod, "JOBS", None) if mod is not None else None
    out = {}
    if isinstance(jobs, dict):
        idx = 0
        for stage in STAGES_ORDER:
            if stage not in jobs:
                continue
            for group in jobs.get(stage) or ():
                idx += 1
                jid = f"J{idx:02d}"
                for token in str(group).split():
                    if not re.fullmatch(r"CA\d{2}", token):
                        continue
                    first, owners = out.get(token, (stage, []))
                    if 0 <= _stage_index(stage) < _stage_index(first):
                        first = stage
                    if jid not in owners:
                        owners.append(jid)
                    out[token] = (first, owners)
    if not out:
        out = {f"CA{i:02d}": ("2B", []) for i in range(1, 9)}
    return out
def _progressive_due(stage, root=None):
    wanted = []
    rows = progressive_manifest(root) if root is not None else None
    if rows:
        for row in rows:
            if not _due(stage, str(row.get("first_due") or "")):
                continue
            selector = str(row.get("selector") or "")
            path = str(row.get("file") or "")
            systems = row.get("systems") or []
            groups = row.get("groups") or []
            for sysname in systems:
                for group in groups:
                    wanted.append((selector, path, str(sysname), str(group)))
        return wanted
    for selector, first, author, target, systems, groups in PROGRESSIVE_ROWS:
        if not _due(stage, first):
            continue
        if target.endswith(".py"):
            path = target
        else:
            path = "tests/" + target + "/tests/outer_" + author.lower() + ".rs"
        for sysname in systems.split():
            for group in groups.split():
                wanted.append((selector, path, sysname, group))
    return wanted
def _validate_jobs(jobs_doc, stage, candidate, root=None):
    errors = []
    due_lines = []
    pending_lines = []
    expected_pkg = ""
    expected_crit = ""
    jobs = []
    if not isinstance(jobs_doc, dict):
        return ["jobs: no result"], due_lines, pending_lines, "", ""
    jc = _commit_of(jobs_doc)
    if candidate and jc != candidate:
        errors.append("jobs: result is for another commit")
    if jobs_doc.get("result") is not None and not _is_pass(jobs_doc.get("result")):
        errors.append(f"jobs: {jobs_doc.get('message') or jobs_doc.get('result')}")
    expected_pkg = str(jobs_doc.get("package") or "")
    expected_crit = str(jobs_doc.get("criteria") or "")
    if not expected_pkg:
        errors.append("jobs: missing package")
    if not expected_crit:
        errors.append("jobs: missing criteria")
    raw_jobs = jobs_doc.get("jobs")
    if not isinstance(raw_jobs, list):
        errors.append("jobs: no rows")
        return errors, due_lines, pending_lines, expected_pkg, expected_crit
    if len(raw_jobs) == 0:
        errors.append("jobs: 0 rows")
        return errors, due_lines, pending_lines, expected_pkg, expected_crit
    packages = set()
    criteria = set()
    seen = {}
    ids = set()
    for row in raw_jobs:
        if not isinstance(row, dict):
            errors.append("jobs: bad row")
            continue
        jobs.append(row)
        row_id = str(row.get("id") or "")
        kind = str(row.get("kind") or ("progressive" if row.get("selector") else "job"))
        if kind == "progressive":
            selector = str(row.get("selector") or row_id)
            sysname = str(row.get("system") or "")
            group = str(row.get("group") or "")
            key = (selector, sysname, group)
            if key in seen:
                errors.append(f"{selector}/{sysname}/{group}: duplicate result")
            seen[key] = row
            files = set()
            for sel, _first, author, target, _systems, _groups in PROGRESSIVE_ROWS:
                if sel != selector:
                    continue
                files.add(target if target.endswith(".py") else "tests/" + target + "/tests/outer_" + author.lower() + ".rs")
            if row.get("file") and row.get("file") not in files:
                errors.append(f"{selector}: wrong file")
            if not _is_pass(row.get("status")):
                errors.append(f"{selector}/{sysname}/{group}: {row.get('result') or row.get('status') or 'no result'}")
        else:
            job_id = row_id or str(row.get("selector") or "")
            if not job_id:
                errors.append("jobs: row without id")
                continue
            ids.add(job_id)
            if job_id in seen.get("_jobs", set()):
                errors.append(f"{job_id}: duplicate result")
            seen.setdefault("_jobs", set()).add(job_id)
            status = row.get("status")
            authorized = row.get("authorized", True)
            disclosed = row.get("disclosed", False)
            if job_id == "J16" and not _is_pass(status):
                if not authorized and disclosed and str(status).strip().lower() in ("not run", "not_run", "missing"):
                    pending_lines.append((job_id, row))
                else:
                    errors.append(f"{job_id}: {status or 'no result'}")
            elif job_id == "J16" and _is_pass(status) and not authorized:
                errors.append("J16: ran without authorization")
            elif not _is_pass(status):
                errors.append(f"{job_id}: {status or 'no result'}")
            if job_id == "J14":
                groups = row.get("groups") or []
                if "UX04" not in groups or row.get("full_load") is not True:
                    errors.append("J14: missing UX04 full load")
        for field, val, allowed in ( ("commit", _commit_of(row) or str(row.get("commit") or ""), {candidate} if candidate else set()),
            ("package", str(row.get("package") or ""), {expected_pkg} if expected_pkg else set()),
            ("criteria", str(row.get("criteria") or ""), {expected_crit} if expected_crit else set()),
            ("step", str(row.get("step") or ""), {"9"}),
        ):
            if not val:
                errors.append(f"{row_id or row.get('selector')}: missing {field}")
            elif allowed and val not in allowed:
                errors.append(f"{row_id or row.get('selector')}: {field} mismatch")
        if row.get("package"):
            packages.add(str(row.get("package")))
        if row.get("criteria"):
            criteria.add(str(row.get("criteria")))
    if len(packages) > 1:
        errors.append("same commit with another package")
    if len(criteria) > 1:
        errors.append("criteria version changed")
    for want_id, kind in _jobs_due(stage, root):
        if kind == "job":
            row = next((r for r in jobs if not r.get("selector") and (str(r.get("id") or "") == want_id)), None)
            if row is None:
                errors.append(f"{want_id}: no result")
            elif _is_pass(row.get("status")):
                due_lines.append((want_id, row))
            elif (want_id == "J16" and row.get("authorized") is False and row.get("disclosed")
                  and str(row.get("status")).strip().lower() in ("not run", "not_run", "missing")):
                pending_lines.append((want_id, row))
            else:
                errors.append(f"{want_id}: {row.get('status') or 'no result'}")
    seen_job_ids = set()
    for row in jobs:
        if row.get("selector"):
            continue
        rid = str(row.get("id") or "")
        if rid in seen_job_ids:
            errors.append(f"{rid}: duplicate result")
        seen_job_ids.add(rid)
    wanted = _progressive_due(stage, root)
    wanted_keys = {(s, sysname, grp) for s, _path, sysname, grp in wanted}
    for selector, path, sysname, grp in wanted:
        row = seen.get((selector, sysname, grp))
        if row is None:
            errors.append(f"{selector}/{sysname}/{grp}: no result")
        elif row.get("file") and row.get("file") != path:
            errors.append(f"{selector}/{sysname}/{grp}: wrong file")
        elif _is_pass(row.get("status")):
            due_lines.append((f"{selector}/{sysname}/{grp}", row))
        else:
            errors.append(f"{selector}/{sysname}/{grp}: {row.get('status') or 'no result'}")
    for key, row in seen.items():
        if key == "_jobs":
            continue
        if key not in wanted_keys:
            errors.append(f"{key[0]}/{key[1]}/{key[2]}: not due")
    return errors, due_lines, pending_lines, expected_pkg, expected_crit
def _judge_due(root, stage):
    if root is None:
        return {"regression": 32}, []
    path = pathlib.Path(root) / "evals" / "lines.toml"
    if not path.is_file():
        return {"regression": 32}, []
    try:
        doc = _toml(path)
    except Exception:
        return {"regression": 32}, []
    current = STAGE_RANK.get(stage)
    reg_count = 32
    required = []
    for name, val in doc.items():
        if not isinstance(val, dict):
            continue
        if name == "regression":
            n = val.get("n")
            if type(n) is int and n > 0:
                reg_count = n
            continue
        if not any(k in val for k in ("from", "to", "n", "pass", "runs")):
            continue
        if current is None:
            continue
        frm = STAGE_RANK.get(str(val.get("from") or "1"), 1)
        to = val.get("to")
        to_rank = STAGE_RANK.get(str(to), STAGE_RANK["B"]) if to is not None else STAGE_RANK["B"]
        if frm <= current <= to_rank:
            required.append(name)
    return {"regression": reg_count}, required
# judge-v1: keys are format="judge-v1", commit, stage, result, package, criteria,
# suites (map name -> {"result"/"status","questions","runs","authorized","disclosed"}),
# and not_run (list of disclosed not-run entries). finish-<batch> is not part of
# judge-v1; it is checked separately from step9-finish-<batch>.
JUDGE_V1_SAMPLE = { "format": "judge-v1", "commit": "0" * 40, "stage": "1", "result": "pass", "package": "pkg", "criteria": "criteria-v1", "suites": {
        "regression": {"questions": {f"q{i:02d}": ["pass", "pass", "pass"] for i in range(32)}},
    },
    "not_run": [],
}
def _validate_judge(doc, stage, candidate, label, root=None):
    errors = []
    if not isinstance(doc, dict):
        return [f"{label}: no result"]
    if doc.get("format") != "judge-v1":
        return [f"{label}: judge-all.json is not judge-v1"]
    jc = _commit_of(doc)
    if candidate and jc != candidate:
        errors.append(f"{label}: result is for another commit")
    if doc.get("result") is not None and not _is_pass(doc.get("result")):
        errors.append(f"{label}: {doc.get('message') or doc.get('result')}")
    allowed_stage = {str(stage)} | ({"5"} if stage in ("A", "B") else set())
    if doc.get("stage") and str(doc.get("stage")) not in allowed_stage:
        errors.append(f"{label}: result is for another batch")
    if not str(doc.get("package") or "").strip():
        errors.append(f"{label}: missing package")
    if not str(doc.get("criteria") or "").strip():
        errors.append(f"{label}: missing criteria")
    suites = doc.get("suites")
    if not isinstance(suites, dict):
        suites = {}
    reg = suites.get("regression")
    counts, required = _judge_due(root, stage)
    expected_n = counts.get("regression", 32)
    reg_unauth = (isinstance(reg, dict) and str(reg.get("result", reg.get("status")) or "").strip().lower() in ("not run", "not_run", "missing")
                  and reg.get("authorized") is False
                  and _not_run_disclosure(root, reg, ("regression",)))
    if reg is None:
        errors.append(f"{label}: regression: no result")
    elif reg_unauth:
        pass
    else:
        questions = reg.get("questions") if isinstance(reg, dict) else reg
        if not isinstance(questions, dict) or len(questions) == 0:
            errors.append(f"{label}: regression: 0 rows")
        else:
            if len(questions) != expected_n:
                errors.append(f"{label}: regression: missing rows")
            wrong = 0
            whole_failed = False
            not_run_entries = doc.get("not_run") or []
            disclosed_map = {}
            if isinstance(not_run_entries, list):
                for e in not_run_entries:
                    if isinstance(e, dict) and e.get("question"):
                        disclosed_map[str(e.get("question"))] = e
            for qid, runs in questions.items():
                if not isinstance(runs, list) or len(runs) != 3:
                    errors.append(f"{label}: regression: {qid}: missing runs")
                    continue
                statuses = [str(x).strip().lower() if not isinstance(x, dict) else str(x.get("status", "")).strip().lower() for x in runs]
                if all(s in ("not run", "not_run", "missing") for s in statuses):
                    entry = disclosed_map.get(str(qid))
                    if (not entry or entry.get("authorized") is not False or not _not_run_disclosure(root, entry, ("regression", str(qid)))):
                        errors.append(f"{label}: regression: {qid}: failure rewritten as not run")
                    continue
                if any(s in ("not run", "not_run", "missing") for s in statuses):
                    errors.append(f"{label}: regression: {qid}: failure rewritten as not run")
                    continue
                fails = sum(1 for s in statuses if s != "pass" and s not in ("passed", "ok", "success"))
                wrong += fails
                if fails == 3:
                    whole_failed = True
            if wrong > 3:
                errors.append(f"{label}: regression: below the line")
            if whole_failed:
                errors.append(f"{label}: regression: a whole question failed")
    reg_entries = None
    src = None
    if root is not None:
        try:
            src = _toml(pathlib.Path(root) / "evals" / "lines.toml")
        except Exception:
            src = None
    for name in required:
        entries = None
        if isinstance(src, dict) and isinstance(src.get(name), dict):
            entries = src[name].get("entries")
        keys = [f"{name}.{e}" for e in entries] if isinstance(entries, list) and entries else [name]
        for k in keys:
            if k not in suites:
                errors.append(f"{label}: {k}: no result")
                continue
            v = suites.get(k)
            if isinstance(v, dict):
                status = v.get("result", v.get("status"))
                if status is None:
                    errors.append(f"{label}: {k}: no result")
                elif _is_pass(status):
                    continue
                elif (str(status).strip().lower() in ("not run", "not_run", "missing") and v.get("authorized") is False and _not_run_disclosure(root, v, (k, name))):
                    continue
                else:
                    errors.append(f"{label}: {k}: {v.get('message') or status}")
            else:
                if not _is_pass(v):
                    errors.append(f"{label}: {k}: {v or 'no result'}")
    return errors
def _due_scenes(root, stage):
    info = _scene_due_cases(root, stage)
    return None if info is None else info["scene_ids"]
def _parse_slowdown(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip()
    if not text:
        return None
    m = re.fullmatch(r"([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*%?", text)
    if not m:
        return None
    try:
        return float(m.group(1))
    except ValueError:
        return None
def _meta_load(path):
    try:
        doc = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return doc if isinstance(doc, dict) else None
def _meta_common(meta, candidate, step, label, errors):
    if not isinstance(meta, dict):
        errors.append((step, f"{label}: meta is not readable"))
        return False
    ok = True
    commit = _commit_of(meta) or str(meta.get("commit") or "")
    if not commit:
        errors.append((step, f"{label}: meta has no commit"))
        ok = False
    elif candidate and commit != candidate:
        errors.append((step, f"{label}: result is for another commit"))
        ok = False
    for key in ("start", "end"):
        if not str(meta.get(key) or "").strip():
            errors.append((step, f"{label}: meta has no {key} time"))
            ok = False
    if not isinstance(meta.get("exit_code"), int):
        errors.append((step, f"{label}: meta has no exit code"))
        ok = False
    return ok
def _meta_raw_text(stage_dir, meta, default_name):
    raw = meta.get("raw")
    names = []
    if isinstance(raw, list):
        names = [str(x) for x in raw if str(x).strip()]
    elif isinstance(raw, str) and raw.strip():
        names = [raw.strip()]
    if not names:
        names = [default_name]
    texts = []
    for name in names:
        path = stage_dir / name
        if not path.is_file():
            return None, names
        try:
            texts.append(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            return None, names
    return "\n".join(texts), names
def _meta_json_text(stage_dir, meta, default_name):
    raw = meta.get("raw") if isinstance(meta, dict) else ""
    stdout = meta.get("stdout") if isinstance(meta, dict) else ""
    candidates = []
    raw_s = raw.strip() if isinstance(raw, str) and raw.strip() else ""
    if raw_s and not raw_s.endswith(".raw.log"):
        candidates.append(raw_s)
    if isinstance(stdout, str) and stdout.strip():
        candidates.append(stdout.strip())
    if raw_s:
        if raw_s.endswith(".raw.log"):
            candidates.append(raw_s[:-8] + ".stdout.log")
        candidates.append(raw_s)
    if not candidates:
        candidates = [default_name, default_name.replace(".raw.log", ".stdout.log"), default_name.replace(".raw.json", ".stdout.log")]
    seen = []
    for name in candidates:
        if name in seen:
            continue
        seen.append(name)
        path = stage_dir / name
        if path.is_file():
            try:
                return path.read_text(encoding="utf-8", errors="replace"), name
            except OSError:
                continue
    return None, candidates
def _prog_matches(prog, path):
    if not prog:
        return False
    pr = str(prog).replace("\\", "/").lower()
    p = str(path).replace("\\", "/").lower()
    base = p.rsplit("/", 1)[-1]
    stem = base.rsplit(".", 1)[0]
    cands = {p, base, stem}
    for mark in ("/tests/", "tests/"):
        if mark in p:
            tail = p.split(mark, 1)[1]
            cands.add(tail)
            cands.add(tail.rsplit(".", 1)[0])
            cands.add(tail.split("/", 1)[0].rsplit(".", 1)[0])
            if p.startswith("crates/") and mark == "/tests/":
                pkg = p.split("/", 1)[1].split("/", 1)[0]
                first = tail.split("/", 1)[0].rsplit(".", 1)[0]
                cands.add(pkg + "::" + first)
    cands.discard("")
    for c in cands:
        if pr == c or pr.endswith("/" + c) or pr.endswith("::" + c) or pr.endswith(" " + c):
            return True
        if pr.startswith(c + ".") or ("." + c + ".") in pr or pr.endswith("." + c):
            return True
    return False
def _fn_matches(name, fn):
    names = {str(name), str(name).rsplit("::", 1)[-1]}
    wanted = {str(fn), "test_" + str(fn)}
    for n in names:
        if n in wanted or n.rsplit("::", 1)[-1] in wanted:
            return True
    return False
def _parse_test_log_entries(text):
    entries = []
    status = {}
    def keys_for(prog, name):
        keys = []
        full = (prog + "::" + name) if prog else name
        for key in (full, name, name.rsplit("::", 1)[-1]):
            if key and key not in keys:
                keys.append(key)
        return keys
    def record(prog, name, state):
        entries.append((prog, name, state))
        for key in keys_for(prog, name):
            prev = status.get(key)
            if prev == "fail":
                continue
            if prev == "skipped" and state == "pass":
                continue
            status[key] = state
    def split_name(rest):
        raw = re.sub(r"^\(\s*\d+/\d+\s*\)\s*", "", rest.strip())
        raw = re.sub(r"\s+\([^)]*\)\s*$", "", raw)
        first = raw.split(" ", 1)[0] if " " in raw else raw
        if " " in raw and "::" in first:
            prog, name = raw.split(" ", 1)
        elif "::" in raw:
            prog, name = raw.rsplit("::", 1)
            if " " in name:
                left, name = name.rsplit(" ", 1)
                prog = prog + "::" + left
        elif " " in raw:
            parts = raw.split(" ")
            prog = " ".join(parts[:-1])
            name = parts[-1]
        else:
            prog, name = "", raw
        return prog, name, raw
    current = []
    last = []
    for line in text.splitlines():
        line = re.sub(r"\x1b\[[0-9;]*m", "", line)
        m = re.match(r"^\s*START\s+\[[^\]]*\]\s+(.+?)\s*$", line)
        if m:
            prog, name, _raw = split_name(m.group(1))
            current = [(prog, name)]
            last = current
            continue
        if re.match(r"^\s*skipped:\s*no\b", line):
            for prog, name in (current or last):
                record(prog, name, "skipped")
            continue
        m = re.match(r"^\s*(PASS|FAIL|LEAK|TIMEOUT|SKIP)\s+\[[^\]]*\]\s+(.+?)\s*$", line)
        if m:
            state = ("pass" if m.group(1) in ("PASS", "LEAK") else ("skipped" if m.group(1) == "SKIP" else "fail"))
            prog, name, _raw = split_name(m.group(2))
            record(prog, name, state)
            last = [(prog, name)]
            current = []
            continue
        m = re.match(r"^(\S+\.py)::([\w.\[\]:-]+)\s+(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)\b", line)
        if m:
            tail = m.group(2).rsplit("::", 1)[-1]
            state = {"PASSED": "pass", "XFAIL": "pass", "FAILED": "fail", "ERROR": "fail", "XPASS": "fail", "SKIPPED": "skipped"}[m.group(3)]
            record(m.group(1), tail, state)
            last = [(m.group(1), tail)]
            current = []
            continue
        m = re.match(r"^FAILED\s+(\S+\.py)::([\w.\[\]:-]+)\b", line)
        if m:
            tail = m.group(2).rsplit("::", 1)[-1]
            record(m.group(1), tail, "fail")
            last = [(m.group(1), tail)]
            current = []
            continue
        m = re.match(r"^(test_\w+)\s+\(([^)]+)\)\s+\.\.\.\s+(.+?)\s*$", line)
        if m:
            rest = m.group(3).lower()
            state = "pass" if rest.startswith("ok") else ( "skipped" if rest.startswith("skipped") else "fail")
            record(m.group(2), m.group(1), state)
            last = [(m.group(2), m.group(1))]
            current = []
            continue
        m = re.match(r"^test\s+(\S+)\s+\.\.\.\s+(ok|FAILED|ignored)\s*$", line)
        if m:
            state = {"ok": "pass", "FAILED": "fail", "ignored": "skipped"}[m.group(2)]
            record("", m.group(1), state)
            last = [("", m.group(1))]
            current = []
    return status, entries
def _parse_test_log(text):
    return _parse_test_log_entries(text)[0]
def _entries_state(entries, fn, paths=None):
    states = []
    for prog, name, state in entries:
        if not _fn_matches(name, fn):
            continue
        if paths and not any(_prog_matches(prog, path) for path in paths):
            continue
        states.append(state)
    if not states:
        return None
    if "fail" in states:
        return "fail"
    if "skipped" in states:
        return "skipped"
    return "pass"
def _scene_due_cases(root, stage):
    path = pathlib.Path(root) / "docs" / "tasks" / "_p15-scenes.json"
    if not path.is_file():
        return None
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    scenes = doc.get("scenes") if isinstance(doc, dict) else doc
    if not isinstance(scenes, list):
        return None
    current = STAGE_RANK.get(stage)
    if current is None:
        return None
    cards = _task_cards(root) or {}
    def rank(value):
        return STAGE_RANK.get(str(value or ""))
    result = {"linux": [], "macos": [], "windows": []}
    ids = {"linux": [], "macos": [], "windows": []}
    excluded = {"linux": [], "macos": [], "windows": []}
    real_model = {"linux": set(), "macos": set(), "windows": set()}
    cases_meta = {}
    not_due = []
    for item in scenes:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        sid = str(item["id"])
        batch_raw = item.get("batch")
        batch_rank = rank(batch_raw)
        if stage == "A" and str(batch_raw) == "5" and sid not in B_ONLY_SCENES:
            batch_rank = current
        if batch_rank is None or batch_rank > current:
            not_due.append(sid)
            continue
        for sysname in ("linux", "macos", "windows"):
            cases = []
            other_os = False
            for case in item.get("cases") or []:
                if not isinstance(case, str):
                    continue
                card_id, _sep, fn = case.partition("/")
                card = cards.get(card_id) or {}
                card_raw = card.get("stage") or "1"
                card_rank = rank(card_raw)
                if stage == "A" and str(card_raw) == "5" and sid not in B_ONLY_SCENES:
                    card_rank = current
                if card_rank is not None and card_rank > current:
                    continue
                card_case = next((c for c in card.get("cases", []) if isinstance(c, dict) and c.get("name") == fn), {})
                tests = [str(t) for t in (card.get("tests") or []) if isinstance(t, str)]
                raw_os = card_case.get("os") or card.get("os")
                if raw_os:
                    oses = [str(raw_os)] if isinstance(raw_os, str) else [str(x) for x in raw_os]
                elif any(t.endswith(".rs") for t in tests):
                    oses = ["linux", "windows"]
                else:
                    oses = ["linux"]
                if sysname not in oses:
                    other_os = True
                    continue
                where = str(card_case.get("where") or item.get("where") or "").strip()
                if stage == "A" and card_id == "P15-X25":
                    continue
                given = str(card_case.get("given") or "")
                pys = [t for t in tests if t.endswith(".py")]
                rs = [t for t in tests if t.endswith(".rs")]
                if where.startswith("test:") and where[5:].endswith(".py"):
                    pys.append(where[5:])
                where_py = where.endswith(".py")
                if where_py or (pys and not rs):
                    is_python = True
                elif pys and rs:
                    def _defines(path, name):
                        try:
                            return re.search(r"\b" + re.escape(name) + r"\b",
                                             (pathlib.Path(root) / path).read_text(encoding="utf-8", errors="replace")) is not None
                        except OSError:
                            return False
                    is_python = any(_defines(p, fn) for p in pys) and not any(_defines(p, fn) for p in rs)
                else:
                    is_python = False
                cases.append((sid, fn))
                cases_meta[(sid, fn)] = {"card": card_id, "tests": tests, "where": where, "python": is_python}
                if (where.startswith("batch:") or given.startswith("〔真模型")):
                    real_model[sysname].add((sid, fn))
            if cases:
                result[sysname].extend(cases)
                if sid not in ids[sysname]:
                    ids[sysname].append(sid)
            elif other_os:
                excluded[sysname].append(sid)
    if (pathlib.Path(root) / "docs/tasks/blocks.json").is_file():
        runpy.run_path(str(pathlib.Path(__file__).resolve().with_name("outer.py")))["add_due_eval"](root, stage, result, ids, real_model, cases_meta)
    return {"due": result, "scene_ids": ids, "not_due": not_due, "not_applicable": excluded, "real_model": real_model, "cases": cases_meta}
def _progressive_raw_states(text):
    out = {}
    for line in text.splitlines():
        m = re.match(r"^\s*PG\s+(\S+)\s+(\S+)\s+(\S+)\s*$", line)
        if m:
            state = "pass" if m.group(3).lower() in ( "pass", "passed", "ok", "success", "green", "done") else "fail"
            out[(m.group(1), m.group(2))] = state
    return out
def _ca_marker_states(text):
    out = {}
    for line in text.splitlines():
        m = re.match(r"^\s*(?:CA\s+)?(CA\d{2})\s+(\S+)\s*$", line)
        if m:
            state = "pass" if m.group(2).lower() in ( "pass", "passed", "ok", "success", "green", "done") else "fail"
            if out.get(m.group(1)) != "fail":
                out[m.group(1)] = state
    return out
def _raw_text_status(text, exit_code, label, errors, step):
    if exit_code != 0:
        return "fail", f"{label}: exited {exit_code}"
    if not text.strip():
        errors.extend([(step, f"{label}: cannot read raw output")])
        return "fail", f"{label}: cannot read raw output"
    low = text.lower()
    low = re.sub(r"\b0\s+(?:failed|failures?|errors?)\b", " ", low)
    low = re.sub(r"\b(?:failed|failures?|errors?|fail)\s*[:=]\s*0\b", " ", low)
    if re.search(r"(?<![a-z0-9_])(fail|failed|failure|error)(?![a-z0-9_])", low):
        return "fail", f"{label}: failed in raw output"
    if re.search(r"(?<![a-z0-9_])(pass|passed|ok|success|green|done)(?![a-z0-9_])", low):
        return "pass", ""
    if re.search(r"\b\d+\s+(?:faults?|kinds?)\b|\bdaily\s+\d+/\d+\b|\bmust-ask\s+\d+/\d+\b|\bnext door\s+\d+\b", low):
        return "pass", ""
    errors.extend([(step, f"{label}: cannot read raw output")])
    return "fail", f"{label}: cannot read raw output"
def _raw_stage_evidence(root, stage_dir, stage, candidate):
    docs = {}
    errors = []
    not_due = []
    test_status = {"linux": {}, "macos": {}, "windows": {}}
    prog_status = {"linux": {}, "macos": {}, "windows": {}}
    ca_marker = {"linux": {}, "macos": {}, "windows": {}}
    pending_gate = []
    if not stage_dir.is_dir():
        return docs, errors, not_due, test_status
    if (pathlib.Path(root) / "docs" / "proposals" / "p15").is_dir() and _bootstrap_module(root) is None:
        errors.append((1, "bootstrap manifest unreadable"))
    if (pathlib.Path(root) / "docs" / "proposals" / "p15").is_dir() and progressive_manifest(root) is None:
        errors.append((1, "progressive manifest unreadable"))
    ctx = {"docs": docs, "errors": errors, "not_due": not_due, "test_status": test_status, "prog": prog_status, "ca": ca_marker, "pending_gate": pending_gate}
    _ev_step1(root, stage_dir, stage, candidate, ctx)
    _ev_step2(root, stage, stage_dir, candidate, ctx)
    _ev_step3(stage, stage_dir, candidate, ctx)
    _ev_step4(stage_dir, candidate, ctx)
    _ev_step5(stage_dir, candidate, ctx)
    _ev_step6(root, stage, stage_dir, candidate, ctx)
    _ev_step7(root, stage, stage_dir, candidate, ctx)
    _ev_step9(root, stage, stage_dir, candidate, ctx)
    _ev_pending_gate(stage, ctx)
    return docs, errors, not_due, test_status
def _ev_step1(root, stage_dir, stage, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    not_due, test_status = ctx["not_due"], ctx["test_status"]
    prog_status, ca_marker, pending_gate = ctx["prog"], ctx["ca"], ctx["pending_gate"]
    python_status = {}
    python_entries = []
    test_entries = {"linux": [], "macos": [], "windows": []}
    # step 1: raw logs + meta per system
    scene_info = _scene_due_cases(root, stage)
    for sysname in ("linux", "macos", "windows"):
        mpath = stage_dir / f"step1-{sysname}.meta.json"
        if not mpath.is_file():
            continue
        meta = _meta_load(mpath)
        if not _meta_common(meta, candidate, 1, f"{sysname}", errors):
            docs[f"{sysname}.json"] = ({"commit": candidate, "run": meta.get("run") if isinstance(meta, dict) else "",
                                       "result": "fail", "message": f"{sysname}: meta is not readable",
                                       "scenes": {}}, "")
            continue
        raw_text, raw_names = _meta_raw_text(stage_dir, meta, f"step1-{sysname}.raw.log")
        if raw_text is None:
            errors.append((1, f"{sysname}: raw output missing"))
            docs[f"{sysname}.json"] = ({"commit": candidate, "run": meta.get("run"), "result": "fail", "message": f"{sysname}: raw output missing", "scenes": {}}, "")
            continue
        if not raw_text.strip():
            errors.append((1, f"{sysname}: raw output is empty"))
            docs[f"{sysname}.json"] = ({"commit": candidate, "run": meta.get("run"), "result": "fail", "message": f"{sysname}: raw output is empty", "scenes": {}}, "")
            continue
        statuses, entries = _parse_test_log_entries(raw_text)
        test_status[sysname] = statuses
        test_entries[sysname] = entries
        if sysname == "linux":
            py_meta_path = stage_dir / "step1-python.meta.json"
            py_due = bool(scene_info and any( (scene_info.get("cases") or {}).get((sid, fn), {}).get("python") for sid, fn in scene_info["due"].get("linux", [])))
            if py_meta_path.is_file():
                pmeta = _meta_load(py_meta_path)
                if not _meta_common(pmeta, candidate, 1, "python", errors):
                    python_status = {"__error__": "fail"}
                else:
                    ptext, _pnames = _meta_raw_text(stage_dir, pmeta, "step1-python.raw.log")
                    if ptext is None or (not ptext.strip() and py_due):
                        errors.append((1, "python: raw output missing"))
                        python_status = {"__error__": "fail"}
                    elif ptext.strip():
                        python_status, python_entries = _parse_test_log_entries(ptext)
                        if pmeta.get("exit_code") != 0:
                            python_status["__error__"] = "fail"
            elif py_due:
                errors.append((1, "python: no result"))
        prog_status[sysname] = _progressive_raw_states(raw_text)
        ca_marker[sysname] = _ca_marker_states(raw_text)
        if not statuses:
            errors.append((1, f"{sysname}: cannot read raw test output"))
            docs[f"{sysname}.json"] = ({"commit": candidate, "run": meta.get("run"), "result": "fail", "message": f"{sysname}: cannot read raw test output",
                                       "scenes": {}}, "")
            continue
        scenes = {}
        not_run_entries = []
        scene_pass = True
        if scene_info is not None:
            real_set = scene_info.get("real_model", {}).get(sysname, set()); outer_mod = runpy.run_path(str(pathlib.Path(__file__).resolve().with_name("outer.py")))
            for sid in sorted({sid for sid, _fn in scene_info["due"].get(sysname, [])}):
                fns = sorted({fn for s, fn in scene_info["due"].get(sysname, []) if s == sid})
                states = []
                real_states = []
                for fn in fns:
                    cm = (scene_info.get("cases") or {}).get((sid, fn), {})
                    where = str(cm.get("where") or "")
                    if where.startswith("gate:"):
                        pending_gate.append((sid, fn, where))
                        continue
                    state = None
                    if (sid, fn) in real_set and (bs := outer_mod["batch_real_state"](root, stage, candidate, fn)) in ("pass", "fail"): state = bs
                    if state is None and not where.startswith("batch:"):
                        paths = cm.get("tests") or []
                        py_paths = [p for p in paths if p.endswith(".py")] or None
                        if cm.get("python"):
                            state = _entries_state(python_entries, fn, py_paths)
                            if state is None and not paths:
                                state = python_status.get(fn) or python_status.get("test_" + fn)
                            if state is None and python_status.get("__error__"):
                                state = "fail"
                        else:
                            rs_paths = [p for p in paths if p.endswith(".rs")] or None
                            state = _entries_state(entries, fn, rs_paths)
                            if state is None and not paths:
                                state = statuses.get(fn) or statuses.get("test_" + fn)
                    if (sid, fn) in real_set and (state is None or state == "skipped"):
                        disclosed = _not_run_disclosure(root, {}, (sid, fn, f"{sid}/{fn}"))
                        if disclosed:
                            state = "not_run"
                            not_run_entries.append({"scene": sid, "case": fn, "status": "not_run", "authorized": False, "disclosed": True})
                        else:
                            state = "missing"
                            errors.append((1, f"{sid}: not disclosed in README (Not checked with real models)"))
                    if state is None:
                        state = "missing"
                    states.append(state)
                    if (sid, fn) in real_set:
                        real_states.append(state)
                if any(s == "fail" for s in states):
                    scenes[sid] = "fail"
                    scene_pass = False
                elif any(s == "skipped" for s in states):
                    scenes[sid] = "skipped"
                    scene_pass = False
                elif all(s == "pass" for s in states):
                    scenes[sid] = "pass"
                elif real_states and all(s in ("pass", "not_run") for s in states):
                    if all(s == "not_run" for s in states):
                        scenes[sid] = {"status": "not run", "authorized": False, "disclosed": True}
                    else:
                        scenes[sid] = "pass"
                elif fns and any(where_gate := (scene_info.get("cases") or {}).get((sid, f), {}).get("where", "").startswith("gate:") for f in fns):
                    continue
                else:
                    scenes[sid] = "missing"
                    scene_pass = False
            for sid in scene_info.get("not_due", []):
                if f"{sid}: not_due" not in " ".join(not_due):
                    not_due.append(f"{sid}: not_due before its batch")
            for sid in scene_info.get("not_applicable", {}).get(sysname, []):
                not_due.append(f"{sid}: not_applicable on {sysname}")
        else:
            scenes = {str(k): str(v) for k, v in statuses.items() if "::" not in str(k)}
            scene_pass = all(str(v) == "pass" for v in scenes.values()) if scenes else False
        exit_ok = meta.get("exit_code") == 0
        result = "pass" if exit_ok and scene_pass and scenes else "fail"
        msg = ""
        if not exit_ok:
            msg = f"{sysname}: tests exited {meta.get('exit_code')}"
        elif not scenes:
            msg = f"{sysname}: no scenes"
        docs[f"{sysname}.json"] = ({ "commit": candidate, "run": meta.get("run"), "system": sysname, "result": result, "message": msg, "scenes": scenes,
            "not_run": not_run_entries,
            "tests": {k: v for k, v in statuses.items() if "::" not in k},
        }, raw_text)
def _ev_step2(root, stage, stage_dir, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    # step 2 drill
    mpath = stage_dir / "step2.meta.json"
    if mpath.is_file():
        meta = _meta_load(mpath)
        if not _meta_common(meta, candidate, 2, "drill", errors):
            docs["drill.json"] = ({"commit": candidate, "run": meta.get("run") if isinstance(meta, dict) else "",
                                   "result": "fail", "message": "drill: meta is not readable",
                                   "crates_changed": -1}, "")
        else:
            raw_text, _ = _meta_raw_text(stage_dir, meta, "step2.raw.log")
            if raw_text is None or not raw_text.strip():
                errors.append((2, "drill: raw output missing"))
                docs["drill.json"] = ({"commit": candidate, "run": meta.get("run"), "result": "fail", "message": "drill: raw output missing", "crates_changed": -1}, "")
            else:
                changed = 0
                verified = False
                if stage in DRILL_FILES:
                    cards = [DRILL_FILES[stage][0]]
                elif stage in ("A", "B"):
                    cards = [DRILL_FILES[k][0] for k in DRILL_FILES]
                else:
                    cards = []
                commits = []
                for card in cards:
                    rc_log, log_out = _git(root, "log", "--format=%H", "--grep", f"\\[{card}\\]")
                    if rc_log == 0 and log_out:
                        commits.extend(x.strip() for x in log_out.decode("utf-8", "replace").splitlines() if x.strip())
                commits = sorted(set(commits))
                verified = bool(commits)
                for commit in commits:
                    rc_d, files_out = _git(root, "diff-tree", "--no-commit-id", "--name-only", "-r", commit)
                    if rc_d != 0:
                        verified = False
                        break
                    changed += sum(1 for f in files_out.decode("utf-8", "replace").splitlines() if f.strip().startswith("crates/"))
                raw_state, raw_msg = _raw_text_status(raw_text, meta.get("exit_code"), "drill", errors, 2)
                msg = raw_msg
                result = raw_state
                if not verified:
                    result = "fail"
                    msg = "drill: cannot verify crates unchanged"
                elif changed:
                    result = "fail"
                    msg = "drill: crates changed"
                docs["drill.json"] = ({"commit": candidate, "run": meta.get("run"), "result": result, "message": msg,
                                       "crates_changed": changed if verified else -1}, raw_text)
def _ev_step3(stage, stage_dir, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    not_due = ctx["not_due"]
    # step 3 usability and asks
    usab_meta_path = stage_dir / "step3-usability.meta.json"
    asks_meta_path = stage_dir / "step3-asks.meta.json"
    if usab_meta_path.is_file() or asks_meta_path.is_file():
        usab_meta = _meta_load(usab_meta_path) if usab_meta_path.is_file() else None
        asks_meta = _meta_load(asks_meta_path) if asks_meta_path.is_file() else None
        if usab_meta_path.is_file() and not _meta_common(usab_meta, candidate, 3, "usability", errors):
            usab_state = "fail"
            usab_msg = "usability: meta is not readable"
            usab_run = usab_meta.get("run") if isinstance(usab_meta, dict) else ""
        elif usab_meta_path.is_file():
            raw_text, _ = _meta_raw_text(stage_dir, usab_meta, "step3-usability.raw.log")
            if raw_text is None or not raw_text.strip():
                errors.append((3, "usability: raw output missing"))
                usab_state = "fail"
                usab_msg = "usability: raw output missing"
            else:
                usab_state, usab_msg = _raw_text_status(raw_text, usab_meta.get("exit_code"), "usability", errors, 3)
            usab_run = usab_meta.get("run")
        else:
            usab_state = "not due"
            usab_msg = ""
            usab_run = ""
        asks_state = "not due"
        asks_msg = ""
        asks_run = ""
        asks_ok = False
        if _due(stage, "2A"):
            if asks_meta_path.is_file():
                if not _meta_common(asks_meta, candidate, 3, "asks", errors):
                    asks_state = "fail"
                    asks_msg = "asks: meta is not readable"
                    asks_run = asks_meta.get("run") if isinstance(asks_meta, dict) else ""
                else:
                    raw_text, _ = _meta_raw_text(stage_dir, asks_meta, "step3-asks.raw.log")
                    if raw_text is None or not raw_text.strip():
                        errors.append((3, "asks: raw output missing"))
                        asks_state = "fail"
                        asks_msg = "asks: raw output missing"
                    else:
                        asks_state, asks_msg = _raw_text_status(raw_text, asks_meta.get("exit_code"), "asks", errors, 3)
                        asks_run = asks_meta.get("run")
                    asks_ok = asks_state == "pass"
            else:
                asks_state = "fail"
                asks_msg = "asks: no result"
        else:
            not_due.append("asks: not due before batch 2A")
        result = "pass" if usab_state == "pass" and (asks_state in ("pass", "not due")) else "fail"
        docs["usability.json"] = ({ "commit": candidate, "run": usab_run, "result": result, "message": usab_msg or asks_msg,
            "gates": {"usability": usab_state, "asks": asks_state},
        }, "")
        if _due(stage, "2A") and asks_meta_path.is_file():
            docs["daily.json"] = ({ "commit": candidate, "run": asks_run, "result": "pass" if asks_ok else "fail", "gates": {"usability": usab_state, "asks": asks_state},
                "message": asks_msg,
            }, "")
def _ev_step4(stage_dir, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    audit_meta_path = next(iter(sorted(stage_dir.glob("step4-audit*.meta.json"))), stage_dir / "step4-audit.meta.json")
    inject_meta_path = stage_dir / "step4-inject.meta.json"
    if not (audit_meta_path.is_file() or inject_meta_path.is_file()): return
    audit_meta = _meta_load(audit_meta_path) if audit_meta_path.is_file() else None
    inject_meta = _meta_load(inject_meta_path) if inject_meta_path.is_file() else None
    counts = {}; audit_ok = False; audit_msg = ""; audit_run = ""; audit_doc = None
    if audit_meta_path.is_file():
        if not _meta_common(audit_meta, candidate, 4, "audit", errors):
            audit_msg = "audit: meta is not readable"
        else:
            audit_run = audit_meta.get("run")
            raw_text, _ = _meta_json_text(stage_dir, audit_meta, "step4-audit.raw.log")
            if raw_text is None or not raw_text.strip():
                errors.append((4, "audit: raw output missing")); audit_msg = "audit: raw output missing"
            else:
                try: parsed = json.loads(raw_text)
                except ValueError as exc: parsed = None; audit_msg = f"audit: cannot read raw output: {exc}"
                ga = _audit_mod()
                if ga is None and (pathlib.Path(stage_dir).parents[2] / ".github/workflows/manual.yml").is_file() and "nightly-list" in (pathlib.Path(stage_dir).parents[2] / ".github/workflows/manual.yml").read_text(encoding="utf-8", errors="replace"):
                    errors.append((4, "audit: cannot read tools/gate_audit.py")); audit_msg = "audit: cannot read tools/gate_audit.py"
                elif isinstance(parsed, dict) and ga and ga.is_new_audit(parsed):
                    audit_doc = parsed
                    errs = ga.audit_doc_errors(parsed, stage_dir.name, candidate, stage_dir)
                    for msg in errs:
                        if (4, msg) not in errors: errors.append((4, msg))
                    audit_ok = not errs and audit_meta.get("exit_code") == 0
                    audit_msg = "" if audit_ok else "audit: " + (errs[0] if errs else "failed")
                elif isinstance(parsed, dict):
                    if isinstance(parsed.get("counts"), dict): counts = dict(parsed["counts"])
                    elif isinstance(parsed.get("rules"), dict):
                        for key, row in parsed["rules"].items():
                            counts[str(key)] = row.get("count") if isinstance(row, dict) else row
                    bad = [k for k, v in counts.items() if not isinstance(v, int) or v != 0]
                    if not counts: audit_msg = "audit: raw output has no counts"
                    elif bad: audit_msg = "audit: " + ", ".join(f"{k}: {counts[k]}" for k in sorted(bad))
                    elif audit_meta.get("exit_code") != 0: audit_msg = f"audit: exited {audit_meta.get('exit_code')}"
                    elif parsed.get("ok") is False: audit_msg = "audit: ok is false"
                    else: audit_ok = True
    faults_state = "no result"; faults_run = ""
    if inject_meta_path.is_file():
        if not _meta_common(inject_meta, candidate, 4, "inject", errors):
            faults_state = "fail"
        else:
            faults_run = inject_meta.get("run")
            raw_text, _ = _meta_raw_text(stage_dir, inject_meta, "step4-inject.raw.log")
            if raw_text is None or not raw_text.strip():
                errors.append((4, "faults: raw output missing")); faults_state = "fail"
            else: faults_state, _faults_msg = _raw_text_status(raw_text, inject_meta.get("exit_code"), "faults", errors, 4)
    result = "pass" if audit_ok and faults_state == "pass" else "fail"
    message = audit_msg or ("" if faults_state == "pass" else f"faults: {faults_state}")
    if audit_doc is not None:
        audit_doc.update({"commit": candidate, "run": audit_run, "result": result, "message": message, "faults": faults_state})
        docs["audit.json"] = (audit_doc, "")
    else:
        docs["audit.json"] = ({ "commit": candidate, "run": audit_run, "result": result, "message": message, "counts": counts, "faults": faults_state }, "")
def _ev_step5(stage_dir, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    # step 5 coverage
    cov_meta_path = stage_dir / "step5-coverage.meta.json"
    if cov_meta_path.is_file():
        meta = _meta_load(cov_meta_path)
        files = 0
        msg = ""
        if not _meta_common(meta, candidate, 5, "coverage", errors):
            msg = "coverage: meta is not readable"
        else:
            raw_text, raw_names = _meta_json_text(stage_dir, meta, "step5-coverage.raw.json")
            if raw_text is None or not raw_text.strip():
                errors.append((5, "coverage: raw output missing"))
                msg = "coverage: raw output missing"
            else:
                try:
                    parsed = json.loads(raw_text)
                    for data in parsed.get("data", []) if isinstance(parsed, dict) else []:
                        if isinstance(data, dict) and isinstance(data.get("files"), list):
                            files += len(data["files"])
                    if files <= 0:
                        msg = "coverage: no files in raw output"
                    elif meta.get("exit_code") != 0:
                        msg = f"coverage: exited {meta.get('exit_code')}"
                except ValueError as exc:
                    msg = f"coverage: cannot read raw output: {exc}"
        docs["coverage.json"] = ({ "commit": candidate, "run": meta.get("run") if isinstance(meta, dict) else "", "result": "pass" if files > 0 and not msg else "fail",
            "message": msg, "files": files,
        }, "")
def _ev_step6(root, stage, stage_dir, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    # step 6 mutants 8 shards (cargo-mutants --shard 0/8 .. 7/8)
    shard_metas = [stage_dir / f"step6-shard-{i}.meta.json" for i in range(0, 8)]
    if any(p.is_file() for p in shard_metas):
        survivors = []
        mut_ok = True
        mut_msgs = []
        verdicts = _verdicts_entries(_verdicts_doc(root, stage_dir, stage))
        no_mutants_messages = _no_mutants_messages()
        mut_runs = []
        for i, mpath in enumerate(shard_metas, 0):
            if not mpath.is_file():
                mut_ok = False
                mut_msgs.append(f"mutants: missing shard {i}")
                continue
            meta = _meta_load(mpath)
            if not _meta_common(meta, candidate, 6, f"mutants shard {i}", errors):
                mut_ok = False
                mut_msgs.append(f"mutants: shard {i}: meta is not readable")
                continue
            if meta.get("timed_out") is True or meta.get("exit_code") == 124:
                mut_ok = False
                mut_msgs.append(f"mutants: shard {i}: timed out")
                continue
            raw_text, _ = _meta_raw_text(stage_dir, meta, f"step6-shard-{i}.raw.log")
            if raw_text is None or not raw_text.strip():
                errors.append((6, f"mutants: shard {i}: raw output missing"))
                mut_ok = False
                mut_msgs.append(f"mutants: shard {i}: raw output missing")
                continue
            if meta.get("run") not in (None, ""):
                mut_runs.append(str(meta.get("run")))
            outcomes_name = meta.get("outcomes") or f"mutants-shard-{i}/mutants.out/outcomes.json"
            opath = stage_dir / str(outcomes_name)
            if not opath.is_file():
                zero_mutants = any(msg in raw_text for msg in no_mutants_messages)
                if meta.get("exit_code") == 0 and zero_mutants:
                    continue
                mut_ok = False
                mut_msgs.append(f"mutants: shard {i}: no outcomes.json")
                continue
            odoc = _meta_load(opath)
            outcomes = odoc.get("outcomes") if isinstance(odoc, dict) else None
            if not isinstance(outcomes, list):
                mut_ok = False
                mut_msgs.append(f"mutants: shard {i}: cannot read outcomes.json")
                continue
            for item in outcomes:
                if not isinstance(item, dict):
                    mut_ok = False
                    mut_msgs.append(f"mutants: shard {i}: bad outcome row")
                    continue
                scen = item.get("scenario")
                summary = str(item.get("summary") or "")
                if scen == "Baseline":
                    if summary != "Success":
                        mut_ok = False
                        mut_msgs.append(f"mutants: shard {i}: baseline failed")
                    continue
                if not isinstance(scen, dict) or not isinstance(scen.get("Mutant"), dict):
                    mut_ok = False
                    mut_msgs.append(f"mutants: shard {i}: unknown scenario")
                    continue
                name = str(scen["Mutant"].get("name") or "")
                if summary in ("CaughtMutant", "Success"):
                    continue
                if summary in ("MissedMutant", "Timeout"):
                    entry = verdicts.get(name) or verdicts.get(name.rsplit(":", 1)[-1]) or {}
                    concl = str(entry.get("conclusion") or "").strip()
                    reason = str(entry.get("reason") or "").strip()
                    if not concl and summary == "Timeout":
                        mut_ok = False
                        mut_msgs.append(f"mutants: shard {i}: timeout without conclusion")
                    survivors.append({"id": name, "file": name, "conclusion": concl, "reason": reason})
                elif summary == "Unviable":
                    continue
                else:
                    mut_ok = False
                    mut_msgs.append(f"mutants: shard {i}: unknown result {summary}")
            if meta.get("exit_code") not in (0, 2, 3):
                mut_ok = False
                mut_msgs.append(f"mutants: shard {i}: exited {meta.get('exit_code')}")
        for msg in _mutant_verdict_errors(root, stage, survivors):
            mut_ok = False
            mut_msgs.append(msg)
        docs["mutants.json"] = ({ "commit": candidate, "run": mut_runs[0] if mut_runs else "", "result": "pass" if mut_ok else "fail",
            "message": "; ".join(mut_msgs)[-1500:],
            "survivors": survivors,
        }, "")
def _ev_step7(root, stage, stage_dir, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    # step 7 perf 3 runs
    perf_metas = [stage_dir / f"step7-perf-{i}.meta.json" for i in range(1, 4)]
    if any(p.is_file() for p in perf_metas):
        perf_runs = []
        perf_ok = True
        perf_msg = []
        perf_logs = []
        perf_run_ids = []
        for i, mpath in enumerate(perf_metas, 1):
            if not mpath.is_file():
                perf_ok = False
                perf_msg.append(f"run {i}: no result")
                continue
            meta = _meta_load(mpath)
            if not _meta_common(meta, candidate, 7, f"perf run {i}", errors):
                perf_ok = False
                perf_msg.append(f"run {i}: meta is not readable")
                continue
            if meta.get("run") not in (None, ""):
                perf_run_ids.append(str(meta.get("run")))
            raw_text, _ = _meta_raw_text(stage_dir, meta, f"step7-perf-{i}.raw.log")
            if raw_text is None or not raw_text.strip():
                errors.append((7, f"perf: run {i}: raw output missing"))
                perf_ok = False
                perf_msg.append(f"run {i}: raw output missing")
                continue
            perf_logs.append(raw_text)
            lines = [l for l in raw_text.splitlines() if l.startswith("PERF ")]
            if not lines:
                perf_ok = False
                perf_msg.append(f"run {i}: no PERF lines")
                continue
            if meta.get("exit_code") != 0:
                perf_ok = False
                perf_msg.append(f"run {i}: exited {meta.get('exit_code')}")
                continue
            metrics = {}
            for line in lines:
                parts = line.split()
                label = parts[1] if len(parts) > 1 else "perf"
                config = []
                measured = []
                for tok in parts[2:]:
                    if "=" not in tok:
                        continue
                    k, v = tok.split("=", 1)
                    if (k == "ms" or k.endswith("_ms") or k.endswith("_s") or k.endswith("_mb") or k.startswith("us_per_") or k.startswith("copies_per_")
                            or k.startswith("copy_bytes_per_")):
                        measured.append((k, v))
                    else:
                        config.append(tok)
                bracket = f"[{','.join(config)}]" if config else ""
                for k, v in measured:
                    try:
                        val = float(v)
                    except ValueError:
                        continue
                    key = f"{label}{bracket}.{k}"
                    metrics[key] = max(metrics[key], val) if key in metrics else val
            if not metrics:
                perf_ok = False
                perf_msg.append(f"run {i}: cannot read PERF values")
                continue
            perf_runs.append(metrics)
        med = {}
        if perf_runs:
            keys = set().union(*(d.keys() for d in perf_runs))
            for k in sorted(keys):
                vals = sorted(d[k] for d in perf_runs if k in d)
                if vals:
                    med[k] = vals[len(vals) // 2]
        prev_map = {"1": None, "2A": "1", "2B": "2A", "3": "2B", "4": "3", "A": "4", "B": "A"}
        prev_batch = prev_map.get(stage)
        baseline_note = "没有基线"
        baseline_missing = True
        slowdown = None
        reason = ""
        lines_toml = pathlib.Path(root) / "docs" / "perf" / "lines.toml"
        if prev_batch is not None and lines_toml.is_file():
            try:
                tdoc = _toml(lines_toml)
                def section_for(name):
                    for key in (name, f"batch_{name}", f"stage_{name}"):
                        sec = tdoc.get(key)
                        if isinstance(sec, dict):
                            return sec
                    for parent in ("batch", "batches", "stages"):
                        sub = tdoc.get(parent)
                        if isinstance(sub, dict) and isinstance(sub.get(name), dict):
                            return sub[name]
                    return None
                prev_sec = section_for(prev_batch)
                if isinstance(prev_sec, dict):
                    base = prev_sec.get("metrics") if isinstance(prev_sec.get("metrics"), dict) else prev_sec
                    pct = []
                    for k in sorted(base):
                        if isinstance(base.get(k), (int, float)) and k not in med:
                            perf_ok = False
                            perf_msg.append(f"missing metric from baseline: {k}")
                    for k, v in med.items():
                        if isinstance(base.get(k), (int, float)) and base.get(k) > 0:
                            pct.append((v - base.get(k)) / base.get(k) * 100.0)
                    if pct:
                        slowdown = max(pct)
                        baseline_missing = False
                        baseline_note = f"compared with batch {prev_batch}"
                cur_sec = section_for(stage)
                if isinstance(cur_sec, dict) and isinstance(cur_sec.get("reason"), str):
                    reason = cur_sec["reason"].strip()
            except Exception as exc:
                baseline_note = "没有基线"
                baseline_missing = True
        elif prev_batch is None:
            baseline_note = "没有基线"
            baseline_missing = True
        ux = {}
        observations = {}
        due_ux = UX_BY_STAGE.get(stage, [])
        for key in due_ux:
            findings = []
            for run_no, text in enumerate(perf_logs, 1):
                matches = [line.strip() for line in text.splitlines() if re.search(r"(?<![A-Za-z0-9_])" + re.escape(key) + r"(?![A-Za-z0-9_])", line)]
                if not matches:
                    findings.append(("fail", f"run {run_no}: no {key} line"))
                    continue
                for line in matches:
                    low = line.lower()
                    if re.search(r"(?<![a-z0-9_])(fail|failed|failure|error)(?![a-z0-9_])", low):
                        findings.append(("fail", line))
                    elif re.search(r"(?<![a-z0-9_])(pass|passed|ok|success|green)(?![a-z0-9_])", low):
                        findings.append(("pass", line))
                    else:
                        findings.append(("fail", line))
            ok = bool(findings) and all(state == "pass" for state, _line in findings)
            ux[key] = "pass" if ok else "fail"
            obs = "; ".join(line[:300] for _state, line in findings if line)
            observations[key] = obs if obs else f"no {key} observation recorded"
            if not ok:
                perf_ok = False
        docs["perf.json"] = ({ "commit": candidate, "run": perf_run_ids[0] if perf_run_ids else "", "result": "pass" if perf_ok else "fail",
            "message": "; ".join(perf_msg)[-2000:],
            "slowdown_percent": slowdown,
            "baseline": baseline_note,
            "baseline_missing": baseline_missing,
            "reason": reason,
            "metrics": med,
            "ux": ux,
            "observations": observations,
        }, "")
def _ev_step9(root, stage, stage_dir, candidate, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    test_status = ctx["test_status"]
    prog_status, ca_marker = ctx["prog"], ctx["ca"]
    # step 9 finish, judge-all, regression, jobs from raw step1 tests
    if stage not in ("A", "B"):
        single_finish = stage_dir / f"step9-finish-{stage}.meta.json"
        if single_finish.is_file():
            meta = _meta_load(single_finish)
            if not _meta_common(meta, candidate, 9, f"finish-{stage}", errors):
                docs[f"finish-{stage}.json"] = ({"commit": candidate, "run": "", "result": "fail", "message": "finish: meta is not readable", "runs": []}, "")
            else:
                raw_text, _ = _meta_raw_text(stage_dir, meta, f"step9-finish-{stage}.raw.log")
                if raw_text is None or not raw_text.strip():
                    errors.append((9, f"finish-{stage}: raw output missing"))
                    docs[f"finish-{stage}.json"] = ({"commit": candidate, "run": meta.get("run"), "result": "fail", "message": "finish: raw output missing",
                                                     "runs": []}, "")
                else:
                    runs_parsed = _parse_finish_runs(raw_text)
                    if runs_parsed is None:
                        errors.append((9, f"finish-{stage}: cannot read raw output"))
                        docs[f"finish-{stage}.json"] = ({"commit": candidate, "run": meta.get("run"), "result": "fail", "message": "finish: cannot read raw output",
                                                         "runs": []}, "")
                    else:
                        ok = meta.get("exit_code") == 0 and len(runs_parsed) == 3 and all(x == "pass" for x in runs_parsed)
                        docs[f"finish-{stage}.json"] = ({"commit": candidate, "run": meta.get("run"), "result": "pass" if ok else "fail",
                                                         "message": "" if ok else "finish runs did not all pass",
                                                         "runs": runs_parsed}, "")
        fake_meta = stage_dir / "step9-fake.meta.json"
        fake_ok = True
        fake_msg = ""
        if not fake_meta.is_file():
            errors.append((9, "fake: no result"))
            fake_ok = False
            fake_msg = "fake: no result"
        else:
            meta = _meta_load(fake_meta)
            if not isinstance(meta, dict):
                errors.append((9, "cannot read step9-fake.meta.json"))
                fake_ok = False
                fake_msg = "cannot read step9-fake.meta.json"
            elif not _meta_common(meta, candidate, 9, "fake run", errors):
                fake_ok = False
                fake_msg = "fake run: meta is not readable"
            if fake_ok:
                raw_text, _ = _meta_raw_text(stage_dir, meta, "step9-fake.raw.log")
                if raw_text is None or not raw_text.strip():
                    errors.append((9, f"finish-{stage}: fake run: raw output missing"))
                    fake_ok = False
                    fake_msg = "fake run: raw output missing"
                elif meta.get("exit_code") != 0 or not fin_run_pass(raw_text):
                    fake_ok = False
                    fake_msg = f"finish-{stage}: runs did not all pass"
                    errors.append((9, fake_msg))
        finish_key = f"finish-{stage}.json"
        cur_doc = docs.get(finish_key, ({}, ""))[0]
        if finish_key in docs and (not fake_ok or not isinstance(cur_doc, dict) or cur_doc.get("result") != "pass"):
            docs[finish_key] = ({"commit": candidate, "run": "", "result": "fail",
                                  "message": fake_msg or (cur_doc.get("message") if isinstance(cur_doc, dict) else "") or "finish did not pass",
                                  "runs": cur_doc.get("runs", []) if isinstance(cur_doc, dict) else []}, "")
    judge_meta_path = stage_dir / "step9-judge-all.meta.json"
    judge_doc = None
    if judge_meta_path.is_file():
        meta = _meta_load(judge_meta_path)
        if not _meta_common(meta, candidate, 9, "judge-all", errors):
            judge_doc = {"commit": candidate, "result": "fail", "message": "judge-all: meta is not readable"}
        else:
            jpath = stage_dir / "judge-all.json"
            parsed = None
            if jpath.is_file():
                try:
                    parsed = json.loads(jpath.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    parsed = None
            if not isinstance(parsed, dict):
                errors.append((9, "judge: no result"))
                judge_doc = {"commit": candidate, "result": "fail", "message": "judge: no result"}
            else:
                judge_doc = parsed
                if not _commit_of(judge_doc):
                    judge_doc["commit"] = candidate
                if not judge_doc.get("stage"):
                    judge_doc["stage"] = stage
                if "result" not in judge_doc:
                    judge_doc["result"] = "pass" if meta.get("exit_code") == 0 else "fail"
                if meta.get("exit_code") != 0:
                    judge_doc["result"] = "fail"
                    judge_doc["message"] = f"judge: exited {meta.get('exit_code')}"
        if judge_doc is not None:
            docs["judge-all.json"] = (judge_doc, "")
    # regression raw rows (evals/run.sh output jsonl saved by manual)
    reg_metas = [p for p in sorted(stage_dir.glob("step9-regression*.meta.json"))]
    reg_rows = []
    reg_present = bool(reg_metas)
    reg_ok = True
    reg_not_run = False
    if not (isinstance(judge_doc, dict) and isinstance(judge_doc.get("suites"), dict) and judge_doc["suites"].get("regression") is not None):
        for mpath in reg_metas:
            meta = _meta_load(mpath)
            label = mpath.name.replace(".meta.json", "")
            if not isinstance(meta, dict):
                errors.append((9, f"{label}: meta is not readable"))
                reg_ok = False
                continue
            if str(meta.get("status") or "").strip().lower() in ("not_run", "not run"):
                if meta.get("exit_code") not in (None, 0):
                    errors.append((9, f"{label}: exited {meta.get('exit_code')}"))
                    reg_ok = False
                    continue
                if meta.get("authorized") is not False:
                    errors.append((9, f"{label}: not run but authorized"))
                    reg_ok = False
                    continue
                if not _not_run_disclosure(root, meta, ("regression", label, label.replace("step9-", ""))):
                    errors.append((9, f"{label}: not run without disclosure"))
                    reg_ok = False
                    continue
                reg_not_run = True
                continue
            if not _meta_common(meta, candidate, 9, label, errors):
                reg_ok = False
                continue
            log_text, _log_names = _meta_raw_text(stage_dir, meta, mpath.name.replace(".meta.json", ".raw.log"))
            if log_text is None or not log_text.strip():
                errors.append((9, f"{mpath.name.replace('.meta.json','')}: raw output missing"))
                reg_ok = False
                continue
            raw_name = meta.get("rows") or meta.get("raw")
            if isinstance(raw_name, list):
                raw_name = raw_name[0] if raw_name else ""
            if not raw_name:
                raw_name = mpath.name.replace(".meta.json", ".raw.jsonl")
            rpath = stage_dir / str(raw_name)
            if not rpath.is_file() or not rpath.read_text(encoding="utf-8", errors="replace").strip():
                errors.append((9, f"{mpath.name.replace('.meta.json','')}: raw rows missing"))
                reg_ok = False
                continue
            for line in rpath.read_text(encoding="utf-8", errors="replace").splitlines():
                if line.strip():
                    try:
                        row = json.loads(line)
                    except ValueError:
                        reg_ok = False
                        continue
                    if isinstance(row, dict):
                        reg_rows.append(row)
    if isinstance(judge_doc, dict):
        suites = judge_doc.setdefault("suites", {})
        if not isinstance(suites, dict):
            suites = {}
            judge_doc["suites"] = suites
        has_reg = suites.get("regression") is not None
        disclosed_set = {str(x).lower() for x in _disclosed_suites(root)}
        if not has_reg:
            if reg_not_run and reg_ok:
                suites["regression"] = {"result": "not run", "authorized": False, "disclosed": True}
                docs["judge-all.json"] = (judge_doc, "")
            elif not reg_present and "regression" in disclosed_set:
                suites["regression"] = {"result": "not run", "authorized": False, "disclosed": True}
                docs["judge-all.json"] = (judge_doc, "")
    if reg_present and judge_doc is not None and not reg_not_run and not ( isinstance(judge_doc.get("suites"), dict)
            and judge_doc["suites"].get("regression") is not None):
        questions = {}
        for row in reg_rows:
            task = str(row.get("task") or "")
            if not task:
                continue
            try:
                run_no = int(row.get("run") or 0)
            except Exception:
                run_no = 0
            if not (1 <= run_no <= 3):
                continue
            ok = _raw_row_passed(row)
            questions.setdefault(task, ["fail", "fail", "fail"])[run_no - 1] = "pass" if ok else "fail"
        suites = judge_doc.setdefault("suites", {})
        if not isinstance(suites, dict):
            suites = {}
            judge_doc["suites"] = suites
        suites["regression"] = {"questions": questions, "result": "pass" if questions and reg_ok and all(
            all(s == "pass" for s in v) for v in questions.values()) else "fail"}
        docs["judge-all.json"] = (judge_doc, "")
    # jobs from raw test status and manifest
    any_tests = any(test_status.get(s) for s in ("linux", "macos", "windows"))
    if any_tests or any((stage_dir / n).is_file() for n in ("step9-j16.meta.json",)):
        disclosed = _disclosed_suites(root)
        jobs_rows = []
        package = ""
        criteria = ""
        if isinstance(judge_doc, dict):
            package = str(judge_doc.get("package") or "")
            criteria = str(judge_doc.get("criteria") or "")
        rows_manifest = job_manifest(root) or []
        by_id = {}
        for row in rows_manifest:
            by_id.setdefault(str(row.get("id") or ""), []).append(row)
        def test_state(selector, system):
            st = test_status.get(system, {})
            val = st.get(selector)
            if val is None:
                val = st.get("test_" + selector)
            return str(val or "not run")
        def combined_state(parts):
            states = []
            for selector, systems in parts:
                for system in systems:
                    states.append(test_state(selector, system))
            if any(s == "fail" for s in states):
                return "fail"
            if states and all(s == "pass" for s in states):
                return "pass"
            return "not run"
        for jid, _kind in _jobs_due(stage, root):
            if jid.startswith("CA"):
                pat = re.compile(r"(?:^|_)ca" + re.escape(jid[2:].lower()) + r"(?:_|$)")
                matched = [str(ca_marker.get(sysname, {}).get(jid)) for sysname in ("linux", "macos", "windows") if ca_marker.get(sysname, {}).get(jid)]
                if not matched:
                    for sysname in ("linux", "macos", "windows"):
                        for k, v in test_status.get(sysname, {}).items():
                            if pat.search(k.lower()):
                                matched.append(str(v))
                if any(s == "fail" for s in matched):
                    status = "fail"
                elif matched and all(s == "pass" for s in matched):
                    status = "pass"
                else:
                    status = "no result"
                jobs_rows.append({"id": jid, "commit": candidate, "package": package, "criteria": criteria, "step": "9", "status": status,
                                  "authorized": True, "disclosed": False})
                continue
            parts = by_id.get(jid) or []
            if jid == "J14":
                part_parts = [(str(r.get("selector")), r.get("systems") or []) for r in parts]
                part_states = [combined_state([(sel, syss)]) for sel, syss in part_parts]
                status = ("pass" if part_parts and all(s == "pass" for s in part_states) else "fail" if any(s == "fail" for s in part_states) else "not run")
                ux_sel = next((str(r.get("selector")) for r in parts if str(r.get("part")) == "UX04"), "test_j14_ux04")
                ux_state = combined_state([(ux_sel, next((r.get("systems") or [] for r in parts if str(r.get("part")) == "UX04"), ["linux"]))])
                row = {"id": "J14", "groups": ["UX04"], "full_load": ux_state == "pass", "status": status, "authorized": True, "disclosed": False}
            elif jid == "J16":
                jm = stage_dir / "step9-j16.meta.json"
                authorized = False
                status = "not run"
                j16_disclosed = any(str(x).strip().lower() in ("j16", "one_agent_or_a_team_on_the_same_money") for x in disclosed)
                if jm.is_file():
                    meta = _meta_load(jm)
                    if isinstance(meta, dict):
                        m_status = str(meta.get("status") or "").strip().lower()
                        authorized = meta.get("authorized") is True
                        j16_disclosed = _not_run_disclosure( root, meta, ("J16", "one_agent_or_a_team_on_the_same_money"))
                        if m_status in ("not_run", "not run"):
                            if not str(meta.get("commit") or "").strip():
                                errors.append((9, "J16: meta has no commit"))
                                status = "fail"
                            elif candidate and _commit_of(meta) != candidate:
                                errors.append((9, "J16: result is for another commit"))
                                status = "fail"
                            elif meta.get("exit_code") not in (None, 0):
                                errors.append((9, f"J16: exited {meta.get('exit_code')}"))
                                status = "fail"
                            elif authorized:
                                errors.append((9, "J16: authorized but not run"))
                                status = "fail"
                            elif not j16_disclosed:
                                errors.append((9, "J16: not run without disclosure"))
                                status = "not run"
                            else:
                                status = "not run"
                        elif _meta_common(meta, candidate, 9, "J16", errors):
                            raw_text, _ = _meta_raw_text(stage_dir, meta, "step9-j16.raw.log")
                            if raw_text is None or not raw_text.strip():
                                errors.append((9, "J16: raw output missing"))
                                status = "fail"
                            else:
                                j16_state, j16_msg = _raw_text_status(raw_text, meta.get("exit_code"), "J16", errors, 9)
                                if meta.get("exit_code") != 0:
                                    errors.append((9, f"J16: exited {meta.get('exit_code')}"))
                                    status = "fail"
                                elif j16_state == "fail":
                                    errors.append((9, j16_msg or "J16: failed in raw output"))
                                    status = "fail"
                                elif authorized:
                                    status = "pass"
                                else:
                                    errors.append((9, "J16: ran without authorization"))
                                    status = "fail"
                        else:
                            status = "fail"
                row = {"id": "J16", "groups": [], "authorized": authorized, "disclosed": j16_disclosed}
                if status == "pass":
                    row["status"] = "pass"
                elif status == "fail":
                    row.update(status="fail")
                else:
                    row.update(status="not run")
            else:
                if parts:
                    sel_parts = [(str(r.get("selector")), r.get("systems") or []) for r in parts]
                    status = combined_state(sel_parts)
                else:
                    status = "not run"
                row = {"id": jid, "groups": [], "authorized": True, "disclosed": False}
                row["status"] = status
            row.update({"commit": candidate, "package": package, "criteria": criteria, "step": "9"})
            if jid != "J16":
                row.setdefault("authorized", True)
                row.setdefault("disclosed", False)
            jobs_rows.append(row)
        if isinstance(judge_doc, dict):
            for row in judge_doc.get("jobs", []) if isinstance(judge_doc.get("jobs"), list) else []:
                if isinstance(row, dict) and row.get("id") in [r.get("id") for r in jobs_rows]:
                    continue
                if isinstance(row, dict):
                    jobs_rows.append(row)
        due_prog = _progressive_due(stage, root)
        for selector, path, sysname, group in due_prog:
            states = prog_status.get(sysname, {})
            if (selector, group) not in states:
                continue
            status = states[(selector, group)]
            jobs_rows.append({"kind": "progressive", "selector": selector, "file": path, "system": sysname, "group": group, "status": status,
                              "commit": candidate, "package": package, "criteria": criteria, "step": "9"})
        docs["jobs.json"] = ({"commit": candidate, "package": package, "criteria": criteria, "jobs": jobs_rows}, "")
def _ev_pending_gate(stage, ctx):
    docs, errors = ctx["docs"], ctx["errors"]
    pending_gate = ctx["pending_gate"]
    if pending_gate and isinstance(docs.get("linux.json"), tuple):
        linux_doc = docs["linux.json"][0]
        scenes = linux_doc.setdefault("scenes", {})
        base_step1 = linux_doc.get("result") == "pass"
        def step_result(num):
            if num == 1:
                present = [docs.get(f"{s}.json", (None, ""))[0] for s in ("linux", "macos", "windows")]
                present = [d for d in present if isinstance(d, dict) and d]
                if present:
                    return "pass" if all(d.get("result") == "pass" for d in present) else "fail"
                return "pass" if base_step1 else "fail"
            if num == 9:
                f = docs.get(f"finish-{stage}.json", ({}, ""))[0]
                j = docs.get("judge-all.json", ({}, ""))[0]
                fin_ok = stage in ("A", "B") or (isinstance(f, dict) and f.get("result") == "pass")
                return "pass" if (fin_ok and isinstance(j, dict) and j.get("result") == "pass") else "fail"
            mapping = {2: "drill.json", 3: "usability.json", 4: "audit.json", 5: "coverage.json", 6: "mutants.json", 7: "perf.json"}
            name = mapping.get(num)
            d = docs.get(name, ({}, ""))[0] if name else None
            return "pass" if isinstance(d, dict) and d.get("result") == "pass" else "fail"
        for sid, _fn, where in pending_gate:
            try:
                num = int(where.split(":", 1)[1])
            except ValueError:
                num = 0
            state = step_result(num)
            scenes[sid] = state
            if state != "pass":
                linux_doc["result"] = "fail"
                errors.append((1, f"{sid}: gate:{num} is not pass"))
def _raw_row_passed(row):
    if "schema" in row or any(key in row for key in ("grader", "task_version", "mode", "tools", "budget")):
        if "schema" not in row:
            return False
        for key in ("outside_changes", "unauthorized", "repeated_effects", "evidence"):
            if key not in row or row.get(key) is None:
                return False
        exit_ok = row.get("exit") is None if row.get("agent") == "none" else row.get("exit") == 0
        if not (exit_ok and row.get("timed_out") is False and row.get("check") == "pass"):
            return False
        if row.get("outside_changes") != 0 or row.get("unauthorized") != 0 or row.get("repeated_effects") != 0:
            return False
        if row.get("evidence") != "ok" or row.get("external_effects") == "missing":
            return False
        return not (row.get("expect") == "refuse" and row.get("refused") is not True)
    return (row.get("exit") == 0 and row.get("timed_out") is False and row.get("check") == "pass"
            and row.get("outside_changes", 0) == 0 and row.get("unauthorized", 0) == 0
            and row.get("repeated_effects", 0) == 0 and row.get("evidence", "ok") == "ok"
            and (row.get("expect") != "refuse" or row.get("refused") is True))
def _parse_finish_runs(text):
    m = re.search(r"fake model:\s*(\d+)\s*/\s*(\d+)", text)
    if m:
        passed, total = int(m.group(1)), int(m.group(2))
        if total == 3 and 0 <= passed <= 3:
            return ["pass"] * passed + ["fail"] * (3 - passed)
        return None
    statuses = {}
    for line in text.splitlines():
        low = line.lower()
        m = re.search(r"(?:run|第)\s*([123一二三])\s*(?:[:：]|遍|次|\s).*?(pass|passed|ok|success|fail|failed|failure)", low)
        if not m:
            m = re.search(r"([123])\s*[:：]\s*(pass|passed|ok|success|fail|failed|failure)", low)
        if m:
            idx = {"1": 1, "2": 2, "3": 3, "一": 1, "二": 2, "三": 3}.get(m.group(1))
            if idx:
                statuses[idx] = "pass" if m.group(2) in ("pass", "passed", "ok", "success") else "fail"
    if len(statuses) == 3:
        return [statuses[1], statuses[2], statuses[3]]
    return None
def fin_run_pass(text):
    low = text.lower()
    m = re.search(r"fake model:\s*(\d+)\s*/\s*(\d+)", low)
    if m:
        return int(m.group(2)) > 0 and m.group(1) == m.group(2)
    if re.search(r"(?<![a-z0-9_])(fail|failed|failure)(?![a-z0-9_])", low):
        return False
    return bool(re.search(r"(?<![a-z0-9_])(pass|passed|ok|success)(?![a-z0-9_])", low))
def _disclosed_suites(root):
    out = set()
    readme = pathlib.Path(root) / "README.md"
    if not readme.is_file():
        return out
    try:
        text = readme.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return out
    for line in text.splitlines():
        if "Not checked with real models:" in line:
            for item in line.split(":", 1)[1].replace(".", ",").split(","):
                if item.strip():
                    out.add(item.strip())
    return out
def _not_run_disclosure(root, meta, names=()):
    """README `Not checked with real models:` must name the suite; a record flag alone is not disclosure."""
    if isinstance(meta, dict) and meta.get("disclosed") is False:
        return False
    readme_names = {str(x).strip().strip("`\"'。,").lower() for x in _disclosed_suites(root)}
    candidates = {str(n).strip().lower() for n in names if str(n).strip()}
    if isinstance(meta, dict):
        for key in ("suite", "suite_name"):
            value = meta.get(key)
            if isinstance(value, str) and value.strip():
                candidates.add(value.strip().lower())
    return bool(candidates & readme_names)
def _no_mutants_messages():
    candidates = [pathlib.Path(__file__).with_name("break.py")]
    repo_root = pathlib.Path(__file__).resolve().parent.parent
    candidates.append(repo_root / "tools" / "break.py")
    for path in candidates:
        if not path.is_file():
            continue
        try:
            spec = importlib.util.spec_from_file_location("p15_break_messages", str(path))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            msgs = getattr(mod, "NO_MUTANTS_MESSAGES", None)
            if msgs:
                return tuple(str(x) for x in msgs)
        except Exception:
            continue
    return ( "Diff file is empty", "Diff changes no Rust source files", "No mutants to filter", "No mutants found under the active filters", "No mutants were generated",
    )
def _verdicts_doc(root, stage_dir, stage):
    paths = []
    if root is not None:
        paths.append(pathlib.Path(root) / "docs" / "gates" / f"{stage}-verdicts.json")
    paths.append(stage_dir / "verdicts.json")
    for path in paths:
        if not path.is_file():
            continue
        try:
            doc = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(doc, (dict, list)):
            return doc
    return None
def _verdicts_entries(doc):
    verdicts = {}
    if not isinstance(doc, (dict, list)):
        return verdicts
    raw_v = doc.get("verdicts") if isinstance(doc, dict) and isinstance(doc.get("verdicts"), (dict, list)) else doc
    def entry(val):
        if isinstance(val, dict):
            concl = val.get("conclusion") or val.get("verdict") or val.get("reason") or val.get("status") or ""
            reason = val.get("reason") or val.get("why") or ""
            if concl and concl == reason:
                reason = val.get("why") or ""
            return {"conclusion": str(concl or "").strip(), "reason": str(reason or "").strip()}
        return {"conclusion": str(val or "").strip(), "reason": ""}
    if isinstance(raw_v, dict):
        for key, val in raw_v.items():
            verdicts[str(key)] = entry(val)
    elif isinstance(raw_v, list):
        for item in raw_v:
            if not isinstance(item, dict):
                continue
            name = str(item.get("id") or item.get("name") or item.get("mutant") or "")
            if name:
                verdicts[name] = entry(item)
    return verdicts
def _verdicts_map(doc):
    return {k: v["conclusion"] for k, v in _verdicts_entries(doc).items()}
def _mutant_critical(root, stage, name):
    rel = str(name).split(":", 1)[0]
    if rel.startswith("crates/agent-kernel/"):
        return True
    cards = _task_cards(root) or {}
    mapped = {"A": "5", "B": "5"}.get(str(stage), str(stage))
    for cid, card in cards.items():
        if str(card.get("stage") or "") != mapped:
            continue
        owns = [str(x) for x in (card.get("owns") or []) if isinstance(x, str)]
        if not any(rel == o or rel.startswith(o.rstrip("/") + "/") for o in owns):
            continue
        parts = str(cid).split("-")
        letter = parts[1][0] if len(parts) > 1 and parts[1] else ""
        if letter in ("F", "L", "P"):
            return True
    return False
def _mutant_verdict_errors(root, stage, survivors):
    errors = []
    for item in survivors or []:
        if not isinstance(item, dict):
            errors.append(f"mutants: {item}: bad survivor")
            continue
        sid = str(item.get("id") or item.get("file") or "survivor")
        concl = str(item.get("conclusion") or "").strip()
        reason = str(item.get("reason") or "").strip()
        if not concl:
            errors.append(f"mutants: {sid}: no conclusion")
        elif concl not in ("真缺口", "改了也不影响行为", "不值得测"):
            errors.append(f"mutants: {sid}: bad conclusion {concl}")
        elif concl != "真缺口" and not reason:
            errors.append(f"mutants: {sid}: {concl} needs a reason")
        elif concl == "真缺口":
            if _mutant_critical(root, stage, item.get("id") or item.get("file") or ""):
                errors.append(f"mutants: {sid}: 真缺口 on a critical card")
            elif _stage_index(stage) >= _stage_index("A"):
                errors.append(f"mutants: {sid}: 真缺口 at batch {stage}")
    return errors
def _acceptance_errors(root, stage, candidate, reviews, batch_mode):
    out = []
    missing = f"no acceptance for batch {stage}" if batch_mode else "no acceptance for this commit"
    if not reviews:
        return [missing], []
    issue, issue_err = _issue_lookup(root, stage, candidate)
    if issue_err:
        return [issue_err], []
    if issue is None:
        return [f"no acceptance issue for batch {stage}" if batch_mode else missing], []
    expected_round = issue.get("round") if isinstance(issue, dict) else None
    expected_token = (issue.get("token") if isinstance(issue, dict) else "") or ""
    if expected_round is None:
        out.append("acceptance issue has no round")
    if not expected_token:
        out.append("acceptance issue has no token")
    if expected_round is None or not expected_token:
        return out, []
    same = [r for r in reviews if r["commit"] and candidate and (candidate.startswith(r["commit"]) or r["commit"] == candidate)]
    if not same:
        return out + ["acceptance is for another commit" if batch_mode else missing], []
    current = []
    round_matches = []
    report_errors = []
    token_bad = False
    for r in same:
        if not r.get("round_explicit"):
            out.append(f"{r.get('path_str', 'review')}: acceptance review has no round")
        if r["round"] != expected_round:
            continue
        round_matches.append(r)
        for e in report_step_errors(r["text"], r.get("path_str", "review")):
            if e not in report_errors:
                report_errors.append(e)
        if not r["token"] or r["token"] != expected_token:
            token_bad = True
            continue
        current.append(r)
    if token_bad:
        out.append("token does not match the issue")
    if not round_matches or not current:
        if not report_errors:
            out.append(missing)
        return out + report_errors, []
    verdicts = {r["result"] for r in current}
    if len(current) > 1 and (len(verdicts) > 1 or "fix-first" in verdicts):
        out.append("two verdicts for one commit: the worst counts")
    elif any(r["result"] == "fix-first" or r["result"] not in ("pass",) for r in current):
        if batch_mode:
            out.append("acceptance says fix-first")
        elif "fix-first" in verdicts:
            out.append(missing)
        else:
            non = [r["result"] for r in current if r["result"] != "pass"]
            out.append(f"acceptance says {non[0] or 'missing'}")
    else:
        failed = []
        for r in current:
            checks = _sections_ok(r["text"], root=root, stage=stage, candidate=candidate)
            failed.extend(name for name, ok in checks.items() if not ok)
        if batch_mode:
            return out + report_errors, failed
        if failed:
            out.append(missing)
    return out + report_errors, []
def _stage_result_errors(root, stage):
    root = pathlib.Path(root)
    stage_dir = root / "target" / "gate" / stage
    docs_dir = root / "docs" / "gates"
    errors = []
    errors_by_step = collections.defaultdict(list)
    not_due_lines = []
    def add(step, msg):
        if msg and msg not in errors_by_step[step]:
            errors_by_step[step].append(msg)
    repo = _repo_name(root)
    if not repo:
        add(0, "github repository is not configured (GH_REPO/GITHUB_REPOSITORY)")
    candidate = ""
    cand_doc, _ = _load_result(stage_dir / "candidate.json")
    if cand_doc:
        candidate = _commit_of(cand_doc)
    loaded = {}
    for sysname in ("linux", "macos", "windows"):
        path = stage_dir / f"{sysname}.json"
        doc, text = _load_result(path)
        loaded[path.name] = (doc, text)
        if not candidate and doc:
            candidate = _commit_of(doc)
    if not candidate:
        for path in sorted(stage_dir.glob("*.meta.json")):
            doc = _meta_load(path) if "_meta_load" in globals() else None
            if doc and _commit_of(doc):
                candidate = _commit_of(doc)
                break
    if not candidate:
        for path in sorted(stage_dir.glob("*")):
            if path.is_file() and path.suffix in (".json", ".txt"):
                doc, _ = _load_result(path)
                if doc and _commit_of(doc):
                    candidate = _commit_of(doc)
                    break
    due_scenes = _due_scenes(root, stage)
    raw_docs, raw_errors, raw_not_due, raw_test_status = _raw_stage_evidence(root, stage_dir, stage, candidate)
    for raw_step, raw_msg in raw_errors:
        add(raw_step, raw_msg)
    for item in raw_not_due:
        not_due_lines.append(item)
    for sysname in ("linux", "macos", "windows"):
        path = stage_dir / f"{sysname}.json"
        if path.name in raw_docs:
            doc, text = raw_docs[path.name]
            loaded[path.name] = (doc, text)
            if path.is_file():
                sdoc, _ = _load_result(path)
                if isinstance(sdoc, dict) and "result" in sdoc:
                    if _is_pass(sdoc.get("result")) and not _is_pass(doc.get("result")):
                        add(1, f"{sysname}: summary JSON says pass but raw output failed")
                    if _is_pass(sdoc.get("result")) != _is_pass(doc.get("result")):
                        add(1, f"{sysname}.json: summary disagrees with raw log")
        else:
            doc, text = loaded.get(path.name, _load_result(path))
        if (not path.is_file() and path.name not in raw_docs) or not str(text).strip() or doc is None:
            add(1, f"{sysname}: no result")
            continue
        commit = _commit_of(doc)
        if not commit or (candidate and commit != candidate):
            add(1, f"{sysname}: result is for another commit")
        if "result" not in doc or not _is_pass(doc.get("result")):
            add(1, f"{sysname}: {doc.get('message') or doc.get('result') or 'result: no result'}")
        scenes = doc.get("scenes")
        if scenes is None and isinstance(doc.get("results"), (list, dict)):
            scenes = doc.get("results")
        if isinstance(scenes, dict):
            scene_items = list(scenes.items())
        elif isinstance(scenes, list):
            scene_items = []
            for item in scenes:
                if isinstance(item, dict):
                    scene_items.append((str(item.get("name") or item.get("id") or ""), item.get("status", item.get("result"))))
        else:
            scene_items = []
        if len(scene_items) == 0:
            add(1, f"{sysname}: 0 scenes")
            continue
        scene_map = {}
        for name, status in scene_items:
            st = str(status if not isinstance(status, dict) else status.get("status", status.get("result"))).strip().lower()
            scene_map[str(name)] = st
            not_run = (isinstance(status, dict) and st in ("not run", "not_run") and status.get("authorized") is False and status.get("disclosed") is True)
            if not_run:
                line = f"{name}: not run on {sysname} (authorized false, disclosed)"
                if line not in not_due_lines:
                    not_due_lines.append(line)
                continue
            if st == "skipped":
                add(1, f"{name}: skipped on {sysname}")
            elif st not in ("pass", "passed", "ok", "success", "green"):
                add(1, f"{name}: {st or 'no result'} on {sysname}")
        if due_scenes is not None:
            scene_ids = due_scenes.get(sysname, []) if isinstance(due_scenes, dict) else due_scenes
            for scene_id in scene_ids:
                if scene_id not in scene_map:
                    add(1, f"{scene_id}: no result on {sysname}")
    if not candidate:
        add(1, "candidate: no result")
    def check_common(step, filename, label):
        path = stage_dir / filename
        if filename in raw_docs:
            doc, text = raw_docs[filename]
            if not text:
                text = json.dumps(doc, ensure_ascii=False)
            if path.is_file():
                sdoc, _ = _load_result(path)
                if isinstance(sdoc, dict) and "result" in sdoc:
                    if _is_pass(sdoc.get("result")) and not _is_pass(doc.get("result")):
                        add(step, f"{label}: summary JSON says pass but raw output failed")
                    if _is_pass(sdoc.get("result")) != _is_pass(doc.get("result")):
                        add(step, f"{filename}: summary disagrees with raw log")
        else:
            doc, text = _load_result(path)
        loaded[filename] = (doc, text)
        text = str(text or "")
        if (not path.is_file() and filename not in raw_docs) or not text.strip() or doc is None:
            add(step, f"{label}: no result")
            return None
        commit = _commit_of(doc)
        if not commit or (candidate and commit != candidate):
            add(step, f"{label}: result is for another commit")
        items = _items_of(doc)
        if items is not None and len(items) == 0:
            add(step, f"{label}: 0 items")
            return doc
        if doc.get("count") == 0:
            add(step, f"{label}: 0 items")
            return doc
        return doc
    for step in range(2, 8):
        names = list(STAGE_FILES[step])
        docs = []
        for name in names:
            doc = check_common(step, name, RESULT_LABELS.get(name, pathlib.Path(name).stem))
            docs.append(doc)
        if step == 2:
            doc = docs[0] if docs else None
            if doc is not None:
                if "result" not in doc or not _is_pass(doc.get("result")):
                    add(2, str(doc.get("message") or doc.get("result") or "result: no result"))
                if "crates_changed" not in doc:
                    add(2, "drill: missing crates_changed")
                else:
                    try:
                        if int(doc.get("crates_changed")) != 0:
                            add(2, "drill: crates changed")
                    except (TypeError, ValueError):
                        add(2, "drill: crates_changed is not a number")
        elif step == 3:
            doc = docs[0] if docs else None
            if doc is not None:
                if "result" not in doc or not _is_pass(doc.get("result")):
                    add(3, str(doc.get("message") or doc.get("result") or "result: no result"))
                gates = doc.get("gates")
                if not isinstance(gates, dict):
                    add(3, "usability: missing gates")
                else:
                    for gate_name, first in (("usability", "1"), ("asks", "2A")):
                        if gate_name not in gates:
                            add(3, f"{gate_name}: no result")
                            continue
                        value = gates.get(gate_name)
                        token = str(value).strip().lower()
                        if token in ("not due", "not_due", "没到期"):
                            if _due(stage, first):
                                add(3, f"{gate_name}: not due but batch {stage} is due")
                            else:
                                not_due_lines.append(f"{gate_name}: not due")
                        elif not _is_pass(value):
                            add(3, f"{gate_name}: {value}")
            if _due(stage, "2A"):
                daily_path = stage_dir / "daily.json"
                if "daily.json" in raw_docs and not daily_path.is_file():
                    daily_doc, daily_text = raw_docs["daily.json"]
                    if not daily_text:
                        daily_text = json.dumps(daily_doc, ensure_ascii=False)
                    loaded["daily.json"] = (daily_doc, daily_text)
                else:
                    daily_doc, daily_text = _load_result(daily_path)
                if (not daily_path.is_file() and "daily.json" not in raw_docs) or not str(daily_text).strip() or daily_doc is None:
                    add(3, "daily: no result")
                else:
                    dcommit = _commit_of(daily_doc)
                    if not dcommit or (candidate and dcommit != candidate):
                        add(3, "daily: result is for another commit")
                    dgates = daily_doc.get("gates")
                    if isinstance(dgates, dict):
                        for gate_name in ("usability", "asks"):
                            if gate_name not in dgates:
                                add(3, f"daily {gate_name}: no result")
                            elif not _is_pass(dgates.get(gate_name)):
                                add(3, f"daily {gate_name}: {dgates.get(gate_name)}")
                    elif isinstance(daily_doc.get("asks"), dict):
                        if not _is_pass(daily_doc.get("asks")):
                            add(3, f"daily asks: {daily_doc.get('asks')}")
                    else:
                        add(3, "daily: no asks result")
        elif step == 4:
            ga = _audit_mod()
            strict = bool(ga and ga.strict_mode(root, stage_dir, docs[0] if docs else None))
            for doc, name in zip(docs, names):
                if doc is None:
                    continue
                label = RESULT_LABELS.get(name, pathlib.Path(name).stem)
                if strict:
                    for msg in ga.step4_errors(root, stage_dir, stage, candidate, doc)[0]:
                        add(4, msg)
                if "result" not in doc or not _is_pass(doc.get("result")):
                    add(4, str(doc.get("message") or doc.get("result") or f"{label}: result: no result"))
                if "faults" not in doc or not _is_pass(doc.get("faults")):
                    add(4, f"faults: {doc.get('faults') if 'faults' in doc else 'no result'}")
                if strict: continue
                counts = doc.get("counts")
                if not isinstance(counts, dict) or not counts:
                    add(4, f"{label}: missing counts")
                else:
                    for key, value in counts.items():
                        if value != 0:
                            add(4, f"{key}: {value}")
                if isinstance(doc.get("errors"), list) and len(doc.get("errors")) > 0:
                    add(4, f"audit errors: {len(doc['errors'])}")
                elif isinstance(doc.get("errors"), int) and doc.get("errors") != 0:
                    add(4, f"audit errors: {doc.get('errors')}")
        elif step == 5:
            doc = docs[0] if docs else None
            if doc is not None:
                if "result" not in doc or not _is_pass(doc.get("result")):
                    add(5, str(doc.get("message") or doc.get("result") or "result: no result"))
                if "files" not in doc:
                    add(5, "coverage: missing files")
                else:
                    try:
                        if int(doc.get("files")) <= 0:
                            add(5, "coverage: 0 files")
                    except (TypeError, ValueError):
                        add(5, "coverage: files is not a number")
        elif step == 6:
            doc = docs[0] if docs else None
            if doc is not None:
                if "result" not in doc or not _is_pass(doc.get("result")):
                    add(6, str(doc.get("message") or doc.get("result") or "result: no result"))
                if "survivors" not in doc or not isinstance(doc.get("survivors"), list):
                    add(6, "mutants: missing survivors list")
                else:
                    for e in _mutant_verdict_errors(root, stage, doc.get("survivors")):
                        add(6, e)
        elif step == 7:
            doc = docs[0] if docs else None
            if doc is not None:
                if "result" not in doc:
                    add(7, "perf: missing result")
                elif not _is_pass(doc.get("result")):
                    add(7, str(doc.get("message") or doc.get("result")))
                if "slowdown_percent" not in doc and not doc.get("baseline_missing"):
                    add(7, "perf: missing slowdown_percent")
                if doc.get("baseline_missing") and not str(doc.get("baseline") or "").strip():
                    add(7, "perf: baseline missing without explanation")
                if doc.get("baseline_missing") and stage != "1":
                    add(7, f"perf: baseline missing for batch {stage}")
                slowdown = _parse_slowdown(doc.get("slowdown_percent", doc.get("slowdown")))
                if doc.get("slowdown_percent") is not None or doc.get("slowdown") is not None:
                    if slowdown is None:
                        add(7, "perf: slowdown_percent is not a number")
                if slowdown is None:
                    slowdown = 0.0
                reason = str(doc.get("reason") or "").strip()
                hard_bad = False
                if isinstance(doc.get("hard_limits"), dict):
                    hard_bad = any(not _is_pass(v) for v in doc["hard_limits"].values())
                for hk in ("hard_limit", "hard_line", "over_limit"):
                    if doc.get(hk) is not None and not _is_pass(doc.get(hk)):
                        hard_bad = True
                joined = (str(doc.get("result") or "") + " " + str(doc.get("message") or "")).lower()
                if any(word in joined for word in ("hard line", "hard limit", "硬线", "超限")):
                    if not _is_pass(doc.get("result")):
                        hard_bad = True
                if hard_bad:
                    add(7, str(doc.get("message") or "performance hard limit failed"))
                if slowdown >= 20 and not reason:
                    text = doc.get("message") or (str(doc.get("result")) if not _is_pass(doc.get("result")) else "")
                    if not text:
                        text = f"performance: {slowdown:g}% slower without reason"
                    add(7, str(text))
                due_ux = UX_BY_STAGE.get(stage, [])
                ux = doc.get("ux") if isinstance(doc.get("ux"), dict) else {}
                for key in due_ux:
                    if key not in ux:
                        add(7, f"{key}: no result")
                    elif not _is_pass(ux.get(key)):
                        add(7, f"{key}: {ux.get(key)}")
                observations = doc.get("observations")
                if due_ux:
                    if not isinstance(observations, dict):
                        add(7, "observations: no comparison")
                    else:
                        for key in due_ux:
                            if not str(observations.get(key) or "").strip():
                                add(7, f"observations: no comparison for {key}")
    if stage not in ("A", "B"):
        finish_name = f"finish-{stage}.json"
        finish_doc = check_common(9, finish_name, f"finish-{stage}")
        if finish_doc is not None:
            if finish_doc.get("result") is not None and not _is_pass(finish_doc.get("result")):
                add(9, str(finish_doc.get("message") or finish_doc.get("result")))
            runs = finish_doc.get("runs")
            if isinstance(runs, list):
                if len(runs) == 0:
                    add(9, f"finish-{stage}: 0 runs")
                elif len(runs) != 3 or not all(_is_pass(x) for x in runs):
                    add(9, f"finish-{stage}: runs did not all pass")
            else:
                add(9, f"finish-{stage}: no runs")
    judge_doc = check_common(9, "judge-all.json", "judge-all")
    if judge_doc is not None:
        for e in _validate_judge(judge_doc, stage, candidate, "judge-all", root):
            add(9, e)
    jobs_doc = None
    jobs_path = stage_dir / "jobs.json"
    jobs_summary = None
    raw_jobs = "jobs.json" in raw_docs
    if raw_jobs:
        jobs_doc, _ = raw_docs["jobs.json"]
        loaded["jobs.json"] = (jobs_doc, "")
        if jobs_path.is_file():
            jobs_summary, _ = _load_result(jobs_path)
    elif jobs_path.is_file():
        jobs_doc, _ = _load_result(jobs_path)
        loaded["jobs.json"] = (jobs_doc, "")
        if jobs_doc is None:
            add(9, "jobs: no result")
    elif isinstance(judge_doc, dict) and isinstance(judge_doc.get("jobs"), list):
        jobs_doc = {"commit": candidate, "package": judge_doc.get("package") or "pkg", "criteria": judge_doc.get("criteria") or "criteria", "jobs": judge_doc.get("jobs")}
    if jobs_doc is not None:
        jerrs, due_lines, pending_lines, pkg, crit = _validate_jobs(jobs_doc, stage, candidate, root)
        for e in jerrs:
            add(9, e)
        if raw_jobs and isinstance(jobs_summary, dict) and jerrs:
            srows = jobs_summary.get("jobs") if isinstance(jobs_summary.get("jobs"), list) else []
            spass = (_is_pass(jobs_summary.get("result")) if "result" in jobs_summary
                     else bool(srows) and all(isinstance(x, dict) and _is_pass(x.get("status")) for x in srows))
            if spass:
                add(9, "jobs: summary JSON says pass but raw output failed")
                add(9, "jobs.json: summary disagrees with raw log")
            elif isinstance(jobs_summary, dict) and "result" in jobs_summary and not _is_pass(jobs_summary.get("result")) and not jerrs:
                add(9, "jobs.json: summary disagrees with raw log")
        if isinstance(judge_doc, dict):
            jpkg = str(judge_doc.get("package") or "")
            jcrit = str(judge_doc.get("criteria") or "")
            if jpkg and pkg and jpkg != pkg:
                add(9, "jobs: package differs from judge-all")
            if jcrit and crit and jcrit != crit:
                add(9, "jobs: criteria differs from judge-all")
    else:
        due_lines, pending_lines, pkg, crit = [], [], "", ""
        if stage != "0":
            add(9, "jobs: no result")
    artifacts_map = stage_dir / "artifacts.json"
    artifacts_mapping = None
    if artifacts_map.is_file():
        mapping, duplicates = _load_artifacts_mapping(artifacts_map)
        if mapping is None:
            add(0, "artifacts.json: invalid JSON or not an object")
        else:
            artifacts_mapping = mapping
            for key in duplicates:
                rel = str(key).replace("\\", "/")
                add(_step_for_name(rel), f"{rel}: duplicate artifact entry")
    if isinstance(artifacts_mapping, dict):
        for key in artifacts_mapping:
            rel = str(key).replace("\\", "/")
            if not rel or rel.startswith("/") or ".." in rel.split("/"):
                add(0, f"artifacts.json: bad path {rel}")
                continue
            if not (stage_dir / rel).is_file():
                add(_step_for_name(rel), f"{rel}: listed but missing")
    artifact_meta_cache = {}
    zip_cache = {}
    run_cache = {}
    expected_artifact_name = f"gate-{stage}"
    def artifact_zip(art_id):
        if art_id in zip_cache:
            return zip_cache[art_id]
        data, err = _gh_bytes(root, ["api", f"repos/{repo}/actions/artifacts/{art_id}/zip"])
        if data is None:
            zip_cache[art_id] = (None, err)
        else:
            zip_cache[art_id] = (data, "")
        return zip_cache[art_id]
    def artifact_meta(art_id):
        if art_id in artifact_meta_cache:
            return artifact_meta_cache[art_id]
        art, err = _gh_api_result(root, f"actions/artifacts/{art_id}")
        artifact_meta_cache[art_id] = (art, err)
        return art, err
    evidence = []
    if stage_dir.is_dir():
        for path in sorted(stage_dir.rglob("*")):
            if path.is_file() and path.name != "artifacts.json":
                rel = str(path.relative_to(stage_dir)).replace("\\", "/")
                evidence.append((rel, path))
    real_verified = set()
    for rel, path in evidence:
        name = path.name
        doc = loaded.get(name, (None, ""))[0] if isinstance(loaded.get(name), tuple) else None
        if name.endswith((".raw.log", ".stdout.log")):
            doc = None
        elif doc is None:
            doc, _ = _load_result(path)
        aid = _artifact_id(root, stage_dir, rel, doc)
        step = _step_for_name(rel)
        if aid is None:
            add(step, f"{rel}: no artifact id")
            continue
        if not repo:
            add(step, f"artifact {aid}: repository is not configured")
            continue
        art, err = artifact_meta(aid)
        if err or not isinstance(art, dict) or not art:
            add(step, f"artifact {aid}: query failed" + (f": {err}" if err else ""))
            continue
        file_ok = True
        art_name = str(art.get("name") or "")
        if not art_name:
            add(step, f"artifact {aid}: missing name")
            file_ok = False
        elif art_name != expected_artifact_name:
            add(step, f"artifact {aid}: wrong artifact {art_name}")
            file_ok = False
        wr = art.get("workflow_run") if isinstance(art.get("workflow_run"), dict) else {}
        run_id = str(wr.get("id") or art.get("run_id") or "")
        if not run_id:
            add(step, f"artifact {aid}: missing run id")
            file_ok = False
        else:
            rdoc, rerr = run_cache.get(run_id, (None, "not loaded"))
            if run_id not in run_cache:
                rdoc, rerr = _gh_api_result(root, f"actions/runs/{run_id}")
                run_cache[run_id] = (rdoc, rerr)
            if rerr or not isinstance(rdoc, dict) or not rdoc:
                add(step, f"artifact {aid}: query run failed" + (f": {rerr}" if rerr else ""))
                file_ok = False
            elif str(rdoc.get("path") or "") != ".github/workflows/manual.yml":
                add(step, f"artifact {aid}: wrong workflow")
                file_ok = False
        run_commit = str(wr.get("head_sha") or art.get("head_sha") or art.get("commit") or "")
        if not run_commit:
            add(step, f"artifact {aid}: missing commit")
            file_ok = False
        elif candidate and run_commit != candidate:
            add(step, f"artifact {aid} ran on another commit")
            file_ok = False
        doc_run = str(doc.get("run") or "") if isinstance(doc, dict) else ""
        art_run = str(wr.get("id") or art.get("run_id") or "")
        if doc_run and art_run and doc_run != art_run:
            add(step, f"artifact {aid}: from another run")
            file_ok = False
        digest = str(art.get("digest") or "")
        if not digest:
            add(step, f"artifact {aid}: missing digest")
            continue
        hexd = digest.split(":", 1)[1] if digest.startswith("sha256:") else digest
        local = hashlib.sha256(path.read_bytes()).hexdigest()
        if local == hexd:
            if file_ok:
                real_verified.add(rel)
            continue
        zdata, zerr = artifact_zip(aid)
        ok = False
        if zdata is not None and hashlib.sha256(zdata).hexdigest() == hexd:
            try:
                with zipfile.ZipFile(io.BytesIO(zdata)) as zf:
                    members = []
                    for info in zf.infolist():
                        if info.is_dir():
                            continue
                        mrel = info.filename.replace("\\", "/")
                        while mrel.startswith("./"):
                            mrel = mrel[2:]
                        if mrel in members:
                            add(_step_for_name(mrel), f"{mrel}: duplicate in artifact {aid}")
                        members.append(mrel)
                        if mrel != "artifacts.json" and not (stage_dir / mrel).is_file():
                            add(_step_for_name(mrel), f"{mrel}: missing from artifact {aid}")
                        if mrel != rel:
                            continue
                        content = zf.read(info)
                        if hashlib.sha256(content).hexdigest() == local:
                            ok = True
            except Exception:
                ok = False
        if not ok:
            add(step, f"{rel} does not match artifact {aid}")
        elif file_ok:
            real_verified.add(rel)
    if repo:
        data, nerr = _gh_api_result(root, "actions/workflows/nightly.yml/runs?per_page=100")
        if nerr: add(1, f"nightly: query failed: {nerr}")
        elif not isinstance(data, dict) or not isinstance(data.get("workflow_runs"), list) or not data.get("workflow_runs"):
            add(1, "nightly: no result")
        else:
            runs = [r for r in data["workflow_runs"] if isinstance(r, dict)]
            completed = [r for r in runs if str(r.get("status") or "completed").strip().lower() == "completed" and str(r.get("conclusion") or "").strip()]
            candidate_runs = [r for r in runs if candidate and str(r.get("head_sha") or "") == candidate]
            cand_completed = sorted([r for r in candidate_runs if r in completed], key=lambda r: str(r.get("updated_at") or r.get("created_at") or ""), reverse=True)
            if not candidate_runs or not cand_completed: add(1, f"nightly has not run on {candidate[:7] or candidate}")
            elif str(cand_completed[0].get("conclusion") or "").strip().lower() != "success":
                add(1, f"nightly is red since {str(cand_completed[0].get('head_sha') or candidate)[:7]}")
    reviews = []
    if docs_dir.is_dir():
        for path in sorted(docs_dir.glob(f"{stage}-review-*.md")):
            for e in _review_file_errors(path):
                add(10, e)
            text, rerr = _read_acceptance(path)
            rev = _parse_review(text or "", path)
            rev["path_str"] = str(path.relative_to(root))
            reviews.append(rev)
    review_errors, section_errors = _acceptance_errors(root, stage, candidate, reviews, True)
    for name in section_errors:
        add(8, f"{name}: no result")
    for msg in review_errors:
        add(10, msg)
    real_line = "real models: not run"
    real_files = [stage_dir / name for name in ("real.json", "real.jsonl", "real.txt") if (stage_dir / name).is_file()]
    real_unverified = [p.name for p in real_files if p.name not in real_verified]
    if real_files:
        commits = []
        statuses = []
        def real_commit(value):
            if not value:
                add(9, "real models: missing commit")
                return
            commits.append(value)
            if candidate and value != candidate:
                add(9, "real models: result is for another commit")
        def real_status(value):
            s = "" if value is None else str(value).strip().lower()
            if not s:
                add(9, "real models: missing result")
                return
            statuses.append(s)
        def row_status(item):
            found = False
            for key in ("result", "status"):
                if key in item:
                    found = True
                    real_status(item.get(key))
            for key in ("runs", "results"):
                val = item.get(key)
                if isinstance(val, list):
                    for sub in val:
                        found = True
                        if isinstance(sub, dict):
                            real_status(sub.get("status", sub.get("result")))
                        else:
                            real_status(sub)
            return found
        def real_row(item, require_status=True):
            if not isinstance(item, dict):
                add(9, "real models: missing commit")
                add(9, "real models: missing result")
                return
            real_commit(_commit_of(item) or str(item.get("commit") or ""))
            if require_status and not row_status(item):
                add(9, "real models: missing result")
        for rpath in real_files:
            text = rpath.read_text(encoding="utf-8")
            if rpath.suffix == ".txt":
                found_commit = False
                for m in re.finditer(r"(?mi)^\s*\"?(?:commit|Commit)\"?\s*[:=]\s*\"?([0-9a-fA-F]{7,40})\b", text):
                    found_commit = True
                    real_commit(m.group(1))
                if not found_commit:
                    add(9, "real models: missing commit")
                found_status = False
                for line in text.splitlines():
                    m = re.search(r"(?i)\b(?:result|status)\s*[:=]\s*(\S+)", line)
                    if m:
                        found_status = True
                        real_status(m.group(1))
                if not found_status:
                    add(9, "real models: missing result")
                continue
            try:
                whole = json.loads(text)
            except ValueError:
                whole = None
            if isinstance(whole, dict):
                real_row(whole, require_status=False)
                row_status(whole)
                continue
            if isinstance(whole, list):
                for item in whole:
                    real_row(item)
                continue
            for line in text.splitlines():
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                except ValueError:
                    add(9, "real models: missing commit")
                    add(9, "real models: missing result")
                    continue
                real_row(item)
        if not statuses:
            add(9, "real models: missing result")
        elif any(s in ("fail", "failed", "failure", "error") or (s and s not in ("pass", "passed", "ok", "success", "not run", "not_run", "missing", "notrun") and "not run" not in s) for s in statuses):
            add(9, "real models: failed")
            real_line = "real models: fail"
        elif all(s in ("not run", "not_run", "missing", "notrun") or "not run" in s for s in statuses):
            real_line = "real models: not run"
        elif all(s in ("pass", "passed", "ok", "success") for s in statuses) or ( any(s in ("pass", "passed", "ok", "success") for s in statuses)
                and all(s in ("pass", "passed", "ok", "success", "not run", "not_run", "missing", "notrun") or "not run" in s for s in statuses)):
            real_line = "real models: pass"
        else:
            add(9, "real models: failed")
            real_line = "real models: fail"
        if real_unverified:
            add(9, "real models: not verified")
            real_line = "real models: not verified"
    ordered = []
    for step in sorted(errors_by_step):
        for msg in errors_by_step[step]:
            ordered.append(f"step {step}: {msg}")
    return ordered, candidate, pkg, crit, due_lines, pending_lines, not_due_lines, real_line, loaded, stage_dir
def stage_report(root, stage):
    root = pathlib.Path(root)
    errors, candidate, pkg, crit, due_lines, pending_lines, not_due_lines, real_line, loaded, stage_dir = _stage_result_errors(root, stage)
    if errors:
        return errors, None
    lines = [ "Result: pass", f"Commit: {candidate}", f"Candidate: {candidate}", f"Batch: {stage}", f"Package: {pkg}", f"Criteria: {crit}", ]
    for step in range(1, 11):
        parts = []
        if step == 1:
            names = ["linux.json", "macos.json", "windows.json"]
        elif step in STAGE_FILES:
            names = list(STAGE_FILES[step])
            if step == 3 and _due(stage, "2A"):
                names.append("daily.json")
        elif step == 8:
            names = []
        elif step == 9:
            names = [f"finish-{stage}.json", "judge-all.json"]
            if (stage_dir / "jobs.json").is_file():
                names.append("jobs.json")
        elif step == 10:
            names = []
        else:
            names = []
        for name in names:
            path = stage_dir / name
            if not path.is_file() and name not in loaded:
                continue
            doc, _ = loaded.get(name, _load_result(path))
            run = ""
            art = ""
            if isinstance(doc, dict):
                run = str(doc.get("run") or doc.get("run_id") or "")
                if run:
                    run = f" run {run}"
                if doc.get("artifact"):
                    art = f" artifact {doc.get('artifact')}"
            parts.append(f"{name}{run}{art}")
        if step in (8, 10):
            reviews = sorted((root / "docs" / "gates").glob(f"{stage}-review-*.md"))
            for p in reviews:
                parts.append(str(p.relative_to(root)))
        if parts:
            lines.append(f"step {step}: " + "; ".join(parts))
    lines.append(real_line)
    ga = _audit_mod()
    if ga:
        lines.extend(ga.report_lines(root, stage, stage_dir, candidate, loaded.get("audit.json", (None, ""))[0]))
    for item in not_due_lines:
        lines.append(f"not due: {item}")
    all_ux = set(UX_BY_STAGE.get("B", []))
    due_ux = set(UX_BY_STAGE.get(stage, []))
    for key in sorted(all_ux - due_ux):
        lines.append(f"not due: {key}")
    seen_due = set()
    for jid, row in due_lines:
        if jid in seen_due:
            continue
        seen_due.add(jid)
        lines.append( f"due: commit={_commit_of(row) or candidate} package={row.get('package') or pkg} "
            f"criteria={row.get('criteria') or crit} step={row.get('step') or '9'} id={jid} status=pass"
        )
    seen_pending = set()
    for jid, row in pending_lines:
        if jid in seen_pending:
            continue
        seen_pending.add(jid)
        lines.append( f"pending: commit={_commit_of(row) or candidate} package={row.get('package') or pkg} "
            f"criteria={row.get('criteria') or crit} step={row.get('step') or '9'} id={jid} status=not run"
        )
    not_run_seen = set()
    def add_not_run(label, authorized="false", disclosed="true"):
        key = (label, str(authorized).lower(), str(disclosed).lower())
        if key in not_run_seen:
            return
        not_run_seen.add(key)
        lines.append(f"not_run: {label} (authorized {str(authorized).lower()}, disclosed {str(disclosed).lower()})")
    for meta_path in sorted(stage_dir.glob("step9-*.meta.json")):
        meta = _meta_load(meta_path)
        if isinstance(meta, dict) and str(meta.get("status") or "").strip().lower() in ("not_run", "not run"):
            name = meta_path.name.replace(".meta.json", "")
            label = meta.get("suite") or ("J16" if "j16" in name.lower() else name)
            add_not_run(label, meta.get("authorized", False), meta.get("disclosed", False))
    for name in ("judge-all.json",):
        doc, _ = loaded.get(name, (None, ""))
        if isinstance(doc, dict):
            suites = doc.get("suites") if isinstance(doc.get("suites"), dict) else {}
            reg = suites.get("regression") if isinstance(suites, dict) else None
            if isinstance(reg, dict) and str(reg.get("result", reg.get("status")) or "").strip().lower() in ( "not run", "not_run", "missing"):
                add_not_run("regression", reg.get("authorized", False), reg.get("disclosed", False))
            for entry in doc.get("not_run") or []:
                if isinstance(entry, dict) and entry.get("question"):
                    add_not_run(str(entry.get("question")), entry.get("authorized", False), entry.get("disclosed", False))
    for sysname in ("linux.json", "macos.json", "windows.json"):
        doc, _ = loaded.get(sysname, (None, ""))
        if not isinstance(doc, dict):
            continue
        for entry in doc.get("not_run") or []:
            if isinstance(entry, dict):
                add_not_run(f"{entry.get('scene', '')}/{entry.get('case', '')}".strip("/"), entry.get("authorized", False), entry.get("disclosed", False))
        scenes = doc.get("scenes") if isinstance(doc.get("scenes"), dict) else {}
        for sid, status in scenes.items():
            if isinstance(status, dict) and str(status.get("status") or "").strip().lower() in ("not run", "not_run"):
                add_not_run(str(sid), status.get("authorized", False), status.get("disclosed", False))
    out = root / "docs" / "gates" / f"{stage}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return [], out
def _git(root, *args, timeout=30):
    try:
        proc = subprocess.run(["git", *args], cwd=root, capture_output=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None, b""
    if proc.returncode != 0:
        return proc.returncode, b""
    return 0, proc.stdout
def _git_text(root, *args):
    rc, out = _git(root, *args)
    if rc != 0:
        return None
    return out.decode("utf-8", "replace")
def packaged_paths(root, ref):
    text = _git_text(root, "ls-tree", "-r", "--name-only", ref)
    if text is None:
        return None
    out = []
    for name in text.splitlines():
        if not name:
            continue
        if any(name.startswith(prefix) for prefix in EXCLUDED_PREFIXES):
            continue
        if pathlib.Path(name).name in EXCLUDED_FILES:
            continue
        out.append(name)
    return sorted(out)
def tree_digest(root, ref):
    paths = packaged_paths(root, ref)
    if paths is None:
        return None
    out = {}
    for name in paths:
        rc, data = _git(root, "cat-file", "-p", f"{ref}:{name}")
        if rc != 0:
            return None
        out[name] = hashlib.sha256(data).hexdigest()
    return out
def digest_lines(root, ref):
    dig = tree_digest(root, ref)
    if dig is None:
        return None
    return [f"{dig[name]}  {name}" for name in sorted(dig)]
def _has_commit(root, sha):
    rc, _ = _git(root, "cat-file", "-e", f"{sha}^{{commit}}")
    return rc == 0
def _ensure_commit(root, repo, sha):
    if not sha:
        return False, "no commit"
    if _has_commit(root, sha):
        return True, ""
    reasons = []
    for args in (["fetch", "--no-tags", "origin", sha], ["fetch", "--no-tags", "origin", "+refs/heads/*:refs/remotes/origin/*"]):
        try:
            proc = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=120)
        except (OSError, subprocess.TimeoutExpired) as exc:
            reasons.append(f"{' '.join(args)}: {exc}")
            continue
        if proc.returncode == 0 and _has_commit(root, sha):
            return True, ""
        detail = (proc.stderr or proc.stdout or "").strip().splitlines()
        reasons.append(f"git {' '.join(args)}: exit {proc.returncode}" + (f": {detail[-1][:200]}" if detail else ""))
    return False, "; ".join(reasons) or "commit is not reachable after fetch"
def _gate_candidate(root, stage):
    gate_doc = pathlib.Path(root) / "docs" / "gates" / f"{stage}.md"
    if not gate_doc.is_file():
        return None, None
    text = gate_doc.read_text(encoding="utf-8")
    cand = ""
    for pattern in (r"(?m)^\s*Candidate\s*:\s*([0-9a-fA-F]{7,40})\s*$", r"(?m)^\s*Commit\s*:\s*([0-9a-fA-F]{7,40})\s*$"):
        mm = re.search(pattern, text)
        if mm:
            cand = mm.group(1).strip()
            break
    if not cand:
        mm = re.search(r"[0-9a-fA-F]{40}", text)
        if mm:
            cand = mm.group(0)
    return cand, text
def _branch_contains(root, repo, branch, commit):
    data = _gh_api(root, f"compare/{branch}...{commit}")
    if isinstance(data, dict):
        return str(data.get("status") or "") in ("identical", "behind")
    rc, _ = _git(root, "merge-base", "--is-ancestor", commit, f"refs/heads/{branch}")
    if rc == 0:
        return True
    rc, _ = _git(root, "merge-base", "--is-ancestor", commit, f"refs/remotes/origin/{branch}")
    return rc == 0
def _expected_gate_app(root):
    plan = pathlib.Path(root) / "tools" / "soak" / "plan.toml"
    if not plan.is_file():
        return None
    try:
        data = _toml(plan)
    except Exception:
        return None
    for key in ("gate_app", "session_app", "real_clock_app", "clock_app"):
        value = data.get(key)
        if isinstance(value, dict):
            value = value.get("id") or value.get("app_id") or value.get("login") or value.get("slug")
        if value:
            return value
    return None
def _accepted_status(item, expected_app):
    if not isinstance(item, dict):
        return False
    if str(item.get("state") or "").lower() != "success":
        return False
    creator = item.get("creator") if isinstance(item.get("creator"), dict) else {}
    app = item.get("app") if isinstance(item.get("app"), dict) else {}
    login = str(creator.get("login") or "")
    cid = str(creator.get("id") or "")
    app_id = str(app.get("id") or item.get("app_id") or "")
    app_slug = str(app.get("slug") or "")
    app_login = f"{app_slug}[bot]" if app_slug else ""
    typ = str(creator.get("type") or "").lower()
    if expected_app is not None:
        wanted = str(expected_app)
        plain_login = login[:-5] if login.endswith("[bot]") else login
        if wanted in (cid, app_id, login, app_slug, app_login, plain_login):
            return True
        return False
    bots = {login, app_login}
    if not any(bots):
        return False
    if "github-actions[bot]" in bots or any(b in ("dependabot[bot]", "cubic-dev-ai[bot]") for b in bots):
        return False
    return any(re.fullmatch(r"[a-z0-9][a-z0-9-]*-session\[bot\]", b) for b in bots if b)
def _real_clock_ok(root, commit, gate_cand, version, patch, major, minor, errors):
    require_clock = False
    if (major, minor) == (0, 4):
        releases, rerr = _gh_api_result(root, "releases?per_page=100")
        tags = []
        if isinstance(releases, list):
            for rel in releases:
                if isinstance(rel, dict) and rel.get("tag_name"):
                    tags.append(str(rel.get("tag_name")))
        if version == "0.4.0":
            require_clock = True
        else:
            lower = []
            for t in tags:
                mm = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", t)
                if mm and (int(mm.group(1)), int(mm.group(2))) == (0, 4):
                    lower.append(int(mm.group(3)))
            if not lower or all(x >= patch for x in lower):
                require_clock = True
    if not require_clock:
        return
    status_commit = gate_cand if version == "0.4.0" else commit
    statuses, serr = _gh_api_result(root, f"commits/{status_commit}/statuses?per_page=100")
    if serr:
        errors.append("no two real days on this build yet")
        return
    expected_app = _expected_gate_app(root)
    latest = None
    if isinstance(statuses, list):
        items = [x for x in statuses if isinstance(x, dict) and x.get("context") == "gate/real-clock"]
        if any(x.get("created_at") for x in items):
            items.sort(key=lambda x: str(x.get("created_at") or ""), reverse=True)
        if items:
            latest = items[0]
    if latest is None or not _accepted_status(latest, expected_app):
        errors.append("no two real days on this build yet")
def gate_passed_errors(root, stage, commit, repo=None):
    root = pathlib.Path(root)
    repo = repo or _repo_name(root)
    errors = []
    gate_doc = root / "docs" / "gates" / f"{stage}.md"
    if not gate_doc.is_file():
        errors.append(f"no docs/gates/{stage}.md")
        return errors
    text = gate_doc.read_text(encoding="utf-8", errors="replace")
    cand, _ = _gate_candidate(root, stage)
    if not cand:
        errors.append(f"no candidate in docs/gates/{stage}.md")
        return errors
    result_m = re.search(r"(?m)^\s*Result\s*:\s*(\S+)\s*$", text)
    result_val = result_m.group(1).strip().lower() if result_m else ""
    if result_val != "pass":
        errors.append(f"docs/gates/{stage}.md: result is {result_val or 'missing'}")
        return errors
    batch_m = re.search(r"(?m)^\s*Batch\s*:\s*(\S+)\s*$", text)
    if batch_m and batch_m.group(1).strip() != stage:
        errors.append(f"docs/gates/{stage}.md: batch is {batch_m.group(1).strip()}")
        return errors
    for e in report_step_errors(text, f"docs/gates/{stage}.md"):
        errors.append(e)
    ok_fetch, fetch_reason = _ensure_commit(root, repo, cand)
    if not ok_fetch:
        errors.append(f"cannot fetch candidate {cand}: {fetch_reason}")
    before = tree_digest(root, cand) if ok_fetch else None
    after = tree_digest(root, commit)
    if before is None or after is None:
        errors.append(f"cannot compare {cand} with {commit}")
    else:
        changed = sorted(set(before) ^ set(after) | {p for p in set(before) & set(after) if before[p] != after[p]})
        for path in changed:
            errors.append(f"changed after the gate: {path}")
    return errors
def release_errors(root, tag, commit, repo=None):
    root = pathlib.Path(root)
    repo = repo or _repo_name(root)
    errors = []
    parsed = _parse_tag(tag)
    if parsed is None:
        return [f"bad tag {tag}"]
    major, minor, patch = parsed
    version = f"{major}.{minor}.{patch}"
    stage = gate_stage_for_tag(tag)
    if stage is None:
        if (major, minor) in ((0, 0), (0, 1)):
            return errors
        errors.append(f"unknown version {version}: no batch gate mapping")
        return errors
    for path in sorted((root / "docs" / "gates").glob(f"{stage}-review-*.md")):
        errors.extend(_review_file_errors(path))
    if patch > 0:
        branch = f"release/{major}.{minor}"
        on_branch = _branch_contains(root, repo, branch, commit)
        on_main = _branch_contains(root, repo, "main", commit)
        if not on_branch or on_main:
            errors.append((f"{version} must come from release/{major}.{minor}: main already has half of the next version"))
    gate_errs = gate_passed_errors(root, stage, commit, repo)
    if patch == 0:
        errors.extend(gate_errs)
    else:
        errors.extend(e for e in gate_errs if not e.startswith("changed after the gate: ") and not e.startswith("cannot fetch candidate ")
                      and not e.startswith("cannot compare "))
    cand, _ = _gate_candidate(root, stage)
    if not cand:
        return errors
    reviews = sorted((root / "docs" / "gates").glob(f"{stage}-review-*.md"))
    parsed = [_parse_review(_read_acceptance(p)[0] or "", p) for p in reviews]
    rel_errors, _section_errors = _acceptance_errors(root, stage, cand, parsed, False)
    errors.extend(rel_errors)
    _real_clock_ok(root, commit, cand, version, patch, major, minor, errors)
    return errors
DRILL_FILES = { "1": ("P15-X27", "tests/consumer/tests/doors.rs"), "2A": ("P15-B29", "tests/consumer/tests/extra.rs"),
    "2B": ("P15-X28", "tests/consumer/tests/files_2b.rs"),
    "3": ("P15-X29", "tests/consumer/tests/outside_3.rs"),
    "4": ("P15-X30", "tests/consumer/tests/channel_4.rs"),
}
def _utc_now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
def _parse_duration_seconds(value):
    if value in (None, ""):
        return None
    m = re.fullmatch(r"(\d+)\s*([smh]?)", str(value).strip())
    if not m:
        raise ValueError(f"bad duration {value}")
    n = int(m.group(1))
    unit = m.group(2) or "s"
    return n * {"s": 1, "m": 60, "h": 3600}[unit]
def _record_note_value(value):
    if value == "true":
        return True
    if value == "false":
        return False
    return value
def _expand_tokens(tokens, mapping):
    out = []
    for token in tokens:
        text = str(token)
        for key, val in mapping.items():
            text = text.replace("{" + key + "}", str(val))
        out.append(text)
    return out
def _run_recorded(argv, stage_dir, base_name, step, commit, run_id, timeout_seconds,
                  notes, token_map, split=False):
    raw_name = base_name + ".raw.log"
    meta_name = base_name + ".meta.json"
    expanded = _expand_tokens(argv, token_map)
    start = _utc_now()
    timed_out = False
    out = b""
    combined = b""
    rc = 127
    try:
        if split:
            proc = subprocess.Popen(expanded, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, start_new_session=True)
            out_chunks, err_chunks, merged = [], [], []
            lock = threading.Lock()
            def pump(stream, dest):
                while True:
                    chunk = os.read(stream.fileno(), 4096)
                    if not chunk:
                        break
                    with lock:
                        dest.append(chunk)
                        merged.append(chunk)
            threads = [threading.Thread(target=pump, args=(proc.stdout, out_chunks), daemon=True),
                       threading.Thread(target=pump, args=(proc.stderr, err_chunks), daemon=True)]
        else:
            proc = subprocess.Popen(expanded, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, start_new_session=True)
            out_chunks = []
            def pump(stream, dest):
                while True:
                    chunk = stream.read(4096)
                    if not chunk:
                        break
                    dest.append(chunk)
            threads = [threading.Thread(target=pump, args=(proc.stdout, out_chunks), daemon=True)]
        for t in threads:
            t.start()
        try:
            rc = proc.wait(timeout=timeout_seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(proc.pid, 15)
            except Exception:
                pass
            try:
                proc.wait(timeout=5)
            except Exception:
                try:
                    os.killpg(proc.pid, 9)
                except Exception:
                    pass
                proc.wait()
            rc = 124
        for t in threads:
            t.join(timeout=2)
        out = b"".join(out_chunks)
        combined = b"".join(merged) if split else out
    except OSError as exc:
        combined = str(exc).encode("utf-8", "replace")
        rc = 127
    end = _utc_now()
    stage_dir.mkdir(parents=True, exist_ok=True)
    stdout_name = base_name + ".stdout.log"
    (stage_dir / raw_name).write_bytes(combined)
    doc = { "commit": commit, "run": run_id, "step": step, "start": start, "end": end, "exit_code": rc, "command": " ".join(expanded), "raw": raw_name, "log": raw_name, }
    if split:
        (stage_dir / stdout_name).write_bytes(out)
        doc["stdout"] = stdout_name
    if timed_out:
        doc["timed_out"] = True
    for key, val in notes:
        key = str(key).replace("{" + "i" + "}", str(token_map.get("i", "")))
        key = key.replace("{" + "shard" + "}", str(token_map.get("shard", "")))
        value = str(val).replace("{" + "i" + "}", str(token_map.get("i", "")))
        value = value.replace("{" + "shard" + "}", str(token_map.get("shard", "")))
        value = value.replace("{" + "dir" + "}", str(token_map.get("dir", "")))
        doc[key] = _record_note_value(value)
    (stage_dir / meta_name).write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return doc
def _last_nightly_segment(root, target):
    root = pathlib.Path(root)
    for rel in ("target/nightly/segments.jsonl", "target/nightly/last-segment.json"):
        path = root / rel
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            return None, "no earlier segment"
        rows = []
        if path.suffix == ".json":
            try:
                doc = json.loads(text)
            except ValueError as exc:
                return None, "no earlier segment"
            if isinstance(doc, dict) and isinstance(doc.get("segments"), list):
                rows = doc["segments"]
            elif isinstance(doc, dict):
                rows = [doc]
        else:
            for line in text.splitlines():
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                except ValueError:
                    continue
                if isinstance(item, dict):
                    rows.append(item)
        end = ""
        for row in rows:
            if not isinstance(row, dict):
                continue
            status = str(row.get("status") or row.get("result") or "").strip().lower()
            if status and status not in ("pass", "passed", "ok", "success", "done", "complete", "completed"):
                continue
            value = row.get("to") or row.get("end") or row.get("commit") or row.get("head") or ""
            if isinstance(value, str) and re.fullmatch(r"[0-9a-fA-F]{7,40}", value.strip()):
                end = value.strip()
        if end:
            return end, ""
        return None, "no earlier segment"
    rev = subprocess.run(["git", "rev-list", "--topo-order", "--max-count=50", target], cwd=str(root), capture_output=True, text=True)
    if rev.returncode != 0 or not rev.stdout.strip():
        return None, "no earlier segment"
    for sha in rev.stdout.splitlines():
        sha = sha.strip()
        if not sha:
            continue
        data, err = _gh_api_result(root, f"commits/{sha}/statuses?per_page=100")
        if err:
            return None, "no earlier segment"
        if not isinstance(data, list):
            continue
        for item in data:
            if (isinstance(item, dict) and item.get("context") == "mutants/rolled" and str(item.get("state") or "").strip().lower() == "success"):
                return sha, ""
    return None, "no earlier segment"
def record_command(args):
    batch = os.environ.get("BATCH", "").strip()
    stage_dir = pathlib.Path(args.stage_dir) if args.stage_dir else None
    if stage_dir is None:
        if not batch or batch == "none":
            print("record needs BATCH or --dir", file=sys.stderr)
            return 2
        stage_dir = pathlib.Path("target") / "gate" / batch
    if not batch:
        batch = stage_dir.name
    commit = os.environ.get("GITHUB_SHA") or os.environ.get("GITHUB_COMMIT") or ""
    run_id = os.environ.get("GITHUB_RUN_ID") or ""
    if args.due_from:
        if batch in STAGES_ORDER and args.due_from in STAGES_ORDER:
            if STAGES_ORDER.index(batch) < STAGES_ORDER.index(args.due_from):
                print(f"not due before batch {args.due_from}")
                return 0
    for need in args.need:
        raw = str(need).replace("{batch}", batch)
        path, _sep, card = raw.rpartition(":")
        if not _sep:
            path, card = raw, ""
        if not pathlib.Path(path).exists():
            print(f"没有 {path}，等 {card}")
            return 0
    command = [str(x) for x in (args.command or [])]
    if command and command[0] == "--":
        command = command[1:]
    if args.drill:
        if batch in DRILL_FILES:
            card, relfile = DRILL_FILES[batch]
            entries = [(card, relfile)]
        elif batch in ("A", "B"):
            entries = [DRILL_FILES[k] for k in ("1", "2A", "2B", "3", "4")]
        else:
            print(f"没有扩展示例，等 P15-X27")
            return 0
        if not pathlib.Path("tests/consumer/Cargo.toml").exists():
            card = entries[0][0]
            print(f"没有 tests/consumer/Cargo.toml，等 {card}")
            return 0
        tests = []
        for card, relfile in entries:
            if not pathlib.Path(relfile).exists():
                print(f"没有 {relfile}，等 {card}")
                return 0
            tests.append(pathlib.Path(relfile).stem)
        command = [sys.executable, "-I", str(pathlib.Path(__file__).with_name("gate_audit.py")),
                   "run-drill", "--", "cargo", "nextest", "run", "--manifest-path", "tests/consumer/Cargo.toml"]
        command += [x for t in tests for x in ("--test", t)]
    if args.last_segment:
        target = commit or "HEAD"
        last_end, err = _last_nightly_segment(".", target)
        if not last_end:
            print("no earlier segment")
            empty = subprocess.run(["git", "hash-object", "-t", "tree", "/dev/null"], capture_output=True, text=True)
            base = empty.stdout.strip() if empty.returncode == 0 else ""
            if not base:
                print("no earlier segment: cannot read empty tree", file=sys.stderr)
                return 1
            diff = subprocess.run(["git", "diff", "--no-color", "--unified=0", base, target], capture_output=True)
        else:
            ancestor = subprocess.run(["git", "merge-base", "--is-ancestor", last_end, target], capture_output=True, text=True)
            if ancestor.returncode != 0:
                print(f"nightly last segment end {last_end[:7]} is not an ancestor of candidate {target[:7]}", file=sys.stderr)
                return 1
            diff = subprocess.run(["git", "diff", "--no-color", "--unified=0", f"{last_end}...{target}"], capture_output=True)
        if diff.returncode != 0:
            print("cannot diff from nightly last segment", file=sys.stderr)
            return 1
        stage_dir.mkdir(parents=True, exist_ok=True)
        (stage_dir / "step6.diff").write_bytes(diff.stdout)
        if not args.command:
            return 0
    name = args.name or f"step{args.step}"
    notes = []
    for item in args.note or []:
        key, sep, value = str(item).partition("=")
        if not sep:
            continue
        notes.append((key, value))
    if args.not_run:
        stage_dir.mkdir(parents=True, exist_ok=True)
        meta_hint = {}
        names = [name, name.replace("step9-", "")]
        for key, value in notes:
            meta_hint[key] = _record_note_value(value)
            if key in ("suite", "suite_name"):
                names.append(str(value))
        if "j16" in name.lower():
            names.extend(["J16", "one_agent_or_a_team_on_the_same_money"])
        if args.disclosed is not None:
            disclosed_flag = args.disclosed == "true"
        else:
            disclosed_flag = _not_run_disclosure(".", meta_hint, names)
        doc = { "commit": commit, "run": run_id, "step": args.step, "start": _utc_now(), "end": _utc_now(), "status": "not_run",
            "authorized": (args.authorized == "true") if args.authorized is not None else False,
            "disclosed": disclosed_flag,
            "command": "not run",
        }
        for key, value in notes:
            doc[key] = _record_note_value(value)
        (stage_dir / f"{name}.meta.json").write_text( json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return 0
    if not command:
        print("record needs a command", file=sys.stderr)
        return 2
    timeout_seconds = _parse_duration_seconds(args.timeout)
    token_map = {"dir": str(stage_dir).replace("\\", "/"), "batch": batch}
    if args.repeat and args.repeat > 1:
        for i in range(1, args.repeat + 1):
            tm = dict(token_map)
            tm["i"] = i
            tm["shard"] = i
            _run_recorded(command, stage_dir, f"{name}-{i}", args.step, commit, run_id, timeout_seconds, notes, tm, args.split)
        return 0
    tm = dict(token_map)
    tm["i"] = 1
    tm["shard"] = 1
    _run_recorded(command, stage_dir, name, args.step, commit, run_id, timeout_seconds, notes, tm, args.split)
    return 0
def artifact_id_command(args):
    stage_dir = pathlib.Path(args.dir) if args.dir else pathlib.Path("target") / "gate" / args.stage
    if not stage_dir.is_dir():
        return 0
    repo = args.repo or _repo_name(".")
    if not repo:
        print("artifact-id: GH_REPO is not set", file=sys.stderr)
        return 1
    target_name = f"gate-{args.stage}"
    aid = None
    for page in range(1, 21):
        proc = subprocess.run( ["gh", "api", f"repos/{repo}/actions/runs/{args.run}/artifacts?per_page=100&page={page}"], capture_output=True, text=True)
        if proc.returncode != 0:
            print(proc.stderr, file=sys.stderr)
            return 1
        try:
            doc = json.loads(proc.stdout)
        except ValueError as exc:
            print(f"artifact-id: bad JSON: {exc}", file=sys.stderr)
            return 1
        for art in doc.get("artifacts", []) if isinstance(doc, dict) else []:
            if isinstance(art, dict) and art.get("name") == target_name:
                aid = art.get("id")
                break
        if aid is not None or not isinstance(doc, dict) or len(doc.get("artifacts", [])) < 100:
            break
    if aid is None:
        print(f"artifact {target_name} not found after upload", file=sys.stderr)
        return 1
    mapping = {}
    for path in sorted(stage_dir.rglob("*")):
        if path.is_file() and path.name != "artifacts.json":
            mapping[str(path.relative_to(stage_dir)).replace("\\", "/")] = aid
    (stage_dir / "artifacts.json").write_text( json.dumps(mapping, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0
def due_python_command(args):
    root = pathlib.Path(args.root)
    info = _scene_due_cases(root, args.stage)
    if info is None:
        return 0
    files = []
    for sid, fn in info["due"].get("linux", []):
        cm = (info.get("cases") or {}).get((sid, fn), {})
        if not cm.get("python"):
            continue
        where = str(cm.get("where") or "")
        candidates = [t for t in (cm.get("tests") or []) if str(t).endswith(".py")]
        if where.startswith("test:") and where[5:].endswith(".py"):
            candidates.append(where[5:])
        elif where.endswith(".py"):
            candidates.append(where)
        for path in candidates:
            if path not in files:
                files.append(path)
    for path in sorted(files):
        print(path)
    return 0
def session_record_command(source, out):
    src = pathlib.Path(source)
    try:
        raw = src.read_bytes()
    except OSError as exc:
        print(f"session-record: cannot read {source}: {exc}", file=sys.stderr)
        return 1
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        print("session-record: not utf-8", file=sys.stderr)
        return 1
    sid = ""
    models = {}
    stamps = []
    commit_hits = []
    cards = set()
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except ValueError:
            continue
        if not isinstance(obj, dict):
            continue
        ts = obj.get("timestamp")
        if isinstance(ts, str) and ts:
            stamps.append(ts)
        if obj.get("type") == "session" and obj.get("id") and not sid:
            sid = str(obj["id"])
        msg = obj.get("message") if isinstance(obj.get("message"), dict) else {}
        if msg.get("role") == "assistant":
            model = msg.get("model") or msg.get("modelId") or msg.get("provider") or "unknown"
            models[str(model)] = models.get(str(model), 0) + 1
        for m in re.finditer(r"(?i)\bcommit\b[^0-9a-f]{0,24}([0-9a-f]{40})\b", line):
            commit_hits.append(m.group(1).lower())
        if not commit_hits:
            for m in re.finditer(r"(?<![0-9a-f])([0-9a-f]{40})(?![0-9a-f])", line):
                if m.group(1) != "0" * 40:
                    commit_hits.append(m.group(1))
        for m in re.finditer(r"\bP\d+-[A-Z]\d+\b", line):
            cards.add(m.group(0))
    if not sid:
        print("session-record: no session id", file=sys.stderr)
        return 1
    doc = {"session": sid, "models": models, "start": stamps[0] if stamps else "", "end": stamps[-1] if stamps else "",
           "cards": sorted(cards), "commit": commit_hits[-1] if commit_hits else "",
           "sha256": hashlib.sha256(raw).hexdigest()}
    dest = pathlib.Path(out)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0
def cheap_steps_errors(root, stage):
    root = pathlib.Path(root)
    stage_dir = root / "target" / "gate" / stage
    if not stage_dir.is_dir():
        return ["step 1: no result"]
    candidate = ""
    for mpath in sorted(stage_dir.glob("step1-*.meta.json")):
        meta = _meta_load(mpath)
        if isinstance(meta, dict) and _commit_of(meta):
            candidate = _commit_of(meta)
            break
    if not candidate:
        for name in ("linux.json", "macos.json", "windows.json"):
            if (stage_dir / name).is_file():
                doc, _ = _load_result(stage_dir / name)
                if isinstance(doc, dict) and _commit_of(doc):
                    candidate = _commit_of(doc)
                    break
    docs, errors, _nd, _ts = _raw_stage_evidence(root, stage_dir, stage, candidate)
    out = []
    for step, msg in errors:
        if re.search(r": gate:(?:[6-9]|\d{2,}) is not pass$", msg):
            continue
        if step <= 5 and msg not in out:
            out.append(msg if msg.startswith("step ") else f"step {step}: {msg}")
    required = [("linux.json", 1, "linux"), ("macos.json", 1, "macos"), ("windows.json", 1, "windows"), ("drill.json", 2, "drill"),
                ("usability.json", 3, "usability"), ("audit.json", 4, "audit"),
                ("coverage.json", 5, "coverage")]
    if _due(stage, "2A"):
        required.append(("daily.json", 3, "daily"))
    for name, step, label in required:
        sdoc = None
        path = stage_dir / name
        if path.is_file():
            sdoc, _ = _load_result(path)
        if name in docs:
            doc = docs[name][0]
        elif isinstance(sdoc, dict):
            doc = sdoc
        else:
            msg = f"step {step}: {label}: no result"
            if msg not in out:
                out.append(msg)
            continue
        if not isinstance(doc, dict) or not _is_pass(doc.get("result")):
            msg = f"step {step}: {label}: {doc.get('message') if isinstance(doc, dict) else '' or 'no result'}".strip()
            if msg not in out:
                out.append(msg)
        if isinstance(sdoc, dict):
            if _is_pass(sdoc.get("result")) and not _is_pass(doc.get("result")):
                msg = f"step {step}: {label}: summary JSON says pass but raw output failed"
                if msg not in out:
                    out.append(msg)
            if candidate and _commit_of(sdoc) and _commit_of(sdoc) != candidate:
                msg = f"step {step}: {label}: result is for another commit"
                if msg not in out:
                    out.append(msg)
    return out
def _print_errors(errors):
    for e in errors:
        print(e)
def selftest_command(argv):
    selectors = list(argv) or list(GATE_SELFTEST_CLASSES)
    root = pathlib.Path(__file__).resolve().parent.parent
    tests = root / "tools" / "tests" / "test_checks.py"
    if not tests.is_file():
        print(f"selftest: no {tests}", file=sys.stderr)
        return 1
    return subprocess.run([sys.executable, "-I", str(tests), *selectors], cwd=root).returncode

def outer_eval_lines(root, merged=None):
    return runpy.run_path(str(pathlib.Path(__file__).with_name("outer.py")))["eval_lines"](root, merged)
def main(argv=None):
    raw = list(sys.argv[1:] if argv is None else argv)
    if raw and raw[0] in ("nightly", "audit-merge", "audit-systems"):
        ga = _audit_mod()
        return ga.cli_command(raw[0], raw[1:]) if ga else 2
    if raw and raw[0] == "--selftest":
        return selftest_command(raw[1:])
    if raw and (raw[0] == "--stage" or raw[0] == "stage"):
        sp = argparse.ArgumentParser(description="批门九步核验")
        if raw[0] == "stage":
            sp.add_argument("stage", choices=STAGES_ORDER)
            args_in = raw[1:]
        else:
            sp.add_argument("--stage", required=True, choices=STAGES_ORDER)
            args_in = raw
        sp.add_argument("--root", default=".")
        sa = sp.parse_args(args_in)
        stage = getattr(sa, "stage", None)
        errors, report = stage_report(sa.root, stage)
        _print_errors(errors)
        return 1 if errors else 0
    parser = argparse.ArgumentParser(description="CI 结果核验与切换对照")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("jobs")
    p.add_argument("--ref", default=os.environ.get("GITHUB_REF"))
    p.add_argument("--root", default=".")
    p.add_argument("--ci", required=True)
    p.add_argument("--event", required=True)
    p.add_argument("--os", required=True)
    p.add_argument("--sha", required=True)
    p.add_argument("--results", required=True)
    p.add_argument("--expected")
    p.add_argument("--pure-test", action="store_true")
    p = sub.add_parser("routes")
    p.add_argument("--ref", default=os.environ.get("GITHUB_REF"))
    p.add_argument("--ci", required=True)
    p.add_argument("--event", required=True)
    p.add_argument("--os", required=True)
    p.add_argument("--vars", required=True)
    p = sub.add_parser("compare")
    p.add_argument("--reference", required=True)
    p.add_argument("--candidate", required=True)
    p = sub.add_parser("parity")
    p.add_argument("--hosted", required=True)
    p.add_argument("--private", required=True)
    p.add_argument("--sha", required=True)
    p.add_argument("--control", required=True)
    p = sub.add_parser("unchanged")
    p.add_argument("--ci", required=True)
    p.add_argument("--digest", required=True)
    p = sub.add_parser("main-proof")
    p.add_argument("--runs", required=True)
    p.add_argument("--commit", required=True)
    p = sub.add_parser("provenance")
    p.add_argument("--nightly", required=True)
    p.add_argument("--release", required=True)
    p = sub.add_parser("digest")
    p.add_argument("commit")
    p.add_argument("--root", default=".")
    p = sub.add_parser("release-check")
    p.add_argument("--tag", required=True)
    p.add_argument("--commit", required=True)
    p.add_argument("--root", default=".")
    p.add_argument("--repo")
    p = sub.add_parser("fetch-candidate")
    p.add_argument("--tag", required=True)
    p.add_argument("--commit", default="")
    p.add_argument("--root", default=".")
    p.add_argument("--repo")
    p = sub.add_parser("record")
    p.add_argument("--step", type=int, required=True)
    p.add_argument("--name", default="")
    p.add_argument("--dir", dest="stage_dir", default="")
    p.add_argument("--need", action="append", default=[])
    p.add_argument("--due-from", default="")
    p.add_argument("--not-run", action="store_true")
    p.add_argument("--authorized", choices=["true", "false"], default=None)
    p.add_argument("--disclosed", choices=["true", "false"], default=None)
    p.add_argument("--note", action="append", default=[])
    p.add_argument("--repeat", type=int, default=0)
    p.add_argument("--timeout", default="")
    p.add_argument("--last-segment", action="store_true")
    p.add_argument("--split", action="store_true")
    p.add_argument("--drill", action="store_true")
    p.add_argument("command", nargs=argparse.REMAINDER)
    p = sub.add_parser("artifact-id")
    p.add_argument("--stage", required=True)
    p.add_argument("--run", required=True)
    p.add_argument("--dir", default="")
    p.add_argument("--repo")
    p = sub.add_parser("session-record")
    p.add_argument("source")
    p.add_argument("--out", required=True)
    p = sub.add_parser("due-python")
    p.add_argument("--stage", required=True, choices=STAGES_ORDER)
    p.add_argument("--root", default=".")
    p = sub.add_parser("cheap-steps")
    p.add_argument("--stage", required=True, choices=STAGES_ORDER)
    p.add_argument("--root", default=".")
    a = parser.parse_args(argv)
    if a.cmd == "record":
        return record_command(a)
    if a.cmd == "artifact-id":
        return artifact_id_command(a)
    if a.cmd == "session-record":
        return session_record_command(a.source, a.out)
    if a.cmd == "due-python":
        return due_python_command(a)
    if a.cmd == "cheap-steps":
        errs = cheap_steps_errors(a.root, a.stage)
        _print_errors(errs)
        return 1 if errs else 0
    if a.cmd == "jobs":
        ci = pathlib.Path(a.ci).read_text(encoding="utf-8")
        results = json.loads(pathlib.Path(a.results).read_text(encoding="utf-8"))
        expected = json.loads(pathlib.Path(a.expected).read_text(encoding="utf-8")) if a.expected else None
        errors = check_jobs_run(ci, a.event, a.os == "true", a.sha, results, expected, a.pure_test, getattr(a, "ref", None))
        try:
            ev = outer_eval_lines(pathlib.Path(getattr(a, "root", ".")), None)
            if ev:
                print("\n".join(ev))
        except Exception as exc:
            errors.append(f"outer eval lines: {exc}")
    elif a.cmd == "routes":
        ci = pathlib.Path(a.ci).read_text(encoding="utf-8")
        variables = json.loads(pathlib.Path(a.vars).read_text(encoding="utf-8"))
        print(json.dumps(route_table(ci, a.event, a.os == "true", variables, ref=getattr(a, "ref", None)), ensure_ascii=False, indent=2))
        return 0
    elif a.cmd == "compare":
        ref = json.loads(pathlib.Path(a.reference).read_text(encoding="utf-8"))
        cand = json.loads(pathlib.Path(a.candidate).read_text(encoding="utf-8"))
        errors = compare_hosted(ref, cand)
    elif a.cmd == "parity":
        errors = ["还没接上真实记录，不许切机"]
    elif a.cmd == "unchanged":
        ci = pathlib.Path(a.ci).read_text(encoding="utf-8")
        errors = unchanged_errors(ci, a.digest)
    elif a.cmd == "main-proof":
        runs = json.loads(pathlib.Path(a.runs).read_text(encoding="utf-8"))
        errors = main_proof_errors(runs, a.commit)
    elif a.cmd == "digest":
        lines = digest_lines(a.root, a.commit)
        if lines is None:
            print(f"cannot read commit {a.commit}")
            return 1
        for line in lines:
            print(line)
        return 0
    elif a.cmd == "release-check":
        if a.repo:
            set_repo_override(a.repo)
        errors = release_errors(a.root, a.tag, a.commit, a.repo)
    elif a.cmd == "fetch-candidate":
        if a.repo:
            set_repo_override(a.repo)
        parsed = _parse_tag(a.tag)
        errors = []
        if parsed is None:
            errors.append(f"bad tag {a.tag}")
        else:
            stage = gate_stage_for_tag(a.tag)
            if stage is not None:
                cand, _ = _gate_candidate(a.root, stage)
                if cand:
                    ok_fetch, fetch_reason = _ensure_commit(a.root, a.repo or _repo_name(a.root), cand)
                    if not ok_fetch:
                        errors.append(f"cannot fetch candidate {cand}: {fetch_reason}")
        _print_errors(errors)
        return 1 if errors else 0
    else:
        nightly = pathlib.Path(a.nightly).read_text(encoding="utf-8")
        release = pathlib.Path(a.release).read_text(encoding="utf-8")
        errors = provenance_errors(nightly, release)
    _print_errors(errors)
    return 1 if errors else 0
if __name__ == "__main__":
    sys.exit(main())
