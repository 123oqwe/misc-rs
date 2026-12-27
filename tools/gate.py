#!/usr/bin/env python3
"""CI 结果核验、执行机路由和切换对照（归 P1-X45，X49 复用）。

用法（都只读文件，不连网）:
    python3 -I tools/gate.py jobs --ci CI --event EVENT --os true|false --sha SHA --results FILE [--expected FILE]
    python3 -I tools/gate.py routes --ci CI --event EVENT --os true|false --vars FILE
    python3 -I tools/gate.py compare --reference FILE --candidate FILE
    python3 -I tools/gate.py parity --hosted DIR --private DIR --sha SHA --control SHA
    python3 -I tools/gate.py unchanged --ci CI --digest SHA256
"""
import argparse
import collections
import hashlib
import json
import pathlib
import re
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
    jobs_idx = next((i for i, line in enumerate(lines) if line == "jobs:"), None)
    if jobs_idx is None:
        return [], []
    prefix = lines[: jobs_idx + 1]
    blocks = []
    cur = None
    for line in lines[jobs_idx + 1 :]:
        m = re.match(r"^  ([a-z0-9-]+):\s*$", line)
        if m:
            if cur is not None:
                blocks.append(cur)
            cur = [m.group(1), [line]]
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
        m = re.match(r"^  ([a-z0-9-]+):\s*$", line)
        if m:
            skip = m.group(1) == "mutants"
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
    for line in lines:
        if re.match(r"^      - ", line):
            if cur is not None:
                steps.append(cur)
            cur = [line]
        elif cur is not None:
            cur.append(line)
    if cur is not None:
        steps.append(cur)
    return steps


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


def provenance_errors(nightly_text, release_text):
    errors = []
    for label, text in (("nightly.yml", nightly_text), ("release.yml", release_text)):
        if re.search(r"vars\.[A-Z0-9_]*RUNNER\b", text):
            errors.append(f"{label}: 读了执行机变量")
    _, blocks = _nightly_jobs(nightly_text)
    suite_jobs = [(k, "\n".join(v)) for k, v in blocks if "cargo nextest run --workspace --all-targets" in "\n".join(v)]
    if not suite_jobs:
        errors.append("nightly.yml: 缺三系统全套测试命令")
    else:
        for platform in ("ubuntu-24.04", "macos-15", "windows-2025"):
            if not any(platform in body for _, body in suite_jobs):
                errors.append(f"nightly.yml: 缺 {platform} 全套")
    for key, lines in blocks:
        body = "\n".join(lines)
        if "secrets." not in body:
            continue
        head_secrets = "secrets." in "\n".join(lines[: next((i for i, l in enumerate(lines) if re.match(r"^      - ", l)), len(lines))])
        job_if = next((l for l in lines if re.match(r"^    if:", l)), "")
        if head_secrets and not _main_guarded("", job_if):
            errors.append(f"nightly.yml: {key} 的作业级 env 暴露了密钥")
        if not _live_guard(job_if):
            errors.append(f"nightly.yml: {key} 持密钥却没有严格的 NIGHTLY_LIVE 条件")
        for step in _steps(lines):
            stext = "\n".join(step)
            if "secrets." in stext and not _main_guarded(stext, job_if):
                errors.append(f"nightly.yml: {key} 的持密钥步骤没有严格限定 main")
    for line in release_text.splitlines():
        if re.match(r"^\s+runs-on:", line) and "vars." in line:
            errors.append("release.yml: runs-on 读了变量")
    return errors


def secrets_reachable(nightly_text, ref, nightly_live):
    found = []
    _, blocks = _nightly_jobs(nightly_text)
    for key, lines in blocks:
        body = "\n".join(lines)
        if "secrets." not in body:
            continue
        job_if = next((l for l in lines if re.match(r"^    if:", l)), "")
        if _live_guard(job_if) and not nightly_live:
            continue
        job_main = _main_guarded("", job_if)
        for step in _steps(lines):
            stext = "\n".join(step)
            if "secrets." not in stext:
                continue
            guarded = job_main or _main_guarded(stext)
            if guarded and ref != "refs/heads/main":
                continue
            names = sorted(set(re.findall(r"secrets\.([A-Z0-9_]+)", stext)))
            found.append({"job": key, "secrets": names})
    for key, lines in blocks:
        cut = next((i for i, l in enumerate(lines) if re.match(r"^      - ", l)), len(lines))
        head = "\n".join(lines[:cut])
        job_if = next((l for l in lines if re.match(r"^    if:", l)), "")
        if _live_guard(job_if) and not nightly_live:
            continue
        if "secrets." in head and not _main_guarded(head, job_if):
            names = sorted(set(re.findall(r"secrets\.([A-Z0-9_]+)", head)))
            found.append({"job": key, "secrets": names})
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


def _print_errors(errors):
    for e in errors:
        print(e)


def main(argv=None):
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
        errors = compare_exports(a.hosted, a.private, a.sha, a.control)
    elif a.cmd == "unchanged":
        ci = pathlib.Path(a.ci).read_text(encoding="utf-8")
        errors = unchanged_errors(ci, a.digest)
    elif a.cmd == "main-proof":
        runs = json.loads(pathlib.Path(a.runs).read_text(encoding="utf-8"))
        errors = main_proof_errors(runs, a.commit)
    else:
        nightly = pathlib.Path(a.nightly).read_text(encoding="utf-8")
        release = pathlib.Path(a.release).read_text(encoding="utf-8")
        errors = provenance_errors(nightly, release)
    _print_errors(errors)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
