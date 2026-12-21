//! 覆盖率盲区补测试：本地 Env 的文件错误换算、jsonl 锁和日志的错误与列表分支、instructions 的错误路径、内容块扫描。

use std::fs;
use std::ops::Range;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Arc;
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::testkit::assemble_ctx;
use agent_runtime::{
    Access, BlobMeta, BlobRead, BlobRef, CancelToken, DirEntry, Env, EnvError, ExecSpec,
    ExecStatus, Extension, FileKind, FileMeta, Json, OutputSink, SessionId, Store, StoreError,
};
use agent_std::env::local::LocalEnv;
use agent_std::ext::instructions::Instructions;
use agent_std::store::jsonl::JsonlStore;
use agent_std::store::jsonl_line::{blob_dir, encode_line, lock_file, log_file};
use async_trait::async_trait;

static TEMP_COUNT: AtomicU64 = AtomicU64::new(0);

struct TempDir {
    path: PathBuf,
}

impl TempDir {
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let count = TEMP_COUNT.fetch_add(1, Ordering::Relaxed);
        let name = format!(
            "coverage-gaps-std-{label}-{}-{count}-{nanos}",
            std::process::id()
        );
        let path = std::env::temp_dir().join(name);
        fs::create_dir(&path).expect("create the temporary directory");
        TempDir { path }
    }

    fn real(&self) -> PathBuf {
        os::real_path(&self.path).expect("resolve the temporary directory")
    }
}

impl Drop for TempDir {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.path);
    }
}

fn local_env(root: &Path) -> LocalEnv {
    LocalEnv::new(
        root.to_path_buf(),
        Vec::new(),
        Vec::new(),
        None,
        1048576,
        1048576,
    )
    .expect("create the local env")
}

fn e1(id: &str) -> agent_runtime::Event {
    let text = format!(
        r#"{{"v":1,"seq":1,"at_ms":1700000000000,"body":{{"type":"SessionStarted","session":"{id}","root":"/work","names":{{"model":"m","env":"local","compactor":"summary","tools":[],"extensions":[],"profile":"default"}},"limits":{{}},"labels":[]}}}}"#
    );
    serde_json::from_str(&text).expect("parse SessionStarted")
}

fn store(dir: &Path) -> JsonlStore {
    JsonlStore::new(dir.to_path_buf(), 16777216, 1073741824)
}

fn blob_meta() -> BlobMeta {
    BlobMeta {
        media_type: "text/plain".to_string(),
    }
}

#[tokio::test]
async fn local_files_write_rejects_paths_without_parent_or_name() {
    let temp = TempDir::new("write-no-parent-or-name");
    let root = temp.real();
    let env = local_env(&root);

    let no_parent = env
        .write(Path::new(""), b"x")
        .await
        .expect_err("an empty path has no parent directory");
    assert!(
        matches!(&no_parent, EnvError::Io { message } if message.contains("the path has no parent directory")),
        "local_files_write_rejects_paths_without_parent_or_name: {no_parent:?}"
    );

    let no_name = root.join("..");
    let result = env
        .write(&no_name, b"x")
        .await
        .expect_err("a path ending in .. has no file name");
    assert!(
        matches!(&result, EnvError::Io { message } if message.contains("the path has no file name")),
        "local_files_write_rejects_paths_without_parent_or_name: {result:?}"
    );
}

#[tokio::test]
async fn local_files_write_over_readonly_directory_hits_make_writable() {
    let temp = TempDir::new("write-readonly-dir");
    let root = temp.real();
    let env = local_env(&root);
    let target = root.join("d");
    fs::create_dir(&target).expect("create the target directory");
    let original = fs::metadata(&target)
        .expect("metadata of the target directory")
        .permissions();
    let mut readonly = original.clone();
    readonly.set_readonly(true);
    fs::set_permissions(&target, readonly).expect("mark the target directory read-only");

    let result = env.write(&target, b"new").await;

    fs::set_permissions(&target, original).expect("restore the target directory permissions");
    assert!(
        matches!(result, Err(EnvError::Io { .. })),
        "local_files_write_over_readonly_directory_hits_make_writable: writing over a read-only directory must fail, got {result:?}"
    );
}

#[tokio::test]
async fn local_files_metadata_reports_other_kind_for_device() {
    let temp = TempDir::new("metadata-other");
    let root = temp.real();
    let env = local_env(&root);
    let device = Path::new("/dev/null");
    if !device.exists() {
        return;
    }
    let meta = env
        .metadata(device)
        .await
        .expect("metadata of a character device");
    assert_eq!(
        meta.kind,
        FileKind::Other,
        "local_files_metadata_reports_other_kind_for_device: {meta:?}"
    );
}

