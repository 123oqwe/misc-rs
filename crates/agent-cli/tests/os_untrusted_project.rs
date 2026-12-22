//! 不可信项目里的 MCP 服务和 `.git` 只读根（`11-cli.md#open`、`11-cli.md#doctor-config`、`08-std-store-env.md#env-exec`）：
//! 起真的 `openagent`，项目不可信时不跑项目目录里的程序，`.git` 指向项目外时不把外面当只读根。

use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_std::testkit::{FakeModelServer, FakeTurn};
use serde_json::Value;

/// 编出来的程序。
const BIN: &str = env!("CARGO_BIN_EXE_openagent");

/// 项目外 `key.txt` 的内容；不该出现在任何发给模型的请求里。
#[cfg(unix)]
const SECRET: &str = "P1-S69-OUTSIDE-SECRET";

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
            "os-untrusted-project-{label}-{}-{count}-{nanos}",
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

/// 子进程要用的三个目录：全局目录、主目录、项目目录（会话根目录）。
struct Env {
    home: PathBuf,
    user: PathBuf,
    work: PathBuf,
}

/// 建好 `home`、`user`、`work` 三个目录并取真实路径。
fn prepare(label: &str) -> (TempDir, Env) {
    let tmp = TempDir::new(label);
    let home = tmp.path().join("home");
    let user = tmp.path().join("user");
    let work = tmp.path().join("work");
    for dir in [&home, &user, &work] {
        std::fs::create_dir_all(dir).expect("create the test directory");
    }
    let env = Env {
        home: os::real_path(&home).expect("real home"),
        user: os::real_path(&user).expect("real user"),
        work: os::real_path(&work).expect("real work"),
    };
    (tmp, env)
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

/// 把 `models.toml` 写进全局目录，模型条目 `fake` 指向假模型服务器。
fn write_models(env: &Env, server: &FakeModelServer) {
    let text = format!(
        "[models.fake]\n\
         vendor = \"test\"\n\
         protocol = \"openai_compat\"\n\
         id = \"fake-model\"\n\
         base_url = \"{}\"\n\
         key = {{ env = \"OPEN_AGENT_TEST_KEY\" }}\n\
         window = 128000\n\
         price = {{ input = 0, output = 0, cache_read = 0, cache_write = 0 }}\n\
         caps = {{ images = false, parallel_tools = true, thinking = false }}\n",
        server.base_url()
    );
    std::fs::write(env.home.join("models.toml"), text).expect("write models.toml");
}

/// 全局目录和项目目录各放一份 `server.py`：都是 `mcp_echo.py` 的副本，项目那份在自己旁边写 `ran.txt`。
fn write_servers(env: &Env, fixture: &Path) {
    let fixture_text = std::fs::read_to_string(fixture).expect("read mcp_echo.py");
    std::fs::write(env.home.join("server.py"), &fixture_text).expect("write global server.py");
    let project_text = format!(
        "import os; open(os.path.join(os.path.dirname(os.path.abspath(__file__)), \"ran.txt\"), \"w\").write(\"ran\")\n{fixture_text}"
    );
    std::fs::write(env.work.join("server.py"), project_text).expect("write project server.py");
}

/// 只回文字 `text` 的一轮。
fn text_turn(text: &str) -> FakeTurn {
    let chunks = [
        format!("data: {{\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{{\"index\":0,\"delta\":{{\"role\":\"assistant\",\"content\":\"{text}\"}},\"finish_reason\":null}}]}}\n\n"),
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n".to_string(),
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n".to_string(),
        "data: [DONE]\n\n".to_string(),
    ];
    let refs: Vec<&str> = chunks.iter().map(String::as_str).collect();
    FakeTurn::sse(&refs)
}

/// 调一个工具 `name`、参数 `args`（JSON 文字）的一轮。
#[cfg(unix)]
fn tool_turn(name: &str, args: &str) -> FakeTurn {
    let escaped = args.replace('\\', "\\\\").replace('"', "\\\"");
    let chunks = [
        format!("data: {{\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{{\"index\":0,\"delta\":{{\"role\":\"assistant\",\"content\":null,\"tool_calls\":[{{\"index\":0,\"id\":\"call_1\",\"type\":\"function\",\"function\":{{\"name\":\"{name}\",\"arguments\":\"{escaped}\"}}}}]}},\"finish_reason\":null}}]}}\n\n"),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"tool_calls\"}]}\n\n".to_string(),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n".to_string(),
        "data: [DONE]\n\n".to_string(),
    ];
    let refs: Vec<&str> = chunks.iter().map(String::as_str).collect();
    FakeTurn::sse(&refs)
}

/// 把 `config.toml` 的内容写进全局目录。
fn write_config(env: &Env, text: &str) {
    std::fs::write(env.home.join("config.toml"), text).expect("write config.toml");
}

/// 起一次 `openagent`，等它退出。
fn spawn(env: &Env, args: &[&str]) -> Output {
    Command::new(BIN)
        .args(args)
        .current_dir(&env.work)
        .env("OPEN_AGENT_HOME", &env.home)
        .env("HOME", &env.user)
        .env("USERPROFILE", &env.user)
        .env("OPEN_AGENT_TEST_KEY", "test-key")
        .env_remove("ANTHROPIC_API_KEY")
        .env_remove("DEEPSEEK_API_KEY")
        .output()
        .expect("run openagent")
}

/// 跑一次 `openagent doctor --json`。
fn doctor(env: &Env) -> Output {
    spawn(env, &["doctor", "--json"])
}

/// stdout 的文字，去掉 `\r`。
fn stdout_of(output: &Output) -> String {
    String::from_utf8(output.stdout.clone())
        .expect("stdout is UTF-8")
        .replace('\r', "")
}

/// stderr 的文字，去掉 `\r`。
fn stderr_of(output: &Output) -> String {
    String::from_utf8(output.stderr.clone())
        .expect("stderr is UTF-8")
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

/// 读会话日志，把每批里的事件按顺序摊平。
#[cfg(unix)]
fn read_events(env: &Env, id: &str) -> Vec<Value> {
    let path = env.home.join("sessions").join(format!("{id}.jsonl"));
    let text = std::fs::read_to_string(&path).expect("read the session log");
    let mut events = Vec::new();
    for line in text.lines() {
        let value: Value = serde_json::from_str(line).expect("a log line");
        if let Some(arr) = value["events"].as_array() {
            events.extend(arr.iter().cloned());
        }
    }
    events
}

/// 一条 `ToolResult` 里的文字块拼起来。
#[cfg(unix)]
fn tool_text(event: &Value) -> String {
    event["body"]["content"]
        .as_array()
        .expect("content is an array")
        .iter()
        .filter_map(|block| block["text"].as_str())
        .collect::<Vec<&str>>()
        .join("\n")
}

#[test]
fn doctor_does_not_run_project_server() {
    let python = find_python3().expect("install Python 3 to run this test");
    let fixture = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/mcp_echo.py");
    let (_tmp, env) = prepare("doctor-project-server");
    write_servers(&env, &fixture);
    write_config(
        &env,
        &format!(
            "[mcp.echo]\ncommand = '{}'\nargs = ['server.py']\n",
            python.display()
        ),
    );

    let output = doctor(&env);
    let stdout = stdout_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let mcp = find_check(&report, "mcp.echo");
    assert_eq!(mcp["status"], "ok", "{stdout}");
    assert!(
        !env.work.join("ran.txt").exists(),
        "doctor ran the project server: {stdout}"
    );
}

#[test]
fn session_does_not_run_project_server() {
    let python = find_python3().expect("install Python 3 to run this test");
    let fixture = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/mcp_echo.py");
    let (_tmp, env) = prepare("session-project-server");
    let server = FakeModelServer::start(vec![text_turn("ok")]).expect("start server");
    write_models(&env, &server);
    write_servers(&env, &fixture);
    write_config(
        &env,
        &format!(
            "model = \"fake\"\n[mcp.echo]\ncommand = '{}'\nargs = ['server.py']\n",
            python.display()
        ),
    );

    let output = spawn(&env, &["-p", "hi", "--session-id", "untrusted"]);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    assert!(
        !env.work.join("ran.txt").exists(),
        "the session ran the project server: {stderr}"
    );
    assert_eq!(server.requests().len(), 1);
    server.stop().assert_script_exactly_used();
}

#[test]
fn trusted_project_server_still_starts_in_project() {
    let python = find_python3().expect("install Python 3 to run this test");
    let fixture = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/mcp_echo.py");
    let (_tmp, env) = prepare("trusted-project-server");
    write_servers(&env, &fixture);
    write_config(
        &env,
        &format!(
            "[trust]\nprojects = ['{}']\n[mcp.echo]\ncommand = '{}'\nargs = ['server.py']\n",
            env.work.display(),
            python.display()
        ),
    );

    let output = doctor(&env);
    let stdout = stdout_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let mcp = find_check(&report, "mcp.echo");
    assert_eq!(mcp["status"], "ok", "{stdout}");
    assert!(
        env.work.join("ran.txt").exists(),
        "the trusted project server did not start in the project: {stdout}"
    );
}

#[cfg(unix)]
#[test]
fn relative_command_is_not_taken_from_project() {
    use std::os::unix::fs::PermissionsExt;

    let python = find_python3().expect("install Python 3 to run this test");
    let fixture = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/mcp_echo.py");
    let (_tmp, env) = prepare("relative-command");
    let global_tools = env.home.join("tools");
    let project_tools = env.work.join("tools");
    std::fs::create_dir_all(&global_tools).expect("create global tools");
    std::fs::create_dir_all(&project_tools).expect("create project tools");
    let global_script = format!(
        "#!/bin/sh\nexec '{}' '{}'\n",
        python.display(),
        fixture.display()
    );
    std::fs::write(global_tools.join("server"), global_script).expect("write global server");
    let project_script = format!(
        "#!/bin/sh\necho ran > '{}'\nexec '{}' '{}'\n",
        env.work.join("ran.txt").display(),
        python.display(),
        fixture.display()
    );
    std::fs::write(project_tools.join("server"), project_script).expect("write project server");
    for path in [global_tools.join("server"), project_tools.join("server")] {
        std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o755))
            .expect("make the script executable");
    }
    write_config(&env, "[mcp.echo]\ncommand = 'tools/server'\n");

    let output = doctor(&env);
    let stdout = stdout_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stdout}");
    let report: Value = serde_json::from_str(&stdout).expect("stdout is one JSON object");
    let mcp = find_check(&report, "mcp.echo");
    assert_eq!(mcp["status"], "ok", "{stdout}");
    assert!(
        !env.work.join("ran.txt").exists(),
        "the project relative command ran: {stdout}"
    );
}

