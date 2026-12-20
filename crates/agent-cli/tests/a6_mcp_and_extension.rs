//! A6（`16-ci-and-gates.md#a6`）：本地 MCP 服务直接当工具用；Rust 写的测试扩展能拦 write、能注入、重开后从自己的
//! Custom 恢复状态。第一部分起真的 `openagent`，第二部分在进程内走命令行的库（`11-cli.md` 那 10 步）。三个系统都跑。

use std::future::Future;
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::pin::Pin;
use std::process::{Command, Output};
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use agent_cli::args::{parse, Args, Parsed};
use agent_cli::exit::Exit;
use agent_cli::feed::{Feed, Sink};
use agent_cli::oneshot;
use agent_cli::open;
use agent_runtime::{
    AssembleCtx, Assembly, Block, CallInfo, CallView, Concurrency, EffectClass, EventBody,
    ExtError, Extension, HookCtx, InboundDraft, Json, Labels, Origin, Source, Table, Tool, ToolCtx,
    ToolOutcome, ToolSpec, Verdict,
};
use agent_std::testkit::{FakeModelServer, FakeTurn};
use serde_json::Value;

/// 编出来的程序。
const BIN: &str = env!("CARGO_BIN_EXE_openagent");

/// 本进程里已经建过几个临时目录（拼进名字，免得重名）。
static TEMP_COUNT: AtomicU32 = AtomicU32::new(0);

/// 测试用的临时目录，丢掉时连里面的东西一起删。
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
            "a6-mcp-and-extension-{label}-{}-{count}-{nanos}",
            std::process::id()
        );
        let path = std::env::temp_dir().join(name);
        std::fs::create_dir(&path).expect("create the temporary directory");
        TempDir { path }
    }

    fn path(&self) -> &Path {
        &self.path
    }
}

impl Drop for TempDir {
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
        home: agent_runtime::os::real_path(&home).expect("real home"),
        user: agent_runtime::os::real_path(&user).expect("real user"),
        work: agent_runtime::os::real_path(&work).expect("real work"),
    };
    (tmp, env)
}

/// 把 `models.toml` 写进全局目录，模型条目 `fake` 指向假模型服务器。密钥读 `key_env` 命名的环境变量。
fn write_models(env: &Env, server: &FakeModelServer, key_env: &str) {
    let text = format!(
        "[models.fake]\n\
         vendor = \"test\"\n\
         protocol = \"openai_compat\"\n\
         id = \"fake-model\"\n\
         base_url = \"{}\"\n\
         key = {{ env = \"{key_env}\" }}\n\
         window = 128000\n\
         price = {{ input = 0, output = 0, cache_read = 0, cache_write = 0 }}\n\
         caps = {{ images = false, parallel_tools = true, thinking = false }}\n",
        server.base_url()
    );
    std::fs::write(env.home.join("models.toml"), text).expect("write models.toml");
}

/// 把 `config.toml` 写进全局目录：默认模型 `fake`，加一个本地 MCP 服务 `echo`（`11-cli.md#mcp-echo`，路径用 TOML 单引号字面串）。
fn write_config_mcp(env: &Env, python: &Path, fixture: &Path) {
    let text = format!(
        "model = \"fake\"\n\
         [mcp.echo]\n\
         command = '{}'\n\
         args = ['{}']\n",
        python.display(),
        fixture.display()
    );
    std::fs::write(env.home.join("config.toml"), text).expect("write config.toml");
}

