//! 性能报告（docs/04-spec/16-ci-and-gates.md#perf）：存储各操作、工具读大文件、exec 大输出的耗时随规模怎么变。
//! 日志直接用 `encode_line` 写文件造（每行一问一答两条，和驱动的批次差不多大），不走真会话。
//! `OA_PERF` 没设时每个测试立即通过；`quick` 是每个 PR 跑的档，`full` 是手动跑的档。
//! 比两组大小的（`store.list`）：两组先都写好，再轮流挨着量，量三轮取比值在中间的那轮；别先量完一组再写另一组，
//! 云端机器忽快忽慢，隔开量会把快慢算进比值。

use std::io::Write;
use std::path::{Path, PathBuf};
use std::sync::Arc;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use serde_json::json;

use agent_runtime::os;
use agent_runtime::testkit::{tool_ctx, MemEnv, MemStore};
use agent_runtime::{
    BlobMeta, Block, CallId, CancelSource, Env, Event, EventBody, ExecCommand, ExecSpec,
    OutputSink, SessionId, StopReason, Store, Tool, ToolOutcome,
};
use agent_std::env::local::LocalEnv;
use agent_std::store::jsonl::JsonlStore;
use agent_std::store::jsonl_line::{encode_line, log_file};
use agent_std::tools::read::ReadTool;

#[derive(Clone, Copy, PartialEq, Eq)]
enum Tier {
    Quick,
    Full,
}

fn tier() -> Tier {
    match std::env::var("OA_PERF").as_deref() {
        Ok("full") => Tier::Full,
        _ => Tier::Quick,
    }
}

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
    for seq in (2..=events as u64).step_by(2) {
        let line = encode_line(seq, &[inbound(seq), assistant(seq + 1)]);
        bytes += line.len() as u64;
        out.write_all(&line).expect("write");
    }
    out.flush().expect("flush");
    bytes
}

fn store_at(dir: &Path) -> JsonlStore {
    JsonlStore::new(dir.to_path_buf(), 16_777_216, 1_073_741_824)
}

