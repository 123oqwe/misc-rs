//! 接缝、断电点、假时钟和接缝记录的用例。

use std::io;
use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};

use agent_runtime::seam::cut as cutmod;

agent_runtime::seam!(SYNC_SEAM: "testkit::seam::sync_seam", fn(i32) -> i32);

/// 两个调用方都调它；`via!` 记下调用它的文件和行号。
#[cfg_attr(feature = "testkit", track_caller)]
pub(crate) fn sync_seam(x: i32) -> i32 {
    agent_runtime::via!(SYNC_SEAM, x);
    x + 1
}

agent_runtime::seam!(STRING_SEAM: "testkit::seam::string_seam", fn(String) -> usize);

fn string_seam(value: String) -> usize {
    agent_runtime::via!(STRING_SEAM, value);
    value.len()
}

agent_runtime::seam!(OTHER_SEAM: "testkit::seam::other_seam", fn(i32) -> i32);

fn other_seam(x: i32) -> i32 {
    agent_runtime::via!(OTHER_SEAM, x);
    x * 2
}

agent_runtime::seam!(LOG_SEAM: "testkit::seam::logged", fn(i32) -> i32);

agent_runtime::seam!(ASYNC_SEAM: "testkit::seam::async_seam", async fn(i32) -> i32);

async fn async_seam(x: i32) -> i32 {
    agent_runtime::via_async!(ASYNC_SEAM, x);
    x + 1
}

#[cfg_attr(feature = "testkit", track_caller)]
fn logged(x: i32) -> i32 {
    agent_runtime::via!(LOG_SEAM, x);
    x + 1
}

async fn marked_async() -> i32 {
    agent_runtime::mark!("testkit::seam::marked_async", ?);
    3
}

fn stub_no_value() {
    agent_runtime::stub!("P15-R12");
}

fn stub_with_value() -> u32 {
    agent_runtime::stub!("P15-R17", 0)
}

fn reachable_point() -> io::Result<()> {
    agent_runtime::cut!("reachable.point");
    Ok(())
}

fn swap_file(path: &Path, tmp: &Path, new_value: &str) -> io::Result<()> {
    agent_runtime::cut!("blob.write.before");
    std::fs::write(tmp, new_value)?;
    agent_runtime::cut!("blob.write.after");
    agent_runtime::cut!("file.rename.before");
    std::fs::rename(tmp, path)?;
    agent_runtime::cut!("file.rename.after");
    Ok(())
}

