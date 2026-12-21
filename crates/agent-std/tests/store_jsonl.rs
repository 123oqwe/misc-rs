//! jsonl 日志的建、追加、读、列（STD3、D2、R13、S6）：一批一行、核对序号、读跳过半行、没拿锁的追加是 Locked、拿锁之后
//! 的追加（`08-std-store-env.md#jsonl-log`）。

use std::fs;
use std::path::PathBuf;
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::{Event, EventBody, SessionId, SessionMeta, Store, StoreError};
use agent_std::store::jsonl::JsonlStore;
use agent_std::store::jsonl_line::{encode_line, log_file};

const E1_JSON: &str = r#"{"v":1,"seq":1,"at_ms":1700000000000,"body":{"type":"SessionStarted","session":"s1","root":"/work","names":{"model":"m","env":"local","compactor":"summary","tools":["read","edit"],"extensions":[],"profile":"default"},"limits":{"max_steps":2,"max_cost_micros":60},"labels":[]}}"#;

const E2_JSON: &str = r#"{"v":1,"seq":2,"at_ms":1700000000001,"body":{"type":"Inbound","origin":{"type":"User"},"content":[{"type":"Text","text":"u"}],"labels":[]}}"#;

fn e1() -> Event {
    serde_json::from_str(E1_JSON).expect("parse e1")
}

fn e2() -> Event {
    serde_json::from_str(E2_JSON).expect("parse e2")
}

fn e3() -> Event {
    let mut event = e2();
    event.seq = 3;
    event
}

fn started(id: &str, at_ms: u64) -> Event {
    let mut event = e1();
    event.at_ms = at_ms;
    if let EventBody::SessionStarted { session, .. } = &mut event.body {
        *session = SessionId(id.to_string());
    }
    event
}

struct TempDir {
    path: PathBuf,
}

impl TempDir {
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let name = format!("store-jsonl-{label}-{}-{nanos}", std::process::id());
        let path = std::env::temp_dir().join(name);
        fs::create_dir(&path).expect("create the temporary directory");
        TempDir { path }
    }
}

impl Drop for TempDir {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.path);
    }
}

#[tokio::test]
async fn create_files() {
    let temp = TempDir::new("create-files");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("first create succeeds");
    let log = log_file(&sessions, &s1);
    assert!(log.exists(), "s1.jsonl exists after create");
    assert_eq!(fs::read(&log).expect("read the log"), b"", "log is empty");
    assert!(
        matches!(
            store.create(&s1).await,
            Err(StoreError::Exists { id }) if id == s1
        ),
        "second create is Exists"
    );
    assert_eq!(
        store.read(&s1, 1).await.expect("read"),
        Vec::<Event>::new(),
        "read of empty log is empty"
    );
}

#[tokio::test]
async fn bad_session_id() {
    let temp = TempDir::new("bad-session-id");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    assert!(
        matches!(
            store.create(&SessionId("Ab".to_string())).await,
            Err(StoreError::BadSessionId { id }) if id == "Ab"
        ),
        "Ab is BadSessionId on create"
    );
    assert!(
        matches!(
            store.read(&SessionId("../x".to_string()), 1).await,
            Err(StoreError::BadSessionId { id }) if id == "../x"
        ),
        "../x is BadSessionId on read"
    );
    assert!(
        matches!(
            store.append(&SessionId("-a".to_string()), 0, &[]).await,
            Err(StoreError::BadSessionId { id }) if id == "-a"
        ),
        "-a is BadSessionId on append"
    );
    if let Ok(entries) = fs::read_dir(&sessions) {
        assert_eq!(entries.count(), 0, "no files in the sessions dir");
    }
}

#[tokio::test]
async fn read_skips_half_line() {
    let temp = TempDir::new("read-skips-half-line");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let l1 = encode_line(1, &[e1()]);
    let log = log_file(&sessions, &s1);
    let mut bytes = l1;
    bytes.extend_from_slice(b"{\"v\":1,\"fi");
    fs::write(&log, &bytes).expect("write L1 + half line");
    assert_eq!(store.read(&s1, 1).await.expect("read"), vec![e1()]);
    assert_eq!(
        fs::read(&log).expect("read the log back"),
        bytes,
        "read does not truncate the half line"
    );
}

