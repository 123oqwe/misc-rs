use std::sync::Arc;

use agent_runtime::testkit::{compact_ctx, model_caller, FakeProvider, FakeReply};
use agent_runtime::{
    BlobRef, Block, CallId, CompactError, CompactionDraft, Compactor, FailClass, ModelError,
    ModelMessage, ModelResponse, Origin, ResultStatus, StopReason, TruncateLimits, TruncateMode,
    Usage,
};
use agent_std::compact::none::NoneCompactor;
use agent_std::compact::summary::SummaryCompactor;

fn usage(context_used: u64, context_window: u64) -> Usage {
    Usage {
        model: "fake".to_string(),
        served_by: "fake".to_string(),
        input_tokens: 0,
        output_tokens: 0,
        cache_read: 0,
        cache_write: 0,
        context_used,
        context_window,
        cost_micros: 0,
        call: None,
    }
}

fn response_usage(output_tokens: u64) -> Usage {
    let mut u = usage(0, 0);
    u.output_tokens = output_tokens;
    u
}

fn text(value: &str) -> Block {
    Block::Text {
        text: value.to_string(),
    }
}

fn inbound(seq: u64, content: Vec<Block>) -> ModelMessage {
    ModelMessage::Inbound {
        seq,
        origin: Origin::User,
        content,
    }
}

fn assistant(seq: u64, content: Vec<Block>) -> ModelMessage {
    ModelMessage::Assistant { seq, content }
}

fn tool_result(seq: u64, call: &str, content: Vec<Block>) -> ModelMessage {
    ModelMessage::ToolResult {
        seq,
        call: CallId(call.to_string()),
        status: ResultStatus::Ok,
        content,
    }
}

fn respond(content: Vec<Block>, usage: Usage) -> FakeReply {
    FakeReply::Respond {
        deltas: Vec::new(),
        response: ModelResponse {
            content,
            stop: StopReason::EndTurn,
            served_by: "fake".to_string(),
            usage,
        },
    }
}

#[tokio::test]
async fn none_never_compacts() {
    let provider = Arc::new(FakeProvider::new(Vec::new()));
    let ctx = compact_ctx(
        vec![5, 9],
        true,
        Vec::new(),
        None,
        model_caller(provider.clone()),
    );
    let out = NoneCompactor.maybe_compact(&ctx).await;
    assert_eq!(out, Ok(None));
    assert!(provider.requests().is_empty());
}

#[tokio::test]
async fn summary_empty_cuts_forced() {
    let provider = Arc::new(FakeProvider::new(Vec::new()));
    let compactor = SummaryCompactor::new("P".to_string(), None);
    let ctx = compact_ctx(
        Vec::new(),
        true,
        Vec::new(),
        None,
        model_caller(provider.clone()),
    );
    assert_eq!(compactor.maybe_compact(&ctx).await, Ok(None));
    assert!(provider.requests().is_empty());
}

#[tokio::test]
async fn summary_below_threshold() {
    let provider = Arc::new(FakeProvider::new(Vec::new()));
    let compactor = SummaryCompactor::new("P".to_string(), None);
    let ctx = compact_ctx(
        vec![5, 9],
        false,
        Vec::new(),
        Some(usage(740, 1000)),
        model_caller(provider.clone()),
    );
    assert_eq!(compactor.maybe_compact(&ctx).await, Ok(None));
    assert!(provider.requests().is_empty());
}

#[tokio::test]
async fn summary_window_unknown() {
    let provider = Arc::new(FakeProvider::new(Vec::new()));
    let compactor = SummaryCompactor::new("P".to_string(), None);
    let first = compact_ctx(
        vec![5, 9],
        false,
        Vec::new(),
        Some(usage(900, 0)),
        model_caller(provider.clone()),
    );
    let second = compact_ctx(
        vec![5, 9],
        false,
        Vec::new(),
        None,
        model_caller(provider.clone()),
    );
    assert_eq!(compactor.maybe_compact(&first).await, Ok(None));
    assert_eq!(compactor.maybe_compact(&second).await, Ok(None));
    assert!(provider.requests().is_empty());
}

