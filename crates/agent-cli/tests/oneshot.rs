use std::collections::BTreeMap;
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

use agent_cli::args::{Args, Parsed};
use agent_cli::exit::Exit;
use agent_cli::feed::{Feed, Sink};
use agent_cli::oneshot;
use agent_runtime::testkit::{
    FakeAction, FakeClock, FakeInspect, FakeProvider, FakeReply, FakeRun, FakeTool, FixedIds,
    FixtureExt, FixturePlan, MemEnv, MemStore,
};
use agent_runtime::{
    AskMode, Block, CallId, CallInfo, Caps, Compat, Concurrency, EffectClass, Env, EnvError,
    EnvFactory, EventBody, Json, KeyRef, Labels, Limits, ModelDelta, ModelEntry, ModelResponse,
    Names, Overrides, Price, Registry, ResumeCause, Runtime, RuntimeOptions, RuntimeParts,
    SecretError, Secrets, Session, SessionConfig, SessionId, Source, StopReason, Store, Table,
    Timeouts, Tool, ToolOutcome, TruncateLimits, Usage, Verdict,
};
use agent_std::compact::none::NoneCompactor;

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

fn sink(json: bool) -> (Sink, Buf, Buf) {
    let (out, err) = (Buf::default(), Buf::default());
    let sink = Sink {
        out: Box::new(out.clone()),
        err: Box::new(err.clone()),
        json,
    };
    (sink, out, err)
}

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

fn gate_registry(
    store: Arc<MemStore>,
    provider: Arc<FakeProvider>,
    tools: Vec<Arc<FakeTool>>,
) -> Registry {
    let mut reg = registry(store, provider, tools);
    reg.extensions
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
    reg
}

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

fn parse(argv: &[&str]) -> Args {
    let argv: Vec<String> = argv.iter().map(|arg| arg.to_string()).collect();
    match agent_cli::args::parse(&argv).unwrap() {
        Parsed::Run(args) => args,
        Parsed::Print(_) => panic!("expected Run"),
    }
}

async fn wait_lock_released(store: &Arc<MemStore>, id: &SessionId) {
    for _ in 0..100_000 {
        if store.lock(id).await.is_ok() {
            return;
        }
        tokio::task::yield_now().await;
    }
    panic!("lock never released");
}

fn seq_id() -> SessionId {
    SessionId("s1".to_string())
}

#[tokio::test]
async fn budget_limits() {
    let current = Limits {
        max_steps: Some(1),
        max_cost_micros: Some(500_000),
    };
    let a = parse(&["--resume", "s1", "--continue"]);
    assert_eq!(oneshot::budget_limits(&a, &current), None);

    let b = parse(&["--resume", "s1", "--continue", "--max-steps", "3"]);
    assert_eq!(
        oneshot::budget_limits(&b, &current),
        Some(Limits {
            max_steps: Some(3),
            max_cost_micros: Some(500_000),
        })
    );

    let c_current = Limits {
        max_steps: Some(1),
        max_cost_micros: None,
    };
    let c = parse(&["--resume", "s1", "--continue", "--max-cost", "0.5"]);
    assert_eq!(
        oneshot::budget_limits(&c, &c_current),
        Some(Limits {
            max_steps: Some(1),
            max_cost_micros: Some(500_000),
        })
    );

    let d = parse(&[
        "--resume",
        "s1",
        "--continue",
        "--max-steps",
        "4",
        "--max-cost",
        "2",
    ]);
    assert_eq!(
        oneshot::budget_limits(&d, &current),
        Some(Limits {
            max_steps: Some(4),
            max_cost_micros: Some(2_000_000),
        })
    );
}

