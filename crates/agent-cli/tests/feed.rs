//! 读更新（`11-cli.md#updates`、C1、C4、RT7、RT8）的进程内测试。运行时用 `agent_runtime::testkit` 的假件搭，
//! 输出写进内存缓冲（`11-cli.md#cli-tests-inproc`）。不起 `openagent` 进程，不发停止信号。

use std::collections::BTreeMap;
use std::future::Future;
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::pin::Pin;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use agent_cli::exit::Exit;
use agent_cli::feed::{Feed, Sink};
use agent_runtime::testkit::{
    FakeAction, FakeClock, FakeInspect, FakeProvider, FakeReply, FakeRun, FakeTool, FixedIds,
    FixtureExt, FixturePlan, MemEnv, MemStore,
};
use agent_runtime::{
    AskMode, Block, BudgetKind, CallId, CallInfo, CancelMode, Caps, Compat, Concurrency,
    EffectClass, Emitter, Env, EnvError, EnvFactory, Event, EventBody, FailClass, InboundDraft,
    Json, KeyRef, Labels, Limits, ModelDelta, ModelEntry, ModelError, ModelResponse, Names, Origin,
    Overrides, Price, Registry, ResumeCause, Runtime, RuntimeOptions, RuntimeParts, SecretError,
    Secrets, Session, SessionConfig, SessionId, Source, Status, StopCause, StopReason, Store,
    SuspendKind, Table, Timeouts, Tool, ToolCtx, ToolOutcome, ToolSpec, TruncateLimits, Update,
    UpdateStream, Usage, Verdict,
};
use agent_std::compact::none::NoneCompactor;

/// 内存里的输出：`Sink` 的 `out`、`err` 各放一个克隆，测试读手里的那个。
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

impl Buf {
    fn text(&self) -> String {
        String::from_utf8(self.0.lock().unwrap().clone()).unwrap()
    }
}

/// 第一次 `write` 会等到会话停稳的输出缓冲：模拟很慢的 stdout 消费者。
struct BlockingOut {
    buf: Buf,
    armed: Arc<AtomicBool>,
    blocked: bool,
    handle: Session,
}

