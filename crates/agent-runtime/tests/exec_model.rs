//! `CallModel` 执行器的测试（4.5、T3、T4、R10）：直接构造 effect 调 `effects::model::model`，检查拼出来的请求、
//! 转发的增量和诊断、回给内核的输入。不联网、不读真实时间（超时和宽限用暂停时钟）。

use std::collections::BTreeMap;
use std::ops::Range;
use std::path::PathBuf;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;
use std::time::Duration;

use async_trait::async_trait;
use serde_json::json;
use tokio::time::{sleep, timeout};

use agent_runtime::effects::model::model;
use agent_runtime::testkit::{
    effect_ctx, emitter, DiagLog, FakeInspect, FakeProvider, FakeReply, FakeTool, MemEnv, MemStore,
};
use agent_runtime::{
    BlobMeta, BlobRead, BlobRef, Blobs, Block, CallId, CancelSource, CancelToken, Effect,
    EffectCtx, Env, Event, EventBody, FailClass, GoneReason, Input, Labels, Limits, ModelDelta,
    ModelError, ModelMessage, ModelRequest, ModelResponse, Names, Origin, Progress, Provider,
    ResultStatus, Seq, SessionId, SessionMeta, StopReason, Store, StoreError, ToolSlot, Update,
    Usage, WriterLock, LOG_VERSION,
};

/// 不该等的操作的上限（虚拟时间）。
const SOON: Duration = Duration::from_secs(1);

/// 会话编号（和 `testkit::effect_ctx` 的固定值一致）。
fn session() -> SessionId {
    SessionId("test-session".to_string())
}

/// 一份用量。
fn sample_usage() -> Usage {
    Usage {
        model: "fake".to_string(),
        served_by: "fake-1".to_string(),
        input_tokens: 1,
        output_tokens: 2,
        cache_read: 3,
        cache_write: 4,
        context_used: 5,
        context_window: 100,
        cost_micros: 6,
        call: None,
    }
}

/// 一条只有文字的回答。
fn respond(text: &str) -> ModelResponse {
    ModelResponse {
        content: vec![Block::Text {
            text: text.to_string(),
        }],
        stop: StopReason::EndTurn,
        served_by: "fake-1".to_string(),
        usage: sample_usage(),
    }
}

/// 空的内存 Store。
fn mem_store() -> Arc<dyn Store> {
    Arc::new(MemStore::new())
}

/// 根目录是 `/work` 的空 `MemEnv`。
fn mem_env() -> Arc<dyn Env> {
    Arc::new(MemEnv::new(PathBuf::from("/work")))
}

/// 一个带默认 provider 的执行器上下文；`provider` 字段由测试换成自己的。
fn model_ctx() -> (EffectCtx, Arc<dyn Store>) {
    let store = mem_store();
    let ctx = effect_ctx(mem_env(), store.clone());
    (ctx, store)
}

/// 一条事件。
fn event(seq: Seq, body: EventBody) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1_000 + seq,
        body,
    }
}

/// 第一条事件 `SessionStarted`。
fn started(seq: Seq) -> Event {
    event(
        seq,
        EventBody::SessionStarted {
            session: session(),
            root: "/work".to_string(),
            names: Names::default(),
            limits: Limits::default(),
            labels: Labels::new(),
        },
    )
}

/// 一条用户消息 `Inbound`。
fn inbound(seq: Seq, content: Vec<Block>) -> Event {
    event(
        seq,
        EventBody::Inbound {
            origin: Origin::User,
            content,
            labels: Labels::new(),
            request_id: None,
        },
    )
}

/// 一条助手消息。
fn assistant(seq: Seq, content: Vec<Block>) -> Event {
    event(
        seq,
        EventBody::AssistantMessage {
            content,
            stop: StopReason::ToolUse,
            model: "fake".to_string(),
            upto: seq - 1,
            labels: Labels::new(),
        },
    )
}

/// 一条工具结果。
fn tool_result(seq: Seq, call: CallId, status: ResultStatus, content: Vec<Block>) -> Event {
    event(
        seq,
        EventBody::ToolResult {
            call,
            status,
            content,
            labels: Labels::new(),
        },
    )
}

