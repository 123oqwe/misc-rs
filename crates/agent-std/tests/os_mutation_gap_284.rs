//! #284 补测试：agent-std jsonl 存储（#205 变异测试存活的变异体）。

use std::fs;
use std::path::PathBuf;
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::{BlobMeta, BlobRead, SessionId, Store, StoreError};
use agent_std::store::jsonl::JsonlStore;
use agent_std::store::jsonl_line::{blob_dir, sha256_hex};

fn meta() -> BlobMeta {
    BlobMeta {
        media_type: "text/plain".to_string(),
    }
}

struct TempDir {
    path: PathBuf,
}

impl TempDir {
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let name = format!("mut-284-{label}-{}-{nanos}", std::process::id());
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
async fn put_blob_at_single_max_bytes_allowed() {
    let temp = TempDir::new("max-boundary");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir, 5, 100);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let ok = store.put_blob(&s1, b"hello", meta()).await;
    assert!(
        ok.is_ok(),
        "put_blob_at_single_max_bytes_allowed: 恰好等于上限要允许"
    );
    let too_big = store.put_blob(&s1, b"world!", meta()).await;
    assert!(
        matches!(too_big, Err(StoreError::BlobTooLarge { limit: 5 })),
        "put_blob_at_single_max_bytes_allowed: 超 1 字节要 BlobTooLarge，实得 {too_big:?}"
    );
}

#[tokio::test]
async fn put_repairs_existing_hash_file_with_wrong_content() {
    let temp = TempDir::new("repair");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 5, 5);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let bytes = b"hello";
    let hash = sha256_hex(bytes);
    let blobs = blob_dir(&dir, &s1);
    fs::create_dir_all(&blobs).expect("create blobs dir");
    // 同名 hash 文件内容不对（长度 10，超出会话上限 5）：put 必须重写修复，不能早返回。
    fs::write(blobs.join(&hash), b"0123456789").expect("write corrupt blob");
    let put = store.put_blob(&s1, bytes, meta()).await;
    assert!(
        put.is_ok(),
        "put_repairs_existing_hash_file_with_wrong_content: 损坏同名文件要重写，实得 {put:?}"
    );
    assert_eq!(
        fs::read(blobs.join(&hash)).expect("read repaired blob"),
        bytes,
        "put_repairs_existing_hash_file_with_wrong_content: 文件内容要修好"
    );
    let got = store.get_blob(&s1, &put.expect("ref"), None).await;
    assert_eq!(
        got,
        Ok(BlobRead::Bytes(bytes.to_vec())),
        "put_repairs_existing_hash_file_with_wrong_content: 读回要正确"
    );
}

#[tokio::test]
async fn put_quota_ignores_non_hash_files_in_blobs_dir() {
    let temp = TempDir::new("non-hash");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 5, 5);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let blobs = blob_dir(&dir, &s1);
    fs::create_dir_all(&blobs).expect("create blobs dir");
    // 遗留的临时文件（名字不是 hash）不算进会话配额。
    fs::write(blobs.join(".tmp-leftover-0-0"), [0u8; 100]).expect("write leftover tmp file");
    let put = store.put_blob(&s1, b"hello", meta()).await;
    assert!(
        put.is_ok(),
        "put_quota_ignores_non_hash_files_in_blobs_dir: 非 hash 文件不算配额，实得 {put:?}"
    );
}

#[tokio::test]
async fn put_quota_boundary_with_absent_blob_dir() {
    let temp = TempDir::new("quota-boundary");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir, 10, 5);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let over = store.put_blob(&s1, b"world!", meta()).await;
    assert!(
        matches!(over, Err(StoreError::BlobQuota { limit: 5 })),
        "put_quota_boundary_with_absent_blob_dir: 超会话上限要 BlobQuota，实得 {over:?}"
    );
    let exact = store.put_blob(&s1, b"hello", meta()).await;
    assert!(
        exact.is_ok(),
        "put_quota_boundary_with_absent_blob_dir: 恰好等于会话上限要允许，实得 {exact:?}"
    );
}

#[cfg(unix)]
mod unix_only {
    use std::fs;
    use std::os::unix::fs::PermissionsExt;

