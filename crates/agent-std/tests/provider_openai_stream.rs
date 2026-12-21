use std::sync::Arc;

use agent_runtime::{
    Block, CallId, FailClass, Json, ModelDelta, ModelEntry, ModelError, ModelResponse, StopReason,
    Table,
};
use agent_std::provider::openai_stream::OpenAiStream;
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

fn entry_of(exp: &Value) -> ModelEntry {
    serde_json::from_value(exp["entry"].clone()).unwrap()
}

fn ev(data: &str) -> SseEvent {
    SseEvent {
        event: None,
        data: data.to_string(),
        id: None,
    }
}

fn feed_bytes(
    stream: &mut OpenAiStream,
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
    let mut stream = OpenAiStream::new(model, &entry, Arc::new(Table::new()));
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
    assert_sample("doc_openai_compat_text");
}

#[test]
fn doc_parallel_tools() {
    assert_sample("doc_openai_compat_parallel_tools");
}

#[test]
fn doc_thinking() {
    assert_sample("doc_openai_compat_thinking");
}

#[test]
fn doc_error() {
    assert_sample("doc_openai_compat_error");
}

#[test]
fn finish_reasons() {
    let text = sse("doc_openai_compat_text");
    let expected = exp("doc_openai_compat_text");
    let entry = entry_of(&expected);
    for (reason, stop) in [
        ("length", StopReason::MaxTokens),
        ("content_filter", StopReason::Refusal),
        ("function_call", StopReason::ToolUse),
        ("brand_new", StopReason::Other),
    ] {
        let modified = text.replace(
            "\"finish_reason\":\"stop\"",
            &format!("\"finish_reason\":\"{reason}\""),
        );
        let model = expected["model"].as_str().unwrap();
        let mut stream = OpenAiStream::new(model, &entry, Arc::new(Table::new()));
        let mut deltas = Vec::new();
        feed_bytes(&mut stream, modified.as_bytes(), false, &mut deltas).unwrap();
        let response = stream.finish().unwrap();
        assert_eq!(response.stop, stop, "reason {reason}");
    }
}

#[test]
fn insufficient_system_resource() {
    let text = sse("doc_openai_compat_thinking").replace(
        "\"finish_reason\":\"stop\"",
        "\"finish_reason\":\"insufficient_system_resource\"",
    );
    let expected = exp("doc_openai_compat_thinking");
    let entry = entry_of(&expected);
    let model = expected["model"].as_str().unwrap();
    let mut stream = OpenAiStream::new(model, &entry, Arc::new(Table::new()));
    let mut deltas = Vec::new();
    feed_bytes(&mut stream, text.as_bytes(), false, &mut deltas).unwrap();
    let error = stream.finish().unwrap_err();
    assert_eq!(error.class, FailClass::Overloaded);
    assert_eq!(
        error.message,
        "the model stopped: insufficient_system_resource"
    );
    let usage = error.usage.unwrap();
    assert_eq!(usage.input_tokens, 16);
    assert_eq!(usage.output_tokens, 40);
    assert_eq!(usage.cost_micros, 53);
}

#[test]
fn aborted() {
    let text = sse("doc_openai_compat_thinking").replace(
        "\"finish_reason\":\"stop\"",
        "\"finish_reason\":\"aborted\"",
    );
    let expected = exp("doc_openai_compat_thinking");
    let entry = entry_of(&expected);
    let model = expected["model"].as_str().unwrap();
    let mut stream = OpenAiStream::new(model, &entry, Arc::new(Table::new()));
    let mut deltas = Vec::new();
    feed_bytes(&mut stream, text.as_bytes(), false, &mut deltas).unwrap();
    let error = stream.finish().unwrap_err();
    assert_eq!(error.class, FailClass::Overloaded);
    assert_eq!(error.message, "the model stopped: aborted");
    let usage = error.usage.unwrap();
    assert_eq!(usage.input_tokens, 16);
    assert_eq!(usage.output_tokens, 40);
    assert_eq!(usage.cost_micros, 53);
}

#[test]
fn no_finish_reason() {
    let text: String = sse("doc_openai_compat_text")
        .lines()
        .filter(|line| !line.contains("\"finish_reason\":\"stop\""))
        .collect::<Vec<_>>()
        .join("\n");
    let expected = exp("doc_openai_compat_text");
    let entry = entry_of(&expected);
    let model = expected["model"].as_str().unwrap();
    let mut stream = OpenAiStream::new(model, &entry, Arc::new(Table::new()));
    let mut deltas = Vec::new();
    feed_bytes(&mut stream, text.as_bytes(), false, &mut deltas).unwrap();
    let error = stream.finish().unwrap_err();
    assert_eq!(error.class, FailClass::Transient);
    assert_eq!(error.message, "stream ended before finish_reason");
    let usage = error.usage.unwrap();
    assert_eq!(usage.input_tokens, 9);
    assert_eq!(usage.output_tokens, 12);
}

#[test]
fn eof_without_done() {
    let text: String = sse("doc_openai_compat_text")
        .lines()
        .filter(|line| line.trim() != "data: [DONE]")
        .collect::<Vec<_>>()
        .join("\n");
    let expected = exp("doc_openai_compat_text");
    let entry = entry_of(&expected);
    let model = expected["model"].as_str().unwrap();
    let mut stream = OpenAiStream::new(model, &entry, Arc::new(Table::new()));
    let mut deltas = Vec::new();
    feed_bytes(&mut stream, text.as_bytes(), false, &mut deltas).unwrap();
    assert!(!stream.done());
    let response = stream.finish().unwrap();
    assert_eq!(
        serde_json::to_value(&response).unwrap(),
        expected["result"]["Ok"]
    );
}