/// 读走订阅里全部进度，按顺序。
async fn drain_progress(rx: &mut tokio::sync::broadcast::Receiver<Update>) -> Vec<Progress> {
    let mut out = Vec::new();
    while let Ok(update) = rx.recv().await {
        if let Update::Progress { progress } = update {
            out.push(progress);
        }
    }
    out
}

#[tokio::test]
async fn done_maps_fields() {
    let (mut ctx, _store) = model_ctx();
    ctx.log = Arc::new(vec![
        started(1),
        inbound(
            2,
            vec![Block::Text {
                text: "hi".to_string(),
            }],
        ),
    ]);
    ctx.system = "SYS".to_string();
    let usage = sample_usage();
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas: vec![],
        response: ModelResponse {
            content: vec![Block::Text {
                text: "hello".to_string(),
            }],
            stop: StopReason::EndTurn,
            served_by: "fake-1".to_string(),
            usage: usage.clone(),
        },
    }]));
    ctx.provider = provider.clone();

    let result = model(ctx, Effect::CallModel { epoch: 2, upto: 2 }).await;

    assert_eq!(
        result,
        Input::ModelDone {
            epoch: 2,
            upto: 2,
            content: vec![Block::Text {
                text: "hello".to_string()
            }],
            stop: StopReason::EndTurn,
            usage: usage.clone(),
            model: "fake".to_string(),
            served_by: "fake-1".to_string(),
            labels: Labels::new(),
        }
    );
    let requests = provider.requests();
    assert_eq!(requests.len(), 1);
    assert_eq!(requests[0].system, "SYS");
    assert!(requests[0].tools.is_empty());
    assert_eq!(
        requests[0].messages,
        vec![ModelMessage::Inbound {
            seq: 2,
            origin: Origin::User,
            content: vec![Block::Text {
                text: "hi".to_string()
            }],
        }]
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn deltas_forwarded() {
    let (mut ctx, _store) = model_ctx();
    ctx.log = Arc::new(vec![
        started(1),
        inbound(
            2,
            vec![Block::Text {
                text: "hi".to_string(),
            }],
        ),
    ]);
    let mut rx = ctx.updates.subscribe();
    ctx.provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas: vec![
            ModelDelta::Text {
                text: "he".to_string(),
            },
            ModelDelta::Thinking {
                text: "t".to_string(),
            },
            ModelDelta::Text {
                text: "llo".to_string(),
            },
        ],
        response: respond("hello"),
    }]));

    let result = model(ctx, Effect::CallModel { epoch: 2, upto: 2 }).await;
    assert!(matches!(result, Input::ModelDone { .. }));

    let progress = drain_progress(&mut rx).await;
    assert_eq!(
        progress,
        vec![
            Progress::ModelDelta {
                text: "he".to_string(),
                thinking: false,
            },
            Progress::ModelDelta {
                text: "t".to_string(),
                thinking: true,
            },
            Progress::ModelDelta {
                text: "llo".to_string(),
                thinking: false,
            },
        ]
    );
}

#[tokio::test]
async fn retry_warning_and_diag() {
    let (mut ctx, _store) = model_ctx();
    let diag = Arc::new(DiagLog::new());
    ctx.diagnostics = Some(diag.clone());
    let mut rx = ctx.updates.subscribe();
    ctx.provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas: vec![
            ModelDelta::Retry {
                attempt: 1,
                class: FailClass::Transient,
                delay_ms: 1500,
            },
            ModelDelta::Retry {
                attempt: 2,
                class: FailClass::Overloaded,
                delay_ms: 250,
            },
        ],
        response: respond("ok"),
    }]));

    let result = model(ctx, Effect::CallModel { epoch: 2, upto: 2 }).await;
    assert!(matches!(result, Input::ModelDone { .. }));

    let progress = drain_progress(&mut rx).await;
    assert_eq!(
        progress,
        vec![
            Progress::Warning {
                message: "model call failed (Transient); retrying in 1.5s (attempt 1)".to_string(),
            },
            Progress::Warning {
                message: "model call failed (Overloaded); retrying in 0.3s (attempt 2)".to_string(),
            },
        ]
    );
    let lines = diag.lines();
    assert!(lines.contains(&"model retry: attempt 1, class Transient, delay 1500 ms".to_string()));
    assert!(lines.contains(&"model retry: attempt 2, class Overloaded, delay 250 ms".to_string()));
}