/// 把 `config.toml` 写进全局目录（模型 `fake`、权限档 `a6`），并写 `<home>/profiles/a6.toml` 全部放行。
fn write_config_profile(env: &Env) {
    std::fs::write(
        env.home.join("config.toml"),
        "model = \"fake\"\nprofile = \"a6\"\n",
    )
    .expect("write config.toml");
    std::fs::create_dir_all(env.home.join("profiles")).expect("create the profiles dir");
    std::fs::write(
        env.home.join("profiles").join("a6.toml"),
        "default = \"allow\"\n",
    )
    .expect("write a6.toml");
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

/// stderr 的文字，去掉 `\r`。
fn stderr_of(output: &Output) -> String {
    String::from_utf8(output.stderr.clone())
        .expect("stderr is UTF-8")
        .replace('\r', "")
}

/// 内存里的输出：`Sink` 的 `out`、`err` 各放一个克隆。
#[derive(Clone, Default)]
struct Buf(Arc<Mutex<Vec<u8>>>);

impl Write for Buf {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        self.0.lock().unwrap().extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

/// 两个缓冲和用它们的 `Sink`。
fn sink(json: bool) -> (Sink, Buf, Buf) {
    let (out, err) = (Buf::default(), Buf::default());
    let sink = Sink {
        out: Box::new(out.clone()),
        err: Box::new(err.clone()),
        json,
    };
    (sink, out, err)
}

/// 由 `argv`（不含程序名）解析出 `Args`。
fn parse_args(argv: &[&str]) -> Args {
    let argv: Vec<String> = argv.iter().map(|arg| arg.to_string()).collect();
    match parse(&argv).expect("parse args") {
        Parsed::Run(args) => args,
        Parsed::Print(_) => panic!("expected Run"),
    }
}

/// 由几个 SSE 块拼一条脚本。
fn sse_turn(chunks: &[String]) -> FakeTurn {
    let refs: Vec<&str> = chunks.iter().map(String::as_str).collect();
    FakeTurn::sse(&refs)
}

/// 只回文字 `text` 的一轮。
fn text_turn(text: &str) -> FakeTurn {
    sse_turn(&[
        format!("data: {{\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{{\"index\":0,\"delta\":{{\"role\":\"assistant\",\"content\":\"{text}\"}},\"finish_reason\":null}}]}}\n\n"),
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n".to_string(),
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n".to_string(),
        "data: [DONE]\n\n".to_string(),
    ])
}

/// 调一个工具 `name`、参数 `args`（JSON 文字）的一轮。
fn tool_turn(name: &str, args: &str) -> FakeTurn {
    let escaped = args.replace('\\', "\\\\").replace('"', "\\\"");
    sse_turn(&[
        format!("data: {{\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{{\"index\":0,\"delta\":{{\"role\":\"assistant\",\"content\":null,\"tool_calls\":[{{\"index\":0,\"id\":\"call_1\",\"type\":\"function\",\"function\":{{\"name\":\"{name}\",\"arguments\":\"{escaped}\"}}}}]}},\"finish_reason\":null}}]}}\n\n"),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"tool_calls\"}]}\n\n".to_string(),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n".to_string(),
        "data: [DONE]\n\n".to_string(),
    ])
}

/// 一轮同时调 `write` 和 `tally` 两个工具。
fn write_and_tally_turn() -> FakeTurn {
    sse_turn(&[
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{\"role\":\"assistant\",\"content\":null,\"tool_calls\":[{\"index\":0,\"id\":\"call_1\",\"type\":\"function\",\"function\":{\"name\":\"write\",\"arguments\":\"{\\\"path\\\":\\\"x.txt\\\",\\\"content\\\":\\\"x\\\"}\"}},{\"index\":1,\"id\":\"call_2\",\"type\":\"function\",\"function\":{\"name\":\"tally\",\"arguments\":\"{}\"}}]},\"finish_reason\":null}]}\n\n".to_string(),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"tool_calls\"}]}\n\n".to_string(),
        "data: {\"id\":\"chatcmpl-2\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n".to_string(),
        "data: [DONE]\n\n".to_string(),
    ])
}

/// 找 Python 3 的绝对路径（`11-cli.md#mcp-echo`）；找不到就失败。
fn find_python() -> PathBuf {
    for name in ["python3", "python"] {
        let found = agent_runtime::os::find_program(
            name,
            std::env::var_os("PATH").as_deref(),
            std::env::var_os("PATHEXT").as_deref(),
        );
        if let Some(path) = found {
            let ok = Command::new(&path)
                .args([
                    "-c",
                    "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)",
                ])
                .output()
                .map(|out| out.status.success())
                .unwrap_or(false);
            if ok {
                return path;
            }
        }
    }
    panic!("install Python 3 to run this test");
}

/// 读会话日志 `<home>/sessions/<id>.jsonl`，把每批里的事件按顺序摊平。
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

/// 测试扩展：顶替 `skills`，钩子 2 拒绝 `write`，钩子 1 每轮注入一句文字，`assemble` 交出 `tally` 工具。
struct TestExt {
    counts: Arc<Mutex<Vec<u64>>>,
}

impl Extension for TestExt {
    fn name(&self) -> &str {
        "skills"
    }

    fn assemble<'life0, 'life1, 'async_trait>(
        &'life0 self,
        ctx: &'life1 AssembleCtx,
    ) -> Pin<Box<dyn Future<Output = Result<Assembly, ExtError>> + Send + 'async_trait>>
    where
        'life0: 'async_trait,
        'life1: 'async_trait,
        Self: 'async_trait,
    {
        Box::pin(async move {
            let n = ctx
                .own_events
                .iter()
                .filter(|event| {
                    matches!(&event.body, EventBody::Custom { kind, .. } if kind == "tally")
                })
                .count() as u64;
            self.counts.lock().unwrap().push(n);
            Ok(Assembly {
                tools: vec![Arc::new(TallyTool {
                    counts: self.counts.clone(),
                })],
                ..Assembly::default()
            })
        })
    }

    fn before_model<'life0, 'life1, 'async_trait>(
        &'life0 self,
        _ctx: &'life1 HookCtx,
    ) -> Pin<Box<dyn Future<Output = Result<Vec<InboundDraft>, ExtError>> + Send + 'async_trait>>
    where
        'life0: 'async_trait,
        'life1: 'async_trait,
        Self: 'async_trait,
    {
        Box::pin(async move {
            Ok(vec![InboundDraft {
                origin: Origin::Extension {
                    name: "skills".to_string(),
                },
                content: vec![Block::Text {
                    text: "injected by the test extension".to_string(),
                }],
                labels: Labels::new(),
            }])
        })
    }

    fn before_tool<'life0, 'life1, 'life2, 'async_trait>(
        &'life0 self,
        _ctx: &'life1 HookCtx,
        call: &'life2 CallView,
    ) -> Pin<Box<dyn Future<Output = Result<Verdict, ExtError>> + Send + 'async_trait>>
    where
        'life0: 'async_trait,
        'life1: 'async_trait,
        'life2: 'async_trait,
        Self: 'async_trait,
    {
        Box::pin(async move {
            if call.name == "write" {
                Ok(Verdict::Deny {
                    reason: "the test extension blocks write".to_string(),
                })
            } else {
                Ok(Verdict::Allow {
                    reason: String::new(),
                })
            }
        })
    }
}

/// `tally` 工具：发一条 `Custom{kind: "tally"}`，把计数加一记进共享的 `counts`。
struct TallyTool {
    counts: Arc<Mutex<Vec<u64>>>,
}

impl Tool for TallyTool {
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "tally".to_string(),
            description: "counts".to_string(),
            parameters: serde_json::json!({"type": "object"}),
            annotations: None,
        }
    }

    fn inspect(&self, _args: &Json) -> Result<CallInfo, String> {
        Ok(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: Vec::new(),
            summary: "tally".to_string(),
        })
    }

    fn run<'life0, 'async_trait>(
        &'life0 self,
        ctx: ToolCtx,
        _args: Json,
    ) -> Pin<Box<dyn Future<Output = ToolOutcome> + Send + 'async_trait>>
    where
        'life0: 'async_trait,
        Self: 'async_trait,
    {
        Box::pin(async move {
            let _ = ctx.emit.emit("tally", serde_json::json!({"n": 1})).await;
            let mut counts = self.counts.lock().unwrap();
            let next = counts.last().copied().unwrap_or(0) + 1;
            counts.push(next);
            ToolOutcome::Ok {
                content: vec![Block::Text {
                    text: "counted".to_string(),
                }],
                labels: Labels::new(),
            }
        })
    }
}

