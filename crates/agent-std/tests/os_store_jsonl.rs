#![cfg(unix)]
//! jsonl 存储里只在 Unix 上成立的用例：会话目录的权限是 0o700（`08-std-store-env.md#jsonl-log`）。

use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::{SessionId, Store};
use agent_std::store::jsonl::JsonlStore;

struct TempDir {
    path: PathBuf,
}

impl TempDir {
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let name = format!("os-store-jsonl-{label}-{}-{nanos}", std::process::id());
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
async fn os_private_dir() {
    let temp = TempDir::new("private-dir");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let sessions = dir.join("sessions");
    let store = JsonlStore::new(sessions.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let mode = fs::metadata(&sessions)
        .expect("metadata of the sessions dir")
        .permissions()
        .mode();
    assert_eq!(mode & 0o777, 0o700, "sessions dir is 0o700");
}
