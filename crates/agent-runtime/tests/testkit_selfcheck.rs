//! 测试件的自测（R19）：`agent_runtime::testkit` 造出来的上下文、出口、假件，`handles.rs` 里的三个出口、取消信号、
//! `Blobs`、`add_usage`，以及调外来代码的护栏 `guarded`。每个出口、每个假件的每个公开方法至少走一遍，断言的是基线写的
//! 语义（R1、R2、R3、R7、R10、D1、R13）。
//!
//! 要带 `testkit` 特性跑：`cargo test -p agent-runtime --features testkit --test testkit_selfcheck`；
//! `cargo test --workspace` 经 agent-std 的测试依赖自动带上。不带特性编不过，这是故意的：不会悄悄跑零个测试。
//! 不读真实时间：要等的测试用 `start_paused = true`，tokio 的时间只在没事可做时自动快进到下一个定时器。不开端口。
//! 跑 Store 套件的测试用多线程运行时（套件要求）；别的都是 tokio 默认的单线程运行时。
//! 会话编号都合 G12（小写字母、数字、`_`、`-`，第一个是字母或数字）；故意不合的只在查格式的地方用。

use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::Duration;

use async_trait::async_trait;
use serde_json::json;
use tokio::sync::mpsc;
use tokio::time::{sleep, timeout};

use agent_kernel::LOG_VERSION;
use agent_runtime::testkit::{
    assemble_ctx, compact_ctx, delta_sink, dispatch_log, emitter, hook_ctx, model_caller,
    progress_sink, run_store_suite, take_copy_stats, tool_ctx, tool_usage, CompactCall, DiagLog,
    ExecScript, FakeAction, FakeClock, FakeCompactor, FakeInspect, FakeProvider, FakeReply,
    FakeRun, FakeTool, FixedIds, FixtureExt, FixturePlan, HookPoint, MemEnv, MemStore,
};
use agent_runtime::{
    guarded, is_session_id, Access, AskMode, Assembly, BlobMeta, BlobRead, BlobRef, Blobs, Block,
    CallError, CallId, CallInfo, CallView, CancelMode, CancelSource, CancelToken, Caps, Captured,
    Clock, CompactError, CompactionDraft, Compactor, Compat, Concurrency, ContentSource, DeltaSink,
    Diagnostics, DirEntry, EffectClass, Env, EnvError, Event, EventBody, ExecCommand, ExecSpec,
    ExecStatus, ExtError, Extension, FailClass, FileKind, FileMeta, GoneReason, GuardFail, IdGen,
    InboundDraft, Json, KeyRef, Labels, Limits, ModelDelta, ModelEntry, ModelError, ModelMessage,
    ModelRequest, ModelResponse, Names, Origin, OutputSink, OutputStream, Overrides, PathAccess,
    Price, ProgressSink, Provider, ResultStatus, RuntimeError, SecretError, Secrets, Seq,
    SessionConfig, SessionId, State, StopReason, Store, StoreError, Table, Timeouts, Tool, ToolCtx,
    ToolOutcome, ToolSpec, Usage, Verdict, PANIC_NOT_TEXT,
};

/// 不该等的操作的上限（虚拟时间）：超过它就算卡住了。
const SOON: Duration = Duration::from_secs(1);

/// 断言“一直不回”用的时长（虚拟时间，一小时）。
const LONG: Duration = Duration::from_secs(3600);

// ───────────────────────────── 造数据的小函数 ─────────────────────────────

/// 会话编号。
fn session(id: &str) -> SessionId {
    SessionId(id.to_string())
}

/// 一块文字。
fn text_block(text: &str) -> Block {
    Block::Text {
        text: text.to_string(),
    }
}

/// 一条文字增量。
fn text_delta(text: &str) -> ModelDelta {
    ModelDelta::Text {
        text: text.to_string(),
    }
}

/// 根目录是 `/work` 的空 `MemEnv`。
fn mem_env() -> Arc<dyn Env> {
    Arc::new(MemEnv::new(PathBuf::from("/work")))
}

/// 空的 `MemStore`。
fn mem_store() -> Arc<dyn Store> {
    Arc::new(MemStore::new())
}

/// 一份用量。
fn sample_usage() -> Usage {
    Usage {
        model: "m".to_string(),
        served_by: "s".to_string(),
        input_tokens: 1,
        output_tokens: 2,
        cache_read: 0,
        cache_write: 0,
        context_used: 3,
        context_window: 100,
        cost_micros: 4,
        call: None,
    }
}

/// 一条只有文字的回答。
fn response(text: &str) -> ModelResponse {
    ModelResponse {
        content: vec![text_block(text)],
        stop: StopReason::EndTurn,
        served_by: "fake-server".to_string(),
        usage: sample_usage(),
    }
}

/// 用户说的一条消息。
fn draft(text: &str) -> InboundDraft {
    InboundDraft {
        origin: Origin::User,
        content: vec![text_block(text)],
        labels: Labels::new(),
    }
}

/// 第一条事件 `SessionStarted`。
fn started_event(seq: Seq, id: &SessionId) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1_000,
        body: EventBody::SessionStarted {
            session: id.clone(),
            root: "/work".to_string(),
            names: Names::default(),
            limits: Limits::default(),
            labels: Labels::new(),
        },
    }
}

/// 一条用户消息 `Inbound`。
fn inbound_event(seq: Seq, content: Vec<Block>) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1_000 + seq,
        body: EventBody::Inbound {
            origin: Origin::User,
            content,
            labels: Labels::new(),
            request_id: None,
        },
    }
}

/// 开会话的参数。
fn session_config(id: Option<SessionId>) -> SessionConfig {
    SessionConfig {
        id,
        store: "default".to_string(),
        root: PathBuf::from("/work"),
        ro_roots: Vec::new(),
        names: Names::default(),
        limits: Limits::default(),
        labels: Labels::new(),
        ask: AskMode::default(),
    }
}

/// `testkit::model_caller` 发出去的假条目（和它的文档一致）。
fn fake_entry() -> ModelEntry {
    ModelEntry {
        vendor: "fake".to_string(),
        protocol: "fake".to_string(),
        id: "fake".to_string(),
        base_url: String::new(),
        key: KeyRef::Env("FAKE_API_KEY".to_string()),
        window: 0,
        price: Price {
            input: 0,
            output: 0,
            cache_read: 0,
            cache_write: 0,
            above: None,
        },
        caps: Caps {
            images: false,
            parallel_tools: false,
            thinking: false,
        },
        compat: Compat::default(),
        options: BTreeMap::new(),
        timeouts: Timeouts::default(),
    }
}

/// 直接调 `FakeProvider::stream` 用的秘密来源：什么都不给。
struct NoSecrets;

impl Secrets for NoSecrets {
    fn get(&self, key: &KeyRef) -> Result<String, SecretError> {
        let _ = key;
        Err(SecretError {
            message: "no secrets in this test".to_string(),
        })
    }
}

/// 直接调 `FakeProvider::stream` 用的请求。
fn request(sink: DeltaSink) -> ModelRequest {
    ModelRequest {
        sink,
        model: "fake-model".to_string(),
        entry: fake_entry(),
        models: Arc::new(Table::new()),
        secrets: Arc::new(NoSecrets),
        effort: None,
        system: "sys".to_string(),
        tools: Vec::new(),
        messages: Vec::new(),
        images: BTreeMap::new(),
    }
}

/// 钩子 2 看到的一次调用。
fn call_view() -> CallView {
    CallView {
        call: CallId("c2_0".to_string()),
        name: "read".to_string(),
        args: json!({"path": "a.txt"}),
        info: CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: vec![PathAccess {
                path: "a.txt".to_string(),
                access: Access::Read,
            }],
            summary: "read a.txt".to_string(),
        },
    }
}

/// 起进程的参数：直接起 `program`（`ExecCommand::Program`），没有标准输入。
fn exec_spec(program: &str, args: &[&str]) -> ExecSpec {
    command_spec(ExecCommand::Program {
        program: program.to_string(),
        args: args.iter().map(|arg| arg.to_string()).collect(),
    })
}

/// 起 `command` 的参数，没有工作目录、标准输入、超时。
fn command_spec(command: ExecCommand) -> ExecSpec {
    ExecSpec {
        command,
        cwd: None,
        pass_env: Vec::new(),
        timeout_ms: None,
        stdin: None,
    }
}

/// 一个不连任何接收端的模型增量出口。
fn detached_delta_sink() -> DeltaSink {
    DeltaSink::channel(1).0
}

// ───────────────────────────── DeltaSink ─────────────────────────────

#[tokio::test]
async fn delta_sink_delivers_in_order_then_ends() {
    let (sink, mut rx) = DeltaSink::channel(8);
    let clone = sink.clone();
    let retry = ModelDelta::Retry {
        attempt: 1,
        class: FailClass::Overloaded,
        delay_ms: 1500,
    };
    sink.delta(text_delta("a"));
    clone.delta(text_delta("b"));
    sink.delta(retry.clone());
    drop(sink);
    drop(clone);
    assert_eq!(
        rx.recv().await,
        Some(text_delta("a")),
        "first delta, in send order"
    );
    assert_eq!(
        rx.recv().await,
        Some(text_delta("b")),
        "a clone sends into the same receiver"
    );
    assert_eq!(rx.recv().await, Some(retry), "third delta");
    assert_eq!(
        rx.recv().await,
        None,
        "all sinks dropped and everything taken: recv gives None"
    );
}

#[tokio::test]
async fn delta_sink_full_drops_oldest_without_blocking() {
    let (sink, mut rx) = DeltaSink::channel(4);
    // `delta` 不是 async：10 条都交得出去，本身就说明发送方不会被满的通道卡住。
    for i in 0..10 {
        sink.delta(text_delta(&i.to_string()));
    }
    drop(sink);
    for want in ["6", "7", "8", "9"] {
        assert_eq!(
            rx.recv().await,
            Some(text_delta(want)),
            "capacity 4 keeps the 4 newest deltas; the 6 oldest are dropped and skipped silently"
        );
    }
    assert_eq!(rx.recv().await, None, "nothing after the kept deltas");
}

#[tokio::test]
async fn delta_sink_capacity_is_clamped_and_rounded_up() {
    // 3 向上取到 4。
    let (sink, mut rx) = DeltaSink::channel(3);
    for i in 0..6 {
        sink.delta(text_delta(&i.to_string()));
    }
    drop(sink);
    for want in ["2", "3", "4", "5"] {
        assert_eq!(
            rx.recv().await,
            Some(text_delta(want)),
            "capacity 3 is rounded up to 4"
        );
    }
    assert_eq!(rx.recv().await, None);

    // 0 按 1 算。
    let (sink, mut rx) = DeltaSink::channel(0);
    for text in ["x", "y", "z"] {
        sink.delta(text_delta(text));
    }
    drop(sink);
    assert_eq!(
        rx.recv().await,
        Some(text_delta("z")),
        "capacity 0 acts as 1: only the newest is kept"
    );
    assert_eq!(rx.recv().await, None);

    // 太大的夹到 65536，不 panic。
    let (sink, mut rx) = DeltaSink::channel(usize::MAX);
    sink.delta(text_delta("big"));
    drop(sink);
    assert_eq!(
        rx.recv().await,
        Some(text_delta("big")),
        "a huge capacity is clamped, not a panic"
    );
    assert_eq!(rx.recv().await, None);
}

#[tokio::test]
async fn lossy_sinks_clamp_a_huge_capacity_to_65536() {
    // 夹到 65536：交 65537 条不取，最旧的一条被丢，留下 65536 条，第一条是第 2 条交的。
    let (sink, mut rx) = DeltaSink::channel(usize::MAX);
    for i in 0..=65_536u32 {
        sink.delta(text_delta(&i.to_string()));
    }
    drop(sink);
    let first = timeout(SOON, rx.recv()).await.expect("first delta");
    let mut kept = u32::from(first.is_some());
    while timeout(SOON, rx.recv())
        .await
        .expect("drain delta")
        .is_some()
    {
        kept += 1;
    }
    assert_eq!(
        first,
        Some(text_delta("1")),
        "DeltaSink: capacity is clamped to 65536, so the oldest of 65537 is dropped"
    );
    assert_eq!(kept, 65_536, "DeltaSink keeps exactly 65536");

    let (sink, mut rx) = ProgressSink::channel(65_537);
    for i in 0..=65_536u32 {
        sink.output(&i.to_string());
    }
    drop(sink);
    let first = timeout(SOON, rx.recv()).await.expect("first progress");
    let mut kept = u32::from(first.is_some());
    assert_eq!(
        first,
        Some("1".to_string()),
        "ProgressSink: capacity is clamped to 65536, so the oldest of 65537 is dropped"
    );
    while timeout(SOON, rx.recv())
        .await
        .expect("drain progress")
        .is_some()
    {
        kept += 1;
    }
    assert_eq!(kept, 65_536, "ProgressSink keeps exactly 65536");
}

