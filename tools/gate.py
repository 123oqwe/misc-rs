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
    python3 -I tools/gate.py release-check --tag TAG --commit SHA [--root DIR] [--repo OWNER/REPO]
    python3 -I tools/gate.py fetch-candidate --tag TAG [--root DIR] [--repo OWNER/REPO]

前几条只读文件；--stage、release-check 和 fetch-candidate 会调用 gh 接口核对
产物、夜间结果、验收 issue 和台架状态，--stage 全过时写出 docs/gates/<批>.md。
"""
import argparse
import collections
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
import tomllib

PACKAGES = ("agent-cli", "agent-std", "agent-runtime")
BIG = {"offline", "clippy", "mutants", "test ubuntu-24.04"}
SMALL = {"fmt", "deny", "rails", "docs", "plan", "model", "changes", "cubic-review", "task-branch"}
MAC, WIN = "test macos-15", "test windows-2025"
SKIP_PARITY = {"task-branch", "cubic-review", "mutants"}
JOBS_PARITY = BIG | SMALL | {MAC, WIN}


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
    required = {"fmt", "clippy", "deny", "rails", "docs", "plan", "task-branch", "model",
                "offline", "changes", "test", "test-macos", "test-windows", "cubic-review"}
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


def route_table(ci_text, event, os_true, variables):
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
        already = any(x.get("head") == head and x.get("label") == fallback
                      and x.get("status") in ("queued", "in_progress", "completed") for x in runs)
        if not already:
            actions.append({"action": "rerun", "run": r["id"], "head": head, "expect_label": fallback})
    return actions


def check_jobs_run(ci_text, event, os_true, sha, results, expected=None, pure_test=False):
    errors = []
    table = route_table(ci_text, event, os_true, {})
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
        system = {"test ubuntu-24.04": "linux", "test macos-15": "macos",
                  "test windows-2025": "windows"}.get(name)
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
    pattern = re.compile(
        r"^(?: {6}- run:| {8}run:)\s*" + re.escape(needle) +
        r"(?:\s+--locked)?(?:\s+--no-tests=fail)?\s*$")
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
        if (job.get("run_id") != run.get("id") or job.get("run_attempt") != run.get("run_attempt")
                or job.get("head_sha") != ref or job.get("status") != "completed"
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
UX_BY_STAGE = {
    "0": [],
    "1": ["UX01", "UX02", "UX03", "UX07"],
    "2A": ["UX01", "UX02", "UX03", "UX05", "UX07"],
    "2B": ["UX01", "UX02", "UX03", "UX04", "UX05", "UX07"],
    "3": ["UX01", "UX02", "UX03", "UX04", "UX05", "UX07"],
    "4": ["UX01", "UX02", "UX03", "UX04", "UX05", "UX06", "UX07"],
    "A": ["UX01", "UX02", "UX03", "UX04", "UX05", "UX06", "UX07", "UX08"],
    "B": ["UX01", "UX02", "UX03", "UX04", "UX05", "UX06", "UX07", "UX08"],
}
J_DUE_COUNTS = {"0": 0, "1": 3, "2A": 6, "2B": 12, "3": 14, "4": 15, "A": 16, "B": 16}
PROGRESSIVE_ROWS = [
    ("test_pg01_base", "1", "X34", "scenarios", "linux", "clean cached"),
    ("test_pg01_catalog", "2A", "X41", "scenarios", "linux", "A B C D"),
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
STAGE_FILES = {
    2: ["drill.json"],
    3: ["usability.json"],
    4: ["audit.json"],
    5: ["coverage.json"],
    6: ["mutants.json"],
    7: ["perf.json"],
}
RESULT_LABELS = {
    "drill.json": "drill",
    "usability.json": "usability",
    "audit.json": "audit",
    "daily.json": "daily",
    "coverage.json": "coverage",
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

STAGE_RANK = {"0": 0, "1": 1, "2A": 2, "2B": 3, "3": 4, "4": 5, "5": 6, "A": 6, "B": 6}
GATE_STAGE_BY_VERSION = {
    (0, 2): "1",
    (0, 3): "2B",
    (0, 4): "3",
    (0, 5): "4",
    (1, 0): "A",
}


def _stage_index(stage):
    return STAGES_ORDER.index(stage) if stage in STAGES_ORDER else -1


def _due(stage, first):
    a, b = _stage_index(stage), _stage_index(first)
    return a >= 0 and b >= 0 and a >= b


def _load_result(path):
    try:
        text = pathlib.Path(path).read_text(encoding="utf-8")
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


def _artifact_id(root, stage_dir, filename, doc):
    data = None
    mapping = stage_dir / "artifacts.json"
    if mapping.is_file():
        try:
            data = json.loads(mapping.read_text(encoding="utf-8"))
        except ValueError:
            data = None
    value = None
    if isinstance(data, dict):
        value = data.get(filename) or data.get(pathlib.Path(filename).stem)
    if value is None and isinstance(doc, dict):
        value = doc.get("artifact") or doc.get("artifact_id")
    if value is None:
        side = stage_dir / (filename + ".artifact")
        if side.is_file():
            value = side.read_text(encoding="utf-8").strip()
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return str(value)


def _step_for_name(name):
    base = pathlib.Path(name).name
    if base in ("linux.json", "macos.json", "windows.json"):
        return 1
    if base == "drill.json":
        return 2
    if base == "usability.json":
        return 3
    if base == "audit.json":
        return 4
    if base == "daily.json":
        return 3
    if base == "coverage.json":
        return 5
    if base == "mutants.json":
        return 6
    if base == "perf.json":
        return 7
    if base.startswith("finish-") or base == "judge-all.json" or base == "jobs.json":
        return 9
    return 9


def _parse_review(text, path):
    doc = {"path": path, "text": text, "commit": "", "round": None, "token": "", "issue": None, "result": ""}
    m = re.search(r"(?m)^\s*Commit\s*:\s*([0-9a-fA-F]{7,40})\s*$", text)
    if m:
        doc["commit"] = m.group(1).strip()
    m = re.search(r"(?m)^\s*Round\s*:\s*(\d+)\s*$", text)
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
            info = {"number": item.get("number"), "body": body, "state": item.get("state"), "round": None,
                    "token": "", "commit": "", "batch": "", "author": ""}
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


def _issue_info(root, stage, candidate):
    info, _ = _issue_lookup(root, stage, candidate)
    return info


def _sections_ok(text):
    lines = text.splitlines()
    headings = []
    for i, line in enumerate(lines):
        m = re.match(r"^(#{1,6})\s*(.*)$", line)
        if m:
            headings.append((i, len(m.group(1)), m.group(2)))
    wanted = [
        ("总体通读", r"总体通读", False),
        ("状态机", r"状态机", True),
        ("管得太死的", r"管得太死", False),
        ("证据与未运行项", r"证据与未运行项", False),
    ]
    checks = {name: False for name, _, _ in wanted}
    card_sets = {}
    for name, pattern, need_cards in wanted:
        for idx, (line_no, level, title) in enumerate(headings):
            if not re.search(pattern, title):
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
            if not re.search(r"(?m)\bSession\s*:\s*\S+", body):
                continue
            if not re.search(r"(?m)\bModel\s*:\s*\S+", body):
                continue
            cm = re.search(r"(?m)\bCards\s*:\s*(.+)$", body)
            cards = set(re.findall(r"\bP1\d*-[A-Z]\d+\b", cm.group(1))) if cm else set()
            if need_cards:
                if not cards:
                    continue
                card_sets[name] = cards
            else:
                card_sets.setdefault(name, set()).update(cards)
            checks[name] = True
            break
    if checks.get("状态机") and "状态机" in card_sets:
        other = set()
        for name, cards in card_sets.items():
            if name != "状态机":
                other |= cards
        if not other.issubset(card_sets["状态机"]):
            checks["状态机"] = False
    return checks


def _jobs_due(stage):
    due = []
    n = J_DUE_COUNTS.get(stage, 0)
    for i in range(1, n + 1):
        due.append(("J%02d" % i, "job"))
    if _due(stage, "2B"):
        for i in range(1, 9):
            due.append(("CA%02d" % i, "job"))
    return due


def _progressive_due(stage):
    wanted = []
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


def _validate_jobs(jobs_doc, stage, candidate):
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
        for field, val, allowed in (
            ("commit", _commit_of(row) or str(row.get("commit") or ""), {candidate} if candidate else set()),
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
    for want_id, kind in _jobs_due(stage):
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
    wanted = _progressive_due(stage)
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
        to_rank = STAGE_RANK.get(str(to), 6) if to is not None else 6
        if frm <= current <= to_rank:
            required.append(name)
    return {"regression": reg_count}, required


def _validate_judge(doc, stage, candidate, label, root=None):
    errors = []
    if not isinstance(doc, dict):
        return [f"{label}: no result"]
    jc = _commit_of(doc)
    if candidate and jc != candidate:
        errors.append(f"{label}: result is for another commit")
    if doc.get("result") is not None and not _is_pass(doc.get("result")):
        errors.append(f"{label}: {doc.get('message') or doc.get('result')}")
    if doc.get("stage") and str(doc.get("stage")) != stage:
        errors.append(f"{label}: result is for another batch")
    if not str(doc.get("package") or "").strip():
        errors.append(f"{label}: missing package")
    if not str(doc.get("criteria") or "").strip():
        errors.append(f"{label}: missing criteria")
    suites = doc.get("suites")
    if not isinstance(suites, dict):
        suites = {}
    finish_key = f"finish-{stage}"
    finish = suites.get(finish_key)
    if finish is None:
        errors.append(f"{label}: {finish_key}: no result")
    else:
        runs = finish.get("runs") if isinstance(finish, dict) else finish
        if not isinstance(runs, list) or len(runs) == 0:
            errors.append(f"{label}: {finish_key}: 0 runs")
        elif len(runs) != 3 or not all(_is_pass(x) for x in runs):
            errors.append(f"{label}: {finish_key}: runs did not all pass")
    reg = suites.get("regression")
    counts, required = _judge_due(root, stage)
    expected_n = counts.get("regression", 32)
    if reg is None:
        errors.append(f"{label}: regression: no result")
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
                    if not entry or entry.get("authorized") is not False or not entry.get("disclosed"):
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
                elif (str(status).strip().lower() in ("not run", "not_run", "missing")
                      and v.get("authorized") is False and v.get("disclosed") is True):
                    continue
                else:
                    errors.append(f"{label}: {k}: {v.get('message') or status}")
            else:
                if not _is_pass(v):
                    errors.append(f"{label}: {k}: {v or 'no result'}")
    return errors


def _due_scenes(root, stage):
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
    cards = {}
    tasks_dir = pathlib.Path(root) / "docs" / "tasks"
    for card_file in sorted(tasks_dir.glob("*.json")):
        try:
            card_doc = json.loads(card_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for card in card_doc.get("tasks", []) if isinstance(card_doc, dict) else []:
            if isinstance(card, dict) and card.get("id"):
                cards[str(card["id"])] = card

    def stage_rank(value):
        text = str(value or "")
        if text == "5":
            return 6
        return STAGE_RANK.get(text)

    result = {sysname: [] for sysname in ("linux", "macos", "windows")}
    for item in scenes:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        batch_rank = stage_rank(item.get("batch"))
        if batch_rank is None or batch_rank > current:
            continue
        cases = item.get("cases") or []
        for sysname in ("linux", "macos", "windows"):
            due_cases = []
            for case in cases:
                if not isinstance(case, str):
                    continue
                card_id, _sep, fn = case.partition("/")
                card = cards.get(card_id) or {}
                card_rank = stage_rank(card.get("stage") or "1")
                if card_rank is not None and card_rank > current:
                    continue
                card_case = next((c for c in card.get("cases", []) if isinstance(c, dict)
                                  and c.get("name") == fn), {})
                oses = card_case.get("os") or card.get("os") or ["linux", "macos", "windows"]
                if sysname in oses:
                    due_cases.append(case)
            if due_cases:
                result[sysname].append(str(item["id"]))
    return result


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
        for path in sorted(stage_dir.glob("*")):
            if path.is_file() and path.suffix in (".json", ".txt"):
                doc, _ = _load_result(path)
                if doc and _commit_of(doc):
                    candidate = _commit_of(doc)
                    break

    due_scenes = _due_scenes(root, stage)
    for sysname in ("linux", "macos", "windows"):
        path = stage_dir / f"{sysname}.json"
        doc, text = loaded.get(path.name, _load_result(path))
        if not path.is_file() or not text.strip() or doc is None:
            add(1, f"{sysname}: no result")
            continue
        commit = _commit_of(doc)
        if not commit or (candidate and commit != candidate):
            add(1, f"{sysname}: result is for another commit")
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
        doc, text = _load_result(path)
        loaded[filename] = (doc, text)
        if not path.is_file() or not text.strip() or doc is None:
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
                daily_doc, daily_text = _load_result(daily_path)
                if not daily_path.is_file() or not daily_text.strip() or daily_doc is None:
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
            for doc, name in zip(docs, names):
                if doc is None:
                    continue
                label = RESULT_LABELS.get(name, pathlib.Path(name).stem)
                if "result" not in doc or not _is_pass(doc.get("result")):
                    add(4, str(doc.get("message") or doc.get("result") or f"{label}: result: no result"))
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
                if "faults" not in doc or not _is_pass(doc.get("faults")):
                    add(4, f"faults: {doc.get('faults') if 'faults' in doc else 'no result'}")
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
                    for item in doc.get("survivors"):
                        if isinstance(item, dict):
                            sid = item.get("id") or item.get("file") or "survivor"
                            if not str(item.get("conclusion") or item.get("reason") or "").strip():
                                add(6, f"{sid}: no conclusion")
                        else:
                            add(6, f"{item}: no conclusion")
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
                if slowdown > 20 and (not reason or hard_bad):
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
    if jobs_path.is_file():
        jobs_doc, _ = _load_result(jobs_path)
        loaded["jobs.json"] = (jobs_doc, "")
        if jobs_doc is None:
            add(9, "jobs: no result")
    elif isinstance(judge_doc, dict) and isinstance(judge_doc.get("jobs"), list):
        jobs_doc = {"commit": candidate, "package": judge_doc.get("package") or "pkg",
                    "criteria": judge_doc.get("criteria") or "criteria",
                    "jobs": judge_doc.get("jobs")}
    if jobs_doc is not None:
        jerrs, due_lines, pending_lines, pkg, crit = _validate_jobs(jobs_doc, stage, candidate)
        for e in jerrs:
            add(9, e)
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
    mapping = None
    if artifacts_map.is_file():
        try:
            mapping = json.loads(artifacts_map.read_text(encoding="utf-8"))
        except ValueError:
            add(0, "artifacts.json: invalid JSON")
        if mapping is not None and not isinstance(mapping, dict):
            add(0, "artifacts.json: not an object")
            mapping = None
    seen_ids = set()
    zip_cache = {}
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

    result_names = set(loaded) | {
        "linux.json", "macos.json", "windows.json", "drill.json", "usability.json",
        "audit.json", "coverage.json", "mutants.json", "perf.json",
        "judge-all.json", "jobs.json", finish_name,
    }
    for path in sorted(stage_dir.glob("*")):
        if path.is_file() and path.suffix == ".json" and path.name != "artifacts.json":
            result_names.add(path.name)
    for name in sorted(result_names):
        if name == "candidate.json":
            continue
        path = stage_dir / name
        if not path.is_file():
            continue
        doc, _ = loaded.get(name, _load_result(path))
        aid = _artifact_id(root, stage_dir, path.name, doc)
        if aid is None:
            add(_step_for_name(name), f"{name}: no artifact id")
            continue
        if not repo:
            add(_step_for_name(name), f"artifact {aid}: repository is not configured")
            continue
        if aid in seen_ids:
            add(_step_for_name(name), f"artifact {aid}: duplicate artifact id")
        seen_ids.add(aid)
        art, err = _gh_api_result(root, f"actions/artifacts/{aid}")
        if err or not isinstance(art, dict) or not art:
            add(_step_for_name(name), f"artifact {aid}: query failed" + (f": {err}" if err else ""))
            continue
        art_name = str(art.get("name") or "")
        if not art_name:
            add(_step_for_name(name), f"artifact {aid}: missing name")
        elif art_name != expected_artifact_name:
            add(_step_for_name(name), f"artifact {aid}: wrong artifact {art_name}")
        wr = art.get("workflow_run") if isinstance(art.get("workflow_run"), dict) else {}
        path_field = str(wr.get("path") or art.get("workflow") or "")
        if path_field and not path_field.endswith("manual.yml"):
            add(_step_for_name(name), f"artifact {aid}: wrong workflow")
        run_commit = str(wr.get("head_sha") or art.get("head_sha") or art.get("commit") or "")
        if not run_commit:
            add(_step_for_name(name), f"artifact {aid}: missing commit")
        elif candidate and run_commit != candidate:
            add(_step_for_name(name), f"artifact {aid} ran on another commit")
        doc_run = str(doc.get("run") or "") if isinstance(doc, dict) else ""
        art_run = str(wr.get("id") or art.get("run_id") or "")
        if doc_run and art_run and doc_run != art_run:
            add(_step_for_name(name), f"artifact {aid}: from another run")
        digest = str(art.get("digest") or "")
        if not digest:
            add(_step_for_name(name), f"artifact {aid}: missing digest")
            continue
        hexd = digest.split(":", 1)[1] if digest.startswith("sha256:") else digest
        local = hashlib.sha256(path.read_bytes()).hexdigest()
        if local == hexd:
            continue
        zdata, zerr = artifact_zip(aid)
        ok = False
        if zdata is not None and hashlib.sha256(zdata).hexdigest() == hexd:
            try:
                import io
                import zipfile
                with zipfile.ZipFile(io.BytesIO(zdata)) as zf:
                    for member in zf.namelist():
                        base = member.replace("\\", "/").rsplit("/", 1)[-1]
                        if base != path.name and not member.endswith("/" + path.name) and member != path.name:
                            continue
                        content = zf.read(member)
                        if hashlib.sha256(content).hexdigest() == local:
                            ok = True
                            break
            except Exception:
                ok = False
        if not ok:
            add(_step_for_name(name), f"{path.name} does not match artifact {aid}")

    if repo:
        nq = "actions/workflows/nightly.yml/runs?per_page=100"
        data, nerr = _gh_api_result(root, nq)
        if nerr:
            add(1, f"nightly: query failed: {nerr}")
        elif not isinstance(data, dict) or not isinstance(data.get("workflow_runs"), list) or not data.get("workflow_runs"):
            add(1, "nightly: no result")
        else:
            runs = [r for r in data["workflow_runs"] if isinstance(r, dict)]

            def completed_of(items):
                out = []
                for r in items:
                    status = str(r.get("status") or "completed").strip().lower()
                    conclusion = str(r.get("conclusion") or "").strip()
                    if status == "completed" and conclusion:
                        out.append(r)
                out.sort(key=lambda r: str(r.get("updated_at") or r.get("created_at") or ""), reverse=True)
                return out

            def report_latest_red(first, prefix=""):
                concl = str(first.get("conclusion") or "").strip().lower()
                if concl != "success":
                    sha = str(first.get("head_sha") or candidate)
                    add(1, f"nightly is red since {sha[:7]}")

            main_runs = [r for r in runs if str(r.get("branch") or r.get("head_branch") or "main") == "main"]
            candidate_runs = [r for r in runs if candidate and str(r.get("head_sha") or "") == candidate]
            if not main_runs:
                main_runs = candidate_runs or runs
            main_completed = completed_of(main_runs)
            cand_completed = completed_of(candidate_runs) if candidate_runs else []
            if main_completed:
                report_latest_red(main_completed[0])
            if cand_completed:
                report_latest_red(cand_completed[0])
            if not main_completed and not cand_completed:
                if candidate and candidate_runs:
                    add(1, "nightly: no completed run on this commit")
                elif candidate and not candidate_runs and not main_completed:
                    add(1, "nightly: no result")
                elif candidate:
                    add(1, "nightly: no result on this commit")

    reviews = []
    if docs_dir.is_dir():
        for path in sorted(docs_dir.glob(f"{stage}-review-*.md")):
            text = path.read_text(encoding="utf-8")
            reviews.append(_parse_review(text, path))
    review_errors = []
    if not reviews:
        review_errors.append(f"no acceptance for batch {stage}")
    else:
        issue, issue_err = _issue_lookup(root, stage, candidate)
        if issue_err:
            review_errors.append(issue_err)
        expected_round = issue.get("round") if isinstance(issue, dict) else None
        expected_token = issue.get("token") if isinstance(issue, dict) else ""
        if issue is None and not issue_err:
            review_errors.append(f"no acceptance issue for batch {stage}")
        elif isinstance(issue, dict):
            if expected_round is None:
                review_errors.append("acceptance issue has no round")
            if not expected_token:
                review_errors.append("acceptance issue has no token")
        if expected_round is None and expected_token == "":
            rounds = [r["round"] for r in reviews if r["round"] is not None]
            expected_round = max(rounds) if rounds else None
        cand_reviews = [r for r in reviews if r["commit"] and candidate and r["commit"] == candidate]
        if not cand_reviews:
            review_errors.append("acceptance is for another commit")
        else:
            current = []
            for r in cand_reviews:
                if expected_round is not None and r["round"] is not None and r["round"] != expected_round:
                    continue
                if expected_token and (not r["token"] or r["token"] != expected_token):
                    review_errors.append("token does not match the issue")
                    continue
                current.append(r)
            if not current:
                if not review_errors:
                    review_errors.append(f"no acceptance for batch {stage}")
            else:
                verdicts = {r["result"] for r in current if r["result"]}
                if len(current) > 1 and (len(verdicts) > 1 or "fix-first" in verdicts):
                    review_errors.append("two verdicts for one commit: the worst counts")
                elif any(r["result"] == "fix-first" or r["result"] not in ("pass",) for r in current):
                    review_errors.append("acceptance says fix-first")
                else:
                    for r in current:
                        checks = _sections_ok(r["text"])
                        for name, ok in checks.items():
                            if not ok:
                                add(8, f"{name}: no result")
    for msg in review_errors:
        add(10, msg)

    real_line = "real models: not run"
    real_checked = False
    for real_name in ("real.json", "real.jsonl", "real.txt"):
        rpath = stage_dir / real_name
        if not rpath.is_file():
            continue
        text = rpath.read_text(encoding="utf-8")
        doc = None
        try:
            parsed = json.loads(text)
            if isinstance(parsed, dict):
                doc = parsed
        except ValueError:
            doc = None
        commits = set(re.findall(r"(?mi)^\s*\"?(?:commit|Commit)\"?\s*[:=]\s*\"?([0-9a-fA-F]{7,40})\b", text))
        if doc is not None:
            c = _commit_of(doc)
            if c:
                commits.add(c)
        if not commits:
            add(9, "real models: missing commit")
        for c in commits:
            if candidate and c != candidate:
                add(9, "real models: result is for another commit")
        statuses = []
        if doc is not None:
            for key in ("result", "status"):
                if key in doc:
                    statuses.append(str(doc.get(key)).strip().lower())
            for key in ("runs", "results"):
                val = doc.get(key)
                if isinstance(val, list):
                    for item in val:
                        if isinstance(item, dict):
                            statuses.append(str(item.get("status", item.get("result", ""))).strip().lower())
                        else:
                            statuses.append(str(item).strip().lower())
        else:
            for line in text.splitlines():
                if not line.strip():
                    continue
                try:
                    item = json.loads(line)
                except ValueError:
                    item = None
                if isinstance(item, dict):
                    for key in ("result", "status"):
                        if key in item:
                            statuses.append(str(item.get(key)).strip().lower())
                    lc = _commit_of(item)
                    if lc and candidate and lc != candidate:
                        add(9, "real models: result is for another commit")
                    continue
                m = re.search(r"(?i)\b(?:result|status)\s*[:=]\s*(\S+)", line)
                if m:
                    statuses.append(m.group(1).strip().lower())
        if not statuses:
            add(9, "real models: missing result")
        elif any(s in ("fail", "failed", "failure", "error") or (s and s not in ("pass", "passed", "ok", "success", "not run", "not_run", "missing", "notrun") and "not run" not in s) for s in statuses):
            add(9, "real models: failed")
            real_line = "real models: fail"
        elif all(s in ("not run", "not_run", "missing", "notrun") or "not run" in s for s in statuses):
            real_line = "real models: not run"
        elif all(s in ("pass", "passed", "ok", "success") for s in statuses):
            real_line = "real models: pass"
        else:
            add(9, "real models: failed")
            real_line = "real models: fail"
        real_checked = True
        break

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
    lines = [
        "Result: pass",
        f"Commit: {candidate}",
        f"Candidate: {candidate}",
        f"Batch: {stage}",
        f"Package: {pkg}",
        f"Criteria: {crit}",
    ]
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
            if not path.is_file():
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
        lines.append(
            f"due: commit={_commit_of(row) or candidate} package={row.get('package') or pkg} "
            f"criteria={row.get('criteria') or crit} step={row.get('step') or '9'} id={jid} status=pass"
        )
    seen_pending = set()
    for jid, row in pending_lines:
        if jid in seen_pending:
            continue
        seen_pending.add(jid)
        lines.append(
            f"pending: commit={_commit_of(row) or candidate} package={row.get('package') or pkg} "
            f"criteria={row.get('criteria') or crit} step={row.get('step') or '9'} id={jid} status=not run"
        )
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
    if not sha or _has_commit(root, sha):
        return True
    _git(root, "fetch", "--no-tags", "origin", sha, timeout=120)
    if _has_commit(root, sha):
        return True
    _git(root, "fetch", "--no-tags", "origin", "+refs/heads/*:refs/remotes/origin/*", timeout=120)
    if _has_commit(root, sha):
        return True
    if repo:
        data = _gh_api(root, f"commits/{sha}/pulls")
        if isinstance(data, list):
            for pr in data:
                if not isinstance(pr, dict) or not pr.get("number"):
                    continue
                _git(root, "fetch", "--no-tags", "origin", f"pull/{pr['number']}/head", timeout=120)
                if _has_commit(root, sha):
                    return True
    return False


def _gate_candidate(root, stage):
    gate_doc = pathlib.Path(root) / "docs" / "gates" / f"{stage}.md"
    if not gate_doc.is_file():
        return None, None
    text = gate_doc.read_text(encoding="utf-8")
    cand = ""
    for pattern in (r"(?m)^\s*Candidate\s*:\s*([0-9a-fA-F]{7,40})\s*$",
                    r"(?m)^\s*Commit\s*:\s*([0-9a-fA-F]{7,40})\s*$"):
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


def release_errors(root, tag, commit, repo=None):
    root = pathlib.Path(root)
    repo = repo or _repo_name(root)
    errors = []
    m = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)(?:-.*)?", tag or "")
    if not m:
        return [f"bad tag {tag}"]
    major, minor, patch = (int(x) for x in m.groups())
    version = f"{major}.{minor}.{patch}"
    if patch > 0:
        branch = f"release/{major}.{minor}"
        on_branch = _branch_contains(root, repo, branch, commit)
        on_main = _branch_contains(root, repo, "main", commit)
        if not on_branch or on_main:
            errors.append(f"{version} must come from {branch}: main already has half of the next version")
    stage = GATE_STAGE_BY_VERSION.get((major, minor))
    if stage is None:
        if (major, minor) == (0, 1):
            return errors
        errors.append(f"unknown version {version}: no batch gate mapping")
        return errors
    gate_doc = root / "docs" / "gates" / f"{stage}.md"
    if not gate_doc.is_file():
        errors.append(f"no docs/gates/{stage}.md")
        return errors
    text = gate_doc.read_text(encoding="utf-8")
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
    step_lines = re.findall(r"(?m)^\s*step\s+(\d+)\s*:", text)
    for i in range(1, 11):
        if str(i) not in step_lines:
            errors.append(f"docs/gates/{stage}.md: step {i}: no result")
    if patch == 0:
        _ensure_commit(root, repo, cand)
        before = tree_digest(root, cand)
        after = tree_digest(root, commit)
        if before is None or after is None:
            errors.append(f"cannot compare {cand} with {commit}")
        else:
            changed = sorted(set(before) ^ set(after) | {p for p in set(before) & set(after) if before[p] != after[p]})
            for path in changed:
                errors.append(f"changed after the gate: {path}")
    reviews = sorted((root / "docs" / "gates").glob(f"{stage}-review-*.md"))
    parsed = [_parse_review(p.read_text(encoding="utf-8"), p) for p in reviews]
    if not parsed:
        errors.append("no acceptance for this commit")
    else:
        issue, issue_err = _issue_lookup(root, stage, cand)
        if issue_err:
            errors.append(issue_err)
        elif issue is None:
            errors.append("no acceptance for this commit")
        else:
            exp_round = issue.get("round")
            exp_token = str(issue.get("token") or "")
            if exp_round is None:
                errors.append("acceptance issue has no round")
            if not exp_token:
                errors.append("acceptance issue has no token")
            if exp_round is not None and exp_token:
                cand_reviews = [r for r in parsed if r["commit"] and r["commit"] == cand and r["round"] == exp_round]
                if not cand_reviews:
                    errors.append("no acceptance for this commit")
                else:
                    filtered = [r for r in cand_reviews if r["token"] == exp_token]
                    if len(filtered) != len(cand_reviews):
                        errors.append("token does not match the issue")
                    elif not filtered:
                        errors.append("no acceptance for this commit")
                    else:
                        results = [r["result"] for r in filtered]
                        if len(filtered) > 1 and (len(set(results)) > 1 or "fix-first" in results):
                            errors.append("two verdicts for one commit: the worst counts")
                        elif any(r != "pass" for r in results):
                            if "fix-first" in results:
                                errors.append("no acceptance for this commit")
                            else:
                                errors.append(f"acceptance says {[r for r in results if r != 'pass'][0] or 'missing'}")
                        else:
                            for r in filtered:
                                checks = _sections_ok(r["text"])
                                if not all(checks.values()):
                                    errors.append("no acceptance for this commit")
                                    break
    _real_clock_ok(root, commit, cand, version, patch, major, minor, errors)
    return errors


def _print_errors(errors):
    for e in errors:
        print(e)


def main(argv=None):
    raw = list(sys.argv[1:] if argv is None else argv)
    if raw and ("--stage" in raw or raw[0] == "stage"):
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
    p.add_argument("--ci", required=True)
    p.add_argument("--event", required=True)
    p.add_argument("--os", required=True)
    p.add_argument("--sha", required=True)
    p.add_argument("--results", required=True)
    p.add_argument("--expected")
    p.add_argument("--pure-test", action="store_true")
    p = sub.add_parser("routes")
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
    a = parser.parse_args(argv)
    if a.cmd == "jobs":
        ci = pathlib.Path(a.ci).read_text(encoding="utf-8")
        results = json.loads(pathlib.Path(a.results).read_text(encoding="utf-8"))
        expected = json.loads(pathlib.Path(a.expected).read_text(encoding="utf-8")) if a.expected else None
        errors = check_jobs_run(ci, a.event, a.os == "true", a.sha, results, expected, a.pure_test)
    elif a.cmd == "routes":
        ci = pathlib.Path(a.ci).read_text(encoding="utf-8")
        variables = json.loads(pathlib.Path(a.vars).read_text(encoding="utf-8"))
        print(json.dumps(route_table(ci, a.event, a.os == "true", variables), ensure_ascii=False, indent=2))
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
        m = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)(?:-.*)?", a.tag or "")
        errors = []
        if not m:
            errors.append(f"bad tag {a.tag}")
        else:
            stage = GATE_STAGE_BY_VERSION.get((int(m.group(1)), int(m.group(2))))
            if stage is not None:
                cand, _ = _gate_candidate(a.root, stage)
                if cand and not _ensure_commit(a.root, a.repo or _repo_name(a.root), cand):
                    errors.append(f"cannot fetch candidate {cand}")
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
