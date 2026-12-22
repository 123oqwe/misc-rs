//! Windows 根目录里的长路径：`resolve`、只读根、权限规则和记住的当前目录（`08-std-store-env.md#env-resolve`、`#env-exec`）。

use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU32, Ordering};
use std::sync::Arc;
use std::time::{SystemTime, UNIX_EPOCH};

use serde_json::json;

use agent_runtime::os;
use agent_runtime::testkit::hook_ctx;
use agent_runtime::{
    Access, CallId, CallInfo, CallView, CancelSource, Concurrency, EffectClass, Env, EnvError,
    ExecCommand, ExecSpec, ExecStatus, Extension, OutputSink, PathAccess, Source, State, Table,
    Verdict,
};
use agent_std::config::profiles;
use agent_std::env::local::LocalEnv;
use agent_std::ext::permissions::Permissions;

static TEMP_COUNT: AtomicU32 = AtomicU32::new(0);

const PADDING: &str = "padding-directory-name";
const PADDING_DEPTH: usize = 12;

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
            "os-long-paths-{label}-{}-{count}-{nanos}",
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

    fn root(&self, name: &str) -> PathBuf {
        let root = self.t.join(name);
        fs::create_dir(&root).expect("create the root directory");
        os::real_path(&root).expect("resolve the root directory")
    }

    fn env(&self, root: &Path, ro_roots: Vec<PathBuf>) -> LocalEnv {
        LocalEnv::new(
            root.to_path_buf(),
            ro_roots,
            Vec::new(),
            None,
            1048576,
            1048576,
        )
        .expect("create the local env")
    }
}

fn padded_path(head: &str, name: &str) -> String {
    let mut parts: Vec<&str> = Vec::new();
    if !head.is_empty() {
        parts.push(head);
    }
    for _ in 0..PADDING_DEPTH {
        parts.push(PADDING);
    }
    parts.push(name);
    parts.join("/")
}

fn create_file(root: &Path, rel: &str, content: &[u8]) -> PathBuf {
    let full = root.join(rel);
    let shown = full.to_string_lossy();
    assert!(
        shown.chars().count() > 260,
        "the path must be longer than 260 characters: {shown}"
    );
    fs::create_dir_all(full.parent().expect("the file has a parent"))
        .expect("create the long parent directories");
    fs::write(&full, content).expect("write the long file");
    full
}

fn shell_spec(command: &str) -> ExecSpec {
    ExecSpec {
        command: ExecCommand::Shell {
            command: command.to_string(),
        },
        cwd: None,
        pass_env: Vec::new(),
        timeout_ms: None,
        stdin: None,
    }
}

async fn run(env: &LocalEnv, spec: ExecSpec) -> Result<ExecStatus, EnvError> {
    let (sink, mut rx) = OutputSink::channel(64);
    let source = CancelSource::new();
    let drain = tokio::spawn(async move { while rx.recv().await.is_some() {} });
    let result = env.exec(spec, sink, source.token()).await;
    drain.await.expect("drain the output");
    result
}

#[tokio::test]
async fn long_path_inside_root_reads_and_writes() {
    let layout = Layout::new("inside");
    let root = layout.root("root");
    let rel = padded_path("", "note.txt");
    let full = create_file(&root, &rel, b"old");
    let env = layout.env(&root, Vec::new());

    let resolved = env
        .resolve(&rel, Access::Write)
        .expect("resolve the long path inside the root");
    assert_eq!(
        env.read(&resolved, None).await.expect("read the long file"),
        b"old"
    );
    env.write(&resolved, b"new")
        .await
        .expect("write the long file");
    assert_eq!(
        env.read(&resolved, None)
            .await
            .expect("read the written long file"),
        b"new"
    );
    assert_eq!(fs::read(&full).expect("read the file on disk"), b"new");
}

