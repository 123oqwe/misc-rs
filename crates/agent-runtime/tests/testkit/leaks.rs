//! 残留进程检查的用例。

use std::process::{Child, Command, Stdio};
use std::sync::Mutex;
use std::time::Duration;

use agent_runtime::testkit::leaks::Leaks;

static SERIAL: Mutex<()> = Mutex::new(());

#[cfg(unix)]
struct KillGuard(u32);

#[cfg(unix)]
impl Drop for KillGuard {
    fn drop(&mut self) {
        kill(self.0);
    }
}

fn windows() -> bool {
    std::env::consts::OS == "windows"
}

fn spawn_sleep(seconds: u64) -> Child {
    if windows() {
        Command::new("cmd")
            .args(["/C", &format!("ping -n {} 127.0.0.1 >NUL", seconds + 1)])
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .expect("spawn ping")
    } else {
        Command::new("sleep")
            .arg(seconds.to_string())
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .spawn()
            .expect("spawn sleep")
    }
}

fn kill(pid: u32) {
    if windows() {
        let _ = Command::new("taskkill")
            .args(["/F", "/T", "/PID", &pid.to_string()])
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status();
    } else {
        let _ = Command::new("kill").args(["-9", &pid.to_string()]).status();
    }
}

#[test]
fn leaks_sees_a_child_left_behind() {
    let _guard = SERIAL.lock().unwrap_or_else(|e| e.into_inner());
    let tracker = Leaks::start();
    let mut child = spawn_sleep(60);
    let pid = child.id();
    std::thread::sleep(Duration::from_millis(150));
    let found = tracker.leftovers();
    let mine = found.iter().find(|p| p.pid == pid);
    assert!(mine.is_some(), "要报出自己留下的那个进程：{found:?}");
    let text = mine.unwrap().to_string();
    assert!(text.contains(&pid.to_string()), "报出编号：{text}");
    assert!(
        text.contains("sleep") || text.contains("ping") || text.contains("cmd"),
        "报出命令：{text}"
    );
    kill(pid);
    let _ = child.wait();

    if !windows() {
        let tracker = Leaks::start();
        let mut sh = Command::new("sh")
            .args(["-c", "sleep 60 &"])
            .spawn()
            .expect("spawn sh");
        let sh_status = sh.wait().expect("wait sh");
        assert!(sh_status.success(), "sh 自己已经退了");
        std::thread::sleep(Duration::from_millis(250));
        let found = tracker.leftovers();
        let grandchild = found
            .iter()
            .find(|p| p.command.contains("sleep 60"))
            .expect("隔着一层的 sleep 也要看见");
        assert!(grandchild.pid != sh.id(), "不是 sh 自己");
        let pid = grandchild.pid;
        kill(pid);
    }
}

#[test]
fn clean_tracker_reports_no_leftovers() {
    if !crate::alone() {
        return;
    }
    let _guard = SERIAL.lock().unwrap_or_else(|e| e.into_inner());
    let tracker = Leaks::start();
    std::thread::sleep(Duration::from_millis(100));
    let found = tracker.leftovers();
    assert!(found.is_empty(), "干净的测试不该报残留：{found:?}");
}

#[test]
fn leaks_ignores_other_processes() {
    let _guard = SERIAL.lock().unwrap_or_else(|e| e.into_inner());
    let mut other = spawn_sleep(60);
    let other_pid = other.id();
    std::thread::sleep(Duration::from_millis(100));
    let tracker = Leaks::start();
    let mut own = spawn_sleep(60);
    let own_pid = own.id();
    std::thread::sleep(Duration::from_millis(150));
    let found = tracker.leftovers();
    assert!(
        found.iter().any(|p| p.pid == own_pid),
        "只报自己留下的那个：{found:?}"
    );
    assert!(
        !found.iter().any(|p| p.pid == other_pid),
        "不报别处的进程：{found:?}"
    );
    let sleep_only = found
        .iter()
        .filter(|p| {
            p.command.contains("sleep") || p.command.contains("ping") || p.command.contains("cmd")
        })
        .count();
    assert!(sleep_only >= 1, "自己的 sleep 要在：{found:?}");
    kill(own_pid);
    kill(other_pid);
    let _ = own.wait();
    let _ = other.wait();
}

#[cfg(unix)]
#[test]
fn leaks_sees_orphan_in_a_new_process_group() {
    use std::io::Read;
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