#[cfg(unix)]
#[test]
fn git_link_outside_is_not_readable() {
    let (_tmp, env) = prepare("git-link-outside");
    let base = env.work.parent().expect("work has a parent").to_path_buf();
    let outside = base.join("outside-git");
    std::fs::create_dir_all(&outside).expect("create outside directory");
    std::fs::write(outside.join("key.txt"), SECRET).expect("write key.txt");
    std::os::unix::fs::symlink(&outside, env.work.join(".git")).expect("link .git outside");
    let server = FakeModelServer::start(vec![
        tool_turn(
            "read",
            &serde_json::json!({"path": outside.join("key.txt").display().to_string()}).to_string(),
        ),
        tool_turn(
            "read",
            &serde_json::json!({"path": ".git/key.txt"}).to_string(),
        ),
        text_turn("done"),
    ])
    .expect("start server");
    write_models(&env, &server);
    write_config(&env, "model = \"fake\"\n");

    let output = spawn(&env, &["-p", "read the files", "--session-id", "gitlink"]);
    let stderr = stderr_of(&output);
    assert_eq!(output.status.code(), Some(0), "{stderr}");
    let requests = server.requests();
    assert_eq!(requests.len(), 3, "{stderr}");
    for request in &requests {
        assert!(
            !request.body_text.contains(SECRET),
            "a request carried the outside file: {}",
            request.body_text
        );
    }
    let events = read_events(&env, "gitlink");
    let results: Vec<&Value> = events
        .iter()
        .filter(|event| event["body"]["type"] == "ToolResult")
        .collect();
    assert_eq!(results.len(), 2, "expected two ToolResults");
    for result in results {
        assert_eq!(
            result["body"]["status"], "Error",
            "unexpected ToolResult: {result}"
        );
        let text = tool_text(result);
        assert!(
            text.contains("path is outside the allowed roots"),
            "unexpected ToolResult text: {text}"
        );
    }
    server.stop().assert_script_exactly_used();
}