#[tokio::test]
async fn provider_error() {
    let (mut ctx, _store) = model_ctx();
    let usage = sample_usage();
    ctx.provider = Arc::new(FakeProvider::new(vec![FakeReply::Fail {
        error: ModelError {
            class: FailClass::Overloaded,
            message: "busy".to_string(),
            usage: Some(usage.clone()),
        },
    }]));

    let result = model(ctx, Effect::CallModel { epoch: 2, upto: 2 }).await;

    assert_eq!(
        result,
        Input::ModelFailed {
            epoch: 2,
            class: FailClass::Overloaded,
            message: "busy".to_string(),
            usage: Some(usage),
        }
    );
}

/// `stream` 里 panic 的 Provider（R10），只为 `provider_panic`。
struct PanicProvider;

#[async_trait]
impl Provider for PanicProvider {
    async fn stream(
        &self,
        req: ModelRequest,
        cancel: CancelToken,
    ) -> Result<ModelResponse, ModelError> {
        let _ = (req, cancel);
        panic!("boom");
    }
}

#[tokio::test]
async fn provider_panic() {
    let (mut ctx, _store) = model_ctx();
    ctx.provider = Arc::new(PanicProvider);

    let result = model(ctx, Effect::CallModel { epoch: 2, upto: 2 }).await;

    assert_eq!(
        result,
        Input::ModelFailed {
            epoch: 2,
            class: FailClass::Invalid,
            message: "the provider panicked: boom".to_string(),
            usage: None,
        }
    );
}

