//! jsonl 写锁和截半行（RT11、D2）：单独的锁文件、try_lock、拿锁时截掉日志结尾的半行、守卫丢掉放锁
//! （`08-std-store-env.md#lock`）。

use std::fs;
use std::path::PathBuf;
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::{Event, SessionId, Store, StoreError};
use agent_std::store::jsonl::JsonlStore;
use agent_std::store::jsonl_line::{encode_line, lock_file, log_file};

const E1_JSON: &str = r#"{"v":1,"seq":1,"at_ms":1700000000000,"body":{"type":"SessionStarted","session":"s1","root":"/work","names":{"model":"m","env":"local","compactor":"summary","tools":["read","edit"],"extensions":[],"profile":"default"},"limits":{"max_steps":2,"max_cost_micros":60},"labels":[]}}"#;

const E2_JSON: &str = r#"{"v":1,"seq":2,"at_ms":1700000000001,"body":{"type":"Inbound","origin":{"type":"User"},"content":[{"type":"Text","text":"u"}],"labels":[]}}"#;

fn e1() -> Event {
    serde_json::from_str(E1_JSON).expect("parse e1")
}

fn e2() -> Event {
    serde_json::from_str(E2_JSON).expect("parse e2")
}

struct TempDir {
    path: PathBuf,
}

impl TempDir {
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let name = format!("store-lock-{label}-{}-{nanos}", std::process::id());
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
async fn locked_same_store() {
    let temp = TempDir::new("same-store");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    fs::write(log_file(&dir, &s1), b"").expect("write the empty log");
    let first = store.lock(&s1).await.expect("first lock succeeds");
    assert!(
        matches!(
            store.lock(&s1).await,
            Err(StoreError::Locked { id }) if id == s1
        ),
        "second lock should be Locked"
    );
    drop(first);
    assert!(store.lock(&s1).await.is_ok(), "relock after drop succeeds");
}

#[tokio::test]
async fn locked_two_stores() {
    let temp = TempDir::new("two-stores");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let a = JsonlStore::new(dir.clone(), 16777216, 1073741824);
    let b = JsonlStore::new(dir.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    fs::write(log_file(&dir, &s1), b"").expect("write the empty log");
    let ga = a.lock(&s1).await.expect("a locks");
    assert!(
        matches!(
            b.lock(&s1).await,
            Err(StoreError::Locked { id }) if id == s1
        ),
        "b should get Locked"
    );
    let lock_path = lock_file(&dir, &s1);
    assert!(lock_path.exists(), "lock file exists while held");
    drop(ga);
    assert!(lock_path.exists(), "lock file persists after drop");
}

#[tokio::test]
async fn locked_does_not_truncate_half_line() {
    let temp = TempDir::new("locked-keeps-half-line");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let a = JsonlStore::new(dir.clone(), 16777216, 1073741824);
    let b = JsonlStore::new(dir.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    fs::write(log_file(&dir, &s1), b"").expect("write the empty log");
    let ga = a.lock(&s1).await.expect("a locks");
    let l1 = encode_line(1, &[e1()]);
    let mut with_half = l1;
    with_half.extend_from_slice(b"{\"v\":1,\"fi");
    let log = log_file(&dir, &s1);
    fs::write(&log, &with_half).expect("write L1 + half line");
    assert!(
        matches!(
            b.lock(&s1).await,
            Err(StoreError::Locked { id }) if id == s1
        ),
        "b should get Locked"
    );
    assert_eq!(
        fs::read(&log).expect("read the log"),
        with_half,
        "failed lock leaves the log untouched"
    );
    assert!(
        matches!(
            b.append(&s1, 1, &[e2()]).await,
            Err(StoreError::Locked { id }) if id == s1
        ),
        "append without the lock is Locked"
    );
    assert_eq!(
        fs::read(&log).expect("read the log"),
        with_half,
        "locked append leaves the log untouched"
    );
    drop(ga);

    let g = a.lock(&s1).await.expect("a relocks");
    assert!(
        matches!(
            a.lock(&s1).await,
            Err(StoreError::Locked { id }) if id == s1
        ),
        "second lock on the same store is Locked"
    );
    a.append(&s1, 1, &[e2()])
        .await
        .expect("append while holding the guard succeeds");
    drop(g);
}

#[tokio::test]
async fn relock_after_drop() {
    let temp = TempDir::new("relock-after-drop");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let a = JsonlStore::new(dir.clone(), 16777216, 1073741824);
    let b = JsonlStore::new(dir.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    let l1 = encode_line(1, &[e1()]);
    let l2 = encode_line(2, &[e2()]);
    let log = log_file(&dir, &s1);
    fs::write(&log, &l1).expect("write L1");
    let g = a.lock(&s1).await.expect("a locks");
    assert_eq!(fs::read(&log).expect("read after a locks"), l1);
    drop(g);
    let mut rewritten = l1.clone();
    rewritten.extend_from_slice(&l2);
    rewritten.extend_from_slice(b"{\"v\":1,\"fi");
    fs::write(&log, &rewritten).expect("rewrite L1 + L2 + half line");
    let h = b.lock(&s1).await.expect("b locks");
    let mut expected = l1;
    expected.extend_from_slice(&l2);
    assert_eq!(fs::read(&log).expect("read after b locks"), expected);
    drop(h);
}

#[tokio::test]
async fn lock_truncates_half_line() {
    let temp = TempDir::new("truncates-half-line");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    let l1 = encode_line(1, &[e1()]);
    let log = log_file(&dir, &s1);
    let mut initial = l1.clone();
    initial.extend_from_slice(b"{\"v\":1,\"fi");
    fs::write(&log, &initial).expect("write L1 + half line");
    let g = store.lock(&s1).await.expect("lock succeeds");
    assert_eq!(fs::read(&log).expect("read after lock"), l1);
    drop(g);
}

#[tokio::test]
async fn lock_corrupt() {
    let temp = TempDir::new("corrupt");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    let l1 = encode_line(1, &[e1()]);
    let log = log_file(&dir, &s1);
    let mut initial = l1;
    initial.extend_from_slice(b"xyz\n");
    fs::write(&log, &initial).expect("write L1 + corrupt line");
    for _ in 0..2 {
        match store.lock(&s1).await {
            Err(StoreError::Corrupt { message }) => assert!(
                message.starts_with("session s1: line 2 is not a valid log line: "),
                "unexpected message: {message}"
            ),
            Ok(_) => panic!("expected Corrupt, got Ok"),
            Err(other) => panic!("expected Corrupt, got {other:?}"),
        }
    }
    assert_eq!(fs::read(&log).expect("read after failed locks"), initial);
}

#[tokio::test]
async fn lock_missing_and_bad_id() {
    let temp = TempDir::new("missing-bad-id");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 16777216, 1073741824);
    let s9 = SessionId("s9".to_string());
    assert!(
        matches!(
            store.lock(&s9).await,
            Err(StoreError::NotFound { id }) if id == s9
        ),
        "s9 should be NotFound"
    );
    assert!(
        matches!(
            store.lock(&SessionId("Ab".to_string())).await,
            Err(StoreError::BadSessionId { id }) if id == "Ab"
        ),
        "Ab should be BadSessionId"
    );
}