#[test]
fn bad_arguments() {
    let expected = exp("doc_openai_compat_text");
    let entry = entry_of(&expected);
    let events = [
        ev(
            r#"{"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"call_1","function":{"name":"t","arguments":"{\"a\":"}}]},"finish_reason":null}]}"#,
        ),
        ev(
            r#"{"choices":[{"index":0,"delta":{"tool_calls":[{"index":1,"id":"call_2","function":{"name":"u","arguments":""}}]},"finish_reason":null}]}"#,
        ),
        ev(r#"{"choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}"#),
        ev("[DONE]"),
    ];
    let mut stream = OpenAiStream::new("m", &entry, Arc::new(Table::new()));
    for event in events {
        let _ = stream.event(&event).unwrap();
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
}

#[test]
fn no_usage() {
    let text: String = sse("doc_openai_compat_text")
        .lines()
        .filter(|line| !line.contains("\"usage\""))
        .collect::<Vec<_>>()
        .join("\n");
    let expected = exp("doc_openai_compat_text");
    let entry = entry_of(&expected);
    let model = expected["model"].as_str().unwrap();
    let mut stream = OpenAiStream::new(model, &entry, Arc::new(Table::new()));
    let mut deltas = Vec::new();
    feed_bytes(&mut stream, text.as_bytes(), false, &mut deltas).unwrap();
    let response = stream.finish().unwrap();
    assert_eq!(response.usage.input_tokens, 0);
    assert_eq!(response.usage.output_tokens, 0);
    assert_eq!(response.usage.cache_read, 0);
    assert_eq!(response.usage.cache_write, 0);
    assert_eq!(response.usage.context_used, 0);
    assert_eq!(response.usage.cost_micros, 0);
}

#[test]
fn reasoning_field_ignored() {
    let expected = exp("doc_openai_compat_text");
    let entry = entry_of(&expected);
    let mut stream = OpenAiStream::new("m", &entry, Arc::new(Table::new()));
    let deltas1 = stream
        .event(&ev(
            r#"{"choices":[{"index":0,"delta":{"reasoning":"x","content":"y"},"finish_reason":null}]}"#,
        ))
        .unwrap();
    let _ = stream
        .event(&ev(
            r#"{"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}"#,
        ))
        .unwrap();
    let _ = stream.event(&ev("[DONE]")).unwrap();
    assert_eq!(
        deltas1,
        vec![ModelDelta::Text {
            text: "y".to_string()
        }]
    );
    let response = stream.finish().unwrap();
    assert_eq!(
        response.content,
        vec![Block::Text {
            text: "y".to_string()
        }]
    );
}

#[test]
fn first_tool_name_kept() {
    let expected = exp("doc_openai_compat_text");
    let entry = entry_of(&expected);
    let events = [
        ev(
            r#"{"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"id":"call_1","function":{"name":"","arguments":"{}"}}]},"finish_reason":null}]}"#,
        ),
        ev(
            r#"{"choices":[{"index":0,"delta":{"tool_calls":[{"index":0,"function":{"name":"t"}}]},"finish_reason":"tool_calls"}]}"#,
        ),
    ];
    let mut stream = OpenAiStream::new("m", &entry, Arc::new(Table::new()));
    for event in events {
        let _ = stream.event(&event).unwrap();
    }
    let response = stream.finish().unwrap();
    assert_eq!(
        response.content,
        vec![Block::ToolCall {
            id: CallId("p0".to_string()),
            name: String::new(),
            args: Json::Object(Default::default()),
            raw: None,
        }]
    );
}

#[test]
fn null_prompt_cache_miss_uses_openai_usage() {
    let expected = exp("doc_openai_compat_text");
    let entry = entry_of(&expected);
    let events = [
        ev(
            r#"{"choices":[{"index":0,"delta":{},"finish_reason":"stop"}],"usage":{"prompt_tokens":100,"completion_tokens":5,"prompt_cache_hit_tokens":null,"prompt_cache_miss_tokens":null,"prompt_tokens_details":{"cached_tokens":40}}}"#,
        ),
        ev("[DONE]"),
    ];
    let mut stream = OpenAiStream::new("m", &entry, Arc::new(Table::new()));
    for event in events {
        let _ = stream.event(&event).unwrap();
    }
    let response = stream.finish().unwrap();
    assert_eq!(response.usage.input_tokens, 60);
    assert_eq!(response.usage.cache_read, 40);
    assert_eq!(response.usage.output_tokens, 5);
}

#[test]
fn malformed_event() {
    let expected = exp("doc_openai_compat_text");
    let entry = entry_of(&expected);
    let mut stream = OpenAiStream::new("m", &entry, Arc::new(Table::new()));
    let error = stream.event(&ev("{not json")).unwrap_err();
    assert_eq!(error.class, FailClass::Transient);
    assert!(error.message.starts_with("malformed stream event: "));
    assert!(error.usage.is_none());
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
    let expected = exp("doc_openai_compat_text");
    let entry = entry_of(&expected);
    for (depth, rejected) in [(100usize, false), (101usize, true)] {
        let arguments = nested_args_json(depth);
        let first = serde_json::json!({
            "choices": [{
                "index": 0,
                "delta": {"tool_calls": [{"index": 0, "id": "call_1", "function": {"name": "t", "arguments": arguments.clone()}}]},
                "finish_reason": null
            }]
        });
        let events = [
            ev(&first.to_string()),
            ev(r#"{"choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}"#),
            ev("[DONE]"),
        ];
        let mut stream = OpenAiStream::new("m", &entry, Arc::new(Table::new()));
        for event in events {
            let _ = stream.event(&event).unwrap();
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
