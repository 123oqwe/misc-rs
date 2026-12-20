//! 性能探测（只在探测分支上跑，不合并）：存储各操作、命令行启动和列会话的耗时随规模怎么变。
//! 日志直接用 `encode_line` 写文件造（每行一问一答两条，和驱动的批次差不多大），不走真会话。

use std::io::Write;
use std::path::{Path, PathBuf};
use std::process::Command;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use serde_json::json;

use agent_runtime::os;
use agent_runtime::{BlobMeta, Block, CallId, Event, EventBody, SessionId, StopReason, Store};
use agent_std::store::jsonl::JsonlStore;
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
        let path = std::env::temp_dir().join(format!(
            "oa-perf-{label}-{}-{nanos}",
            std::process::id()
        ));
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

fn avg_ms(values: &[Duration]) -> f64 {
    ms(values.iter().sum::<Duration>() / values.len() as u32)
}

fn peak_rss_mb() -> String {
    std::fs::read_to_string("/proc/self/status")
        .ok()
        .and_then(|status| {
            status
                .lines()
                .find(|line| line.starts_with("VmHWM:"))
                .and_then(|line| line.split_whitespace().nth(1))
                .and_then(|kb| kb.parse::<f64>().ok())
        })
        .map_or_else(|| "n/a".to_string(), |kb| format!("{:.1}", kb / 1024.0))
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
    let mut seq: u64 = 2;
    while seq as usize <= events {
        let line = encode_line(seq, &[inbound(seq), assistant(seq + 1)]);
        bytes += line.len() as u64;
        out.write_all(&line).expect("write");
        seq += 2;
    }
    out.flush().expect("flush");
    bytes
}

fn store_at(dir: &Path) -> JsonlStore {
    JsonlStore::new(dir.to_path_buf(), 16_777_216, 1_073_741_824)
}

#[tokio::test]
async fn store_list_vs_log_size() {
    for each in [10usize, 2000] {
        let temp = TempDir::new("list");
        let dir = os::real_path(&temp.path).expect("real path");
        let mut bytes = 0;
        for i in 0..100u64 {
            bytes += write_log(&dir, &SessionId(format!("s{i}")), each, 1_700_000_000_000 + i);
        }
        let store = store_at(&dir);
        let mut best = Duration::MAX;
        for _ in 0..3 {
            let t = Instant::now();
            let metas = store.list().await.expect("list");
            best = best.min(t.elapsed());
            assert_eq!(metas.len(), 100);
        }
        println!(
            "PERF store.list sessions=100 events_each={each} total_mb={:.1} best_ms={:.1}",
            bytes as f64 / 1e6,
            ms(best)
        );
    }
}

async fn read_case(events: usize) {
    let temp = TempDir::new("read");
    let dir = os::real_path(&temp.path).expect("real path");
    let id = SessionId("s1".to_string());
    let bytes = write_log(&dir, &id, events, 1_700_000_000_000);
    let store = store_at(&dir);
    let t = Instant::now();
    let all = store.read(&id, 1).await.expect("read all");
    let read_all = t.elapsed();
    let count = all.len();
    let last = all.last().expect("events").seq;
    drop(all);
    let t = Instant::now();
    let tail = store.read(&id, last).await.expect("read tail");
    let read_tail = t.elapsed();
    assert_eq!(tail.len(), 1);
    let t = Instant::now();
    let guard = store.lock(&id).await.expect("lock");
    let lock = t.elapsed();
    let batch = [inbound(last + 1)];
    let t = Instant::now();
    store.append(&id, last, &batch).await.expect("append");
    let append = t.elapsed();
    drop(guard);
    println!(
        "PERF store.read events={count} file_mb={:.1} read_all_ms={:.1} read_tail_ms={:.1} lock_ms={:.1} append_ms={:.2} peak_rss_mb={}",
        bytes as f64 / 1e6,
        ms(read_all),
        ms(read_tail),
        ms(lock),
        ms(append),
        peak_rss_mb()
    );
}

#[tokio::test]
async fn store_read_1k() {
    read_case(1_000).await;
}

#[tokio::test]
async fn store_read_10k() {
    read_case(10_000).await;
}

#[tokio::test]
async fn store_read_100k() {
    read_case(100_000).await;
}