#[tokio::test]
async fn messages_mapping() {
    let (mut ctx, _store) = model_ctx();
    let blob = BlobRef {
        hash: "h".to_string(),
        len: 10,
        media_type: "text/plain".to_string(),
    };
    ctx.log = Arc::new(vec![
        started(1),
        inbound(
            2,
            vec![
                Block::Text {
                    text: "a".to_string(),
                },
                Block::Ref {
                    blob: blob.clone(),
                    preview: Some("pre".to_string()),
                },
                Block::Ref {
                    blob: blob.clone(),
                    preview: None,
                },
                Block::Gone {
                    reason: GoneReason::Redacted,
                },
                Block::Gone {
                    reason: GoneReason::NotKept,
                },
            ],
        ),
        assistant(
            3,
            vec![
                Block::ToolCall {
                    id: CallId("c3_0".to_string()),
                    name: "t".to_string(),
                    args: json!({}),
                    raw: None,
                },
                Block::ToolCall {
                    id: CallId("c3_1".to_string()),
                    name: "t".to_string(),
                    args: json!({}),
                    raw: None,
                },
            ],
        ),
        tool_result(4, CallId("c3_0".to_string()), ResultStatus::Denied, vec![]),
        tool_result(
            5,
            CallId("c3_1".to_string()),
            ResultStatus::Unknown,
            vec![Block::Text {
                text: "n".to_string(),
            }],
        ),
    ]);
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas: vec![],
        response: respond("ok"),
    }]));
    ctx.provider = provider.clone();

    let result = model(ctx, Effect::CallModel { epoch: 2, upto: 5 }).await;
    assert!(matches!(result, Input::ModelDone { .. }));

    let requests = provider.requests();
    assert_eq!(requests.len(), 1);
    assert_eq!(
        requests[0].messages,
        vec![
            ModelMessage::Inbound {
                seq: 2,
                origin: Origin::User,
                content: vec![
                    Block::Text { text: "a".to_string() },
                    Block::Text {
                        text: "pre\n[full content: blob:h, 10 bytes; read it with the read tool]"
                            .to_string(),
                    },
                    Block::Text {
                        text: "[full content: blob:h, 10 bytes; read it with the read tool]"
                            .to_string(),
                    },
                    Block::Text {
                        text: "[content removed by a filter]".to_string(),
                    },
                    Block::Text {
                        text: "[content was too large to keep]".to_string(),
                    },
                ],
            },
            ModelMessage::Assistant {
                seq: 3,
                content: vec![
                    Block::ToolCall {
                        id: CallId("c3_0".to_string()),
                        name: "t".to_string(),
                        args: json!({}),
                        raw: None,
                    },
                    Block::ToolCall {
                        id: CallId("c3_1".to_string()),
                        name: "t".to_string(),
                        args: json!({}),
                        raw: None,
                    },
                ],
            },
            ModelMessage::ToolResult {
                seq: 4,
                call: CallId("c3_0".to_string()),
                status: ResultStatus::Denied,
                content: vec![Block::Text {
                    text: "[The call was not run: permission was denied.]".to_string(),
                }],
            },
            ModelMessage::ToolResult {
                seq: 5,
                call: CallId("c3_1".to_string()),
                status: ResultStatus::Unknown,
                content: vec![
                    Block::Text {
                        text: "[The call was started, but its outcome is unknown. It may or may not have taken effect. Check before retrying.]".to_string(),
                    },
                    Block::Text { text: "n".to_string() },
                ],
            },
        ]
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn messages_mapping_summary_and_skipped() {
    let (mut ctx, _store) = model_ctx();
    let blob = BlobRef {
        hash: "h".to_string(),
        len: 10,
        media_type: "text/plain".to_string(),
    };
    ctx.log = Arc::new(vec![
        started(1),
        event(
            2,
            EventBody::Compacted {
                upto: 1,
                summary: vec![
                    Block::Text {
                        text: "old".to_string(),
                    },
                    Block::Ref {
                        blob: blob.clone(),
                        preview: None,
                    },
                ],
                labels: Labels::new(),
            },
        ),
        assistant(
            3,
            vec![
                Block::ToolCall {
                    id: CallId("c3_0".to_string()),
                    name: "t".to_string(),
                    args: json!({}),
                    raw: None,
                },
                Block::ToolCall {
                    id: CallId("c3_1".to_string()),
                    name: "t".to_string(),
                    args: json!({}),
                    raw: None,
                },
            ],
        ),
        tool_result(4, CallId("c3_0".to_string()), ResultStatus::Skipped, vec![]),
        tool_result(
            5,
            CallId("c3_1".to_string()),
            ResultStatus::Error,
            vec![Block::Text {
                text: "bad".to_string(),
            }],
        ),
    ]);
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas: vec![],
        response: respond("ok"),
    }]));
    ctx.provider = provider.clone();

    let result = model(ctx, Effect::CallModel { epoch: 2, upto: 5 }).await;
    assert!(matches!(result, Input::ModelDone { .. }));

    let requests = provider.requests();
    assert_eq!(requests.len(), 1);
    assert_eq!(
        requests[0].messages,
        vec![
            ModelMessage::Summary {
                upto: 1,
                summary: vec![
                    Block::Text {
                        text: "old".to_string(),
                    },
                    Block::Text {
                        text: "[full content: blob:h, 10 bytes; read it with the read tool]"
                            .to_string(),
                    },
                ],
            },
            ModelMessage::Assistant {
                seq: 3,
                content: vec![
                    Block::ToolCall {
                        id: CallId("c3_0".to_string()),
                        name: "t".to_string(),
                        args: json!({}),
                        raw: None,
                    },
                    Block::ToolCall {
                        id: CallId("c3_1".to_string()),
                        name: "t".to_string(),
                        args: json!({}),
                        raw: None,
                    },
                ],
            },
            ModelMessage::ToolResult {
                seq: 4,
                call: CallId("c3_0".to_string()),
                status: ResultStatus::Skipped,
                content: vec![Block::Text {
                    text: "[The call was not run: the run was stopped first.]".to_string(),
                }],
            },
            ModelMessage::ToolResult {
                seq: 5,
                call: CallId("c3_1".to_string()),
                status: ResultStatus::Error,
                content: vec![Block::Text {
                    text: "bad".to_string(),
                }],
            },
        ]
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn tools_sorted() {
    let (mut ctx, _store) = model_ctx();
    let (emit, _) = emitter();
    let tool = |name: &str| ToolSlot {
        tool: Arc::new(FakeTool::new(
            name,
            json!({}),
            FakeInspect::Error("unused".to_string()),
            Vec::new(),
        )),
        emit: emit.clone(),
    };
    ctx.tools = Arc::new(BTreeMap::from([
        ("b".to_string(), tool("b")),
        ("a".to_string(), tool("a")),
    ]));
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas: vec![],
        response: respond("ok"),
    }]));
    ctx.provider = provider.clone();

    let result = model(ctx, Effect::CallModel { epoch: 2, upto: 2 }).await;
    assert!(matches!(result, Input::ModelDone { .. }));

    let requests = provider.requests();
    assert_eq!(requests.len(), 1);
    let names: Vec<&str> = requests[0]
        .tools
        .iter()
        .map(|spec| spec.name.as_str())
        .collect();
    assert_eq!(names, vec!["a", "b"]);
    let descriptions: Vec<&str> = requests[0]
        .tools
        .iter()
        .map(|spec| spec.description.as_str())
        .collect();
    assert_eq!(descriptions, vec!["fake tool a", "fake tool b"]);
    assert_eq!(provider.remaining(), 0);
}

