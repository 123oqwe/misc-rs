//! A2（`16-ci-and-gates.md#a2`）：模型调用进行中立刻停，再 `--continue` 接着做完。第一段在进程内走命令行的库
//! （`11-cli.md` 那 10 步），第二段起真程序。三个系统都跑。

use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::process::{Command, Output};
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use agent_cli::args::{parse, Args, Parsed};
use agent_cli::exit::Exit;
use agent_cli::feed::{Feed, Sink};
use agent_cli::oneshot;
use agent_cli::open;
use agent_runtime::CancelMode;
use agent_std::testkit::{FakeEnd, FakeModelServer, FakeTurn};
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
            "a2-stop-resume-{label}-{}-{count}-{nanos}",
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

/// 把 `models.toml` 写进全局目录，模型条目 `fake` 指向假模型服务器。密钥写 `CARGO_PKG_NAME`（`11-cli.md` 那 10 步第 2 步）。
fn write_models(env: &Env, server: &FakeModelServer) {
    let text = format!(
        "[models.fake]\n\
         vendor = \"test\"\n\
         protocol = \"openai_compat\"\n\
         id = \"fake-model\"\n\
         base_url = \"{}\"\n\
         key = {{ env = \"CARGO_PKG_NAME\" }}\n\
         window = 128000\n\
         price = {{ input = 0, output = 0, cache_read = 0, cache_write = 0 }}\n\
         caps = {{ images = false, parallel_tools = true, thinking = false }}\n",
        server.base_url()
    );
    std::fs::write(env.home.join("models.toml"), text).expect("write models.toml");
}

