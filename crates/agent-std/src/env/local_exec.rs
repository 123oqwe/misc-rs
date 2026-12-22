//! 本地 Env 的起进程（STD2、G11、D5、D12、G14）：找程序、环境变量白名单、边读边交输出并采集、超时、取消、记住当前目录。
//! 步骤见 spec `08-std-store-env.md#env-exec`。

use std::collections::VecDeque;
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
use super::os_spawn::ProcessTree;

/// 每次读管道最多读多少字节。
const READ_CHUNK: usize = 8192;

/// 领头进程结束后，再把两个管道读到结束最多等多久（毫秒）。
const PIPE_DRAIN_TIMEOUT_MS: u64 = 1000;

/// 领头进程退出后的排空阶段最多再收多少字节。领头进程退出的那一刻，它写过、还没收到的最多是通道 64 块乘
/// 8 KiB（512 KiB），加两条管道和两个读缓冲，不到 700 KiB，所以命令自己的输出不会被截；这一条防的是逃出去的
/// 进程不停地写，每次都不用等。
const DRAIN_MAX_BYTES: u64 = 1_048_576;

/// 杀掉领头进程之后，最多等它退出多久（毫秒）。
const KILL_WAIT_MS: u64 = 1000;

/// 探针文件名的进程内序号。
static PROBE_COUNTER: AtomicU64 = AtomicU64::new(0);

/// 建探针文件最多试多少个序号。
const PROBE_TRIES: u32 = 100;