#[tokio::test]
async fn jsonl_lock_try_exists_error_when_store_dir_is_file() {
    let temp = TempDir::new("lock-dir-file");
    let root = temp.real();
    let blocker = root.join("notdir");
    fs::write(&blocker, b"x").expect("write the blocker file");
    let store = store(&blocker);
    let s1 = SessionId("s1".to_string());
    let result = store.lock(&s1).await.err();
    assert!(
        matches!(
            result,
            Some(StoreError::Io { .. }) | Some(StoreError::NotFound { .. })
        ),
        "jsonl_lock_try_exists_error_when_store_dir_is_file: {result:?}"
    );
}

#[tokio::test]
async fn jsonl_lock_recover_log_is_directory() {
    let temp = TempDir::new("lock-log-dir");
    let root = temp.real();
    let store = store(&root);
    let s1 = SessionId("s1".to_string());
    fs::create_dir(log_file(&root, &s1)).expect("create a directory at the log path");
    let result = store.lock(&s1).await.err();
    assert!(
        matches!(result, Some(StoreError::Io { .. })),
        "jsonl_lock_recover_log_is_directory: {result:?}"
    );
}

#[tokio::test]
async fn jsonl_lock_open_lock_file_is_directory() {
    let temp = TempDir::new("lock-file-dir");
    let root = temp.real();
    let store = store(&root);
    let s1 = SessionId("s1".to_string());
    fs::write(log_file(&root, &s1), b"").expect("write an empty log");
    fs::create_dir(lock_file(&root, &s1)).expect("create a directory at the lock path");
    let result = store.lock(&s1).await.err();
    assert!(
        matches!(result, Some(StoreError::Io { .. })),
        "jsonl_lock_open_lock_file_is_directory: {result:?}"
    );
}

#[tokio::test]
async fn jsonl_lock_readonly_half_line_fails_to_open_for_write() {
    let temp = TempDir::new("lock-readonly-recover");
    let root = temp.real();
    let store = store(&root);
    let s1 = SessionId("s1".to_string());
    let log = log_file(&root, &s1);
    let mut bytes = encode_line(1, &[e1("s1")]);
    bytes.extend_from_slice(b"{\"v\":1,\"fi");
    fs::write(&log, &bytes).expect("write L1 plus a half line");
    let original = fs::metadata(&log)
        .expect("metadata of the log")
        .permissions();
    let mut readonly = original.clone();
    readonly.set_readonly(true);
    fs::set_permissions(&log, readonly).expect("mark the log read-only");
    if fs::OpenOptions::new().write(true).open(&log).is_ok() {
        fs::set_permissions(&log, original).expect("restore the log permissions");
        return;
    }
    let result = store.lock(&s1).await.err();
    fs::set_permissions(&log, original).expect("restore the log permissions");
    assert!(
        matches!(result, Some(StoreError::Io { .. })),
        "jsonl_lock_readonly_half_line_fails_to_open_for_write: {result:?}"
    );
}

#[tokio::test]
async fn jsonl_log_create_dir_error() {
    let temp = TempDir::new("log-create-dir-error");
    let root = temp.real();
    let blocker = root.join("notdir");
    fs::write(&blocker, b"x").expect("write the blocker file");
    let store = store(&blocker.join("sessions"));
    let result = store.create(&SessionId("s1".to_string())).await;
    assert!(
        matches!(result, Err(StoreError::Io { .. })),
        "jsonl_log_create_dir_error: {result:?}"
    );
}

#[tokio::test]
async fn jsonl_log_append_try_exists_error_when_store_dir_is_file() {
    let temp = TempDir::new("log-append-dir-file");
    let root = temp.real();
    let blocker = root.join("notdir");
    fs::write(&blocker, b"x").expect("write the blocker file");
    let store = store(&blocker);
    let result = store.append(&SessionId("s1".to_string()), 0, &[]).await;
    assert!(
        matches!(
            result,
            Err(StoreError::Io { .. }) | Err(StoreError::NotFound { .. })
        ),
        "jsonl_log_append_try_exists_error_when_store_dir_is_file: {result:?}"
    );
}

#[tokio::test]
async fn jsonl_log_append_open_error_when_log_readonly() {
    let temp = TempDir::new("log-append-readonly");
    let root = temp.real();
    let store = store(&root);
    let s1 = SessionId("s1".to_string());
    store.create(&s1).await.expect("create s1");
    let guard = store.lock(&s1).await.expect("lock s1");
    let log = log_file(&root, &s1);
    let original = fs::metadata(&log)
        .expect("metadata of the log")
        .permissions();
    let mut readonly = original.clone();
    readonly.set_readonly(true);
    fs::set_permissions(&log, readonly).expect("mark the log read-only");
    let result = store.append(&s1, 0, &[e1("s1")]).await;
    fs::set_permissions(&log, original).expect("restore the log permissions");
    drop(guard);
    if result.is_ok() {
        return;
    }
    assert!(
        matches!(result, Err(StoreError::Io { .. })),
        "jsonl_log_append_open_error_when_log_readonly: {result:?}"
    );
}

