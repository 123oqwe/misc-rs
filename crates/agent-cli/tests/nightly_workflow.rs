use std::fs;
use std::path::Path;

/// `.github/workflows/nightly.yml` 的全文，去掉 `\r`（M7，第 15 节）。
fn text() -> String {
    let path = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../.github/workflows/nightly.yml");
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
fn live_jobs_gated() {
    let all = jobs();
    let names: Vec<&str> = all.iter().map(|(n, _)| n.as_str()).collect();
    assert_eq!(names, ["explore", "a1-live", "evals"]);
    for name in ["a1-live", "evals"] {
        let body = job(name);
        assert!(
            body.lines()
                .any(|l| l == "    if: ${{ vars.NIGHTLY_LIVE == 'true' }}"),
            "{} 缺 if 行",
            name
        );
    }
    let explore = job("explore");
    assert!(!explore.contains("if:"), "explore 不该有 if:");
}

#[test]
fn explore_needs_no_secret() {
    let explore = job("explore");
    assert!(!explore.contains("secrets."), "explore 不该有 secrets.");
    assert!(
        !explore.contains("NIGHTLY_LIVE"),
        "explore 不该看 NIGHTLY_LIVE"
    );
    assert!(explore.contains("working-directory: model"));
    assert!(explore.contains(
        r#"run: python3 -I -B explore.py --seed "$(date -u +%Y%m%d)000000" --json "$RUNNER_TEMP/explore_full.json""#
    ));
}

#[test]
fn secret_only_in_live_jobs() {
    assert_eq!(text().matches("secrets.").count(), 2);
    for name in ["a1-live", "evals"] {
        let body = job(name);
        assert_eq!(
            body.matches("secrets.").count(),
            1,
            "{} 里 secrets. 次数",
            name
        );
        assert!(
            body.contains("DEEPSEEK_API_KEY: ${{ secrets.DEEPSEEK_API_KEY }}"),
            "{} 缺密钥行",
            name
        );
    }
    assert_eq!(job("explore").matches("secrets.").count(), 0);
}

#[test]
fn triggers() {
    let full = text();
    assert!(full.contains("    - cron: '41 2 * * *'"));
    assert!(full.contains("  workflow_dispatch:"));
    assert!(!full.contains("push:"));
    assert!(!full.contains("pull_request"));
    assert!(!full.contains("merge_group"));
}

#[test]
fn actions_pinned() {
    let full = text();
    let mut checkout = 0;
    let mut persist = 0;
    for line in full.lines() {
        if line.contains("actions/checkout@") {
            checkout += 1;
        }
        if line.contains("persist-credentials: false") {
            persist += 1;
        }
        let Some(pos) = line.find("uses: ") else {
            continue;
        };
        let rest = &line[pos + "uses: ".len()..];
        let at = rest.find('@').expect("uses 行缺 @");
        let after = &rest[at + 1..];
        let hex: String = after.chars().take(40).collect();
        let lower_hex = |c: char| c.is_ascii_digit() || ('a'..='f').contains(&c);
        assert!(
            hex.len() == 40 && hex.chars().all(lower_hex),
            "钉的提交号不是 40 位小写十六进制：{}",
            line
        );
        let tail = after.get(40..).expect("uses 行钉号后没有版本注释");
        assert!(tail.starts_with(" # v"), "缺 ` # v` 版本注释：{}", line);
    }
    assert_eq!(checkout, persist);
}

#[test]
fn read_only_permissions() {
    let full = text();
    let lines: Vec<&str> = full.lines().collect();
    let idx = lines
        .iter()
        .position(|l| *l == "permissions:")
        .expect("缺顶层 permissions:");
    assert_eq!(lines[idx + 1], "  contents: read");
    assert!(!text().contains(": write"), "不该有写权限");
}

#[test]
fn a1_live_steps() {
    let body = job("a1-live");
    assert!(body.contains("cargo build --release --locked -p agent-cli"));
    assert!(body.contains(r#"-p "read notes.txt" --session-id a1 --model deepseek-flash"#));
    assert!(body.contains("sessions/a1.jsonl"));
    assert!(body.contains("the model never called read"));
}

#[test]
fn evals_threshold() {
    let body = job("evals");
    assert!(body.contains("npm install -g @earendil-works/pi-coding-agent@1.9.0"));
    assert!(body.contains("EVAL_AGENT=none EVAL_RUNS=1 sh evals/run.sh basic"));
    assert!(body.contains("grep -Eqx 'total 0/[0-9]+'"));
    assert!(body.contains("GITHUB_STEP_SUMMARY"));
    assert!(body.contains("[ $((ours * 10)) -ge $((theirs * 9)) ]"));
}