#[tokio::test]
async fn append_without_lock() {
    let temp = TempDir::new("append-without-lock");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let l1 = encode_line(1, &[e1()]);
    let log = log_file(&sessions, &s1);
    let l1_len = l1.len();
    let mut bytes = l1;
    bytes.extend_from_slice(b"{\"v\":1,\"fi");
    fs::write(&log, &bytes).expect("write L1 + half line");
    assert!(
        matches!(
            store.append(&s1, 1, &[e2()]).await,
            Err(StoreError::Locked { id }) if id == s1
        ),
        "append without lock is Locked"
    );
    assert!(
        matches!(
            store.append(&s1, 1, &[]).await,
            Err(StoreError::Locked { id }) if id == s1
        ),
        "empty append without lock is Locked"
    );
    assert_eq!(bytes.len(), l1_len + 10, "half line is 10 bytes");
    assert_eq!(
        fs::read(&log).expect("read the log back"),
        bytes,
        "log unchanged by locked append"
    );
}

#[tokio::test]
async fn corrupt_middle_line() {
    let temp = TempDir::new("corrupt-middle-line");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let l1 = encode_line(1, &[e1()]);
    let l2 = encode_line(2, &[e2()]);
    let log = log_file(&sessions, &s1);
    let mut bytes = l1;
    bytes.extend_from_slice(b"xyz\n");
    bytes.extend_from_slice(&l2);
    fs::write(&log, &bytes).expect("write L1 + xyz + L2");
    match store.read(&s1, 1).await {
        Err(StoreError::Corrupt { message }) => assert!(
            message.starts_with("session s1: line 2 is not a valid log line: "),
            "unexpected message: {message}"
        ),
        other => panic!("expected Corrupt, got {other:?}"),
    }
    assert_eq!(
        fs::read(&log).expect("read the log back"),
        bytes,
        "log unchanged by corrupt read"
    );
}

#[tokio::test]
async fn newer_log_version() {
    let temp = TempDir::new("newer-log-version");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let mut event = e1();
    event.v = 2;
    let line = encode_line(1, &[event]);
    fs::write(log_file(&sessions, &s1), &line).expect("write v2 line");
    assert!(
        matches!(
            store.read(&s1, 1).await,
            Err(StoreError::UnsupportedLogVersion { v: 2 })
        ),
        "read of newer version is UnsupportedLogVersion"
    );
}

#[tokio::test]
async fn list_order_and_skip() {
    let temp = TempDir::new("list-order-and-skip");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    let s2 = SessionId("s2".to_string());
    let s3 = SessionId("s3".to_string());
    let s4 = SessionId("s4".to_string());
    for id in [&s1, &s2, &s3, &s4] {
        store.create(id).await.expect("create");
    }
    for (id, at_ms) in [(&s3, 1_u64), (&s1, 5_u64), (&s2, 5_u64)] {
        let guard = store.lock(id).await.expect("lock");
        store
            .append(id, 0, std::slice::from_ref(&started(&id.0, at_ms)))
            .await
            .expect("append");
        drop(guard);
    }
    fs::write(sessions.join("notes.txt"), b"x").expect("write notes.txt");
    fs::write(sessions.join("Bad.jsonl"), b"x").expect("write Bad.jsonl");
    let metas = store.list().await.expect("list");
    assert_eq!(metas.len(), 3, "three sessions with events");
    assert_eq!(metas[0].id, s3);
    assert_eq!(metas[0].started_at_ms, 1);
    assert_eq!(metas[0].root, "/work");
    assert_eq!(metas[1].id, s1);
    assert_eq!(metas[1].started_at_ms, 5);
    assert_eq!(metas[1].root, "/work");
    assert_eq!(metas[2].id, s2);
    assert_eq!(metas[2].started_at_ms, 5);
    assert_eq!(metas[2].root, "/work");
}

#[tokio::test]
async fn list_corrupt_and_missing_dir() {
    let temp = TempDir::new("list-corrupt-and-missing");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s5 = SessionId("s5".to_string());
    store.create(&s5).await.expect("create s5");
    let mut first = e2();
    first.seq = 1;
    fs::write(log_file(&sessions, &s5), encode_line(1, &[first]))
        .expect("write first event as Inbound");
    match store.list().await {
        Err(StoreError::Corrupt { message }) => assert_eq!(
            message,
            "session s5: first event is not SessionStarted".to_string()
        ),
        other => panic!("expected Corrupt, got {other:?}"),
    }
    let missing = dir.join("missing");
    let missing_store = JsonlStore::new(missing, 16777216, 1073741824);
    assert_eq!(
        missing_store.list().await.expect("list of missing dir"),
        Vec::<SessionMeta>::new(),
        "missing dir lists empty"
    );
    let s1 = SessionId("s1".to_string());
    assert!(
        matches!(
            missing_store.read(&s1, 1).await,
            Err(StoreError::NotFound { id }) if id == s1
        ),
        "read from missing dir is NotFound"
    );
}

