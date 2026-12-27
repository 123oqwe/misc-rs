//! 只许用 `core` 的计数探针 `probe.rs` 的用例。

#[allow(unused_imports)]
use crate::probe;

use std::panic::{catch_unwind, AssertUnwindSafe};

#[allow(dead_code)]
mod pure {
    pub fn next() -> u32 {
        hit!("next");
        1
    }

    pub fn swap() -> u32 {
        hit!("swap");
        2
    }

    pub fn plan() -> u32 {
        stub!("P15-F03")
    }

    pub fn swapped() -> u32 {
        9
    }
}

pub(crate) fn call_seam_from_other_file() {
    let _ = crate::seam::sync_seam(2);
}

fn wrap_a() -> u32 {
    agent_runtime::seen!(pure::next())
}

fn wrap_b() -> u32 {
    agent_runtime::seen!(pure::next())
}

#[test]
#[ignore]
fn probe_child() {
    assert_eq!(agent_runtime::seen!(pure::next()), 1);
    assert_eq!(agent_runtime::seen!(pure::next()), 1);
    let plan = catch_unwind(AssertUnwindSafe(|| agent_runtime::seen!(pure::plan())));
    assert!(plan.is_err(), "空函数要报 not built yet");
    assert_eq!(agent_runtime::seen!(pure::swapped()), 9);
}

#[test]
fn pure_crate_is_seen_without_touching_disk() {
    if !crate::alone() {
        return;
    }
    let dir = crate::temp_dir("probe");
    let output = crate::rerun("probe_tests::probe_child")
        .env("OA_SEAM_LOG", &dir)
        .env("NEXTEST_BINARY_ID", "probe")
        .env("NEXTEST_TEST_NAME", "pure_crate")
        .output()
        .expect("run child");
    assert!(
        output.status.success(),
        "child: {}",
        String::from_utf8_lossy(&output.stderr)
    );
    let log = dir.join("probe__pure_crate.log");
    let text = std::fs::read_to_string(&log).expect("probe log");
    let lines: Vec<&str> = text.lines().collect();
    let real: Vec<&str> = lines
        .iter()
        .copied()
        .filter(|l| l.starts_with("fn pure::next real "))
        .collect();
    assert_eq!(real.len(), 1, "同一处走两遍只记一行：{lines:?}");
    assert!(
        real[0].contains("tests/testkit/probe.rs:")
            || real[0].contains("tests\\testkit\\probe.rs:"),
        "带外面的文件和行号：{:?}",
        real[0]
    );
    assert!(
        lines.contains(&"stub P15-F03"),
        "碰到空函数记 stub：{lines:?}"
    );
    assert!(
        lines.contains(&"fn pure::swapped fake"),
        "没走到写 fake：{lines:?}"
    );

    let source = std::fs::read_to_string(
        std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("src/testkit/probe.rs"),
    )
    .expect("read probe.rs");
    assert!(!source.contains("std::"), "probe.rs 里没有 std::");
    assert!(
        !source.contains("SystemTime") && !source.contains("Instant"),
        "probe.rs 不看时间"
    );
    assert!(
        !source.contains("File::") && !source.contains("OpenOptions"),
        "probe.rs 不写文件"
    );

    let tmp = crate::temp_dir("probe-rustc");
    let probe_path = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("src/testkit/probe.rs");
    let main = tmp.join("main.rs");
    let source = format!(
        "#[macro_use]\n#[path = {:?}]\nmod probe;\nfn main() {{ let v: u32 = stub!(\"P15-F03\", 0); assert_eq!(v, 0); }}\n",
        probe_path.display().to_string()
    );
    std::fs::write(&main, source).unwrap();
    let bin = if std::env::consts::OS == "windows" {
        tmp.join("probe_check.exe")
    } else {
        tmp.join("probe_check")
    };
    let status = std::process::Command::new("rustc")
        .args(["--edition", "2021", "-O", "-o"])
        .arg(&bin)
        .arg(&main)
        .status()
        .expect("run rustc");
    assert!(status.success(), "rustc failed");
    let bytes = std::fs::read(&bin).unwrap();
    assert!(
        !bytes.windows(b"P15-F03".len()).any(|w| w == b"P15-F03"),
        "没开 testkit 的程序里搜不到 P15-F03"
    );
}

#[test]
#[ignore]
fn two_threads_child() {
    let a = std::thread::spawn(|| {
        for _ in 0..100 {
            assert_eq!(wrap_a(), 1);
        }
    });
    let b = std::thread::spawn(|| {
        for _ in 0..100 {
            assert_eq!(wrap_b(), 1);
        }
    });
    a.join().unwrap();
    b.join().unwrap();
}

#[test]
fn two_threads_do_not_steal_each_others_counts() {
    if !crate::alone() {
        return;
    }
    for round in 0..50 {
        let dir = crate::temp_dir(&format!("threads-{round}"));
        let output = crate::rerun("probe_tests::two_threads_child")
            .env("OA_SEAM_LOG", &dir)
            .env("NEXTEST_BINARY_ID", "probe")
            .env("NEXTEST_TEST_NAME", format!("threads_{round}"))
            .output()
            .expect("run child");
        assert!(
            output.status.success(),
            "round {round}: {}",
            String::from_utf8_lossy(&output.stderr)
        );
        let log = dir.join(format!("probe__threads_{round}.log"));
        let text = std::fs::read_to_string(&log).expect("log");
        let lines: Vec<&str> = text.lines().collect();
        let real = lines
            .iter()
            .filter(|l| l.starts_with("fn pure::next real "))
            .count();
        assert_eq!(real, 2, "两边都写 real：{lines:?}");
        assert!(
            !lines.iter().any(|l| l.contains(" fake")),
            "没有一次 fake：{lines:?}"
        );
    }
}