#[tokio::test]
async fn long_path_in_ro_root_is_read_only() {
    let layout = Layout::new("ro");
    let root = layout.root("root");
    let ro = root.join("ro");
    fs::create_dir(&ro).expect("create the read-only root");
    let rel = padded_path("ro", "doc.md");
    let _full = create_file(&root, &rel, b"doc");
    let env = layout.env(&root, vec![ro]);

    let resolved = env
        .resolve(&rel, Access::Read)
        .expect("resolve the long path in the read-only root");
    assert_eq!(
        env.read(&resolved, None).await.expect("read the long file"),
        b"doc"
    );
    assert_eq!(
        env.resolve(&rel, Access::Write),
        Err(EnvError::ReadOnly { path: rel.clone() })
    );
}

#[tokio::test]
async fn long_path_outside_root_is_refused() {
    let layout = Layout::new("outside");
    let root = layout.root("work");
    let sibling = layout.root("work2");
    let rel = padded_path("", "note.txt");
    let full = create_file(&sibling, &rel, b"outside");
    let env = layout.env(&root, Vec::new());
    let input = full.to_string_lossy().into_owned();

    assert_eq!(
        env.resolve(&input, Access::Read),
        Err(EnvError::OutsideRoot {
            path: input.clone()
        })
    );
}

#[tokio::test]
async fn deny_rule_matches_long_path() {
    let layout = Layout::new("deny");
    let root = layout.root("root");
    let rel = padded_path("secrets", "note.txt");
    let _full = create_file(&root, &rel, b"secret");
    let env = layout.env(&root, Vec::new());
    let resolved = env
        .resolve(&rel, Access::Read)
        .expect("resolve the long path under secrets");

    let profile = profiles::parse(
        "default = \"allow\"\n\n[[rule]]\ntools = [\"*\"]\npaths = [\"secrets/**\"]\nverdict = \"deny\"\n",
    )
    .expect("parse the permission profile");
    let mut table = Table::new();
    table
        .add(
            "long",
            profile,
            Source::Code {
                package: "test".to_string(),
            },
        )
        .expect("add the permission profile");
    let perms = Permissions::new(table);
    let mut state = State::new();
    state.names.profile = "long".to_string();
    let env: Arc<dyn Env> = Arc::new(env);
    let ctx = hook_ctx(state, env);
    let view = CallView {
        call: CallId("c1".to_string()),
        name: "read".to_string(),
        args: json!({}),
        info: CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: vec![PathAccess {
                path: resolved.to_string_lossy().into_owned(),
                access: Access::Read,
            }],
            summary: String::new(),
        },
    };

    assert_eq!(
        perms.before_tool(&ctx, &view).await.expect("the hook runs"),
        Verdict::Deny {
            reason: format!("profile rule 1 denies this call (path {rel})")
        }
    );
}

#[tokio::test]
async fn long_cwd_falls_back_to_root() {
    let layout = Layout::new("cwd");
    let root = layout.root("root");
    let rel = padded_path("", "leaf-directory");
    let long_dir = root.join(&rel);
    let shown = long_dir.to_string_lossy();
    assert!(
        shown.chars().count() > 260,
        "the directory path must be longer than 260 characters: {shown}"
    );
    fs::create_dir_all(&long_dir).expect("create the long directory");
    let env = layout.env(&root, Vec::new());

    let first = run(
        &env,
        shell_spec(&format!("cd '{}'", os::display_path(&long_dir))),
    )
    .await
    .expect("the first command runs");
    assert!(
        !first.timed_out && !first.cancelled,
        "the first command finishes"
    );
    if !cfg!(windows) {
        assert_eq!(
            first.code,
            Some(0),
            "cd into the long directory succeeds on Unix"
        );
    }

    let second = run(&env, shell_spec("pwd"))
        .await
        .expect("the second command runs");
    assert_eq!(second.code, Some(0), "pwd exits normally");
    let printed = String::from_utf8_lossy(&second.output.head)
        .trim()
        .to_string();
    let actual = os::real_path(&os::user_path(&printed)).expect("the printed cwd exists");
    let expected = if cfg!(windows) {
        root.clone()
    } else {
        long_dir.clone()
    };
    assert_eq!(actual, expected, "the remembered cwd after cd");
}
