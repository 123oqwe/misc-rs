#![cfg(unix)]

use std::fs;
use std::path::PathBuf;
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::{CancelSource, Env, ExecCommand, ExecSpec, OutputSink};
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
            "os-env-exec-reap-{label}-{}-{count}-{nanos}",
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

#[tokio::test]
async fn exec_reaps_leader_after_kill() {
    let layout = Layout::new("exec-reap");
    let env = layout.env();
    for _ in 0..20 {
        let _ = fs::remove_file(layout.t.join("leader.pid"));
        let mut spec = shell_spec("echo $$ > leader.pid; exec >/dev/null 2>&1; sleep 600");
        spec.timeout_ms = Some(300);
        let (sink, rx) = OutputSink::channel(64);
        drop(rx);
        let source = CancelSource::new();
        let status = env
            .exec(spec, sink, source.token())
            .await
            .expect("exec succeeds");
        assert!(status.timed_out);
        let pid = fs::read_to_string(layout.t.join("leader.pid")).expect("read leader.pid");
        let pid = pid.trim().to_string();
        let alive = std::process::Command::new("kill")
            .args(["-0", &pid])
            .status()
            .expect("run kill");
        assert!(
            !alive.success(),
            "the leader process is still alive after exec returns"
        );
    }
}