#[tokio::test]
async fn locked_append_and_read_back() {
    let temp = TempDir::new("locked-append-read-back");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let guard = store.lock(&s1).await.expect("lock");
    store
        .append(&s1, 0, &[e1(), e2()])
        .await
        .expect("append first batch");
    store
        .append(&s1, 2, &[e3()])
        .await
        .expect("append second batch");
    let l1 = encode_line(1, &[e1(), e2()]);
    let l3 = encode_line(3, &[e3()]);
    let mut expected = l1;
    expected.extend_from_slice(&l3);
    assert_eq!(
        fs::read(log_file(&sessions, &s1)).expect("read the log"),
        expected,
        "log is exactly the two lines"
    );
    assert_eq!(
        store.read(&s1, 1).await.expect("read from 1"),
        vec![e1(), e2(), e3()]
    );
    assert_eq!(store.read(&s1, 3).await.expect("read from 3"), vec![e3()]);
    assert_eq!(
        store.read(&s1, 4).await.expect("read from 4"),
        Vec::<Event>::new()
    );
    drop(guard);
}

#[tokio::test]
async fn unknown_event_survives_reopen_and_append() {
    let temp = TempDir::new("unknown-event-reopen");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let unknown_json =
        r#"{"v":1,"seq":2,"at_ms":1700000000001,"body":{"type":"FutureKind","x":1}}"#;
    let unknown: Event = serde_json::from_str(unknown_json).expect("parse unknown event");
    assert!(
        matches!(unknown.body, EventBody::Unknown(_)),
        "unknown event body is Unknown"
    );
    let guard = store.lock(&s1).await.expect("lock");
    store
        .append(&s1, 0, &[e1(), unknown.clone()])
        .await
        .expect("append with the unknown event");
    drop(guard);

    let reopened = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let guard = reopened.lock(&s1).await.expect("relock after reopen");
    reopened
        .append(&s1, 2, &[e3()])
        .await
        .expect("append after reopen");
    let events = reopened.read(&s1, 1).await.expect("read after reopen");
    assert_eq!(events, vec![e1(), unknown.clone(), e3()]);
    let expected: serde_json::Value =
        serde_json::from_str(unknown_json).expect("parse the expected JSON value");
    assert_eq!(
        serde_json::to_value(&events[1]).expect("serialize the unknown event"),
        expected,
        "the unknown event is written back as-is"
    );
    let l1 = encode_line(1, &[e1(), unknown.clone()]);
    let l3 = encode_line(3, &[e3()]);
    let mut expected_bytes = l1;
    expected_bytes.extend_from_slice(&l3);
    assert_eq!(
        fs::read(log_file(&sessions, &s1)).expect("read the log"),
        expected_bytes,
        "log bytes keep the unknown event verbatim"
    );
    drop(guard);
}

#[tokio::test]
async fn locked_append_conflict_keeps_log() {
    let temp = TempDir::new("locked-append-conflict");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let guard = store.lock(&s1).await.expect("lock");
    store
        .append(&s1, 0, &[e1(), e2()])
        .await
        .expect("append first batch");
    store
        .append(&s1, 2, &[e3()])
        .await
        .expect("append second batch");
    let l1 = encode_line(1, &[e1(), e2()]);
    let l3 = encode_line(3, &[e3()]);
    let mut expected = l1;
    expected.extend_from_slice(&l3);
    let mut seq5 = e2();
    seq5.seq = 5;
    assert!(
        matches!(
            store.append(&s1, 2, &[e3()]).await,
            Err(StoreError::Conflict {
                expected: 2,
                actual: 3
            })
        ),
        "expected mismatch is Conflict"
    );
    assert!(
        matches!(
            store.append(&s1, 3, &[seq5]).await,
            Err(StoreError::Conflict {
                expected: 3,
                actual: 3
            })
        ),
        "non-continuous batch is Conflict"
    );
    assert_eq!(
        fs::read(log_file(&sessions, &s1)).expect("read the log"),
        expected,
        "log unchanged by conflicts"
    );
    drop(guard);
}

