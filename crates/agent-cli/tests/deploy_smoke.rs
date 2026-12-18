//! 部署冒烟（R0-5）：跑编出来的 `openagent`，查装好以后最先会跑的几条命令。冻结。
//!
//! 每个 phase 都要过，所以只断言每个 phase 都成立的事。`doctor` 以后会在那四项后面加检查，其中可能有 `warn`（例如没设
//! 密钥），所以只看：退出码、前四项（`version`、`home`、`sessions`、`shell`，都是 `ok`）、后面没有 `fail`。会随 phase
//! 变的断言写在归卡的测试文件里。这个文件断言的是每个 phase 都成立的事，包括三条格式承诺：`doctor --json` 的输出恰好
//! 一行、那一行的 `v` 等于 1、`doctor` 跑完以后默认的会话目录存在。`v` 要变是有意的破坏性改动，先改这个文件。
//! 另守一件事：还没做的命令也不 panic（`sessions` 在 Phase 0 退出码是 1，之后是 0，两种都对）。
//!
//! 每个测试用自己的临时目录（`std::env::temp_dir()` 下，测完删掉）：`OPEN_AGENT_HOME` 指到里面，`HOME`、`USERPROFILE`
//! 也指到里面，工作目录也是它，不碰真的主目录。三个系统上都跑，不写和系统有关的 `cfg`（X26）。不改测试进程自己的环境变量。

use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use serde_json::Value;

/// 编出来的程序。
const BIN: &str = env!("CARGO_BIN_EXE_openagent");

/// `doctor` 永远排在最前面的四项，按这个顺序（后面各 phase 加的检查接在它们后面）。
const FIRST_FOUR: [&str; 4] = ["version", "home", "sessions", "shell"];

/// 本进程里已经建过几个临时目录（拼进名字，免得重名）。
static TEMP_COUNT: AtomicU32 = AtomicU32::new(0);

/// 测试用的临时目录，丢掉时连里面的东西一起删。
struct TempDir {
    /// 目录的路径。
    path: PathBuf,
}

impl TempDir {
    /// 在 `std::env::temp_dir()` 下新建一个名字不重的空目录。
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let count = TEMP_COUNT.fetch_add(1, Ordering::Relaxed);
        let name = format!(
            "deploy-smoke-{label}-{}-{count}-{nanos}",
            std::process::id()
        );
        let path = std::env::temp_dir().join(name);
        std::fs::create_dir(&path).expect("create the temporary directory");
        TempDir { path }
    }

    /// 目录的路径。
    fn path(&self) -> &Path {
        &self.path
    }
}

impl Drop for TempDir {
    /// 连里面的东西一起删；删不掉不管。
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.path);
    }
}

/// 在 `tmp` 里跑一次程序：工作目录是 `tmp`，`OPEN_AGENT_HOME` 是 `open_agent_home`，`HOME`、`USERPROFILE` 是 `tmp/home`。
fn run_in(tmp: &TempDir, open_agent_home: &Path, args: &[&str]) -> Output {
    let home = tmp.path().join("home");
    std::fs::create_dir_all(&home).expect("create the fake home directory");
    Command::new(BIN)
        .args(args)
        .current_dir(tmp.path())
        .env("OPEN_AGENT_HOME", open_agent_home)
        .env("HOME", &home)
        .env("USERPROFILE", &home)
        .output()
        .expect("run openagent")
}

/// 在 `tmp` 里跑一次程序，`OPEN_AGENT_HOME` 是 `tmp/open-agent`（还不存在）。
fn run(tmp: &TempDir, args: &[&str]) -> Output {
    run_in(tmp, &tmp.path().join("open-agent"), args)
}

/// stdout 的文字。
fn stdout_of(output: &Output) -> String {
    String::from_utf8(output.stdout.clone()).expect("stdout is UTF-8")
}

