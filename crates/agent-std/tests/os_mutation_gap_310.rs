#![cfg(unix)]
use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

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
        let name = format!("os-mut-310-{label}-{}-{count}-{nanos}", std::process::id());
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

async fn run(env: &LocalEnv, spec: ExecSpec) -> Result<ExecStatus, EnvError> {
    let (sink, mut rx) = OutputSink::channel(64);
    let source = CancelSource::new();
    let drain = tokio::spawn(async move { while rx.recv().await.is_some() {} });
    let result = env.exec(spec, sink, source.token()).await;
    drain.await.expect("drain the output");
    result
}

#[tokio::test]
async fn write_failure_on_readonly_directory_enters_fallback() {
    let layout = Layout::new("readonly-dir-fallback");
    let env = layout.env(1048576, 1048576);
    let dir = layout.t.join("d");
    fs::create_dir_all(dir.join("keep")).expect("create d/keep");
    fs::write(dir.join("keep").join("f.txt"), b"keep").expect("write d/keep/f.txt");
    let original = fs::metadata(&dir).expect("metadata of d").permissions();
    let mut readonly = original.clone();
    readonly.set_readonly(true);
    fs::set_permissions(&dir, readonly).expect("mark d read-only");
    let result = env.write(&dir, b"new").await;
    let mode = fs::metadata(&dir)
        .expect("metadata of d after write")
        .permissions()
        .mode()
        & 0o777;
    let _ = fs::set_permissions(&dir, original);
    assert!(
        matches!(result, Err(EnvError::Io { .. })),
        "write_failure_on_readonly_directory_enters_fallback: writing over a directory must fail with Io, got {result:?}"
    );
    assert_ne!(
        mode & 0o200,
        0,
        "write_failure_on_readonly_directory_enters_fallback: the readonly fallback must make the directory writable before failing, mode {mode:o}"
    );
}

#[tokio::test]
async fn next_chunk_waits_for_escaped_descendant_output() {
    let layout = Layout::new("next-chunk-escaped");
    let env = layout.env(1048576, 1048576);
    let command = r#"python3 -c 'import os,time; os.setsid(); time.sleep(0.2); os.write(1,b"late")' & sleep 0.1"#;
    let status = run(&env, shell_spec(command))
        .await
        .expect("next_chunk_waits_for_escaped_descendant_output: exec succeeds");
    assert_eq!(
        no_cr(&status.output.head),
        b"late",
        "next_chunk_waits_for_escaped_descendant_output: late output from the escaped descendant must be captured"
    );
}

#[tokio::test]
async fn delivered_output_keeps_all_chunks_after_exit() {
    let layout = Layout::new("delivered-escaped");
    let env = layout.env(1048576, 1048576);
    let command = r#"python3 -c 'import os,time; os.setsid(); time.sleep(0.2); os.write(1,b"one"); time.sleep(0.2); os.write(1,b"two")' & sleep 0.1"#;
    let (sink, mut rx) = OutputSink::channel(1);
    let source = CancelSource::new();
    let reader = tokio::spawn(async move {
        tokio::time::sleep(Duration::from_millis(900)).await;
        let mut all = Vec::new();
        while let Some((_stream, bytes)) = rx.recv().await {
            all.extend_from_slice(&bytes);
        }
        no_cr(&all)
    });
    let status = env
        .exec(shell_spec(command), sink, source.token())
        .await
        .expect("delivered_output_keeps_all_chunks_after_exit: exec succeeds");
    let received = reader.await.expect("join the reader");
    assert_eq!(
        received,
        b"onetwo",
        "delivered_output_keeps_all_chunks_after_exit: every chunk must still be delivered after the leader exits (captured {})",
        status.output.total_bytes
    );
}
