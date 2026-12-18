//! 本地 Env 的路径解析里只在 Unix 或 Windows 上成立的行（`08-std-store-env.md#env-path-table` 第 17–33 行）。

use std::fs;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::{Access, Env, EnvError};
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
            "os-env-local-path-{label}-{}-{count}-{nanos}",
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
    r: PathBuf,
}

impl Layout {
    fn new(label: &str) -> Layout {
        let temp = TempDir::new(label);
        let t = os::real_path(&temp.path).expect("resolve the temporary directory");
        let r = t.join("root");
        fs::create_dir_all(r.join("src")).expect("create root/src");
        fs::write(r.join("src").join("a.rs"), b"fn main() {}\n").expect("write root/src/a.rs");
        fs::create_dir_all(t.join("root2")).expect("create root2");
        fs::write(t.join("root2").join("f.txt"), b"f").expect("write root2/f.txt");
        fs::create_dir_all(t.join("ro")).expect("create ro");
        fs::write(t.join("ro").join("doc.md"), b"doc").expect("write ro/doc.md");
        fs::write(t.join("outside.txt"), b"out").expect("write outside.txt");
        Layout { _temp: temp, t, r }
    }

    fn env(&self) -> LocalEnv {
        LocalEnv::new(
            self.r.clone(),
            vec![self.t.join("ro")],
            Vec::new(),
            None,
            1048576,
            1048576,
        )
        .expect("create the local env")
    }
}

#[cfg(unix)]
fn symlink(target: &std::path::Path, link: &std::path::Path) {
    std::os::unix::fs::symlink(target, link).expect("create the symlink");
}

#[cfg(unix)]
#[test]
fn os_unix_rows() {
    let layout = Layout::new("unix");
    symlink(&layout.t.join("outside.txt"), &layout.r.join("link_out"));
    symlink(&layout.r.join("src"), &layout.r.join("link_in"));
    symlink(&layout.t.join("nope"), &layout.r.join("dangling"));
    symlink(&layout.t.join("ro"), &layout.r.join("ro_link"));
    let env = layout.env();
    let a_rs = layout.r.join("src").join("a.rs");
    let doc = layout.t.join("ro").join("doc.md");

    assert_eq!(
        env.resolve("src/missing/../a.rs", Access::Read),
        Err(EnvError::Io {
            message:
                "src/missing/../a.rs: the path goes up with .. from a directory that does not exist"
                    .to_string(),
        }),
        "row 17"
    );
    assert_eq!(
        env.resolve("link_out", Access::Read),
        Err(EnvError::OutsideRoot {
            path: "link_out".to_string()
        }),
        "row 19"
    );
    assert_eq!(
        env.resolve("link_in/a.rs", Access::Write),
        Ok(a_rs),
        "row 20"
    );
    assert_eq!(
        env.resolve("dangling", Access::Write),
        Err(EnvError::NotFound {
            path: "dangling".to_string()
        }),
        "row 21"
    );
    assert_eq!(
        env.resolve("dangling/x.txt", Access::Write),
        Err(EnvError::NotFound {
            path: "dangling/x.txt".to_string()
        }),
        "row 22"
    );
    assert_eq!(
        env.resolve("ro_link/doc.md", Access::Read),
        Ok(doc.clone()),
        "row 23"
    );
    assert_eq!(
        env.resolve("ro_link/doc.md", Access::Write),
        Err(EnvError::ReadOnly {
            path: "ro_link/doc.md".to_string()
        }),
        "row 24"
    );
    assert_eq!(
        env.resolve("src/a.rs.", Access::Write),
        Ok(layout.r.join("src").join("a.rs.")),
        "row 25"
    );
}

#[cfg(windows)]
#[test]
fn os_windows_rows() {
    let layout = Layout::new("windows");
    let env = layout.env();
    let a_rs = layout.r.join("src").join("a.rs");

    assert_eq!(
        env.resolve("src/missing/../a.rs", Access::Read),
        Ok(a_rs.clone()),
        "row 18"
    );
    let io = |input: &str, problem: &str| {
        Err(EnvError::Io {
            message: format!("{input}: {problem}"),
        })
    };
    assert_eq!(
        env.resolve("src/a.rs.", Access::Write),
        io("src/a.rs.", os::NAME_TRAILING_DOT_OR_SPACE),
        "row 26"
    );
    assert_eq!(
        env.resolve("src/con.txt", Access::Write),
        io("src/con.txt", os::NAME_DEVICE),
        "row 27"
    );
    assert_eq!(
        env.resolve("src/a:b", Access::Write),
        io("src/a:b", os::NAME_FORBIDDEN_CHAR),
        "row 28"
    );
    assert_eq!(
        env.resolve("C:foo", Access::Read),
        io("C:foo", os::PATH_DRIVE_RELATIVE),
        "row 29"
    );
    assert_eq!(
        env.resolve("//server/share/x", Access::Read),
        io("//server/share/x", os::PATH_DOUBLE_SEPARATOR),
        "row 30"
    );
    assert_eq!(
        env.resolve("/tmp/x", Access::Read),
        io("/tmp/x", os::PATH_ROOT_RELATIVE),
        "row 31"
    );

    let root_text = layout.r.to_string_lossy();
    let drive = root_text
        .chars()
        .next()
        .expect("the root starts with a drive letter");
    let rest = root_text
        .get(1..)
        .and_then(|tail| tail.strip_prefix(':'))
        .unwrap_or_default();
    let git_bash = format!(
        "/{}{}/src/a.rs",
        drive.to_ascii_lowercase(),
        rest.replace('\\', "/")
    );
    assert_eq!(
        env.resolve(&git_bash, Access::Read),
        Ok(a_rs.clone()),
        "row 32"
    );
    assert_eq!(env.resolve("SRC/A.RS", Access::Read), Ok(a_rs), "row 33");
}