#[tokio::test]
async fn jsonl_log_read_log_is_directory() {
    let temp = TempDir::new("log-read-dir");
    let root = temp.real();
    let store = store(&root);
    let s1 = SessionId("s1".to_string());
    fs::create_dir(log_file(&root, &s1)).expect("create a directory at the log path");
    let result = store.read(&s1, 1).await;
    assert!(
        matches!(result, Err(StoreError::Io { .. })),
        "jsonl_log_read_log_is_directory: {result:?}"
    );
}

#[tokio::test]
async fn jsonl_log_list_corrupt_first_line() {
    let temp = TempDir::new("list-corrupt-first");
    let root = temp.real();
    let store = store(&root);
    let s1 = SessionId("s1".to_string());
    fs::write(log_file(&root, &s1), b"xyz\n").expect("write a corrupt first line");
    match store.list().await {
        Err(StoreError::Corrupt { message }) => assert!(
            message.starts_with("session s1: line 1 is not a valid log line: "),
            "jsonl_log_list_corrupt_first_line: {message}"
        ),
        other => panic!("jsonl_log_list_corrupt_first_line: expected Corrupt, got {other:?}"),
    }
}

#[tokio::test]
async fn jsonl_log_list_first_line_too_long_with_newline() {
    let temp = TempDir::new("list-long-with-newline");
    let root = temp.real();
    let store = store(&root);
    let s1 = SessionId("s1".to_string());
    let mut bytes = vec![b'a'; 1_048_576];
    bytes.push(b'\n');
    fs::write(log_file(&root, &s1), &bytes).expect("write an oversized first line");
    match store.list().await {
        Err(StoreError::Corrupt { message }) => assert!(
            message.contains("first line is longer than 1048576 bytes"),
            "jsonl_log_list_first_line_too_long_with_newline: {message}"
        ),
        other => panic!(
            "jsonl_log_list_first_line_too_long_with_newline: expected Corrupt, got {other:?}"
        ),
    }
}

#[tokio::test]
async fn jsonl_log_list_first_line_too_long_without_newline() {
    let temp = TempDir::new("list-long-no-newline");
    let root = temp.real();
    let store = store(&root);
    let s1 = SessionId("s1".to_string());
    let bytes = vec![b'a'; 1_048_577];
    fs::write(log_file(&root, &s1), &bytes).expect("write an oversized unterminated line");
    match store.list().await {
        Err(StoreError::Corrupt { message }) => assert!(
            message.contains("first line is longer than 1048576 bytes"),
            "jsonl_log_list_first_line_too_long_without_newline: {message}"
        ),
        other => panic!(
            "jsonl_log_list_first_line_too_long_without_newline: expected Corrupt, got {other:?}"
        ),
    }
}

#[tokio::test]
async fn jsonl_log_list_first_line_unreadable() {
    let temp = TempDir::new("list-first-line-unreadable");
    let root = temp.real();
    let store = store(&root);
    let s1 = SessionId("s1".to_string());
    fs::create_dir(log_file(&root, &s1)).expect("create a directory at the log path");
    let result = store.list().await;
    assert!(
        matches!(result, Err(StoreError::Io { .. })),
        "jsonl_log_list_first_line_unreadable: {result:?}"
    );
}

#[tokio::test]
async fn jsonl_blobs_put_try_exists_error_when_store_dir_is_file() {
    let temp = TempDir::new("blobs-put-dir-file");
    let root = temp.real();
    let blocker = root.join("notdir");
    fs::write(&blocker, b"x").expect("write the blocker file");
    let store = store(&blocker);
    let result = store
        .put_blob(&SessionId("s1".to_string()), b"hello", blob_meta())
        .await;
    assert!(
        matches!(
            result,
            Err(StoreError::Io { .. }) | Err(StoreError::NotFound { .. })
        ),
        "jsonl_blobs_put_try_exists_error_when_store_dir_is_file: {result:?}"
    );
}

#[tokio::test]
async fn jsonl_blobs_get_try_exists_error_when_store_dir_is_file() {
    let temp = TempDir::new("blobs-get-dir-file");
    let root = temp.real();
    let blocker = root.join("notdir");
    fs::write(&blocker, b"x").expect("write the blocker file");
    let store = store(&blocker);
    let blob = BlobRef {
        hash: "0".repeat(64),
        len: 1,
        media_type: "text/plain".to_string(),
    };
    let result = store
        .get_blob(&SessionId("s1".to_string()), &blob, None)
        .await;
    assert!(
        matches!(
            result,
            Err(StoreError::Io { .. }) | Err(StoreError::NotFound { .. })
        ),
        "jsonl_blobs_get_try_exists_error_when_store_dir_is_file: {result:?}"
    );
}