#[tokio::test]
async fn prompt_text() {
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
    let (sk, out, err) = sink(false);
    let feed = Feed::start(session, sk, true).await.unwrap();

    let exit = oneshot::run(feed, &parse(&["-p", "hi"]), true).await;

    assert_eq!(exit, Exit::Idle);
    assert_eq!(out.text(), "Hello!\n");
    assert_eq!(err.text(), "");
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn nothing_to_continue_json() {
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
    let (sk, out, err) = sink(true);
    let feed = Feed::start(session, sk, true).await.unwrap();
    let n0 = out.text().lines().count();

    let exit = oneshot::run(
        feed,
        &parse(&["--resume", "s1", "--continue", "--json"]),
        true,
    )
    .await;

    assert_eq!(exit, Exit::Idle);
    assert_eq!(
        err.text(),
        "openagent: session 's1' has nothing to continue\n"
    );
    let text = out.text();
    let lines: Vec<&str> = text.lines().collect();
    assert_eq!(lines.len(), n0 + 1);
    assert_eq!(
        *lines.last().unwrap(),
        "{\"v\":1,\"type\":\"Settled\",\"status\":{\"type\":\"Idle\"}}"
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn approve_across_runs() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_reply("echo", serde_json::json!({"text": "x"})),
        text_reply("done"),
    ]));
    let echo = echo_tool(
        "echo",
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Exclusive,
            effect: EffectClass::ReadOnly,
            paths: Vec::new(),
            summary: "echo".to_string(),
        }),
    );

    let n: u64 = {
        let mut reg = registry(store.clone(), provider.clone(), vec![echo.clone()]);
        reg.extensions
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
        let runtime1 = runtime(reg);
        let session = start(
            &runtime1,
            &["echo"],
            &["gate"],
            Limits {
                max_steps: None,
                max_cost_micros: None,
            },
        )
        .await;
        let (sk, out, err) = sink(false);
        let feed = Feed::start(session, sk, true).await.unwrap();
        let exit = oneshot::run(feed, &parse(&["--session-id", "s1", "-p", "go"]), true).await;
        assert_eq!(exit, Exit::Approval);
        let text = out.text();
        assert!(text.contains("[approval] call c"), "{text}");
        assert!(text.contains(" wants to run echo\n"), "{text}");
        let err_text = err.text();
        let last = err_text.lines().last().unwrap().to_string();
        let n: u64 = last
            .split("at seq ")
            .nth(1)
            .unwrap()
            .split(';')
            .next()
            .unwrap()
            .parse()
            .unwrap();
        assert_eq!(
            last,
            format!(
                "openagent: waiting for approval at seq {n}; continue with --resume s1 --approve {n} or --reject {n}"
            )
        );
        assert_eq!(echo.remaining(), 1);
        assert_eq!(provider.remaining(), 1);
        n
    };
    wait_lock_released(&store, &seq_id()).await;

    let mut reg = registry(store.clone(), provider.clone(), vec![echo.clone()]);
    reg.extensions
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
    let runtime2 = runtime(reg);
    let session = runtime2
        .open("mem", &seq_id(), Overrides::default())
        .await
        .unwrap();
    let (sk, out2, err2) = sink(false);
    let feed = Feed::start(session, sk, false).await.unwrap();
    let n_text = n.to_string();
    let exit = oneshot::run(
        feed,
        &parse(&["--resume", "s1", "--approve", &n_text]),
        false,
    )
    .await;

    assert_eq!(exit, Exit::Idle);
    assert!(out2.text().contains("] ok\n"), "{}", out2.text());
    assert!(out2.text().ends_with("done\n"), "{}", out2.text());
    assert_eq!(err2.text(), "");
    assert_eq!(echo.remaining(), 0);
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn approval_seq_checks() {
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
    let n: u64 = {
        let mut reg = registry(store.clone(), provider.clone(), vec![echo.clone()]);
        reg.extensions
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
        let runtime1 = runtime(reg);
        let session = start(
            &runtime1,
            &["echo"],
            &["gate"],
            Limits {
                max_steps: None,
                max_cost_micros: None,
            },
        )
        .await;
        let (sk, _out, err) = sink(false);
        let feed = Feed::start(session, sk, true).await.unwrap();
        let exit = oneshot::run(feed, &parse(&["--session-id", "s1", "-p", "go"]), true).await;
        assert_eq!(exit, Exit::Approval);
        let last = err.text().lines().last().unwrap().to_string();
        last.split("at seq ")
            .nth(1)
            .unwrap()
            .split(';')
            .next()
            .unwrap()
            .parse()
            .unwrap()
    };
    wait_lock_released(&store, &seq_id()).await;

    let mut reg = registry(store.clone(), provider.clone(), vec![echo.clone()]);
    reg.extensions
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
    let runtime_a = runtime(reg);
    let session = runtime_a
        .open("mem", &seq_id(), Overrides::default())
        .await
        .unwrap();
    let (sk, _out_a, err_a) = sink(false);
    let feed = Feed::start(session, sk, false).await.unwrap();
    let wrong = (n + 100).to_string();
    let exit_a = oneshot::run(
        feed,
        &parse(&["--resume", "s1", "--approve", &wrong]),
        false,
    )
    .await;
    assert_eq!(exit_a, Exit::Approval);
    assert_eq!(
        err_a.text().lines().last().unwrap(),
        format!(
            "openagent: session 's1' is waiting for approval at seq {n}, not {}",
            n + 100
        )
    );
    assert_eq!(echo.remaining(), 1);
    assert_eq!(provider.remaining(), 0);
    drop(runtime_a);

    let store_b = Arc::new(MemStore::new());
    let provider_b = Arc::new(FakeProvider::new(vec![text_reply("hi")]));
    let exit_b1 = {
        let runtime_b1 = runtime(registry(store_b.clone(), provider_b.clone(), Vec::new()));
        let session = start(
            &runtime_b1,
            &[],
            &[],
            Limits {
                max_steps: None,
                max_cost_micros: None,
            },
        )
        .await;
        let (sk, _out_b1, _err_b1) = sink(false);
        let feed = Feed::start(session, sk, true).await.unwrap();
        oneshot::run(feed, &parse(&["-p", "hello"]), true).await
    };
    assert_eq!(exit_b1, Exit::Idle);
    wait_lock_released(&store_b, &seq_id()).await;

    let runtime_b2 = runtime(registry(store_b.clone(), provider_b.clone(), Vec::new()));
    let session = runtime_b2
        .open("mem", &seq_id(), Overrides::default())
        .await
        .unwrap();
    let (sk, _out_b2, err_b2) = sink(false);
    let feed = Feed::start(session, sk, false).await.unwrap();
    let exit_b2 = oneshot::run(feed, &parse(&["--resume", "s1", "--reject", "5"]), false).await;
    assert_eq!(exit_b2, Exit::Idle);
    assert_eq!(
        err_b2.text().lines().last().unwrap(),
        "openagent: session 's1' is not waiting for approval"
    );
    assert_eq!(provider_b.remaining(), 0);
    assert_eq!(provider.remaining(), 0);
}