#[tokio::test]
async fn store_list_vs_log_size() {
    if std::env::var_os("OA_PERF").is_none() {
        return;
    }
    let mut sets = Vec::new();
    for each in [10usize, 2000] {
        let temp = TempDir::new("list");
        let dir = os::real_path(&temp.path).expect("real path");
        let mut bytes = 0;
        for i in 0..100u64 {
            bytes += write_log(
                &dir,
                &SessionId(format!("s{i}")),
                each,
                1_700_000_000_000 + i,
            );
        }
        sets.push((each, temp, dir, bytes));
    }
    // 两组都写好了再量，轮流挨着量：机器忽快忽慢时两组一起变，不会只抬高一边。
    let mut rounds = Vec::new();
    for _ in 0..3 {
        let mut best = [Duration::MAX; 2];
        for _ in 0..3 {
            for (least, (_, _, dir, _)) in best.iter_mut().zip(&sets) {
                let store = store_at(dir);
                let t = Instant::now();
                let metas = store.list().await.expect("list");
                *least = (*least).min(t.elapsed());
                assert_eq!(metas.len(), 100);
                for i in 0..100u64 {
                    let id = format!("s{i}");
                    assert!(metas.iter().any(|meta| meta.id.0 == id), "missing {id}");
                }
            }
        }
        let bests = best.map(ms);
        rounds.push((bests[1] / bests[0], bests));
    }
    rounds.sort_by(|a, b| a.0.total_cmp(&b.0));
    let (_, bests) = rounds[1];
    for ((each, _, _, bytes), best_ms) in sets.iter().zip(bests) {
        println!(
            "PERF store.list sessions=100 events_each={each} total_mb={:.1} best_ms={best_ms:.1}",
            *bytes as f64 / 1e6,
        );
    }
    assert!(
        bests[1] / bests[0] < 3.0,
        "2000-event list {:.1} ms should stay under 3x 10-event list {:.1} ms",
        bests[1],
        bests[0]
    );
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
    assert_eq!(count, events + 1);
    let last = all.last().expect("events").seq;
    assert_eq!(last, events as u64 + 1);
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
    let after = store.read(&id, last + 1).await.expect("read appended");
    assert_eq!(after.len(), 1);
    assert_eq!(after[0].seq, last + 1);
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
async fn store_read_vs_log_length() {
    if std::env::var_os("OA_PERF").is_none() {
        return;
    }
    let sizes: &[usize] = match tier() {
        Tier::Quick => &[1_000, 10_000],
        Tier::Full => &[100_000],
    };
    for &events in sizes {
        read_case(events).await;
    }
}

#[tokio::test]
async fn store_append_latency() {
    if std::env::var_os("OA_PERF").is_none() {
        return;
    }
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
    let events = store.read(&id, 1).await.expect("read").len();
    assert_eq!(events, 601);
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
    if std::env::var_os("OA_PERF").is_none() {
        return;
    }
    let blobs: u32 = match tier() {
        Tier::Quick => 500,
        Tier::Full => 2000,
    };
    let mut rounds = Vec::new();
    for round in 0..3u32 {
        let temp = TempDir::new("blobs");
        let dir = os::real_path(&temp.path).expect("real path");
        let store = JsonlStore::new(dir.clone(), 1_048_576, 1u64 << 40);
        let id = SessionId(format!("s{}", round + 1));
        store.create(&id).await.expect("create");
        let mut lat = Vec::new();
        for i in 0..blobs {
            let data = format!("{i:08}").repeat(128);
            let meta = BlobMeta {
                media_type: "text/plain".to_string(),
            };
            let t = Instant::now();
            let blob = store
                .put_blob(&id, data.as_bytes(), meta)
                .await
                .expect("put_blob");
            lat.push(t.elapsed());
            assert_eq!(blob.len, data.len() as u64);
        }
        let stored = std::fs::read_dir(dir.join(format!("s{}.blobs", round + 1)))
            .expect("blob dir")
            .count();
        assert_eq!(stored, blobs as usize);
        let tail_start = lat.len() - 100;
        let first = avg_ms(&lat[..100]);
        let last = avg_ms(&lat[tail_start..]);
        let med_first = ms(pct(&mut lat[..100], 0.5));
        let med_last = ms(pct(&mut lat[tail_start..], 0.5));
        let total_s = lat.iter().sum::<Duration>().as_secs_f64();
        rounds.push((
            med_last / med_first,
            first,
            last,
            med_first,
            med_last,
            total_s,
        ));
    }
    rounds.sort_by(|a, b| a.0.total_cmp(&b.0));
    let (_, first, last, med_first, med_last, total_s) = rounds[1];
    println!(
        "PERF store.put_blob blobs={blobs} avg_first100_ms={first:.3} avg_last100_ms={last:.3} median_first100_ms={med_first:.3} median_last100_ms={med_last:.3} total_s={total_s:.2}",
    );
    assert!(
        med_last / med_first < 2.0,
        "last-100 median {med_last:.3} ms should stay under 2x first-100 median {med_first:.3} ms"
    );
}

#[tokio::test]
async fn tool_read_100mb() {
    if std::env::var_os("OA_PERF").is_none() {
        return;
    }
    if tier() != Tier::Full {
        return;
    }
    const SIZE: usize = 100 * 1024 * 1024;
    let env = Arc::new(MemEnv::new(PathBuf::from("/work")));
    let store = Arc::new(MemStore::new());
    let mut data = Vec::with_capacity(SIZE);
    data.extend_from_slice(b"first line\n");
    while data.len() < SIZE {
        data.extend_from_slice(b"a long line of text that fills the rest of the file 0123456789\n");
    }
    data.truncate(SIZE);
    env.insert_file("big.txt", data);
    let tool = ReadTool::new("desc".to_string(), 256 * 1024 * 1024);
    let ctx = tool_ctx(env, store);
    let t = Instant::now();
    let outcome = tool.run(ctx, json!({"path": "big.txt", "limit": 1})).await;
    let elapsed = t.elapsed();
    let ToolOutcome::Ok { content, .. } = outcome else {
        panic!("read failed: {outcome:?}");
    };
    let text = match content.first() {
        Some(Block::Text { text }) => text.clone(),
        _ => panic!("expected a text block"),
    };
    assert!(text.starts_with("first line\n\n["), "unexpected output");
    println!(
        "PERF tool.read_100mb ms={:.1} peak_rss_mb={}",
        ms(elapsed),
        peak_rss_mb()
    );
}

#[tokio::test]
async fn exec_output_1gb() {
    if std::env::var_os("OA_PERF").is_none() {
        return;
    }
    if tier() != Tier::Full {
        return;
    }
    const SIZE: u64 = 1_073_741_824;
    let temp = TempDir::new("exec");
    let root = os::real_path(&temp.path).expect("real path");
    let env = LocalEnv::new(root, Vec::new(), Vec::new(), None, 1_048_576, 1_048_576)
        .expect("create local env");
    let spec = ExecSpec {
        command: ExecCommand::Shell {
            command: format!("yes | head -c {SIZE}"),
        },
        cwd: None,
        pass_env: Vec::new(),
        timeout_ms: None,
        stdin: None,
    };
    let (sink, mut rx) = OutputSink::channel(64);
    let source = CancelSource::new();
    let drain = tokio::spawn(async move { while rx.recv().await.is_some() {} });
    let t = Instant::now();
    let status = env.exec(spec, sink, source.token()).await.expect("exec");
    let elapsed = t.elapsed();
    drain.await.expect("drain the output");
    assert_eq!(status.code, Some(0));
    assert_eq!(status.output.total_bytes, SIZE);
    println!("PERF exec.output_1gb ms={:.1}", ms(elapsed));
}

#[tokio::test]
async fn exec_output_1gb_notail() {
    if std::env::var_os("OA_PERF").is_none() {
        return;
    }
    if tier() != Tier::Full {
        return;
    }
    const SIZE: u64 = 1_073_741_824;
    let temp = TempDir::new("exec-notail");
    let root = os::real_path(&temp.path).expect("real path");
    let env =
        LocalEnv::new(root, Vec::new(), Vec::new(), None, 1_048_576, 0).expect("create local env");
    let spec = ExecSpec {
        command: ExecCommand::Shell {
            command: format!("yes | head -c {SIZE}"),
        },
        cwd: None,
        pass_env: Vec::new(),
        timeout_ms: None,
        stdin: None,
    };
    let (sink, mut rx) = OutputSink::channel(64);
    let source = CancelSource::new();
    let drain = tokio::spawn(async move { while rx.recv().await.is_some() {} });
    let t = Instant::now();
    let status = env.exec(spec, sink, source.token()).await.expect("exec");
    let elapsed = t.elapsed();
    drain.await.expect("drain the output");
    assert_eq!(status.code, Some(0));
    assert_eq!(status.output.total_bytes, SIZE);
    println!("PERF exec.output_1gb_notail ms={:.1}", ms(elapsed));
}