/// 包一个 `MemStore`，记下 `read` 被调了几次。
struct CountingStore {
    inner: Arc<MemStore>,
    reads: Arc<AtomicUsize>,
}

impl CountingStore {
    fn new() -> CountingStore {
        CountingStore {
            inner: Arc::new(MemStore::new()),
            reads: Arc::new(AtomicUsize::new(0)),
        }
    }

    fn reads(&self) -> usize {
        self.reads.load(Ordering::SeqCst)
    }

    fn reset_reads(&self) {
        self.reads.store(0, Ordering::SeqCst);
    }
}

#[async_trait]
impl Store for CountingStore {
    async fn create(&self, id: &SessionId) -> Result<(), StoreError> {
        self.inner.create(id).await
    }

    async fn lock(&self, id: &SessionId) -> Result<WriterLock, StoreError> {
        self.inner.lock(id).await
    }

    async fn append(&self, id: &SessionId, from: Seq, batch: &[Event]) -> Result<(), StoreError> {
        self.inner.append(id, from, batch).await
    }

    async fn read(&self, id: &SessionId, from: Seq) -> Result<Vec<Event>, StoreError> {
        self.reads.fetch_add(1, Ordering::SeqCst);
        self.inner.read(id, from).await
    }

    async fn list(&self) -> Result<Vec<SessionMeta>, StoreError> {
        self.inner.list().await
    }

    async fn put_blob(
        &self,
        id: &SessionId,
        bytes: &[u8],
        meta: BlobMeta,
    ) -> Result<BlobRef, StoreError> {
        self.inner.put_blob(id, bytes, meta).await
    }

    async fn get_blob(
        &self,
        id: &SessionId,
        r: &BlobRef,
        range: Option<Range<u64>>,
    ) -> Result<BlobRead, StoreError> {
        self.inner.get_blob(id, r, range).await
    }
}