impl Write for BlockingOut {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        if self.armed.load(Ordering::SeqCst) && !self.blocked {
            self.blocked = true;
            let deadline = Instant::now() + Duration::from_secs(10);
            loop {
                if self.handle.subscribe(1).settled().is_some() {
                    break;
                }
                if Instant::now() >= deadline {
                    panic!("settled did not become Some within 10 seconds");
                }
                std::thread::sleep(Duration::from_millis(10));
            }
        }
        self.buf.write(bytes)
    }

    fn flush(&mut self) -> io::Result<()> {
        self.buf.flush()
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

/// 测试用的密钥来源：谁问都给 `test-key`，不读环境变量。
struct TestSecrets;

impl Secrets for TestSecrets {
    fn get(&self, _key: &KeyRef) -> Result<String, SecretError> {
        Ok("test-key".to_string())
    }
}

fn code() -> Source {
    Source::Code {
        package: "test".to_string(),
    }
}

/// 模型条目 `fake`：协议名就是注册假 Provider 用的名字。
fn model_entry(protocol: &str) -> ModelEntry {
    ModelEntry {
        vendor: "test".to_string(),
        protocol: protocol.to_string(),
        id: "fake-model".to_string(),
        base_url: "http://127.0.0.1:9".to_string(),
        key: KeyRef::Env("OPEN_AGENT_TEST_KEY".to_string()),
        window: 128000,
        price: Price {
            input: 0,
            output: 0,
            cache_read: 0,
            cache_write: 0,
            above: None,
        },
        caps: Caps {
            images: false,
            parallel_tools: true,
            thinking: false,
        },
        compat: Compat::default(),
        options: BTreeMap::new(),
        timeouts: Timeouts::default(),
    }
}

/// 名字表：存储 `mem`、模型协议 `fake`、环境 `mem`、压缩器 `none`，加上给定的工具。
fn registry(
    store: Arc<MemStore>,
    provider: Arc<FakeProvider>,
    tools: Vec<Arc<FakeTool>>,
) -> Registry {
    let mut registry = Registry::new();
    registry.stores.add("mem", store, code()).unwrap();
    registry.providers.add("fake", provider, code()).unwrap();
    let envs: EnvFactory = Arc::new(
        |root: &Path, ro_roots: &[PathBuf]| -> Result<Arc<dyn Env>, EnvError> {
            Ok(Arc::new(MemEnv::with_ro_roots(
                root.to_path_buf(),
                ro_roots.to_vec(),
            )))
        },
    );
    registry.envs.add("mem", envs, code()).unwrap();
    registry
        .compactors
        .add("none", Arc::new(NoneCompactor), code())
        .unwrap();
    for tool in tools {
        let name = tool.spec().name.clone();
        registry.tools.add(&name, tool, code()).unwrap();
    }
    registry
}

fn runtime(registry: Registry) -> Runtime {
    let mut models = Table::new();
    models.add("fake", model_entry("fake"), code()).unwrap();
    let mut prompts = Table::new();
    prompts
        .add("system", "You are a test agent.".to_string(), code())
        .unwrap();
    Runtime::new(RuntimeParts {
        registry,
        models,
        prompts,
        clock: Arc::new(FakeClock::new(0)),
        ids: Arc::new(FixedIds::new(vec![SessionId("s1".to_string())])),
        secrets: Arc::new(TestSecrets),
        diagnostics: None,
        options: RuntimeOptions {
            ext: BTreeMap::new(),
            abort_grace_ms: 2000,
            truncate: TruncateLimits {
                max_lines: 2000,
                max_bytes: 50000,
            },
        },
    })
}

/// 开新会话 `s1`。`tools`、`extensions` 是要用的名字，`limits` 是上限。
async fn start(runtime: &Runtime, tools: &[&str], extensions: &[&str], limits: Limits) -> Session {
    runtime
        .start(SessionConfig {
            id: Some(SessionId("s1".to_string())),
            store: "mem".to_string(),
            root: std::env::temp_dir().join("openagent-inproc"),
            ro_roots: Vec::new(),
            names: Names {
                model: "fake".to_string(),
                effort: None,
                env: "mem".to_string(),
                compactor: "none".to_string(),
                tools: tools.iter().map(|name| name.to_string()).collect(),
                extensions: extensions.iter().map(|name| name.to_string()).collect(),
                profile: "default".to_string(),
                role: None,
            },
            limits,
            labels: Labels::new(),
            ask: AskMode::Suspend,
        })
        .await
        .unwrap()
}

fn usage() -> Usage {
    Usage {
        model: "fake".to_string(),
        served_by: "fake-model".to_string(),
        input_tokens: 1,
        output_tokens: 1,
        cache_read: 0,
        cache_write: 0,
        context_used: 2,
        context_window: 128000,
        cost_micros: 0,
        call: None,
    }
}

/// 只回文字 `text` 的一轮。
fn text_reply(text: &str) -> FakeReply {
    FakeReply::Respond {
        deltas: vec![ModelDelta::Text {
            text: text.to_string(),
        }],
        response: ModelResponse {
            content: vec![Block::Text {
                text: text.to_string(),
            }],
            stop: StopReason::EndTurn,
            served_by: "fake-model".to_string(),
            usage: usage(),
        },
    }
}

/// 调一个工具 `name`、参数 `args` 的一轮。块里的 `id` 随便写，内核会换成 `c<seq>_0`。
fn tool_reply(name: &str, args: Json) -> FakeReply {
    FakeReply::Respond {
        deltas: Vec::new(),
        response: ModelResponse {
            content: vec![Block::ToolCall {
                id: CallId("x".to_string()),
                name: name.to_string(),
                args,
                raw: None,
            }],
            stop: StopReason::ToolUse,
            served_by: "fake-model".to_string(),
            usage: usage(),
        },
    }
}

/// 一个假工具：`inspect` 照给的答，跑一次回 `ok`。
fn echo_tool(name: &str, inspect: FakeInspect) -> Arc<FakeTool> {
    let run = FakeRun {
        progress: Vec::new(),
        usage: None,
        action: FakeAction::Return {
            outcome: ToolOutcome::Ok {
                content: vec![Block::Text {
                    text: "ok".to_string(),
                }],
                labels: Labels::new(),
            },
        },
    };
    Arc::new(FakeTool::new(
        name,
        serde_json::json!({"type": "object"}),
        inspect,
        vec![run],
    ))
}

/// 每次 `run` 把 `ctx.emit` 的克隆存进 `emit`，回 `stashed`。工具名 `stash`。
#[derive(Default)]
struct StashTool {
    emit: Mutex<Option<Emitter>>,
}

impl Tool for StashTool {
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "stash".to_string(),
            description: "keeps its emitter".to_string(),
            parameters: serde_json::json!({"type": "object"}),
            annotations: None,
        }
    }

    fn inspect(&self, _args: &Json) -> Result<CallInfo, String> {
        Ok(CallInfo {
            concurrency: Concurrency::Exclusive,
            effect: EffectClass::ReadOnly,
            paths: Vec::new(),
            summary: "stash".to_string(),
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
            *self.emit.lock().unwrap() = Some(ctx.emit.clone());
            ToolOutcome::Ok {
                content: vec![Block::Text {
                    text: "stashed".to_string(),
                }],
                labels: Labels::new(),
            }
        })
    }
}