#[tokio::test]
async fn jsonl_blobs_scan_used_skips_directory_named_like_hash() {
    let temp = TempDir::new("blobs-scan-skips-dir");
    let root = temp.real();
    let s1 = SessionId("s1".to_string());
    let first = JsonlStore::new(root.clone(), 100, 5);
    first.create(&s1).await.expect("create s1");
    let dir = blob_dir(&root, &s1);
    fs::create_dir_all(dir.join("a".repeat(64))).expect("create a directory named like a hash");
    let second = JsonlStore::new(root.clone(), 100, 5);
    let blob = second
        .put_blob(&s1, b"hello", blob_meta())
        .await
        .expect("the directory is not counted toward the quota");
    assert_eq!(
        second.get_blob(&s1, &blob, None).await.expect("get hello"),
        BlobRead::Bytes(b"hello".to_vec()),
        "jsonl_blobs_scan_used_skips_directory_named_like_hash"
    );
}

enum Fault {
    ResolveIo,
    MetadataIo,
    MetadataDir,
    ReadIo,
}

struct StubEnv {
    root: PathBuf,
    fault: Fault,
}

#[async_trait]
impl Env for StubEnv {
    fn root(&self) -> &Path {
        &self.root
    }

    fn resolve(&self, path: &str, _access: Access) -> Result<PathBuf, EnvError> {
        if matches!(self.fault, Fault::ResolveIo) {
            return Err(EnvError::Io {
                message: "resolve boom".to_string(),
            });
        }
        Ok(self.root.join(path))
    }

    async fn exec(
        &self,
        _spec: ExecSpec,
        _out: OutputSink,
        _cancel: CancelToken,
    ) -> Result<ExecStatus, EnvError> {
        Err(EnvError::Unavailable {
            message: "exec not supported".to_string(),
        })
    }

    async fn read(&self, _path: &Path, _range: Option<Range<u64>>) -> Result<Vec<u8>, EnvError> {
        if matches!(self.fault, Fault::ReadIo) {
            return Err(EnvError::Io {
                message: "read boom".to_string(),
            });
        }
        Ok(Vec::new())
    }

    async fn write(&self, _path: &Path, _bytes: &[u8]) -> Result<(), EnvError> {
        Ok(())
    }

    async fn metadata(&self, _path: &Path) -> Result<FileMeta, EnvError> {
        match self.fault {
            Fault::MetadataIo => Err(EnvError::Io {
                message: "metadata boom".to_string(),
            }),
            Fault::MetadataDir => Ok(FileMeta {
                kind: FileKind::Dir,
                len: 0,
            }),
            _ => Ok(FileMeta {
                kind: FileKind::File,
                len: 0,
            }),
        }
    }

    async fn read_dir(&self, _path: &Path) -> Result<Vec<DirEntry>, EnvError> {
        Ok(Vec::new())
    }
}

async fn run_instructions(
    fault: Fault,
) -> Result<agent_runtime::Assembly, agent_runtime::ExtError> {
    let env = Arc::new(StubEnv {
        root: PathBuf::from("/work"),
        fault,
    });
    Instructions::new(None)
        .assemble(&assemble_ctx(env, Json::Null, Vec::new()))
        .await
}

#[tokio::test]
async fn instructions_resolve_io_error_is_reported() {
    let error = run_instructions(Fault::ResolveIo)
        .await
        .err()
        .expect("resolve error must surface");
    assert_eq!(
        error.message,
        "instructions: cannot read AGENTS.override.md: Io { message: \"resolve boom\" }",
        "instructions_resolve_io_error_is_reported"
    );
}

#[tokio::test]
async fn instructions_metadata_io_error_is_reported() {
    let error = run_instructions(Fault::MetadataIo)
        .await
        .err()
        .expect("metadata error must surface");
    assert_eq!(
        error.message,
        "instructions: cannot read AGENTS.override.md: Io { message: \"metadata boom\" }",
        "instructions_metadata_io_error_is_reported"
    );
}

#[tokio::test]
async fn instructions_non_file_metadata_is_skipped() {
    let assembly = run_instructions(Fault::MetadataDir)
        .await
        .expect("directories are skipped");
    assert_eq!(
        assembly.prompt, None,
        "instructions_non_file_metadata_is_skipped"
    );
}

#[tokio::test]
async fn instructions_read_io_error_is_reported() {
    let error = run_instructions(Fault::ReadIo)
        .await
        .err()
        .expect("read error must surface");
    assert_eq!(
        error.message,
        "instructions: cannot read AGENTS.override.md: Io { message: \"read boom\" }",
        "instructions_read_io_error_is_reported"
    );
}
