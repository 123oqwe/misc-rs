use std::sync::Arc;

use agent_runtime::{
    Block, CallId, FailClass, Json, ModelDelta, ModelEntry, ModelError, ModelResponse, Source,
    StopReason, Table,
};
use agent_std::provider::anthropic_stream::AnthropicStream;
use agent_std::provider::sse::{SseEvent, SseParser};
use serde_json::Value;

fn sse(name: &str) -> String {
    let path = format!("{}/tests/data/sse/{name}.sse", env!("CARGO_MANIFEST_DIR"));
    std::fs::read_to_string(path).unwrap()
}

fn exp(name: &str) -> Value {
    let path = format!("{}/tests/data/sse/{name}.json", env!("CARGO_MANIFEST_DIR"));
    let text = std::fs::read_to_string(path).unwrap();
    serde_json::from_str(&text).unwrap()
}

fn entry_of(expected: &Value) -> ModelEntry {
    serde_json::from_value(expected["entry"].clone()).unwrap()
}

fn ev(data: &str) -> SseEvent {
    SseEvent {
        event: None,
        data: data.to_string(),
        id: None,
    }
}

fn feed_bytes(
    stream: &mut AnthropicStream,
    bytes: &[u8],
    byte_at_a_time: bool,
    deltas: &mut Vec<ModelDelta>,
) -> Result<(), ModelError> {
    let mut parser = SseParser::new(16_777_216);
    let mut handle =
        |events: Vec<SseEvent>, deltas: &mut Vec<ModelDelta>| -> Result<(), ModelError> {
            for event in events {
                deltas.extend(stream.event(&event)?);
            }
            Ok(())
        };
    if byte_at_a_time {
        for &b in bytes {
            let events = parser.push(&[b]).unwrap();
            handle(events, deltas)?;
        }
    } else {
        let events = parser.push(bytes).unwrap();
        handle(events, deltas)?;
    }
    let tail = parser.finish().unwrap();
    if let Some(last) = tail {
        deltas.extend(stream.event(&last)?);
    }
    Ok(())
}

fn run_sample(
    sse_text: &str,
    expected: &Value,
    byte_at_a_time: bool,
) -> (Vec<ModelDelta>, Result<ModelResponse, ModelError>) {
    let model = expected["model"].as_str().unwrap();
    let entry = entry_of(expected);
    let mut stream = AnthropicStream::new(model, &entry, Arc::new(Table::new()));
    let mut deltas = Vec::new();
    let result = match feed_bytes(
        &mut stream,
        sse_text.as_bytes(),
        byte_at_a_time,
        &mut deltas,
    ) {
        Ok(()) => stream.finish(),
        Err(error) => Err(error),
    };
    (deltas, result)
}

fn assert_sample(name: &str) {
    let expected = exp(name);
    let text = sse(name);
    for byte_at_a_time in [false, true] {
        let (deltas, result) = run_sample(&text, &expected, byte_at_a_time);
        assert_eq!(serde_json::to_value(&deltas).unwrap(), expected["deltas"]);
        assert_eq!(serde_json::to_value(&result).unwrap(), expected["result"]);
    }
}

#[test]
fn doc_text() {
    assert_sample("doc_anthropic_text");
}

#[test]
fn doc_parallel_tools() {
    assert_sample("doc_anthropic_parallel_tools");
}

#[test]
fn doc_thinking() {
    assert_sample("doc_anthropic_thinking");
}

#[test]
fn doc_error() {
    assert_sample("doc_anthropic_error");
}

#[test]
fn window_exceeded() {
    let expected = exp("doc_anthropic_text");
    let entry = entry_of(&expected);
    let mut stream = AnthropicStream::new("m", &entry, Arc::new(Table::new()));
    let events = [
        ev(
            r#"{"type": "message_start", "message": {"usage": {"input_tokens": 10, "output_tokens": 1}}}"#,
        ),
        ev(
            r#"{"type": "message_delta", "delta": {"stop_reason": "model_context_window_exceeded"}, "usage": {"output_tokens": 5}}"#,
        ),
    ];
    for event in &events {
        let _ = stream.event(event).unwrap();
    }
    let error = stream.finish().unwrap_err();
    assert_eq!(error.class, FailClass::ContextOverflow);
    assert_eq!(error.message, "model context window exceeded");
    let usage = error.usage.unwrap();
    assert_eq!(usage.input_tokens, 10);
    assert_eq!(usage.output_tokens, 5);
    assert_eq!(usage.cache_read, 0);
    assert_eq!(usage.cache_write, 0);
    assert_eq!(usage.served_by, "m");
    assert_eq!(usage.cost_micros, 140);
}

