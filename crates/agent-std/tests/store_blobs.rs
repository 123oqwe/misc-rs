//! jsonl 内容块（D1、SEC12、G12）：按会话放、临时文件落盘改名再同步目录、两个上限、读时核对 sha256
//! （`08-std-store-env.md#blobs`）。

use std::fs;
use std::future::Future;
use std::path::PathBuf;
use std::task::{Context, Poll};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::{
    is_blob_hash, BlobMeta, BlobRead, BlobRef, GoneReason, SessionId, Store, StoreError,
};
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
        let name = format!("store-blobs-{label}-{}-{nanos}", std::process::id());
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
async fn roundtrip() {
    let temp = TempDir::new("roundtrip");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let blob = store
        .put_blob(&s1, b"hello", meta())
        .await
        .expect("put hello");
    assert_eq!(
        blob,
        BlobRef {
            hash: "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824".to_string(),
            len: 5,
            media_type: "text/plain".to_string(),
        },
        "ref of hello"
    );
    assert_eq!(
        fs::read(blob_dir(&dir, &s1).join(&blob.hash)).expect("read the blob file"),
        b"hello",
        "blob file holds the bytes"
    );
    assert_eq!(
        store.get_blob(&s1, &blob, None).await.expect("get hello"),
        BlobRead::Bytes(b"hello".to_vec()),
        "get returns the bytes"
    );
    let names: Vec<String> = fs::read_dir(blob_dir(&dir, &s1))
        .expect("read the blobs dir")
        .map(|entry| {
            entry
                .expect("entry")
                .file_name()
                .to_string_lossy()
                .into_owned()
        })
        .collect();
    assert!(
        names.iter().all(|name| !name.starts_with(".tmp-")),
        "no .tmp- files left: {names:?}"
    );
}

#[tokio::test]
async fn range() {
    let temp = TempDir::new("range");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let blob = store
        .put_blob(&s1, b"hello", meta())
        .await
        .expect("put hello");
    let reversed_start = 4u64;
    let reversed_end = 2u64;
    for (range, want) in [
        (Some(1..3), &b"el"[..]),
        (Some(3..100), &b"lo"[..]),
        (Some(reversed_start..reversed_end), &b""[..]),
        (Some(9..10), &b""[..]),
    ] {
        let what = format!("get_blob range {range:?}");
        assert_eq!(
            store
                .get_blob(&s1, &blob, range)
                .await
                .expect("get the range"),
            BlobRead::Bytes(want.to_vec()),
            "{what}"
        );
    }
}

#[tokio::test]
async fn too_large() {
    let temp = TempDir::new("too-large");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 4, 100);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    assert!(
        matches!(
            store.put_blob(&s1, b"hello", meta()).await,
            Err(StoreError::BlobTooLarge { limit: 4 })
        ),
        "hello is larger than the single-blob limit"
    );
    assert!(
        !blob_dir(&dir, &s1).exists(),
        "blobs dir is not created on BlobTooLarge"
    );
}

#[tokio::test]
async fn quota() {
    let temp = TempDir::new("quota");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 100, 8);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let hello = store
        .put_blob(&s1, b"hello", meta())
        .await
        .expect("put hello");
    assert!(
        matches!(
            store.put_blob(&s1, b"abcd", meta()).await,
            Err(StoreError::BlobQuota { limit: 8 })
        ),
        "hello + abcd = 9 exceeds the session quota"
    );
    let again = store
        .put_blob(&s1, b"hello", meta())
        .await
        .expect("put hello again");
    assert_eq!(again, hello, "same ref, no extra quota");
    store
        .put_blob(&s1, b"abc", meta())
        .await
        .expect("5 + 3 = 8 fits the quota");
}

#[tokio::test]
async fn quota_concurrent_puts() {
    let temp = TempDir::new("quota-concurrent");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 100, 8);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    store.put_blob(&s1, b"ab", meta()).await.expect("put ab");
    let (first, second, third) = tokio::join!(
        store.put_blob(&s1, b"11111", meta()),
        store.put_blob(&s1, b"22222", meta()),
        store.put_blob(&s1, b"33333", meta()),
    );
    let stored = [first.is_ok(), second.is_ok(), third.is_ok()]
        .iter()
        .filter(|ok| **ok)
        .count();
    assert_eq!(stored, 1, "2 + 5 fits the quota of 8, 2 + 5 + 5 does not");
    for result in [first, second, third] {
        if let Err(error) = result {
            assert!(
                matches!(error, StoreError::BlobQuota { limit: 8 }),
                "every failed concurrent put is BlobQuota {{ limit: 8 }}, got {error:?}"
            );
        }
    }
}

#[tokio::test]
async fn same_content_concurrent_puts() {
    let temp = TempDir::new("same-content-concurrent");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 100, 5);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let (first, second) = tokio::join!(
        store.put_blob(&s1, b"hello", meta()),
        store.put_blob(&s1, b"hello", meta()),
    );
    let first = first.expect("first hello");
    let second = second.expect("second hello");
    assert_eq!(first, second, "both puts return the same reference");
    let files: Vec<_> = fs::read_dir(blob_dir(&dir, &s1))
        .expect("read the blobs dir")
        .filter_map(|entry| entry.ok())
        .map(|entry| entry.path())
        .filter(|path| {
            path.file_name()
                .and_then(|name| name.to_str())
                .is_some_and(|name| !name.starts_with(".tmp-"))
        })
        .collect();
    assert_eq!(files.len(), 1, "one stored blob");
    assert_eq!(
        fs::metadata(&files[0]).expect("metadata").len(),
        5,
        "the stored blob is 5 bytes"
    );
    assert!(
        matches!(
            store.put_blob(&s1, b"x", meta()).await,
            Err(StoreError::BlobQuota { limit: 5 })
        ),
        "5 + 1 exceeds the quota of 5"
    );
}