#[tokio::test]
async fn summary_at_threshold() {
    let u = response_usage(7);
    let provider = Arc::new(FakeProvider::new(vec![respond(
        vec![text("  S  ")],
        u.clone(),
    )]));
    let compactor = SummaryCompactor::new("P".to_string(), None);
    let view = vec![
        inbound(2, vec![text("u")]),
        assistant(3, vec![text("a")]),
        tool_result(4, "c2_0", vec![text("r")]),
        assistant(5, vec![text("a")]),
        inbound(6, vec![text("u")]),
        assistant(7, vec![text("a")]),
        tool_result(8, "c7_0", vec![text("r")]),
        assistant(9, vec![text("a")]),
        inbound(10, vec![text("u")]),
    ];
    let ctx = compact_ctx(
        vec![5, 9],
        false,
        view.clone(),
        Some(usage(750, 1000)),
        model_caller(provider.clone()),
    );
    let out = compactor.maybe_compact(&ctx).await;
    assert_eq!(
        out,
        Ok(Some(CompactionDraft {
            upto: 9,
            summary: vec![text("S")],
            usage: Some(u),
        }))
    );
    let requests = provider.requests();
    assert_eq!(requests.len(), 1);
    assert_eq!(requests[0].system, "P");
    let mut want = view[..8].to_vec();
    want.push(inbound(
        9,
        vec![text(
            "Summarize the conversation above now, following your instructions.",
        )],
    ));
    assert_eq!(requests[0].messages, want);
}

#[tokio::test]
async fn summary_includes_old_summary_and_joins_text() {
    let u = response_usage(7);
    let provider = Arc::new(FakeProvider::new(vec![respond(
        vec![text("a"), text("b")],
        u.clone(),
    )]));
    let compactor = SummaryCompactor::new("P".to_string(), None);
    let old_summary = ModelMessage::Summary {
        upto: 3,
        summary: vec![text("old")],
    };
    let view = vec![
        old_summary.clone(),
        inbound(5, vec![text("u")]),
        assistant(6, vec![text("a")]),
    ];
    let ctx = compact_ctx(
        vec![6],
        true,
        view.clone(),
        None,
        model_caller(provider.clone()),
    );
    let out = compactor.maybe_compact(&ctx).await;
    assert_eq!(
        out,
        Ok(Some(CompactionDraft {
            upto: 6,
            summary: vec![text("a\nb")],
            usage: Some(u),
        }))
    );
    let requests = provider.requests();
    assert_eq!(requests.len(), 1);
    let mut want = view;
    want.push(inbound(
        6,
        vec![text(
            "Summarize the conversation above now, following your instructions.",
        )],
    ));
    assert_eq!(requests[0].messages, want);
    assert_eq!(requests[0].messages[0], old_summary);
}

#[tokio::test]
async fn summary_shortens_tool_output() {
    let mut t = String::new();
    for n in 1..=300 {
        t.push_str(&format!("line {n}\n"));
    }
    let blob = BlobRef {
        hash: "h".to_string(),
        len: 1,
        media_type: "image/png".to_string(),
    };
    let provider = Arc::new(FakeProvider::new(vec![respond(
        vec![text("S")],
        response_usage(0),
    )]));
    let compactor = SummaryCompactor::new("P".to_string(), None);
    let view = vec![
        inbound(1, vec![text("q")]),
        assistant(2, vec![text("a")]),
        tool_result(
            3,
            "c2_0",
            vec![text(&t), Block::Image { blob: blob.clone() }],
        ),
    ];
    let ctx = compact_ctx(vec![3], true, view, None, model_caller(provider.clone()));
    assert_eq!(
        compactor.maybe_compact(&ctx).await,
        Ok(Some(CompactionDraft {
            upto: 3,
            summary: vec![text("S")],
            usage: Some(response_usage(0)),
        }))
    );
    assert_eq!(provider.remaining(), 0);
    let requests = provider.requests();
    let sent = &requests[0].messages;
    let expected = agent_runtime::truncate(
        &t,
        &TruncateLimits {
            max_lines: 100,
            max_bytes: 4096,
        },
        TruncateMode::HeadTail,
    )
    .text;
    assert!(expected.len() < t.len());
    assert!(expected.contains("line 1"));
    assert!(expected.contains("line 300"));
    let ModelMessage::ToolResult { content, .. } = &sent[2] else {
        panic!("expected tool result");
    };
    assert_eq!(content, &vec![text(&expected), Block::Image { blob }]);
    assert_eq!(sent[0], inbound(1, vec![text("q")]));
    assert_eq!(sent[1], assistant(2, vec![text("a")]));
}

#[tokio::test]
async fn summary_forced_small_model() {
    let provider = Arc::new(FakeProvider::new(vec![respond(
        vec![text("S")],
        response_usage(0),
    )]));
    let compactor = SummaryCompactor::new("P".to_string(), Some("small".to_string()));
    let view = vec![inbound(1, vec![text("q")])];
    let ctx = compact_ctx(vec![3], true, view, None, model_caller(provider.clone()));
    let out = compactor.maybe_compact(&ctx).await;
    assert!(matches!(out, Ok(Some(draft)) if draft.upto == 3));
    assert_eq!(provider.remaining(), 0);
    assert_eq!(provider.requests()[0].model, "small");
}

