//! jsonl 写锁：进程死了自动放锁（RT11、D2）。父测试起本测试程序自己拿锁、杀它、再拿锁
//! （`08-std-store-env.md#lock`）。

use std::fs;
use std::path::PathBuf;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::{SessionId, Store, StoreError};
use agent_std::store::jsonl::JsonlStore;
use agent_std::store::jsonl_line::{lock_file, log_file};

struct TempDir {
    path: PathBuf,
}

impl TempDir {
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let name = format!("store-kill-{label}-{}-{nanos}", std::process::id());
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
async fn hold_lock_child() {
    let Ok(dir) = std::env::var("OA_LOCK_DIR") else {
        return;
    };
    let store = JsonlStore::new(PathBuf::from(&dir), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    let _lock = store.lock(&s1).await.expect("child holds the lock");
    fs::write(PathBuf::from(&dir).join("child-locked"), b"locked").expect("write the marker");
    tokio::time::sleep(Duration::from_secs(600)).await;
}

#[tokio::test]
async fn process_death_releases_lock() {
    let temp = TempDir::new("process-death");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    fs::write(log_file(&dir, &s1), b"").expect("write the empty log");

    let mut child = std::process::Command::new(std::env::current_exe().expect("current exe"))
        .args(["--exact", "hold_lock_child", "--nocapture"])
        .env("OA_LOCK_DIR", &dir)
        .stdout(std::process::Stdio::null())
        .stderr(std::process::Stdio::null())
        .spawn()
        .expect("spawn the child");

    let marker = dir.join("child-locked");
    let marker_deadline = Instant::now() + Duration::from_secs(10);
    while !marker.exists() {
        assert!(
            Instant::now() < marker_deadline,
            "child did not write the marker within 10s"
        );
        tokio::time::sleep(Duration::from_millis(50)).await;
    }

    assert!(
        matches!(
            store.lock(&s1).await,
            Err(StoreError::Locked { id }) if id == s1
        ),
        "the child's lock should still be held"
    );

    child.kill().expect("kill the child");
    let _ = child.wait();

    let lock_deadline = Instant::now() + Duration::from_secs(5);
    loop {
        match store.lock(&s1).await {
            Ok(_guard) => break,
            Err(StoreError::Locked { .. }) => {
                assert!(
                    Instant::now() < lock_deadline,
                    "lock not released within 5s after the child died"
                );
                tokio::time::sleep(Duration::from_millis(100)).await;
            }
            Err(other) => panic!("unexpected error while waiting for the lock: {other:?}"),
        }
    }
    assert!(
        lock_file(&dir, &s1).exists(),
        "lock file persists after process death"
    );
}
