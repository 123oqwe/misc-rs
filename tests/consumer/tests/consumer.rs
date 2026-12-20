//! 仓库外面的项目只用公开接口接进真运行时：一个工具、一个扩展、一个 provider（P1-X21）。

use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::Duration;

use serde_json::{json, Value};

use agent_runtime::os::real_path;
use agent_runtime::{
    AskMode, Block, Caps, Compat, Env, EnvError, Event, EventBody, KeyRef, Labels, Limits,
    ModelEntry, ModelMessage, Names, Origin, Overrides, Price, RandomIds, Registry, ResultStatus,
    Runtime, RuntimeError, RuntimeOptions, RuntimeParts, SecretError, Secrets, Session,
    SessionConfig, SessionId, Source, Status, Store, SystemClock, Table, Timeouts, TruncateLimits,
    Update,
};
use agent_std::compact::none::NoneCompactor;
use agent_std::env::local::LocalEnv;
use agent_std::store::jsonl::JsonlStore;
use agent_std::tools::write::WriteTool;

use consumer_check::{call, say, Calculator, GuardExt, ScriptedProvider};

fn code() -> Source {
    Source::Code {
        package: "consumer".to_string(),
    }
}

struct TempDir(PathBuf);

impl TempDir {
    fn new(tag: &str) -> TempDir {
        let base = std::env::temp_dir();
        let pid = std::process::id();
        for n in 0..1000 {
            let path = base.join(format!("openagent-consumer-{tag}-{pid}-{n}"));
            if std::fs::create_dir(&path).is_ok() {
                return TempDir(path);
            }
        }
        panic!("could not create a temporary directory");
    }

    fn path(&self) -> &Path {
        &self.0
    }
}

impl Drop for TempDir {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.0);
    }
}

struct NoSecrets;

impl Secrets for NoSecrets {
    fn get(&self, _key: &KeyRef) -> Result<String, SecretError> {
        Err(SecretError {
            message: "no secrets".to_string(),
        })
    }
}

fn model_entry(protocol: &str) -> ModelEntry {
    ModelEntry {
        vendor: "fake".to_string(),
        protocol: protocol.to_string(),
        id: "fake".to_string(),
        base_url: String::new(),
        key: KeyRef::Env("FAKE_API_KEY".to_string()),
        window: 0,
        price: Price {
            input: 0,
            output: 0,
            cache_read: 0,
            cache_write: 0,
            above: None,
        },
        caps: Caps {
            images: false,
            parallel_tools: false,
            thinking: false,
        },
        compat: Compat::default(),
        options: BTreeMap::new(),
        timeouts: Timeouts::default(),
    }
}

fn base_cfg(root: &Path) -> SessionConfig {
    SessionConfig {
        id: Some(SessionId("consumer".to_string())),
        store: "jsonl".to_string(),
        root: root.to_path_buf(),
        ro_roots: vec![],
        names: Names {
            model: "m".to_string(),
            env: "local".to_string(),
            compactor: "none".to_string(),
            tools: vec!["calculator".to_string(), "write".to_string()],
            extensions: vec!["guard".to_string()],
            profile: "default".to_string(),
            ..Names::default()
        },
        limits: Limits::default(),
        labels: Labels::default(),
        ask: AskMode::Suspend,
    }
}

fn build_runtime(sessions: &Path, script: Vec<Vec<Block>>) -> (Runtime, Arc<ScriptedProvider>) {
    let provider = Arc::new(ScriptedProvider::new(script));
    let mut registry = Registry::new();
    let store: Arc<dyn Store> = Arc::new(JsonlStore::new(
        sessions.to_path_buf(),
        16777216,
        1073741824,
    ));
    registry.stores.add("jsonl", store, code()).unwrap();
    registry
        .envs
        .add(
            "local",
            Arc::new(
                |root: &Path, ro_roots: &[PathBuf]| -> Result<Arc<dyn Env>, EnvError> {
                    Ok(Arc::new(LocalEnv::new(
                        root.to_path_buf(),
                        ro_roots.to_vec(),
                        vec![],
                        None,
                        1048576,
                        1048576,
                    )?))
                },
            ),
            code(),
        )
        .unwrap();
    let compactor: Arc<dyn agent_runtime::Compactor> = Arc::new(NoneCompactor);
    registry.compactors.add("none", compactor, code()).unwrap();
    registry
        .tools
        .add("calculator", Arc::new(Calculator), code())
        .unwrap();
    registry
        .tools
        .add(
            "write",
            Arc::new(WriteTool::new("Write a file".to_string())),
            code(),
        )
        .unwrap();
    registry
        .extensions
        .add("guard", Arc::new(GuardExt::new()), code())
        .unwrap();
    registry
        .providers
        .add("scripted", provider.clone(), code())
        .unwrap();

    let mut models = Table::new();
    models.add("m", model_entry("scripted"), code()).unwrap();
    let mut prompts = Table::new();
    prompts.add("system", "SYS".to_string(), code()).unwrap();
    let parts = RuntimeParts {
        registry,
        models,
        prompts,
        clock: Arc::new(SystemClock),
        ids: Arc::new(RandomIds),
        secrets: Arc::new(NoSecrets),
        diagnostics: None,
        options: RuntimeOptions {
            ext: BTreeMap::new(),
            abort_grace_ms: 2000,
            truncate: TruncateLimits {
                max_lines: 2000,
                max_bytes: 51200,
            },
        },
    };
    (Runtime::new(parts), provider)
}

