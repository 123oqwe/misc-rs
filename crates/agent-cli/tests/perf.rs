//! 性能报告（docs/04-spec/16-ci-and-gates.md#perf）：`openagent --version`、`--help` 的启动耗时，
//! 二进制大小，`openagent sessions` 列 100 个会话的耗时。日志直接用 `encode_line` 写文件造。
//! `OA_PERF` 没设时每个测试立即通过；quick 和 full 两档的规模相同。

use std::io::Write;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use serde_json::json;

use agent_runtime::os;
use agent_runtime::{Block, CallId, Event, EventBody, SessionId, StopReason};
use agent_std::store::jsonl_line::{encode_line, log_file};

const BIN: &str = env!("CARGO_BIN_EXE_openagent");

struct TempDir {
    path: PathBuf,
}

impl TempDir {
    fn new(label: &str) -> TempDir {
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("clock")
            .as_nanos();
        let path =
            std::env::temp_dir().join(format!("oa-perf-{label}-{}-{nanos}", std::process::id()));
        std::fs::create_dir_all(&path).expect("create temp dir");
        TempDir { path }
    }
}

impl Drop for TempDir {
    fn drop(&mut self) {
        let _ = std::fs::remove_dir_all(&self.path);
    }
}

fn ms(d: Duration) -> f64 {
    d.as_secs_f64() * 1000.0
}

fn pct(values: &mut [Duration], p: f64) -> Duration {
    values.sort();
    values[((values.len() - 1) as f64 * p).round() as usize]
}

fn started(id: &str, at_ms: u64) -> Event {
    serde_json::from_str(&format!(
        r#"{{"v":1,"seq":1,"at_ms":{at_ms},"body":{{"type":"SessionStarted","session":"{id}","root":"/work","names":{{"model":"m","env":"local","compactor":"summary","tools":["read","edit"],"extensions":[],"profile":"default"}},"limits":{{"max_steps":2,"max_cost_micros":60}},"labels":[]}}}}"#
    ))
    .expect("parse started")
}

/// 用户的一条话，约 300 字节。
fn inbound(seq: u64) -> Event {
    let mut event: Event = serde_json::from_str(
        r#"{"v":1,"seq":2,"at_ms":1700000000001,"body":{"type":"Inbound","origin":{"type":"User"},"content":[{"type":"Text","text":"u"}],"labels":[]}}"#,
    )
    .expect("parse inbound");
    event.seq = seq;
    if let EventBody::Inbound { content, .. } = &mut event.body {
        content[0] = Block::Text {
            text: "please look at src/lib.rs and fix the failing test; ".repeat(6),
        };
    }
    event
}

/// 模型的一条回答：一段文字约 600 字节，一个工具调用约 300 字节。
fn assistant(seq: u64) -> Event {
    let mut event = inbound(seq);
    event.body = EventBody::AssistantMessage {
        content: vec![
            Block::Text {
                text: "I will read the file, then edit the function that fails. ".repeat(10),
            },
            Block::ToolCall {
                id: CallId(format!("c{seq}_0")),
                name: "edit".to_string(),
                args: json!({"path": "src/lib.rs", "old": "x".repeat(120), "new": "y".repeat(120)}),
                raw: None,
            },
        ],
        stop: StopReason::ToolUse,
        model: "m".to_string(),
        upto: seq - 1,
        labels: Default::default(),
    };
    event
}

/// 直接写一个约 `events` 条事件的日志（第一条 SessionStarted，之后每行一问一答两条），返回字节数。
fn write_log(dir: &Path, id: &SessionId, events: usize, at_ms: u64) -> u64 {
    let file = std::fs::File::create(log_file(dir, id)).expect("create log");
    let mut out = std::io::BufWriter::new(file);
    let first = encode_line(1, &[started(&id.0, at_ms)]);
    let mut bytes = first.len() as u64;
    out.write_all(&first).expect("write");
    for seq in (2..=events as u64).step_by(2) {
        let line = encode_line(seq, &[inbound(seq), assistant(seq + 1)]);
        bytes += line.len() as u64;
        out.write_all(&line).expect("write");
    }
    out.flush().expect("flush");
    bytes
}

#[test]
fn cli_startup() {
    if std::env::var_os("OA_PERF").is_none() {
        return;
    }
    let temp = TempDir::new("startup");
    let home = temp.path.join("home");
    std::fs::create_dir_all(&home).expect("home");
    for args in [["--version"], ["--help"]] {
        let mut lat = Vec::new();
        for _ in 0..30 {
            let t = Instant::now();
            let out = Command::new(BIN)
                .args(args)
                .current_dir(&temp.path)
                .env("OPEN_AGENT_HOME", temp.path.join("oa"))
                .env("HOME", &home)
                .env("USERPROFILE", &home)
                .output()
                .expect("run openagent");
            lat.push(t.elapsed());
            assert!(out.status.success(), "{args:?}: {out:?}");
            assert!(!out.stdout.is_empty(), "{args:?}: empty stdout");
        }
        println!(
            "PERF cli.startup args={} p50_ms={:.2} p95_ms={:.2}",
            args.join(" "),
            ms(pct(&mut lat, 0.5)),
            ms(pct(&mut lat, 0.95))
        );
    }
    let size = std::fs::metadata(BIN).expect("binary metadata").len();
    assert!(size > 0);
    println!("PERF cli.binary size_mb={:.1}", size as f64 / 1e6);
}

#[test]
fn cli_sessions_vs_log_size() {
    if std::env::var_os("OA_PERF").is_none() {
        return;
    }
    let mut bests = Vec::new();
    for each in [10usize, 2000] {
        let temp = TempDir::new("cli-sessions");
        let root = os::real_path(&temp.path).expect("real path");
        let oa = root.join("oa");
        let sessions = oa.join("sessions");
        std::fs::create_dir_all(&sessions).expect("sessions dir");
        let home = root.join("home");
        std::fs::create_dir_all(&home).expect("home");
        let mut bytes = 0;
        for i in 0..100u64 {
            bytes += write_log(
                &sessions,
                &SessionId(format!("s{i}")),
                each,
                1_700_000_000_000 + i,
            );
        }
        let mut best = Duration::MAX;
        for _ in 0..3 {
            let t = Instant::now();
            let out = Command::new(BIN)
                .arg("sessions")
                .current_dir(&root)
                .env("OPEN_AGENT_HOME", &oa)
                .env("HOME", &home)
                .env("USERPROFILE", &home)
                .output()
                .expect("run openagent sessions");
            best = best.min(t.elapsed());
            assert!(out.status.success(), "sessions failed: {out:?}");
            let stdout = String::from_utf8_lossy(&out.stdout);
            let lines: Vec<&str> = stdout.lines().collect();
            assert_eq!(lines.len(), 100);
            let mut listed: Vec<String> = lines
                .iter()
                .map(|line| line.split_whitespace().next().unwrap_or("").to_string())
                .collect();
            listed.sort();
            let mut expected: Vec<String> = (0..100u64).map(|i| format!("s{i}")).collect();
            expected.sort();
            assert_eq!(listed, expected);
        }
        let best_ms = ms(best);
        bests.push(best_ms);
        println!(
            "PERF cli.sessions sessions=100 events_each={each} total_mb={:.1} best_ms={best_ms:.1} exit=0 stdout_lines=100",
            bytes as f64 / 1e6,
        );
    }
    assert!(
        bests[1] / bests[0] < 3.0,
        "2000-event sessions {:.1} ms should stay under 3x 10-event sessions {:.1} ms",
        bests[1],
        bests[0]
    );
}