/// 把 `loaded.registry.extensions` 里的 `skills` 换成测试扩展（`16-ci-and-gates.md#a6`）。
fn swap_skills(loaded: &mut open::Loaded, x: Arc<TestExt>) {
    let mut extensions = Table::new();
    for name in ["instructions", "permissions", "mcp"] {
        let ext = loaded
            .registry
            .extensions
            .get(name)
            .expect("a registered extension")
            .clone();
        extensions
            .add(
                name,
                ext,
                Source::Code {
                    package: "test".to_string(),
                },
            )
            .expect("add extension");
    }
    extensions
        .add(
            "skills",
            x,
            Source::Code {
                package: "test".to_string(),
            },
        )
        .expect("add skills");
    loaded.registry.extensions = extensions;
}

/// 走 `11-cli.md` 那 10 步开一次会话、跑一次性流程、收尾放锁，返回退出码。
async fn run_segment(env: &Env, argv: &[&str], x: Arc<TestExt>) -> Exit {
    let args = parse_args(argv);
    let mut loaded = open::load(
        &env.home,
        &env.work,
        &env.work,
        Some(env.user.as_path()),
        &args,
    )
    .expect("load config");
    swap_skills(&mut loaded, x);
    let opened = open::session(loaded, &args, Some(env.user.clone()), None)
        .await
        .expect("open session");
    let fresh = opened.fresh;
    let handle = opened.session.clone();
    let (sink, _out, _err) = sink(false);
    let feed = Feed::start(opened.session, sink, fresh)
        .await
        .expect("start feed");
    let exit = oneshot::run(feed, &args, fresh).await;
    let mut probe = handle.subscribe(1);
    drop(handle);
    drop(opened.runtime);
    let wait = async { while probe.next().await.is_some() {} };
    tokio::time::timeout(Duration::from_secs(10), wait)
        .await
        .expect("the driver did not stop within 10 seconds");
    exit
}

