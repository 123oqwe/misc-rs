//! Env 契约测试（`08-std-store-env.md#env-path`、`08-std-store-env.md#env-resolve`、`08-std-store-env.md#env-files`、
//! `04-runtime-contracts.md#env`）：同一组用例分别在 `MemEnv` 和 `LocalEnv`（临时目录）上跑，两边要么结果相同，
//! 要么报同一种 `EnvError`。

use std::fs;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::testkit::MemEnv;
use agent_runtime::{Access, DirEntry, Env, EnvError, FileKind};
use agent_std::env::local::LocalEnv;

static TEMP_COUNT: AtomicU32 = AtomicU32::new(0);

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
            "env-contract-{label}-{}-{count}-{nanos}",
            std::process::id()
        );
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

struct Pair {
    _temp: TempDir,
    mem: MemEnv,
    local: LocalEnv,
}

impl Pair {
    fn new(label: &str) -> Pair {
        let temp = TempDir::new(label);
        let t = os::real_path(&temp.path).expect("resolve the temporary directory");
        let root = t.join("root");
        fs::create_dir(&root).expect("create the local root");
        let root = os::real_path(&root).expect("resolve the shared root");
        let local = LocalEnv::new(root.clone(), Vec::new(), Vec::new(), None, 1048576, 1048576)
            .expect("create the local env");
        Pair {
            _temp: temp,
            mem: MemEnv::new(root),
            local,
        }
    }

    fn each(&self) -> [&dyn Env; 2] {
        [&self.mem as &dyn Env, &self.local as &dyn Env]
    }
}

async fn write_file(env: &dyn Env, path: &str, bytes: &[u8]) {
    let resolved = env
        .resolve(path, Access::Write)
        .unwrap_or_else(|error| panic!("resolve {path}: {error:?}"));
    env.write(&resolved, bytes)
        .await
        .unwrap_or_else(|error| panic!("write {path}: {error:?}"));
}

fn assert_same_resolve(mem: &dyn Env, local: &dyn Env, path: &str, access: Access) {
    match (mem.resolve(path, access), local.resolve(path, access)) {
        (Ok(mem_path), Ok(local_path)) => {
            let mem_rest = mem_path.strip_prefix(mem.root()).unwrap_or_else(|_| {
                panic!("mem resolve({path:?}, {access:?}) is outside its root: {mem_path:?}")
            });
            let local_rest = local_path.strip_prefix(local.root()).unwrap_or_else(|_| {
                panic!("local resolve({path:?}, {access:?}) is outside its root: {local_path:?}")
            });
            assert_eq!(
                mem_rest, local_rest,
                "resolve({path:?}, {access:?}) differs between MemEnv and LocalEnv"
            );
        }
        (Err(mem_error), Err(local_error)) => assert_eq!(
            std::mem::discriminant(&mem_error),
            std::mem::discriminant(&local_error),
            "resolve({path:?}, {access:?}) error kind differs: mem={mem_error:?} local={local_error:?}"
        ),
        (mem_result, local_result) => panic!(
            "resolve({path:?}, {access:?}) differs: mem={mem_result:?} local={local_result:?}"
        ),
    }
}

#[tokio::test]
async fn resolve_relative_path_agrees() {
    let pair = Pair::new("resolve-relative");
    for env in pair.each() {
        write_file(env, "src/a.txt", b"a").await;
    }
    for access in [Access::Read, Access::Write] {
        assert_same_resolve(&pair.mem, &pair.local, "src/a.txt", access);
    }
    assert_same_resolve(&pair.mem, &pair.local, "src/new/b.txt", Access::Write);
}

#[tokio::test]
async fn resolve_parent_escape_is_outside_root() {
    let pair = Pair::new("resolve-parent");
    for env in pair.each() {
        write_file(env, "src/a.txt", b"a").await;
    }
    let inputs = ["..", "../outside.txt", "src/../../outside.txt"];
    for path in inputs {
        for access in [Access::Read, Access::Write] {
            let mem_error = pair
                .mem
                .resolve(path, access)
                .expect_err("escaping path must be rejected");
            let local_error = pair
                .local
                .resolve(path, access)
                .expect_err("escaping path must be rejected");
            assert!(
                matches!(mem_error, EnvError::OutsideRoot { .. }),
                "MemEnv resolve({path:?}, {access:?}): {mem_error:?}"
            );
            assert!(
                matches!(local_error, EnvError::OutsideRoot { .. }),
                "LocalEnv resolve({path:?}, {access:?}): {local_error:?}"
            );
            assert_eq!(
                std::mem::discriminant(&mem_error),
                std::mem::discriminant(&local_error),
                "resolve({path:?}, {access:?}) error kind differs"
            );
        }
    }
}

