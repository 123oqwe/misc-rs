//! `doctor` 里和配置有关的检查（P1-C05）：起真的 `openagent`，查 `config`、`model`、`profile`、`keys`、
//! `mcp.<服务名>`、`tls`，以及 `configured_shell` 交给 `shell` 那一项的结果。每个测试用自己的临时目录，
//! 环境变量只设在子进程上，不改测试进程自己的环境变量（11-cli.md#cli-tests-spawn）。

use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use serde_json::Value;

/// 编出来的程序。
const BIN: &str = env!("CARGO_BIN_EXE_openagent");

/// 假 key，不许出现在任何输出里。
const FAKE: &str = "sk-test-DO-NOT-PRINT";

/// 本进程里已经建过几个临时目录（拼进名字，免得重名）。
static TEMP_COUNT: AtomicU32 = AtomicU32::new(0);

/// 测试用的临时目录，丢掉时连里面的东西一起删。
struct TempDir {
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
            "doctor-config-{label}-{}-{count}-{nanos}",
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

/// 三个目录：`home`（`OPEN_AGENT_HOME`）、`user`（`HOME`、`USERPROFILE`）、`work`（工作目录，也是会话根目录）。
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
    std::fs::create_dir_all(&home).expect("create home");
    std::fs::create_dir_all(&user).expect("create user");
    std::fs::create_dir_all(&work).expect("create work");
    Dirs {
        _tmp: tmp,
        home,
        user,
        work,
    }
}

/// 写一个文件，缺的上级目录先建好。
fn write(path: &Path, contents: &str) {
    if let Some(parent) = path.parent() {
        std::fs::create_dir_all(parent).expect("create parent directory");
    }
    std::fs::write(path, contents).expect("write file");
}

/// 跑一次 `openagent doctor`：默认去掉两个密钥变量，再按 `set` 设上（名字是 `ANTHROPIC_API_KEY` 或
/// `DEEPSEEK_API_KEY`）。环境变量只设在这个子进程上。
fn doctor(dirs: &Dirs, json: bool, set: &[(&str, &str)]) -> Output {
    let mut cmd = Command::new(BIN);
    cmd.arg("doctor");
    if json {
        cmd.arg("--json");
    }
    cmd.current_dir(&dirs.work)
        .env("OPEN_AGENT_HOME", &dirs.home)
        .env("HOME", &dirs.user)
        .env("USERPROFILE", &dirs.user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY");
    for (name, value) in set {
        cmd.env(name, value);
    }
    cmd.output().expect("run openagent")
}

/// 跑一次 `openagent list models`，环境变量处理同 `doctor`。
fn list_models(dirs: &Dirs, set: &[(&str, &str)]) -> Output {
    let mut cmd = Command::new(BIN);
    cmd.args(["list", "models"])
        .current_dir(&dirs.work)
        .env("OPEN_AGENT_HOME", &dirs.home)
        .env("HOME", &dirs.user)
        .env("USERPROFILE", &dirs.user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY");
    for (name, value) in set {
        cmd.env(name, value);
    }
    cmd.output().expect("run openagent")
}

/// stdout 的文字，去掉 `\r`。
fn stdout_text(output: &Output) -> String {
    String::from_utf8(output.stdout.clone())
        .expect("stdout is UTF-8")
        .replace('\r', "")
}

/// 按名字取 `--json` 报告里的那一项。
fn find_check<'a>(report: &'a Value, name: &str) -> &'a Value {
    report["checks"]
        .as_array()
        .expect("checks is an array")
        .iter()
        .find(|check| check["name"].as_str() == Some(name))
        .unwrap_or_else(|| panic!("missing check {name}"))
}

/// 在 `PATH`（Windows 上另按 `PATHEXT`）里找一个能跑 Python 3 的解释器，找不到是 `None`（11-cli.md#mcp-echo）。
fn find_python3() -> Option<PathBuf> {
    for name in ["python3", "python"] {
        let Some(path) = os::find_program(
            name,
            std::env::var_os("PATH").as_deref(),
            std::env::var_os("PATHEXT").as_deref(),
        ) else {
            continue;
        };
        let probe = Command::new(&path)
            .args([
                "-c",
                "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)",
            ])
            .output();
        if let Ok(output) = probe {
            if output.status.code() == Some(0) {
                return Some(path);
            }
        }
    }
    None
}

