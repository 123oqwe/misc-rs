//! 本地 Env 的四个文件方法（4.1、D12、STD2、G14）：读、写（原子写）、取元数据、列目录
//! （`08-std-store-env.md#env-files`）。

use std::fs;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::{DirEntry, Env, EnvError, FileKind, FileMeta};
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
            "env-local-files-{label}-{}-{count}-{nanos}",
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

struct Layout {
    _temp: TempDir,
    t: PathBuf,
}

impl Layout {
    fn new(label: &str) -> Layout {
        let temp = TempDir::new(label);
        let t = os::real_path(&temp.path).expect("resolve the temporary directory");
        Layout { _temp: temp, t }
    }

    fn env(&self) -> LocalEnv {
        LocalEnv::new(
            self.t.clone(),
            Vec::new(),
            Vec::new(),
            None,
            1048576,
            1048576,
        )
        .expect("create the local env")
    }
}

#[tokio::test]
async fn write_creates_parents() {
    let layout = Layout::new("write-creates-parents");
    let env = layout.env();
    let p = env
        .resolve("a/b/c.txt", agent_runtime::Access::Write)
        .expect("resolve the path");
    assert_eq!(env.write(&p, b"x").await, Ok(()));
    assert!(layout.t.join("a").join("b").is_dir());
    assert_eq!(
        fs::read(layout.t.join("a").join("b").join("c.txt")).expect("read the written file"),
        b"x"
    );
}

#[tokio::test]
async fn write_overwrites_no_temp_left() {
    let layout = Layout::new("write-overwrites");
    let env = layout.env();
    let p = env
        .resolve("a/b/c.txt", agent_runtime::Access::Write)
        .expect("resolve the path");
    assert_eq!(env.write(&p, b"x").await, Ok(()));
    assert_eq!(env.write(&p, b"second").await, Ok(()));
    assert_eq!(
        fs::read(layout.t.join("a").join("b").join("c.txt")).expect("read the written file"),
        b"second"
    );
    let names: Vec<String> = fs::read_dir(layout.t.join("a").join("b"))
        .expect("list the parent directory")
        .map(|entry| {
            entry
                .expect("read the directory entry")
                .file_name()
                .to_string_lossy()
                .into_owned()
        })
        .collect();
    assert_eq!(names, vec!["c.txt".to_string()]);
}

#[tokio::test]
async fn write_rename_failure_cleans_temp() {
    let layout = Layout::new("write-rename-failure");
    let env = layout.env();
    let d = layout.t.join("d");
    fs::create_dir_all(d.join("keep")).expect("create d/keep");
    fs::write(d.join("keep").join("f.txt"), b"keep").expect("write d/keep/f.txt");
    let result = env.write(&d, b"new").await;
    assert!(
        matches!(result, Err(EnvError::Io { .. })),
        "writing over a non-empty directory must fail, got {result:?}"
    );
    assert_eq!(
        fs::read(d.join("keep").join("f.txt")).expect("read d/keep/f.txt"),
        b"keep"
    );
    let names: Vec<String> = fs::read_dir(&layout.t)
        .expect("list the temporary directory")
        .map(|entry| {
            entry
                .expect("read the directory entry")
                .file_name()
                .to_string_lossy()
                .into_owned()
        })
        .collect();
    assert!(
        names
            .iter()
            .all(|name| !name.starts_with(".d.openagent-tmp-")),
        "temp file left behind: {names:?}"
    );
}

#[tokio::test]
async fn write_parent_is_file() {
    let layout = Layout::new("write-parent-is-file");
    let env = layout.env();
    let f = layout.t.join("f");
    fs::write(&f, b"keep").expect("write the parent file");
    let target = f.join("x.txt");
    let result = env.write(&target, b"y").await;
    assert!(
        matches!(result, Err(EnvError::Io { .. })),
        "expected an Io error, got {result:?}"
    );
    assert_eq!(fs::read(&f).expect("read the parent file"), b"keep");
}