#[test]
fn delta_sink_without_receiver_drops_silently() {
    let (sink, rx) = DeltaSink::channel(1);
    drop(rx);
    // 接收端不在了：直接丢，不 panic、不等。
    sink.delta(text_delta("lost"));
    detached_delta_sink().delta(text_delta("lost too"));
}

#[test]
fn delta_sink_log_keeps_everything_in_order() {
    let (sink, log) = delta_sink();
    let want: Vec<ModelDelta> = (0..100).map(|i| text_delta(&i.to_string())).collect();
    for delta in &want {
        sink.clone().delta(delta.clone());
    }
    assert_eq!(
        *log.lock().expect("delta log lock"),
        want,
        "testkit::delta_sink loses nothing"
    );
}

// ───────────────────────────── ProgressSink ─────────────────────────────

#[tokio::test]
async fn progress_sink_delivers_in_order_then_ends() {
    let (sink, mut rx) = ProgressSink::channel(4);
    sink.output("a");
    sink.clone().output("b");
    drop(sink);
    assert_eq!(
        rx.recv().await,
        Some("a".to_string()),
        "first chunk, in send order"
    );
    assert_eq!(
        rx.recv().await,
        Some("b".to_string()),
        "a clone sends into the same receiver"
    );
    assert_eq!(
        rx.recv().await,
        None,
        "all sinks dropped and everything taken: recv gives None"
    );
}

#[tokio::test]
async fn progress_sink_full_drops_oldest_and_rounds_capacity() {
    // 5 向上取到 8：交 10 条，留下最新的 8 条。
    let (sink, mut rx) = ProgressSink::channel(5);
    for i in 0..10 {
        sink.output(&i.to_string());
    }
    drop(sink);
    for i in 2..10 {
        assert_eq!(
            rx.recv().await,
            Some(i.to_string()),
            "capacity 5 is rounded up to 8: the 8 newest are kept, the 2 oldest dropped"
        );
    }
    assert_eq!(rx.recv().await, None);

    // 0 按 1 算。
    let (sink, mut rx) = ProgressSink::channel(0);
    sink.output("x");
    sink.output("y");
    drop(sink);
    assert_eq!(
        rx.recv().await,
        Some("y".to_string()),
        "capacity 0 acts as 1: only the newest is kept"
    );
    assert_eq!(rx.recv().await, None);

    // 接收端不在了：直接丢，不 panic。
    let (sink, rx) = ProgressSink::channel(usize::MAX);
    drop(rx);
    sink.output("nobody listens");
}

#[test]
fn progress_sink_log_keeps_everything_in_order() {
    let (sink, log) = progress_sink();
    let mut ctx = tool_ctx(mem_env(), mem_store());
    ctx.progress = sink.clone();
    for i in 0..100 {
        ctx.progress.output(&format!("line {i}"));
    }
    sink.output("last");
    let mut want: Vec<String> = (0..100).map(|i| format!("line {i}")).collect();
    want.push("last".to_string());
    assert_eq!(
        *log.lock().expect("progress log lock"),
        want,
        "testkit::progress_sink loses nothing"
    );
}

// ───────────────────────────── OutputSink ─────────────────────────────

#[tokio::test]
async fn output_sink_keeps_order_and_ends() {
    let (sink, mut rx) = OutputSink::channel(4);
    timeout(SOON, sink.output(OutputStream::Stdout, b"a".to_vec()))
        .await
        .expect("capacity 4: first chunk fits");
    timeout(
        SOON,
        sink.clone().output(OutputStream::Stderr, b"b".to_vec()),
    )
    .await
    .expect("capacity 4: second chunk fits");
    drop(sink);
    assert_eq!(
        timeout(SOON, rx.recv()).await.expect("first chunk recv"),
        Some((OutputStream::Stdout, b"a".to_vec())),
        "first chunk, in send order"
    );
    assert_eq!(
        timeout(SOON, rx.recv()).await.expect("second chunk recv"),
        Some((OutputStream::Stderr, b"b".to_vec())),
        "a clone sends into the same receiver"
    );
    assert_eq!(
        timeout(SOON, rx.recv()).await.expect("end recv"),
        None,
        "all sinks dropped and everything taken: recv gives None"
    );
}

#[tokio::test(start_paused = true)]
async fn output_sink_full_waits_until_receiver_takes_a_chunk() {
    let (sink, mut rx) = OutputSink::channel(1);
    timeout(SOON, sink.output(OutputStream::Stdout, b"1".to_vec()))
        .await
        .expect("one free slot: the first chunk goes in at once");
    let waiting = sink.clone();
    let sender = tokio::spawn(async move {
        waiting.output(OutputStream::Stderr, b"2".to_vec()).await;
    });
    sleep(LONG).await;
    assert!(
        !sender.is_finished(),
        "capacity 1 is full: the second output must wait for the receiver"
    );
    assert_eq!(rx.recv().await, Some((OutputStream::Stdout, b"1".to_vec())));
    timeout(SOON, sender)
        .await
        .expect("taking a chunk frees the slot: the waiting output continues")
        .expect("sender task panicked");
    drop(sink);
    assert_eq!(
        rx.recv().await,
        Some((OutputStream::Stderr, b"2".to_vec())),
        "the chunk that waited is not lost"
    );
    assert_eq!(rx.recv().await, None);
}

#[tokio::test(start_paused = true)]
async fn output_sink_receiver_dropped_releases_waiting_sender() {
    let (sink, rx) = OutputSink::channel(1);
    timeout(SOON, sink.output(OutputStream::Stdout, b"1".to_vec()))
        .await
        .expect("one free slot: the first chunk goes in at once");
    let waiting = sink.clone();
    let sender = tokio::spawn(async move {
        waiting.output(OutputStream::Stdout, b"2".to_vec()).await;
    });
    sleep(LONG).await;
    assert!(
        !sender.is_finished(),
        "capacity 1 is full: the second output waits"
    );
    drop(rx);
    timeout(SOON, sender)
        .await
        .expect("dropping the receiver releases an output that is waiting")
        .expect("sender task panicked");
    timeout(SOON, sink.output(OutputStream::Stdout, b"3".to_vec()))
        .await
        .expect("receiver gone: output returns at once and does not panic");
}

#[tokio::test(start_paused = true)]
async fn output_sink_capacity_is_clamped() {
    let (sink, mut rx) = OutputSink::channel(0);
    timeout(SOON, sink.output(OutputStream::Stdout, b"1".to_vec()))
        .await
        .expect("capacity 0 is clamped to 1: one chunk fits");
    assert!(
        timeout(SOON, sink.output(OutputStream::Stdout, b"2".to_vec()))
            .await
            .is_err(),
        "capacity 0 is clamped to exactly 1: a second chunk has to wait"
    );
    assert_eq!(rx.recv().await, Some((OutputStream::Stdout, b"1".to_vec())));
    drop(sink);
    assert_eq!(
        rx.recv().await,
        None,
        "the output that timed out never got a slot, so nothing else arrives"
    );

    let (sink, mut rx) = OutputSink::channel(usize::MAX);
    timeout(SOON, sink.output(OutputStream::Stderr, b"big".to_vec()))
        .await
        .expect("a huge capacity is clamped, not a panic");
    drop(sink);
    assert_eq!(
        rx.recv().await,
        Some((OutputStream::Stderr, b"big".to_vec()))
    );
    assert_eq!(rx.recv().await, None);

    // 不取整：3 就是 3，第 4 段要等。
    let (sink, mut rx) = OutputSink::channel(3);
    for i in 0..3u8 {
        timeout(SOON, sink.output(OutputStream::Stdout, vec![i]))
            .await
            .expect("capacity 3: three chunks fit");
    }
    assert!(
        timeout(SOON, sink.output(OutputStream::Stdout, vec![3]))
            .await
            .is_err(),
        "capacity 3 is not rounded up to 4: the 4th chunk has to wait"
    );
    drop(sink);
    for i in 0..3u8 {
        assert_eq!(rx.recv().await, Some((OutputStream::Stdout, vec![i])));
    }
    assert_eq!(
        rx.recv().await,
        None,
        "the 4th chunk timed out without a slot"
    );
}

// ───────────────────────────── CancelToken / CancelSource ─────────────────────────────

#[tokio::test(start_paused = true)]
async fn cancel_token_basics() {
    let source = CancelSource::new();
    let token = source.token();
    let clone = token.clone();
    assert!(!token.is_cancelled(), "a new source is not cancelled");
    source.cancel();
    assert!(token.is_cancelled(), "cancel reaches a token taken before");
    assert!(clone.is_cancelled(), "a clone sees the same signal");
    assert!(
        source.token().is_cancelled(),
        "a token taken after cancel is cancelled too"
    );
    source.cancel();
    assert!(token.is_cancelled(), "cancelling twice is the same as once");
    timeout(SOON, token.cancelled())
        .await
        .expect("already cancelled: cancelled() returns at once");
    drop(source);
    assert!(
        token.is_cancelled(),
        "dropping the source after cancel keeps it cancelled"
    );
    timeout(SOON, clone.cancelled())
        .await
        .expect("already cancelled: cancelled() returns at once even after the source is gone");
    assert!(
        !CancelSource::default().token().is_cancelled(),
        "Default is a fresh, uncancelled source"
    );
}

#[tokio::test(start_paused = true)]
async fn cancel_wakes_a_task_that_is_already_waiting() {
    let source = CancelSource::new();
    let token = source.token();
    let waiter = tokio::spawn(async move { token.cancelled().await });
    sleep(LONG).await;
    assert!(
        !waiter.is_finished(),
        "cancelled() does not return before cancel"
    );
    source.cancel();
    timeout(SOON, waiter)
        .await
        .expect("cancel wakes a task waiting in cancelled()")
        .expect("waiter task panicked");
}

#[tokio::test(start_paused = true)]
async fn cancelled_never_returns_once_the_source_is_dropped_uncancelled() {
    let source = CancelSource::new();
    let token = source.token();
    drop(source);
    assert!(
        !token.is_cancelled(),
        "a source that went away is not a cancel"
    );
    assert!(
        timeout(LONG, token.cancelled()).await.is_err(),
        "source dropped without cancel: cancelled() never returns"
    );

    let source = CancelSource::new();
    let token = source.token();
    let waiter = tokio::spawn(async move { token.cancelled().await });
    sleep(SOON).await;
    drop(source);
    sleep(LONG).await;
    assert!(
        !waiter.is_finished(),
        "a task already waiting is not woken by the source going away"
    );
    waiter.abort();
}

// ───────────────────────────── Blobs ─────────────────────────────

#[tokio::test]
async fn blob_reader_reads_only_blobs_referenced_by_this_session() {
    let store = Arc::new(MemStore::new());
    let me = session("test-session");
    let text_meta = || BlobMeta {
        media_type: "text/plain".to_string(),
    };
    store.create(&me).await.expect("create test-session");
    let text = store
        .put_blob(&me, b"0123456789", text_meta())
        .await
        .expect("put text");
    let image = store
        .put_blob(
            &me,
            b"png",
            BlobMeta {
                media_type: "image/png".to_string(),
            },
        )
        .await
        .expect("put image");
    let stray = store
        .put_blob(&me, b"stored but never referenced", text_meta())
        .await
        .expect("put stray");
    let log = [
        started_event(1, &me),
        inbound_event(
            2,
            vec![
                Block::Ref {
                    blob: text.clone(),
                    preview: None,
                },
                Block::Image {
                    blob: image.clone(),
                },
            ],
        ),
    ];
    store
        .append(&me, 0, &log)
        .await
        .expect("append test-session log");

    let reader = Blobs::new(store.clone(), me.clone());
    assert_eq!(
        reader.get(&text.hash, None).await,
        Ok(BlobRead::Bytes(b"0123456789".to_vec()))
    );
    assert_eq!(
        reader.clone().get(&text.hash, Some(2..5)).await,
        Ok(BlobRead::Bytes(b"234".to_vec())),
        "range is a half-open byte range, as in Store::get_blob"
    );
    assert_eq!(
        reader.get(&text.hash, Some(8..100)).await,
        Ok(BlobRead::Bytes(b"89".to_vec())),
        "a range past the end stops at the end"
    );
    assert_eq!(
        reader.get(&image.hash, None).await,
        Ok(BlobRead::Bytes(b"png".to_vec())),
        "Image blocks count as references"
    );
    assert_eq!(
        reader.get(&stray.hash, None).await,
        Ok(BlobRead::Gone(GoneReason::NotKept)),
        "a blob that is stored but never referenced in the log reads as Gone(NotKept)"
    );
    assert_eq!(
        reader.get("ABC", None).await,
        Err(StoreError::BadBlobHash {
            hash: "ABC".to_string()
        })
    );
    let upper = text.hash.to_uppercase();
    assert_eq!(
        reader.get(&upper, None).await,
        Err(StoreError::BadBlobHash {
            hash: upper.clone()
        }),
        "the hash must be lowercase hex"
    );

    // 另一个会话的日志引用了同一个 hash，但内容块按会话放：它读不到。
    let other = session("other");
    store.create(&other).await.expect("create other");
    let other_log = [
        started_event(1, &other),
        inbound_event(
            2,
            vec![Block::Ref {
                blob: text.clone(),
                preview: None,
            }],
        ),
    ];
    store
        .append(&other, 0, &other_log)
        .await
        .expect("append other log");
    let other_reader = Blobs::new(store.clone(), other);
    assert_eq!(
        other_reader.get(&text.hash, None).await,
        Ok(BlobRead::Gone(GoneReason::NotKept)),
        "blobs are per session: another session cannot read this session's blob, even with the hash"
    );
    assert_eq!(
        other_reader.get(&image.hash, None).await,
        Ok(BlobRead::Gone(GoneReason::NotKept)),
        "a hash the other session never referenced"
    );

    let missing = Blobs::new(store.clone(), session("missing"));
    assert_eq!(
        missing.get(&text.hash, None).await,
        Err(StoreError::NotFound {
            id: session("missing")
        }),
        "store errors come back as they are"
    );

    let ctx = tool_ctx(mem_env(), store.clone());
    assert_eq!(
        ctx.blobs.get(&text.hash, Some(0..3)).await,
        Ok(BlobRead::Bytes(b"012".to_vec())),
        "tool_ctx reads blobs of test-session in the given store"
    );
}