#[test]
fn no_message_stop() {
    let text: String = sse("doc_anthropic_text")
        .lines()
        .filter(|line| !line.contains("message_stop"))
        .collect::<Vec<_>>()
        .join("\n");
    let expected = exp("doc_anthropic_text");
    let entry = entry_of(&expected);
    let mut stream = AnthropicStream::new("m", &entry, Arc::new(Table::new()));
    let mut parser = SseParser::new(16_777_216);
    let mut deltas = Vec::new();
    for event in parser.push(text.as_bytes()).unwrap() {
        deltas.extend(stream.event(&event).unwrap());
        assert!(!stream.done());
    }
    assert!(!stream.done());
    let error = stream.finish().unwrap_err();
    assert_eq!(error.class, FailClass::Transient);
    assert_eq!(error.message, "stream ended before message_stop");
    let usage = error.usage.unwrap();
    assert_eq!(usage.input_tokens, 25);
    assert_eq!(usage.output_tokens, 15);
    assert_eq!(usage.cost_micros, 400);
}

#[test]
fn stop_reasons() {
    let text = sse("doc_anthropic_text");
    let expected = exp("doc_anthropic_text");
    let entry = entry_of(&expected);
    for (reason, stop) in [
        ("stop_sequence", StopReason::EndTurn),
        ("max_tokens", StopReason::MaxTokens),
        ("refusal", StopReason::Refusal),
        ("pause_turn", StopReason::Other),
        ("brand_new", StopReason::Other),
    ] {
        let modified = text.replace(
            "\"stop_reason\": \"end_turn\"",
            &format!("\"stop_reason\": \"{reason}\""),
        );
        let mut stream = AnthropicStream::new("m", &entry, Arc::new(Table::new()));
        let mut deltas = Vec::new();
        feed_bytes(&mut stream, modified.as_bytes(), false, &mut deltas).unwrap();
        let response = stream.finish().unwrap();
        assert_eq!(response.stop, stop, "reason {reason}");
    }
}

