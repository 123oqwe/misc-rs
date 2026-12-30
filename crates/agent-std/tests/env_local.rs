//! 本地 Env 起进程（STD2、G11、D5、D12、G14）：`08-std-store-env.md#env-exec` 的用例。

use std::fs;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::{
    guarded, CancelSource, Env, EnvError, ExecCommand, ExecSpec, ExecStatus, OutputSink,
    OutputStream,
};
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
        let name = format!("env-local-{label}-{}-{count}-{nanos}", std::process::id());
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

    fn env(&self, head: u64, tail: u64) -> LocalEnv {
        LocalEnv::new(self.t.clone(), Vec::new(), Vec::new(), None, head, tail)
            .expect("create the local env")
    }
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

fn no_cr(bytes: &[u8]) -> Vec<u8> {
    bytes
        .iter()
        .copied()
        .filter(|byte| *byte != b'\r')
        .collect()
}

fn joined(chunks: &[(OutputStream, Vec<u8>)]) -> Vec<u8> {
    let mut all = Vec::new();
    for (_, chunk) in chunks {
        all.extend_from_slice(chunk);
    }
    no_cr(&all)
}

fn contains(haystack: &[u8], needle: &[u8]) -> bool {
    haystack
        .windows(needle.len())
        .any(|window| window == needle)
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
async fn echo_ok() {
    let layout = Layout::new("echo-ok");
    let env = layout.env(1048576, 1048576);
    let (sink, mut rx) = OutputSink::channel(64);
    let source = CancelSource::new();
    let reader = tokio::spawn(async move {
        let mut chunks = Vec::new();
        while let Some(chunk) = rx.recv().await {
            chunks.push(chunk);
        }
        chunks
    });
    let status = env
        .exec(shell_spec("echo hi"), sink, source.token())
        .await
        .expect("exec succeeds");
    let chunks = reader.await.expect("collect the output");
    assert_eq!(status.code, Some(0));
    assert!(!status.timed_out);
    assert!(!status.cancelled);
    assert_eq!(no_cr(&status.output.head), b"hi\n");
    assert!(status.output.tail.is_empty());
    assert_eq!(status.output.total_bytes, 3);
    assert_eq!(joined(&chunks), b"hi\n");
    assert!(chunks
        .iter()
        .all(|(stream, _)| *stream == OutputStream::Stdout));
}

#[tokio::test]
async fn stderr_and_exit_code() {
    let layout = Layout::new("stderr-exit");
    let env = layout.env(1048576, 1048576);
    let (sink, mut rx) = OutputSink::channel(64);
    let source = CancelSource::new();
    let reader = tokio::spawn(async move {
        let mut chunks = Vec::new();
        while let Some(chunk) = rx.recv().await {
            chunks.push(chunk);
        }
        chunks
    });
    let status = env
        .exec(shell_spec("echo err 1>&2; exit 3"), sink, source.token())
        .await
        .expect("exec succeeds");
    let chunks = reader.await.expect("collect the output");
    assert_eq!(status.code, Some(3));
    assert!(chunks
        .iter()
        .any(|(stream, bytes)| *stream == OutputStream::Stderr && no_cr(bytes) == b"err\n"));
    assert_eq!(no_cr(&status.output.head), b"err\n");
}

#[tokio::test]
async fn capture_limits() {
    let layout = Layout::new("capture-limits");
    let env = layout.env(4, 4);
    let (sink, mut rx) = OutputSink::channel(64);
    let source = CancelSource::new();
    let reader = tokio::spawn(async move {
        let mut chunks = Vec::new();
        while let Some(chunk) = rx.recv().await {
            chunks.push(chunk);
        }
        chunks
    });
    let status = env
        .exec(shell_spec("printf 0123456789abcdef"), sink, source.token())
        .await
        .expect("exec succeeds");
    let chunks = reader.await.expect("collect the output");
    assert_eq!(status.output.head, b"0123");
    assert_eq!(status.output.tail, b"cdef");
    assert_eq!(status.output.total_bytes, 16);
    assert_eq!(joined(&chunks), b"0123456789abcdef");
}

#[tokio::test]
async fn timeout_kills() {
    let layout = Layout::new("timeout-kills");
    let t = layout.t.clone();
    let outcome = guarded(
        async move {
            let env = LocalEnv::new(t, Vec::new(), Vec::new(), None, 1048576, 1048576)
                .expect("create the local env");
            let (sink, mut rx) = OutputSink::channel(64);
            let reader = tokio::spawn(async move { while rx.recv().await.is_some() {} });
            let source = CancelSource::new();
            let mut spec = shell_spec("sleep 5");
            spec.timeout_ms = Some(1000);
            let result = env.exec(spec, sink, source.token()).await;
            reader.await.expect("drain the output");
            result
        },
        Some(Duration::from_secs(30)),
    )
    .await
    .expect("exec stays within the 30-second limit")
    .expect("exec succeeds");
    assert!(outcome.timed_out);
    assert!(!outcome.cancelled);
    assert_eq!(outcome.code, None);
}

#[tokio::test]
async fn cancel_kills() {
    let layout = Layout::new("cancel-kills");
    let env = layout.env(1048576, 1048576);
    let (sink, mut rx) = OutputSink::channel(64);
    let source = CancelSource::new();
    let spec = shell_spec("sleep 5 & echo start; wait");
    let (result, chunks) = tokio::time::timeout(Duration::from_secs(5), async move {
        let exec = env.exec(spec, sink, source.token());
        let reader = async {
            let mut chunks = Vec::new();
            let mut cancelled = false;
            while let Some((stream, bytes)) = rx.recv().await {
                if !cancelled && contains(&no_cr(&bytes), b"start") {
                    source.cancel();
                    cancelled = true;
                }
                chunks.push((stream, bytes));
            }
            chunks
        };
        tokio::join!(exec, reader)
    })
    .await
    .expect("exec returns within 5 seconds");
    let status = result.expect("exec succeeds");
    assert!(status.cancelled);
    assert!(!status.timed_out);
    assert_eq!(status.code, None);
    assert_eq!(no_cr(&status.output.head), b"start\n");
    assert_eq!(joined(&chunks), b"start\n");
}

#[tokio::test]
async fn cancel_kills_new() {
    let layout = Layout::new("cancel-kills");
    let env = layout.env(1048576, 1048576);
    let (sink, mut rx) = OutputSink::channel(64);
    let source = CancelSource::new();
    let spec = shell_spec("echo start; while [ ${SECONDS:-0} -lt 10 ]; do :; done");
    let (result, chunks) = tokio::time::timeout(Duration::from_secs(5), async move {
        let exec = env.exec(spec, sink, source.token());
        let reader = async {
            let mut chunks = Vec::new();
            let mut cancelled = false;
            while let Some((stream, bytes)) = rx.recv().await {
                if !cancelled && contains(&no_cr(&bytes), b"start") {
                    source.cancel();
                    cancelled = true;
                }
                chunks.push((stream, bytes));
            }
            chunks
        };
        tokio::join!(exec, reader)
    })
    .await
    .expect("exec returns within 5 seconds");
    let status = result.expect("exec succeeds");
    assert!(status.cancelled);
    assert!(!status.timed_out);
    assert_eq!(status.code, None);
    assert_eq!(no_cr(&status.output.head), b"start\n");
    assert_eq!(joined(&chunks), b"start\n");
}

#[tokio::test]
async fn cancel_kills_new5() {
    let layout = Layout::new("cancel-kills");
    let env = layout.env(1048576, 1048576);
    let (sink, mut rx) = OutputSink::channel(64);
    let source = CancelSource::new();
    let spec = shell_spec("echo start; while [ ${SECONDS:-0} -lt 5 ]; do :; done");
    let (result, chunks) = tokio::time::timeout(Duration::from_secs(5), async move {
        let exec = env.exec(spec, sink, source.token());
        let reader = async {
            let mut chunks = Vec::new();
            let mut cancelled = false;
            while let Some((stream, bytes)) = rx.recv().await {
                if !cancelled && contains(&no_cr(&bytes), b"start") {
                    source.cancel();
                    cancelled = true;
                }
                chunks.push((stream, bytes));
            }
            chunks
        };
        tokio::join!(exec, reader)
    })
    .await
    .expect("exec returns within 5 seconds");
    let status = result.expect("exec succeeds");
    assert!(status.cancelled);
    assert!(!status.timed_out);
    assert_eq!(status.code, None);
    assert_eq!(no_cr(&status.output.head), b"start\n");
    assert_eq!(joined(&chunks), b"start\n");
}

#[tokio::test]
async fn background_killed() {
    let layout = Layout::new("background-killed");
    let env = layout.env(1048576, 1048576);
    let status = run(
        &env,
        shell_spec(
            "(sleep 1 & echo up > up.txt; wait; echo late > late.txt) & while [ ! -f up.txt ]; do :; done; echo started",
        ),
    )
    .await
    .expect("exec succeeds");
    assert_eq!(status.code, Some(0));
    assert_eq!(no_cr(&status.output.head), b"started\n");
    tokio::time::sleep(Duration::from_secs(2)).await;
    assert!(!layout.t.join("late.txt").exists());
}

#[tokio::test]
async fn drop_kills_tree() {
    let layout = Layout::new("drop-kills-tree");
    let env = layout.env(1048576, 1048576);
    let (sink, mut rx) = OutputSink::channel(64);
    let reader = tokio::spawn(async move { while rx.recv().await.is_some() {} });
    let source = CancelSource::new();
    let spec = shell_spec("(sleep 1; echo late > late.txt) & sleep 5");
    let timed = tokio::time::timeout(
        Duration::from_millis(300),
        env.exec(spec, sink, source.token()),
    )
    .await;
    assert!(timed.is_err(), "exec must still be running after 300 ms");
    reader.await.expect("drain the output");
    tokio::time::sleep(Duration::from_secs(2)).await;
    assert!(!layout.t.join("late.txt").exists());
}

#[tokio::test]
async fn stdin_none_is_empty() {
    let layout = Layout::new("stdin-none-empty");
    let t = layout.t.clone();
    let outcome = guarded(
        async move {
            let env = LocalEnv::new(t, Vec::new(), Vec::new(), None, 1048576, 1048576)
                .expect("create the local env");
            let (sink, mut rx) = OutputSink::channel(64);
            let reader = tokio::spawn(async move { while rx.recv().await.is_some() {} });
            let source = CancelSource::new();
            let result = env.exec(shell_spec("cat"), sink, source.token()).await;
            reader.await.expect("drain the output");
            result
        },
        Some(Duration::from_secs(10)),
    )
    .await
    .expect("exec stays within the 10-second limit")
    .expect("exec succeeds");
    assert_eq!(outcome.code, Some(0));
    assert!(!outcome.timed_out);
    assert!(outcome.output.head.is_empty());
}

#[tokio::test]
async fn local_pass_env_reaches_child() {
    let layout = Layout::new("local-pass-env");
    let env = LocalEnv::new(
        layout.t.clone(),
        Vec::new(),
        vec!["CARGO_PKG_NAME".to_string()],
        None,
        1048576,
        1048576,
    )
    .expect("create the local env");
    let status = run(&env, shell_spec("printf '%s' \"$CARGO_PKG_NAME\""))
        .await
        .expect("command succeeds");
    assert_eq!(status.output.head, b"agent-std");
}

#[tokio::test]
async fn cwd_remembered() {
    let layout = Layout::new("cwd-remembered");
    let env = layout.env(1048576, 1048576);
    run(&env, shell_spec("mkdir -p sub && cd sub"))
        .await
        .expect("first command succeeds");
    run(&env, shell_spec("echo x > m.txt"))
        .await
        .expect("second command succeeds");
    assert!(layout.t.join("sub").join("m.txt").exists());
    assert!(!layout.t.join("m.txt").exists());
}

#[tokio::test]
async fn cwd_outside_resets() {
    let layout = Layout::new("cwd-outside-resets");
    let env = layout.env(1048576, 1048576);
    run(&env, shell_spec("mkdir -p sub && cd sub"))
        .await
        .expect("first command succeeds");
    run(&env, shell_spec("echo x > m.txt"))
        .await
        .expect("second command succeeds");
    run(&env, shell_spec("cd .."))
        .await
        .expect("third command succeeds");
    run(&env, shell_spec("echo y > m2.txt"))
        .await
        .expect("fourth command succeeds");
    assert!(layout.t.join("m2.txt").exists());
}

#[tokio::test]
async fn explicit_cwd() {
    let layout = Layout::new("explicit-cwd");
    let env = layout.env(1048576, 1048576);
    fs::create_dir(layout.t.join("sub")).expect("create sub");

    let mut spec = shell_spec("echo z > m3.txt");
    spec.cwd = Some("sub".to_string());
    run(&env, spec).await.expect("command in sub succeeds");
    assert!(layout.t.join("sub").join("m3.txt").exists());

    let mut spec = shell_spec("true");
    spec.cwd = Some("..".to_string());
    assert_eq!(
        run(&env, spec).await,
        Err(EnvError::OutsideRoot {
            path: "..".to_string(),
        })
    );

    let mut spec = shell_spec("true");
    spec.cwd = Some("nope".to_string());
    assert_eq!(
        run(&env, spec).await,
        Err(EnvError::Spawn {
            message: format!(
                "the working directory does not exist: {}",
                os::display_path(&layout.t.join("nope"))
            ),
        })
    );
}

#[tokio::test]
async fn env_whitelist() {
    let layout = Layout::new("env-whitelist");
    let env = layout.env(1048576, 1048576);
    let first = run(&env, shell_spec("printf '%s' \"$CARGO_PKG_NAME\""))
        .await
        .expect("first command succeeds");
    assert!(first.output.head.is_empty());

    let mut spec = shell_spec("printf '%s' \"$CARGO_PKG_NAME\"");
    spec.pass_env = vec!["CARGO_PKG_NAME".to_string()];
    let second = run(&env, spec).await.expect("second command succeeds");
    assert_eq!(second.output.head, b"agent-std");
}

#[tokio::test]
async fn program_and_not_found() {
    let layout = Layout::new("program-not-found");
    let env = layout.env(1048576, 1048576);
    let shell = os::find_shell(None).expect("find a shell");
    let mut spec = shell_spec("");
    spec.command = ExecCommand::Program {
        program: os::display_path(&shell),
        args: vec!["-c".to_string(), "echo p".to_string()],
    };
    let status = run(&env, spec).await.expect("program runs");
    assert_eq!(status.code, Some(0));
    assert_eq!(no_cr(&status.output.head), b"p\n");

    let mut spec = shell_spec("");
    spec.command = ExecCommand::Program {
        program: "openagent-no-such-program".to_string(),
        args: Vec::new(),
    };
    assert_eq!(
        run(&env, spec).await,
        Err(EnvError::Spawn {
            message: "program not found: openagent-no-such-program".to_string(),
        })
    );
}

#[tokio::test]
async fn stdin_forwarded() {
    let layout = Layout::new("stdin-forwarded");
    let env = layout.env(1048576, 1048576);
    let (sink, mut out_rx) = OutputSink::channel(64);
    let source = CancelSource::new();
    let reader = tokio::spawn(async move {
        let mut chunks = Vec::new();
        while let Some(chunk) = out_rx.recv().await {
            chunks.push(chunk);
        }
        chunks
    });
    let (tx, rx) = tokio::sync::mpsc::channel::<Vec<u8>>(4);
    let mut spec = shell_spec("cat");
    spec.stdin = Some(rx);
    let (result, ()) = tokio::join!(env.exec(spec, sink, source.token()), async move {
        tx.send(b"abc".to_vec()).await.expect("send stdin");
        drop(tx);
    });
    let chunks = reader.await.expect("collect the output");
    let status = result.expect("exec succeeds");
    assert_eq!(status.code, Some(0));
    assert_eq!(status.output.head, b"abc");
    assert_eq!(joined(&chunks), b"abc");
}

#[tokio::test]
async fn boundary_exit_keeps_code() {
    let layout = Layout::new("boundary-exit");
    let env = layout.env(1048576, 1048576);
    for _ in 0..2 {
        let (sink, mut rx) = OutputSink::channel(64);
        let source = CancelSource::new();
        let reader = tokio::spawn(async move { while rx.recv().await.is_some() {} });
        let mut spec = shell_spec("sleep 2; exit 3");
        spec.timeout_ms = Some(10000);
        let exec = env.exec(spec, sink, source.token());
        tokio::pin!(exec);
        let block = async {
            tokio::time::sleep(Duration::from_millis(1000)).await;
            std::thread::sleep(Duration::from_millis(10500));
        };
        let (result, ()) = tokio::join!(exec, block);
        reader.await.expect("drain the output");
        let status = result.expect("exec succeeds");
        assert_eq!(status.code, Some(3));
        assert!(!status.timed_out);
    }
}

#[tokio::test]
async fn cancel_and_timeout_act_when_receiver_stalls() {
    let layout = Layout::new("receiver-stalls");
    let env = layout.env(1048576, 1048576);

    let (sink, _rx) = OutputSink::channel(1);
    let source = CancelSource::new();
    let token = source.token();
    let canceller = tokio::spawn(async move {
        tokio::time::sleep(Duration::from_millis(200)).await;
        source.cancel();
    });
    let spec = shell_spec("yes | head -c 10000000");
    let result = tokio::time::timeout(Duration::from_secs(5), env.exec(spec, sink, token)).await;
    assert!(result.is_ok(), "cancel must act while the receiver stalls");
    let status = result.expect("timed out").expect("exec succeeds");
    canceller.await.expect("the cancel task");
    assert!(status.cancelled);
    assert!(!status.timed_out);

    let (sink, _rx) = OutputSink::channel(1);
    let source = CancelSource::new();
    let token = source.token();
    let mut spec = shell_spec("yes | head -c 10000000");
    spec.timeout_ms = Some(300);
    let result = tokio::time::timeout(Duration::from_secs(5), env.exec(spec, sink, token)).await;
    assert!(result.is_ok(), "timeout must act while the receiver stalls");
    let status = result.expect("timed out").expect("exec succeeds");
    assert!(status.timed_out);
    assert!(!status.cancelled);
}

#[tokio::test]
async fn exit_drain_keeps_all_delivered() {
    let layout = Layout::new("exit-drain");
    let env = layout.env(1048576, 1048576);
    let (sink, mut rx) = OutputSink::channel(1);
    let source = CancelSource::new();
    let reader = tokio::spawn(async move {
        let mut received: u64 = 0;
        while let Some((_stream, bytes)) = rx.recv().await {
            received += bytes.len() as u64;
            tokio::time::sleep(Duration::from_millis(50)).await;
        }
        received
    });
    let total = 600_000u64;
    let spec = shell_spec(&format!("yes | head -c {total}"));
    let status = env
        .exec(spec, sink, source.token())
        .await
        .expect("exec succeeds");
    let received = reader.await.expect("the reader finishes");
    assert_eq!(received, total);
    assert_eq!(received, status.output.total_bytes);
}

#[tokio::test]
async fn timeout_during_output_is_not_a_normal_exit() {
    let layout = Layout::new("timeout-during-output");
    let env = layout.env(1048576, 1048576);
    let command = "i=0; while [ $i -lt 20 ]; do echo $i; sleep 0.1; i=$((i+1)); done";
    let mut spec = shell_spec(command);
    spec.timeout_ms = Some(300);
    let status = run(&env, spec).await.expect("exec succeeds");
    assert!(status.timed_out);
    assert_eq!(status.code, None);
}
