//! 本地 Env 的四个文件方法里只在 Unix 上成立的用例（`08-std-store-env.md#env-files`）。

use std::fs;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::{Env, FileKind};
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
            "os-env-local-files-{label}-{}-{count}-{nanos}",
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

#[cfg(unix)]
#[tokio::test]
async fn os_unix_mode_kept() {
    use std::os::unix::fs::PermissionsExt;

    let layout = Layout::new("unix-mode-kept");
    let env = layout.env();
    let s = layout.t.join("s.sh");
    fs::write(&s, b"old").expect("write s.sh");
    fs::set_permissions(&s, fs::Permissions::from_mode(0o755)).expect("chmod s.sh");
    assert_eq!(env.write(&s, b"echo").await, Ok(()));
    assert_eq!(fs::read(&s).expect("read s.sh"), b"echo");
    let mode = fs::metadata(&s)
        .expect("metadata of s.sh")
        .permissions()
        .mode();
    assert_eq!(mode & 0o777, 0o755);
}

#[cfg(unix)]
#[tokio::test]
async fn os_write_unwritable_parent_keeps_original() {
    use std::os::unix::fs::PermissionsExt;

    let layout = Layout::new("unwritable-parent");
    let env = layout.env();
    let a = layout.t.join("a");
    fs::create_dir(&a).expect("create a");
    let f = a.join("f.txt");
    fs::write(&f, b"old").expect("write f.txt");
    fs::set_permissions(&a, fs::Permissions::from_mode(0o555)).expect("chmod a");
    let probe = a.join("probe");
    if fs::write(&probe, b"").is_ok() {
        let _ = fs::remove_file(&probe);
        fs::set_permissions(&a, fs::Permissions::from_mode(0o755)).expect("restore a");
        return;
    }
    let result = env.write(&f, b"new").await;
    fs::set_permissions(&a, fs::Permissions::from_mode(0o755)).expect("restore a");
    assert!(
        matches!(result, Err(agent_runtime::EnvError::Io { .. })),
        "write into a read-only directory must fail, got {result:?}"
    );
    assert_eq!(fs::read(&f).expect("read f.txt"), b"old");
    let names: Vec<String> = fs::read_dir(&a)
        .expect("list a")
        .map(|entry| {
            entry
                .expect("read the directory entry")
                .file_name()
                .to_string_lossy()
                .into_owned()
        })
        .collect();
    assert!(
        names.iter().all(|name| !name.contains("openagent-tmp")),
        "temp file left behind: {names:?}"
    );
}

#[cfg(unix)]
#[tokio::test]
async fn os_symlink_kinds() {
    let layout = Layout::new("unix-symlink-kinds");
    let env = layout.env();
    let t = layout.t.join("t.txt");
    fs::write(&t, b"hi").expect("write t.txt");
    let l = layout.t.join("l");
    std::os::unix::fs::symlink(&t, &l).expect("create the symlink");
    assert_eq!(
        env.metadata(&l)
            .await
            .expect("metadata of the symlink")
            .kind,
        FileKind::Symlink
    );
    assert_eq!(env.read(&l, None).await, Ok(b"hi".to_vec()));
    let entries = env.read_dir(&layout.t).await.expect("read the root");
    let kind_of = |name: &str| {
        entries
            .iter()
            .find(|entry| entry.name == name)
            .unwrap_or_else(|| panic!("missing entry {name}"))
            .kind
    };
    assert_eq!(kind_of("l"), FileKind::Symlink);
    assert_eq!(kind_of("t.txt"), FileKind::File);
}

#[tokio::test]
async fn overwrite_keeps_hard_link_readonly() {
    let layout = Layout::new("hard-link-readonly");
    let env = layout.env();
    let a = layout.t.join("a.txt");
    let b = layout.t.join("b.txt");
    fs::write(&a, b"old").expect("write a.txt");
    fs::hard_link(&a, &b).expect("hard link b.txt to a.txt");
    let original = fs::metadata(&a).expect("metadata").permissions();
    let mut readonly = original.clone();
    readonly.set_readonly(true);
    fs::set_permissions(&a, readonly).expect("mark a.txt read-only");

    let p = env
        .resolve("a.txt", agent_runtime::Access::Write)
        .expect("resolve a.txt");
    assert_eq!(env.write(&p, b"new").await, Ok(()));
    assert_eq!(fs::read(&a).expect("read a.txt"), b"new");
    assert!(
        fs::metadata(&a)
            .expect("metadata a.txt")
            .permissions()
            .readonly(),
        "a.txt keeps its read-only mode"
    );
    assert!(
        fs::metadata(&b)
            .expect("metadata b.txt")
            .permissions()
            .readonly(),
        "b.txt is still read-only after overwriting a.txt"
    );
    assert_eq!(
        fs::read(&b).expect("read b.txt"),
        b"old",
        "b.txt keeps the old content"
    );
    fs::set_permissions(&a, original.clone()).expect("restore a.txt");
    fs::set_permissions(&b, original).expect("restore b.txt");
}