#[tokio::test]
async fn blob_reader_finds_refs_in_assistant_messages_tool_results_and_summaries() {
    let store = Arc::new(MemStore::new());
    let me = session("test-session");
    let meta = || BlobMeta {
        media_type: "text/plain".to_string(),
    };
    store.create(&me).await.expect("create test-session");
    let answer = store
        .put_blob(&me, b"assistant text", meta())
        .await
        .expect("put answer");
    let output = store
        .put_blob(&me, b"tool output", meta())
        .await
        .expect("put output");
    let summary = store
        .put_blob(&me, b"summary", meta())
        .await
        .expect("put summary");
    let reference = |blob: &BlobRef| Block::Ref {
        blob: blob.clone(),
        preview: None,
    };
    let event = |seq: Seq, body: EventBody| Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1_000 + seq,
        body,
    };
    let log = [
        started_event(1, &me),
        event(
            2,
            EventBody::AssistantMessage {
                content: vec![reference(&answer)],
                stop: StopReason::ToolUse,
                model: "m".to_string(),
                upto: 1,
                labels: Labels::new(),
            },
        ),
        event(
            3,
            EventBody::ToolResult {
                call: CallId("c2_0".to_string()),
                status: ResultStatus::Ok,
                content: vec![reference(&output)],
                labels: Labels::new(),
            },
        ),
        event(
            4,
            EventBody::Compacted {
                upto: 3,
                summary: vec![reference(&summary)],
                labels: Labels::new(),
            },
        ),
    ];
    store
        .append(&me, 0, &log)
        .await
        .expect("append test-session log");
    let reader = Blobs::new(store.clone(), me);
    assert_eq!(
        reader.get(&answer.hash, None).await,
        Ok(BlobRead::Bytes(b"assistant text".to_vec())),
        "a Ref in an AssistantMessage counts"
    );
    assert_eq!(
        reader.get(&output.hash, None).await,
        Ok(BlobRead::Bytes(b"tool output".to_vec())),
        "a Ref in a ToolResult counts"
    );
    assert_eq!(
        reader.get(&summary.hash, None).await,
        Ok(BlobRead::Bytes(b"summary".to_vec())),
        "a Ref in a Compacted summary counts"
    );
}

#[tokio::test]
async fn blobs_put_is_readable_only_after_a_logged_event_references_it() {
    let store = Arc::new(MemStore::new());
    let me = session("test-session");
    store.create(&me).await.expect("create test-session");
    let ctx = tool_ctx(mem_env(), store.clone());
    let bytes = b"\x89PNG fake image";
    let image = ctx
        .blobs
        .put(bytes, "image/png")
        .await
        .expect("put through ToolCtx.blobs");
    assert_eq!(
        image,
        BlobRef {
            hash: "d036c30c1ae00282fc10849ecd16de17dd59a8d6adb8f7aa309f8f36fd811022".to_string(),
            len: 15,
            media_type: "image/png".to_string(),
        },
        "put returns the store's ref: sha256, length, the given media type"
    );
    assert_eq!(
        ctx.blobs.get(&image.hash, None).await,
        Ok(BlobRead::Gone(GoneReason::NotKept)),
        "put but not yet referenced by a logged event: get reads Gone(NotKept)"
    );
    let caller_side = Blobs::new(store.clone(), me.clone());
    assert_eq!(
        caller_side.put(bytes, "image/png").await,
        Ok(image.clone()),
        "the same bytes put twice give the same ref"
    );
    let log = [
        started_event(1, &me),
        inbound_event(
            2,
            vec![Block::Image {
                blob: image.clone(),
            }],
        ),
    ];
    store
        .append(&me, 0, &log)
        .await
        .expect("append a message that carries the image");
    assert_eq!(
        ctx.blobs.get(&image.hash, None).await,
        Ok(BlobRead::Bytes(bytes.to_vec())),
        "once a logged event references it, get reads it"
    );
}

#[tokio::test]
async fn blobs_put_returns_store_errors_unchanged() {
    let store = Arc::new(MemStore::with_blob_limits(8, 4));
    let me = session("test-session");
    store.create(&me).await.expect("create test-session");
    let blobs = Blobs::new(store.clone(), me);
    assert_eq!(
        blobs.put(b"123456789", "text/plain").await,
        Err(StoreError::BlobTooLarge { limit: 8 }),
        "the per-blob limit error from put_blob comes back as it is"
    );
    assert_eq!(
        blobs.put(b"12345", "text/plain").await,
        Err(StoreError::BlobQuota { limit: 4 }),
        "so does the quota error"
    );
    let missing = Blobs::new(store, session("missing"));
    assert_eq!(
        missing.put(b"x", "text/plain").await,
        Err(StoreError::NotFound {
            id: session("missing")
        }),
        "so does NotFound for a session that was never created"
    );
}

// ───────────────────────────── ToolCtx ─────────────────────────────

#[tokio::test(start_paused = true)]
async fn tool_ctx_defaults() {
    let ctx = tool_ctx(mem_env(), mem_store());
    assert_eq!(ctx.session, session("test-session"));
    assert_eq!(ctx.call, CallId("c3_0".to_string()));
    assert_eq!(
        ctx.env.root(),
        Path::new("/work"),
        "env is the one passed in"
    );
    assert!(!ctx.cancel.is_cancelled());
    assert!(
        timeout(LONG, ctx.cancel.cancelled()).await.is_err(),
        "tool_ctx's cancel never fires"
    );
    // 收下就丢，不 panic。
    ctx.progress.output("dropped");
    assert_eq!(
        ctx.emit.emit("note", json!({"a": 1})).await,
        Ok(()),
        "tool_ctx's emit accepts everything"
    );
    assert_eq!(tool_usage(&ctx), None, "no usage reported yet");
}

#[tokio::test]
async fn tool_ctx_runtime_handle_answers_not_open() {
    let ctx = tool_ctx(mem_env(), mem_store());
    let id = session("s-1");
    let not_open = RuntimeError::NotOpen { id: id.clone() };
    assert_eq!(
        ctx.rt.start(session_config(Some(id.clone()))).await,
        Err(not_open.clone()),
        "start"
    );
    assert_eq!(
        ctx.rt.start(session_config(None)).await,
        Err(RuntimeError::NotOpen {
            id: SessionId(String::new())
        }),
        "start without an id: NotOpen with an empty id"
    );
    assert_eq!(
        ctx.rt.open("default", &id, Overrides::default()).await,
        Err(not_open.clone()),
        "open"
    );
    assert_eq!(
        ctx.rt
            .send(&id, draft("hi"), Some("req-1".to_string()))
            .await,
        Err(CallError::Failed(not_open.clone())),
        "send"
    );
    assert_eq!(
        ctx.rt.continue_(&id).await,
        Err(CallError::Failed(not_open.clone())),
        "continue_"
    );
    for mode in [CancelMode::Graceful, CancelMode::Now, CancelMode::End] {
        assert_eq!(
            ctx.rt.cancel(&id, mode).await,
            Err(CallError::Failed(not_open.clone())),
            "cancel {mode:?}"
        );
    }
    assert_eq!(
        ctx.rt.subscribe(&id, 0).err(),
        Some(not_open.clone()),
        "subscribe"
    );
    assert_eq!(ctx.rt.status(&id), Err(not_open.clone()), "status");
    assert_eq!(
        ctx.rt.clone().status(&id),
        Err(not_open),
        "a clone of the handle"
    );
}

#[test]
fn tool_ctx_add_usage_merges_and_accumulates() {
    let ctx = tool_ctx(mem_env(), mem_store());
    let worker = ctx.clone();
    worker.add_usage(Usage {
        model: "m1".to_string(),
        served_by: "s1".to_string(),
        input_tokens: 10,
        output_tokens: 20,
        cache_read: 1,
        cache_write: 2,
        context_used: 100,
        context_window: 1000,
        cost_micros: 5,
        call: None,
    });
    assert_eq!(
        tool_usage(&ctx),
        Some(Usage {
            model: "m1".to_string(),
            served_by: "s1".to_string(),
            input_tokens: 10,
            output_tokens: 20,
            cache_read: 1,
            cache_write: 2,
            context_used: 100,
            context_window: 1000,
            cost_micros: 5,
            call: Some(CallId("c3_0".to_string())),
        }),
        "one report is kept as it is, with call set to the ToolCtx's call; clones share it"
    );
    worker.add_usage(Usage {
        model: "m2".to_string(),
        served_by: "s2".to_string(),
        input_tokens: 1,
        output_tokens: 2,
        cache_read: 3,
        cache_write: 4,
        context_used: 50,
        context_window: 2000,
        cost_micros: u64::MAX,
        call: Some(CallId("someone-else".to_string())),
    });
    assert_eq!(
        tool_usage(&ctx),
        Some(Usage {
            model: "m2".to_string(),
            served_by: "s2".to_string(),
            input_tokens: 11,
            output_tokens: 22,
            cache_read: 4,
            cache_write: 6,
            context_used: 50,
            context_window: 2000,
            cost_micros: u64::MAX,
            call: Some(CallId("c3_0".to_string())),
        }),
        "counts and cost add up (saturating), model/served_by/context_* take the last report, call stays the ToolCtx's"
    );
}

#[tokio::test]
async fn emitter_log_records_kind_and_data_in_order() {
    let (em, log) = emitter();
    let mut ctx = tool_ctx(mem_env(), mem_store());
    ctx.emit = em.clone();
    assert_eq!(ctx.emit.emit("first", json!({"n": 1})).await, Ok(()));
    assert_eq!(em.emit("second", json!(null)).await, Ok(()));
    assert_eq!(
        *log.lock().expect("emit log lock"),
        vec![
            ("first".to_string(), json!({"n": 1})),
            ("second".to_string(), json!(null)),
        ],
        "testkit::emitter records every (kind, data) in order"
    );
}

// ───────────────────────────── 别的上下文和调模型的口 ─────────────────────────────

#[tokio::test]
async fn context_builders_use_the_fixed_session_and_the_given_fields() {
    let env = mem_env();
    let hook = hook_ctx(State::new(), env.clone());
    assert_eq!(hook.session, session("test-session"));
    assert_eq!(*hook.state, State::new());
    assert_eq!(hook.env.root(), Path::new("/work"));

    let own = vec![started_event(1, &session("test-session"))];
    let assemble = assemble_ctx(env.clone(), json!({"key": "value"}), own.clone());
    assert_eq!(assemble.session, session("test-session"));
    assert_eq!(assemble.config, json!({"key": "value"}));
    assert_eq!(assemble.own_events, own);
    assert!(assemble.ro_roots.is_empty());
    assert_eq!(assemble.env.root(), Path::new("/work"));

    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas: Vec::new(),
        response: response("summary"),
    }]));
    let view = vec![ModelMessage::Summary {
        upto: 4,
        summary: vec![text_block("older summary")],
    }];
    let compact = compact_ctx(
        vec![3, 5],
        true,
        view.clone(),
        Some(sample_usage()),
        model_caller(provider.clone()),
    );
    assert_eq!(compact.session, session("test-session"));
    assert_eq!(compact.cuts, vec![3, 5]);
    assert!(compact.force);
    assert_eq!(compact.view, view);
    assert_eq!(compact.usage, Some(sample_usage()));
    assert_eq!(
        compact
            .model
            .call(Some("small"), "summarize".to_string(), view.clone())
            .await,
        Ok(response("summary")),
        "compact_ctx's model goes to the given provider"
    );
    assert_eq!(provider.requests().len(), 1);
}