/// 探针文件最多读多少字节，超过当作没有内容。
const PROBE_MAX_BYTES: u64 = 131_072;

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

    let program_dir = match &command {
        ExecCommand::Program { .. } => env.program_dir.clone(),
        ExecCommand::Shell { .. } => None,
    };
    let workdir = match (&cwd, program_dir) {
        (Some(c), _) => env.resolve(c.as_str(), Access::Read)?,
        (None, Some(dir)) => dir,
        (None, None) => match env.cwd.lock() {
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
            let probe = create_probe_file();
            let wrapped = match &probe {
                Some(probe) => wrap_shell_command(&command, probe),
                None => command,
            };
            (env.shell.clone(), vec!["-c".to_string(), wrapped], probe)
        }
        ExecCommand::Program { program, args } => {
            let path = Path::new(&program);
            let name = if path.components().count() > 1 && !path.is_absolute() {
                match &env.program_dir {
                    Some(dir) => dir.join(path),
                    None => env.root.join(path),
                }
                .to_string_lossy()
                .into_owned()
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

    let mut tree = match super::os_spawn::spawn_tree(&program_path, &args, &workdir, &child_env) {
        Ok(tree) => tree,
        Err(error) => {
            if let Some(probe) = &probe {
                let _ = std::fs::remove_file(probe);
            }
            return Err(EnvError::Spawn {
                message: format!("{}: {error}", os::display_path(&program_path)),
            });
        }
    };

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
    let deadline = timeout_ms.map(|ms| tokio::time::Instant::now() + Duration::from_millis(ms));

    loop {
        let mut cancel_now = false;
        let mut timeout_now = false;
        tokio::select! {
            biased;
            _ = cancel.cancelled() => cancel_now = true,
            _ = wait_for_timeout(deadline) => timeout_now = true,
            chunk = chunk_rx.recv(), if chunks_open => {
                match chunk {
                    Some((stream, bytes)) => {
                        let delivered =
                            deliver(&out, &mut capture, stream, bytes, &cancel, deadline).await;
                        match delivered {
                            DeliverOutcome::Done => {}
                            DeliverOutcome::Cancelled => cancel_now = true,
                            DeliverOutcome::TimedOut => timeout_now = true,
                        }
                    }
                    None => chunks_open = false,
                }
            }
            result = tree.wait_leader(), if exit_status.is_none() && wait_error.is_none() => {
                match result {
                    Ok(status) => exit_status = Some(status),
                    Err(error) => wait_error = Some(error),
                }
            }
        }
        if exit_status.is_some() || wait_error.is_some() {
            break;
        }
        if cancel_now || timeout_now {
            // 截止或取消到了以后，先对领头进程做一次非阻塞的 try_wait；已经退出就记真实退出码。
            if let Some(result) = try_wait_leader(&mut tree).await {
                match result {
                    Ok(status) => exit_status = Some(status),
                    Err(error) => wait_error = Some(error),
                }
                break;
            }
            cancelled = cancel_now;
            timed_out = timeout_now;
            tree.kill_tree();
            break;
        }
    }

    tree.kill_tree();
    if exit_status.is_none() && wait_error.is_none() {
        let limit = Duration::from_millis(KILL_WAIT_MS);
        if let Ok(result) = tokio::time::timeout(limit, tree.wait_leader()).await {
            match result {
                Ok(status) => exit_status = Some(status),
                Err(error) => wait_error = Some(error),
            }
        }
    }
    if timed_out || cancelled {
        drain_after_stop(&out, &mut capture, &mut chunk_rx).await;
    } else {
        let mut switched = false;
        let mut budget = Duration::from_millis(PIPE_DRAIN_TIMEOUT_MS);
        let mut drained: u64 = 0;
        loop {
            let wait_started = tokio::time::Instant::now();
            let next = tokio::select! {
                biased;
                _ = cancel.cancelled() => {
                    switched = true;
                    None
                }
                chunk = next_chunk(&mut chunk_rx, budget) => chunk,
            };
            budget = budget.saturating_sub(wait_started.elapsed());
            match next {
                Some((stream, bytes)) => {
                    let sent = tokio::select! {
                        biased;
                        _ = cancel.cancelled() => false,
                        _ = out.output(stream, bytes.clone()) => true,
                    };
                    capture.push(&bytes);
                    drained += bytes.len() as u64;
                    if !sent {
                        switched = true;
                        break;
                    }
                    if drained >= DRAIN_MAX_BYTES {
                        break;
                    }
                }
                None => break,
            }
        }
        if switched {
            drain_after_stop(&out, &mut capture, &mut chunk_rx).await;
        }
    }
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
        let contents = read_probe(&probe);
        let _ = std::fs::remove_file(&probe);
        if let Ok(text) = contents {
            let trimmed = text.strip_suffix('\n').unwrap_or(text.as_str());
            let trimmed = trimmed.strip_suffix('\r').unwrap_or(trimmed);
            if !trimmed.is_empty() {
                let remembered = os::user_path(trimmed);
                let new_cwd = match os::real_path(&remembered) {
                    // 带 `\\?\` 前缀的长路径比不中根目录，但也不能当子进程的工作目录（R14、D12）：退回根目录。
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

/// 读探针文件：先打开，再看已打开的那个文件的元数据（必须是普通文件、不超过 `PROBE_MAX_BYTES`），
/// 读也最多读 `PROBE_MAX_BYTES + 1` 字节（查完以后文件变大也不多读，超了就当中没有内容）。
fn read_probe(path: &Path) -> Result<String, std::io::Error> {
    use std::io::Read;
    let before = std::fs::symlink_metadata(path)?;
    if !before.file_type().is_file() || before.len() > PROBE_MAX_BYTES {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidData,
            "the probe is not a regular file within the limit",
        ));
    }
    let file = std::fs::File::open(path)?;
    let meta = file.metadata()?;
    if !meta.file_type().is_file() || meta.len() > PROBE_MAX_BYTES {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidData,
            "the probe is not a regular file within the limit",
        ));
    }
    let mut bytes = Vec::new();
    file.take(PROBE_MAX_BYTES + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > PROBE_MAX_BYTES {
        return Err(std::io::Error::new(
            std::io::ErrorKind::InvalidData,
            "the probe is not a regular file within the limit",
        ));
    }
    String::from_utf8(bytes)
        .map_err(|_| std::io::Error::new(std::io::ErrorKind::InvalidData, "the probe is not UTF-8"))
}

/// 探针文件名：`std::env::temp_dir()` 下的 `openagent-cwd-<进程号>-<序号>`。
fn probe_path() -> PathBuf {
    let seq = PROBE_COUNTER.fetch_add(1, Ordering::Relaxed);
    std::env::temp_dir().join(format!("openagent-cwd-{}-{seq}", std::process::id()))
}

/// 建探针文件：先以 `create_new` 建好；`AlreadyExists` 换下一个序号，最多试 100 次；别的错误或试满都给 `None`。
fn create_probe_file() -> Option<PathBuf> {
    for _ in 0..PROBE_TRIES {
        let probe = probe_path();
        match std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&probe)
        {
            Ok(_) => return Some(probe),
            Err(error) if error.kind() == std::io::ErrorKind::AlreadyExists => continue,
            Err(_) => return None,
        }
    }
    None
}

/// 包好一条 shell 命令：先设探针文件变量，装 `EXIT` trap 把最后所在目录写进去，再跑原命令。
fn wrap_shell_command(command: &str, probe: &Path) -> String {
    let quoted = os::display_path(probe).replace('\'', "'\\''");
    format!(
        "__oa_cwd_file='{quoted}'\ntrap '{} > \"$__oa_cwd_file\" 2>/dev/null' EXIT\n{command}",
        os::shell_cwd_probe()
    )
}

/// 交一段输出时被打断的原因。
enum DeliverOutcome {
    /// 交给接收方了。
    Done,
    /// 等接收方的时候取消到了。
    Cancelled,
    /// 等接收方的时候截止时间到了。
    TimedOut,
}

/// 把一段交给 `out`（满了就等），同时等取消和截止时间；这块总进采集。返回哪一边先到。
async fn deliver(
    out: &OutputSink,
    capture: &mut Capture,
    stream: OutputStream,
    bytes: Vec<u8>,
    cancel: &CancelToken,
    deadline: Option<tokio::time::Instant>,
) -> DeliverOutcome {
    let outcome = tokio::select! {
        biased;
        _ = cancel.cancelled() => DeliverOutcome::Cancelled,
        _ = wait_for_timeout(deadline) => DeliverOutcome::TimedOut,
        _ = out.output(stream, bytes.clone()) => DeliverOutcome::Done,
    };
    capture.push(&bytes);
    outcome
}

/// 等下一块，最多等 `budget`；到时间或流结束给 `None`。
async fn next_chunk(
    chunk_rx: &mut mpsc::Receiver<(OutputStream, Vec<u8>)>,
    budget: Duration,
) -> Option<(OutputStream, Vec<u8>)> {
    tokio::time::timeout(budget, chunk_rx.recv())
        .await
        .ok()
        .flatten()
}

/// 非阻塞地看领头进程：已经退出给 `Some(结果)`，还在跑给 `None`。
async fn try_wait_leader(
    tree: &mut ProcessTree,
) -> Option<std::io::Result<std::process::ExitStatus>> {
    tokio::time::timeout(Duration::ZERO, tree.wait_leader())
        .await
        .ok()
}

/// 超时或取消之后的排空：不再等接收方，每块只试送一次，送不进就不送；总时长受 `PIPE_DRAIN_TIMEOUT_MS` 限制。
async fn drain_after_stop(
    out: &OutputSink,
    capture: &mut Capture,
    chunk_rx: &mut mpsc::Receiver<(OutputStream, Vec<u8>)>,
) {
    let drain = async {
        while let Some((stream, bytes)) = chunk_rx.recv().await {
            tokio::select! {
                biased;
                _ = out.output(stream, bytes.clone()) => {}
                _ = std::future::ready(()) => {}
            }
            capture.push(&bytes);
        }
    };
    let _ = tokio::time::timeout(Duration::from_millis(PIPE_DRAIN_TIMEOUT_MS), drain).await;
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
    tail: VecDeque<u8>,
    total: u64,
}

impl Capture {
    fn new(head_limit: u64, tail_limit: u64) -> Capture {
        Capture {
            head_limit,
            tail_limit,
            head: Vec::new(),
            tail: VecDeque::new(),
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
        self.tail.extend(rest.iter().copied());
        let limit = self.tail_limit as usize;
        if self.tail.len() > limit {
            let excess = self.tail.len() - limit;
            self.tail.drain(..excess);
        }
    }

    fn finish(self) -> Captured {
        Captured {
            head: self.head,
            tail: self.tail.into_iter().collect(),
            total_bytes: self.total,
        }
    }
}
