#![cfg(unix)]

use std::fs;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU32, Ordering};
use std::time::{Duration, SystemTime, UNIX_EPOCH};

use agent_runtime::os;
use agent_runtime::{CancelSource, Env, ExecCommand, ExecSpec, ExecStatus, OutputSink};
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
            "os-env-probe-{label}-{}-{count}-{nanos}",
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

async fn run(env: &LocalEnv, spec: ExecSpec) -> ExecStatus {
    let (sink, mut rx) = OutputSink::channel(64);
    let source = CancelSource::new();
    let drain = tokio::spawn(async move { while rx.recv().await.is_some() {} });
    let result = env.exec(spec, sink, source.token()).await;
    drain.await.expect("drain the output");
    result.expect("exec succeeds")
}

#[tokio::test]
async fn huge_probe_file_is_ignored() {
    let layout = Layout::new("huge-probe");
    let env = layout.env();
    fs::create_dir(layout.t.join("sub")).expect("create sub");

    let first = run(&env, shell_spec("cd sub")).await;
    assert_eq!(first.code, Some(0), "cd sub succeeds");

    let second = run(
        &env,
        shell_spec(r#"trap - EXIT; head -c 200000 /dev/zero | tr '\0' a > "$__oa_cwd_file""#),
    )
    .await;
    assert_eq!(second.code, Some(0), "the probe file is overwritten");

    let third = run(&env, shell_spec("pwd")).await;
    assert_eq!(third.code, Some(0), "pwd succeeds");
    let printed = String::from_utf8_lossy(&third.output.head)
        .replace('\r', "")
        .trim_end_matches('\n')
        .to_string();
    assert_eq!(
        printed,
        os::display_path(&layout.t.join("sub")),
        "a huge probe file is ignored"
    );
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn fifo_probe_does_not_hang() {
    let layout = Layout::new("fifo-probe");
    let env = layout.env();
    let root = layout.t.clone();
    let (sink, mut rx) = OutputSink::channel(64);
    let drain = tokio::spawn(async move { while rx.recv().await.is_some() {} });
    let mut handle = tokio::spawn(async move {
        let source = CancelSource::new();
        let first = env
            .exec(
                shell_spec(
                    r#"echo "$__oa_cwd_file" > name.txt; trap - EXIT; rm -f "$__oa_cwd_file"; mkfifo "$__oa_cwd_file""#,
                ),
                sink,
                source.token(),
            )
            .await;
        let (sink2, mut rx2) = OutputSink::channel(64);
        let drain2 = tokio::spawn(async move { while rx2.recv().await.is_some() {} });
        let pwd = env.exec(shell_spec("pwd"), sink2, source.token()).await;
        drain2.await.expect("drain the output");
        (first, pwd)
    });
    let (result, pwd) = match tokio::time::timeout(Duration::from_secs(30), &mut handle).await {
        Ok(joined) => joined.expect("the exec task does not panic"),
        Err(_) => {
            if let Ok(text) = fs::read_to_string(root.join("name.txt")) {
                let probe = text.trim();
                if let Ok(writer) = fs::OpenOptions::new().write(true).open(probe) {
                    drop(writer);
                }
            }
            let _ = tokio::time::timeout(Duration::from_secs(5), &mut handle).await;
            panic!("exec did not return within 30 seconds");
        }
    };
    drain.await.expect("drain the output");
    let status = result.expect("exec succeeds");
    assert_eq!(status.code, Some(0));

    let probe = fs::read_to_string(root.join("name.txt"))
        .expect("read name.txt")
        .trim()
        .to_string();
    assert!(
        !Path::new(&probe).exists(),
        "the FIFO probe file is removed"
    );

    let pwd = pwd.expect("pwd succeeds");
    assert_eq!(pwd.code, Some(0));
    let printed = String::from_utf8_lossy(&pwd.output.head)
        .replace('\r', "")
        .trim_end_matches('\n')
        .to_string();
    assert_eq!(
        printed,
        os::display_path(&root),
        "the remembered directory stays at the root"
    );
}