#[tokio::test]
async fn model_caller_forwards_to_the_provider() {
    let busy = ModelError {
        class: FailClass::Overloaded,
        message: "busy".to_string(),
        usage: None,
    };
    let provider = Arc::new(FakeProvider::new(vec![
        FakeReply::Respond {
            deltas: vec![text_delta("not forwarded")],
            response: response("first"),
        },
        FakeReply::Fail {
            error: busy.clone(),
        },
    ]));
    let caller = model_caller(provider.clone());
    let messages = vec![ModelMessage::Inbound {
        seq: 2,
        origin: Origin::User,
        content: vec![text_block("hi")],
    }];
    assert_eq!(
        caller
            .call(Some("small"), "be brief".to_string(), messages.clone())
            .await,
        Ok(response("first"))
    );
    assert_eq!(
        caller
            .clone()
            .call(None, "again".to_string(), Vec::new())
            .await,
        Err(busy),
        "errors come back as they are"
    );

    let requests = provider.requests();
    assert_eq!(requests.len(), 2);
    let first = &requests[0];
    assert_eq!(first.model, "small");
    assert_eq!(first.system, "be brief");
    assert_eq!(first.messages, messages);
    assert!(first.tools.is_empty(), "no tools");
    assert_eq!(first.effort, None);
    assert_eq!(first.entry, fake_entry(), "the fixed fake entry");
    assert_eq!(
        first.secrets.get(&KeyRef::Env("ANY_NAME".to_string())),
        Ok("fake-key".to_string())
    );
    assert_eq!(
        requests[1].model, "fake",
        "model None means the entry name `fake`"
    );
    assert_eq!(requests[1].system, "again");
    assert!(requests[1].messages.is_empty());
}

/// 看 `model_caller` 交来的请求的 Provider：交几条增量，记下名字表和取消信号的样子，回答 `probed`。
struct ProbeProvider {
    /// 每次调用记一条：(名字表里的名字, 调用时是否已取消, 一小时内取消信号有没有来)。
    seen: Mutex<Vec<(Vec<String>, bool, bool)>>,
}

#[async_trait]
impl Provider for ProbeProvider {
    async fn stream(
        &self,
        req: ModelRequest,
        cancel: CancelToken,
    ) -> Result<ModelResponse, ModelError> {
        // 交 100 条增量：没有接收端，丢掉，不等。
        for i in 0..100 {
            req.sink.delta(text_delta(&i.to_string()));
        }
        let cancelled_at_start = cancel.is_cancelled();
        let cancel_came = timeout(LONG, cancel.cancelled()).await.is_ok();
        self.seen.lock().expect("probe lock").push((
            req.models.names(),
            cancelled_at_start,
            cancel_came,
        ));
        Ok(response("probed"))
    }
}

#[tokio::test(start_paused = true)]
async fn model_caller_uses_a_discard_sink_an_empty_table_and_a_token_that_never_fires() {
    let provider = Arc::new(ProbeProvider {
        seen: Mutex::new(Vec::new()),
    });
    let caller = model_caller(provider.clone());
    assert_eq!(
        timeout(
            LONG + LONG,
            caller.call(None, "sys".to_string(), Vec::new())
        )
        .await,
        Ok(Ok(response("probed"))),
        "deltas sent into the discard sink do not block the call"
    );
    let seen = provider.seen.lock().expect("probe lock").clone();
    assert_eq!(
        seen,
        vec![(Vec::<String>::new(), false, false)],
        "models is an empty table; the token is not cancelled and never fires"
    );
}

// ───────────────────────────── FakeClock / FixedIds ─────────────────────────────

#[test]
fn fake_clock_moves_only_when_advanced() {
    let clock = Arc::new(FakeClock::new(1_000));
    let as_dyn: Arc<dyn Clock> = clock.clone();
    assert_eq!(as_dyn.now_ms(), 1_000);
    assert_eq!(as_dyn.now_ms(), 1_000, "reading does not move it");
    clock.advance(250);
    assert_eq!(as_dyn.now_ms(), 1_250);
    clock.advance(u64::MAX);
    assert_eq!(
        clock.now_ms(),
        u64::MAX,
        "advance saturates instead of wrapping"
    );
}

#[test]
fn fixed_ids_hand_out_in_order() {
    let ids = FixedIds::new(vec![session("a"), session("b")]);
    assert_eq!(ids.session_id(), session("a"));
    assert_eq!(ids.session_id(), session("b"));
}

#[test]
#[should_panic(expected = "FixedIds: no session ids left")]
fn fixed_ids_panic_when_used_up() {
    let ids = FixedIds::new(vec![session("a")]);
    let _ = ids.session_id();
    let _ = ids.session_id();
}

// ───────────────────────────── FakeProvider ─────────────────────────────

#[tokio::test(start_paused = true)]
async fn fake_provider_respond_streams_deltas_then_answers() {
    let deltas = vec![
        text_delta("Hel"),
        ModelDelta::Thinking {
            text: "hmm".to_string(),
        },
        ModelDelta::Retry {
            attempt: 2,
            class: FailClass::Transient,
            delay_ms: 500,
        },
    ];
    let provider = FakeProvider::new(vec![FakeReply::Respond {
        deltas: deltas.clone(),
        response: response("Hello"),
    }]);
    assert_eq!(provider.remaining(), 1, "one scripted reply not used yet");
    let (sink, mut rx) = DeltaSink::channel(16);
    let source = CancelSource::new();
    source.cancel();
    assert_eq!(
        provider.stream(request(sink), source.token()).await,
        Ok(response("Hello")),
        "Respond answers even when the call is already cancelled"
    );
    for want in deltas {
        assert_eq!(
            timeout(SOON, rx.recv()).await.expect("a scripted delta"),
            Some(want)
        );
    }
    assert_eq!(
        timeout(SOON, rx.recv())
            .await
            .expect("recorded requests must not keep the caller's sink alive"),
        None
    );
    let requests = provider.requests();
    assert_eq!(requests.len(), 1);
    assert_eq!(requests[0].model, "fake-model");
    assert_eq!(requests[0].system, "sys");
    assert_eq!(provider.remaining(), 0, "the script is used up");
}

#[tokio::test]
async fn fake_provider_yields_after_each_delta_so_a_receiver_keeps_up() {
    let deltas: Vec<ModelDelta> = (0..5).map(|i| text_delta(&i.to_string())).collect();
    let provider = FakeProvider::new(vec![FakeReply::Respond {
        deltas: deltas.clone(),
        response: response("done"),
    }]);
    // 容量 1：一口气交完只会留下最后一条；每交一条就让出一次，接收端每条都能取到。
    let (sink, mut rx) = DeltaSink::channel(1);
    let receiver = tokio::spawn(async move {
        let mut got = Vec::new();
        while let Some(delta) = rx.recv().await {
            got.push(delta);
        }
        got
    });
    assert_eq!(
        provider
            .stream(request(sink), CancelSource::new().token())
            .await,
        Ok(response("done"))
    );
    assert_eq!(
        timeout(SOON, receiver)
            .await
            .expect("the sink is dropped with the request")
            .expect("receiver panicked"),
        deltas,
        "with a capacity of 1, every delta still reaches a receiver on the same runtime"
    );
}