#[tokio::test]
async fn store_append_latency() {
    let temp = TempDir::new("append");
    let dir = os::real_path(&temp.path).expect("real path");
    let store = store_at(&dir);
    let id = SessionId("s1".to_string());
    store.create(&id).await.expect("create");
    let guard = store.lock(&id).await.expect("lock");
    store
        .append(&id, 0, &[started("s1", 1_700_000_000_000)])
        .await
        .expect("append started");
    let mut seq: u64 = 1;
    let mut lat = Vec::new();
    for _ in 0..300 {
        let batch = [inbound(seq + 1), assistant(seq + 2)];
        let t = Instant::now();
        store.append(&id, seq, &batch).await.expect("append");
        lat.push(t.elapsed());
        seq += 2;
    }
    drop(guard);
    let first = avg_ms(&lat[..100]);
    let last = avg_ms(&lat[200..]);
    println!(
        "PERF store.append batches=300 avg_first100_ms={first:.2} avg_last100_ms={last:.2} p50_ms={:.2} p99_ms={:.2} max_ms={:.2}",
        ms(pct(&mut lat, 0.5)),
        ms(pct(&mut lat, 0.99)),
        ms(pct(&mut lat, 1.0))
    );
}

#[tokio::test]
async fn store_put_blob_vs_count() {
    let temp = TempDir::new("blobs");
    let dir = os::real_path(&temp.path).expect("real path");
    let store = JsonlStore::new(dir.clone(), 1_048_576, 1u64 << 40);
    let id = SessionId("s1".to_string());
    store.create(&id).await.expect("create");
    let mut lat = Vec::new();
    for i in 0..2000u32 {
        let data = format!("{i:08}").repeat(128);
        let meta = BlobMeta {
            media_type: "text/plain".to_string(),
        };
        let t = Instant::now();
        store
            .put_blob(&id, data.as_bytes(), meta)
            .await
            .expect("put_blob");
        lat.push(t.elapsed());
    }
    println!(
        "PERF store.put_blob blobs=2000 avg_first100_ms={:.3} avg_last100_ms={:.3} total_s={:.2}",
        avg_ms(&lat[..100]),
        avg_ms(&lat[1900..]),
        lat.iter().sum::<Duration>().as_secs_f64()
    );
}

#[test]
fn cli_startup() {
    let temp = TempDir::new("startup");
    let home = temp.path.join("home");
    std::fs::create_dir_all(&home).expect("home");
    for args in [vec!["--version"], vec!["--help"]] {
        let mut lat = Vec::new();
        for _ in 0..30 {
            let t = Instant::now();
            let out = Command::new(BIN)
                .args(&args)
                .current_dir(&temp.path)
                .env("OPEN_AGENT_HOME", temp.path.join("oa"))
                .env("HOME", &home)
                .env("USERPROFILE", &home)
                .output()
                .expect("run openagent");
            lat.push(t.elapsed());
            assert!(out.status.success(), "{args:?}: {out:?}");
        }
        println!(
            "PERF cli.startup args={} p50_ms={:.2} p95_ms={:.2}",
            args.join(" "),
            ms(pct(&mut lat, 0.5)),
            ms(pct(&mut lat, 0.95))
        );
    }
    let size = std::fs::metadata(BIN).map(|m| m.len()).unwrap_or(0);
    println!("PERF cli.binary size_mb={:.1}", size as f64 / 1e6);
}

#[test]
fn cli_sessions_vs_log_size() {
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
            bytes += write_log(&sessions, &SessionId(format!("s{i}")), each, 1_700_000_000_000 + i);
        }
        let mut best = Duration::MAX;
        let mut code = None;
        let mut lines = 0;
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
            code = out.status.code();
            lines = String::from_utf8_lossy(&out.stdout).lines().count();
            if !out.status.success() {
                println!(
                    "PERF-NOTE sessions stderr: {}",
                    String::from_utf8_lossy(&out.stderr).lines().next().unwrap_or("")
                );
            }
        }
        println!(
            "PERF cli.sessions sessions=100 events_each={each} total_mb={:.1} best_ms={:.1} exit={code:?} stdout_lines={lines}",
            bytes as f64 / 1e6,
            ms(best)
        );
    }
}