fn draft(text: &str) -> agent_runtime::InboundDraft {
    agent_runtime::InboundDraft {
        origin: Origin::User,
        content: vec![say(text)],
        labels: Labels::new(),
    }
}

async fn next_update(
    stream: &mut agent_runtime::UpdateStream,
) -> Option<Result<Update, RuntimeError>> {
    match tokio::time::timeout(Duration::from_secs(60), stream.next()).await {
        Ok(result) => result,
        Err(_) => panic!("stream read timed out"),
    }
}

async fn read_to_settled(stream: &mut agent_runtime::UpdateStream, accepted: u64) -> Status {
    let mut max_seen = stream.head();
    loop {
        match next_update(stream).await {
            Some(Ok(Update::Event { event })) => {
                if event.seq > max_seen {
                    max_seen = event.seq;
                }
            }
            Some(Ok(Update::Settled { status })) => {
                if max_seen >= accepted {
                    return status;
                }
            }
            other => panic!("expected settled, got {other:?}"),
        }
    }
}

async fn send_and_settle(session: &Session, text: &str, request_id: Option<String>) -> Status {
    let mut stream = session.subscribe(1);
    let accepted = session.send(draft(text), request_id).await.unwrap();
    read_to_settled(&mut stream, accepted).await
}

async fn wait_lock_released(store: &Arc<JsonlStore>, id: &SessionId) {
    for _ in 0..100_000 {
        if store.lock(id).await.is_ok() {
            return;
        }
        tokio::task::yield_now().await;
    }
    panic!("lock never released");
}

fn tool_results(log: &[Event]) -> Vec<(ResultStatus, Vec<Block>)> {
    log.iter()
        .filter_map(|event| match &event.body {
            EventBody::ToolResult {
                status, content, ..
            } => Some((*status, content.clone())),
            _ => None,
        })
        .collect()
}

#[tokio::test]
async fn calculator_result_lands_in_log() {
    let tmp = TempDir::new("calculator");
    let work = tmp.path().join("work");
    let sessions = tmp.path().join("sessions");
    std::fs::create_dir_all(&work).unwrap();
    std::fs::create_dir_all(&sessions).unwrap();
    let root = real_path(&work).unwrap();

    let (rt, provider) = build_runtime(
        &sessions,
        vec![
            vec![call("calculator", json!({"op": "add", "a": 2, "b": 3}))],
            vec![say("2+3=5")],
        ],
    );
    let session = rt.start(base_cfg(&root)).await.unwrap();
    let status = send_and_settle(&session, "add 2 and 3", None).await;
    assert_eq!(status, Status::Idle);

    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let log = store
        .read(&SessionId("consumer".to_string()), 1)
        .await
        .unwrap();
    let results = tool_results(&log);
    assert_eq!(results.len(), 1);
    assert_eq!(results[0].0, ResultStatus::Ok);
    assert_eq!(results[0].1, vec![say("5")]);

    let requests = provider.requests();
    assert_eq!(requests.len(), 2);
    match requests[1].messages.last() {
        Some(ModelMessage::ToolResult { content, .. }) => {
            assert_eq!(content, &vec![say("5")]);
        }
        other => panic!("expected tool result, got {other:?}"),
    }

    let last_assistant = log
        .iter()
        .rev()
        .find_map(|event| match &event.body {
            EventBody::AssistantMessage { content, .. } => Some(content.clone()),
            _ => None,
        })
        .expect("an assistant message");
    assert_eq!(last_assistant, vec![say("2+3=5")]);
}

#[tokio::test]
async fn guard_denies_secret_write() {
    let tmp = TempDir::new("guard-deny");
    let work = tmp.path().join("work");
    let sessions = tmp.path().join("sessions");
    std::fs::create_dir_all(&work).unwrap();
    std::fs::create_dir_all(&sessions).unwrap();
    let root = real_path(&work).unwrap();

    let (rt, _provider) = build_runtime(
        &sessions,
        vec![
            vec![call("write", json!({"path": "secret.txt", "content": "x"}))],
            vec![call("write", json!({"path": "ok.txt", "content": "y"}))],
            vec![say("done")],
        ],
    );
    let session = rt.start(base_cfg(&root)).await.unwrap();
    let status = send_and_settle(&session, "write two files", None).await;
    assert_eq!(status, Status::Idle);

    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let log = store
        .read(&SessionId("consumer".to_string()), 1)
        .await
        .unwrap();
    let results = tool_results(&log);
    assert_eq!(results.len(), 2);
    assert_eq!(results[0].0, ResultStatus::Denied);
    assert_eq!(results[0].1, vec![say("secret.txt is protected")]);
    assert_eq!(results[1].0, ResultStatus::Ok);

    assert!(!work.join("secret.txt").exists());
    assert_eq!(std::fs::read_to_string(work.join("ok.txt")).unwrap(), "y");
    assert_eq!(session.status(), Status::Idle);
}