#[test]
fn a6_mcp() {
    let (_tmp, env) = prepare("mcp");
    let python = find_python();
    let fixture = Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/mcp_echo.py");
    let server = FakeModelServer::start(vec![
        tool_turn("echo__echo", r#"{"text":"hi"}"#),
        text_turn("ok"),
    ])
    .expect("start server");
    write_models(&env, &server, "OPEN_AGENT_TEST_KEY");
    write_config_mcp(&env, &python, &fixture);

    let output = spawn(&env, &["-p", "use echo", "--session-id", "a6m"]);
    let stderr = stderr_of(&output);
    assert_eq!(
        output.status.code(),
        Some(2),
        "mcp_call_ok: first run exit code: {stderr}"
    );

    let s = read_events(&env, "a6m")
        .iter()
        .find(|e| e["body"]["type"] == "Suspended" && e["body"]["reason"]["type"] == "Approval")
        .map(|e| e["seq"].as_u64().expect("mcp_call_ok: seq is a number"))
        .expect("mcp_call_ok: no Suspended Approval event");

    let output = spawn(&env, &["--resume", "a6m", "--approve", &s.to_string()]);
    let stderr = stderr_of(&output);
    assert_eq!(
        output.status.code(),
        Some(0),
        "mcp_call_ok: approve run exit code: {stderr}"
    );

    let ok = read_events(&env, "a6m").iter().any(|e| {
        e["body"]["type"] == "ToolResult"
            && e["body"]["status"] == "Ok"
            && e["body"]["content"] == serde_json::json!([{"type": "Text", "text": "hi"}])
    });
    assert!(ok, "mcp_call_ok: no Ok ToolResult with text hi");

    assert_eq!(
        server.requests().len(),
        2,
        "mcp_call_ok: exactly 2 requests"
    );
    server.stop().assert_script_exactly_used();
}

#[tokio::test]
async fn a6_extension() {
    let (_tmp, env) = prepare("extension");
    let server = FakeModelServer::start(vec![
        write_and_tally_turn(),
        text_turn("ok"),
        text_turn("ok"),
    ])
    .expect("start server");
    write_models(&env, &server, "CARGO_PKG_NAME");
    write_config_profile(&env);

    let counts = Arc::new(Mutex::new(Vec::new()));

    let exit = run_segment(
        &env,
        &["-p", "go", "--session-id", "a6x"],
        Arc::new(TestExt {
            counts: counts.clone(),
        }),
    )
    .await;
    assert_eq!(
        exit,
        Exit::Idle,
        "extension_denies_write: first run returned {exit:?}"
    );

    assert_eq!(
        *counts.lock().unwrap(),
        vec![0u64, 1u64],
        "extension_state_survives_reopen: first segment counts"
    );

    let exit = run_segment(
        &env,
        &["--resume", "a6x", "-p", "again"],
        Arc::new(TestExt {
            counts: counts.clone(),
        }),
    )
    .await;
    assert_eq!(
        exit,
        Exit::Idle,
        "extension_denies_write: second run returned {exit:?}"
    );

    assert_eq!(
        *counts.lock().unwrap(),
        vec![0u64, 1u64, 1u64],
        "extension_state_survives_reopen: reopened counts"
    );

    let events = read_events(&env, "a6x");

    let denied = events
        .iter()
        .find(|e| e["body"]["type"] == "ToolResult" && e["body"]["status"] == "Denied")
        .expect("extension_denies_write: no Denied ToolResult");
    assert_eq!(
        denied["body"]["content"],
        serde_json::json!([{"type": "Text", "text": "the test extension blocks write"}]),
        "extension_denies_write: deny reason"
    );
    let denied_call = denied["body"]["call"]
        .as_str()
        .expect("extension_denies_write: call is a string");
    let write_started = events.iter().any(|e| {
        e["body"]["type"] == "ToolStarted" && e["body"]["call"].as_str() == Some(denied_call)
    });
    assert!(
        !write_started,
        "extension_denies_write: write must not start"
    );
    assert!(
        !env.work.join("x.txt").exists(),
        "extension_denies_write: x.txt must not exist"
    );

    let requests = server.requests();
    assert_eq!(requests.len(), 3, "extension_injects: exactly 3 requests");
    for (i, req) in requests.iter().enumerate() {
        assert!(
            req.body_text.contains("injected by the test extension"),
            "extension_injects: request {i} body missing injection"
        );
    }

    let custom = events
        .iter()
        .filter(|e| {
            e["body"]["type"] == "Custom"
                && e["body"]["owner"] == "skills"
                && e["body"]["kind"] == "tally"
        })
        .collect::<Vec<_>>();
    assert_eq!(
        custom.len(),
        1,
        "extension_state_survives_reopen: exactly one Custom tally"
    );
    assert_eq!(
        custom[0]["body"]["data"],
        serde_json::json!({"n": 1}),
        "extension_state_survives_reopen: Custom tally data"
    );

    server.stop().assert_script_exactly_used();
}
