//! 本地 Env 的起进程（STD2、G11、D5、D12、G14）：找程序、环境变量白名单、边读边交输出并采集、超时、取消、记住当前目录。
//! 步骤见 spec `08-std-store-env.md#env-exec`。

use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::time::Duration;

use agent_runtime::os;
use agent_runtime::{
    Access, CancelToken, Captured, Env, EnvError, ExecCommand, ExecSpec, ExecStatus, OutputSink,
    OutputStream,
};
use tokio::io::{AsyncRead, AsyncReadExt, AsyncWriteExt};
use tokio::sync::mpsc;

use super::local::LocalEnv;

/// 每次读管道最多读多少字节。
const READ_CHUNK: usize = 8192;

/// 领头进程结束后，再把两个管道读到结束最多等多久（毫秒）。
const PIPE_DRAIN_TIMEOUT_MS: u64 = 1000;

/// 探针文件名的进程内序号。
static PROBE_COUNTER: AtomicU64 = AtomicU64::new(0);

/// 起一条命令并等它结束（4.1 `exec`）：`Shell` 命令用 `env.shell` 加 `-c` 起，`Program` 先 `os::find_program` 找到绝对
/// 路径；经 `os_spawn::spawn_tree` 起成一棵进程树，领头的进程一退出就整组杀掉；超时、取消也整组杀。
pub(crate) async fn exec(
    env: &LocalEnv,
    spec: ExecSpec,
    out: OutputSink,
    cancel: CancelToken,
) -> Result<ExecStatus, EnvError> {
    let ExecSpec {
        command,
        cwd,
        pass_env,
        timeout_ms,
        stdin,
    } = spec;

    let workdir = match cwd {
        Some(c) => env.resolve(&c, Access::Read)?,
        None => match env.cwd.lock() {
            Ok(guard) => guard.clone(),
            Err(poisoned) => poisoned.into_inner().clone(),
        },
    };
    let is_dir = matches!(tokio::fs::metadata(&workdir).await, Ok(meta) if meta.is_dir());
    if !is_dir {
        return Err(EnvError::Spawn {
            message: format!(
                "the working directory does not exist: {}",
                os::display_path(&workdir)
            ),
        });
    }

    let (program_path, args, probe) = match command {
        ExecCommand::Shell { command } => {
            let probe = probe_path();
            let wrapped = wrap_shell_command(&command, &probe);
            (
                env.shell.clone(),
                vec!["-c".to_string(), wrapped],
                Some(probe),
            )
        }
        ExecCommand::Program { program, args } => {
            let path = Path::new(&program);
            let name = if path.components().count() > 1 && !path.is_absolute() {
                env.root.join(path).to_string_lossy().into_owned()
            } else {
                program.clone()
            };
            let path_env = std::env::var_os("PATH");
            let pathext = std::env::var_os("PATHEXT");
            let found = os::find_program(&name, path_env.as_deref(), pathext.as_deref())
                .ok_or_else(|| EnvError::Spawn {
                    message: format!("program not found: {program}"),
                })?;
            (found, args, None)
        }
    };

    let mut extra = env.pass_env.clone();
    extra.extend(pass_env);
    let child_env: Vec<(std::ffi::OsString, std::ffi::OsString)> = std::env::vars_os()
        .filter(|(name, _)| {
            name.to_str()
                .is_some_and(|name| os::env_allowed(name, &extra))
        })
        .collect();

    let mut tree = super::os_spawn::spawn_tree(&program_path, &args, &workdir, &child_env)
        .map_err(|error| EnvError::Spawn {
            message: format!("{}: {error}", os::display_path(&program_path)),
        })?;

    let stdin_task = match (stdin, tree.take_stdin()) {
        (Some(rx), Some(child_stdin)) => Some(tokio::spawn(forward_stdin(rx, child_stdin))),
        _ => None,
    };

    let (chunk_tx, mut chunk_rx) = mpsc::channel::<(OutputStream, Vec<u8>)>(64);
    let stdout_task = tree
        .take_stdout()
        .map(|reader| tokio::spawn(forward(reader, OutputStream::Stdout, chunk_tx.clone())));
    let stderr_task = tree
        .take_stderr()
        .map(|reader| tokio::spawn(forward(reader, OutputStream::Stderr, chunk_tx.clone())));
    drop(chunk_tx);

    let mut capture = Capture::new(env.capture_head_bytes, env.capture_tail_bytes);
    let mut chunks_open = true;
    let mut cancelled = false;
    let mut timed_out = false;
    let mut exit_status: Option<std::process::ExitStatus> = None;
    let mut wait_error: Option<std::io::Error> = None;
    let timeout_deadline =
        timeout_ms.map(|ms| tokio::time::Instant::now() + Duration::from_millis(ms));

    loop {
        let mut escalate = false;
        tokio::select! {
            result = tree.wait_leader(), if exit_status.is_none() && wait_error.is_none() => {
                match result {
                    Ok(status) => exit_status = Some(status),
                    Err(error) => wait_error = Some(error),
                }
            }
            _ = cancel.cancelled(), if !cancelled => {
                if let Ok(Some(status)) = tree.try_wait_leader() {
                    exit_status = Some(status);
                } else {
                    cancelled = true;
                    escalate = true;
                }
            }
            _ = wait_for_timeout(timeout_deadline), if !timed_out => {
                if let Ok(Some(status)) = tree.try_wait_leader() {
                    exit_status = Some(status);
                } else {
                    timed_out = true;
                    escalate = true;
                }
            }
            chunk = chunk_rx.recv(), if chunks_open => {
                match chunk {
                    Some((stream, bytes)) => deliver(&out, &mut capture, stream, bytes).await,
                    None => chunks_open = false,
                }
            }
        }
        if exit_status.is_some() || wait_error.is_some() {
            break;
        }
        if escalate {
            tree.kill_tree_and_wait();
            break;
        }
    }

    tree.kill_tree();
    let drain = async {
        while let Some((stream, bytes)) = chunk_rx.recv().await {
            deliver(&out, &mut capture, stream, bytes).await;
        }
    };
    let _ = tokio::time::timeout(Duration::from_millis(PIPE_DRAIN_TIMEOUT_MS), drain).await;
    for handle in [stdout_task, stderr_task].into_iter().flatten() {
        handle.abort();
        let _ = handle.await;
    }
    if let Some(handle) = stdin_task {
        handle.abort();
        let _ = handle.await;
    }

    if let Some(error) = wait_error {
        return Err(EnvError::Io {
            message: error.to_string(),
        });
    }

    let code = if timed_out || cancelled {
        None
    } else {
        exit_status.as_ref().and_then(|status| status.code())
    };

    if let Some(probe) = probe {
        let contents = std::fs::read_to_string(&probe);
        let _ = std::fs::remove_file(&probe);
        if let Ok(text) = contents {
            let trimmed = text.strip_suffix('\n').unwrap_or(text.as_str());
            let trimmed = trimmed.strip_suffix('\r').unwrap_or(trimmed);
            if !trimmed.is_empty() {
                let remembered = os::user_path(trimmed);
                let new_cwd = match os::real_path(&remembered) {
                    Ok(real) if real.starts_with(&env.root) => real,
                    _ => env.root.clone(),
                };
                let mut guard = match env.cwd.lock() {
                    Ok(guard) => guard,
                    Err(poisoned) => poisoned.into_inner(),
                };
                *guard = new_cwd;
            }
        }
    }

    Ok(ExecStatus {
        code,
        timed_out,
        cancelled,
        output: capture.finish(),
    })
}