#[test]
fn bad_tool_json() {
    let expected = exp("doc_anthropic_text");
    let entry = entry_of(&expected);
    let events = [
        ev(
            r#"{"type": "message_start", "message": {"model": "claude-opus-5-5", "usage": {"input_tokens": 1, "output_tokens": 0}}}"#,
        ),
        ev(
            r#"{"type": "content_block_start", "index": 0, "content_block": {"type": "tool_use", "id": "toolu_1", "name": "t", "input": {}}}"#,
        ),
        ev(
            r#"{"type": "content_block_delta", "index": 0, "delta": {"type": "input_json_delta", "partial_json": "{\"a\":"}}"#,
        ),
        ev(r#"{"type": "content_block_stop", "index": 0}"#),
        ev(
            r#"{"type": "content_block_start", "index": 1, "content_block": {"type": "tool_use", "id": "toolu_2", "name": "u", "input": {}}}"#,
        ),
        ev(r#"{"type": "content_block_stop", "index": 1}"#),
        ev(
            r#"{"type": "message_delta", "delta": {"stop_reason": "tool_use", "stop_sequence": null}, "usage": {"output_tokens": 0}}"#,
        ),
        ev(r#"{"type": "message_stop"}"#),
    ];
    let mut stream = AnthropicStream::new("m", &entry, Arc::new(Table::new()));
    for event in &events {
        let _ = stream.event(event).unwrap();
    }
    let response = stream.finish().unwrap();
    assert_eq!(
        response.content,
        vec![
            Block::ToolCall {
                id: CallId("p0".to_string()),
                name: "t".to_string(),
                args: Json::Object(Default::default()),
                raw: Some("{\"a\":".to_string()),
            },
            Block::ToolCall {
                id: CallId("p1".to_string()),
                name: "u".to_string(),
                args: Json::Object(Default::default()),
                raw: None,
            },
        ]
    );
    assert_eq!(response.stop, StopReason::ToolUse);
}

#[test]
fn unknown_events_and_blocks() {
    let expected = exp("doc_anthropic_text");
    let entry = entry_of(&expected);
    let events = [
        ev(
            r#"{"type": "message_start", "message": {"model": "claude-opus-5-5", "usage": {"input_tokens": 1, "output_tokens": 0}}}"#,
        ),
        ev(r#"{"type": "mystery"}"#),
        ev(
            r#"{"type": "content_block_start", "index": 0, "content_block": {"type": "server_tool_use", "id": "srvtoolu_1", "name": "web_search", "input": {}}}"#,
        ),
        ev(
            r#"{"type": "content_block_delta", "index": 0, "delta": {"type": "input_json_delta", "partial_json": "{}"}}"#,
        ),
        ev(
            r#"{"type": "content_block_start", "index": 1, "content_block": {"type": "text", "text": ""}}"#,
        ),
        ev(
            r#"{"type": "content_block_delta", "index": 1, "delta": {"type": "text_delta", "text": "ok"}}"#,
        ),
        ev(
            r#"{"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": null}, "usage": {"output_tokens": 1}}"#,
        ),
        ev(r#"{"type": "message_stop"}"#),
    ];
    let mut stream = AnthropicStream::new("m", &entry, Arc::new(Table::new()));
    let mut deltas = Vec::new();
    for event in &events {
        deltas.extend(stream.event(event).unwrap());
    }
    assert_eq!(
        deltas,
        vec![ModelDelta::Text {
            text: "ok".to_string()
        }]
    );
    let response = stream.finish().unwrap();
    assert_eq!(
        response.content,
        vec![Block::Text {
            text: "ok".to_string()
        }]
    );
}

#[test]
fn text_block_start_with_text() {
    let expected = exp("doc_anthropic_text");
    let entry = entry_of(&expected);
    let events = [
        ev(
            r#"{"type": "message_start", "message": {"model": "claude-opus-5-5", "usage": {"input_tokens": 1, "output_tokens": 0}}}"#,
        ),
        ev(
            r#"{"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": "hi"}}"#,
        ),
        ev(
            r#"{"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": null}, "usage": {"output_tokens": 0}}"#,
        ),
        ev(r#"{"type": "message_stop"}"#),
    ];
    let mut stream = AnthropicStream::new("m", &entry, Arc::new(Table::new()));
    let mut deltas = Vec::new();
    for event in &events {
        deltas.extend(stream.event(event).unwrap());
    }
    assert_eq!(
        deltas,
        vec![ModelDelta::Text {
            text: "hi".to_string()
        }]
    );
    let response = stream.finish().unwrap();
    assert_eq!(
        response.content,
        vec![Block::Text {
            text: "hi".to_string()
        }]
    );
}

#[test]
fn empty_thinking_block_kept() {
    let expected = exp("doc_anthropic_text");
    let entry = entry_of(&expected);
    let events = [
        ev(
            r#"{"type": "message_start", "message": {"model": "claude-opus-5-5", "usage": {"input_tokens": 1, "output_tokens": 0}}}"#,
        ),
        ev(
            r#"{"type": "content_block_start", "index": 0, "content_block": {"type": "thinking", "thinking": ""}}"#,
        ),
        ev(r#"{"type": "content_block_stop", "index": 0}"#),
        ev(
            r#"{"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": null}, "usage": {"output_tokens": 0}}"#,
        ),
        ev(r#"{"type": "message_stop"}"#),
    ];
    let mut stream = AnthropicStream::new("m", &entry, Arc::new(Table::new()));
    for event in &events {
        let _ = stream.event(event).unwrap();
    }
    let response = stream.finish().unwrap();
    assert_eq!(
        response.content,
        vec![Block::Thinking {
            text: String::new(),
            sig: None,
            provider: "m".to_string(),
        }]
    );
}

#[test]
fn malformed_event() {
    let expected = exp("doc_anthropic_text");
    let entry = entry_of(&expected);
    let mut stream = AnthropicStream::new("m", &entry, Arc::new(Table::new()));
    let _ = stream
        .event(&ev(
            r#"{"type": "message_start", "message": {"model": "claude-opus-5-5", "usage": {"input_tokens": 25, "output_tokens": 1}}}"#,
        ))
        .unwrap();
    let error = stream.event(&ev("{not json")).unwrap_err();
    assert_eq!(error.class, FailClass::Transient);
    assert!(error.message.starts_with("malformed stream event: "));
    let usage = error.usage.unwrap();
    assert_eq!(usage.input_tokens, 25);
}

#[test]
fn usage_overwritten_by_delta() {
    let text = sse("doc_anthropic_text").replace(
        "\"usage\": {\"output_tokens\": 15}",
        "\"usage\": {\"output_tokens\": 7, \"input_tokens\": 30}",
    );
    let expected = exp("doc_anthropic_text");
    let entry = entry_of(&expected);
    let mut stream = AnthropicStream::new("m", &entry, Arc::new(Table::new()));
    let mut deltas = Vec::new();
    feed_bytes(&mut stream, text.as_bytes(), false, &mut deltas).unwrap();
    let response = stream.finish().unwrap();
    let usage = response.usage;
    assert_eq!(usage.input_tokens, 30);
    assert_eq!(usage.output_tokens, 7);
    assert_eq!(usage.cache_read, 0);
    assert_eq!(usage.cache_write, 0);
    assert_eq!(usage.served_by, "m");
    assert_eq!(usage.cost_micros, 260);
}

#[test]
fn served_by_from_table() {
    let expected = exp("doc_anthropic_text");
    let entry = entry_of(&expected);
    let mut h = entry.clone();
    h.id = "claude-haiku-5-5".to_string();
    h.window = 200000;
    h.price.input = 1000000;
    h.price.output = 2000000;
    h.price.cache_read = 0;
    h.price.cache_write = 0;
    let mut t = Table::new();
    t.add(
        "h",
        h,
        Source::Code {
            package: "t".to_string(),
        },
    )
    .unwrap();
    let text = sse("doc_anthropic_text").replace(
        "\"model\": \"claude-opus-5-5\"",
        "\"model\": \"claude-haiku-5-5\"",
    );
    let mut stream = AnthropicStream::new("m", &entry, Arc::new(t));
    let mut deltas = Vec::new();
    feed_bytes(&mut stream, text.as_bytes(), false, &mut deltas).unwrap();
    let response = stream.finish().unwrap();
    assert_eq!(response.served_by, "h");
    let usage = response.usage;
    assert_eq!(usage.served_by, "h");
    assert_eq!(usage.model, "m");
    assert_eq!(usage.input_tokens, 25);
    assert_eq!(usage.output_tokens, 15);
    assert_eq!(usage.cost_micros, 55);
}

#[test]
fn cache_fields_null() {
    let text = sse("doc_anthropic_text").replace(
        "\"usage\": {\"input_tokens\": 25, \"output_tokens\": 1}",
        "\"usage\": {\"input_tokens\": 25, \"cache_creation_input_tokens\": null, \"cache_read_input_tokens\": null, \"output_tokens\": 1}",
    );
    let expected = exp("doc_anthropic_text");
    let entry = entry_of(&expected);
    let mut stream = AnthropicStream::new("m", &entry, Arc::new(Table::new()));
    let mut deltas = Vec::new();
    feed_bytes(&mut stream, text.as_bytes(), false, &mut deltas).unwrap();
    let response = stream.finish().unwrap();
    let usage = response.usage;
    assert_eq!(usage.input_tokens, 25);
    assert_eq!(usage.output_tokens, 15);
    assert_eq!(usage.cache_read, 0);
    assert_eq!(usage.cache_write, 0);
    assert_eq!(usage.served_by, "m");
    assert_eq!(usage.cost_micros, 400);
}

#[test]
fn unknown_delta_ignored() {
    let text = sse("doc_anthropic_text").replace(
        "data: {\"type\": \"content_block_delta\", \"index\": 0, \"delta\": {\"type\": \"text_delta\", \"text\": \"Hello\"}}",
        "data: {\"type\": \"content_block_delta\", \"index\": 0, \"delta\": {\"type\": \"text_delta\", \"text\": \"Hello\"}}\n\nevent: content_block_delta\ndata: {\"type\":\"content_block_delta\",\"index\":0,\"delta\":{\"type\":\"citations_delta\",\"citation\":{\"type\":\"char_location\",\"cited_text\":\"x\"}}}",
    );
    let expected = exp("doc_anthropic_text");
    for byte_at_a_time in [false, true] {
        let (deltas, result) = run_sample(&text, &expected, byte_at_a_time);
        assert_eq!(serde_json::to_value(&deltas).unwrap(), expected["deltas"]);
        assert_eq!(serde_json::to_value(&result).unwrap(), expected["result"]);
    }
}

#[test]
fn message_delta_null_keeps_usage() {
    let expected = exp("doc_anthropic_text");
    let entry = entry_of(&expected);
    let events = [
        ev(
            r#"{"type": "message_start", "message": {"model": "claude-opus-5-5", "usage": {"input_tokens": 25, "output_tokens": 1, "cache_read_input_tokens": 100, "cache_creation_input_tokens": 50}}}"#,
        ),
        ev(
            r#"{"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": null}, "usage": {"input_tokens": null, "output_tokens": 7, "cache_read_input_tokens": null, "cache_creation_input_tokens": null}}"#,
        ),
        ev(r#"{"type": "message_stop"}"#),
    ];
    let mut stream = AnthropicStream::new("m", &entry, Arc::new(Table::new()));
    for event in &events {
        let _ = stream.event(event).unwrap();
    }
    let response = stream.finish().unwrap();
    let usage = response.usage;
    assert_eq!(usage.input_tokens, 25);
    assert_eq!(usage.output_tokens, 7);
    assert_eq!(usage.cache_read, 100);
    assert_eq!(usage.cache_write, 50);
}

fn nested_args_json(depth: usize) -> String {
    let mut text = "1".to_string();
    for _ in 0..depth {
        text = format!("{{\"a\":{text}}}");
    }
    text
}

#[test]
fn tool_args_too_deep() {
    let expected = exp("doc_anthropic_text");
    let entry = entry_of(&expected);
    for (depth, rejected) in [(100usize, false), (101usize, true)] {
        let arguments = nested_args_json(depth);
        let delta = serde_json::json!({
            "type": "content_block_delta",
            "index": 0,
            "delta": {"type": "input_json_delta", "partial_json": arguments.clone()}
        });
        let events = [
            ev(
                r#"{"type": "message_start", "message": {"model": "claude-opus-5-5", "usage": {"input_tokens": 1, "output_tokens": 0}}}"#,
            ),
            ev(
                r#"{"type": "content_block_start", "index": 0, "content_block": {"type": "tool_use", "id": "toolu_1", "name": "t", "input": {}}}"#,
            ),
            ev(&delta.to_string()),
            ev(r#"{"type": "content_block_stop", "index": 0}"#),
            ev(
                r#"{"type": "message_delta", "delta": {"stop_reason": "tool_use", "stop_sequence": null}, "usage": {"output_tokens": 0}}"#,
            ),
            ev(r#"{"type": "message_stop"}"#),
        ];
        let mut stream = AnthropicStream::new("m", &entry, Arc::new(Table::new()));
        for event in &events {
            let _ = stream.event(event).unwrap();
        }
        let response = stream.finish().unwrap();
        assert_eq!(response.content.len(), 1);
        let Block::ToolCall { args, raw, .. } = &response.content[0] else {
            panic!("expected a ToolCall, got {:?}", response.content[0]);
        };
        if rejected {
            assert_eq!(
                args,
                &Json::Object(Default::default()),
                "depth {depth} falls back to empty args"
            );
            assert_eq!(
                raw,
                &Some(arguments.clone()),
                "depth {depth} keeps the original text in raw"
            );
        } else {
            let parsed: Json = serde_json::from_str(&arguments).unwrap();
            assert_eq!(args, &parsed, "depth {depth} is kept as-is");
            assert_eq!(raw, &None, "depth {depth} has no raw");
        }
    }
}

fn tool_call(json_fragments: &[&str], closed: bool, stop_reason: &str) -> Block {
    let expected = exp("doc_anthropic_text");
    let entry = entry_of(&expected);
    let mut events = vec![
        ev(
            r#"{"type": "message_start", "message": {"model": "claude-opus-5-5", "usage": {"input_tokens": 1, "output_tokens": 0}}}"#,
        ),
        ev(
            r#"{"type": "content_block_start", "index": 0, "content_block": {"type": "tool_use", "id": "toolu_1", "name": "t", "input": {}}}"#,
        ),
    ];
    for fragment in json_fragments {
        let delta = serde_json::json!({
            "type": "content_block_delta",
            "index": 0,
            "delta": {"type": "input_json_delta", "partial_json": *fragment}
        });
        events.push(ev(&delta.to_string()));
    }
    if closed {
        events.push(ev(r#"{"type": "content_block_stop", "index": 0}"#));
    }
    let end = serde_json::json!({
        "type": "message_delta",
        "delta": {"stop_reason": stop_reason, "stop_sequence": null},
        "usage": {"output_tokens": 0}
    });
    events.push(ev(&end.to_string()));
    events.push(ev(r#"{"type": "message_stop"}"#));
    let mut stream = AnthropicStream::new("m", &entry, Arc::new(Table::new()));
    for event in &events {
        let _ = stream.event(event).unwrap();
    }
    stream.finish().unwrap().content.last().cloned().unwrap()
}

#[test]
fn tool_args_zero_fragments() {
    for closed in [true, false] {
        assert_eq!(
            tool_call(&[], closed, "max_tokens"),
            Block::ToolCall {
                id: CallId("p0".to_string()),
                name: "t".to_string(),
                args: Json::Object(Default::default()),
                raw: Some(String::new()),
            },
            "closed {closed}: a zero-fragment call cut off by max_tokens keeps raw = Some(\"\")"
        );
    }
    assert_eq!(
        tool_call(&[], true, "tool_use"),
        Block::ToolCall {
            id: CallId("p0".to_string()),
            name: "t".to_string(),
            args: Json::Object(Default::default()),
            raw: None,
        },
        "a zero-fragment call that finished normally is a complete empty object"
    );

    let expected = exp("doc_anthropic_text");
    let entry = entry_of(&expected);
    let events = [
        ev(
            r#"{"type": "message_start", "message": {"model": "claude-opus-5-5", "usage": {"input_tokens": 1, "output_tokens": 0}}}"#,
        ),
        ev(
            r#"{"type": "content_block_start", "index": 0, "content_block": {"type": "tool_use", "id": "toolu_1", "name": "t", "input": {}}}"#,
        ),
        ev(r#"{"type": "content_block_stop", "index": 0}"#),
        ev(
            r#"{"type": "content_block_start", "index": 1, "content_block": {"type": "tool_use", "id": "toolu_2", "name": "u", "input": {}}}"#,
        ),
        ev(r#"{"type": "content_block_stop", "index": 1}"#),
        ev(
            r#"{"type": "message_delta", "delta": {"stop_reason": "max_tokens", "stop_sequence": null}, "usage": {"output_tokens": 0}}"#,
        ),
        ev(r#"{"type": "message_stop"}"#),
    ];
    let mut stream = AnthropicStream::new("m", &entry, Arc::new(Table::new()));
    for event in &events {
        let _ = stream.event(event).unwrap();
    }
    let response = stream.finish().unwrap();
    assert_eq!(
        response.content,
        vec![
            Block::ToolCall {
                id: CallId("p0".to_string()),
                name: "t".to_string(),
                args: Json::Object(Default::default()),
                raw: None,
            },
            Block::ToolCall {
                id: CallId("p1".to_string()),
                name: "u".to_string(),
                args: Json::Object(Default::default()),
                raw: Some(String::new()),
            },
        ],
        "only the last block is the one cut off by max_tokens"
    );
}

#[test]
fn tool_args_half() {
    for (closed, stop_reason) in [(false, "max_tokens"), (true, "tool_use")] {
        assert_eq!(
            tool_call(&["{\"a\":"], closed, stop_reason),
            Block::ToolCall {
                id: CallId("p0".to_string()),
                name: "t".to_string(),
                args: Json::Object(Default::default()),
                raw: Some("{\"a\":".to_string()),
            },
            "closed {closed} stop {stop_reason}: a half-written argument stays raw"
        );
    }
}

#[test]
fn tool_args_complete() {
    for (closed, stop_reason) in [(true, "tool_use"), (true, "max_tokens")] {
        assert_eq!(
            tool_call(&["{\"a\":1}"], closed, stop_reason),
            Block::ToolCall {
                id: CallId("p0".to_string()),
                name: "t".to_string(),
                args: serde_json::json!({"a": 1}),
                raw: None,
            },
            "closed {closed} stop {stop_reason}: complete arguments parse as usual"
        );
    }
}