/// 读 `probe` 直到一条 `Settled`，返回它的状态；中途的事件都放进 `events`。最多等 10 秒，流断了或超时就失败。
async fn next_settled(probe: &mut UpdateStream, events: &mut Vec<Event>) -> Status {
    let wait = async {
        loop {
            match probe.next().await {
                Some(Ok(Update::Settled { status })) => return status,
                Some(Ok(Update::Event { event })) => events.push(event),
                Some(Ok(_)) => {}
                Some(Err(_)) | None => panic!("the probe stream ended before a Settled"),
            }
        }
    };
    tokio::time::timeout(std::time::Duration::from_secs(10), wait)
        .await
        .expect("no Settled within 10 seconds")
}

/// 等 `store` 的写锁放掉：驱动退出才会放，所以这里一直让出，直到 `lock` 成功。
async fn wait_lock_released(store: &Arc<MemStore>, id: &SessionId) {
    for _ in 0..100_000 {
        if store.lock(id).await.is_ok() {
            return;
        }
        tokio::task::yield_now().await;
    }
    panic!("lock never released");
}

#[tokio::test]
async fn send_text_human() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![text_reply("Hello!")]));
    let runtime = runtime(registry(store, provider.clone(), Vec::new()));
    let session = start(
        &runtime,
        &[],
        &[],
        Limits {
            max_steps: None,
            max_cost_micros: None,
        },
    )
    .await;
    let (sink, out, err) = sink(false);
    let mut feed = Feed::start(session, sink, true).await.unwrap();

    assert_eq!(feed.status(), &Status::Idle);
    assert_eq!(feed.id(), &SessionId("s1".to_string()));
    assert_eq!(feed.limits(), &Limits::default());

    let status = feed.send("hi").await.unwrap();
    assert_eq!(status, Status::Idle);
    assert_eq!(out.text(), "Hello!\n");
    assert_eq!(err.text(), "");
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn json_lines() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![text_reply("Hello!")]));
    let runtime = runtime(registry(store, provider.clone(), Vec::new()));
    let session = start(
        &runtime,
        &[],
        &[],
        Limits {
            max_steps: None,
            max_cost_micros: None,
        },
    )
    .await;
    let (sink, out, err) = sink(true);
    let mut feed = Feed::start(session, sink, true).await.unwrap();

    let status = feed.send("hi").await.unwrap();
    assert_eq!(status, Status::Idle);
    assert_eq!(err.text(), "");
    assert_eq!(provider.remaining(), 0);

    let text = out.text();
    let lines: Vec<&str> = text.lines().collect();
    assert!(!lines.is_empty());

    let mut last_event_seq: u64 = 0;
    let mut settled_count = 0;
    let mut saw_lagged = false;
    for (i, line) in lines.iter().enumerate() {
        assert!(
            line.starts_with("{\"v\":1,"),
            "line {i} does not start with v:1: {line}"
        );
        let value: serde_json::Value = serde_json::from_str(line).unwrap();
        assert_eq!(value["v"], 1);
        let typ = value["type"].as_str().unwrap();
        if i == 0 {
            assert_eq!(typ, "Event");
            assert_eq!(value["event"]["body"]["type"], "SessionStarted");
        }
        match typ {
            "Event" => {
                let seq = value["event"]["seq"].as_u64().unwrap();
                assert!(
                    seq > last_event_seq,
                    "event seq not strictly increasing: {seq}"
                );
                last_event_seq = seq;
            }
            "Settled" => {
                settled_count += 1;
                assert_eq!(i, lines.len() - 1, "Settled line is not the last line");
                assert_eq!(
                    value,
                    serde_json::json!({"v":1,"type":"Settled","status":{"type":"Idle"}})
                );
            }
            "Lagged" => saw_lagged = true,
            _ => {}
        }
    }
    assert_eq!(settled_count, 1);
    assert!(!saw_lagged, "Lagged lines must not appear");
}