/// 版本那一行应有的样子：`openagent <版本号> (<系统> <CPU>)`，编译时给了提交号就是 `(<系统> <CPU>, <提交>)`。
fn expected_version_line() -> String {
    let base = format!(
        "openagent {} ({} {}",
        env!("CARGO_PKG_VERSION"),
        std::env::consts::OS,
        std::env::consts::ARCH
    );
    match option_env!("OPEN_AGENT_BUILD_COMMIT").filter(|commit| !commit.is_empty()) {
        Some(commit) => format!("{base}, {commit})"),
        None => format!("{base})"),
    }
}

#[test]
fn version_prints_one_line_with_version_system_and_cpu() {
    let tmp = TempDir::new("version");
    let output = run(&tmp, &["--version"]);
    assert_eq!(output.status.code(), Some(0));
    assert_eq!(stdout_of(&output), format!("{}\n", expected_version_line()));
}

#[test]
fn help_exits_zero_and_mentions_doctor() {
    let tmp = TempDir::new("help");
    let output = run(&tmp, &["--help"]);
    assert_eq!(output.status.code(), Some(0));
    assert!(
        stdout_of(&output).contains("doctor"),
        "{}",
        stdout_of(&output)
    );
}

#[test]
fn doctor_on_a_fresh_home_exits_zero_with_the_first_four_checks_ok_and_no_failure() {
    let tmp = TempDir::new("doctor");
    let output = run(&tmp, &["doctor"]);
    let stdout = stdout_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stdout}");
    let lines: Vec<&str> = stdout.lines().collect();
    assert!(lines.len() >= FIRST_FOUR.len(), "{stdout}");
    for (line, name) in lines.iter().zip(FIRST_FOUR) {
        assert!(line.starts_with(&format!("ok {name}: ")), "{line:?}");
    }
    for line in &lines[FIRST_FOUR.len()..] {
        assert!(!line.starts_with("fail "), "{line:?}");
    }
    assert!(
        tmp.path().join("open-agent").join("sessions").is_dir(),
        "{stdout}"
    );
}

#[test]
fn doctor_json_on_a_fresh_home_is_ok_with_the_first_four_checks_ok_and_no_failure() {
    let tmp = TempDir::new("doctor-json");
    let output = run(&tmp, &["doctor", "--json"]);
    let stdout = stdout_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stdout}");
    assert!(
        stdout.ends_with('\n') && !stdout[..stdout.len() - 1].contains('\n'),
        "{stdout:?}"
    );
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    assert_eq!(report["v"], 1, "{stdout}");
    assert_eq!(report["ok"], true, "{stdout}");
    let checks = report["checks"].as_array().expect("checks is an array");
    assert!(checks.len() >= FIRST_FOUR.len(), "{stdout}");
    for (check, name) in checks.iter().zip(FIRST_FOUR) {
        assert_eq!(check["name"], name, "{check}");
        assert_eq!(check["status"], "ok", "{check}");
    }
    for check in checks {
        assert_ne!(check["status"], "fail", "{check}");
    }
}

#[test]
fn doctor_with_a_relative_open_agent_home_fails_the_home_check() {
    let tmp = TempDir::new("doctor-relative");
    let output = run_in(&tmp, Path::new("relative-open-agent-home"), &["doctor"]);
    let stdout = stdout_of(&output);
    assert_eq!(output.status.code(), Some(1), "{stdout}");
    assert!(
        stdout.lines().any(|line| line.starts_with("fail home:")),
        "{stdout}"
    );
    assert!(!tmp.path().join("relative-open-agent-home").exists());
}

#[test]
fn sessions_on_a_fresh_home_exits_zero_or_one_without_panicking() {
    let tmp = TempDir::new("sessions");
    let output = run(&tmp, &["sessions"]);
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(
        matches!(output.status.code(), Some(0 | 1)),
        "{:?} {stderr}",
        output.status.code()
    );
    assert!(!stderr.contains("panicked"), "{stderr}");
}

#[test]
fn an_unknown_flag_is_a_usage_error_with_nothing_on_stdout() {
    let tmp = TempDir::new("unknown-flag");
    let output = run(&tmp, &["--definitely-not-a-flag"]);
    assert_eq!(output.status.code(), Some(1));
    assert!(output.stdout.is_empty(), "{}", stdout_of(&output));
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert_eq!(stderr.lines().count(), 1, "{stderr}");
}