#[tokio::test]
async fn locked_append_empty_batch() {
    let temp = TempDir::new("locked-append-empty-batch");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let guard = store.lock(&s1).await.expect("lock");
    store
        .append(&s1, 0, &[e1(), e2()])
        .await
        .expect("append first batch");
    store
        .append(&s1, 2, &[e3()])
        .await
        .expect("append second batch");
    let l1 = encode_line(1, &[e1(), e2()]);
    let l3 = encode_line(3, &[e3()]);
    let mut expected = l1;
    expected.extend_from_slice(&l3);
    store
        .append(&s1, 3, &[])
        .await
        .expect("empty batch at tail");
    assert_eq!(
        fs::read(log_file(&sessions, &s1)).expect("read the log"),
        expected,
        "log unchanged by empty batch"
    );
    assert!(
        matches!(
            store.append(&s1, 1, &[]).await,
            Err(StoreError::Conflict {
                expected: 1,
                actual: 3
            })
        ),
        "empty batch with wrong expected is Conflict"
    );
    drop(guard);
}

#[tokio::test]
async fn locked_append_keeps_newer_version() {
    let temp = TempDir::new("locked-append-keeps-version");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let guard = store.lock(&s1).await.expect("lock");
    let mut event = e1();
    event.v = 2;
    store
        .append(&s1, 0, &[event])
        .await
        .expect("append does not check v");
    assert!(
        matches!(
            store.read(&s1, 1).await,
            Err(StoreError::UnsupportedLogVersion { v: 2 })
        ),
        "read of newer version is UnsupportedLogVersion"
    );
    drop(guard);
}

#[tokio::test]
async fn append_after_unlock() {
    let temp = TempDir::new("append-after-unlock");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let guard = store.lock(&s1).await.expect("lock");
    store.append(&s1, 0, &[e1()]).await.expect("append");
    drop(guard);
    assert!(
        matches!(
            store.append(&s1, 1, &[e2()]).await,
            Err(StoreError::Locked { id }) if id == s1
        ),
        "append after unlock is Locked"
    );
    assert_eq!(
        fs::read(log_file(&sessions, &s1)).expect("read the log"),
        encode_line(1, &[e1()]),
        "log unchanged"
    );
}

#[tokio::test]
async fn tail_cache_while_locked() {
    let temp = TempDir::new("tail-cache-while-locked");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let guard = store.lock(&s1).await.expect("lock");
    store.append(&s1, 0, &[e1()]).await.expect("append e1");
    store.append(&s1, 1, &[e2()]).await.expect("append e2");
    assert!(
        matches!(
            store.append(&s1, 1, &[e3()]).await,
            Err(StoreError::Conflict {
                expected: 1,
                actual: 2
            })
        ),
        "stale expected is Conflict"
    );
    drop(guard);
}

#[tokio::test]
async fn append_after_lock_truncates() {
    let temp = TempDir::new("append-after-lock-truncates");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let l1 = encode_line(1, &[e1()]);
    let log = log_file(&sessions, &s1);
    let mut bytes = l1.clone();
    bytes.extend_from_slice(b"{\"v\":1,\"fi");
    fs::write(&log, &bytes).expect("write L1 + half line");
    let guard = store.lock(&s1).await.expect("lock truncates the half line");
    store
        .append(&s1, 1, &[e2()])
        .await
        .expect("append after lock");
    let l2 = encode_line(2, &[e2()]);
    let mut expected = l1;
    expected.extend_from_slice(&l2);
    assert_eq!(
        store.read(&s1, 1).await.expect("read"),
        vec![e1(), e2()],
        "read sees both events"
    );
    assert_eq!(
        fs::read(&log).expect("read the log back"),
        expected,
        "log is exactly L1 + L2"
    );
    drop(guard);
}

/// 一条事件，里面的工具参数嵌套 127 层（模型给的参数解析得出来的最深）。
fn deep_event() -> Event {
    let mut args = serde_json::json!(0);
    for _ in 0..127 {
        args = serde_json::Value::Array(vec![args]);
    }
    let mut event = e2();
    event.seq = 3;
    event.body = EventBody::AssistantMessage {
        content: vec![agent_runtime::Block::ToolCall {
            id: agent_runtime::CallId("c3_0".into()),
            name: "t".into(),
            args,
            raw: None,
        }],
        stop: agent_runtime::StopReason::ToolUse,
        model: "m".into(),
        upto: 2,
        labels: Default::default(),
    };
    event
}

