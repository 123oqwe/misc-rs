//! 性能报告（docs/04-spec/16-ci-and-gates.md#perf）：驱动每轮耗时、流式增量、并行派发、
//! 大工具结果、多会话、取消、扩展钩子。全用内存里的假件；`OA_PERF` 没设时每个测试立即通过。

use std::collections::{BTreeMap, VecDeque};
use std::path::PathBuf;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

use async_trait::async_trait;
use serde_json::json;

use agent_kernel::{evolve, State};
use agent_runtime::testkit::{
    effect_ctx, emitter, spawn_session, take_copy_stats, FakeAction, FakeClock, FakeInspect,
    FakeProvider, FakeReply, FakeRun, FakeTool, FixtureExt, FixturePlan, MemEnv, MemStore,
};
use agent_runtime::{
    Block, CallId, CallInfo, CancelMode, CancelToken, Clock, Concurrency, EffectClass, EffectCtx,
    Event, EventBody, ExtSlot, Extension, FailClass, InboundDraft, Json, Labels, ModelDelta,
    ModelError, ModelRequest, ModelResponse, Names, Origin, Provider, Seq, Session, SessionId,
    Status, StopCause, StopReason, Store, ToolOutcome, ToolSlot, Update, UpdateStream, Usage,
    WriterLock, LOG_VERSION,
};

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

fn s1() -> SessionId {
    SessionId("s1".to_string())
}

fn fake_usage() -> Usage {
    Usage {
        model: "fake".to_string(),
        served_by: "fake".to_string(),
        input_tokens: 0,
        output_tokens: 0,
        cache_read: 0,
        cache_write: 0,
        context_used: 0,
        context_window: 0,
        cost_micros: 0,
        call: None,
    }
}

fn respond(text: &str) -> ModelResponse {
    ModelResponse {
        content: vec![Block::Text {
            text: text.to_string(),
        }],
        stop: StopReason::EndTurn,
        served_by: "fake".to_string(),
        usage: fake_usage(),
    }
}

fn respond_tool(id: &str, name: &str, args: Json) -> ModelResponse {
    ModelResponse {
        content: vec![Block::ToolCall {
            id: CallId(id.to_string()),
            name: name.to_string(),
            args,
            raw: None,
        }],
        stop: StopReason::ToolUse,
        served_by: "fake".to_string(),
        usage: fake_usage(),
    }
}

fn started_event(id: &str, seq: Seq) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1000,
        body: EventBody::SessionStarted {
            session: SessionId(id.to_string()),
            root: "/w".to_string(),
            names: Names::default(),
            limits: Default::default(),
            labels: Labels::new(),
        },
    }
}

fn user_msg(text: &str) -> InboundDraft {
    InboundDraft {
        origin: Origin::User,
        content: vec![Block::Text {
            text: text.to_string(),
        }],
        labels: Labels::new(),
    }
}

fn ms(d: Duration) -> f64 {
    d.as_secs_f64() * 1000.0
}

