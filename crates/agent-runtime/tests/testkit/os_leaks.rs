#![cfg(unix)]
//! 残留进程检查的孤儿用例（新进程组，Unix）。

use std::io::Read;
use std::process::{Command, Stdio};
use std::time::Duration;

use agent_runtime::testkit::leaks::Leaks;

fn kill(pid: u32) {
    let _ = Command::new("kill")
        .args(["-9", &pid.to_string()])
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .status();
}

struct KillGuard(u32);

impl Drop for KillGuard {
    fn drop(&mut self) {
        kill(self.0);
    }
}

#[cfg(unix)]
#[test]
fn leaks_sees_orphan_in_a_new_process_group() {
    use std::os::unix::process::CommandExt;
    let tracker = Leaks::start();
    let mut sh = Command::new("sh")
        .args(["-c", "sleep 61 >/dev/null 2>&1 & echo $!"])
        .stdout(Stdio::piped())
        .process_group(0)
        .spawn()
        .expect("spawn sh");
    let pgid = sh.id();
    tracker.watch_group(pgid);
    let mut out = String::new();
    sh.stdout
        .take()
        .unwrap()
        .read_to_string(&mut out)
        .expect("read pid");
    let pid: u32 = out.trim().parse().expect("pid");
    let guard = KillGuard(pid);
    assert!(sh.wait().expect("wait sh").success());
    std::thread::sleep(Duration::from_millis(300));
    let found = tracker.leftovers();
    assert!(
        found
            .iter()
            .any(|p| p.pid == pid && p.command.contains("sleep 61")),
        "新进程组里的孤儿也要看见：{found:?}"
    );
    drop(guard);
}

#[cfg(unix)]
#[test]
fn leaks_ignores_untracked_orphan_in_a_new_process_group() {
    use std::os::unix::process::CommandExt;
    let tracker = Leaks::start();
    let output = Command::new("sh")
        .args(["-c", "sleep 62 >/dev/null 2>&1 & echo $!"])
        .stdout(Stdio::piped())
        .process_group(0)
        .output()
        .expect("spawn sh");
    let pid: u32 = String::from_utf8_lossy(&output.stdout)
        .trim()
        .parse()
        .expect("pid");
    let guard = KillGuard(pid);
    std::thread::sleep(Duration::from_millis(300));
    let found = tracker.leftovers();
    assert!(
        !found.iter().any(|p| p.pid == pid),
        "没登记的别人家的进程不报：{found:?}"
    );
    drop(guard);
}