/// 存进去的就得读得回来：存不下就报错、日志不变。
#[tokio::test]
async fn deep_args_read_back() {
    let temp = TempDir::new("deep-args");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.join("sessions"), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let guard = store.lock(&s1).await.expect("lock");
    store
        .append(&s1, 0, &[e1(), e2()])
        .await
        .expect("append first batch");
    let appended = store.append(&s1, 2, &[deep_event()]).await;
    let back = store
        .read(&s1, 1)
        .await
        .expect("the log stays readable after any append");
    if appended.is_ok() {
        assert_eq!(
            back,
            vec![e1(), e2(), deep_event()],
            "append accepted a line it cannot read back"
        );
    } else {
        assert_eq!(
            back,
            vec![e1(), e2()],
            "a rejected append leaves the log unchanged"
        );
    }
    drop(guard);
}

/// 工具参数嵌套 `depth` 层（对象各算一层，最外层的参数对象是第 1 层）。
fn nested_args(depth: usize) -> agent_runtime::Json {
    let mut args = serde_json::json!({"x": 1});
    for _ in 1..depth {
        args = serde_json::json!({"a": args});
    }
    args
}

fn message_event(seq: u64, args: agent_runtime::Json) -> Event {
    let mut event = e2();
    event.seq = seq;
    event.body = EventBody::AssistantMessage {
        content: vec![agent_runtime::Block::ToolCall {
            id: agent_runtime::CallId("c3_0".into()),
            name: "t".into(),
            args,
            raw: None,
        }],
        stop: agent_runtime::StopReason::ToolUse,
        model: "m".into(),
        upto: seq - 1,
        labels: Default::default(),
    };
    event
}

#[tokio::test]
async fn append_depth_boundary() {
    let temp = TempDir::new("depth-boundary");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let mut deepest_ok: Option<(usize, Event)> = None;
    let mut first_rejected: Option<usize> = None;
    for depth in 90..=160 {
        let id = SessionId(format!("s{depth}"));
        store.create(&id).await.expect("create");
        let guard = store.lock(&id).await.expect("lock");
        let log = log_file(&sessions, &id);
        let before = fs::read(&log).expect("read the log bytes");
        let event = message_event(1, nested_args(depth));
        match store.append(&id, 0, std::slice::from_ref(&event)).await {
            Ok(()) => {
                let back = store.read(&id, 1).await.expect("read");
                assert_eq!(
                    back,
                    vec![event.clone()],
                    "depth {depth}: an accepted event reads back as written"
                );
                deepest_ok = Some((depth, event));
            }
            Err(StoreError::Io { .. }) => {
                assert_eq!(
                    fs::read(&log).expect("read the log bytes"),
                    before,
                    "depth {depth}: a rejected append leaves the log bytes unchanged"
                );
                assert_eq!(
                    store.read(&id, 1).await.expect("read"),
                    Vec::<Event>::new(),
                    "depth {depth}: nothing is left in the log"
                );
                first_rejected = Some(depth);
                break;
            }
            other => panic!("depth {depth}: unexpected append result {other:?}"),
        }
        drop(guard);
    }
    let (depth, _) = deepest_ok.expect("some depth is accepted");
    assert!(
        depth >= 90,
        "the boundary is above the starting depth (deepest accepted {depth})"
    );
    assert_eq!(
        first_rejected,
        Some(depth + 1),
        "the next depth above the deepest accepted is rejected"
    );
}

#[tokio::test]
async fn rejected_append_leaves_log_unchanged() {
    let temp = TempDir::new("rejected-append");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let guard = store.lock(&s1).await.expect("lock");
    store
        .append(&s1, 0, &[e1(), e2()])
        .await
        .expect("append normal events");
    let log = log_file(&sessions, &s1);
    let before = fs::read(&log).expect("read the log bytes");
    let rejected = store
        .append(&s1, 2, &[message_event(3, nested_args(130))])
        .await;
    assert!(
        matches!(rejected, Err(StoreError::Io { .. })),
        "deep args are rejected with Io, got {rejected:?}"
    );
    assert_eq!(
        fs::read(&log).expect("read the log bytes"),
        before,
        "a rejected append leaves the log bytes unchanged"
    );
    assert_eq!(
        store.read(&s1, 1).await.expect("read"),
        vec![e1(), e2()],
        "every accepted event reads back as written"
    );
    drop(guard);
}

