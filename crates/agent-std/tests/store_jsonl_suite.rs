//! jsonl Store 过 Store 一致性测试套件（R19、M12）：一个临时父目录和一个 AtomicU64 计数，每次造一个新的 JsonlStore
//! （`08-std-store-env.md#jsonl`）。

use std::fs;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Arc;
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::testkit::run_store_suite;
use agent_runtime::Store;
use agent_std::store::jsonl::JsonlStore;

struct TempDir {
    path: PathBuf,
}

impl TempDir {
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let name = format!("store-jsonl-suite-{label}-{}-{nanos}", std::process::id());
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

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn store_suite() {
    let temp = TempDir::new("suite");
    let parent = os::real_path(&temp.path).expect("resolve the temporary directory");
    let n = AtomicU64::new(0);
    run_store_suite(|| -> Arc<dyn Store> {
        let id = n.fetch_add(1, Ordering::Relaxed);
        Arc::new(JsonlStore::new(
            parent.join(format!("s{id}")),
            16777216,
            1073741824,
        ))
    })
    .await;
}