#[test]
fn fresh_no_keys() {
    let dirs = setup("fresh-no-keys");
    let output = doctor(&dirs, true, &[]);
    let stdout = stdout_text(&output);
    assert_eq!(output.status.code(), Some(0), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    assert_eq!(report["ok"], true, "{stdout}");
    let checks = report["checks"].as_array().expect("checks is an array");
    let names: Vec<&str> = checks.iter().map(|c| c["name"].as_str().unwrap()).collect();
    assert_eq!(
        names,
        ["version", "home", "sessions", "shell", "config", "model", "profile", "keys", "tls"],
        "{stdout}"
    );
    let config = find_check(&report, "config");
    assert_eq!(config["status"], "ok", "{stdout}");
    let expected = format!(
        "loaded; project {} is not trusted",
        os::display_path(&os::real_path(&dirs.work).unwrap())
    );
    assert_eq!(config["detail"].as_str().unwrap(), expected, "{stdout}");
    let model = find_check(&report, "model");
    assert_eq!(model["status"], "warn", "{stdout}");
    assert_eq!(
        model["detail"], "no model selected: pass --model or set model in config.toml",
        "{stdout}"
    );
    let profile = find_check(&report, "profile");
    assert_eq!(profile["status"], "ok", "{stdout}");
    assert_eq!(profile["detail"], "default", "{stdout}");
    let keys = find_check(&report, "keys");
    assert_eq!(keys["status"], "warn", "{stdout}");
    assert_eq!(
        keys["detail"], "no model key is set; set one of: ANTHROPIC_API_KEY, DEEPSEEK_API_KEY",
        "{stdout}"
    );
    let tls = find_check(&report, "tls");
    assert_eq!(tls["status"], "ok", "{stdout}");
    assert_eq!(tls["detail"], "HTTP client created", "{stdout}");
}

#[test]
fn one_key() {
    let dirs = setup("one-key");
    let output = doctor(&dirs, true, &[("ANTHROPIC_API_KEY", "x")]);
    let stdout = stdout_text(&output);
    assert_eq!(output.status.code(), Some(0), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let keys = find_check(&report, "keys");
    assert_eq!(keys["status"], "warn", "{stdout}");
    assert_eq!(
        keys["detail"],
        "not set: DEEPSEEK_API_KEY (models deepseek-flash, deepseek-v4-pro will not work)",
        "{stdout}"
    );
}

#[test]
fn all_keys() {
    let dirs = setup("all-keys");
    let output = doctor(
        &dirs,
        true,
        &[("ANTHROPIC_API_KEY", "x"), ("DEEPSEEK_API_KEY", "y")],
    );
    let stdout = stdout_text(&output);
    assert_eq!(output.status.code(), Some(0), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let keys = find_check(&report, "keys");
    assert_eq!(keys["status"], "ok", "{stdout}");
    assert_eq!(
        keys["detail"], "set: ANTHROPIC_API_KEY, DEEPSEEK_API_KEY",
        "{stdout}"
    );
}

#[test]
fn model_selected() {
    let dirs = setup("model-selected");
    write(
        &dirs.home.join("config.toml"),
        "model = \"deepseek-flash\"\n",
    );
    let first = doctor(&dirs, true, &[("DEEPSEEK_API_KEY", "y")]);
    let stdout = stdout_text(&first);
    assert_eq!(first.status.code(), Some(0), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let model = find_check(&report, "model");
    assert_eq!(model["status"], "ok", "{stdout}");
    assert_eq!(
        model["detail"], "deepseek-flash (openai_compat deepseek-flash)",
        "{stdout}"
    );
    let second = doctor(&dirs, true, &[]);
    let stdout = stdout_text(&second);
    assert_eq!(second.status.code(), Some(0), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let model = find_check(&report, "model");
    assert_eq!(model["status"], "warn", "{stdout}");
    assert_eq!(
        model["detail"], "deepseek-flash: key variable DEEPSEEK_API_KEY is not set",
        "{stdout}"
    );
}

#[test]
fn unknown_model() {
    let dirs = setup("unknown-model");
    write(&dirs.home.join("config.toml"), "model = \"nope\"\n");
    let output = doctor(&dirs, true, &[]);
    let stdout = stdout_text(&output);
    assert_eq!(output.status.code(), Some(1), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    assert_eq!(report["ok"], false, "{stdout}");
    let model = find_check(&report, "model");
    assert_eq!(model["status"], "fail", "{stdout}");
    assert_eq!(
        model["detail"], "unknown model 'nope' (see openagent list models)",
        "{stdout}"
    );
}

#[test]
fn bad_config() {
    let dirs = setup("bad-config");
    write(&dirs.home.join("config.toml"), "modle = \"x\"\n");
    let output = doctor(&dirs, true, &[]);
    let stdout = stdout_text(&output);
    assert_eq!(output.status.code(), Some(1), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let config = find_check(&report, "config");
    assert_eq!(config["status"], "fail", "{stdout}");
    let detail = config["detail"].as_str().unwrap();
    assert!(detail.starts_with("config error: "), "{detail}");
    assert!(detail.contains("config.toml: "), "{detail}");
    assert!(detail.contains("unknown field `modle`"), "{detail}");
    let checks = report["checks"].as_array().expect("checks is an array");
    assert!(
        !checks.iter().any(|c| c["name"] == "config-warning"),
        "{stdout}"
    );
    for name in ["model", "profile"] {
        let check = find_check(&report, name);
        assert_eq!(check["status"], "warn", "{name} {stdout}");
        assert_eq!(
            check["detail"], "not checked because the configuration could not be read",
            "{name} {stdout}"
        );
    }
    let keys = find_check(&report, "keys");
    assert_eq!(keys["status"], "warn", "{stdout}");
    let tls = find_check(&report, "tls");
    assert_eq!(tls["status"], "ok", "{stdout}");
    assert_eq!(tls["detail"], "HTTP client created", "{stdout}");
}

#[test]
fn unknown_tool_in_profile() {
    let dirs = setup("unknown-tool-in-profile");
    write(
        &dirs.home.join("profiles").join("p.toml"),
        "default = \"ask\"\n\n[[rule]]\ntools = [\"grep\"]\nverdict = \"allow\"\n",
    );
    write(&dirs.home.join("config.toml"), "profile = \"p\"\n");
    let output = doctor(&dirs, true, &[]);
    let stdout = stdout_text(&output);
    assert_eq!(output.status.code(), Some(1), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let profile = find_check(&report, "profile");
    assert_eq!(profile["status"], "fail", "{stdout}");
    assert_eq!(
        profile["detail"], "config error: permission profile 'p' names unknown tool 'grep'",
        "{stdout}"
    );
}

#[test]
fn untrusted_project_warning() {
    let dirs = setup("untrusted-project-warning");
    write(
        &dirs.work.join(".open-agent").join("config.toml"),
        "model = \"x\"\n",
    );
    let output = doctor(&dirs, true, &[]);
    let stdout = stdout_text(&output);
    assert_eq!(output.status.code(), Some(0), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let checks = report["checks"].as_array().expect("checks is an array");
    let config_idx = checks
        .iter()
        .position(|c| c["name"] == "config")
        .expect("config check");
    assert_eq!(checks[config_idx + 1]["name"], "config-warning", "{stdout}");
    let warning = &checks[config_idx + 1];
    assert_eq!(warning["status"], "warn", "{stdout}");
    let expected = format!(
        "{} ignored: the project is not trusted",
        os::display_path(
            &os::real_path(&dirs.work)
                .unwrap()
                .join(".open-agent")
                .join("config.toml")
        )
    );
    assert_eq!(warning["detail"].as_str().unwrap(), expected, "{stdout}");
    let model = find_check(&report, "model");
    assert_eq!(model["status"], "warn", "{stdout}");
    assert_eq!(
        model["detail"], "no model selected: pass --model or set model in config.toml",
        "{stdout}"
    );
}

#[test]
fn advice_followable_and_no_key_printed() {
    let dirs = setup("advice-followable-and-no-key-printed");
    write(
        &dirs.home.join("profiles").join("p.toml"),
        "default = \"ask\"\n\n[[rule]]\ntools = [\"grep\"]\nverdict = \"allow\"\n",
    );
    write(
        &dirs.home.join("config.toml"),
        "model = \"nope\"\nprofile = \"p\"\n",
    );
    let env = [("ANTHROPIC_API_KEY", FAKE), ("DEEPSEEK_API_KEY", FAKE)];

    let json_output = doctor(&dirs, true, &env);
    let stdout = stdout_text(&json_output);
    let stderr = String::from_utf8_lossy(&json_output.stderr);
    assert_eq!(json_output.status.code(), Some(1), "{stdout}");
    assert!(!stdout.contains(FAKE), "{stdout}");
    assert!(!stderr.contains(FAKE), "{stderr}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let model = find_check(&report, "model");
    assert_eq!(model["status"], "fail", "{stdout}");
    let model_detail = model["detail"].as_str().unwrap();
    assert!(
        model_detail.contains("see openagent list models"),
        "{stdout}"
    );
    let profile = find_check(&report, "profile");
    assert_eq!(profile["status"], "fail", "{stdout}");
    assert_eq!(
        profile["detail"], "config error: permission profile 'p' names unknown tool 'grep'",
        "{stdout}"
    );

    let text_output = doctor(&dirs, false, &env);
    let stdout = stdout_text(&text_output);
    let stderr = String::from_utf8_lossy(&text_output.stderr);
    assert_eq!(text_output.status.code(), Some(1), "{stdout}");
    assert!(!stdout.contains(FAKE), "{stdout}");
    assert!(!stderr.contains(FAKE), "{stderr}");

    let listed = list_models(&dirs, &env);
    let stdout = stdout_text(&listed);
    let stderr = String::from_utf8_lossy(&listed.stderr);
    assert_eq!(listed.status.code(), Some(0), "{stdout}");
    assert!(stdout.contains("deepseek-flash"), "{stdout}");
    assert!(!stdout.contains(FAKE), "{stdout}");
    assert!(!stderr.contains(FAKE), "{stderr}");

    write(
        &dirs.home.join("config.toml"),
        "model = \"deepseek-flash\"\n",
    );
    let output = doctor(&dirs, true, &env);
    let stdout = stdout_text(&output);
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert_eq!(output.status.code(), Some(0), "{stdout}");
    assert!(!stdout.contains(FAKE), "{stdout}");
    assert!(!stderr.contains(FAKE), "{stderr}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let model = find_check(&report, "model");
    assert_eq!(model["status"], "ok", "{stdout}");
    assert_eq!(
        model["detail"], "deepseek-flash (openai_compat deepseek-flash)",
        "{stdout}"
    );
    assert_eq!(find_check(&report, "profile")["status"], "ok", "{stdout}");
    assert_eq!(find_check(&report, "keys")["status"], "ok", "{stdout}");

    let no_keys = doctor(&dirs, true, &[]);
    let stdout = stdout_text(&no_keys);
    assert_eq!(no_keys.status.code(), Some(0), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let keys = find_check(&report, "keys");
    let keys_detail = keys["detail"].as_str().unwrap();
    assert!(
        keys_detail.contains("ANTHROPIC_API_KEY, DEEPSEEK_API_KEY"),
        "{stdout}"
    );

    let one_fake = doctor(&dirs, true, &[("DEEPSEEK_API_KEY", FAKE)]);
    let stdout = stdout_text(&one_fake);
    let stderr = String::from_utf8_lossy(&one_fake.stderr);
    assert_eq!(one_fake.status.code(), Some(0), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let keys = find_check(&report, "keys");
    let keys_detail = keys["detail"].as_str().unwrap();
    assert!(
        !keys_detail.contains("ANTHROPIC_API_KEY, DEEPSEEK_API_KEY"),
        "{stdout}"
    );
    assert!(!stdout.contains(FAKE), "{stdout}");
    assert!(!stderr.contains(FAKE), "{stderr}");
}

#[test]
fn configured_shell_missing() {
    let dirs = setup("configured-shell-missing");
    write(
        &dirs.home.join("config.toml"),
        "[env.local]\nshell = \"openagent-test-no-such-shell\"\n",
    );
    let output = doctor(&dirs, true, &[]);
    let stdout = stdout_text(&output);
    assert_eq!(output.status.code(), Some(1), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let shell = find_check(&report, "shell");
    assert_eq!(shell["status"], "fail", "{stdout}");
    assert_eq!(
        shell["detail"].as_str().unwrap(),
        os::CONFIGURED_SHELL_NOT_FOUND,
        "{stdout}"
    );
}

#[test]
fn mcp_echo_ok() {
    let python = find_python3().expect("install Python 3 to run this test");
    let fixture = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/mcp_echo.py");
    let dirs = setup("mcp-echo-ok");
    let config = format!(
        "[mcp.echo]\ncommand = '{}'\nargs = ['{}']\n",
        python.display(),
        fixture.display()
    );
    write(&dirs.home.join("config.toml"), &config);
    let output = doctor(&dirs, true, &[]);
    let stdout = stdout_text(&output);
    assert_eq!(output.status.code(), Some(0), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let mcp = find_check(&report, "mcp.echo");
    assert_eq!(mcp["status"], "ok", "{stdout}");
    assert_eq!(mcp["detail"], "tools: 1", "{stdout}");
    let names: Vec<&str> = report["checks"]
        .as_array()
        .expect("checks is an array")
        .iter()
        .map(|c| c["name"].as_str().unwrap())
        .collect();
    let keys = names.iter().position(|n| *n == "keys").expect("keys check");
    let mcp_pos = names
        .iter()
        .position(|n| *n == "mcp.echo")
        .expect("mcp.echo check");
    let tls = names.iter().position(|n| *n == "tls").expect("tls check");
    assert!(keys < mcp_pos && mcp_pos < tls, "{stdout}");
}

#[test]
fn mcp_broken() {
    let dirs = setup("mcp-broken");
    write(
        &dirs.home.join("config.toml"),
        "[mcp.broken]\ncommand = \"openagent-test-no-such-program\"\n",
    );
    let output = doctor(&dirs, true, &[]);
    let stdout = stdout_text(&output);
    assert_eq!(output.status.code(), Some(1), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let mcp = find_check(&report, "mcp.broken");
    assert_eq!(mcp["status"], "fail", "{stdout}");
    assert!(
        mcp["detail"]
            .as_str()
            .unwrap()
            .starts_with("failed to start: "),
        "{}",
        mcp["detail"]
    );
}

#[test]
fn text_output() {
    let dirs = setup("text-output");
    let output = doctor(&dirs, false, &[]);
    let stdout = stdout_text(&output);
    assert_eq!(output.status.code(), Some(0), "{stdout}");
    let lines: Vec<&str> = stdout.lines().collect();
    assert_eq!(lines.len(), 9, "{stdout}");
    let expected_config = format!(
        "ok config: loaded; project {} is not trusted",
        os::display_path(&os::real_path(&dirs.work).unwrap())
    );
    assert_eq!(lines[4], expected_config, "{stdout}");
    assert_eq!(
        lines[5], "warn model: no model selected: pass --model or set model in config.toml",
        "{stdout}"
    );
    assert_eq!(lines[6], "ok profile: default", "{stdout}");
    assert_eq!(
        lines[7], "warn keys: no model key is set; set one of: ANTHROPIC_API_KEY, DEEPSEEK_API_KEY",
        "{stdout}"
    );
    assert_eq!(lines[8], "ok tls: HTTP client created", "{stdout}");
}