/// 把 `config.toml` 写进全局目录。
fn write_config(env: &Env) {
    std::fs::write(env.home.join("config.toml"), "model = \"fake\"\n").expect("write config.toml");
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

/// 轮询假模型服务器，直到收到 `want` 个请求（每 20 毫秒一次，最多 10 秒）。
async fn wait_for_requests(server: &FakeModelServer, want: usize) {
    let deadline = Instant::now() + Duration::from_secs(10);
    while server.requests().len() < want {
        assert!(
            Instant::now() < deadline,
            "timed out waiting for {want} request(s); got {}",
            server.requests().len()
        );
        tokio::time::sleep(Duration::from_millis(20)).await;
    }
}

/// 一直不回的一轮。
fn stall_turn() -> FakeTurn {
    FakeTurn::sse(&[]).with_end(FakeEnd::StallAfter(0))
}

/// 只回文字 `finished` 的一轮。
fn finished_turn() -> FakeTurn {
    FakeTurn::sse(&[
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{\"role\":\"assistant\",\"content\":\"finished\"},\"finish_reason\":null}]}\n\n",
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[{\"index\":0,\"delta\":{},\"finish_reason\":\"stop\"}]}\n\n",
        "data: {\"id\":\"chatcmpl-1\",\"object\":\"chat.completion.chunk\",\"created\":0,\"model\":\"fake-model\",\"choices\":[],\"usage\":{\"prompt_tokens\":1,\"completion_tokens\":1,\"total_tokens\":2}}\n\n",
        "data: [DONE]\n\n",
    ])
}

/// 会话日志的原文和按顺序摊平的全部事件。
struct Log {
    text: String,
    events: Vec<Value>,
}

/// 读 `<home>/sessions/a2.jsonl`，一批一行（`08-std-store-env.md#jsonl-line`）。
fn read_log(env: &Env) -> Log {
    let path = env.home.join("sessions").join("a2.jsonl");
    let text = std::fs::read_to_string(&path).expect("read the session log");
    let mut events = Vec::new();
    for line in text.lines() {
        let value: Value = serde_json::from_str(line).expect("a JSON log line");
        if let Some(list) = value["events"].as_array() {
            events.extend(list.iter().cloned());
        }
    }
    Log { text, events }
}

#[tokio::test]
async fn a2_stop_resume() {
    let (_tmp, env) = prepare("inproc");

    // 第一段：进程内走命令行的库，模型调用进行中立刻停。
    let server1 = FakeModelServer::start(vec![stall_turn()]).expect("start the first server");
    write_models(&env, &server1);
    write_config(&env);

    let args = parse_args(&["-p", "start", "--session-id", "a2"]);
    let loaded = open::load(
        &env.home,
        &env.work,
        &env.work,
        Some(env.user.as_path()),
        &args,
    )
    .expect("load config");
    let opened = open::session(loaded, &args, Some(env.user.clone()), None)
        .await
        .expect("open session");
    let fresh = opened.fresh;
    let handle = opened.session.clone();
    let (sink, _out, _err) = sink(false);
    let feed = Feed::start(opened.session, sink, fresh)
        .await
        .expect("start feed");
    let task = tokio::spawn(async move { oneshot::run(feed, &args, fresh).await });

    wait_for_requests(&server1, 1).await;

    // cancel_now_interrupted：立刻停，返回 Ok，`oneshot::run` 返回 `Interrupted`。
    let cancel = handle.cancel(CancelMode::Now).await;
    assert!(cancel.is_ok(), "cancel_now_interrupted: {cancel:?}");
    let exit = task.await.expect("the oneshot task");
    assert_eq!(exit, Exit::Interrupted, "cancel_now_interrupted");

    // 收尾、放锁（那 10 步第 10 步）。
    let mut probe = handle.subscribe(1);
    drop(handle);
    drop(opened.runtime);
    let wait = async { while probe.next().await.is_some() {} };
    tokio::time::timeout(Duration::from_secs(10), wait)
        .await
        .expect("the driver did not stop within 10 seconds");

    let l1 = read_log(&env);
    let suspended = l1.events.iter().any(|event| {
        event["body"]["type"] == "Suspended"
            && event["body"]["reason"]["type"] == "Interrupted"
            && event["body"]["reason"]["cause"]["type"] == "Cancelled"
    });
    assert!(
        suspended,
        "cancel_now_interrupted: no Suspended{{Interrupted{{Cancelled}}}}"
    );
    assert_eq!(server1.requests().len(), 1, "cancel_now_interrupted");
    server1.stop().assert_script_exactly_used();

    // 第二段：起真程序，`--resume a2 --continue`，换一个回文字 `finished` 的服务器。
    let server2 = FakeModelServer::start(vec![finished_turn()]).expect("start the second server");
    write_models(&env, &server2);

    let output = spawn(&env, &["--resume", "a2", "--continue"]);
    let stderr = stderr_of(&output);

    // continue_exit_zero：退出码 0；日志最后两条是 `AssistantMessage`（文字 `finished`）和 `Usage`。
    assert_eq!(
        output.status.code(),
        Some(0),
        "continue_exit_zero: {stderr}"
    );
    let l2 = read_log(&env);
    assert!(l2.events.len() >= 2, "continue_exit_zero");
    let assistant = &l2.events[l2.events.len() - 2];
    let usage = &l2.events[l2.events.len() - 1];
    assert_eq!(
        assistant["body"]["type"], "AssistantMessage",
        "continue_exit_zero"
    );
    assert_eq!(usage["body"]["type"], "Usage", "continue_exit_zero");
    let content = assistant["body"]["content"]
        .as_array()
        .expect("continue_exit_zero: content is an array");
    assert_eq!(content.len(), 1, "continue_exit_zero");
    assert_eq!(content[0]["type"], "Text", "continue_exit_zero");
    assert_eq!(content[0]["text"], "finished", "continue_exit_zero");

    // log_kept：L1 的每条事件按顺序原样是 L2 的开头，L2 比 L1 长。
    assert!(
        l2.text.starts_with(&l1.text),
        "log_kept: L1 is not an exact prefix of L2"
    );
    assert!(
        l2.text.len() > l1.text.len(),
        "log_kept: L2 is not longer than L1"
    );

    // one_new_request：第二个服务器正好收到 1 个请求。
    let second_requests = server2.requests();
    assert_eq!(second_requests.len(), 1, "one_new_request");

    // original_input_once：第二个服务器收到的请求里，role 是 user 且 content 是 start 的消息恰好 1 条。
    let messages = second_requests[0].body["messages"]
        .as_array()
        .expect("original_input_once: messages is an array");
    let original = messages
        .iter()
        .filter(|message| message["role"] == "user" && message["content"].as_str() == Some("start"))
        .count();
    assert_eq!(
        original, 1,
        "original_input_once: exactly one user message with content start"
    );
    server2.stop().assert_script_exactly_used();
}