fn pct(values: &mut [Duration], p: f64) -> Duration {
    values.sort();
    values[((values.len() - 1) as f64 * p).round() as usize]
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

async fn setup(id: SessionId) -> (Arc<MemStore>, WriterLock, Arc<dyn Clock>, EffectCtx) {
    let store = Arc::new(MemStore::new());
    store.create(&id).await.unwrap();
    let lock = store.lock(&id).await.unwrap();
    let clock = Arc::new(FakeClock::new(1000));
    let mut ctx = effect_ctx(Arc::new(MemEnv::new(PathBuf::from("/w"))), store.clone());
    ctx.session = id;
    (store, lock, clock, ctx)
}

/// 照脚本回答，不记请求：跑几千轮时量不到假 Provider 自己的开销。
struct ScriptProvider {
    script: Mutex<VecDeque<ModelResponse>>,
}

impl ScriptProvider {
    fn new(script: Vec<ModelResponse>) -> ScriptProvider {
        ScriptProvider {
            script: Mutex::new(script.into()),
        }
    }

    fn remaining(&self) -> usize {
        self.script.lock().expect("script lock").len()
    }
}

#[async_trait]
impl Provider for ScriptProvider {
    async fn stream(
        &self,
        req: ModelRequest,
        _cancel: CancelToken,
    ) -> Result<ModelResponse, ModelError> {
        drop(req);
        self.script
            .lock()
            .expect("script lock")
            .pop_front()
            .ok_or(ModelError {
                class: FailClass::Transient,
                message: "script exhausted".to_string(),
                usage: None,
            })
    }
}

async fn wait_settled(session: &Session, stream: &mut UpdateStream, accept: Seq) -> Status {
    let mut seen: Seq = stream.head();
    loop {
        match tokio::time::timeout(Duration::from_secs(120), stream.next())
            .await
            .expect("stream read timed out")
        {
            Some(Ok(Update::Event { event })) => {
                if event.seq > seen {
                    seen = event.seq;
                }
            }
            Some(Ok(Update::Settled { status })) => {
                if seen >= accept {
                    return status;
                }
            }
            Some(Ok(Update::Lagged { resume_from })) => {
                *stream = session.subscribe(resume_from);
                if stream.head() > seen {
                    seen = stream.head();
                }
                if let Some(status) = stream.settled() {
                    return status.clone();
                }
            }
            Some(Ok(_)) => {}
            Some(Err(error)) => panic!("stream error: {error:?}"),
            None => panic!("stream ended before settled"),
        }
    }
}

fn last_assistant_text(events: &[Event]) -> Option<String> {
    let mut out = None;
    for event in events {
        if let EventBody::AssistantMessage { content, .. } = &event.body {
            let mut text = String::new();
            for block in content {
                if let Block::Text { text: part } = block {
                    text.push_str(part);
                }
            }
            out = Some(text);
        }
    }
    out
}

fn assert_seq_order(events: &[Event]) {
    let seqs: Vec<Seq> = events.iter().map(|event| event.seq).collect();
    let expected: Vec<Seq> = (1..=events.len() as u64).collect();
    assert_eq!(seqs, expected, "event seq order");
}

fn synthetic_log(events: usize) -> Vec<Event> {
    assert!(
        events >= 1 && (events - 1).is_multiple_of(3),
        "events must be 1+3k"
    );
    let mut log = vec![started_event("s1", 1)];
    let mut seq: Seq = 2;
    while log.len() < events {
        log.push(Event {
            v: LOG_VERSION,
            seq,
            at_ms: 1000,
            body: EventBody::Inbound {
                origin: Origin::User,
                content: vec![Block::Text {
                    text: "go on".to_string(),
                }],
                labels: Labels::new(),
                request_id: None,
            },
        });
        seq += 1;
        log.push(Event {
            v: LOG_VERSION,
            seq,
            at_ms: 1000,
            body: EventBody::AssistantMessage {
                content: vec![Block::Text {
                    text: "ok".to_string(),
                }],
                stop: StopReason::EndTurn,
                model: "fake".to_string(),
                upto: seq - 1,
                labels: Labels::new(),
            },
        });
        seq += 1;
        log.push(Event {
            v: LOG_VERSION,
            seq,
            at_ms: 1000,
            body: EventBody::Usage(fake_usage()),
        });
        seq += 1;
    }
    log
}

fn tool_slot(tool: Arc<FakeTool>) -> ToolSlot {
    let (emit, _log) = emitter();
    ToolSlot { tool, emit }
}

fn shared_tool(name: &str, script: Vec<FakeRun>) -> Arc<FakeTool> {
    Arc::new(FakeTool::new(
        name,
        json!({}),
        FakeInspect::Info(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: Vec::new(),
            summary: name.to_string(),
        }),
        script,
    ))
}

async fn ctx_with_log(
    log: Vec<Event>,
    provider: Arc<dyn Provider>,
) -> (Arc<MemStore>, WriterLock, Arc<dyn Clock>, EffectCtx) {
    let state = log.iter().fold(State::new(), evolve);
    let store = Arc::new(MemStore::new());
    let id = s1();
    store.create(&id).await.unwrap();
    store.append(&id, 0, &log).await.unwrap();
    let lock = store.lock(&id).await.unwrap();
    let clock = Arc::new(FakeClock::new(1000));
    let mut ctx = effect_ctx(Arc::new(MemEnv::new(PathBuf::from("/w"))), store.clone());
    ctx.session = id;
    ctx.log = Arc::new(log);
    ctx.state = Arc::new(state);
    ctx.provider = provider;
    (store, lock, clock, ctx)
}

struct NoopExt;

#[async_trait]
impl Extension for NoopExt {
    fn name(&self) -> &str {
        "noop"
    }
}

fn ok_run(text: &str) -> FakeRun {
    FakeRun {
        progress: vec![],
        usage: None,
        action: FakeAction::Return {
            outcome: ToolOutcome::Ok {
                content: vec![Block::Text {
                    text: text.to_string(),
                }],
                labels: Labels::new(),
            },
        },
    }
}