#[tokio::test]
async fn resumed_session_prints_only_new_events() {
    let store = Arc::new(MemStore::new());

    let h: u64 = {
        let provider1 = Arc::new(FakeProvider::new(vec![text_reply("one")]));
        let runtime1 = runtime(registry(store.clone(), provider1.clone(), Vec::new()));
        let session1 = start(
            &runtime1,
            &[],
            &[],
            Limits {
                max_steps: None,
                max_cost_micros: None,
            },
        )
        .await;
        let (sink1, out1, err1) = sink(true);
        let mut feed1 = Feed::start(session1, sink1, true).await.unwrap();
        feed1.send("first").await.unwrap();
        let h = out1
            .text()
            .lines()
            .filter_map(|line| serde_json::from_str::<serde_json::Value>(line).ok())
            .filter(|v| v["type"] == "Event")
            .filter_map(|v| v["event"]["seq"].as_u64())
            .max()
            .unwrap();
        assert_eq!(err1.text(), "");
        assert_eq!(provider1.remaining(), 0);
        h
    };
    wait_lock_released(&store, &SessionId("s1".to_string())).await;

    let provider2 = Arc::new(FakeProvider::new(vec![text_reply("two")]));
    let runtime2 = runtime(registry(store.clone(), provider2.clone(), Vec::new()));
    let session2 = runtime2
        .open("mem", &SessionId("s1".to_string()), Overrides::default())
        .await
        .unwrap();
    let (sink2, out2, err2) = sink(true);
    let mut feed2 = Feed::start(session2, sink2, false).await.unwrap();
    let n0 = out2.text().lines().count();
    assert_eq!(n0, 0, "resumed session must not reprint history");

    feed2.send("again").await.unwrap();

    let text = out2.text();
    let lines: Vec<&str> = text.lines().collect();
    assert!(!lines.is_empty());
    let mut first_event = true;
    let mut last_line = "";
    for &line in &lines {
        let value: serde_json::Value = serde_json::from_str(line).unwrap();
        if value["type"] == "Event" {
            let seq = value["event"]["seq"].as_u64().unwrap();
            assert!(seq > h, "seq {seq} must exceed h={h}");
            if first_event {
                assert_eq!(value["event"]["body"]["type"], "Inbound");
                assert_eq!(value["event"]["body"]["content"][0]["text"], "again");
                first_event = false;
            }
        }
        last_line = line;
    }
    assert_eq!(
        last_line,
        "{\"v\":1,\"type\":\"Settled\",\"status\":{\"type\":\"Idle\"}}"
    );
    assert_eq!(err2.text(), "");
    assert_eq!(provider2.remaining(), 0);
}