fn has_text(blocks: &[Block], want: &str) -> bool {
    blocks
        .iter()
        .any(|block| matches!(block, Block::Text { text } if text == want))
}

#[tokio::test]
async fn prompt_then_approve_order() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        tool_reply("echo", serde_json::json!({"text": "x"})),
        text_reply("done"),
    ]));
    let echo = echo_tool(
        "echo",
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Exclusive,
            effect: EffectClass::ReadOnly,
            paths: Vec::new(),
            summary: "echo".to_string(),
        }),
    );
    let n: u64 = {
        let mut reg = registry(store.clone(), provider.clone(), vec![echo.clone()]);
        reg.extensions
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
        let runtime1 = runtime(reg);
        let session = start(
            &runtime1,
            &["echo"],
            &["gate"],
            Limits {
                max_steps: None,
                max_cost_micros: None,
            },
        )
        .await;
        let (sk, _out, err) = sink(false);
        let feed = Feed::start(session, sk, true).await.unwrap();
        let exit = oneshot::run(feed, &parse(&["--session-id", "s1", "-p", "go"]), true).await;
        assert_eq!(exit, Exit::Approval);
        let last = err.text().lines().last().unwrap().to_string();
        last.split("at seq ")
            .nth(1)
            .unwrap()
            .split(';')
            .next()
            .unwrap()
            .parse()
            .unwrap()
    };
    wait_lock_released(&store, &seq_id()).await;

    let mut reg = registry(store.clone(), provider.clone(), vec![echo.clone()]);
    reg.extensions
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
    let runtime2 = runtime(reg);
    let session = runtime2
        .open("mem", &seq_id(), Overrides::default())
        .await
        .unwrap();
    let (sk, _out, _err) = sink(false);
    let feed = Feed::start(session, sk, false).await.unwrap();
    let n_text = n.to_string();
    let exit = oneshot::run(
        feed,
        &parse(&["--resume", "s1", "-p", "note", "--approve", &n_text]),
        false,
    )
    .await;
    assert_eq!(exit, Exit::Idle);
    let log = store.read(&seq_id(), 1).await.unwrap();
    let inbound = log
        .iter()
        .find_map(|event| match &event.body {
            EventBody::Inbound { content, .. } if has_text(content, "note") => Some(event.seq),
            _ => None,
        })
        .expect("Inbound for the prompt");
    let resumed = log
        .iter()
        .find_map(|event| match &event.body {
            EventBody::Resumed {
                cause: ResumeCause::Approval { .. },
            } => Some(event.seq),
            _ => None,
        })
        .expect("Resumed{Approval}");
    assert!(
        inbound < resumed,
        "Inbound seq {inbound} should come before Resumed seq {resumed}"
    );
    assert_eq!(echo.remaining(), 0);
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn budget_continue_keeps_other_limit() {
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
        text_reply("ok"),
    ]));
    let exit1 = {
        let runtime1 = runtime(registry(
            store.clone(),
            provider.clone(),
            vec![echo.clone()],
        ));
        let session = start(
            &runtime1,
            &["echo"],
            &[],
            Limits {
                max_steps: Some(1),
                max_cost_micros: Some(9_000_000),
            },
        )
        .await;
        let (sk, _out1, err1) = sink(false);
        let feed = Feed::start(session, sk, true).await.unwrap();
        let exit = oneshot::run(feed, &parse(&["--session-id", "s1", "-p", "go"]), true).await;
        assert_eq!(
            err1.text().lines().last().unwrap(),
            "openagent: session 's1' stopped at its step limit; continue with --resume s1 --continue --max-steps <n>"
        );
        exit
    };
    assert_eq!(exit1, Exit::Budget);
    wait_lock_released(&store, &seq_id()).await;

    let runtime2 = runtime(registry(
        store.clone(),
        provider.clone(),
        vec![echo.clone()],
    ));
    let session = runtime2
        .open("mem", &seq_id(), Overrides::default())
        .await
        .unwrap();
    let (sk, out2, err2) = sink(true);
    let feed = Feed::start(session, sk, false).await.unwrap();
    let exit2 = oneshot::run(
        feed,
        &parse(&["--resume", "s1", "--continue", "--max-steps", "3", "--json"]),
        false,
    )
    .await;

    assert_eq!(exit2, Exit::Idle);
    let text = out2.text();
    let lines: Vec<&str> = text.lines().collect();
    let resumed = lines
        .iter()
        .filter_map(|line| serde_json::from_str::<serde_json::Value>(line).ok())
        .find(|value| value["type"] == "Event" && value["event"]["body"]["type"] == "Resumed")
        .expect("a Resumed event line");
    assert_eq!(
        resumed["event"]["body"]["cause"],
        serde_json::json!({"type": "Budget", "limits": {"max_steps": 3, "max_cost_micros": 9000000}})
    );
    assert_eq!(
        *lines.last().unwrap(),
        "{\"v\":1,\"type\":\"Settled\",\"status\":{\"type\":\"Idle\"}}"
    );
    assert_eq!(err2.text(), "");
    assert_eq!(provider.remaining(), 0);
    assert_eq!(echo.remaining(), 0);
}