#[tokio::test]
async fn summary_model_failed() {
    let u = response_usage(3);
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Fail {
        error: ModelError {
            class: FailClass::Transient,
            message: "boom".to_string(),
            usage: Some(u.clone()),
        },
    }]));
    let compactor = SummaryCompactor::new("P".to_string(), None);
    let ctx = compact_ctx(
        vec![3],
        true,
        vec![inbound(1, vec![text("q")])],
        None,
        model_caller(provider.clone()),
    );
    assert_eq!(
        compactor.maybe_compact(&ctx).await,
        Err(CompactError {
            message: "compaction model call failed (Transient): boom".to_string(),
            usage: Some(u),
        })
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn summary_no_text() {
    let u = response_usage(4);
    let provider = Arc::new(FakeProvider::new(vec![respond(
        vec![Block::Thinking {
            text: "t".to_string(),
            sig: None,
            provider: "fake".to_string(),
        }],
        u.clone(),
    )]));
    let compactor = SummaryCompactor::new("P".to_string(), None);
    let ctx = compact_ctx(
        vec![3],
        true,
        vec![inbound(1, vec![text("q")])],
        None,
        model_caller(provider.clone()),
    );
    assert_eq!(
        compactor.maybe_compact(&ctx).await,
        Err(CompactError {
            message: "compaction model returned no text".to_string(),
            usage: Some(u),
        })
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn summary_max_tokens_with_text() {
    let u = response_usage(4);
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas: Vec::new(),
        response: ModelResponse {
            content: vec![text("half a sen")],
            stop: StopReason::MaxTokens,
            served_by: "fake".to_string(),
            usage: u.clone(),
        },
    }]));
    let compactor = SummaryCompactor::new("P".to_string(), None);
    let ctx = compact_ctx(
        vec![3],
        true,
        vec![inbound(1, vec![text("q")])],
        None,
        model_caller(provider.clone()),
    );
    assert_eq!(
        compactor.maybe_compact(&ctx).await,
        Err(CompactError {
            message: "compaction model did not finish normally (MaxTokens)".to_string(),
            usage: Some(u),
        })
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn summary_refusal_with_text() {
    let u = response_usage(4);
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas: Vec::new(),
        response: ModelResponse {
            content: vec![text("I cannot help with that")],
            stop: StopReason::Refusal,
            served_by: "fake".to_string(),
            usage: u.clone(),
        },
    }]));
    let compactor = SummaryCompactor::new("P".to_string(), None);
    let ctx = compact_ctx(
        vec![3],
        true,
        vec![inbound(1, vec![text("q")])],
        None,
        model_caller(provider.clone()),
    );
    assert_eq!(
        compactor.maybe_compact(&ctx).await,
        Err(CompactError {
            message: "compaction model did not finish normally (Refusal)".to_string(),
            usage: Some(u),
        })
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn summary_end_turn_empty_text() {
    let u = response_usage(4);
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas: Vec::new(),
        response: ModelResponse {
            content: vec![text("   ")],
            stop: StopReason::EndTurn,
            served_by: "fake".to_string(),
            usage: u.clone(),
        },
    }]));
    let compactor = SummaryCompactor::new("P".to_string(), None);
    let ctx = compact_ctx(
        vec![3],
        true,
        vec![inbound(1, vec![text("q")])],
        None,
        model_caller(provider.clone()),
    );
    assert_eq!(
        compactor.maybe_compact(&ctx).await,
        Err(CompactError {
            message: "compaction model returned no text".to_string(),
            usage: Some(u),
        })
    );
    assert_eq!(provider.remaining(), 0);
}

#[tokio::test]
async fn summary_end_turn_with_text() {
    let u = response_usage(4);
    let provider = Arc::new(FakeProvider::new(vec![FakeReply::Respond {
        deltas: Vec::new(),
        response: ModelResponse {
            content: vec![text("  S  ")],
            stop: StopReason::EndTurn,
            served_by: "fake".to_string(),
            usage: u.clone(),
        },
    }]));
    let compactor = SummaryCompactor::new("P".to_string(), None);
    let ctx = compact_ctx(
        vec![3],
        true,
        vec![inbound(1, vec![text("q")])],
        None,
        model_caller(provider.clone()),
    );
    assert_eq!(
        compactor.maybe_compact(&ctx).await,
        Ok(Some(CompactionDraft {
            upto: 3,
            summary: vec![text("S")],
            usage: Some(u),
        }))
    );
    assert_eq!(provider.remaining(), 0);
}
