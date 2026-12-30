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
    return out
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
    errors = []
    table = route_table(ci_text, event, os_true, {}, ref=ref)
    if results.get("sha") != sha:
        errors.append("results: 提交号与要核的提交不同")
    attempt = results.get("run_attempt", 1)
    got = results.get("jobs", {})
    all_os = ["linux", "macos", "windows"]
    for name, info in sorted(table.items()):
        entry = got.get(name)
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
        if re.search(r"vars\.[A-Z0-9_]*RUNNER\b", text):
            errors.append(f"{label}: 读了执行机变量")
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
                if any(re.match(r"^\s*(?:-\s+)?if:", l) for l in step):
                    errors.append(f"nightly.yml: {key} 的全套测试步骤带了 if: 只在一个系统上跑")
                    continue
                if any("OA_SUITE_RED=yes" in l for l in step):
                    guard = next((st for st in steps[si + 1:] if any('[ "${OA_SUITE_RED:-no}" = no ]' in l for l in st)), None)
                    if guard is None or any(re.match(r"^\s*(?:-\s+)?(?:if:|continue-on-error:\s*true)", l) for l in guard):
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
    if run.get("repository", {}).get("full_name") != "123oqwe/openagent":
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
    names = {j.get("name") for j in jobs}
    if names != JOBS_PARITY:
        errors.append("jobs.json: 作业名单不对")
    if len({j.get("id") for j in jobs}) != len(jobs):
        errors.append("jobs.json: 作业编号重复")
    observed = {}
    for job in jobs:
        name = job.get("name")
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

from gate_plan import JUDGE_V1_SAMPLE, _BOOTSTRAP_CACHE, _REPO_OVERRIDE, _artifact_id, _bootstrap_module, _ca_manifest, _commit_of, _due, _due_scenes, _field_valid, _fn_matches, _gh, _gh_api, _gh_api_result, _gh_bytes, _is_pass, _issue_lookup, _items_of, _jobs_due, _judge_due, _load_artifacts_mapping, _load_result, _meta_common, _meta_json_text, _meta_load, _meta_raw_text, _model_recorded, _normalize_model, _parse_review, _parse_slowdown, _prog_matches, _progressive_due, _read_acceptance, _repo_name, _review_file_errors, _section_value, _sections_ok, _session_record_for, _stage_index, _stage_review_cards, _step_for_name, _task_cards, _validate_jobs, _validate_jobs_rows, _validate_judge, gate_stage_for_tag, job_manifest, progressive_manifest, report_step_errors, set_repo_override
from gate_steps1 import _ca_marker_states, _entries_state, _ev_step1, _ev_step2, _ev_step3, _ev_step4, _ev_step5, _ev_step6, _ev_step7, _parse_test_log, _parse_test_log_entries, _progressive_raw_states, _raw_stage_evidence, _raw_text_status, _scene_due_cases
from gate_steps2 import _disclosed_suites, _ev_pending_gate, _ev_step9, _mutant_critical, _mutant_verdict_errors, _no_mutants_messages, _not_run_disclosure, _parse_finish_runs, _raw_row_passed, _verdicts_doc, _verdicts_entries, _verdicts_map, fin_run_pass
from gate_result import DRILL_FILES, _accepted_status, _branch_contains, _ensure_commit, _expected_gate_app, _gate_candidate, _git, _git_text, _has_commit, _real_clock_ok, _stage_report_tail, _stage_result_errors, digest_lines, gate_passed_errors, packaged_paths, release_errors, stage_report, tree_digest
from gate_cli import _expand_tokens, _last_nightly_segment, _parse_duration_seconds, _print_errors, _record_not_run, _record_note_value, _record_notes, _run_recorded, _utc_now, artifact_id_command, cheap_steps_errors, due_python_command, main, outer_eval_lines, record_command, selftest_command, session_record_command