#[tokio::test]
async fn need_budget() {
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
    let provider = Arc::new(FakeProvider::new(vec![tool_reply(
        "echo",
        serde_json::json!({}),
    )]));
    let exit1 = {
        let runtime1 = runtime(registry(
            store.clone(),
            provider.clone(),
            vec![echo.clone()],
        ));
        let session = start(
            &runtime1,
            &["echo"],
            &[],
            Limits {
                max_steps: Some(1),
                max_cost_micros: None,
            },
        )
        .await;
        let (sk, _out1, err1) = sink(false);
        let feed = Feed::start(session, sk, true).await.unwrap();
        let exit = oneshot::run(feed, &parse(&["--session-id", "s1", "-p", "go"]), true).await;
        assert_eq!(
            err1.text().lines().last().unwrap(),
            "openagent: session 's1' stopped at its step limit; continue with --resume s1 --continue --max-steps <n>"
        );
        exit
    };
    assert_eq!(exit1, Exit::Budget);
    wait_lock_released(&store, &seq_id()).await;

    let runtime2 = runtime(registry(
        store.clone(),
        provider.clone(),
        vec![echo.clone()],
    ));
    let session = runtime2
        .open("mem", &seq_id(), Overrides::default())
        .await
        .unwrap();
    let (sk, _out2, err2) = sink(false);
    let feed = Feed::start(session, sk, false).await.unwrap();
    let exit2 = oneshot::run(
        feed,
        &parse(&["--resume", "s1", "--continue", "--max-cost", "1"]),
        false,
    )
    .await;

    assert_eq!(exit2, Exit::Budget);
    let err_text = err2.text();
    assert_eq!(
        err_text.lines().last().unwrap(),
        "openagent: the new limits must be higher than what session 's1' has already used"
    );
    assert!(
        !err_text.contains("stopped at its step limit"),
        "{err_text}"
    );
    assert_eq!(provider.remaining(), 0);
    assert_eq!(echo.remaining(), 0);
}