#[tokio::test]
async fn resolve_absolute_path_agrees() {
    let pair = Pair::new("resolve-absolute");
    for env in pair.each() {
        write_file(env, "src/a.txt", b"a").await;
        let input = env
            .root()
            .join("src")
            .join("a.txt")
            .to_string_lossy()
            .into_owned();
        for access in [Access::Read, Access::Write] {
            let resolved = env
                .resolve(&input, access)
                .unwrap_or_else(|error| panic!("resolve {input}: {error:?}"));
            assert_eq!(
                resolved,
                env.root().join("src").join("a.txt"),
                "resolve({input:?}, {access:?})"
            );
        }
    }
}

#[tokio::test]
async fn write_then_read_roundtrip() {
    let pair = Pair::new("write-read");
    for env in pair.each() {
        write_file(env, "docs/a.txt", b"hello").await;
        let path = env
            .resolve("docs/a.txt", Access::Read)
            .expect("resolve docs/a.txt");
        assert_eq!(
            env.read(&path, None).await.expect("read docs/a.txt"),
            b"hello"
        );

        write_file(env, "docs/a.txt", b"second").await;
        assert_eq!(
            env.read(&path, None)
                .await
                .expect("read overwritten docs/a.txt"),
            b"second"
        );

        write_file(env, "deep/dir/b.txt", b"nested").await;
        let nested = env
            .resolve("deep/dir/b.txt", Access::Read)
            .expect("resolve deep/dir/b.txt");
        assert_eq!(
            env.read(&nested, None).await.expect("read deep/dir/b.txt"),
            b"nested"
        );
    }
}

#[tokio::test]
async fn read_range_reads_slice() {
    let pair = Pair::new("read-range");
    for env in pair.each() {
        write_file(env, "data.bin", b"0123456789").await;
        let path = env
            .resolve("data.bin", Access::Read)
            .expect("resolve data.bin");
        assert_eq!(
            env.read(&path, Some(2..5)).await.expect("read 2..5"),
            b"234"
        );
        assert_eq!(env.read(&path, Some(0..0)).await.expect("read 0..0"), b"");
        assert_eq!(
            env.read(&path, Some(8..100)).await.expect("read 8..100"),
            b"89"
        );
        assert_eq!(
            env.read(&path, Some(50..60)).await.expect("read 50..60"),
            b""
        );
    }
}

#[tokio::test]
async fn read_missing_file_same_error() {
    let pair = Pair::new("read-missing");
    let mem_path = pair
        .mem
        .resolve("missing.txt", Access::Read)
        .expect("resolve missing.txt");
    let local_path = pair
        .local
        .resolve("missing.txt", Access::Read)
        .expect("resolve missing.txt");
    let mem_error = pair
        .mem
        .read(&mem_path, None)
        .await
        .expect_err("reading a missing file must fail");
    let local_error = pair
        .local
        .read(&local_path, None)
        .await
        .expect_err("reading a missing file must fail");
    assert!(
        matches!(mem_error, EnvError::NotFound { .. }),
        "MemEnv read missing: {mem_error:?}"
    );
    assert!(
        matches!(local_error, EnvError::NotFound { .. }),
        "LocalEnv read missing: {local_error:?}"
    );
    assert_eq!(
        std::mem::discriminant(&mem_error),
        std::mem::discriminant(&local_error),
        "missing-file error kind differs"
    );
}

#[tokio::test]
async fn metadata_file_dir_and_missing() {
    let pair = Pair::new("metadata");
    for env in pair.each() {
        write_file(env, "dir/file.txt", b"12345").await;

        let file = env
            .resolve("dir/file.txt", Access::Read)
            .expect("resolve dir/file.txt");
        let meta = env.metadata(&file).await.expect("metadata of a file");
        assert_eq!(meta.kind, FileKind::File, "file kind");
        assert_eq!(meta.len, 5, "file len");

        let dir = env.resolve("dir", Access::Read).expect("resolve dir");
        let meta = env.metadata(&dir).await.expect("metadata of a directory");
        assert_eq!(meta.kind, FileKind::Dir, "directory kind");

        let missing = env
            .resolve("nope", Access::Read)
            .expect("resolve missing path");
        let error = env
            .metadata(&missing)
            .await
            .expect_err("metadata of a missing path must fail");
        assert!(
            matches!(error, EnvError::NotFound { .. }),
            "metadata of a missing path: {error:?}"
        );
    }
}

#[tokio::test]
async fn read_dir_lists_entries_and_kinds() {
    let pair = Pair::new("read-dir");
    let want = vec![
        ("a.txt".to_string(), FileKind::File),
        ("sub".to_string(), FileKind::Dir),
        ("z.txt".to_string(), FileKind::File),
    ];
    for env in pair.each() {
        write_file(env, "dir/a.txt", b"a").await;
        write_file(env, "dir/sub/b.txt", b"b").await;
        write_file(env, "dir/z.txt", b"z").await;
        let dir = env.resolve("dir", Access::Read).expect("resolve dir");
        let entries = env.read_dir(&dir).await.expect("read dir");
        let got: Vec<(String, FileKind)> = entries
            .into_iter()
            .map(|DirEntry { name, kind }| (name, kind))
            .collect();
        assert_eq!(got, want, "read_dir entries");
    }
}


#[test]
fn gate_fail_assertion() {
    assert_eq!(1, 2);
}
