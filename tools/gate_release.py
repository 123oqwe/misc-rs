import hashlib
import pathlib
import re
import subprocess
from gate_ci import (EXCLUDED_FILES, EXCLUDED_PREFIXES, _toml
)
from gate_plan import (_gh_api, _gh_api_result, _repo_name, report_step_errors
)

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
DRILL_FILES = { "1": ("P15-X27", "tests/consumer/tests/doors.rs"), "2A": ("P15-B29", "tests/consumer/tests/extra.rs"),
    "2B": ("P15-X28", "tests/consumer/tests/files_2b.rs"),
    "3": ("P15-X29", "tests/consumer/tests/outside_3.rs"),
    "4": ("P15-X30", "tests/consumer/tests/channel_4.rs"),
}