#[tokio::test]
async fn images_cost_one_log_read() {
    for n in [0usize, 1, 20, 100] {
        let store = Arc::new(CountingStore::new());
        store.create(&session()).await.expect("create test-session");
        let blobs = Blobs::new(store.clone(), session());
        let mut content = Vec::new();
        for i in 0..n {
            let blob = blobs
                .put(format!("PNG{i}").as_bytes(), "image/png")
                .await
                .expect("put image");
            content.push(Block::Image { blob });
        }
        let events = vec![started(1), inbound(2, content)];
        store
            .append(&session(), 0, &events)
            .await
            .expect("append log");
        let (mut ctx, _) = model_ctx();
        ctx.store = store.clone();
        ctx.log = Arc::new(events);
        ctx.entry.caps.images = true;
        let provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
            deltas: vec![],
            response: respond("ok"),
        }]));
        ctx.provider = provider.clone();
        store.reset_reads();

        let result = model(ctx, Effect::CallModel { epoch: 2, upto: 2 }).await;
        assert!(matches!(result, Input::ModelDone { .. }), "n = {n}");
        let requests = provider.requests();
        assert_eq!(requests.len(), 1, "n = {n}");
        assert_eq!(requests[0].images.len(), n, "n = {n}");
        if n == 0 {
            assert_eq!(store.reads(), 0, "n = 0: no log read without images");
        } else {
            assert_eq!(store.reads(), 1, "n = {n}: the log is read once per call");
        }
        assert_eq!(provider.remaining(), 0, "n = {n}");
    }
}

#[tokio::test(start_paused = true)]
async fn until_cancelled() {
    let (mut ctx, _store) = model_ctx();
    let source = CancelSource::new();
    ctx.cancel = source.token();
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::UntilCancelled]));
    ctx.provider = provider.clone();

    let task =
        tokio::spawn(async move { model(ctx, Effect::CallModel { epoch: 2, upto: 2 }).await });
    for _ in 0..100 {
        if provider.requests().len() == 1 {
            break;
        }
        tokio::task::yield_now().await;
    }
    assert_eq!(
        provider.requests().len(),
        1,
        "provider received the request"
    );
    sleep(Duration::from_millis(1000)).await;
    assert!(
        !task.is_finished(),
        "UntilCancelled does not answer before cancel"
    );

    source.cancel();
    let result = timeout(SOON, task)
        .await
        .expect("model returns after cancel")
        .expect("model task did not panic");
    assert_eq!(
        result,
        Input::ModelFailed {
            epoch: 2,
            class: FailClass::Cancelled,
            message: "cancelled".to_string(),
            usage: None,
        }
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test(start_paused = true)]
async fn cancel_grace_expires() {
    let (mut ctx, _store) = model_ctx();
    ctx.abort_grace_ms = 2000;
    let source = CancelSource::new();
    ctx.cancel = source.token();
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Hang]));
    ctx.provider = provider.clone();

    let task =
        tokio::spawn(async move { model(ctx, Effect::CallModel { epoch: 2, upto: 2 }).await });
    for _ in 0..100 {
        if provider.requests().len() == 1 {
            break;
        }
        tokio::task::yield_now().await;
    }
    assert_eq!(
        provider.requests().len(),
        1,
        "provider received the request"
    );

    source.cancel();
    for _ in 0..3 {
        tokio::task::yield_now().await;
    }
    sleep(Duration::from_millis(500)).await;
    assert!(
        !task.is_finished(),
        "model must not return within the grace window"
    );
    sleep(Duration::from_millis(3000)).await;
    let result = timeout(SOON, task)
        .await
        .expect("model returns after the grace window")
        .expect("model task did not panic");
    assert_eq!(
        result,
        Input::ModelFailed {
            epoch: 2,
            class: FailClass::Cancelled,
            message: "cancelled".to_string(),
            usage: None,
        }
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test(start_paused = true)]
async fn diagnostics_lines() {
    let (mut ctx, _store) = model_ctx();
    let diag = Arc::new(DiagLog::new());
    ctx.diagnostics = Some(diag.clone());
    ctx.provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas: vec![],
        response: respond("ok"),
    }]));

    let result = model(ctx, Effect::CallModel { epoch: 2, upto: 2 }).await;
    assert!(matches!(result, Input::ModelDone { .. }));

    assert_eq!(
        diag.lines(),
        vec![
            "effect start model epoch=2 upto=2".to_string(),
            "effect done model epoch=2 upto=2 -> ModelDone in 0 ms".to_string(),
        ]
    );
}