/// 探针文件：`std::env::temp_dir()` 下的 `openagent-cwd-<进程号>-<序号>`。
fn probe_path() -> PathBuf {
    let seq = PROBE_COUNTER.fetch_add(1, Ordering::Relaxed);
    std::env::temp_dir().join(format!("openagent-cwd-{}-{seq}", std::process::id()))
}

/// 包好一条 shell 命令：先设探针文件变量，装 `EXIT` trap 把最后所在目录写进去，再跑原命令。
fn wrap_shell_command(command: &str, probe: &Path) -> String {
    let quoted = os::display_path(probe).replace('\'', "'\\''");
    format!(
        "__oa_cwd_file='{quoted}'\ntrap '{} > \"$__oa_cwd_file\" 2>/dev/null' EXIT\n{command}",
        os::shell_cwd_probe()
    )
}

/// 一边读一边把片段交给 `out`，同时按到达顺序进采集。
async fn deliver(out: &OutputSink, capture: &mut Capture, stream: OutputStream, bytes: Vec<u8>) {
    out.output(stream, bytes.clone()).await;
    capture.push(&bytes);
}

/// 从管道读最多 `READ_CHUNK` 字节，交给 `chunk_tx`。
async fn forward<R>(mut reader: R, stream: OutputStream, tx: mpsc::Sender<(OutputStream, Vec<u8>)>)
where
    R: AsyncRead + Unpin,
{
    let mut buf = [0u8; READ_CHUNK];
    loop {
        match reader.read(&mut buf).await {
            Ok(0) | Err(_) => break,
            Ok(n) => {
                if tx.send((stream, buf[..n].to_vec())).await.is_err() {
                    break;
                }
            }
        }
    }
}

/// 把标准输入里的每段写进子进程的 stdin；发送端都丢了就关掉 stdin，写失败就停。
async fn forward_stdin(mut rx: mpsc::Receiver<Vec<u8>>, mut stdin: tokio::process::ChildStdin) {
    while let Some(chunk) = rx.recv().await {
        if stdin.write_all(&chunk).await.is_err() {
            return;
        }
        if stdin.flush().await.is_err() {
            return;
        }
    }
}

/// 等到超时；没有超时永远不返回。
async fn wait_for_timeout(deadline: Option<tokio::time::Instant>) {
    match deadline {
        Some(at) => tokio::time::sleep_until(at).await,
        None => std::future::pending::<()>().await,
    }
}

/// 采集（G14）：留头、留尾、记总字节数；中间丢掉。
struct Capture {
    head_limit: u64,
    tail_limit: u64,
    head: Vec<u8>,
    tail: Vec<u8>,
    total: u64,
}

impl Capture {
    fn new(head_limit: u64, tail_limit: u64) -> Capture {
        Capture {
            head_limit,
            tail_limit,
            head: Vec::new(),
            tail: Vec::new(),
            total: 0,
        }
    }

    fn push(&mut self, bytes: &[u8]) {
        self.total += bytes.len() as u64;
        let mut rest = bytes;
        if (self.head.len() as u64) < self.head_limit {
            let room = self.head_limit - self.head.len() as u64;
            let take = room.min(rest.len() as u64) as usize;
            self.head.extend_from_slice(&rest[..take]);
            rest = &rest[take..];
        }
        if rest.is_empty() || self.tail_limit == 0 {
            return;
        }
        self.tail.extend_from_slice(rest);
        let limit = self.tail_limit as usize;
        if self.tail.len() > limit {
            let excess = self.tail.len() - limit;
            self.tail.drain(..excess);
        }
    }

    fn finish(self) -> Captured {
        Captured {
            head: self.head,
            tail: self.tail,
            total_bytes: self.total,
        }
    }
}