fn rename_only(path: &Path, tmp: &Path, new_value: &str) -> io::Result<()> {
    std::fs::write(tmp, new_value)?;
    agent_runtime::cut!("file.rename.before");
    std::fs::rename(tmp, path)?;
    agent_runtime::cut!("file.rename.after");
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn seam_swaps_only_what_you_name() {
    if !crate::alone() {
        return;
    }
    SYNC_SEAM.set(|_| 7);
    assert_eq!(sync_seam(1), 7, "换了假的应当交回 7");
    assert_eq!(other_seam(2), 4, "没点名换的照走正文");
    SYNC_SEAM.clear();
    assert_eq!(sync_seam(1), 2, "撤掉假的以后走正文");
    SYNC_SEAM.set(|_| 7);
    let in_thread = std::thread::spawn(|| sync_seam(3)).join().unwrap();
    assert_eq!(in_thread, 7, "新线程里也是假的");
    let blocking = tokio::task::spawn_blocking(|| sync_seam(4)).await.unwrap();
    assert_eq!(blocking, 7, "spawn_blocking 里也是假的");
    SYNC_SEAM.clear();

    for helper in ["seam::no_nextest_set_panics", "seam::no_nextest_cut_panics"] {
        let output = crate::rerun(helper)
            .env_remove("NEXTEST")
            .output()
            .expect("rerun self");
        assert!(!output.status.success(), "{helper} 应当当场 panic");
        let stderr = String::from_utf8_lossy(&output.stderr);
        assert!(
            stderr.contains("fakes need cargo nextest"),
            "{helper} 的 panic 里要写 fakes need cargo nextest，实际：{stderr}"
        );
    }
}

#[test]
#[ignore]
fn no_nextest_set_panics() {
    SYNC_SEAM.set(|_| 7);
}

#[test]
#[ignore]
fn no_nextest_cut_panics() {
    cutmod::at("x", 1);
}

#[test]
fn cut_walks_every_point_in_turn() {
    if !crate::alone() {
        return;
    }
    let dir = crate::temp_dir("cut");
    let path = dir.join("target.txt");
    std::fs::write(&path, "old").unwrap();
    let before = cutmod::seen().len();
    swap_file(&path, &dir.join("a.tmp"), "new").unwrap();
    let seen = cutmod::seen();
    let dry: Vec<String> = seen[before..].to_vec();
    assert_eq!(
        dry,
        vec![
            "blob.write.before",
            "blob.write.after",
            "file.rename.before",
            "file.rename.after"
        ],
        "四个点按次序记下"
    );
    assert_eq!(std::fs::read_to_string(&path).unwrap(), "new");

    for (n, name) in dry.iter().enumerate() {
        std::fs::write(&path, "old").unwrap();
        cutmod::at(name, 1);
        let tmp = dir.join(format!("cut-{n}.tmp"));
        let result = swap_file(&path, &tmp, "new");
        let error = result.expect_err("断点要交回错误");
        assert!(
            error.to_string().contains("power cut"),
            "错误写 power cut：{error}"
        );
        let body = std::fs::read_to_string(&path).unwrap();
        assert!(
            body == "old" || body == "new",
            "文件只能是完整的 old 或 new：{body}"
        );
    }

    let thread_points = std::thread::spawn(|| {
        let dir = crate::temp_dir("cut-thread");
        let path = dir.join("target.txt");
        std::fs::write(&path, "old").unwrap();
        let before = cutmod::seen().len();
        swap_file(&path, &dir.join("dry.tmp"), "new").unwrap();
        let seen = cutmod::seen();
        let dry: Vec<String> = seen[before..].to_vec();
        let mut errors = 0;
        for (n, name) in dry.iter().enumerate() {
            std::fs::write(&path, "old").unwrap();
            cutmod::at(name, 1);
            let tmp = dir.join(format!("thread-{n}.tmp"));
            match swap_file(&path, &tmp, "new") {
                Ok(()) => {}
                Err(error) if error.to_string().contains("power cut") => errors += 1,
                Err(other) => panic!("错误不对：{other}"),
            }
        }
        (dry, errors)
    })
    .join()
    .unwrap();
    assert_eq!(thread_points.0, dry, "另一份记下的点一样");
    assert_eq!(thread_points.1, 4, "另一份断的次数一样");
}

#[test]
#[ignore]
fn cut_env_child() {
    let target = PathBuf::from(std::env::var_os("OA_TEST_TARGET").expect("OA_TEST_TARGET"));
    let tmp = PathBuf::from(std::env::var_os("OA_TEST_TMP").expect("OA_TEST_TMP"));
    rename_only(&target, &tmp, "first").expect("first rename");
    let _ = rename_only(&target, &tmp, "second");
}

#[test]
fn cut_from_the_environment_kills_the_process() {
    let dir = crate::temp_dir("cut-env");
    let target = dir.join("target.txt");
    let tmp = dir.join("tmp.txt");
    let log = dir.join("cut.log");
    std::fs::write(&target, "old").unwrap();
    let output = crate::rerun("seam::cut_env_child")
        .env("OA_CUT", "file.rename.before:2")
        .env("OA_CUT_LOG", &log)
        .env("OA_TEST_TARGET", &target)
        .env("OA_TEST_TMP", &tmp)
        .output()
        .expect("rerun self");
    assert!(!output.status.success(), "到点应当异常退出");
    assert_eq!(
        std::fs::read_to_string(&target).unwrap(),
        "first",
        "文件是第一次写的内容"
    );
    let text = std::fs::read_to_string(&log).expect("cut log");
    let lines: Vec<&str> = text.lines().collect();
    assert_eq!(lines.len(), 3, "正好 3 行：{lines:?}");
    assert_eq!(lines.last(), Some(&"file.rename.before"));
}

#[tokio::test]
#[ignore]
async fn clock_child() {
    let file = std::env::var("OA_CLOCK").expect("OA_CLOCK");
    let target: u64 = std::fs::read_to_string(&file)
        .unwrap()
        .trim()
        .parse()
        .unwrap();
    let target = target + 3_600_000;
    agent_runtime::seam::wait_until(&agent_runtime::SystemClock, target).await;
    println!("CLOCK {}", agent_runtime::seam::now_ms());
}

#[tokio::test]
#[ignore]
async fn clock_real_child() {
    let start = agent_runtime::seam::now_ms();
    let target = start + 50;
    agent_runtime::seam::wait_until(&agent_runtime::SystemClock, target).await;
    println!("REAL {}", agent_runtime::seam::now_ms());
}

#[test]
fn clock_file_moves_a_real_process() {
    use std::io::{BufRead, BufReader};
    use std::sync::mpsc;

    struct Reap(std::process::Child);
    impl Drop for Reap {
        fn drop(&mut self) {
            let _ = self.0.kill();
            let _ = self.0.wait();
        }
    }

    let dir = crate::temp_dir("clock");
    let clock = dir.join("clock.txt");
    std::fs::write(&clock, "1797948000000").unwrap();
    let child = crate::rerun("seam::clock_child")
        .env("OA_CLOCK", &clock)
        .stdout(std::process::Stdio::piped())
        .spawn()
        .expect("spawn child");
    let mut child = Reap(child);
    let stdout = child.0.stdout.take().unwrap();
    let (tx, rx) = mpsc::channel();
    std::thread::spawn(move || {
        for line in BufReader::new(stdout).lines() {
            let line = line.unwrap_or_default();
            if line.starts_with("CLOCK ") {
                let _ = tx.send(line);
            }
        }
    });

    let next_path = PathBuf::from(format!("{}.next", clock.display()));
    let deadline = Instant::now() + Duration::from_secs(5);
    let mut next_text = String::new();
    while Instant::now() < deadline {
        if let Ok(text) = std::fs::read_to_string(&next_path) {
            if text.trim() == "1797951600000" {
                next_text = text;
                break;
            }
        }
        std::thread::sleep(Duration::from_millis(20));
    }
    assert_eq!(next_text.trim(), "1797951600000", "睡下以前写 .next");
    let current = 1797948000000u64;
    for step in 1..=720u64 {
        let value = current + step * 5000;
        if step < 720 {
            std::fs::write(&clock, value.to_string()).unwrap();
        } else {
            std::thread::sleep(Duration::from_millis(150));
            assert!(rx.try_recv().is_err(), "加满以前一行都没有");
            std::fs::write(&clock, value.to_string()).unwrap();
        }
    }
    let line = rx
        .recv_timeout(Duration::from_secs(1))
        .expect("加满后 1 秒内打印");
    assert_eq!(line.trim(), "CLOCK 1797951600000");
    let status = child.0.wait().expect("wait child");
    assert!(status.success(), "child exit");

    let start = Instant::now();
    let real = crate::rerun("seam::clock_real_child")
        .env_remove("OA_CLOCK")
        .output()
        .expect("run real child");
    assert!(real.status.success(), "real child exit");
    assert!(start.elapsed() >= Duration::from_millis(45), "照真时间醒");
    let text = String::from_utf8_lossy(&real.stdout);
    let value: u64 = text
        .lines()
        .find_map(|line| line.strip_prefix("REAL "))
        .and_then(|rest| rest.trim().parse().ok())
        .unwrap_or(0);
    assert!(value > 1_000_000_000_000, "真时间毫秒");
}

#[test]
#[ignore]
fn file_ms_child() {
    let values: Vec<u64> = [400u64, 1500, 2000, 9000]
        .into_iter()
        .map(agent_runtime::seam::file_ms)
        .collect();
    let text: Vec<String> = values.iter().map(u64::to_string).collect();
    println!("FILE_MS {}", text.join(","));
}

#[test]
fn file_time_follows_the_moved_clock() {
    let dir = crate::temp_dir("file-ms");
    let clock = dir.join("clock.txt");
    std::fs::write(&clock, "3000").unwrap();
    std::fs::write(
        format!("{}.log", clock.display()),
        "1000 50000\n2000 90000\n3000 3690000\n",
    )
    .unwrap();
    let output = crate::rerun("seam::file_ms_child")
        .env("OA_CLOCK", &clock)
        .output()
        .expect("run child");
    assert!(output.status.success());
    let text = String::from_utf8_lossy(&output.stdout);
    assert!(
        text.contains("FILE_MS 49400,50000,90000,3690000"),
        "拨过的钟：{text}"
    );
    let plain = crate::rerun("seam::file_ms_child")
        .env_remove("OA_CLOCK")
        .output()
        .expect("run child");
    let text = String::from_utf8_lossy(&plain.stdout);
    assert!(
        text.contains("FILE_MS 400,1500,2000,9000"),
        "没给 OA_CLOCK 原样交回：{text}"
    );

    let source = std::fs::read_to_string(Path::new(env!("CARGO_MANIFEST_DIR")).join("src/seam.rs"))
        .expect("read seam.rs");
    let marker = source
        .find("mod testkit_impl")
        .expect("testkit_impl marker");
    for needle in ["\"OA_CLOCK\"", "\".log\"", "\"OA_SEAM_LOG\"", "\"OA_CUT\""] {
        let mut from = 0;
        while let Some(at) = source[from..].find(needle) {
            let offset = from + at;
            assert!(offset > marker, "{needle} 只在 testkit 特性的模块里出现");
            from = offset + needle.len();
        }
    }
}

#[tokio::test]
#[ignore]
async fn seam_log_child() {
    crate::seam::call_sync_from_seam();
    crate::probe_tests::call_seam_from_other_file();
    logged(1);
    marked_async().await;
    for _ in 0..2 {
        let _ = std::panic::catch_unwind(stub_no_value);
        assert_eq!(stub_with_value(), 0);
    }
    LOG_SEAM.set(|x| x + 100);
    assert_eq!(logged(1), 101);
    LOG_SEAM.clear();
    cutmod::at("unreachable.point", 1);
    cutmod::at("reachable.point", 1);
    let error = reachable_point().expect_err("断点要命中");
    assert!(error.to_string().contains("power cut"));
}

pub(crate) fn call_sync_from_seam() {
    let _ = sync_seam(1);
}

#[tokio::test]
async fn seam_log_names_the_real_caller() {
    if !crate::alone() {
        return;
    }
    let dir = crate::temp_dir("seam-log");
    let output = crate::rerun("seam::seam_log_child")
        .env("OA_SEAM_LOG", &dir)
        .env("NEXTEST_BINARY_ID", "joint::books")
        .env("NEXTEST_TEST_NAME", "agent-cli::bin/openagent")
        .output()
        .expect("run child");
    assert!(
        output.status.success(),
        "child: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    let log = dir.join("joint.books__agent-cli.bin.openagent.log");
    let text = std::fs::read_to_string(&log).expect("log file with sanitized name");
    let lines: Vec<&str> = text.lines().collect();
    let real: Vec<&str> = lines
        .iter()
        .copied()
        .filter(|l| l.starts_with("fn testkit::seam::sync_seam real "))
        .collect();
    assert_eq!(real.len(), 2, "两个文件各一行 real：{lines:?}");
    assert!(
        real.iter().all(|l| l.contains(".rs:")),
        "带文件和行号：{real:?}"
    );
    assert_ne!(
        real[0].rsplit(' ').next(),
        real[1].rsplit(' ').next(),
        "调用点不同"
    );
    assert!(
        lines
            .iter()
            .any(|l| l.starts_with("fn testkit::seam::marked_async real ?")),
        "异步一行 real ?：{lines:?}"
    );
    assert!(
        lines
            .iter()
            .any(|l| l.contains("fn testkit::seam::logged fake")),
        "换掉的一行 fake：{lines:?}"
    );
    assert_eq!(
        lines.iter().filter(|l| **l == "stub P15-R12").count(),
        1,
        "空函数各一行且去重"
    );
    assert_eq!(lines.iter().filter(|l| **l == "stub P15-R17").count(), 1);
    assert_eq!(
        lines
            .iter()
            .filter(|l| **l == "want reachable.point")
            .count(),
        1
    );
    assert_eq!(
        lines
            .iter()
            .filter(|l| **l == "want unreachable.point")
            .count(),
        1
    );
    assert_eq!(
        lines
            .iter()
            .filter(|l| **l == "cut reachable.point")
            .count(),
        1
    );
    assert!(!lines.contains(&"cut unreachable.point"));

    let dir2 = crate::temp_dir("seam-cut");
    let output = crate::rerun("seam::seam_log_child")
        .env("OA_SEAM_LOG", &dir2)
        .env("OA_CUT", "#99")
        .output()
        .expect("run child");
    assert!(
        output.status.success(),
        "child: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    let log2 = std::fs::read_dir(&dir2)
        .unwrap()
        .filter_map(|e| e.ok())
        .find(|e| e.path().extension().is_some_and(|x| x == "log"))
        .expect("log file")
        .path();
    let text2 = std::fs::read_to_string(log2).unwrap();
    assert!(
        !text2.lines().any(|l| l.starts_with("want ")),
        "OA_CUT=# 不记 want"
    );
    assert!(!text2.lines().any(|l| l.starts_with("cut ")), "#99 碰不到");
}

#[test]
fn via_checks_for_a_fake_before_passing_arguments() {
    if !crate::alone() {
        return;
    }
    assert_eq!(
        string_seam(String::from("abcd")),
        4,
        "没有假实现时 via! 之后还能用 String"
    );
    STRING_SEAM.set(|s| s.len() + 10);
    assert_eq!(string_seam(String::from("abcd")), 14, "有假实现时走假实现");
    STRING_SEAM.clear();
    assert_eq!(string_seam(String::from("abcd")), 4, "清掉假实现后照走正文");
}

#[tokio::test]
async fn async_seam_swaps_and_can_pause_on_a_gate() {
    if !crate::alone() {
        return;
    }
    let (tx, rx) = tokio::sync::oneshot::channel::<()>();
    let slot = std::sync::Arc::new(std::sync::Mutex::new(Some(rx)));
    ASYNC_SEAM.set(move |_| {
        let rx = slot.lock().unwrap().take().unwrap();
        Box::pin(async move {
            let _ = rx.await;
            7
        })
    });
    let handle = tokio::spawn(async_seam(1));
    tokio::time::sleep(Duration::from_millis(20)).await;
    assert!(!handle.is_finished(), "停在闸门上");
    let _ = tx.send(());
    assert_eq!(handle.await.unwrap(), 7);
    ASYNC_SEAM.clear();
    assert_eq!(async_seam(1).await, 2);
}

#[test]
fn cut_from_the_environment_logs_cut_line() {
    if !crate::alone() {
        return;
    }
    let dir = crate::temp_dir("cut-log");
    let output = crate::rerun("seam::seam_log_child")
        .env("OA_SEAM_LOG", &dir)
        .env("OA_CUT", "reachable.point:1")
        .output()
        .expect("rerun self");
    assert!(!output.status.success(), "到点应当异常退出");
    let log = std::fs::read_dir(&dir)
        .unwrap()
        .filter_map(|e| e.ok())
        .map(|e| e.path())
        .find(|p| p.extension().is_some_and(|x| x == "log"))
        .expect("seam log");
    let text = std::fs::read_to_string(log).unwrap();
    assert!(text.lines().any(|l| l == "want reachable.point"), "{text}");
    assert!(text.lines().any(|l| l == "cut reachable.point"), "{text}");
}

#[test]
fn seam_without_testkit_has_no_env_names() {
    let source = std::fs::read_to_string(Path::new(env!("CARGO_MANIFEST_DIR")).join("src/seam.rs"))
        .expect("read seam.rs");
    let marker = source
        .find("mod testkit_impl")
        .expect("testkit_impl marker");
    for needle in [
        "\"OA_SEAM_LOG\"",
        "\"OA_CUT\"",
        "\"OA_CUT_LOG\"",
        "\"OA_CLOCK\"",
    ] {
        let mut from = 0;
        while let Some(at) = source[from..].find(needle) {
            assert!(from + at > marker, "{needle} 在 testkit 模块外出现");
            from += at + needle.len();
        }
    }
}

async fn run_deadline_scenario(mode: &str) {
    let file = std::env::var("OA_CLOCK").expect("OA_CLOCK");
    let clock = PathBuf::from(&file);
    let now: u64 = std::fs::read_to_string(&clock)
        .unwrap()
        .trim()
        .parse()
        .unwrap();
    let next_path = PathBuf::from(format!("{}.next", clock.display()));
    let wait_next = |want: u64| {
        let next_path = next_path.clone();
        async move {
            let deadline = Instant::now() + Duration::from_secs(5);
            while Instant::now() < deadline {
                if let Ok(text) = std::fs::read_to_string(&next_path) {
                    if text.trim() == want.to_string() {
                        return true;
                    }
                }
                tokio::time::sleep(Duration::from_millis(10)).await;
            }
            false
        }
    };
    let registered = std::sync::Arc::new(std::sync::atomic::AtomicUsize::new(0));
    let wait = |target: u64| {
        let registered = registered.clone();
        async move {
            let mut fut = Box::pin(agent_runtime::seam::wait_until(
                &agent_runtime::SystemClock,
                target,
            ));
            let mut counted = false;
            std::future::poll_fn(|cx| {
                let poll = std::future::Future::poll(fut.as_mut(), cx);
                if !counted {
                    counted = true;
                    registered.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
                }
                poll
            })
            .await;
        }
    };
    let wait_two = || {
        let registered = registered.clone();
        async move {
            let deadline = Instant::now() + Duration::from_secs(5);
            while registered.load(std::sync::atomic::Ordering::SeqCst) < 2 {
                if Instant::now() >= deadline {
                    panic!("等：等两个等待者都登记进 wait_until，等满 5 秒还没齐");
                }
                tokio::time::sleep(Duration::from_millis(10)).await;
            }
        }
    };
    match mode {
        "same_cancel_one" => {
            let target = now + 1000;
            let h1 = tokio::spawn(wait(target));
            let h2 = tokio::spawn(wait(target));
            wait_two().await;
            assert!(
                wait_next(target).await,
                "等：等后台把 .next 写出来，两个等同一刻时 .next 要写那一刻"
            );
            h1.abort();
            let _ = h1.await;
            let text = std::fs::read_to_string(&next_path).expect("取消一个以后 .next 还在");
            assert_eq!(
                text.trim(),
                target.to_string(),
                "取消一个以后 .next 仍是那一刻"
            );
            std::fs::write(&clock, target.to_string()).unwrap();
            tokio::time::timeout(Duration::from_secs(5), h2)
                .await
                .expect("另一个等待者要醒")
                .expect("join");
        }
        "same_cancel_both" => {
            let target = now + 1000;
            let h1 = tokio::spawn(wait(target));
            let h2 = tokio::spawn(wait(target));
            wait_two().await;
            assert!(
                wait_next(target).await,
                "等：等后台把 .next 写出来，两个等同一刻时 .next 要写那一刻"
            );
            h1.abort();
            let _ = h1.await;
            h2.abort();
            let _ = h2.await;
            assert!(!next_path.exists(), "两个都取消以后 .next 要没了");
        }
        "different_cancel_early" => {
            let early = now + 1000;
            let late = now + 2000;
            let h1 = tokio::spawn(wait(early));
            let h2 = tokio::spawn(wait(late));
            wait_two().await;
            assert!(
                wait_next(early).await,
                "等：等后台把 .next 写出来，先写最早的那一刻"
            );
            h1.abort();
            let _ = h1.await;
            let text = std::fs::read_to_string(&next_path).expect("留下晚的那一刻");
            assert_eq!(
                text.trim(),
                late.to_string(),
                "取消早的以后 .next 是晚的那个"
            );
            h2.abort();
            let _ = h2.await;
        }
        other => panic!("unknown mode {other}"),
    }
}

fn run_deadline_child(test_name: &str, mode: &str) {
    let dir = crate::temp_dir("deadline");
    let clock = dir.join("clock.txt");
    std::fs::write(&clock, "1797948000000").unwrap();
    let exe = std::env::current_exe().expect("current_exe");
    let output = std::process::Command::new(exe)
        .args(["--exact", &format!("seam::{test_name}"), "--nocapture"])
        .env("OA_CLOCK", &clock)
        .env("OA_WAIT_MODE", mode)
        .output()
        .expect("rerun self");
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
}

#[tokio::test]
async fn same_deadline_cancel_one_keeps_next() {
    if std::env::var("OA_WAIT_MODE").ok().as_deref() == Some("same_cancel_one") {
        run_deadline_scenario("same_cancel_one").await;
        return;
    }
    run_deadline_child("same_deadline_cancel_one_keeps_next", "same_cancel_one");
}

#[tokio::test]
async fn cancelling_both_removes_next() {
    if std::env::var("OA_WAIT_MODE").ok().as_deref() == Some("same_cancel_both") {
        run_deadline_scenario("same_cancel_both").await;
        return;
    }
    run_deadline_child("cancelling_both_removes_next", "same_cancel_both");
}

#[tokio::test]
async fn different_deadlines_cancel_early_keeps_late() {
    if std::env::var("OA_WAIT_MODE").ok().as_deref() == Some("different_cancel_early") {
        run_deadline_scenario("different_cancel_early").await;
        return;
    }
    run_deadline_child(
        "different_deadlines_cancel_early_keeps_late",
        "different_cancel_early",
    );
}
