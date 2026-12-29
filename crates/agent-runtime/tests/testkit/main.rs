//! 测试件（R19）自测：断电点、换假函数、投递捣乱器、残留进程、计数探针。

mod chaos;
mod leaks;
mod os_leaks;
#[macro_use]
#[path = "../../src/testkit/probe.rs"]
pub mod probe;
#[path = "probe.rs"]
mod probe_tests;
mod seam;

/// 要用假函数、断电点的用例先问这个：旧的 `offline` 作业用 `cargo test`，没有 `NEXTEST`。
pub(crate) fn alone() -> bool {
    if std::env::var_os("NEXTEST").is_some() {
        true
    } else {
        println!("skipped: needs cargo nextest");
        false
    }
}

/// 把自己再起一次，只跑 `name` 那一个（通常是 `#[ignore]` 的子进程用例）。
pub(crate) fn rerun(name: &str) -> std::process::Command {
    let exe = std::env::current_exe().expect("current_exe");
    let mut cmd = std::process::Command::new(exe);
    cmd.args(["--exact", name, "--ignored", "--nocapture"]);
    cmd
}

/// 临时目录，路径带进程号和序号，不写死 `/tmp`。
pub(crate) fn temp_dir(tag: &str) -> std::path::PathBuf {
    use std::sync::atomic::{AtomicU64, Ordering};
    static SEQ: AtomicU64 = AtomicU64::new(0);
    let dir = std::env::temp_dir().join(format!(
        "oa-testkit-{tag}-{}-{}",
        std::process::id(),
        SEQ.fetch_add(1, Ordering::Relaxed)
    ));
    let _ = std::fs::remove_dir_all(&dir);
    std::fs::create_dir_all(&dir).expect("create temp dir");
    dir
}