#[tokio::test]
async fn approval_lookup() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![tool_reply(
        "echo",
        serde_json::json!({"text": "x"}),
    )]));
    let echo = echo_tool(
        "echo",
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Exclusive,
            effect: EffectClass::ReadOnly,
            paths: Vec::new(),
            summary: "echo".to_string(),
        }),
    );
    let mut registry = registry(store, provider.clone(), vec![echo.clone()]);
    registry
        .extensions
        .add(
            "gate",
            Arc::new(FixtureExt::new(
                "gate",
                FixturePlan {
                    verdict: Some(Verdict::Ask {
                        reason: "test".to_string(),
                    }),
                    ..FixturePlan::default()
                },
            )),
            code(),
        )
        .unwrap();
    let runtime = runtime(registry);
    let session = start(
        &runtime,
        &["echo"],
        &["gate"],
        Limits {
            max_steps: None,
            max_cost_micros: None,
        },
    )
    .await;
    let (sink, out, err) = sink(false);
    let mut feed = Feed::start(session, sink, true).await.unwrap();

    let status = feed.send("go").await;
    let n: u64 = match status {
        Ok(Status::Suspended {
            reason: SuspendKind::Approval { of },
        }) => of,
        other => panic!("expected Suspended Approval, got {other:?}"),
    };
    let m = n - 2;
    assert_eq!(feed.asks(n).len(), 1);
    assert_eq!(feed.asks(n)[0].call, CallId(format!("c{m}_0")));
    let call = feed.asks(n)[0].call.clone();
    assert_eq!(
        feed.tool_call(&call),
        Some(("echo", &serde_json::json!({"text": "x"})))
    );
    assert_eq!(feed.tool_call(&CallId("zz".to_string())), None);
    assert_eq!(feed.tool_call(&CallId(format!("c{m}_5"))), None);
    assert!(feed.asks(n + 100).is_empty());
    assert_eq!(echo.remaining(), 1);
    assert!(out.text().contains("[tool c"), "{}", out.text());
    assert!(
        out.text().contains("] echo {\"text\":\"x\"}\n"),
        "{}",
        out.text()
    );
    assert_eq!(err.text(), "");
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn rejected_command() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![text_reply("ok")]));
    let runtime = runtime(registry(store, provider.clone(), Vec::new()));
    let session = start(
        &runtime,
        &[],
        &[],
        Limits {
            max_steps: None,
            max_cost_micros: None,
        },
    )
    .await;
    let (sink, out, err) = sink(true);
    let mut feed = Feed::start(session, sink, true).await.unwrap();
    feed.send("hi").await.unwrap();
    let n1 = out.text().lines().count();

    let r = feed.resume(ResumeCause::Continue).await;
    let f = match r {
        Err(f) => f,
        Ok(_) => panic!("expected Err, got Ok"),
    };
    assert_eq!(f.line, "session 's1' has nothing to continue");
    assert_eq!(f.exit, Exit::Idle);

    let text = out.text();
    let lines: Vec<&str> = text.lines().collect();
    assert_eq!(lines.len(), n1 + 1);
    assert_eq!(
        lines.last().unwrap(),
        &"{\"v\":1,\"type\":\"Settled\",\"status\":{\"type\":\"Idle\"}}"
    );
    assert_eq!(feed.status(), &Status::Idle);
    assert_eq!(err.text(), "");
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn budget_and_limits() {
    let store = Arc::new(MemStore::new());
    let echo = echo_tool(
        "echo",
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Exclusive,
            effect: EffectClass::ReadOnly,
            paths: Vec::new(),
            summary: "echo".to_string(),
        }),
    );
    let provider = Arc::new(FakeProvider::new(vec![
        tool_reply("echo", serde_json::json!({})),
        text_reply("done"),
    ]));
    let runtime = runtime(registry(store, provider.clone(), vec![echo.clone()]));
    let session = start(
        &runtime,
        &["echo"],
        &[],
        Limits {
            max_steps: Some(1),
            max_cost_micros: Some(9_000_000),
        },
    )
    .await;
    let (sink, out, err) = sink(false);
    let mut feed = Feed::start(session, sink, true).await.unwrap();

    assert_eq!(
        feed.limits(),
        &Limits {
            max_steps: Some(1),
            max_cost_micros: Some(9_000_000)
        }
    );

    let s1 = feed.send("go").await.unwrap();
    assert_eq!(
        s1,
        Status::Suspended {
            reason: SuspendKind::Budget {
                kind: BudgetKind::Steps
            }
        }
    );
    assert!(
        out.text().contains("[stopped: step limit reached]\n"),
        "{}",
        out.text()
    );

    let s2 = feed
        .resume(ResumeCause::Budget {
            limits: Limits {
                max_steps: Some(3),
                max_cost_micros: Some(9_000_000),
            },
        })
        .await
        .unwrap();
    assert_eq!(s2, Status::Idle);
    assert_eq!(
        feed.limits(),
        &Limits {
            max_steps: Some(3),
            max_cost_micros: Some(9_000_000)
        }
    );
    assert!(out.text().ends_with("done\n"), "{}", out.text());
    assert_eq!(err.text(), "");
    assert_eq!(provider.remaining(), 0);
    assert_eq!(echo.remaining(), 0);
}