#[tokio::test]
async fn guard_sentence_reaches_next_request() {
    let tmp = TempDir::new("guard-sentence");
    let work = tmp.path().join("work");
    let sessions = tmp.path().join("sessions");
    std::fs::create_dir_all(&work).unwrap();
    std::fs::create_dir_all(&sessions).unwrap();
    let root = real_path(&work).unwrap();

    let (rt, provider) = build_runtime(
        &sessions,
        vec![
            vec![call("calculator", json!({"op": "add", "a": 2, "b": 3}))],
            vec![say("2+3=5")],
        ],
    );
    let session = rt.start(base_cfg(&root)).await.unwrap();
    let status = send_and_settle(&session, "add 2 and 3", None).await;
    assert_eq!(status, Status::Idle);

    let requests = provider.requests();
    assert_eq!(requests.len(), 2);
    for request in &requests {
        assert!(request
            .system
            .contains("CONSUMER-EXT-SENTENCE: answer briefly."));
    }
    let carried = requests[1].messages.iter().any(|message| {
        matches!(message, ModelMessage::ToolResult { content, .. } if content == &vec![say("5")])
    });
    assert!(carried);
}

#[tokio::test]
async fn guard_tally_continues_after_reopen() {
    let tmp = TempDir::new("guard-tally");
    let work = tmp.path().join("work");
    let sessions = tmp.path().join("sessions");
    std::fs::create_dir_all(&work).unwrap();
    std::fs::create_dir_all(&sessions).unwrap();
    let root = real_path(&work).unwrap();
    let id = SessionId("consumer".to_string());

    let (rt, _provider) = build_runtime(
        &sessions,
        vec![
            vec![call("tally", json!({}))],
            vec![call("tally", json!({}))],
            vec![say("two")],
        ],
    );
    let session = rt.start(base_cfg(&root)).await.unwrap();
    let status = send_and_settle(&session, "two tallies", None).await;
    assert_eq!(status, Status::Idle);

    let store = Arc::new(JsonlStore::new(sessions.clone(), 16777216, 1073741824));
    let log = store.read(&id, 1).await.unwrap();
    assert_eq!(tally_counts(&log), vec![1, 2]);

    drop(session);
    drop(rt);
    wait_lock_released(&store, &id).await;

    let (rt2, _provider2) = build_runtime(
        &sessions,
        vec![vec![call("tally", json!({}))], vec![say("three")]],
    );
    let session2 = rt2.open("jsonl", &id, Overrides::default()).await.unwrap();
    let status2 = send_and_settle(&session2, "one more", None).await;
    assert_eq!(status2, Status::Idle);

    let log = store.read(&id, 1).await.unwrap();
    assert_eq!(tally_counts(&log), vec![1, 2, 3]);
    let last = tool_results(&log).pop().expect("a tool result");
    assert_eq!(last.0, ResultStatus::Ok);
    assert_eq!(last.1, vec![say("tally 3")]);
}

fn tally_counts(log: &[Event]) -> Vec<u64> {
    log.iter()
        .filter_map(|event| match &event.body {
            EventBody::Custom { owner, kind, data } if owner == "guard" && kind == "tally" => {
                data.get("n").and_then(Value::as_u64)
            }
            _ => None,
        })
        .collect()
}

#[tokio::test]
async fn calculator_ok_after_reopen() {
    let tmp = TempDir::new("calculator-reopen");
    let work = tmp.path().join("work");
    let sessions = tmp.path().join("sessions");
    std::fs::create_dir_all(&work).unwrap();
    std::fs::create_dir_all(&sessions).unwrap();
    let root = real_path(&work).unwrap();
    let id = SessionId("consumer".to_string());

    let (rt, _provider) = build_runtime(&sessions, vec![vec![say("hi")]]);
    let session = rt.start(base_cfg(&root)).await.unwrap();
    let status = send_and_settle(&session, "hello", None).await;
    assert_eq!(status, Status::Idle);

    drop(session);
    drop(rt);
    let store = Arc::new(JsonlStore::new(sessions.clone(), 16777216, 1073741824));
    wait_lock_released(&store, &id).await;

    let (rt2, provider2) = build_runtime(
        &sessions,
        vec![
            vec![call("calculator", json!({"op": "mul", "a": 6, "b": 7}))],
            vec![say("42")],
        ],
    );
    let session2 = rt2.open("jsonl", &id, Overrides::default()).await.unwrap();
    let status2 = send_and_settle(&session2, "6*7", None).await;
    assert_eq!(status2, Status::Idle);

    let log = store.read(&id, 1).await.unwrap();
    let results = tool_results(&log);
    assert_eq!(results.len(), 1);
    assert_eq!(results[0].0, ResultStatus::Ok);
    assert_eq!(results[0].1, vec![say("42")]);
    assert_eq!(session2.status(), Status::Idle);
    assert_eq!(provider2.remaining(), 0);
}