#[tokio::test]
async fn missing_and_tampered() {
    let temp = TempDir::new("missing-tampered");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let hello = store
        .put_blob(&s1, b"hello", meta())
        .await
        .expect("put hello");
    let abc = BlobRef {
        hash: sha256_hex(b"abc"),
        len: 3,
        media_type: "text/plain".to_string(),
    };
    assert_eq!(
        store.get_blob(&s1, &abc, None).await.expect("get abc"),
        BlobRead::Gone(GoneReason::NotKept),
        "a valid hash never stored reads Gone"
    );
    fs::write(blob_dir(&dir, &s1).join(&hello.hash), b"jello").expect("tamper with the blob");
    assert_eq!(
        store.get_blob(&s1, &hello, None).await.expect("get hello"),
        BlobRead::Gone(GoneReason::NotKept),
        "a mismatched sha256 reads Gone"
    );
    store
        .put_blob(&s1, b"hello", meta())
        .await
        .expect("put hello again replaces the tampered blob");
    assert_eq!(
        store.get_blob(&s1, &hello, None).await.expect("get hello"),
        BlobRead::Bytes(b"hello".to_vec()),
        "re-putting hello repairs the tampered blob"
    );
}

#[tokio::test]
async fn per_session() {
    let temp = TempDir::new("per-session");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    let s2 = SessionId("s2".to_string());
    store.create(&s1).await.expect("create s1");
    store.create(&s2).await.expect("create s2");
    let hello = store
        .put_blob(&s1, b"hello", meta())
        .await
        .expect("put hello into s1");
    assert_eq!(
        store
            .get_blob(&s2, &hello, None)
            .await
            .expect("get from s2"),
        BlobRead::Gone(GoneReason::NotKept),
        "blobs are per-session"
    );
}

#[tokio::test]
async fn get_check_order() {
    let temp = TempDir::new("get-check-order");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 16777216, 1073741824);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let valid = BlobRef {
        hash: "0".repeat(64),
        len: 1,
        media_type: "text/plain".to_string(),
    };
    let s9 = SessionId("s9".to_string());
    assert!(
        matches!(
            store
                .get_blob(&SessionId("Ab".to_string()), &valid, None)
                .await,
            Err(StoreError::BadSessionId { id }) if id == "Ab"
        ),
        "bad session id is checked first"
    );
    let bad_hash = BlobRef {
        hash: "ABC".to_string(),
        len: 1,
        media_type: "text/plain".to_string(),
    };
    assert!(
        matches!(
            store.get_blob(&s1, &bad_hash, None).await,
            Err(StoreError::BadBlobHash { hash }) if hash == "ABC"
        ),
        "bad hash is checked before session existence"
    );
    assert!(
        matches!(
            store.get_blob(&s9, &valid, None).await,
            Err(StoreError::NotFound { id }) if id == s9
        ),
        "missing session is NotFound"
    );
}

#[tokio::test]
async fn put_check_order() {
    let temp = TempDir::new("put-check-order");
    let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
    let store = JsonlStore::new(dir.clone(), 4, 100);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let s9 = SessionId("s9".to_string());
    assert!(
        matches!(
            store.put_blob(&SessionId("Ab".to_string()), b"hello", meta()).await,
            Err(StoreError::BadSessionId { id }) if id == "Ab"
        ),
        "bad session id is checked before the single-blob limit"
    );
    assert!(
        matches!(
            store.put_blob(&s9, b"hello", meta()).await,
            Err(StoreError::NotFound { id }) if id == s9
        ),
        "missing session is checked before the single-blob limit"
    );
}

fn stored_bytes(dir: &std::path::Path, id: &SessionId) -> u64 {
    let Ok(entries) = fs::read_dir(blob_dir(dir, id)) else {
        return 0;
    };
    entries
        .filter_map(Result::ok)
        .filter_map(|entry| {
            let name = entry.file_name();
            let name = name.to_str()?;
            if !is_blob_hash(name) {
                return None;
            }
            Some(entry.metadata().ok()?.len())
        })
        .sum()
}

#[tokio::test]
async fn dropped_put_does_not_undercount() {
    const LIMIT: u64 = 20;
    let first = b"0123456789";
    let second = b"abcdefghij";
    let third = b"klmnopqrst";
    let mut completed = false;
    for n in 1..=500 {
        let temp = TempDir::new(&format!("dropped-put-{n}"));
        let dir = os::real_path(&temp.path).expect("resolve the temporary directory");
        let store = JsonlStore::new(dir.clone(), 100, LIMIT);
        let sid = SessionId("s1".to_string());
        store.create(&sid).await.expect("create s1");
        let mut future = Box::pin(store.put_blob(&sid, first, meta()));
        let mut ready = None;
        for _ in 0..n {
            let mut cx = Context::from_waker(std::task::Waker::noop());
            if let Poll::Ready(result) = future.as_mut().poll(&mut cx) {
                ready = Some(result);
                break;
            }
            tokio::time::sleep(std::time::Duration::from_millis(1)).await;
        }
        if let Some(result) = ready {
            result.expect("the first blob eventually completes");
            completed = true;
            break;
        }
        drop(future);
        tokio::time::sleep(std::time::Duration::from_millis(50)).await;
        store
            .put_blob(&sid, second, meta())
            .await
            .expect("the second blob fits the quota");
        let _ = store.put_blob(&sid, third, meta()).await;
        assert!(
            stored_bytes(&dir, &sid) <= LIMIT,
            "n={n}: stored bytes must not exceed the quota of {LIMIT}"
        );
    }
    assert!(completed, "put_blob must complete within 500 polls");
}
