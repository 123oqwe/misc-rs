//! P1-X47 挑战 3（when:pr，hidden）：seen! 嵌套与里面 panic 后不锁死。

#[macro_use]
#[path = "../src/testkit/probe.rs"]
mod probe;

mod challenge {
    use crate::probe;

    pub fn a(v: u32) -> u32 {
        hit!("a");
        v + 1
    }

    pub fn b() -> u32 {
        hit!("b");
        5
    }

    pub fn boom() -> u32 {
        hit!("boom");
        panic!("challenge boom");
    }

    pub fn other() -> u32 {
        hit!("other");
        7
    }
}

#[test]
#[ignore]
fn seen_child() {
    let mode = std::env::var("CHALLENGE_SEEN_MODE").unwrap_or_default();
    if mode == "nested" {
        let value = agent_runtime::seen!(challenge::a(agent_runtime::seen!(challenge::b())));
        assert_eq!(value, 6);
    } else if mode == "panic" {
        let panicked = std::panic::catch_unwind(|| {
            let _ = agent_runtime::seen!(challenge::boom());
        })
        .is_err();
        assert!(panicked, "boom must unwind");
        let value = agent_runtime::seen!(challenge::other());
        assert_eq!(value, 7);
    } else {
        panic!("unknown mode {mode}");
    }
}

fn temp_dir(tag: &str) -> std::path::PathBuf {
    let dir = std::env::temp_dir().join(format!("oa-check-{tag}-{}", std::process::id()));
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(&dir).expect("create temp dir");
    dir
}

fn run_mode(mode: &str) -> Vec<String> {
    let dir = temp_dir(&format!("ch03-{mode}"));
    let exe = std::env::current_exe().expect("current_exe");
    let mut child = std::process::Command::new(exe)
        .args(["--exact", "seen_child", "--ignored", "--nocapture"])
        .env("OA_SEAM_LOG", &dir)
        .env("NEXTEST_BINARY_ID", "challenge_seen_lock")
        .env("NEXTEST_TEST_NAME", mode)
        .env("CHALLENGE_SEEN_MODE", mode)
        .stdout(std::process::Stdio::null())
        .stderr(std::process::Stdio::piped())
        .spawn()
        .expect("spawn child");
    let deadline = std::time::Instant::now() + std::time::Duration::from_secs(10);
    let status = loop {
        match child.try_wait().expect("wait") {
            Some(status) => break status,
            None => {
                if std::time::Instant::now() >= deadline {
                    let _ = child.kill();
                    let _ = child.wait();
                    panic!("mode {mode}: deadlock, exceeded 10s");
                }
                std::thread::sleep(std::time::Duration::from_millis(20));
            }
        }
    };
    assert!(status.success(), "mode {mode}: child failed");
    let log = dir.join(format!("challenge_seen_lock__{mode}.log"));
    let text = std::fs::read_to_string(&log).expect("read log");
    text.lines().map(|line| line.to_string()).collect()
}

#[test]
fn seen_nested_and_panic_do_not_deadlock() {
    let nested = run_mode("nested");
    for needle in ["fn challenge::a real ", "fn challenge::b real "] {
        assert!(
            nested.iter().any(|line| line.starts_with(needle)),
            "nested log missing {needle}: {nested:?}"
        );
    }
    let panic_lines = run_mode("panic");
    for needle in ["fn challenge::boom real ", "fn challenge::other real "] {
        assert!(
            panic_lines.iter().any(|line| line.starts_with(needle)),
            "panic log missing {needle}: {panic_lines:?}"
        );
    }
}