#[tokio::test]
async fn deep_object_roundtrips() {
    let temp = TempDir::new("deep-object");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.join("sessions"), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let guard = store.lock(&s1).await.expect("lock");
    store.append(&s1, 0, &[e1()]).await.expect("append e1");
    let deep = message_event(2, nested_args(99));
    store
        .append(&s1, 1, std::slice::from_ref(&deep))
        .await
        .expect("99 nested layers fit");
    assert_eq!(
        store.read(&s1, 1).await.expect("read"),
        vec![e1(), deep],
        "a valid deep object reads back as written"
    );
    drop(guard);
}

#[tokio::test]
async fn reopen_after_rejected_append() {
    let temp = TempDir::new("reopen-after-rejected");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let guard = store.lock(&s1).await.expect("lock");
    store.append(&s1, 0, &[e1()]).await.expect("append e1");
    let rejected = store
        .append(&s1, 1, &[message_event(2, nested_args(130))])
        .await;
    assert!(
        matches!(rejected, Err(StoreError::Io { .. })),
        "deep args are rejected with Io, got {rejected:?}"
    );
    drop(guard);
    drop(store);
    let store = JsonlStore::new(sessions, 16777216, 1073741824);
    let guard = store.lock(&s1).await.expect("lock again");
    store
        .append(&s1, 1, &[e2()])
        .await
        .expect("append after reopen");
    assert_eq!(
        store.read(&s1, 1).await.expect("read"),
        vec![e1(), e2()],
        "read returns the first normal event plus the one appended after reopen, with nothing left over"
    );
    drop(guard);
}

#[tokio::test]
async fn list_ignores_corrupt_later_line() {
    let temp = TempDir::new("list-ignores-corrupt-later-line");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let l1 = encode_line(1, &[started("s1", 7)]);
    let log = log_file(&sessions, &s1);
    let mut bytes = l1;
    bytes.extend_from_slice(b"xyz\n");
    fs::write(&log, &bytes).expect("write a good first line and a corrupt second line");
    let metas = store.list().await.expect("list reads only the first line");
    assert_eq!(metas.len(), 1, "the session is listed");
    assert_eq!(metas[0].id, s1, "listed id is s1");
    assert_eq!(
        metas[0].started_at_ms, 7,
        "started_at_ms comes from the first event"
    );
    match store.read(&s1, 1).await {
        Err(StoreError::Corrupt { message }) => assert!(
            message.starts_with("session s1: line 2 is not a valid log line: "),
            "read still reports the corrupt later line, got {message}"
        ),
        other => panic!("expected Corrupt from read, got {other:?}"),
    }
}

#[tokio::test]
async fn file_name_and_session_id_mismatch() {
    let temp = TempDir::new("file-name-and-session-id-mismatch");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let a = SessionId("a".to_string());
    store.create(&a).await.expect("create a");
    fs::write(log_file(&sessions, &a), encode_line(1, &[started("b", 1)]))
        .expect("write a log whose first event is for session b");
    match store.read(&a, 1).await {
        Err(StoreError::Corrupt { message }) => assert_eq!(
            message,
            "session a: first event is for session b".to_string(),
            "read reports the mismatch"
        ),
        other => panic!("expected Corrupt from read, got {other:?}"),
    }
    match store.read(&a, 2).await {
        Err(StoreError::Corrupt { message }) => assert_eq!(
            message,
            "session a: first event is for session b".to_string(),
            "read reports the mismatch before filtering by from"
        ),
        other => panic!("expected Corrupt from read(from=2), got {other:?}"),
    }
    match store.list().await {
        Ok(metas) => assert!(
            metas
                .iter()
                .all(|meta| meta.id != SessionId("b".to_string())),
            "list never reports b for a.jsonl: {metas:?}"
        ),
        Err(StoreError::Corrupt { message }) => assert_eq!(
            message,
            "session a: first event is for session b".to_string(),
            "list reports the mismatch"
        ),
        Err(other) => panic!("expected Ok or Corrupt from list, got {other:?}"),
    }
}