#[tokio::test]
async fn images_loaded() {
    let store = mem_store();
    store.create(&session()).await.expect("create test-session");
    let r = Blobs::new(store.clone(), session())
        .put(b"PNGDATA", "image/png")
        .await
        .expect("put image");
    let events = vec![
        started(1),
        inbound(
            2,
            vec![
                Block::Text {
                    text: "look".to_string(),
                },
                Block::Image { blob: r.clone() },
            ],
        ),
    ];
    store
        .append(&session(), 0, &events)
        .await
        .expect("append log");
    let (mut ctx, _) = model_ctx();
    ctx.store = store;
    ctx.log = Arc::new(events);
    ctx.entry.caps.images = true;
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas: vec![],
        response: respond("ok"),
    }]));
    ctx.provider = provider.clone();

    let result = model(ctx, Effect::CallModel { epoch: 2, upto: 2 }).await;
    assert!(matches!(result, Input::ModelDone { .. }));

    let requests = provider.requests();
    assert_eq!(requests.len(), 1);
    assert_eq!(requests[0].images.len(), 1);
    assert_eq!(
        requests[0]
            .images
            .get(&r.hash)
            .map(|bytes| bytes.as_slice()),
        Some(&b"PNGDATA"[..])
    );
    assert_eq!(
        requests[0].messages,
        vec![ModelMessage::Inbound {
            seq: 2,
            origin: Origin::User,
            content: vec![
                Block::Text {
                    text: "look".to_string()
                },
                Block::Image { blob: r.clone() },
            ],
        }]
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn images_skipped_when_unsupported() {
    let store = mem_store();
    store.create(&session()).await.expect("create test-session");
    let r = Blobs::new(store.clone(), session())
        .put(b"PNGDATA", "image/png")
        .await
        .expect("put image");
    let events = vec![
        started(1),
        inbound(
            2,
            vec![
                Block::Text {
                    text: "look".to_string(),
                },
                Block::Image { blob: r.clone() },
            ],
        ),
    ];
    store
        .append(&session(), 0, &events)
        .await
        .expect("append log");
    let (mut ctx, _) = model_ctx();
    ctx.store = store;
    ctx.log = Arc::new(events);
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas: vec![],
        response: respond("ok"),
    }]));
    ctx.provider = provider.clone();

    let result = model(ctx, Effect::CallModel { epoch: 2, upto: 2 }).await;
    assert!(matches!(result, Input::ModelDone { .. }));

    let requests = provider.requests();
    assert_eq!(requests.len(), 1);
    assert!(requests[0].images.is_empty());
    assert_eq!(
        requests[0].messages,
        vec![ModelMessage::Inbound {
            seq: 2,
            origin: Origin::User,
            content: vec![
                Block::Text {
                    text: "look".to_string()
                },
                Block::Image { blob: r.clone() },
            ],
        }]
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn image_missing() {
    let store = mem_store();
    store.create(&session()).await.expect("create test-session");
    let missing = BlobRef {
        hash: "0".repeat(64),
        len: 4,
        media_type: "image/png".to_string(),
    };
    let events = vec![
        started(1),
        inbound(
            2,
            vec![
                Block::Text {
                    text: "look".to_string(),
                },
                Block::Image {
                    blob: missing.clone(),
                },
            ],
        ),
    ];
    store
        .append(&session(), 0, &events)
        .await
        .expect("append log");
    let (mut ctx, _) = model_ctx();
    ctx.store = store;
    ctx.log = Arc::new(events);
    ctx.entry.caps.images = true;
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas: vec![],
        response: respond("ok"),
    }]));
    ctx.provider = provider.clone();

    let result = model(ctx, Effect::CallModel { epoch: 2, upto: 2 }).await;
    assert!(matches!(result, Input::ModelDone { .. }));

    let requests = provider.requests();
    assert_eq!(requests.len(), 1);
    assert!(requests[0].images.is_empty());
    assert_eq!(
        requests[0].messages,
        vec![ModelMessage::Inbound {
            seq: 2,
            origin: Origin::User,
            content: vec![
                Block::Text {
                    text: "look".to_string()
                },
                Block::Image {
                    blob: missing.clone(),
                },
            ],
        }]
    );
    assert_eq!(provider.remaining(), 0);
}
