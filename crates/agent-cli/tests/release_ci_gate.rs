use std::fs;
use std::path::Path;

/// `.github/workflows/release.yml` 的全文，去掉 `\r`。
fn text() -> String {
    let path = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../.github/workflows/release.yml");
    fs::read_to_string(path).unwrap().replace('\r', "")
}

/// 作业块：`jobs:` 之后、正好两个空格缩进、以 `:` 结尾的行开头，到下一个这样的行为止。
fn jobs() -> Vec<(String, String)> {
    let full = text();
    let lines: Vec<String> = full.lines().map(str::to_owned).collect();
    let jobs_idx = lines.iter().position(|l| l == "jobs:").unwrap();
    let mut out: Vec<(String, Vec<String>)> = Vec::new();
    for line in lines.into_iter().skip(jobs_idx + 1) {
        let header = line.starts_with("  ") && !line.starts_with("    ") && line.ends_with(':');
        if header {
            out.push((line[2..].trim_end_matches(':').to_string(), Vec::new()));
        } else if let Some((_, body)) = out.last_mut() {
            body.push(line);
        }
    }
    out.into_iter()
        .map(|(name, body)| (name, body.join("\n")))
        .collect()
}

/// 按名取一个作业块。
fn job(name: &str) -> String {
    jobs()
        .into_iter()
        .find_map(|(n, body)| (n == name).then_some(body))
        .unwrap()
}

#[test]
fn release_checks_main_ci() {
    let body = job("check-version");
    assert!(
        body.contains("actions: read"),
        "check-version must be allowed to read Actions runs"
    );
    let needle = concat!(
        "gh run list --workflow ci.yml --branch main --event push ",
        "--commit \"$GITHUB_SHA\""
    );
    assert!(
        body.lines().any(|line| line.contains(needle)),
        "check-version must look up the CI run for this commit on main"
    );
    assert!(
        body.contains("这个提交没有在 main 上通过 CI"),
        "check-version must explain the failure"
    );
    let lines: Vec<&str> = body.lines().collect();
    let step = lines
        .iter()
        .position(|line| line.trim_start() == "- name: this commit passed CI on main")
        .expect("check-version has the CI gate step");
    assert_eq!(
        lines[step + 1].trim_start(),
        "if: startsWith(github.ref, 'refs/tags/')",
        "the CI gate step must only run on tags"
    );
}

#[test]
fn release_checks_batch_gate_on_same_candidate() {
    let body = job("check-version");
    assert!(
        body.contains("issues: read") && body.contains("statuses: read"),
        "check-version must be allowed to read the issue token and gate/real-clock statuses"
    );
    assert!(
        body.contains("python3 -I tools/gate.py release-check --tag \"$GITHUB_REF_NAME\" --commit \"$GITHUB_SHA\""),
        "check-version must verify the same candidate passed the batch gate"
    );
    let lines: Vec<&str> = body.lines().collect();
    let step = lines
        .iter()
        .position(|line| line.trim_start() == "- name: this commit passed the batch gate")
        .expect("check-version has the batch gate step");
    assert_eq!(
        lines[step + 1].trim_start(),
        "if: startsWith(github.ref, 'refs/tags/')",
        "the batch gate step must only run on tags"
    );
}

#[test]
fn release_gate_names_wrong_commit_batch_and_missing_evidence() {
    let gate =
        fs::read_to_string(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../tools/gate.py"))
            .unwrap();
    for needle in [
        "changed after the gate:",
        "no docs/gates/",
        "no acceptance for this commit",
        "no two real days on this build yet",
        "must come from release/",
        "artifact",
        "nightly is red since",
    ] {
        assert!(gate.contains(needle), "gate.py must name {needle}");
    }
    let release = text();
    assert!(
        release.contains("fetch-depth: 0"),
        "release check needs the candidate commit history to compare package digests"
    );
}

#[test]
fn release_fetches_candidate_with_credentials_and_no_pr_fallback() {
    let body = job("check-version");
    assert!(
        body.contains("ref: main"),
        "candidate fetch needs the checkout token so git fetch can reach a deleted branch commit"
    );
    assert!(body.contains("fetch-depth: 0"));
    assert!(
        !body.contains("--branch \"$branch\" --commit \"$GITHUB_SHA\""),
        "a patch release must not pass on a ci.yml run without a push event"
    );
}

#[test]
fn release_check_version_permissions_token_and_explicit_fetch() {
    let body = job("check-version");
    assert!(
        body.contains("contents: read"),
        "check-version needs contents: read"
    );
    assert!(
        !body.contains("pull-requests: read"),
        "check-version must not request pull-requests: read"
    );
    assert!(
        body.contains("ref: main"),
        "checkout must use the trusted main workflow tree"
    );
    assert!(
        body.contains("fetch-depth: 0"),
        "checkout must fetch full history"
    );
    assert!(
        body.contains("git fetch origin \"$GITHUB_SHA\""),
        "check-version must explicitly fetch the tagged commit"
    );
    assert!(
        body.contains("cannot fetch commit"),
        "fetch failure must name its reason"
    );
}

#[test]
fn release_patch_requires_release_branch_ci_push_three_systems() {
    let body = job("check-version");
    assert!(
        body.contains("gh run list --workflow ci.yml --branch \"$branch\" --event push --commit \"$GITHUB_SHA\""),
        "patch releases may only use a push-triggered ci.yml run on release/X.Y"
    );
    assert!(
        !body.contains("pull_request"),
        "a pull_request ci.yml run must not satisfy the release check"
    );
    assert!(
        body.contains("test ubuntu-24.04")
            && body.contains("test macos-15")
            && body.contains("test windows-2025"),
        "patch release CI proof must require all three systems to have run"
    );
    assert!(
        !body.contains("nightly.yml"),
        "nightly runs are not accepted in place of the release branch ci.yml push run"
    );
}

#[test]
fn release_patch_ci_trigger_limitation_is_named() {
    let body = job("check-version");
    assert!(
        body.contains("triggers_release"),
        "check-version must inspect whether ci.yml triggers release branch pushes"
    );
    assert!(
        body.contains("ci.yml 不触发"),
        "check-version must name the ci.yml trigger limitation"
    );
    assert!(
        body.contains("release/**"),
        "check-version must say which trigger would make patch releases checkable"
    );
}