#[tokio::test]
async fn read_whole_and_range() {
    let layout = Layout::new("read-whole-and-range");
    let env = layout.env();
    let f = layout.t.join("f.txt");
    fs::write(&f, b"hello world").expect("write f.txt");
    assert_eq!(env.read(&f, None).await, Ok(b"hello world".to_vec()));
    assert_eq!(env.read(&f, Some(0..5)).await, Ok(b"hello".to_vec()));
    assert_eq!(env.read(&f, Some(6..100)).await, Ok(b"world".to_vec()));
    assert_eq!(env.read(&f, Some(5..5)).await, Ok(Vec::new()));
    assert_eq!(env.read(&f, Some(11..12)).await, Ok(Vec::new()));
}

#[tokio::test]
async fn read_not_file() {
    let layout = Layout::new("read-not-file");
    let env = layout.env();
    let d = layout.t.join("d");
    fs::create_dir(&d).expect("create the directory d");
    assert_eq!(
        env.read(&d, None).await,
        Err(EnvError::Io {
            message: format!("not a regular file: {}", d.to_string_lossy()),
        })
    );
}

#[tokio::test]
async fn read_missing() {
    let layout = Layout::new("read-missing");
    let env = layout.env();
    let nope = layout.t.join("nope.txt");
    let path = nope.to_string_lossy().into_owned();
    assert_eq!(
        env.read(&nope, None).await,
        Err(EnvError::NotFound { path: path.clone() })
    );
    assert_eq!(
        env.metadata(&nope).await,
        Err(EnvError::NotFound { path: path.clone() })
    );
    assert_eq!(env.read_dir(&nope).await, Err(EnvError::NotFound { path }));
}

#[tokio::test]
async fn metadata_kinds() {
    let layout = Layout::new("metadata-kinds");
    let env = layout.env();
    let f = layout.t.join("f.txt");
    fs::write(&f, b"abc").expect("write f.txt");
    let d = layout.t.join("d");
    fs::create_dir(&d).expect("create the directory d");
    assert_eq!(
        env.metadata(&f).await,
        Ok(FileMeta {
            kind: FileKind::File,
            len: 3,
        })
    );
    assert_eq!(
        env.metadata(&d)
            .await
            .expect("metadata of the directory")
            .kind,
        FileKind::Dir
    );
}

#[tokio::test]
async fn read_dir_sorted() {
    let layout = Layout::new("read-dir-sorted");
    let env = layout.env();
    let list = layout.t.join("list");
    fs::create_dir_all(list.join("C")).expect("create list/C");
    fs::write(list.join("b"), b"b").expect("write list/b");
    fs::write(list.join("a"), b"a").expect("write list/a");
    assert_eq!(
        env.read_dir(&list).await,
        Ok(vec![
            DirEntry {
                name: "C".to_string(),
                kind: FileKind::Dir,
            },
            DirEntry {
                name: "a".to_string(),
                kind: FileKind::File,
            },
            DirEntry {
                name: "b".to_string(),
                kind: FileKind::File,
            },
        ])
    );
}

#[tokio::test]
async fn write_overwrites_readonly_preserving_mode() {
    let layout = Layout::new("write-readonly");
    let env = layout.env();
    let p = env
        .resolve("ro.txt", agent_runtime::Access::Write)
        .expect("resolve the path");
    assert_eq!(env.write(&p, b"first").await, Ok(()));
    let original = fs::metadata(&p).expect("metadata").permissions();
    let mut readonly = original.clone();
    readonly.set_readonly(true);
    fs::set_permissions(&p, readonly).expect("mark read-only");
    assert_eq!(env.write(&p, b"second").await, Ok(()));
    assert_eq!(fs::read(&p).expect("read the written file"), b"second");
    assert!(fs::metadata(&p).expect("metadata").permissions().readonly());
    fs::set_permissions(&p, original).expect("restore permissions for cleanup");
}
