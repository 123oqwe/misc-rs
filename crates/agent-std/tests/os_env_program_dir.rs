//! 本地 Env 的 `program_dir`：不经 shell 起的程序从哪启动、相对路径从哪找（`08-std-store-env.md#env-exec`）。

use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::{CancelSource, Env, EnvError, ExecCommand, ExecSpec, ExecStatus, OutputSink};
use agent_std::env::local::LocalEnv;

/// 本进程里已经建过几个临时目录（拼进名字，免得重名）。
static TEMP_COUNT: AtomicU32 = AtomicU32::new(0);

/// 测试用的临时目录，丢掉时连里面的东西一起删。
struct TempDir {
    path: PathBuf,
}

impl TempDir {
    /// 在 `std::env::temp_dir()` 下新建一个名字不重的空目录。
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_or(0, |since| since.subsec_nanos());
        let count = TEMP_COUNT.fetch_add(1, Ordering::Relaxed);
        let name = format!(
            "os-env-program-dir-{label}-{}-{count}-{nanos}",
            std::process::id()
        );
        let path = std::env::temp_dir().join(name);
        fs::create_dir(&path).expect("create the temporary directory");
        TempDir { path }
    }

    /// 目录的路径。
    fn path(&self) -> &Path {
        &self.path
    }
}

impl Drop for TempDir {
    /// 连里面的东西一起删；删不掉不管。
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.path);
    }
}

/// 会话根和全局目录两个平级目录。
struct Layout {
    _temp: TempDir,
    root: PathBuf,
    prog: PathBuf,
}

impl Layout {
    /// 建好 `root` 和 `prog` 并取真实路径。
    fn new(label: &str) -> Layout {
        let temp = TempDir::new(label);
        let root = temp.path().join("root");
        let prog = temp.path().join("prog");
        fs::create_dir_all(&root).expect("create root");
        fs::create_dir_all(&prog).expect("create program dir");
        Layout {
            root: os::real_path(&root).expect("real root"),
            prog: os::real_path(&prog).expect("real program dir"),
            _temp: temp,
        }
    }

    /// 以 `root` 为会话根建一个 LocalEnv。
    fn env(&self) -> LocalEnv {
        LocalEnv::new(
            self.root.clone(),
            Vec::new(),
            Vec::new(),
            None,
            1048576,
            1048576,
        )
        .expect("create the local env")
    }
}

/// 跑一条 Shell 命令的参数。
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

/// 起一个 Program 的参数。
fn program_spec(program: &str, args: &[&str]) -> ExecSpec {
    ExecSpec {
        command: ExecCommand::Program {
            program: program.to_string(),
            args: args.iter().map(|arg| arg.to_string()).collect(),
        },
        cwd: None,
        pass_env: Vec::new(),
        timeout_ms: None,
        stdin: None,
    }
}

/// 起一条命令并把输出读完。
async fn run(env: &LocalEnv, spec: ExecSpec) -> Result<ExecStatus, EnvError> {
    let (sink, mut rx) = OutputSink::channel(64);
    let source = CancelSource::new();
    let drain = tokio::spawn(async move { while rx.recv().await.is_some() {} });
    let result = env.exec(spec, sink, source.token()).await;
    drain.await.expect("drain the output");
    result
}

/// 命令打印的当前目录，取真实路径。
fn printed_dir(status: &ExecStatus) -> PathBuf {
    let text = String::from_utf8_lossy(&status.output.head);
    let printed = text.trim();
    os::real_path(Path::new(printed)).expect("the printed directory exists")
}

#[tokio::test]
async fn program_starts_in_program_dir() {
    let layout = Layout::new("program-dir");
    let env = layout.env().with_program_dir(Some(layout.prog.clone()));
    let shell = os::find_shell(None).expect("find a shell");
    let status = run(
        &env,
        program_spec(&os::display_path(&shell), &["-c", os::shell_cwd_probe()]),
    )
    .await
    .expect("program runs");
    assert_eq!(status.code, Some(0));
    assert_eq!(printed_dir(&status), layout.prog);
}

#[tokio::test]
async fn shell_ignores_program_dir() {
    let layout = Layout::new("shell-program-dir");
    let env = layout.env().with_program_dir(Some(layout.prog.clone()));
    let status = run(&env, shell_spec(os::shell_cwd_probe()))
        .await
        .expect("shell runs");
    assert_eq!(status.code, Some(0));
    assert_eq!(printed_dir(&status), layout.root);
}

#[tokio::test]
async fn without_program_dir_nothing_changes() {
    let layout = Layout::new("without-program-dir");
    let env = layout.env();
    let shell = os::find_shell(None).expect("find a shell");
    let status = run(
        &env,
        program_spec(&os::display_path(&shell), &["-c", os::shell_cwd_probe()]),
    )
    .await
    .expect("program runs");
    assert_eq!(status.code, Some(0));
    assert_eq!(printed_dir(&status), layout.root);

    let exe = std::env::current_exe().expect("locate the test executable");
    let file_name = exe
        .file_name()
        .expect("the test executable has a file name");
    let nested = layout.root.join("nested");
    fs::create_dir_all(&nested).expect("create the nested directory");
    fs::copy(&exe, nested.join(file_name)).expect("copy the test executable");
    let program = format!("nested/{}", file_name.to_string_lossy());
    let status = run(&env, program_spec(&program, &["--list"]))
        .await
        .expect("relative program runs");
    assert_eq!(status.code, Some(0));
}
