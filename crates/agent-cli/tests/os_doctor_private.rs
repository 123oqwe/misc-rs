//! `doctor` 的 home、sessions 权限检查（`13-invariants.md` G16、`11-cli.md#doctor`）：已有的、别的用户能进的目录要报 `warn`。
//! 只在 Unix 上成立。

use std::fs;
use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os::{display_path, DIR_NOT_PRIVATE};
use serde_json::Value;

/// 编出来的程序。
const BIN: &str = env!("CARGO_BIN_EXE_openagent");

static TEMP_COUNT: AtomicU32 = AtomicU32::new(0);

struct TempDir {
    path: PathBuf,
}

impl TempDir {
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let count = TEMP_COUNT.fetch_add(1, Ordering::Relaxed);
        let name = format!(
            "os-doctor-private-{label}-{}-{count}-{nanos}",
            std::process::id()
        );
        let path = std::env::temp_dir().join(name);
        fs::create_dir(&path).expect("create the temporary directory");
        TempDir { path }
    }

    fn path(&self) -> &Path {
        &self.path
    }
}

impl Drop for TempDir {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.path);
    }
}

struct Dirs {
    _tmp: TempDir,
    home: PathBuf,
    user: PathBuf,
    work: PathBuf,
}

fn setup(label: &str) -> Dirs {
    let tmp = TempDir::new(label);
    let home = tmp.path().join("home");
    let user = tmp.path().join("user");
    let work = tmp.path().join("work");
    fs::create_dir_all(&home).expect("create home");
    fs::create_dir_all(&user).expect("create user");
    fs::create_dir_all(&work).expect("create work");
    Dirs {
        _tmp: tmp,
        home,
        user,
        work,
    }
}

fn doctor(dirs: &Dirs, json: bool) -> Output {
    let mut cmd = Command::new(BIN);
    cmd.arg("doctor");
    if json {
        cmd.arg("--json");
    }
    cmd.current_dir(&dirs.work)
        .env("OPEN_AGENT_HOME", &dirs.home)
        .env("HOME", &dirs.user)
        .env("USERPROFILE", &dirs.user)
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY");
    cmd.output().expect("run openagent")
}

fn stdout_text(output: &Output) -> String {
    String::from_utf8(output.stdout.clone())
        .expect("stdout is UTF-8")
        .replace('\r', "")
}

#[cfg(unix)]
#[test]
fn doctor_warns_on_open_home_and_sessions_dirs() {
    use std::os::unix::fs::PermissionsExt;

    let dirs = setup("open-home");
    fs::set_permissions(&dirs.home, fs::Permissions::from_mode(0o755)).expect("chmod home");
    let output = doctor(&dirs, false);
    let stdout = stdout_text(&output);
    assert_eq!(output.status.code(), Some(0), "{stdout}");
    let lines: Vec<&str> = stdout.lines().collect();
    let want_home = format!(
        "warn home: {}: {DIR_NOT_PRIVATE}",
        display_path(&dirs.home)
    );
    assert_eq!(lines[1], want_home, "{stdout}");

    let output = doctor(&dirs, true);
    let stdout = stdout_text(&output);
    assert_eq!(output.status.code(), Some(0), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    assert_eq!(report["ok"], true, "{stdout}");
    assert_eq!(report["checks"][1]["name"], "home", "{stdout}");
    assert_eq!(report["checks"][1]["status"], "warn", "{stdout}");

    let dirs = setup("open-sessions");
    fs::set_permissions(&dirs.home, fs::Permissions::from_mode(0o700)).expect("chmod home");
    let sessions = dirs.home.join("sessions");
    fs::create_dir_all(&sessions).expect("create sessions");
    fs::set_permissions(&sessions, fs::Permissions::from_mode(0o755)).expect("chmod sessions");
    let output = doctor(&dirs, false);
    let stdout = stdout_text(&output);
    assert_eq!(output.status.code(), Some(0), "{stdout}");
    let want_sessions = format!(
        "warn sessions: {}: {DIR_NOT_PRIVATE}",
        display_path(&sessions)
    );
    let line = stdout.lines().find(|l| l.starts_with("warn sessions:"));
    assert_eq!(line, Some(want_sessions.as_str()), "{stdout}");
}
