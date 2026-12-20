//! 只用公开接口接进运行时的三样东西：一个工具（`Calculator`）、一个扩展（`GuardExt`，带它自己的工具 `Tally`）、
//! 一个 provider（`ScriptedProvider`）。这个包不开任何 crate 的 `testkit` 特性。

use std::collections::VecDeque;
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex};

use async_trait::async_trait;
use serde_json::{json, Value};

use agent_runtime::{
    AssembleCtx, Assembly, Block, CallId, CallInfo, CallView, CancelToken, Concurrency,
    EffectClass, EventBody, ExtError, Extension, FailClass, HookCtx, Json, Labels, ModelError,
    ModelMessage, ModelRequest, ModelResponse, Provider, StopReason, Tool, ToolCtx, ToolOutcome,
    ToolSpec, Usage, Verdict,
};

fn text(s: &str) -> Block {
    Block::Text {
        text: s.to_string(),
    }
}

/// 一个只用公开 `Tool` 接口接进来的计算器。
pub struct Calculator;

#[async_trait]
impl Tool for Calculator {
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "calculator".to_string(),
            description: "Do arithmetic on two numbers".to_string(),
            parameters: json!({
                "type": "object",
                "properties": {
                    "op": {"type": "string", "enum": ["add", "sub", "mul", "div"]},
                    "a": {"type": "number"},
                    "b": {"type": "number"}
                },
                "required": ["op", "a", "b"]
            }),
            annotations: None,
        }
    }

    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let op = args
            .get("op")
            .and_then(Value::as_str)
            .ok_or_else(|| "missing required argument: op".to_string())?;
        if !matches!(op, "add" | "sub" | "mul" | "div") {
            return Err(format!("unknown op: {op}"));
        }
        if args.get("a").and_then(Value::as_f64).is_none() {
            return Err("missing required argument: a".to_string());
        }
        if args.get("b").and_then(Value::as_f64).is_none() {
            return Err("missing required argument: b".to_string());
        }
        Ok(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: vec![],
            summary: "calculator".to_string(),
        })
    }

    async fn run(&self, _ctx: ToolCtx, args: Json) -> ToolOutcome {
        let op = args.get("op").and_then(Value::as_str).unwrap_or("");
        let a = args.get("a").and_then(Value::as_f64).unwrap_or(0.0);
        let b = args.get("b").and_then(Value::as_f64).unwrap_or(0.0);
        if op == "div" && b == 0.0 {
            return ToolOutcome::Error {
                content: vec![text("division by zero")],
            };
        }
        let value = match op {
            "add" => a + b,
            "sub" => a - b,
            "mul" => a * b,
            "div" => a / b,
            _ => {
                return ToolOutcome::Error {
                    content: vec![text("unknown op")],
                }
            }
        };
        ToolOutcome::Ok {
            content: vec![text(&format!("{value}"))],
            labels: Labels::new(),
        }
    }
}

/// 一个只用公开 `Extension` 接口接进来的扩展：装配时交出一个 `Tally` 工具和一段系统提示词，钩子 2 拒绝写 `secret.txt`。
pub struct GuardExt;

impl GuardExt {
    /// 新建一个。
    pub fn new() -> GuardExt {
        GuardExt
    }
}

impl Default for GuardExt {
    fn default() -> Self {
        GuardExt::new()
    }
}

struct Tally {
    count: Arc<AtomicU64>,
}

#[async_trait]
impl Tool for Tally {
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "tally".to_string(),
            description: "Increase a counter".to_string(),
            parameters: json!({"type": "object"}),
            annotations: None,
        }
    }

    fn inspect(&self, _args: &Json) -> Result<CallInfo, String> {
        Ok(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: vec![],
            summary: "tally".to_string(),
        })
    }

    async fn run(&self, ctx: ToolCtx, _args: Json) -> ToolOutcome {
        let n = self.count.fetch_add(1, Ordering::SeqCst) + 1;
        match ctx.emit.emit("tally", json!({ "n": n })).await {
            Ok(()) => ToolOutcome::Ok {
                content: vec![text(&format!("tally {n}"))],
                labels: Labels::new(),
            },
            Err(_) => ToolOutcome::Error {
                content: vec![text("tally emit rejected")],
            },
        }
    }
}

