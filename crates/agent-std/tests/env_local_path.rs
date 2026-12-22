//! 本地 Env 的建立和路径解析（STD2、R14、G5、G7）：例子表里三个系统都成立的行（`08-std-store-env.md#env-path-table`
//! 第 1–16 行），以及 `new` 和 `root` 的用例。

use std::fs;
use std::path::{Path, PathBuf};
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
            "env-local-path-{label}-{}-{count}-{nanos}",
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

    fn absolute(&self, path: &Path) -> String {
        path.to_string_lossy().into_owned()
    }
}

#[test]
fn table_ok_rows() {
    let layout = Layout::new("ok");
    let env = layout.env();
    let a_rs = layout.r.join("src").join("a.rs");
    let new_b = layout.r.join("src").join("new").join("b.rs");
    let absolute = layout.absolute(&a_rs);
    let cases = [
        ("src/a.rs", Access::Read, a_rs.clone()),
        ("src/a.rs", Access::Write, a_rs.clone()),
        ("./src/../src/a.rs", Access::Read, a_rs.clone()),
        ("src/new/b.rs", Access::Write, new_b),
        ("", Access::Read, layout.r.clone()),
        (".", Access::Read, layout.r.clone()),
        (absolute.as_str(), Access::Read, a_rs),
    ];
    for (index, (input, access, expected)) in cases.iter().enumerate() {
        assert_eq!(
            env.resolve(input, *access),
            Ok(expected.clone()),
            "row {}",
            index + 1
        );
    }
}

#[test]
fn table_outside_rows() {
    let layout = Layout::new("outside");
    let env = layout.env();
    let outside = layout.absolute(&layout.t.join("outside.txt"));
    let sibling = layout.absolute(&layout.t.join("root2").join("f.txt"));
    let cases = [
        ("..", Access::Read),
        ("../outside.txt", Access::Read),
        ("src/../../outside.txt", Access::Read),
        (outside.as_str(), Access::Read),
        (sibling.as_str(), Access::Read),
    ];
    for (index, (input, access)) in cases.iter().enumerate() {
        assert_eq!(
            env.resolve(input, *access),
            Err(EnvError::OutsideRoot {
                path: (*input).to_string()
            }),
            "row {}",
            index + 8
        );
    }
}

#[test]
fn home_path_is_outside_root() {
    let layout = Layout::new("home");
    let env = layout.env();
    assert_eq!(
        env.resolve("~/openagent-no-such-file.txt", Access::Write),
        Err(EnvError::OutsideRoot {
            path: "~/openagent-no-such-file.txt".to_string()
        })
    );
    assert!(!layout.r.join("~").exists());
}

#[test]
fn table_ro_rows() {
    let layout = Layout::new("ro");
    let env = layout.env();
    let doc = layout.t.join("ro").join("doc.md");
    let doc_text = layout.absolute(&doc);
    let new_text = layout.absolute(&layout.t.join("ro").join("new.md"));
    assert_eq!(
        env.resolve(&doc_text, Access::Read),
        Ok(doc.clone()),
        "row 13"
    );
    assert_eq!(
        env.resolve(&doc_text, Access::Write),
        Err(EnvError::ReadOnly {
            path: doc_text.clone()
        }),
        "row 14"
    );
    assert_eq!(
        env.resolve(&new_text, Access::Write),
        Err(EnvError::ReadOnly {
            path: new_text.clone()
        }),
        "row 15"
    );
    assert_eq!(env.resolve("../ro/doc.md", Access::Read), Ok(doc), "row 16");
}

#[test]
fn ro_root_inside_root() {
    let layout = Layout::new("ro-inside");
    let env = LocalEnv::new(
        layout.r.clone(),
        vec![layout.r.join("src")],
        Vec::new(),
        None,
        1048576,
        1048576,
    )
    .expect("create the local env");
    assert_eq!(
        env.resolve("src/a.rs", Access::Write),
        Err(EnvError::ReadOnly {
            path: "src/a.rs".to_string()
        })
    );
    assert_eq!(
        env.resolve("src/a.rs", Access::Read),
        Ok(layout.r.join("src").join("a.rs"))
    );
}

#[test]
fn root_is_real_path() {
    let layout = Layout::new("real-root");
    let env = LocalEnv::new(
        layout.r.join("..").join("root"),
        Vec::new(),
        Vec::new(),
        None,
        1048576,
        1048576,
    )
    .expect("create the local env");
    let expected = os::real_path(&layout.r).expect("resolve the root");
    assert_eq!(env.root(), expected.as_path());
}