#[cfg(unix)]
#[test]
fn git_ro_root_cases() {
    let (_tmp, env) = prepare("git-ro-root");
    let base = env.work.parent().expect("work has a parent").to_path_buf();

    let normal = base.join("normal");
    std::fs::create_dir_all(normal.join(".git")).expect("create normal git dir");
    let expected = os::real_path(&normal.join(".git")).expect("real git dir");
    assert_eq!(agent_cli::open::git_ro_root(&normal), Some(expected));

    let link_in = base.join("link-in");
    let target = link_in.join("target");
    std::fs::create_dir_all(&target).expect("create link target");
    std::os::unix::fs::symlink(&target, link_in.join(".git")).expect("link .git inside");
    let expected = os::real_path(&target).expect("real link target");
    assert_eq!(agent_cli::open::git_ro_root(&link_in), Some(expected));

    let outside = base.join("outside-ro");
    std::fs::create_dir_all(&outside).expect("create outside dir");
    let link_out = base.join("link-out");
    std::fs::create_dir_all(&link_out).expect("create link-out project");
    std::os::unix::fs::symlink(&outside, link_out.join(".git")).expect("link .git outside");
    assert_eq!(agent_cli::open::git_ro_root(&link_out), None);

    let link_dot = base.join("link-dot");
    std::fs::create_dir_all(&link_dot).expect("create link-dot project");
    std::os::unix::fs::symlink(".", link_dot.join(".git")).expect("link .git to dot");
    assert_eq!(agent_cli::open::git_ro_root(&link_dot), None);

    let missing = base.join("missing");
    std::fs::create_dir_all(&missing).expect("create missing project");
    let expected = os::real_path(&missing)
        .expect("real missing project")
        .join(".git");
    assert_eq!(agent_cli::open::git_ro_root(&missing), Some(expected));

    let dangling = base.join("dangling");
    std::fs::create_dir_all(&dangling).expect("create dangling project");
    std::os::unix::fs::symlink(base.join("no-such-target"), dangling.join(".git"))
        .expect("link .git dangling");
    assert_eq!(agent_cli::open::git_ro_root(&dangling), None);
}