#[tokio::test]
async fn cancel_end() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(Vec::new()));
    let runtime = runtime(registry(store, provider.clone(), Vec::new()));
    let session = start(
        &runtime,
        &[],
        &[],
        Limits {
            max_steps: None,
            max_cost_micros: None,
        },
    )
    .await;
    let (sink, out, err) = sink(false);
    let mut feed = Feed::start(session, sink, true).await.unwrap();

    let a = feed.cancel(CancelMode::End).await.unwrap();
    assert_eq!(a, Status::Ended);
    assert_eq!(out.text(), "[session ended]\n");

    let b = feed.cancel(CancelMode::End).await;
    let c = feed.send("x").await;
    for result in [b, c] {
        let f = match result {
            Err(f) => f,
            Ok(_) => panic!("expected Err, got Ok"),
        };
        assert_eq!(f.line, "session 's1' has ended");
        assert_eq!(f.exit, Exit::Ended);
    }

    assert!(!feed.stopping());
    assert_eq!(err.text(), "");
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn stale_settled_ignored() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_reply("stash", serde_json::json!({})),
        text_reply("one"),
        FakeReply::Fail {
            error: ModelError {
                class: FailClass::Auth,
                message: "bad key".to_string(),
                usage: None,
            },
        },
    ]));
    let stash = Arc::new(StashTool::default());
    let mut registry = registry(store, provider.clone(), Vec::new());
    registry.tools.add("stash", stash.clone(), code()).unwrap();
    let runtime = runtime(registry);
    let session = start(
        &runtime,
        &["stash"],
        &[],
        Limits {
            max_steps: None,
            max_cost_micros: None,
        },
    )
    .await;

    let handle = session.clone();
    let (sink, out, err) = sink(false);
    let mut feed = Feed::start(session, sink, true).await.unwrap();

    let s1 = feed.send("first").await.unwrap();
    assert_eq!(s1, Status::Idle);

    let mut probe = handle.subscribe(1);
    let emitter = stash.emit.lock().unwrap().clone().unwrap();
    let r = emitter.emit("note", serde_json::json!({"n": 1})).await;
    assert_eq!(r, Ok(()));

    let mut events: Vec<Event> = Vec::new();
    let p = next_settled(&mut probe, &mut events).await;
    assert_eq!(p, Status::Idle);
    assert!(events.iter().any(|e| {
        matches!(
            &e.body,
            EventBody::Custom { kind, data, .. } if kind == "note" && data == &serde_json::json!({"n": 1})
        )
    }));

    let s2 = feed.send("second").await.unwrap();
    match &s2 {
        Status::Interrupted {
            cause: StopCause::Failed { class },
            ..
        } => {
            assert_eq!(*class, FailClass::Auth);
        }
        other => panic!("expected Interrupted Failed Auth, got {other:?}"),
    }
    assert_eq!(feed.status(), &s2);
    assert!(
        out.text().contains("[error Auth] bad key\n"),
        "{}",
        out.text()
    );
    assert_eq!(err.text(), "");
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn lagged_while_idle_then_send() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_reply("stash", serde_json::json!({})),
        text_reply("one"),
        text_reply("two"),
    ]));
    let stash = Arc::new(StashTool::default());
    let mut registry = registry(store, provider.clone(), Vec::new());
    registry.tools.add("stash", stash.clone(), code()).unwrap();
    let runtime = runtime(registry);
    let session = start(
        &runtime,
        &["stash"],
        &[],
        Limits {
            max_steps: None,
            max_cost_micros: None,
        },
    )
    .await;
    let handle = session.clone();
    let (sink, out, err) = sink(true);
    let mut feed = Feed::start(session, sink, true).await.unwrap();

    let s1 = feed.send("first").await.unwrap();
    assert_eq!(s1, Status::Idle);
    let printed = out.text().len();

    let h = handle.subscribe(1).head();
    let mut probe = handle.subscribe(h + 1);
    let emitter = stash.emit.lock().unwrap().clone().unwrap();
    for i in 0..1100 {
        emitter
            .emit("note", serde_json::json!({"n": i}))
            .await
            .unwrap();
    }
    match probe.next().await {
        Some(Ok(Update::Lagged { .. })) => {}
        other => panic!("expected Lagged, got {other:?}"),
    }

    let s2 = feed.send("second").await.unwrap();
    assert_eq!(s2, Status::Idle);
    assert_eq!(err.text(), "");

    let text = out.text();
    let mut seqs: Vec<u64> = Vec::new();
    for line in text.lines() {
        let value: serde_json::Value = serde_json::from_str(line).expect("a JSON line");
        match value["type"].as_str() {
            Some("Event") => {
                seqs.push(value["event"]["seq"].as_u64().expect("event.seq"));
            }
            Some("Settled") => {}
            Some("Progress") => {}
            Some("Lagged") => panic!("unexpected Lagged line: {line}"),
            other => panic!("unexpected line type {other:?}: {line}"),
        }
    }
    for pair in seqs.windows(2) {
        assert!(pair[0] < pair[1], "event seq not increasing: {seqs:?}");
    }
    let tail = &text[printed..];
    let tail_settled = tail
        .lines()
        .filter(|line| line.contains("\"type\":\"Settled\""))
        .count();
    assert_eq!(tail_settled, 1, "{tail}");
    let last = tail.lines().last().unwrap_or("");
    assert!(last.contains("\"type\":\"Settled\""), "last line: {last}");
    assert_eq!(feed.status(), &Status::Idle);
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn stream_stops_mid_command() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![text_reply("ok")]));
    let runtime = runtime(registry(store.clone(), provider.clone(), Vec::new()));
    let session = start(
        &runtime,
        &[],
        &[],
        Limits {
            max_steps: None,
            max_cost_micros: None,
        },
    )
    .await;
    let (sink, out, _err) = sink(true);
    let mut feed = Feed::start(session, sink, true).await.unwrap();
    let printed = out.text().len();
    store.fail_append(2);
    let result = feed.send("hi").await;
    let failure = match result {
        Err(failure) => failure,
        Ok(_) => panic!("expected Err, got Ok"),
    };
    assert!(
        failure.line.starts_with("the session stopped"),
        "line: {}",
        failure.line
    );
    assert_eq!(failure.exit, Exit::Interrupted);
    let text = out.text();
    let tail = &text[printed..];
    assert!(
        !tail.contains("\"type\":\"Settled\""),
        "unexpected Settled line: {tail}"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn lagged_during_turn_uses_settled() {
    let store = Arc::new(MemStore::new());
    let deltas: Vec<ModelDelta> = (0..2000)
        .map(|_| ModelDelta::Text {
            text: "x".to_string(),
        })
        .collect();
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas,
        response: ModelResponse {
            content: vec![Block::Text {
                text: "done".to_string(),
            }],
            stop: StopReason::EndTurn,
            served_by: "fake-model".to_string(),
            usage: usage(),
        },
    }]));
    let runtime = runtime(registry(store, provider.clone(), Vec::new()));
    let session = start(
        &runtime,
        &[],
        &[],
        Limits {
            max_steps: None,
            max_cost_micros: None,
        },
    )
    .await;
    let handle = session.clone();
    let buf = Buf::default();
    let err = Buf::default();
    let armed = Arc::new(AtomicBool::new(false));
    let sink = Sink {
        out: Box::new(BlockingOut {
            buf: buf.clone(),
            armed: armed.clone(),
            blocked: false,
            handle: handle.clone(),
        }),
        err: Box::new(err.clone()),
        json: true,
    };
    let mut feed = Feed::start(session, sink, true).await.unwrap();
    armed.store(true, Ordering::SeqCst);

    let status = feed.send("hi").await.unwrap();
    assert_eq!(status, Status::Idle);

    let text = buf.text();
    let lines: Vec<&str> = text.lines().collect();
    let mut seqs: Vec<u64> = Vec::new();
    let mut settled = 0;
    let mut last_type = String::new();
    for line in &lines {
        let value: serde_json::Value = serde_json::from_str(line).expect("a JSON line");
        last_type = value["type"].as_str().unwrap_or("").to_string();
        match value["type"].as_str() {
            Some("Event") => {
                seqs.push(value["event"]["seq"].as_u64().expect("event.seq"));
            }
            Some("Settled") => settled += 1,
            Some("Lagged") => panic!("unexpected Lagged line: {line}"),
            Some("Progress") => {}
            other => panic!("unexpected line type {other:?}: {line}"),
        }
    }
    assert_eq!(settled, 1);
    assert_eq!(last_type, "Settled");
    for pair in seqs.windows(2) {
        assert!(pair[0] < pair[1], "event seq not increasing: {seqs:?}");
    }
    assert_eq!(err.text(), "");
    assert_eq!(provider.remaining(), 0);
}

