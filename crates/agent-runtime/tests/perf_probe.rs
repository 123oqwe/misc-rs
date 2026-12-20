//! 性能探测（只在探测分支上跑，不合并）：驱动每轮的耗时随历史长度怎么变，流式增量的开销。
//! 驱动这边用一个不记请求的假模型：testkit 的 FakeProvider 每次调用都存下整份请求，跑几千轮时量到的是它自己。

use std::path::PathBuf;
use std::sync::Arc;
use std::time::{Duration, Instant};

use async_trait::async_trait;

use agent_runtime::testkit::{
    effect_ctx, spawn_session, FakeClock, FakeProvider, FakeReply, MemEnv, MemStore,
};
use agent_runtime::{
    Block, CancelToken, Clock, Event, EventBody, InboundDraft, Labels, ModelDelta, ModelError,
    ModelRequest, ModelResponse, Names, Origin, Provider, Seq, SessionId, StopReason, Store,
    Update, UpdateStream, Usage, WriterLock, LOG_VERSION,
};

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

fn started_event(seq: Seq) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1000,
        body: EventBody::SessionStarted {
            session: s1(),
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

async fn setup() -> (
    Arc<MemStore>,
    WriterLock,
    Arc<dyn Clock>,
    agent_runtime::EffectCtx,
) {
    let store = Arc::new(MemStore::new());
    store.create(&s1()).await.unwrap();
    let lock = store.lock(&s1()).await.unwrap();
    let clock = Arc::new(FakeClock::new(1000));
    let mut ctx = effect_ctx(Arc::new(MemEnv::new(PathBuf::from("/w"))), store.clone());
    ctx.session = s1();
    (store, lock, clock, ctx)
}

/// 每次都回一句 ok，不记请求。
struct EchoProvider;

#[async_trait]
impl Provider for EchoProvider {
    async fn stream(
        &self,
        req: ModelRequest,
        _cancel: CancelToken,
    ) -> Result<ModelResponse, ModelError> {
        drop(req);
        Ok(respond("ok"))
    }
}

fn ms(d: Duration) -> f64 {
    d.as_secs_f64() * 1000.0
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

/// 读到这一轮的 Settled 为止，别的更新都跳过；返回跳过的条数和遇到的错误条数。
async fn wait_settled(stream: &mut UpdateStream) -> (usize, usize) {
    let mut seen = 0;
    let mut errors = 0;
    loop {
        match tokio::time::timeout(Duration::from_secs(120), stream.next())
            .await
            .expect("stream read timed out")
        {
            Some(Ok(Update::Settled { .. })) => return (seen, errors),
            Some(Ok(_)) => seen += 1,
            Some(Err(error)) => {
                errors += 1;
                println!("PERF-NOTE stream error: {error:?}");
                return (seen, errors);
            }
            None => panic!("stream ended before settled"),
        }
    }
}

#[tokio::test]
async fn driver_turn_latency_vs_history() {
    const TURNS: usize = 4000;
    let (store, lock, clock, mut ctx) = setup().await;
    ctx.provider = Arc::new(EchoProvider);
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    let mut per_turn = Vec::with_capacity(TURNS);
    let start = Instant::now();
    for _ in 0..TURNS {
        let t = Instant::now();
        session
            .send(user_msg("please continue with the next step"), None)
            .await
            .unwrap();
        let (_, errors) = wait_settled(&mut stream).await;
        assert_eq!(errors, 0);
        per_turn.push(t.elapsed());
    }
    let total = start.elapsed();
    let events = store.read(&s1(), 1).await.unwrap().len();
    for end in [100usize, 1000, 2000, 4000] {
        let window = &per_turn[end - 100..end];
        let avg = window.iter().sum::<Duration>() / 100;
        println!(
            "PERF driver.turn history_turns={} avg_turn_ms={:.3}",
            end - 100,
            ms(avg)
        );
    }
    println!(
        "PERF driver.turns turns={TURNS} events={events} total_s={:.2} peak_rss_mb={}",
        total.as_secs_f64(),
        peak_rss_mb()
    );
}

#[tokio::test]
async fn driver_streaming_deltas() {
    const DELTAS: usize = 50_000;
    let (_store, lock, clock, mut ctx) = setup().await;
    let deltas: Vec<ModelDelta> = (0..DELTAS)
        .map(|i| ModelDelta::Text {
            text: format!("tok{i} "),
        })
        .collect();
    let full: String = (0..DELTAS).map(|i| format!("tok{i} ")).collect();
    ctx.provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas,
        response: respond(&full),
    }]));
    let session = spawn_session(ctx, lock, Some(started_event(1)), vec![], clock)
        .await
        .unwrap();
    let mut stream = session.subscribe(1);
    let t = Instant::now();
    session.send(user_msg("hi"), None).await.unwrap();
    let (seen, errors) = wait_settled(&mut stream).await;
    let total = t.elapsed();
    println!(
        "PERF driver.stream deltas={DELTAS} updates_seen={seen} stream_errors={errors} total_ms={:.1} us_per_delta={:.2} peak_rss_mb={}",
        ms(total),
        total.as_secs_f64() * 1e6 / DELTAS as f64,
        peak_rss_mb()
    );
}