#[tokio::test]
async fn driver_turn_vs_history() {
    if std::env::var_os("OA_PERF").is_none() {
        return;
    }
    let (turns, windows): (usize, &[usize]) = match tier() {
        Tier::Quick => (2000, &[300, 1000, 2000]),
        Tier::Full => (4000, &[300, 1000, 2000, 4000]),
    };
    let (store, lock, clock, mut ctx) = setup(s1()).await;
    ctx.provider = Arc::new(ScriptProvider::new(
        (0..turns).map(|_| respond("ok")).collect(),
    ));
    let session = spawn_session(ctx, lock, Some(started_event("s1", 1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    let mut per_turn = Vec::with_capacity(turns);
    let start = Instant::now();
    for _ in 0..turns {
        let t = Instant::now();
        let accept = session
            .send(user_msg("please continue with the next step"), None)
            .await
            .unwrap();
        let status = wait_settled(&session, &mut stream, accept).await;
        assert_eq!(status, Status::Idle);
        per_turn.push(t.elapsed());
    }
    let total = start.elapsed();
    let events = store.read(&s1(), 1).await.unwrap();
    assert_seq_order(&events);
    assert_eq!(events.len(), 1 + 3 * turns);
    assert_eq!(last_assistant_text(&events).as_deref(), Some("ok"));
    let mut avgs: Vec<(usize, f64)> = Vec::new();
    for &end in windows {
        let window = &per_turn[end - 100..end];
        let avg = window.iter().sum::<Duration>() / 100;
        println!(
            "PERF driver.turn history_turns={} avg_turn_ms={:.3}",
            end - 100,
            ms(avg)
        );
        avgs.push((end - 100, ms(avg)));
    }
    println!(
        "PERF driver.turns turns={turns} events={} total_s={:.2} peak_rss_mb={}",
        events.len(),
        total.as_secs_f64(),
        peak_rss_mb()
    );
    let avg_200 = match avgs.iter().find(|(history, _)| *history == 200) {
        Some((_, avg)) => *avg,
        None => panic!("missing PERF driver.turn history_turns=200"),
    };
    let avg_1900 = match avgs.iter().find(|(history, _)| *history == 1900) {
        Some((_, avg)) => *avg,
        None => panic!("missing PERF driver.turn history_turns=1900"),
    };
    let ratio = avg_1900 / avg_200;
    assert!(
        ratio < 20.0,
        "ratio 1900/200 = {ratio:.1} >= 20 (avg_turn_ms 200 turns = {avg_200:.3}, 1900 turns = {avg_1900:.3})"
    );
}

#[tokio::test]
async fn driver_streaming_deltas() {
    if std::env::var_os("OA_PERF").is_none() {
        return;
    }
    let deltas_count: usize = match tier() {
        Tier::Quick => 1_000,
        Tier::Full => 50_000,
    };
    let (store, lock, clock, mut ctx) = setup(s1()).await;
    let deltas: Vec<ModelDelta> = (0..deltas_count)
        .map(|i| ModelDelta::Text {
            text: format!("tok{i} "),
        })
        .collect();
    let full: String = (0..deltas_count).map(|i| format!("tok{i} ")).collect();
    let reply = FakeReply::Respond {
        deltas,
        response: respond(&full),
    };
    ctx.provider = Arc::new(FakeProvider::new(vec![reply]));
    let session = spawn_session(ctx, lock, Some(started_event("s1", 1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    let t = Instant::now();
    let accept = session.send(user_msg("hi"), None).await.unwrap();
    let status = wait_settled(&session, &mut stream, accept).await;
    assert_eq!(status, Status::Idle);
    let elapsed = t.elapsed();
    let events = store.read(&s1(), 1).await.unwrap();
    assert_seq_order(&events);
    assert_eq!(events.len(), 4);
    assert_eq!(last_assistant_text(&events).as_deref(), Some(full.as_str()));
    println!(
        "PERF driver.stream deltas={deltas_count} total_ms={:.1} us_per_delta={:.2} peak_rss_mb={}",
        ms(elapsed),
        elapsed.as_secs_f64() * 1e6 / deltas_count as f64,
        peak_rss_mb()
    );
}

#[tokio::test]
async fn driver_dispatch() {
    if std::env::var_os("OA_PERF").is_none() {
        return;
    }
    let sizes: &[usize] = match tier() {
        Tier::Quick => &[1_000, 10_000],
        Tier::Full => &[1_000, 10_000, 100_000],
    };
    for &log_events in sizes {
        let log = synthetic_log(log_events);
        let calls: Vec<Block> = (0..8)
            .map(|i| Block::ToolCall {
                id: CallId(format!("c{i}_0")),
                name: "t".to_string(),
                args: json!({}),
                raw: None,
            })
            .collect();
        let mut tool_call = respond("done");
        tool_call.content = calls;
        tool_call.stop = StopReason::ToolUse;
        let provider = Arc::new(ScriptProvider::new(vec![tool_call, respond("done")]));
        let tool = shared_tool("t", (0..8).map(|_| ok_run("ok")).collect());
        let (store, lock, clock, mut ctx) = ctx_with_log(log, provider.clone()).await;
        ctx.tools = Arc::new(BTreeMap::from([("t".to_string(), tool_slot(tool.clone()))]));
        let session = spawn_session(ctx, lock, None, vec![], clock).await.unwrap();
        let mut stream = session.subscribe(log_events as u64 + 1);
        let _ = take_copy_stats();
        let t = Instant::now();
        let accept = session.send(user_msg("go"), None).await.unwrap();
        let status = wait_settled(&session, &mut stream, accept).await;
        assert_eq!(status, Status::Idle);
        let elapsed = t.elapsed();
        let events = store.read(&s1(), 1).await.unwrap();
        assert_seq_order(&events);
        assert_eq!(last_assistant_text(&events).as_deref(), Some("done"));
        let started = events
            .iter()
            .filter(|e| matches!(e.body, EventBody::ToolStarted { .. }))
            .count();
        let results = events
            .iter()
            .filter(|e| matches!(e.body, EventBody::ToolResult { .. }))
            .count();
        assert_eq!(started, 8);
        assert_eq!(results, 8);
        assert_eq!(tool.runs().len(), 8);
        assert_eq!(provider.remaining(), 0);
        assert_eq!(events.len(), log_events + 21);
        let last = events.len();
        assert!(matches!(
            events[last - 2].body,
            EventBody::AssistantMessage { .. }
        ));
        assert!(matches!(events[last - 1].body, EventBody::Usage(_)));
        println!(
            "PERF driver.dispatch log_events={log_events} calls=8 ms={:.1}",
            ms(elapsed)
        );
        let stats = take_copy_stats();
        let waves = stats.waves.max(1) as f64;
        let copies = stats.dispatch_copies + stats.publish_copies;
        let bytes = stats.dispatch_bytes + stats.publish_bytes;
        let copies_per_wave = copies as f64 / waves;
        println!(
            "PERF driver.dispatch_copy log_events={log_events} waves={} copies_per_wave={copies_per_wave:.2} copy_bytes_per_wave={:.0} copy_ms_per_wave={:.3}",
            stats.waves,
            bytes as f64 / waves,
            stats.dispatch_nanos as f64 / 1e6 / waves
        );
        assert!(
            copies_per_wave <= 1.0,
            "copies_per_wave = {copies_per_wave:.2} > 1 at log_events = {log_events}"
        );
    }
}

#[tokio::test]
async fn driver_big_result() {
    if std::env::var_os("OA_PERF").is_none() {
        return;
    }
    let calls: usize = match tier() {
        Tier::Quick => 1,
        Tier::Full => 100,
    };
    const LOG_EVENTS: usize = 10_000;
    let log = synthetic_log(LOG_EVENTS);
    let big = "x".repeat(1_048_576);
    let script: Vec<ModelResponse> = (0..calls)
        .flat_map(|i| {
            [
                respond_tool(&format!("big{i}"), "big", json!({"path": "x"})),
                respond("done"),
            ]
        })
        .collect();
    let provider = Arc::new(ScriptProvider::new(script));
    let tool = shared_tool("big", (0..calls).map(|_| ok_run(&big)).collect());
    let (store, lock, clock, mut ctx) = ctx_with_log(log, provider.clone()).await;
    ctx.tools = Arc::new(BTreeMap::from([(
        "big".to_string(),
        tool_slot(tool.clone()),
    )]));
    let session = spawn_session(ctx, lock, None, vec![], clock).await.unwrap();
    let mut stream = session.subscribe(LOG_EVENTS as u64 + 1);
    let mut lat = Vec::with_capacity(calls);
    for _ in 0..calls {
        let t = Instant::now();
        let accept = session.send(user_msg("go"), None).await.unwrap();
        let status = wait_settled(&session, &mut stream, accept).await;
        assert_eq!(status, Status::Idle);
        lat.push(t.elapsed());
    }
    let events = store.read(&s1(), 1).await.unwrap();
    assert_seq_order(&events);
    assert_eq!(last_assistant_text(&events).as_deref(), Some("done"));
    assert_eq!(tool.runs().len(), calls);
    assert_eq!(provider.remaining(), 0);
    assert_eq!(events.len(), LOG_EVENTS + 7 * calls);
    let last = events.len();
    assert!(matches!(
        events[last - 2].body,
        EventBody::AssistantMessage { .. }
    ));
    assert!(matches!(events[last - 1].body, EventBody::Usage(_)));
    let avg = lat.iter().sum::<Duration>() / lat.len() as u32;
    let max = lat.iter().max().copied().unwrap_or_default();
    println!(
        "PERF driver.big_result calls={calls} avg_ms={:.1} max_ms={:.1} peak_rss_mb={}",
        ms(avg),
        ms(max),
        peak_rss_mb()
    );
}

#[tokio::test]
async fn driver_sessions() {
    if std::env::var_os("OA_PERF").is_none() {
        return;
    }
    let counts: &[usize] = match tier() {
        Tier::Quick => &[1, 8],
        Tier::Full => &[1, 8, 32],
    };
    const TURNS: usize = 50;
    for &sessions in counts {
        let mut prepared = Vec::new();
        for i in 0..sessions {
            let id = SessionId(format!("s{i}"));
            let (store, lock, clock, mut ctx) = setup(id.clone()).await;
            ctx.provider = Arc::new(ScriptProvider::new(
                (0..TURNS).map(|_| respond("ok")).collect(),
            ));
            let started = started_event(&id.0, 1);
            let session = spawn_session(ctx, lock, Some(started), vec![], clock)
                .await
                .unwrap();
            let stream = session.subscribe(1);
            prepared.push((session, stream, store, id));
        }
        let barrier = Arc::new(tokio::sync::Barrier::new(sessions));
        let start = Instant::now();
        let mut handles = Vec::new();
        for (session, mut stream, store, id) in prepared {
            let barrier = barrier.clone();
            handles.push(tokio::spawn(async move {
                barrier.wait().await;
                let mut lat = Vec::with_capacity(TURNS);
                for _ in 0..TURNS {
                    let t = Instant::now();
                    let accept = session.send(user_msg("go"), None).await.unwrap();
                    let status = wait_settled(&session, &mut stream, accept).await;
                    assert_eq!(status, Status::Idle);
                    lat.push(t.elapsed());
                }
                let events = store.read(&id, 1).await.unwrap();
                assert_seq_order(&events);
                assert_eq!(events.len(), 1 + 3 * TURNS);
                assert_eq!(last_assistant_text(&events).as_deref(), Some("ok"));
                lat
            }));
        }
        let mut all = Vec::new();
        for handle in handles {
            all.extend(handle.await.expect("session task"));
        }
        let total = start.elapsed();
        let p95 = pct(&mut all, 0.95);
        println!(
            "PERF driver.sessions sessions={sessions} turns={TURNS} total_s={:.2} p95_turn_ms={:.2}",
            total.as_secs_f64(),
            ms(p95)
        );
    }
}

#[tokio::test]
async fn driver_cancel() {
    if std::env::var_os("OA_PERF").is_none() {
        return;
    }
    let runs: usize = match tier() {
        Tier::Quick => 1,
        Tier::Full => 20,
    };
    let mut lat = Vec::new();
    for _ in 0..runs {
        let (store, lock, clock, mut ctx) = setup(s1()).await;
        let provider = Arc::new(ScriptProvider::new(vec![respond_tool(
            "c1_0",
            "slow",
            json!({}),
        )]));
        let tool = shared_tool(
            "slow",
            vec![FakeRun {
                progress: vec![],
                usage: None,
                action: FakeAction::UntilCancelled {
                    outcome: ToolOutcome::Ok {
                        content: vec![Block::Text {
                            text: "stopped".to_string(),
                        }],
                        labels: Labels::new(),
                    },
                },
            }],
        );
        ctx.provider = provider;
        ctx.tools = Arc::new(BTreeMap::from([(
            "slow".to_string(),
            tool_slot(tool.clone()),
        )]));
        let session = spawn_session(ctx, lock, Some(started_event("s1", 1)), vec![], clock)
            .await
            .unwrap();
        let mut stream = session.subscribe(1);
        let accept = session.send(user_msg("go"), None).await.unwrap();
        for _ in 0..100_000 {
            if !tool.runs().is_empty() {
                break;
            }
            tokio::task::yield_now().await;
        }
        assert_eq!(tool.runs().len(), 1, "the tool should have started");
        let t = Instant::now();
        let accept_cancel = session.cancel(CancelMode::Now).await.unwrap();
        let status = wait_settled(&session, &mut stream, accept_cancel).await;
        lat.push(t.elapsed());
        assert!(
            matches!(
                status,
                Status::Interrupted {
                    cause: StopCause::Cancelled,
                    ..
                }
            ),
            "unexpected status after cancel: {status:?}"
        );
        assert!(accept_cancel > accept);
        let events = store.read(&s1(), 1).await.unwrap();
        assert_seq_order(&events);
        let kinds: Vec<&str> = events
            .iter()
            .map(|event| match &event.body {
                EventBody::SessionStarted { .. } => "SessionStarted",
                EventBody::Inbound { .. } => "Inbound",
                EventBody::AssistantMessage { .. } => "AssistantMessage",
                EventBody::Usage(_) => "Usage",
                EventBody::ToolStarted { .. } => "ToolStarted",
                EventBody::ToolResult { .. } => "ToolResult",
                EventBody::Suspended { .. } => "Suspended",
                _ => "Other",
            })
            .collect();
        assert_eq!(
            kinds,
            vec![
                "SessionStarted",
                "Inbound",
                "AssistantMessage",
                "Usage",
                "ToolStarted",
                "Suspended",
                "ToolResult",
            ]
        );
    }
    if tier() == Tier::Full {
        println!(
            "PERF driver.cancel runs={runs} p50_ms={:.2} p95_ms={:.2} p99_ms={:.2}",
            ms(pct(&mut lat, 0.5)),
            ms(pct(&mut lat, 0.95)),
            ms(pct(&mut lat, 0.99))
        );
    }
}

#[tokio::test]
async fn driver_ext() {
    if std::env::var_os("OA_PERF").is_none() {
        return;
    }
    let kinds: &[&str] = match tier() {
        Tier::Quick => &["none", "noop"],
        Tier::Full => &["none", "noop", "recording", "noop3"],
    };
    const TURNS: usize = 200;
    for &kind in kinds {
        let (store, lock, clock, mut ctx) = setup(s1()).await;
        ctx.provider = Arc::new(ScriptProvider::new(
            (0..TURNS).map(|_| respond("ok")).collect(),
        ));
        let exts: Vec<ExtSlot> = match kind {
            "none" => Vec::new(),
            "noop" => vec![ExtSlot {
                name: "noop".to_string(),
                ext: Arc::new(NoopExt),
                timeout_ms: 30_000,
            }],
            "recording" => vec![ExtSlot {
                name: "rec".to_string(),
                ext: Arc::new(FixtureExt::new("rec", FixturePlan::default())),
                timeout_ms: 30_000,
            }],
            _ => vec![
                ExtSlot {
                    name: "noop".to_string(),
                    ext: Arc::new(NoopExt),
                    timeout_ms: 30_000,
                },
                ExtSlot {
                    name: "noop2".to_string(),
                    ext: Arc::new(NoopExt),
                    timeout_ms: 30_000,
                },
                ExtSlot {
                    name: "noop3".to_string(),
                    ext: Arc::new(NoopExt),
                    timeout_ms: 30_000,
                },
            ],
        };
        ctx.extensions = Arc::new(exts);
        let session = spawn_session(ctx, lock, Some(started_event("s1", 1)), vec![], clock)
            .await
            .unwrap();
        let mut stream = session.subscribe(1);
        let mut lat = Vec::with_capacity(TURNS);
        for _ in 0..TURNS {
            let t = Instant::now();
            let accept = session.send(user_msg("go"), None).await.unwrap();
            let status = wait_settled(&session, &mut stream, accept).await;
            assert_eq!(status, Status::Idle);
            lat.push(t.elapsed());
        }
        let events = store.read(&s1(), 1).await.unwrap();
        assert_seq_order(&events);
        assert_eq!(events.len(), 1 + 3 * TURNS);
        assert_eq!(last_assistant_text(&events).as_deref(), Some("ok"));
        let avg = lat.iter().sum::<Duration>() / lat.len() as u32;
        println!("PERF driver.ext kind={kind} avg_turn_ms={:.3}", ms(avg));
    }
}
