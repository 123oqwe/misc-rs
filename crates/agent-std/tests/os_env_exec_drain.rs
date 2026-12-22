#![cfg(unix)]

use std::fs;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::{CancelSource, Env, EnvError, ExecCommand, ExecSpec, ExecStatus, OutputSink};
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
            "os-env-exec-drain-{label}-{}-{count}-{nanos}",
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
async fn slow_background_writer_does_not_hold_exec() {
    let layout = Layout::new("slow-writer");
    let env = layout.env(1048576, 1048576);
    let command = r#"python3 -c 'import os,time
os.setsid()
open("drain-marker","w").close()
end=time.time()+20
while time.time()<end:
    os.write(1,b"tick\n")
    time.sleep(0.3)
' & while [ ! -f drain-marker ]; do sleep 0.05; done; echo done"#;
    let (sink, mut rx) = OutputSink::channel(64);
    let source = CancelSource::new();
    let drain = tokio::spawn(async move { while rx.recv().await.is_some() {} });
    let started = Instant::now();
    let result = tokio::time::timeout(
        Duration::from_secs(10),
        env.exec(shell_spec(command), sink, source.token()),
    )
    .await;
    assert!(
        result.is_ok(),
        "slow_background_writer_does_not_hold_exec: exec must return within 10 seconds (waited {:?})",
        started.elapsed()
    );
    let status = result.expect("timed out").expect("exec succeeds");
    drain.await.expect("drain the output");
    assert_eq!(
        status.code,
        Some(0),
        "slow_background_writer_does_not_hold_exec: the foreground command exits 0"
    );
    assert!(
        contains(&no_cr(&status.output.head), b"done"),
        "slow_background_writer_does_not_hold_exec: output must contain done"
    );
}

#[tokio::test]
async fn flooding_background_writer_does_not_hold_exec() {
    let layout = Layout::new("flooding-writer");
    let env = layout.env(1048576, 1048576);
    let command = r#"python3 -c 'import os,time
os.setsid()
open("drain-marker","w").close()
time.sleep(0.3)
end=time.time()+20
chunk=b"x"*8192
while time.time()<end:
    try:
        os.write(1,chunk)
    except OSError:
        break
' & while [ ! -f drain-marker ]; do sleep 0.05; done; echo done"#;
    let (sink, mut rx) = OutputSink::channel(64);
    let source = CancelSource::new();
    let drain = tokio::spawn(async move { while rx.recv().await.is_some() {} });
    let started = Instant::now();
    let result = tokio::time::timeout(
        Duration::from_secs(10),
        env.exec(shell_spec(command), sink, source.token()),
    )
    .await;
    assert!(
        result.is_ok(),
        "flooding_background_writer_does_not_hold_exec: exec must return within 10 seconds (waited {:?})",
        started.elapsed()
    );
    let status = result.expect("timed out").expect("exec succeeds");
    drain.await.expect("drain the output");
    assert_eq!(
        status.code,
        Some(0),
        "flooding_background_writer_does_not_hold_exec: the foreground command exits 0"
    );
    assert!(
        contains(&no_cr(&status.output.head), b"done"),
        "flooding_background_writer_does_not_hold_exec: output must contain done"
    );
}

#[tokio::test]
async fn slow_receiver_gets_everything_after_exit() {
    let layout = Layout::new("slow-receiver");
    let env = layout.env(1048576, 1048576);
    let total = 300 * 1024u64;
    let command = format!("python3 -c 'import sys; sys.stdout.buffer.write(b\"x\" * {total})'");
    let (sink, mut rx) = OutputSink::channel(1);
    let source = CancelSource::new();
    let reader = tokio::spawn(async move {
        let mut received: u64 = 0;
        while let Some((_stream, bytes)) = rx.recv().await {
            received += bytes.len() as u64;
            tokio::time::sleep(Duration::from_millis(20)).await;
        }
        received
    });
    let status = env
        .exec(shell_spec(&command), sink, source.token())
        .await
        .expect("exec succeeds");
    let received = reader.await.expect("the reader finishes");
    assert_eq!(
        received, total,
        "slow_receiver_gets_everything_after_exit: the receiver must receive all 300 KiB"
    );
    assert_eq!(
        status.output.total_bytes, total,
        "slow_receiver_gets_everything_after_exit: captured total_bytes must be 300 KiB"
    );
}

#[tokio::test]
async fn capture_tail_unchanged() {
    let layout = Layout::new("capture-tail");
    let env = layout.env(65_536, 65_536);
    let pattern = b"0123456789abcdef";
    let total = 3 * 1024 * 1024usize;
    let repeats = total / pattern.len();
    let command = format!(
        "python3 -c 'import sys; sys.stdout.buffer.write(b\"0123456789abcdef\" * {repeats})'"
    );
    let status = run(&env, shell_spec(&command))
        .await
        .expect("exec succeeds");
    let expected: Vec<u8> = pattern.iter().copied().cycle().take(total).collect();
    let limit = 65_536usize;
    assert_eq!(
        status.output.head.as_slice(),
        &expected[..limit],
        "capture_tail_unchanged: head must be the first 64 KiB"
    );
    assert_eq!(
        status.output.tail.as_slice(),
        &expected[total - limit..],
        "capture_tail_unchanged: tail must be the last 64 KiB"
    );
    assert_eq!(
        status.output.total_bytes, total as u64,
        "capture_tail_unchanged: total_bytes must be 3 MiB"
    );
}