    use agent_runtime::os;
    use agent_runtime::{BlobMeta, SessionId, Store, StoreError};
    use agent_std::store::jsonl::JsonlStore;
    use agent_std::store::jsonl_line::blob_dir;

    use super::TempDir;

    fn is_root() -> bool {
        std::process::Command::new("id")
            .arg("-u")
            .output()
            .ok()
            .and_then(|o| String::from_utf8(o.stdout).ok())
            .is_some_and(|s| s.trim() == "0")
    }

    fn meta() -> BlobMeta {
        BlobMeta {
            media_type: "text/plain".to_string(),
        }
    }

    #[tokio::test]
    async fn put_returns_io_when_blobs_dir_unreadable() {
        if is_root() {
            return;
        }
        let temp = TempDir::new("read-dir-io");
        let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
        let store = JsonlStore::new(dir.clone(), 5, 5);
        let s1 = SessionId("s1".to_string());
        store.create(&s1).await.expect("create s1");
        let blobs = blob_dir(&dir, &s1);
        fs::create_dir_all(&blobs).expect("create blobs dir");
        fs::set_permissions(&blobs, fs::Permissions::from_mode(0o000))
            .expect("chmod blobs dir 000");
        let put = store.put_blob(&s1, b"hello", meta()).await;
        let _ = fs::set_permissions(&blobs, fs::Permissions::from_mode(0o700));
        let _ = fs::remove_dir_all(&blobs);
        assert!(
            matches!(put, Err(StoreError::Io { .. })),
            "put_returns_io_when_blobs_dir_unreadable: 目录读不了要 Io，不能当成不存在，实得 {put:?}"
        );
    }

    #[tokio::test]
    async fn get_returns_io_when_blob_unreadable() {
        if is_root() {
            return;
        }
        let temp = TempDir::new("read-blob-io");
        let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
        let store = JsonlStore::new(dir.clone(), 5, 5);
        let s1 = SessionId("s1".to_string());
        store.create(&s1).await.expect("create s1");
        let put = store
            .put_blob(&s1, b"hello", meta())
            .await
            .expect("put hello");
        let path = blob_dir(&dir, &s1).join(&put.hash);
        fs::set_permissions(&path, fs::Permissions::from_mode(0o000)).expect("chmod blob 000");
        let got = store.get_blob(&s1, &put, None).await;
        let _ = fs::set_permissions(&path, fs::Permissions::from_mode(0o600));
        assert!(
            matches!(got, Err(StoreError::Io { .. })),
            "get_returns_io_when_blob_unreadable: 读不了要 Io，不能算 Gone，实得 {got:?}"
        );
    }

    #[tokio::test]
    async fn create_returns_io_on_permission_error() {
        if is_root() {
            return;
        }
        let temp = TempDir::new("create-io");
        let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
        let store = JsonlStore::new(dir.clone(), 5, 5);
        fs::set_permissions(&dir, fs::Permissions::from_mode(0o500)).expect("chmod dir 500");
        let s1 = SessionId("s1".to_string());
        let created = store.create(&s1).await;
        let _ = fs::set_permissions(&dir, fs::Permissions::from_mode(0o700));
        assert!(
            matches!(created, Err(StoreError::Io { .. })),
            "create_returns_io_on_permission_error: 非 AlreadyExists 错误要 Io，不能算 Exists，实得 {created:?}"
        );
    }

    #[tokio::test]
    async fn list_returns_io_when_sessions_dir_unreadable() {
        if is_root() {
            return;
        }
        let temp = TempDir::new("list-io");
        let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
        let store = JsonlStore::new(dir.clone(), 5, 5);
        let s1 = SessionId("s1".to_string());
        store.create(&s1).await.expect("create s1");
        fs::set_permissions(&dir, fs::Permissions::from_mode(0o000)).expect("chmod dir 000");
        let listed = store.list().await;
        let _ = fs::set_permissions(&dir, fs::Permissions::from_mode(0o700));
        assert!(
            matches!(listed, Err(StoreError::Io { .. })),
            "list_returns_io_when_sessions_dir_unreadable: 目录读不了要 Io，不能当空列表，实得 {listed:?}"
        );
    }
}