#[async_trait]
impl Extension for GuardExt {
    fn name(&self) -> &str {
        "guard"
    }

    async fn assemble(&self, ctx: &AssembleCtx) -> Result<Assembly, ExtError> {
        let mut start = 0u64;
        for event in &ctx.own_events {
            if let EventBody::Custom { owner, kind, data } = &event.body {
                if owner == "guard" && kind == "tally" {
                    if let Some(n) = data.get("n").and_then(Value::as_u64) {
                        start = start.max(n);
                    }
                }
            }
        }
        let count = Arc::new(AtomicU64::new(start));
        Ok(Assembly {
            tools: vec![Arc::new(Tally { count })],
            prompt: Some("CONSUMER-EXT-SENTENCE: answer briefly.".to_string()),
            ..Assembly::default()
        })
    }

    async fn before_tool(&self, _ctx: &HookCtx, call: &CallView) -> Result<Verdict, ExtError> {
        if call.name == "write"
            && call.args.get("path").and_then(Value::as_str) == Some("secret.txt")
        {
            Ok(Verdict::Deny {
                reason: "secret.txt is protected".to_string(),
            })
        } else {
            Ok(Verdict::Allow {
                reason: String::new(),
            })
        }
    }
}

/// 一次模型请求记下来的两样：系统提示词和消息。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RecordedRequest {
    /// 系统提示词。
    pub system: String,
    /// 消息。
    pub messages: Vec<ModelMessage>,
}

/// 一个只用公开 `Provider` 接口接进来的 provider：按给定的脚本一次回一条。
pub struct ScriptedProvider {
    script: Mutex<VecDeque<Vec<Block>>>,
    requests: Mutex<Vec<RecordedRequest>>,
}

impl ScriptedProvider {
    /// `script` 的每一项是一次模型调用的回答内容，按顺序取。
    pub fn new(script: Vec<Vec<Block>>) -> ScriptedProvider {
        ScriptedProvider {
            script: Mutex::new(script.into()),
            requests: Mutex::new(Vec::new()),
        }
    }

    /// 记下来的请求，按到达顺序。
    pub fn requests(&self) -> Vec<RecordedRequest> {
        self.requests.lock().unwrap().clone()
    }

    /// 脚本里还剩几条没取。
    pub fn remaining(&self) -> usize {
        self.script.lock().unwrap().len()
    }
}

#[async_trait]
impl Provider for ScriptedProvider {
    async fn stream(
        &self,
        req: ModelRequest,
        _cancel: CancelToken,
    ) -> Result<ModelResponse, ModelError> {
        self.requests.lock().unwrap().push(RecordedRequest {
            system: req.system.clone(),
            messages: req.messages.clone(),
        });
        let content = match self.script.lock().unwrap().pop_front() {
            Some(content) => content,
            None => {
                return Err(ModelError {
                    class: FailClass::Invalid,
                    message: "script exhausted".to_string(),
                    usage: None,
                })
            }
        };
        let has_call = content
            .iter()
            .any(|block| matches!(block, Block::ToolCall { .. }));
        Ok(ModelResponse {
            content,
            stop: if has_call {
                StopReason::ToolUse
            } else {
                StopReason::EndTurn
            },
            served_by: "scripted".to_string(),
            usage: Usage {
                model: "scripted".to_string(),
                served_by: "scripted".to_string(),
                input_tokens: 0,
                output_tokens: 0,
                cache_read: 0,
                cache_write: 0,
                context_used: 0,
                context_window: 0,
                cost_micros: 0,
                call: None,
            },
        })
    }
}

/// 造一个工具调用块（调用编号由内核换掉）。
pub fn call(name: &str, args: Json) -> Block {
    Block::ToolCall {
        id: CallId("x".to_string()),
        name: name.to_string(),
        args,
        raw: None,
    }
}

/// 造一个文字块。
pub fn say(text: &str) -> Block {
    Block::Text {
        text: text.to_string(),
    }
}