#[test]
fn new_missing_root() {
    let layout = Layout::new("missing-root");
    let missing = layout.t.join("nope");
    let err = match LocalEnv::new(
        missing.clone(),
        Vec::new(),
        Vec::new(),
        None,
        1048576,
        1048576,
    ) {
        Ok(_) => panic!("expected an error"),
        Err(err) => err,
    };
    match err {
        EnvError::Unavailable { message } => {
            let prefix = format!(
                "cannot use the session root {}: ",
                os::display_path(&missing)
            );
            assert!(message.starts_with(&prefix), "{message}");
        }
        other => panic!("unexpected error: {other:?}"),
    }
}

#[test]
fn new_root_is_file() {
    let layout = Layout::new("root-file");
    let file = layout.t.join("outside.txt");
    let err = match LocalEnv::new(file.clone(), Vec::new(), Vec::new(), None, 1048576, 1048576) {
        Ok(_) => panic!("expected an error"),
        Err(err) => err,
    };
    assert_eq!(
        err,
        EnvError::Unavailable {
            message: format!(
                "the session root is not a directory: {}",
                os::display_path(&file)
            ),
        }
    );
}

#[test]
fn missing_ro_root_refuses_write() {
    let layout = Layout::new("missing-ro");
    let missing = layout.t.join("missing");
    let env = LocalEnv::new(
        layout.r.clone(),
        vec![missing.clone()],
        Vec::new(),
        None,
        1048576,
        1048576,
    )
    .expect("create the local env");
    let target = layout.absolute(&missing.join("f.txt"));
    assert_eq!(
        env.resolve(&target, Access::Write),
        Err(EnvError::ReadOnly { path: target })
    );
}

#[test]
fn file_ro_root_refuses_write() {
    let layout = Layout::new("file-ro");
    let file = layout.t.join("outside.txt");
    let env = LocalEnv::new(
        layout.r.clone(),
        vec![file.clone()],
        Vec::new(),
        None,
        1048576,
        1048576,
    )
    .expect("create the local env");
    let target = layout.absolute(&file);
    assert_eq!(
        env.resolve(&target, Access::Write),
        Err(EnvError::ReadOnly {
            path: target.clone()
        })
    );
    assert_eq!(env.resolve(&target, Access::Read), Ok(file));
}

#[test]
fn ro_root_write_check_ignores_case() {
    let layout = Layout::new("ro-case-write");
    let env = LocalEnv::new(
        layout.r.clone(),
        vec![layout.r.join(".open-agent")],
        Vec::new(),
        None,
        1048576,
        1048576,
    )
    .expect("create the local env");
    assert_eq!(
        env.resolve(".Open-Agent/config.toml", Access::Write),
        Err(EnvError::ReadOnly {
            path: ".Open-Agent/config.toml".to_string()
        })
    );
    assert_eq!(
        env.resolve(".open-agent2/x", Access::Write),
        Ok(layout.r.join(".open-agent2").join("x"))
    );
    assert_eq!(
        env.resolve(".gitignore", Access::Write),
        Ok(layout.r.join(".gitignore"))
    );
}

#[test]
fn ro_root_read_check_keeps_case() {
    let layout = Layout::new("ro-case-read");
    let ro = layout.t.join("ro");
    fs::remove_dir_all(&ro).expect("remove the ro directory");
    let env = LocalEnv::new(
        layout.r.clone(),
        vec![ro],
        Vec::new(),
        None,
        1048576,
        1048576,
    )
    .expect("create the local env");
    let target = layout.absolute(&layout.t.join("RO").join("f"));
    assert_eq!(
        env.resolve(&target, Access::Read),
        Err(EnvError::OutsideRoot { path: target })
    );
}

#[test]
fn new_configured_shell_missing() {
    let layout = Layout::new("shell-missing");
    let err = match LocalEnv::new(
        layout.r.clone(),
        Vec::new(),
        Vec::new(),
        Some("openagent-no-such-shell".to_string()),
        1048576,
        1048576,
    ) {
        Ok(_) => panic!("expected an error"),
        Err(err) => err,
    };
    assert_eq!(
        err,
        EnvError::Unavailable {
            message: os::CONFIGURED_SHELL_NOT_FOUND.to_string(),
        }
    );
}