#[tokio::test]
async fn end() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(Vec::new()));
    let (out_a, exit_a) = {
        let runtime1 = runtime(registry(store.clone(), provider.clone(), Vec::new()));
        let session = start(
            &runtime1,
            &[],
            &[],
            Limits {
                max_steps: None,
                max_cost_micros: None,
            },
        )
        .await;
        let (sk, out, _err) = sink(false);
        let feed = Feed::start(session, sk, true).await.unwrap();
        let exit = oneshot::run(feed, &parse(&["--session-id", "s1", "--end"]), true).await;
        (out, exit)
    };
    assert_eq!(exit_a, Exit::Ended);
    assert_eq!(out_a.text(), "[session ended]\n");
    wait_lock_released(&store, &seq_id()).await;

    let runtime2 = runtime(registry(store.clone(), provider.clone(), Vec::new()));
    let session = runtime2
        .open("mem", &seq_id(), Overrides::default())
        .await
        .unwrap();
    let (sk, out_b, err_b) = sink(true);
    let feed = Feed::start(session, sk, false).await.unwrap();
    let exit_b = oneshot::run(feed, &parse(&["--resume", "s1", "--end", "--json"]), false).await;

    assert_eq!(exit_b, Exit::Ended);
    assert_eq!(err_b.text(), "openagent: session 's1' has ended\n");
    assert_eq!(
        out_b.text().lines().last().unwrap(),
        "{\"v\":1,\"type\":\"Settled\",\"status\":{\"type\":\"Ended\"}}"
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn no_command_json_settled() {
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
    let n: u64 = {
        let rt = runtime(gate_registry(
            store.clone(),
            provider.clone(),
            vec![echo.clone()],
        ));
        let session = start(
            &rt,
            &["echo"],
            &["gate"],
            Limits {
                max_steps: None,
                max_cost_micros: None,
            },
        )
        .await;
        let (sk, _out, err) = sink(false);
        let feed = Feed::start(session, sk, true).await.unwrap();
        let exit = oneshot::run(feed, &parse(&["--session-id", "s1", "-p", "go"]), true).await;
        assert_eq!(exit, Exit::Approval);
        let last = err.text().lines().last().unwrap().to_string();
        last.split("at seq ")
            .nth(1)
            .unwrap()
            .split(';')
            .next()
            .unwrap()
            .parse()
            .unwrap()
    };
    wait_lock_released(&store, &seq_id()).await;

    let unused = Arc::new(FakeProvider::new(vec![text_reply("must not be called")]));
    let rt = runtime(gate_registry(
        store.clone(),
        unused.clone(),
        vec![echo.clone()],
    ));
    let session = rt
        .open("mem", &seq_id(), Overrides::default())
        .await
        .unwrap();
    let (sk, out_a, err_a) = sink(true);
    let feed = Feed::start(session, sk, false).await.unwrap();
    let wrong = (n + 100).to_string();
    let exit = oneshot::run(
        feed,
        &parse(&["--resume", "s1", "--approve", &wrong, "--json"]),
        false,
    )
    .await;
    assert_eq!(exit, Exit::Approval);
    assert_eq!(
        err_a.text().lines().last().unwrap(),
        format!(
            "openagent: session 's1' is waiting for approval at seq {n}, not {}",
            n + 100
        )
    );
    assert_eq!(
        out_a.text().lines().last().unwrap(),
        format!(
            "{{\"v\":1,\"type\":\"Settled\",\"status\":{{\"type\":\"Suspended\",\"reason\":{{\"type\":\"Approval\",\"of\":{n}}}}}}}"
        )
    );
    assert_eq!(unused.requests().len(), 0);
    drop(rt);
    wait_lock_released(&store, &seq_id()).await;

    let store_b = Arc::new(MemStore::new());
    let unused_b = Arc::new(FakeProvider::new(vec![text_reply("must not be called")]));
    let rt_b = runtime(registry(store_b, unused_b.clone(), Vec::new()));
    let session = start(
        &rt_b,
        &[],
        &[],
        Limits {
            max_steps: None,
            max_cost_micros: None,
        },
    )
    .await;
    let (sk, out_b, err_b) = sink(true);
    let feed = Feed::start(session, sk, true).await.unwrap();
    let exit = oneshot::run(
        feed,
        &parse(&["--resume", "s1", "--reject", "5", "--json"]),
        true,
    )
    .await;
    assert_eq!(exit, Exit::Idle);
    assert_eq!(
        err_b.text().lines().last().unwrap(),
        "openagent: session 's1' is not waiting for approval"
    );
    assert_eq!(
        out_b.text().lines().last().unwrap(),
        "{\"v\":1,\"type\":\"Settled\",\"status\":{\"type\":\"Idle\"}}"
    );
    assert_eq!(unused_b.requests().len(), 0);
}

#[tokio::test]
async fn continue_without_command() {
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
    let n: u64 = {
        let rt = runtime(gate_registry(
            store.clone(),
            provider.clone(),
            vec![echo.clone()],
        ));
        let session = start(
            &rt,
            &["echo"],
            &["gate"],
            Limits {
                max_steps: None,
                max_cost_micros: None,
            },
        )
        .await;
        let (sk, _out, err) = sink(false);
        let feed = Feed::start(session, sk, true).await.unwrap();
        let exit = oneshot::run(feed, &parse(&["--session-id", "s1", "-p", "go"]), true).await;
        assert_eq!(exit, Exit::Approval);
        let last = err.text().lines().last().unwrap().to_string();
        last.split("at seq ")
            .nth(1)
            .unwrap()
            .split(';')
            .next()
            .unwrap()
            .parse()
            .unwrap()
    };
    wait_lock_released(&store, &seq_id()).await;

    let unused = Arc::new(FakeProvider::new(vec![text_reply("must not be called")]));
    let rt = runtime(gate_registry(
        store.clone(),
        unused.clone(),
        vec![echo.clone()],
    ));
    let session = rt
        .open("mem", &seq_id(), Overrides::default())
        .await
        .unwrap();
    let (sk, out, err) = sink(false);
    let feed = Feed::start(session, sk, false).await.unwrap();
    let exit = oneshot::run(feed, &parse(&["--resume", "s1", "--continue"]), false).await;
    assert_eq!(exit, Exit::Approval);
    assert!(out.text().contains("[approval] call c"), "{}", out.text());
    assert!(
        out.text().contains(" wants to run echo\n"),
        "{}",
        out.text()
    );
    assert_eq!(
        err.text().lines().last().unwrap(),
        format!(
            "openagent: waiting for approval at seq {n}; continue with --resume s1 --approve {n} or --reject {n}"
        )
    );
    assert_eq!(unused.requests().len(), 0);
    drop(rt);
    wait_lock_released(&store, &seq_id()).await;

    let unused_json = Arc::new(FakeProvider::new(vec![text_reply("must not be called")]));
    let rt = runtime(gate_registry(
        store.clone(),
        unused_json.clone(),
        vec![echo.clone()],
    ));
    let session = rt
        .open("mem", &seq_id(), Overrides::default())
        .await
        .unwrap();
    let (sk, out, err) = sink(true);
    let feed = Feed::start(session, sk, false).await.unwrap();
    let exit = oneshot::run(
        feed,
        &parse(&["--resume", "s1", "--continue", "--json"]),
        false,
    )
    .await;
    assert_eq!(exit, Exit::Approval);
    assert_eq!(err.text(), "");
    assert_eq!(
        out.text().lines().last().unwrap(),
        format!(
            "{{\"v\":1,\"type\":\"Settled\",\"status\":{{\"type\":\"Suspended\",\"reason\":{{\"type\":\"Approval\",\"of\":{n}}}}}}}"
        )
    );
    assert_eq!(unused_json.requests().len(), 0);
    drop(rt);
    wait_lock_released(&store, &seq_id()).await;

    let store_b = Arc::new(MemStore::new());
    let setup_provider = Arc::new(FakeProvider::new(vec![tool_reply(
        "echo",
        serde_json::json!({}),
    )]));
    let exit = {
        let rt = runtime(registry(
            store_b.clone(),
            setup_provider.clone(),
            vec![echo.clone()],
        ));
        let session = start(
            &rt,
            &["echo"],
            &[],
            Limits {
                max_steps: Some(1),
                max_cost_micros: None,
            },
        )
        .await;
        let (sk, _out, _err) = sink(false);
        let feed = Feed::start(session, sk, true).await.unwrap();
        let exit = oneshot::run(feed, &parse(&["--session-id", "s1", "-p", "go"]), true).await;
        drop(rt);
        wait_lock_released(&store_b, &seq_id()).await;
        exit
    };
    assert_eq!(exit, Exit::Budget);

    let unused = Arc::new(FakeProvider::new(vec![text_reply("must not be called")]));
    let rt = runtime(registry(
        store_b.clone(),
        unused.clone(),
        vec![echo.clone()],
    ));
    let session = rt
        .open("mem", &seq_id(), Overrides::default())
        .await
        .unwrap();
    let (sk, _out, err) = sink(false);
    let feed = Feed::start(session, sk, false).await.unwrap();
    let exit = oneshot::run(feed, &parse(&["--resume", "s1", "--continue"]), false).await;
    assert_eq!(exit, Exit::Budget);
    assert_eq!(
        err.text().lines().last().unwrap(),
        "openagent: session 's1' stopped at its step limit; continue with --resume s1 --continue --max-steps <n>"
    );
    assert_eq!(unused.requests().len(), 0);
    drop(rt);
    wait_lock_released(&store_b, &seq_id()).await;

    let unused_json = Arc::new(FakeProvider::new(vec![text_reply("must not be called")]));
    let rt = runtime(registry(store_b.clone(), unused_json.clone(), vec![echo]));
    let session = rt
        .open("mem", &seq_id(), Overrides::default())
        .await
        .unwrap();
    let (sk, out, err) = sink(true);
    let feed = Feed::start(session, sk, false).await.unwrap();
    let exit = oneshot::run(
        feed,
        &parse(&["--resume", "s1", "--continue", "--json"]),
        false,
    )
    .await;
    assert_eq!(exit, Exit::Budget);
    assert_eq!(err.text(), "");
    assert_eq!(
        out.text().lines().last().unwrap(),
        "{\"v\":1,\"type\":\"Settled\",\"status\":{\"type\":\"Suspended\",\"reason\":{\"type\":\"Budget\",\"kind\":{\"type\":\"Steps\"}}}}"
    );
    assert_eq!(unused_json.requests().len(), 0);
    drop(rt);
    wait_lock_released(&store_b, &seq_id()).await;

    let store_c = Arc::new(MemStore::new());
    let setup_provider = Arc::new(FakeProvider::new(Vec::new()));
    let exit = {
        let rt = runtime(registry(
            store_c.clone(),
            setup_provider.clone(),
            Vec::new(),
        ));
        let session = start(
            &rt,
            &[],
            &[],
            Limits {
                max_steps: None,
                max_cost_micros: None,
            },
        )
        .await;
        let (sk, _out, _err) = sink(false);
        let feed = Feed::start(session, sk, true).await.unwrap();
        let exit = oneshot::run(feed, &parse(&["--session-id", "s1", "--end"]), true).await;
        drop(rt);
        wait_lock_released(&store_c, &seq_id()).await;
        exit
    };
    assert_eq!(exit, Exit::Ended);

    let unused = Arc::new(FakeProvider::new(vec![text_reply("must not be called")]));
    let rt = runtime(registry(store_c.clone(), unused.clone(), Vec::new()));
    let session = rt
        .open("mem", &seq_id(), Overrides::default())
        .await
        .unwrap();
    let (sk, _out, err) = sink(false);
    let feed = Feed::start(session, sk, false).await.unwrap();
    let exit = oneshot::run(feed, &parse(&["--resume", "s1", "--continue"]), false).await;
    assert_eq!(exit, Exit::Ended);
    assert_eq!(
        err.text().lines().last().unwrap(),
        "openagent: session 's1' has ended"
    );
    assert_eq!(unused.requests().len(), 0);
    drop(rt);
    wait_lock_released(&store_c, &seq_id()).await;

    let unused_json = Arc::new(FakeProvider::new(vec![text_reply("must not be called")]));
    let rt = runtime(registry(store_c.clone(), unused_json.clone(), Vec::new()));
    let session = rt
        .open("mem", &seq_id(), Overrides::default())
        .await
        .unwrap();
    let (sk, out, err) = sink(true);
    let feed = Feed::start(session, sk, false).await.unwrap();
    let exit = oneshot::run(
        feed,
        &parse(&["--resume", "s1", "--continue", "--json"]),
        false,
    )
    .await;
    assert_eq!(exit, Exit::Ended);
    assert_eq!(
        err.text().lines().last().unwrap(),
        "openagent: session 's1' has ended"
    );
    assert_eq!(
        out.text().lines().last().unwrap(),
        "{\"v\":1,\"type\":\"Settled\",\"status\":{\"type\":\"Ended\"}}"
    );
    assert_eq!(unused_json.requests().len(), 0);
}