#[tokio::test]
async fn fake_provider_fail_returns_the_scripted_error() {
    let overflow = ModelError {
        class: FailClass::ContextOverflow,
        message: "too long".to_string(),
        usage: Some(sample_usage()),
    };
    let auth = ModelError {
        class: FailClass::Auth,
        message: "bad key".to_string(),
        usage: None,
    };
    let provider = FakeProvider::new(vec![
        FakeReply::Fail {
            error: overflow.clone(),
        },
        FakeReply::Fail {
            error: auth.clone(),
        },
    ]);
    let token = CancelSource::new().token();
    assert_eq!(
        provider
            .stream(request(detached_delta_sink()), token.clone())
            .await,
        Err(overflow)
    );
    assert_eq!(provider.remaining(), 1, "one reply used, one left");
    assert_eq!(
        provider.stream(request(detached_delta_sink()), token).await,
        Err(auth)
    );
    assert_eq!(provider.requests().len(), 2, "every call is recorded");
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test(start_paused = true)]
async fn fake_provider_until_cancelled_waits_for_cancel() {
    let provider = Arc::new(FakeProvider::new(vec![
        FakeReply::UntilCancelled,
        FakeReply::UntilCancelled,
        FakeReply::UntilCancelled,
    ]));
    let cancelled: Result<ModelResponse, ModelError> = Err(ModelError {
        class: FailClass::Cancelled,
        message: "cancelled".to_string(),
        usage: None,
    });

    let source = CancelSource::new();
    let task = tokio::spawn({
        let provider = provider.clone();
        let token = source.token();
        async move { provider.stream(request(detached_delta_sink()), token).await }
    });
    sleep(LONG).await;
    assert!(
        !task.is_finished(),
        "UntilCancelled does not answer before cancel"
    );
    source.cancel();
    assert_eq!(
        timeout(SOON, task)
            .await
            .expect("cancel wakes it")
            .expect("provider task panicked"),
        cancelled
    );

    assert_eq!(
        timeout(
            SOON,
            provider.stream(request(detached_delta_sink()), source.token())
        )
        .await
        .expect("already cancelled: answers at once"),
        cancelled
    );

    let dropped = CancelSource::new();
    let token = dropped.token();
    drop(dropped);
    assert!(
        timeout(LONG, provider.stream(request(detached_delta_sink()), token))
            .await
            .is_err(),
        "source dropped without cancel: UntilCancelled never answers"
    );
    assert_eq!(
        provider.requests().len(),
        3,
        "calls are recorded before they wait"
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test(start_paused = true)]
async fn fake_provider_hang_never_answers_even_when_cancelled() {
    let provider = FakeProvider::new(vec![FakeReply::Hang]);
    let source = CancelSource::new();
    source.cancel();
    assert!(
        timeout(
            LONG,
            provider.stream(request(detached_delta_sink()), source.token())
        )
        .await
        .is_err(),
        "Hang never answers, even when the call is already cancelled"
    );
    let requests = provider.requests();
    assert_eq!(requests.len(), 1, "the request is recorded before it hangs");
    assert_eq!(requests[0].model, "fake-model");
    assert_eq!(provider.remaining(), 0);
}

// ───────────────────────────── FakeCompactor ─────────────────────────────

#[tokio::test]
async fn fake_compactor_answers_from_the_script_then_never_compacts() {
    let draft = CompactionDraft {
        upto: 3,
        summary: vec![text_block("summary")],
        usage: Some(sample_usage()),
    };
    let failure = CompactError {
        message: "summary call failed".to_string(),
        usage: None,
    };
    let compactor = FakeCompactor::new(vec![Ok(Some(draft.clone())), Err(failure.clone())]);
    let provider = Arc::new(FakeProvider::new(Vec::new()));
    let view = vec![ModelMessage::Summary {
        upto: 4,
        summary: vec![text_block("older summary")],
    }];
    let first = compact_ctx(
        vec![3, 5],
        true,
        view.clone(),
        Some(sample_usage()),
        model_caller(provider.clone()),
    );
    let second = compact_ctx(
        Vec::new(),
        false,
        Vec::new(),
        None,
        model_caller(provider.clone()),
    );
    assert_eq!(
        compactor.maybe_compact(&first).await,
        Ok(Some(draft)),
        "the 1st scripted value"
    );
    assert_eq!(
        compactor.maybe_compact(&second).await,
        Err(failure),
        "the 2nd scripted value"
    );
    assert_eq!(
        compactor.maybe_compact(&first).await,
        Ok(None),
        "after the script: Ok(None), no panic"
    );
    let first_call = CompactCall {
        session: session("test-session"),
        cuts: vec![3, 5],
        force: true,
        view,
        usage: Some(sample_usage()),
    };
    let second_call = CompactCall {
        session: session("test-session"),
        cuts: Vec::new(),
        force: false,
        view: Vec::new(),
        usage: None,
    };
    assert_eq!(
        compactor.calls(),
        vec![first_call.clone(), second_call, first_call],
        "every call is recorded in order, the ones after the script too"
    );
    assert!(provider.requests().is_empty(), "it never calls the model");
}

// ───────────────────────────── DiagLog ─────────────────────────────

#[test]
fn diag_log_keeps_every_line_in_order() {
    assert!(
        DiagLog::default().lines().is_empty(),
        "Default is an empty log"
    );
    let log = Arc::new(DiagLog::new());
    assert!(log.lines().is_empty(), "new is an empty log");
    let diagnostics: Arc<dyn Diagnostics> = log.clone();
    diagnostics.line("effect prepare start");
    diagnostics.line("");
    diagnostics.line("effect prepare done 0");
    assert_eq!(
        log.lines(),
        vec![
            "effect prepare start".to_string(),
            String::new(),
            "effect prepare done 0".to_string()
        ],
        "every line as given, in order, empty lines too"
    );
    diagnostics.line("effect prepare start");
    assert_eq!(log.lines().len(), 4, "lines() does not drain");
}

#[tokio::test]
#[should_panic(expected = "FakeProvider: script exhausted (call 2)")]
async fn fake_provider_panics_when_script_is_used_up() {
    let provider = FakeProvider::new(vec![FakeReply::Fail {
        error: ModelError {
            class: FailClass::Invalid,
            message: "only one".to_string(),
            usage: None,
        },
    }]);
    let _ = provider
        .stream(request(detached_delta_sink()), CancelSource::new().token())
        .await;
    assert_eq!(
        provider.remaining(),
        0,
        "nothing left before the second call"
    );
    let _ = provider
        .stream(request(detached_delta_sink()), CancelSource::new().token())
        .await;
}

// ───────────────────────────── FixtureExt ─────────────────────────────

#[tokio::test]
async fn fixture_ext_default_plan_passes_everything_through() {
    let env = mem_env();
    let ext = FixtureExt::new("fx", FixturePlan::default());
    assert_eq!(ext.name(), "fx");

    let actx = assemble_ctx(env.clone(), json!({"k": 1}), Vec::new());
    let assembly = ext.assemble(&actx).await.expect("assemble");
    assert!(assembly.tools.is_empty(), "default assembly has no tools");
    assert_eq!(assembly.prompt, None);
    assert!(!assembly.redacts);

    let hook = hook_ctx(State::new(), env);
    assert_eq!(
        ext.before_model(&hook).await,
        Ok(Vec::new()),
        "default: inject nothing"
    );
    assert_eq!(
        ext.before_tool(&hook, &call_view()).await,
        Ok(Verdict::Allow {
            reason: String::new()
        }),
        "default: allow with an empty reason"
    );
    let src = ContentSource::ToolResult {
        call: CallId("c2_0".to_string()),
        name: "read".to_string(),
    };
    let content = vec![text_block("secret"), text_block("more")];
    assert_eq!(
        ext.before_persist(&hook, src.clone(), content.clone())
            .await,
        Ok(content.clone()),
        "default: content comes back as it is"
    );
    let event = started_event(1, &session("test-session"));
    assert_eq!(ext.on_event(&hook, &event).await, Ok(()));

    assert_eq!(
        ext.hook_calls(),
        vec![
            HookPoint::BeforeModel,
            HookPoint::BeforeTool,
            HookPoint::BeforePersist,
            HookPoint::OnEvent
        ],
        "every hook call is recorded in order; assemble is not a hook point"
    );
    assert_eq!(ext.tool_views(), vec![call_view()]);
    assert_eq!(ext.persist_inputs(), vec![(src, content)]);
    assert_eq!(ext.seen(), vec![event]);
    let assembled = ext.assembled();
    assert_eq!(assembled.len(), 1);
    assert_eq!(assembled[0].session, session("test-session"));
    assert_eq!(assembled[0].config, json!({"k": 1}));
}

#[tokio::test]
async fn fixture_ext_answers_by_plan() {
    let inject = vec![draft("injected")];
    let ext = FixtureExt::new(
        "planned",
        FixturePlan {
            assembly: Assembly {
                tools: Vec::new(),
                prompt: Some("extra prompt".to_string()),
                redacts: true,
                ..Assembly::default()
            },
            inject: inject.clone(),
            verdict: Some(Verdict::Deny {
                reason: "not today".to_string(),
            }),
            redact: true,
            ..FixturePlan::default()
        },
    );
    let env = mem_env();
    let assembly = ext
        .assemble(&assemble_ctx(env.clone(), json!(null), Vec::new()))
        .await
        .expect("assemble");
    assert_eq!(assembly.prompt.as_deref(), Some("extra prompt"));
    assert!(assembly.redacts);

    let hook = hook_ctx(State::new(), env);
    assert_eq!(ext.before_model(&hook).await, Ok(inject.clone()));
    assert_eq!(
        ext.before_model(&hook).await,
        Ok(inject),
        "every call gets the planned drafts again"
    );
    assert_eq!(
        ext.before_tool(&hook, &call_view()).await,
        Ok(Verdict::Deny {
            reason: "not today".to_string()
        })
    );
    let src = ContentSource::Inbound {
        origin: Origin::User,
    };
    let content = vec![text_block("secret"), text_block("more secret")];
    let gone = Block::Gone {
        reason: GoneReason::Redacted,
    };
    assert_eq!(
        ext.before_persist(&hook, src.clone(), content.clone())
            .await,
        Ok(vec![gone.clone(), gone]),
        "redact: every block becomes Gone(Redacted), same count"
    );
    assert_eq!(
        ext.before_persist(&hook, src.clone(), Vec::new()).await,
        Ok(Vec::<Block>::new()),
        "redact: empty content stays empty"
    );
    assert_eq!(
        ext.persist_inputs(),
        vec![(src.clone(), content), (src, Vec::new())],
        "inputs are recorded before redaction"
    );
}

#[tokio::test]
async fn fixture_ext_before_model_fails_by_plan() {
    let ext = FixtureExt::new(
        "fx",
        FixturePlan {
            fail: vec![HookPoint::BeforeModel],
            ..FixturePlan::default()
        },
    );
    let hook = hook_ctx(State::new(), mem_env());
    assert_eq!(
        ext.before_model(&hook).await,
        Err(ExtError {
            message: "fixture fx: before_model failed".to_string()
        })
    );
    assert_eq!(
        ext.hook_calls(),
        vec![HookPoint::BeforeModel],
        "a failing call is recorded too"
    );
}

#[tokio::test]
async fn fixture_ext_hooks_2_to_4_fail_by_plan_with_err_after_recording_the_call() {
    let ext = FixtureExt::new(
        "fx",
        FixturePlan {
            fail: vec![
                HookPoint::BeforeTool,
                HookPoint::BeforePersist,
                HookPoint::OnEvent,
            ],
            ..FixturePlan::default()
        },
    );
    let hook = hook_ctx(State::new(), mem_env());
    let failed = |method: &str| ExtError {
        message: format!("fixture fx: {method} failed"),
    };
    assert_eq!(
        ext.before_tool(&hook, &call_view()).await,
        Err(failed("before_tool")),
        "an Err, not a panic"
    );
    let src = ContentSource::Inbound {
        origin: Origin::User,
    };
    assert_eq!(
        ext.before_persist(&hook, src.clone(), vec![text_block("x")])
            .await,
        Err(failed("before_persist"))
    );
    let event = started_event(1, &session("test-session"));
    assert_eq!(ext.on_event(&hook, &event).await, Err(failed("on_event")));
    assert_eq!(
        ext.hook_calls(),
        vec![
            HookPoint::BeforeTool,
            HookPoint::BeforePersist,
            HookPoint::OnEvent
        ],
        "failing calls are recorded before they fail"
    );
    assert_eq!(ext.tool_views(), vec![call_view()]);
    assert_eq!(ext.persist_inputs(), vec![(src, vec![text_block("x")])]);
    assert_eq!(ext.seen(), vec![event]);
}

#[tokio::test(start_paused = true)]
async fn fixture_ext_hangs_by_plan_and_hang_beats_fail() {
    let all = vec![
        HookPoint::BeforeModel,
        HookPoint::BeforeTool,
        HookPoint::BeforePersist,
        HookPoint::OnEvent,
    ];
    let ext = FixtureExt::new(
        "fx",
        FixturePlan {
            hang: all.clone(),
            fail: all.clone(),
            ..FixturePlan::default()
        },
    );
    let hook = hook_ctx(State::new(), mem_env());
    assert!(
        timeout(LONG, ext.before_model(&hook)).await.is_err(),
        "before_model hangs (hang beats fail)"
    );
    assert!(
        timeout(LONG, ext.before_tool(&hook, &call_view()))
            .await
            .is_err(),
        "before_tool hangs"
    );
    let src = ContentSource::Inbound {
        origin: Origin::User,
    };
    assert!(
        timeout(LONG, ext.before_persist(&hook, src, vec![text_block("x")]))
            .await
            .is_err(),
        "before_persist hangs"
    );
    let event = started_event(1, &session("test-session"));
    assert!(
        timeout(LONG, ext.on_event(&hook, &event)).await.is_err(),
        "on_event hangs"
    );
    assert_eq!(
        ext.hook_calls(),
        all,
        "hanging calls are recorded when they start"
    );
    assert_eq!(ext.tool_views().len(), 1);
    assert_eq!(ext.persist_inputs().len(), 1);
    assert_eq!(ext.seen(), vec![event]);
}

// ───────────────────────────── FakeTool ─────────────────────────────

/// 一个成功的工具结果。
fn ok_outcome(text: &str) -> ToolOutcome {
    ToolOutcome::Ok {
        content: vec![text_block(text)],
        labels: Labels::new(),
    }
}

/// 一次只给脚本动作、不交进度、不报用量的假工具调用。
fn plain_run(action: FakeAction) -> FakeRun {
    FakeRun {
        progress: Vec::new(),
        usage: None,
        action,
    }
}

#[tokio::test]
async fn fake_tool_reports_spec_and_info_and_follows_the_script() {
    let info = CallInfo {
        concurrency: Concurrency::Keyed {
            key: "/work/a.txt".to_string(),
        },
        effect: EffectClass::LocalWrite,
        paths: vec![PathAccess {
            path: "a.txt".to_string(),
            access: Access::Write,
        }],
        summary: "edit a.txt".to_string(),
    };
    let tool = Arc::new(FakeTool::new(
        "edit",
        json!({"type": "object"}),
        FakeInspect::Info(info.clone()),
        vec![
            FakeRun {
                progress: vec!["one".to_string(), "two".to_string()],
                usage: Some(sample_usage()),
                action: FakeAction::Return {
                    outcome: ok_outcome("done"),
                },
            },
            plain_run(FakeAction::Return {
                outcome: ToolOutcome::Error {
                    content: vec![text_block("bad")],
                },
            }),
        ],
    ));
    let as_tool: Arc<dyn Tool> = tool.clone();
    assert_eq!(
        as_tool.spec(),
        ToolSpec {
            name: "edit".to_string(),
            description: "fake tool edit".to_string(),
            parameters: json!({"type": "object"}),
            annotations: None,
        }
    );
    assert_eq!(as_tool.inspect(&json!({"path": "a.txt"})), Ok(info.clone()));
    assert_eq!(
        as_tool.inspect(&json!(null)),
        Ok(info),
        "inspect ignores the arguments"
    );
    assert_eq!(tool.remaining(), 2);

    let (progress, log) = progress_sink();
    let mut ctx = tool_ctx(mem_env(), mem_store());
    ctx.progress = progress;
    assert_eq!(
        as_tool.run(ctx.clone(), json!({"n": 1})).await,
        ok_outcome("done")
    );
    assert_eq!(
        *log.lock().expect("progress log lock"),
        vec!["one", "two"],
        "progress chunks in order"
    );
    let mut reported = sample_usage();
    reported.call = Some(CallId("c3_0".to_string()));
    assert_eq!(
        tool_usage(&ctx),
        Some(reported),
        "usage goes through ctx.add_usage"
    );

    let mut second = tool_ctx(mem_env(), mem_store());
    second.call = CallId("c3_1".to_string());
    assert_eq!(
        as_tool.run(second.clone(), json!({"n": 2})).await,
        ToolOutcome::Error {
            content: vec![text_block("bad")]
        }
    );
    assert_eq!(
        tool_usage(&second),
        None,
        "no usage scripted, none reported"
    );
    assert_eq!(
        tool.runs(),
        vec![
            (CallId("c3_0".to_string()), json!({"n": 1})),
            (CallId("c3_1".to_string()), json!({"n": 2})),
        ],
        "every run is recorded with its call id and arguments, in order"
    );
    assert_eq!(tool.remaining(), 0);
}

#[tokio::test(start_paused = true)]
async fn fake_tool_waits_for_cancel_ignores_cancel_or_panics() {
    let stopped = ToolOutcome::Unknown {
        note: "stopped".to_string(),
    };
    let tool = Arc::new(FakeTool::new(
        "slow",
        json!({}),
        FakeInspect::Info(call_view().info),
        vec![
            plain_run(FakeAction::UntilCancelled {
                outcome: stopped.clone(),
            }),
            plain_run(FakeAction::UntilCancelled {
                outcome: stopped.clone(),
            }),
            plain_run(FakeAction::UntilCancelled {
                outcome: stopped.clone(),
            }),
            plain_run(FakeAction::IgnoreCancel),
            FakeRun {
                progress: Vec::new(),
                usage: Some(sample_usage()),
                action: FakeAction::Panic,
            },
        ],
    ));
    let run = |ctx: ToolCtx, n: u32| {
        let tool = Arc::clone(&tool);
        async move { tool.run(ctx, json!({ "n": n })).await }
    };

    let source = CancelSource::new();
    let mut ctx = tool_ctx(mem_env(), mem_store());
    ctx.cancel = source.token();
    let task = tokio::spawn(run(ctx.clone(), 1));
    sleep(LONG).await;
    assert!(
        !task.is_finished(),
        "UntilCancelled waits for the cancel signal"
    );
    source.cancel();
    assert_eq!(
        timeout(SOON, task)
            .await
            .expect("cancel wakes it")
            .expect("tool task panicked"),
        stopped
    );
    assert_eq!(
        timeout(SOON, run(ctx.clone(), 2)).await,
        Ok(stopped.clone()),
        "UntilCancelled on an already cancelled call returns at once"
    );

    let dropped = CancelSource::new();
    let mut orphan = tool_ctx(mem_env(), mem_store());
    orphan.cancel = dropped.token();
    drop(dropped);
    assert!(
        timeout(LONG, run(orphan, 3)).await.is_err(),
        "source dropped without cancel: UntilCancelled never returns"
    );

    assert_eq!(
        guarded(run(ctx.clone(), 4), Some(Duration::from_millis(2_000))).await,
        Err(GuardFail::TimedOut),
        "IgnoreCancel never returns even though the call is cancelled: the abort grace period runs out"
    );

    let panicking = tool_ctx(mem_env(), mem_store());
    assert_eq!(
        guarded(run(panicking.clone(), 5), None).await,
        Err(GuardFail::Panicked {
            message: "FakeTool slow: scripted panic (call 5)".to_string()
        })
    );
    assert_eq!(
        tool_usage(&panicking).map(|usage| usage.input_tokens),
        Some(1),
        "usage is reported before the scripted panic"
    );
    let numbers: Vec<Json> = tool.runs().into_iter().map(|(_, args)| args).collect();
    let want: Vec<Json> = (1..=5u32).map(|n| json!({ "n": n })).collect();
    assert_eq!(
        numbers, want,
        "runs that wait, hang or panic are recorded too"
    );
    assert_eq!(tool.remaining(), 0);
}

#[test]
fn fake_tool_inspect_can_answer_err() {
    let tool = FakeTool::new(
        "strict",
        json!({}),
        FakeInspect::Error("missing field `path`".to_string()),
        Vec::new(),
    );
    assert_eq!(
        tool.inspect(&json!({})),
        Err("missing field `path`".to_string())
    );
    assert_eq!(
        tool.inspect(&json!({"path": 1})),
        Err("missing field `path`".to_string()),
        "every call, whatever the arguments"
    );
    assert!(tool.runs().is_empty(), "inspect is not recorded as a run");
    assert_eq!(tool.remaining(), 0);
}

#[tokio::test]
async fn fake_tool_inspect_can_panic() {
    let tool = Arc::new(FakeTool::new(
        "broken",
        json!({}),
        FakeInspect::Panic,
        Vec::new(),
    ));
    let inspected = Arc::clone(&tool);
    let args = json!({"path": "a.txt"});
    assert_eq!(
        guarded(async move { inspected.inspect(&args) }, None).await,
        Err(GuardFail::Panicked {
            message: "FakeTool broken: scripted inspect panic".to_string()
        })
    );
    assert_eq!(tool.spec().name, "broken", "spec still works");
}

#[tokio::test]
async fn fake_tool_panics_when_script_is_used_up() {
    let tool = Arc::new(FakeTool::new(
        "once",
        json!({}),
        FakeInspect::Info(call_view().info),
        vec![plain_run(FakeAction::Return {
            outcome: ok_outcome("only"),
        })],
    ));
    let ctx = tool_ctx(mem_env(), mem_store());
    assert_eq!(tool.run(ctx.clone(), json!(1)).await, ok_outcome("only"));
    assert_eq!(tool.remaining(), 0);
    let again = Arc::clone(&tool);
    assert_eq!(
        guarded(async move { again.run(ctx, json!(2)).await }, None).await,
        Err(GuardFail::Panicked {
            message: "FakeTool once: script exhausted (call 2)".to_string()
        })
    );
    assert_eq!(
        tool.runs().len(),
        2,
        "the call that found the script empty is recorded"
    );
}

// ───────────────────────────── MemEnv ─────────────────────────────

#[test]
fn mem_env_resolves_paths_lexically() {
    let env = MemEnv::with_ro_roots(
        PathBuf::from("/work/./"),
        vec![PathBuf::from("/skills"), PathBuf::from("/work/vendor/")],
    );
    assert_eq!(env.root(), Path::new("/work"), "the root is normalized");
    let ok = |path: &str| -> Result<PathBuf, EnvError> { Ok(PathBuf::from(path)) };
    let outside = |path: &str| -> Result<PathBuf, EnvError> {
        Err(EnvError::OutsideRoot {
            path: path.to_string(),
        })
    };
    let read_only = |path: &str| -> Result<PathBuf, EnvError> {
        Err(EnvError::ReadOnly {
            path: path.to_string(),
        })
    };
    assert_eq!(
        env.resolve("a/b.txt", Access::Read),
        ok("/work/a/b.txt"),
        "relative paths join the root"
    );
    assert_eq!(
        env.resolve("./a/../b.txt", Access::Write),
        ok("/work/b.txt"),
        "`.` and `..` are folded"
    );
    assert_eq!(
        env.resolve("", Access::Read),
        ok("/work"),
        "empty path is the root"
    );
    assert_eq!(
        env.resolve("/work", Access::Write),
        ok("/work"),
        "the root itself"
    );
    assert_eq!(
        env.resolve("/work/x/../../work/y", Access::Write),
        ok("/work/y")
    );
    assert_eq!(
        env.resolve("../etc/passwd", Access::Read),
        outside("../etc/passwd")
    );
    assert_eq!(
        env.resolve("/work2/x", Access::Read),
        outside("/work2/x"),
        "prefixes compare by segment"
    );
    assert_eq!(
        env.resolve("/../../x", Access::Read),
        outside("/../../x"),
        "`..` stops at /"
    );
    assert_eq!(
        env.resolve("/skills/s/SKILL.md", Access::Read),
        ok("/skills/s/SKILL.md")
    );
    assert_eq!(
        env.resolve("/skills/s/SKILL.md", Access::Write),
        read_only("/skills/s/SKILL.md")
    );
    assert_eq!(
        env.resolve("/skills", Access::Write),
        read_only("/skills"),
        "the read-only root itself"
    );
    assert_eq!(
        env.resolve("vendor/lib.rs", Access::Read),
        ok("/work/vendor/lib.rs")
    );
    assert_eq!(
        env.resolve("vendor/lib.rs", Access::Write),
        read_only("vendor/lib.rs"),
        "a read-only root inside the root wins"
    );
    assert_eq!(
        env.resolve("vendor2/x", Access::Write),
        ok("/work/vendor2/x")
    );
}

#[tokio::test]
async fn mem_env_files_and_directories() {
    // 错误消息里的路径用本机的分隔符（Windows 上是 `\`）。
    let shown = |path: &str| Path::new(path).display().to_string();
    let env = MemEnv::with_ro_roots(PathBuf::from("/work"), vec![PathBuf::from("/skills")]);
    env.insert_file("a/b.txt", b"hello".to_vec());
    env.insert_file("a/b.txt", b"hello!".to_vec());
    env.insert_file("/skills/s/SKILL.md", b"skill".to_vec());

    let file = Path::new("/work/a/b.txt");
    assert_eq!(
        env.read(file, None).await,
        Ok(b"hello!".to_vec()),
        "insert_file overwrites"
    );
    assert_eq!(
        env.read(Path::new("a/b.txt"), None).await,
        Ok(b"hello!".to_vec()),
        "relative paths join the root"
    );
    assert_eq!(env.read(file, Some(1..3)).await, Ok(b"el".to_vec()));
    assert_eq!(
        env.read(file, Some(4..100)).await,
        Ok(b"o!".to_vec()),
        "a range past the end stops at the end"
    );
    assert_eq!(
        env.read(file, Some(10..20)).await,
        Ok(Vec::new()),
        "a range after the end is empty"
    );
    assert_eq!(
        env.read(Path::new("/skills/s/SKILL.md"), None).await,
        Ok(b"skill".to_vec())
    );
    assert_eq!(
        env.read(Path::new("/work/a"), None).await,
        Err(EnvError::Io {
            message: format!("is a directory: {}", shown("/work/a"))
        })
    );
    assert_eq!(
        env.read(Path::new("/work/missing"), None).await,
        Err(EnvError::NotFound {
            path: shown("/work/missing")
        })
    );

    assert_eq!(env.write(Path::new("/work/a/c.txt"), b"new").await, Ok(()));
    assert_eq!(
        env.write(Path::new("/work/deep/er/d.txt"), b"d").await,
        Ok(()),
        "parents need not exist"
    );
    assert_eq!(
        env.read(Path::new("/work/a/c.txt"), None).await,
        Ok(b"new".to_vec())
    );
    assert_eq!(
        env.write(Path::new("/work/a"), b"x").await,
        Err(EnvError::Io {
            message: format!("is a directory: {}", shown("/work/a"))
        })
    );
    // 这条消息里的路径是 MemEnv 规范化后的键，分隔符跟着本机走。
    let nested_parent = "/work/a/b.txt".replace('/', std::path::MAIN_SEPARATOR_STR);
    assert_eq!(
        env.write(Path::new("/work/a/b.txt/x"), b"x").await,
        Err(EnvError::Io {
            message: format!("not a directory: {nested_parent}")
        })
    );

    let file_meta = |len: u64| -> Result<FileMeta, EnvError> {
        Ok(FileMeta {
            kind: FileKind::File,
            len,
        })
    };
    let dir_meta: Result<FileMeta, EnvError> = Ok(FileMeta {
        kind: FileKind::Dir,
        len: 0,
    });
    assert_eq!(env.metadata(file).await, file_meta(6));
    assert_eq!(
        env.metadata(Path::new("/work/a")).await,
        dir_meta,
        "a parent of a file is a directory"
    );
    assert_eq!(env.metadata(Path::new("/work/deep/er")).await, dir_meta);
    assert_eq!(
        env.metadata(Path::new("/work")).await,
        dir_meta,
        "the root is a directory"
    );
    assert_eq!(
        env.metadata(Path::new("/")).await,
        dir_meta,
        "a parent of the root is a directory"
    );
    assert_eq!(
        env.metadata(Path::new("/skills")).await,
        dir_meta,
        "a read-only root is a directory"
    );
    assert_eq!(
        env.metadata(Path::new("/nope")).await,
        Err(EnvError::NotFound {
            path: shown("/nope")
        })
    );

    let entry = |name: &str, kind: FileKind| DirEntry {
        name: name.to_string(),
        kind,
    };
    assert_eq!(
        env.read_dir(Path::new("/work")).await,
        Ok(vec![
            entry("a", FileKind::Dir),
            entry("deep", FileKind::Dir)
        ])
    );
    assert_eq!(
        env.read_dir(Path::new("/work/a")).await,
        Ok(vec![
            entry("b.txt", FileKind::File),
            entry("c.txt", FileKind::File)
        ])
    );
    assert_eq!(
        env.read_dir(Path::new("/")).await,
        Ok(vec![
            entry("skills", FileKind::Dir),
            entry("work", FileKind::Dir)
        ]),
        "sorted by name"
    );
    assert_eq!(
        env.read_dir(file).await,
        Err(EnvError::Io {
            message: format!("not a directory: {}", shown("/work/a/b.txt"))
        })
    );
    assert_eq!(
        env.read_dir(Path::new("/work/none")).await,
        Err(EnvError::NotFound {
            path: shown("/work/none")
        })
    );
}

#[test]
#[should_panic(expected = "MemEnv: cannot insert file")]
fn mem_env_insert_file_rejects_a_directory_path() {
    let env = MemEnv::new(PathBuf::from("/work"));
    env.insert_file("a/b.txt", b"x".to_vec());
    env.insert_file("a", b"y".to_vec());
}

#[tokio::test]
async fn mem_env_exec_follows_the_script() {
    let env = MemEnv::new(PathBuf::from("/work"));
    let loud = ExecStatus {
        code: Some(0),
        timed_out: false,
        cancelled: false,
        output: Captured {
            head: b"head".to_vec(),
            tail: b"tail".to_vec(),
            total_bytes: 8,
        },
    };
    let quiet = ExecStatus {
        code: Some(1),
        timed_out: false,
        cancelled: false,
        output: Captured::default(),
    };
    let spawn_error = EnvError::Spawn {
        message: "no such program".to_string(),
    };
    env.push_exec(loud.clone());
    env.push_exec_error(spawn_error.clone());
    env.push_exec(quiet.clone());
    assert_eq!(env.remaining(), 3, "three scripted entries");

    let (stdin_tx, stdin_rx) = mpsc::channel(1);
    stdin_tx.send(b"input".to_vec()).await.expect("send stdin");
    let mut first = exec_spec("echo", &["hi"]);
    first.stdin = Some(stdin_rx);

    let (out, mut rx) = OutputSink::channel(4);
    let cancelled = CancelSource::new();
    cancelled.cancel();
    assert_eq!(
        timeout(SOON, env.exec(first, out.clone(), cancelled.token()))
            .await
            .expect("first exec must not block on output capacity"),
        Ok(loud),
        "first scripted result; cancel is ignored"
    );
    assert_eq!(
        timeout(
            SOON,
            env.exec(
                exec_spec("missing", &[]),
                out.clone(),
                CancelSource::new().token()
            )
        )
        .await
        .expect("second exec must not block"),
        Err(spawn_error),
        "second scripted result is an error"
    );
    assert_eq!(
        timeout(
            SOON,
            env.exec(exec_spec("false", &[]), out, CancelSource::new().token())
        )
        .await
        .expect("third exec must not block"),
        Ok(quiet)
    );
    assert_eq!(
        timeout(SOON, rx.recv()).await.expect("head recv timed out"),
        Some((OutputStream::Stdout, b"head".to_vec())),
        "head goes to out first"
    );
    assert_eq!(
        timeout(SOON, rx.recv()).await.expect("tail recv timed out"),
        Some((OutputStream::Stdout, b"tail".to_vec())),
        "then tail"
    );
    assert_eq!(
        timeout(SOON, rx.recv()).await.expect("end recv timed out"),
        None,
        "errors and empty output send nothing"
    );
    assert_eq!(env.remaining(), 0, "the script is used up");

    let mut specs = env.take_execs();
    let commands: Vec<ExecCommand> = specs.iter().map(|spec| spec.command.clone()).collect();
    assert_eq!(
        commands,
        [
            exec_spec("echo", &["hi"]).command,
            exec_spec("missing", &[]).command,
            exec_spec("false", &[]).command
        ],
        "every exec is recorded in order, program and arguments as given"
    );
    let mut stdin = specs[0].stdin.take().expect("the stdin receiver is kept");
    assert_eq!(
        stdin.recv().await,
        Some(b"input".to_vec()),
        "the test can read what was meant for stdin"
    );
    assert!(env.take_execs().is_empty(), "take_execs takes everything");
}

#[tokio::test]
async fn mem_env_exec_records_shell_and_program_commands_as_given() {
    let env = MemEnv::new(PathBuf::from("/work"));
    let ok = ExecStatus {
        code: Some(0),
        timed_out: false,
        cancelled: false,
        output: Captured::default(),
    };
    env.push_exec(ok.clone());
    env.push_exec(ok.clone());
    let shell = ExecCommand::Shell {
        command: "cd src && ls -la | head -n 3".to_string(),
    };
    let program = ExecCommand::Program {
        program: "node".to_string(),
        args: vec![
            "server.js".to_string(),
            "a b".to_string(),
            "$HOME".to_string(),
        ],
    };
    let mut shell_spec = command_spec(shell.clone());
    shell_spec.cwd = Some("sub".to_string());

    let (out, _rx) = OutputSink::channel(1);
    assert_eq!(
        env.exec(shell_spec, out.clone(), CancelSource::new().token())
            .await,
        Ok(ok.clone()),
        "a Shell command is answered from the script like any other"
    );
    assert_eq!(
        env.exec(
            command_spec(program.clone()),
            out,
            CancelSource::new().token()
        )
        .await,
        Ok(ok)
    );

    let specs = env.take_execs();
    assert_eq!(specs.len(), 2, "both commands are recorded");
    assert_eq!(
        specs[0].command, shell,
        "the Shell command line is recorded as given"
    );
    assert_eq!(specs[0].cwd.as_deref(), Some("sub"), "so is its cwd");
    assert_eq!(
        specs[1].command, program,
        "the Program command keeps its program and arguments as given"
    );
    assert_eq!(specs[1].cwd, None);
}

#[tokio::test(start_paused = true)]
async fn mem_env_exec_script_sends_stderr_and_can_wait_for_cancel() {
    let env = Arc::new(MemEnv::new(PathBuf::from("/work")));
    let done = ExecStatus {
        code: Some(2),
        timed_out: false,
        cancelled: false,
        output: Captured {
            head: b"outerr".to_vec(),
            tail: Vec::new(),
            total_bytes: 6,
        },
    };
    let killed = ExecStatus {
        code: None,
        timed_out: false,
        cancelled: true,
        output: Captured::default(),
    };
    let spawn_error = EnvError::Spawn {
        message: "no such program".to_string(),
    };
    env.push_script(ExecScript::Finish {
        segments: vec![
            (OutputStream::Stdout, b"out".to_vec()),
            (OutputStream::Stderr, b"err".to_vec()),
            (OutputStream::Stderr, Vec::new()),
        ],
        status: done.clone(),
    });
    env.push_script(ExecScript::UntilCancelled {
        segments: vec![(OutputStream::Stderr, b"working".to_vec())],
        status: killed.clone(),
    });
    env.push_script(ExecScript::UntilCancelled {
        segments: Vec::new(),
        status: killed.clone(),
    });
    env.push_script(ExecScript::Fail {
        error: spawn_error.clone(),
    });
    env.push_script(ExecScript::UntilCancelled {
        segments: Vec::new(),
        status: killed.clone(),
    });
    assert_eq!(env.remaining(), 5);

    let (out, mut rx) = OutputSink::channel(8);
    assert_eq!(
        timeout(
            SOON,
            env.exec(
                exec_spec("sh", &[]),
                out.clone(),
                CancelSource::new().token()
            )
        )
        .await
        .expect("first script exec must not block on output capacity"),
        Ok(done)
    );
    assert_eq!(
        timeout(SOON, rx.recv()).await.expect("out recv timed out"),
        Some((OutputStream::Stdout, b"out".to_vec()))
    );
    assert_eq!(
        timeout(SOON, rx.recv()).await.expect("err recv timed out"),
        Some((OutputStream::Stderr, b"err".to_vec())),
        "stderr segments are tagged Stderr"
    );
    assert_eq!(
        timeout(SOON, rx.recv())
            .await
            .expect("empty recv timed out"),
        Some((OutputStream::Stderr, Vec::new())),
        "an empty segment is sent as given"
    );

    let source = CancelSource::new();
    let task = tokio::spawn({
        let env = Arc::clone(&env);
        let out = out.clone();
        let token = source.token();
        async move { env.exec(exec_spec("sleep", &["9"]), out, token).await }
    });
    sleep(LONG).await;
    assert!(
        !task.is_finished(),
        "UntilCancelled waits for the cancel signal"
    );
    assert_eq!(
        timeout(SOON, rx.recv())
            .await
            .expect("working recv timed out"),
        Some((OutputStream::Stderr, b"working".to_vec())),
        "segments are sent before it starts waiting"
    );
    source.cancel();
    assert_eq!(
        timeout(SOON, task)
            .await
            .expect("cancel wakes it")
            .expect("exec task panicked"),
        Ok(killed.clone())
    );
    assert_eq!(
        timeout(
            SOON,
            env.exec(exec_spec("sleep", &["1"]), out.clone(), source.token())
        )
        .await,
        Ok(Ok(killed)),
        "already cancelled: returns at once"
    );
    assert_eq!(
        env.exec(exec_spec("missing", &[]), out.clone(), source.token())
            .await,
        Err(spawn_error)
    );

    let dropped = CancelSource::new();
    let token = dropped.token();
    drop(dropped);
    assert!(
        timeout(LONG, env.exec(exec_spec("hang", &[]), out, token))
            .await
            .is_err(),
        "source dropped without cancel: UntilCancelled never returns"
    );
    assert_eq!(env.remaining(), 0);
    assert_eq!(
        env.take_execs().len(),
        5,
        "every exec is recorded, including the one that never returned"
    );
}

#[tokio::test]
async fn mem_env_alias_acts_like_a_symlink() {
    let env = MemEnv::with_ro_roots(PathBuf::from("/work"), vec![PathBuf::from("/skills")]);
    env.alias("docs", "real-docs");
    env.alias("escape", "/etc");
    env.alias("skill", "/skills/s");
    env.alias("docs/inner", "/elsewhere");
    env.insert_file("real-docs/a.md", b"doc".to_vec());
    env.insert_file("/skills/s/SKILL.md", b"skill".to_vec());

    assert_eq!(
        env.resolve("docs/a.md", Access::Read),
        Ok(PathBuf::from("/work/real-docs/a.md")),
        "resolve returns the real path, not the one asked for"
    );
    assert_eq!(
        env.resolve("docs", Access::Write),
        Ok(PathBuf::from("/work/real-docs")),
        "the alias itself"
    );
    assert_eq!(
        env.resolve("escape/passwd", Access::Read),
        Err(EnvError::OutsideRoot {
            path: "escape/passwd".to_string()
        }),
        "an alias that points outside the root is refused"
    );
    assert_eq!(
        env.resolve("docs/inner/x", Access::Read),
        Err(EnvError::OutsideRoot {
            path: "docs/inner/x".to_string()
        }),
        "the alias with the most segments wins"
    );
    assert_eq!(
        env.resolve("skill/SKILL.md", Access::Read),
        Ok(PathBuf::from("/skills/s/SKILL.md"))
    );
    assert_eq!(
        env.resolve("skill/SKILL.md", Access::Write),
        Err(EnvError::ReadOnly {
            path: "skill/SKILL.md".to_string()
        }),
        "read-only roots are checked on the real path"
    );
    assert_eq!(
        env.resolve("docs2/x", Access::Read),
        Ok(PathBuf::from("/work/docs2/x")),
        "aliases compare by segment"
    );

    assert_eq!(
        env.read(Path::new("/work/docs/a.md"), None).await,
        Ok(b"doc".to_vec()),
        "reads follow the alias"
    );
    assert_eq!(env.write(Path::new("docs/b.md"), b"new").await, Ok(()));
    assert_eq!(
        env.read(Path::new("/work/real-docs/b.md"), None).await,
        Ok(b"new".to_vec()),
        "writes land at the real path"
    );
    assert_eq!(
        env.metadata(Path::new("/work/docs")).await,
        Ok(FileMeta {
            kind: FileKind::Dir,
            len: 0
        })
    );
    assert_eq!(
        env.read_dir(Path::new("/work")).await,
        Ok(vec![DirEntry {
            name: "real-docs".to_string(),
            kind: FileKind::Dir,
        }]),
        "the alias itself is not listed"
    );
    env.alias("docs", "other");
    assert_eq!(
        env.resolve("docs/a.md", Access::Read),
        Ok(PathBuf::from("/work/other/a.md")),
        "adding the same alias again replaces it"
    );
}

#[tokio::test]
#[should_panic(expected = "MemEnv: no scripted exec result left (call 1)")]
async fn mem_env_exec_panics_when_script_is_used_up() {
    let env = MemEnv::new(PathBuf::from("/work"));
    let (out, _rx) = OutputSink::channel(1);
    let _ = env
        .exec(exec_spec("echo", &[]), out, CancelSource::new().token())
        .await;
}

// ───────────────────────────── MemStore ─────────────────────────────

#[test]
fn is_session_id_accepts_g12_and_refuses_windows_device_names() {
    let longest = "a".repeat(64);
    for good in [
        longest.as_str(),
        "0",
        "az09_-",
        "con1",
        "com10",
        "null",
        "aux-1",
    ] {
        assert!(is_session_id(good), "{good:?} is a session id");
    }
    let too_long = "a".repeat(65);
    for bad in [
        "",
        "a b",
        "a/b",
        "../x",
        "é",
        "a.b",
        "Ab",
        "CON",
        "-a",
        "_a",
        too_long.as_str(),
    ] {
        assert!(!is_session_id(bad), "{bad:?} does not match the format");
    }
    let devices = ["con", "prn", "aux", "nul"]
        .into_iter()
        .map(String::from)
        .chain((1..=9).flat_map(|n| [format!("com{n}"), format!("lpt{n}")]));
    for device in devices {
        assert!(
            !is_session_id(&device),
            "{device:?} is a Windows device name"
        );
    }
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn mem_store_passes_the_store_suite() {
    run_store_suite(|| -> Arc<dyn Store> { Arc::new(MemStore::new()) }).await;
}

#[tokio::test]
#[should_panic(expected = "store suite must run on a multi-thread tokio runtime")]
async fn store_suite_refuses_a_current_thread_runtime() {
    run_store_suite(|| -> Arc<dyn Store> { Arc::new(MemStore::new()) }).await;
}

#[tokio::test]
async fn mem_store_fail_append_injects_one_failure() {
    let store = MemStore::new();
    let id = session("s-1");
    store.create(&id).await.expect("create");
    store
        .append(&id, 0, &[started_event(1, &id)])
        .await
        .expect("append before any injection");
    let injected: Result<(), StoreError> = Err(StoreError::Io {
        message: "MemStore: injected append failure".to_string(),
    });
    store.fail_append(2);
    assert_eq!(
        store
            .append(&id, 1, &[inbound_event(2, vec![text_block("a")])])
            .await,
        Ok(()),
        "the 1st append after fail_append(2) works"
    );
    assert_eq!(
        store
            .append(&id, 2, &[inbound_event(3, vec![text_block("b")])])
            .await,
        injected,
        "the 2nd one fails"
    );
    assert_eq!(
        store.read(&id, 1).await.map(|events| events.len()),
        Ok(2),
        "the failed append stored nothing"
    );
    assert_eq!(
        store
            .append(&id, 2, &[inbound_event(3, vec![text_block("b")])])
            .await,
        Ok(()),
        "only one failure is injected"
    );
    store.fail_append(1);
    store.fail_append(0);
    assert_eq!(
        store
            .append(&id, 3, &[inbound_event(4, vec![text_block("c")])])
            .await,
        Ok(()),
        "fail_append(0) replaces the earlier setting with no injection"
    );
    store.fail_append(1);
    assert_eq!(
        store.append(&session("../x"), 0, &[]).await,
        injected,
        "the chosen call fails whatever its arguments"
    );
    assert_eq!(store.read(&id, 1).await.map(|events| events.len()), Ok(4));
}

#[tokio::test]
async fn mem_store_panic_append_injects_one_panic_on_the_shared_count() {
    let store = Arc::new(MemStore::new());
    let id = session("s-1");
    store.create(&id).await.expect("create");
    store
        .append(&id, 0, &[started_event(1, &id)])
        .await
        .expect("append before any injection");
    store.panic_append(2);
    store.fail_append(3);
    assert_eq!(
        store
            .append(&id, 1, &[inbound_event(2, vec![text_block("a")])])
            .await,
        Ok(()),
        "the 1st append after panic_append(2) works"
    );
    let joined = tokio::spawn({
        let store = store.clone();
        let id = id.clone();
        async move {
            store
                .append(&id, 2, &[inbound_event(3, vec![text_block("b")])])
                .await
        }
    })
    .await;
    let error = joined.expect_err("the 2nd append panics");
    assert!(error.is_panic(), "a panic, not a cancelled task");
    let payload = error.into_panic();
    let message = payload
        .downcast_ref::<&str>()
        .map(|text| text.to_string())
        .or_else(|| payload.downcast_ref::<String>().cloned());
    assert_eq!(message.as_deref(), Some("MemStore: injected append panic"));
    assert_eq!(
        store.read(&id, 1).await.map(|events| events.len()),
        Ok(2),
        "the panicking append stored nothing"
    );
    assert_eq!(
        store
            .append(&id, 2, &[inbound_event(3, vec![text_block("b")])])
            .await,
        Err(StoreError::Io {
            message: "MemStore: injected append failure".to_string(),
        }),
        "fail_append(3) counts the same calls: the one right after the panic"
    );
    assert_eq!(
        store
            .append(&id, 2, &[inbound_event(3, vec![text_block("b")])])
            .await,
        Ok(()),
        "only one panic is injected; the store still works after it"
    );
    store.panic_append(1);
    store.panic_append(0);
    assert_eq!(
        store
            .append(&id, 3, &[inbound_event(4, vec![text_block("c")])])
            .await,
        Ok(()),
        "panic_append(0) replaces the earlier setting with no injection"
    );
    assert_eq!(store.read(&id, 1).await.map(|events| events.len()), Ok(4));
}

#[tokio::test]
async fn mem_store_blob_quota_is_per_session() {
    let store = MemStore::with_blob_limits(10, 10);
    let a = session("s-a");
    let b = session("s-b");
    store.create(&a).await.expect("create s-a");
    store.create(&b).await.expect("create s-b");
    let meta = || BlobMeta {
        media_type: "text/plain".to_string(),
    };
    store
        .put_blob(&a, b"12345", meta())
        .await
        .expect("5 of 10 bytes");
    store
        .put_blob(&a, b"67890", meta())
        .await
        .expect("exactly at the limit is allowed");
    store
        .put_blob(&a, b"12345", meta())
        .await
        .expect("the same bytes again take no extra room");
    assert_eq!(
        store.put_blob(&a, b"x", meta()).await,
        Err(StoreError::BlobQuota { limit: 10 }),
        "one byte over the limit"
    );
    let x = store
        .put_blob(&b, b"x", meta())
        .await
        .expect("another session has its own quota");
    assert_eq!(
        store.get_blob(&a, &x, None).await,
        Ok(BlobRead::Gone(GoneReason::NotKept)),
        "the refused blob was not stored"
    );
    assert_eq!(
        store.get_blob(&b, &x, None).await,
        Ok(BlobRead::Bytes(b"x".to_vec()))
    );
}

#[tokio::test]
async fn mem_store_blob_max_refuses_one_large_blob() {
    let store = MemStore::with_blob_limits(4, 6);
    let id = session("s-1");
    let meta = || BlobMeta {
        media_type: "text/plain".to_string(),
    };
    assert_eq!(
        store.put_blob(&session("Bad"), b"12345", meta()).await,
        Err(StoreError::BadSessionId {
            id: "Bad".to_string()
        }),
        "the id format is checked first"
    );
    assert_eq!(
        store.put_blob(&id, b"12345", meta()).await,
        Err(StoreError::NotFound { id: id.clone() }),
        "then whether the session exists"
    );
    store.create(&id).await.expect("create s-1");
    let four = store
        .put_blob(&id, b"1234", meta())
        .await
        .expect("exactly at the per-blob limit is allowed");
    assert_eq!(
        store.put_blob(&id, b"12345", meta()).await,
        Err(StoreError::BlobTooLarge { limit: 4 }),
        "one byte over the per-blob limit"
    );
    assert_eq!(
        store.put_blob(&id, b"abcdefg", meta()).await,
        Err(StoreError::BlobTooLarge { limit: 4 }),
        "over both limits: the per-blob limit is checked before the quota"
    );
    store
        .put_blob(&id, b"ab", meta())
        .await
        .expect("a small blob still fits: 6 of 6 bytes");
    assert_eq!(
        store.put_blob(&id, b"c", meta()).await,
        Err(StoreError::BlobQuota { limit: 6 }),
        "the quota still applies to blobs under the per-blob limit"
    );

    let other = MemStore::new();
    other
        .create(&id)
        .await
        .expect("create s-1 in a default store");
    let refused = other
        .put_blob(&id, b"12345", meta())
        .await
        .expect("the default per-blob limit is far above 5 bytes");
    assert_eq!(
        store.get_blob(&id, &refused, None).await,
        Ok(BlobRead::Gone(GoneReason::NotKept)),
        "the refused blob was not stored"
    );
    assert_eq!(
        store.get_blob(&id, &four, None).await,
        Ok(BlobRead::Bytes(b"1234".to_vec()))
    );
}

#[tokio::test]
async fn mem_store_default_and_newer_log_version() {
    let store = MemStore::default();
    assert_eq!(
        store.list().await,
        Ok(Vec::new()),
        "Default is an empty store"
    );
    let id = session("s-1");
    store.create(&id).await.expect("create");
    let mut newer = started_event(1, &id);
    newer.v = LOG_VERSION + 1;
    assert_eq!(
        store.append(&id, 0, &[newer]).await,
        Ok(()),
        "append stores events as they are"
    );
    assert_eq!(
        store.read(&id, 1).await,
        Err(StoreError::UnsupportedLogVersion { v: LOG_VERSION + 1 }),
        "reading an event newer than LOG_VERSION is refused"
    );
}

// ───────────────────────────── guarded ─────────────────────────────

#[tokio::test(start_paused = true)]
async fn guarded_returns_the_value_with_and_without_a_limit() {
    assert_eq!(guarded(async { 7 }, None).await, Ok(7));
    assert_eq!(guarded(async { 8 }, Some(SOON)).await, Ok(8));
    let slow_but_in_time = async {
        sleep(Duration::from_millis(500)).await;
        9
    };
    assert_eq!(
        guarded(slow_but_in_time, Some(SOON)).await,
        Ok(9),
        "finishing before the limit is fine"
    );
}

#[tokio::test]
async fn guarded_turns_a_str_panic_into_panicked() {
    let result: Result<(), GuardFail> = guarded(
        async {
            panic!("plain text");
        },
        None,
    )
    .await;
    assert_eq!(
        result,
        Err(GuardFail::Panicked {
            message: "plain text".to_string()
        })
    );
}

#[tokio::test]
async fn guarded_turns_a_string_panic_into_panicked() {
    let call = 3;
    let result: Result<(), GuardFail> = guarded(
        async move {
            panic!("tool {call} failed");
        },
        None,
    )
    .await;
    assert_eq!(
        result,
        Err(GuardFail::Panicked {
            message: "tool 3 failed".to_string()
        })
    );
}

#[tokio::test]
async fn guarded_turns_a_non_text_panic_into_the_fixed_text() {
    let result: Result<(), GuardFail> = guarded(
        async {
            std::panic::panic_any(7u32);
        },
        None,
    )
    .await;
    assert_eq!(
        result,
        Err(GuardFail::Panicked {
            message: PANIC_NOT_TEXT.to_string()
        })
    );
    assert_eq!(PANIC_NOT_TEXT, "panic with a non-text payload");
}

#[tokio::test(start_paused = true)]
async fn guarded_times_out_under_a_paused_clock_and_stops_the_task() {
    let finished = Arc::new(AtomicBool::new(false));
    let flag = Arc::clone(&finished);
    let slow = async move {
        sleep(Duration::from_secs(10)).await;
        flag.store(true, Ordering::SeqCst);
        5
    };
    assert_eq!(guarded(slow, Some(SOON)).await, Err(GuardFail::TimedOut));
    sleep(LONG).await;
    assert!(
        !finished.load(Ordering::SeqCst),
        "the timed-out task was aborted: it never got past its sleep"
    );
}

#[tokio::test(start_paused = true)]
async fn dropping_the_guarded_future_aborts_the_task() {
    let finished = Arc::new(AtomicBool::new(false));
    let flag = Arc::clone(&finished);
    let slow = async move {
        sleep(Duration::from_secs(10)).await;
        flag.store(true, Ordering::SeqCst);
    };
    assert!(
        timeout(SOON, guarded(slow, None)).await.is_err(),
        "no limit: guarded waits, so the outer timeout drops it"
    );
    sleep(LONG).await;
    assert!(
        !finished.load(Ordering::SeqCst),
        "dropping the guarded future aborted its task"
    );
}

#[tokio::test]
async fn guarded_sync_call_that_panics() {
    let inspect = |args: &Json| -> Result<u32, String> {
        if args.is_null() {
            panic!("inspect got null");
        }
        Ok(1)
    };
    let args = json!(null);
    assert_eq!(
        guarded(async move { inspect(&args) }, None).await,
        Err(GuardFail::Panicked {
            message: "inspect got null".to_string()
        })
    );
    let args = json!({"path": "a.txt"});
    assert_eq!(
        guarded(async move { inspect(&args) }, None).await,
        Ok(Ok(1)),
        "the same sync call without a panic"
    );
}

/// `dispatch_log` 只在不是同一个 `Arc`（`Arc::ptr_eq` 不成立）时记一次拷贝：
/// 给它 `Arc::clone` 的计数是 0，给它内容相同、另外新建的 `Arc` 的计数是 1。
#[test]
fn dispatch_copy_is_counted() {
    let _ = take_copy_stats();
    let snap: Arc<Vec<Event>> = Arc::new(Vec::new());
    let shared = Arc::clone(&snap);
    dispatch_log(&shared, &snap);
    assert_eq!(
        take_copy_stats().dispatch_copies,
        0,
        "dispatch_copy_is_counted: Arc::clone 的同一个 Arc 不该记拷贝"
    );
    let separate: Arc<Vec<Event>> = Arc::new(snap.as_ref().clone());
    dispatch_log(&separate, &snap);
    assert_eq!(
        take_copy_stats().dispatch_copies,
        1,
        "dispatch_copy_is_counted: 内容相同、另外新建的 Arc 要记一次拷贝"
    );
}
