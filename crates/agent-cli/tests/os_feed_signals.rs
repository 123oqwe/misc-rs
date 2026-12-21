#![cfg(unix)]

use std::collections::BTreeMap;
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
use std::time::Duration;

use agent_cli::feed::{Feed, Sink};
use agent_runtime::testkit::{
    FakeClock, FakeProvider, FakeReply, FixedIds, FixtureExt, FixturePlan, HookPoint, MemEnv,
    MemStore,
};
use agent_runtime::{
    AskMode, Block, Caps, Compat, Env, EnvError, EnvFactory, KeyRef, Labels, Limits, ModelDelta,
    ModelEntry, ModelResponse, Names, Price, Registry, ResumeCause, Runtime, RuntimeOptions,
    RuntimeParts, SecretError, Secrets, SessionConfig, SessionId, Source, Status, StopReason,
    Table, Timeouts, TruncateLimits, Usage,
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

fn sink() -> (Sink, Buf, Buf) {
    let (out, err) = (Buf::default(), Buf::default());
    let sink = Sink {
        out: Box::new(out.clone()),
        err: Box::new(err.clone()),
        json: true,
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

fn registry(store: Arc<MemStore>, provider: Arc<FakeProvider>) -> Registry {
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
    registry
}

fn runtime(registry: Registry, ext: BTreeMap<String, serde_json::Value>) -> Runtime {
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
            ext,
            abort_grace_ms: 2000,
            truncate: TruncateLimits {
                max_lines: 2000,
                max_bytes: 50000,
            },
        },
    })
}

async fn start(runtime: &Runtime, extensions: &[&str]) -> agent_runtime::Session {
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
                tools: Vec::new(),
                extensions: extensions.iter().map(|name| name.to_string()).collect(),
                profile: "default".to_string(),
                role: None,
            },
            limits: Limits {
                max_steps: None,
                max_cost_micros: None,
            },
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

fn kill_int() {
    let status = std::process::Command::new("kill")
        .args(["-INT", &std::process::id().to_string()])
        .status()
        .expect("run kill");
    assert!(status.success(), "kill -INT failed: {status}");
}

#[tokio::test]
async fn signal_during_send_resets_between_waits() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![
        text_reply("one"),
        text_reply("two"),
        text_reply("three"),
        text_reply("four"),
        text_reply("five"),
        text_reply("six"),
    ]));
    let mut registry = registry(store, provider.clone());
    registry
        .extensions
        .add(
            "slow",
            Arc::new(FixtureExt::new(
                "slow",
                FixturePlan {
                    hang: vec![HookPoint::OnEvent],
                    ..FixturePlan::default()
                },
            )),
            code(),
        )
        .unwrap();
    let mut ext = BTreeMap::new();
    ext.insert("slow".to_string(), serde_json::json!({"timeout_ms": 2000}));
    let runtime = runtime(registry, ext);
    let session = start(&runtime, &["slow"]).await;
    let (sink, _out, _err) = sink();
    let mut feed = Feed::start(session, sink, true).await.unwrap();

    let first = tokio::spawn(async {
        tokio::time::sleep(Duration::from_millis(200)).await;
        kill_int();
    });
    let _ = feed.send("first").await;
    first.await.expect("the signal task");

    let resumed = feed.resume(ResumeCause::Continue).await;
    assert!(resumed.is_ok(), "resume after interrupt: {resumed:?}");

    let second = feed.send("second").await;
    assert_eq!(second, Ok(Status::Idle));
    assert!(
        !feed.signaled_in_last_wait(),
        "a signal from the previous send must not leak into this one"
    );

    let third = tokio::spawn(async {
        tokio::time::sleep(Duration::from_millis(200)).await;
        kill_int();
    });
    let _ = feed.send("third").await;
    third.await.expect("the signal task");
    assert!(feed.signaled_in_last_wait());
}