/// 第一次 `write` 会等到 `release` 置位的输出缓冲：让 `Feed` 在更新到达时不读流。
struct StallingOut {
    buf: Buf,
    armed: Arc<AtomicBool>,
    release: Arc<AtomicBool>,
    stalled: bool,
}

impl Write for StallingOut {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        if self.armed.load(Ordering::SeqCst)
            && !self.stalled
            && !self.release.load(Ordering::SeqCst)
        {
            self.stalled = true;
            let deadline = Instant::now() + Duration::from_secs(10);
            while !self.release.load(Ordering::SeqCst) {
                if Instant::now() >= deadline {
                    panic!("release was not set within 10 seconds");
                }
                std::thread::sleep(Duration::from_millis(5));
            }
        }
        self.buf.write(bytes)
    }

    fn flush(&mut self) -> io::Result<()> {
        self.buf.flush()
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn lagged_after_stop_uses_settled() {
    let store = Arc::new(MemStore::new());
    let burst = Arc::new(FakeTool::new(
        "burst",
        serde_json::json!({"type": "object"}),
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Exclusive,
            effect: EffectClass::ReadOnly,
            paths: Vec::new(),
            summary: "burst".to_string(),
        }),
        vec![FakeRun {
            progress: (0..1100).map(|i| format!("p{i}")).collect(),
            usage: None,
            action: FakeAction::Return {
                outcome: ToolOutcome::Ok {
                    content: vec![Block::Text {
                        text: "done".to_string(),
                    }],
                    labels: Labels::new(),
                },
            },
        }],
    ));
    let provider = Arc::new(FakeProvider::new(vec![
        tool_reply("burst", serde_json::json!({})),
        text_reply("done"),
    ]));
    let runtime = runtime(registry(
        store.clone(),
        provider.clone(),
        vec![burst.clone()],
    ));
    let session = start(
        &runtime,
        &["burst"],
        &[],
        Limits {
            max_steps: None,
            max_cost_micros: None,
        },
    )
    .await;
    let handle = session.clone();
    let buf = Buf::default();
    let err = Buf::default();
    let armed = Arc::new(AtomicBool::new(false));
    let release = Arc::new(AtomicBool::new(false));
    let sink = Sink {
        out: Box::new(StallingOut {
            buf: buf.clone(),
            armed: armed.clone(),
            release: release.clone(),
            stalled: false,
        }),
        err: Box::new(err.clone()),
        json: true,
    };
    let mut feed = Feed::start(session, sink, true).await.unwrap();
    let h0 = handle.subscribe(1).head();
    armed.store(true, Ordering::SeqCst);

    let send_task = tokio::spawn(async move { feed.send("hi").await });

    let deadline = Instant::now() + Duration::from_secs(10);
    loop {
        let probe = handle.subscribe(1);
        if probe.head() > h0 && probe.settled().is_some() {
            break;
        }
        assert!(
            Instant::now() < deadline,
            "the session did not settle within 10 seconds"
        );
        tokio::time::sleep(Duration::from_millis(5)).await;
    }

    store.fail_append(1);
    let kick = handle
        .send(
            InboundDraft {
                origin: Origin::User,
                content: vec![Block::Text {
                    text: "kick".to_string(),
                }],
                labels: Labels::new(),
            },
            None,
        )
        .await;
    assert!(kick.is_err(), "the kick should fail after the append error");

    release.store(true, Ordering::SeqCst);
    let result = send_task.await.expect("the feed task");
    assert_eq!(result, Ok(Status::Idle));
    assert_eq!(err.text(), "");
    assert_eq!(provider.remaining(), 0);
    assert_eq!(burst.remaining(), 0);
}
