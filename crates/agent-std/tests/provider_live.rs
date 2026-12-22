//! 真机对照（STD1、D6、D7）：在拿到密钥、owner 批准、能联网的机器上，调 Anthropic 和 DeepSeek 两家真实接口，
//! 确认样板流、核实 `07-std-providers.md#unverified` 里的几件事，并把成功的流录成 `tests/data/sse/<协议>_<场景>.sse`。
//!
//! 这些测试要花钱、要联网，所以都标 `#[ignore]`：平时 CI 不跑，只在 manual.yml 的 `provider-live` 作业手动跑
//! （`cargo test -p agent-std --features testkit --test provider_live -- --ignored`）。

use std::collections::BTreeMap;
use std::sync::Arc;

use agent_runtime::{
    Block, CallId, CancelSource, DeltaSink, Effort, FailClass, KeyRef, ModelEntry, ModelMessage,
    ModelRequest, ModelResponse, Origin, Provider, ResultStatus, SecretError, Secrets, Source,
    StopReason, Table, ToolSpec,
};
use agent_std::config::models::builtin;
use agent_std::provider::anthropic::Anthropic;
use agent_std::provider::openai_compat::OpenAiCompat;
use serde_json::json;
use tokio::io::{AsyncReadExt, AsyncWriteExt};

/// 只返回一个固定密钥的秘密来源：真机测试要么给环境变量读到的真密钥，要么给写死的假密钥（bad_key 场景）。
struct OneKey(String);

impl Secrets for OneKey {
    fn get(&self, _key: &KeyRef) -> Result<String, SecretError> {
        Ok(self.0.clone())
    }
}

/// 内置模型表：`models.toml` 里的每个条目按名字登记（5.3 规矩 3）。
fn models_table() -> Arc<Table<ModelEntry>> {
    let mut table = Table::new();
    for (name, entry) in builtin().models {
        table
            .add(
                &name,
                entry,
                Source::Code {
                    package: "agent-std".to_string(),
                },
            )
            .expect("builtin model names are unique");
    }
    Arc::new(table)
}

/// 拼一个空的模型请求；`model` 是条目名（`Names.model`），`entry` 是它的内容。
fn request(
    model: &str,
    entry: ModelEntry,
    models: Arc<Table<ModelEntry>>,
    secrets: Arc<dyn Secrets>,
) -> ModelRequest {
    ModelRequest {
        sink: DeltaSink::channel(1).0,
        model: model.to_string(),
        entry,
        models,
        secrets,
        effort: None,
        system: String::new(),
        tools: Vec::new(),
        messages: Vec::new(),
        images: BTreeMap::new(),
    }
}

/// 读环境变量里的密钥；没设就带测试名直接失败。
fn env_key(name: &str, test: &str) -> String {
    std::env::var(name).unwrap_or_else(|_| panic!("{test}: {name} is not set"))
}

/// 一条用户消息。
fn inbound(seq: u64, text: &str) -> ModelMessage {
    ModelMessage::Inbound {
        seq,
        origin: Origin::User,
        content: vec![Block::Text {
            text: text.to_string(),
        }],
    }
}

/// 回答里全部文字块连起来。
fn response_text(resp: &ModelResponse) -> String {
    resp.content
        .iter()
        .filter_map(|block| match block {
            Block::Text { text } => Some(text.as_str()),
            _ => None,
        })
        .collect()
}

/// `get_weather` 工具说明，参数 `{location: string}`。
fn weather_tool() -> ToolSpec {
    ToolSpec {
        name: "get_weather".to_string(),
        description: "Get the current weather for a city.".to_string(),
        parameters: json!({
            "type": "object",
            "properties": {"location": {"type": "string"}},
            "required": ["location"]
        }),
        annotations: None,
    }
}

/// 把回答里的工具调用编号从占位 `p<k>` 换成内核的 `c<seq>_<k>`（3.1）。
fn renumber_calls(content: &[Block], seq: u64) -> Vec<Block> {
    let mut call = 0usize;
    content
        .iter()
        .map(|block| match block {
            Block::ToolCall {
                name, args, raw, ..
            } => {
                let id = CallId(format!("c{seq}_{call}"));
                call += 1;
                Block::ToolCall {
                    id,
                    name: name.clone(),
                    args: args.clone(),
                    raw: raw.clone(),
                }
            }
            other => other.clone(),
        })
        .collect()
}

/// 给回答里的每个工具调用补一条成功的结果（调用编号 `c<seq>_<k>`，和 `renumber_calls` 对得上）。
fn weather_results(content: &[Block], seq: u64) -> Vec<ModelMessage> {
    let mut call = 0usize;
    content
        .iter()
        .filter_map(|block| match block {
            Block::ToolCall { name, .. } => {
                let id = CallId(format!("c{seq}_{call}"));
                call += 1;
                Some(ModelMessage::ToolResult {
                    seq: seq + 3,
                    call: id,
                    status: ResultStatus::Ok,
                    content: vec![Block::Text {
                        text: format!("{name}: clear, 20 C"),
                    }],
                })
            }
            _ => None,
        })
        .collect()
}

#[tokio::test]
#[ignore]
async fn anthropic_text() {
    let models = models_table();
    let entry = models
        .get("claude-haiku-5-5")
        .expect("claude-haiku-5-5")
        .clone();
    let key = env_key("ANTHROPIC_API_KEY", "anthropic_text");
    let mut req = request("claude-haiku-5-5", entry, models, Arc::new(OneKey(key)));
    req.messages = vec![inbound(2, "Reply with the single word: pong")];

    let resp = Anthropic::new()
        .stream(req, CancelSource::new().token())
        .await
        .unwrap_or_else(|e| {
            panic!(
                "anthropic_text: expected Ok, got {:?}: {}",
                e.class, e.message
            )
        });
    assert_eq!(resp.stop, StopReason::EndTurn, "anthropic_text: stop");
    let text = response_text(&resp).to_lowercase();
    assert!(
        text.contains("pong"),
        "anthropic_text: text {text:?} does not contain pong"
    );
    assert!(resp.usage.input_tokens > 0, "anthropic_text: input_tokens");
    assert!(resp.usage.cost_micros > 0, "anthropic_text: cost_micros");
}

#[tokio::test]
#[ignore]
async fn anthropic_tools_and_replay() {
    let models = models_table();
    let entry = models
        .get("claude-sonnet-5-5")
        .expect("claude-sonnet-5-5")
        .clone();
    let key = env_key("ANTHROPIC_API_KEY", "anthropic_tools_and_replay");
    let tools = vec![weather_tool()];
    let question = "What is the weather in Paris and in Tokyo?";

    let mut first = request(
        "claude-sonnet-5-5",
        entry.clone(),
        models.clone(),
        Arc::new(OneKey(key.clone())),
    );
    first.effort = Some(Effort::Low);
    first.tools = tools.clone();
    first.messages = vec![inbound(2, question)];

    let resp1 = Anthropic::new()
        .stream(first, CancelSource::new().token())
        .await
        .unwrap_or_else(|e| {
            panic!(
                "anthropic_tools_and_replay: first call: {:?}: {}",
                e.class, e.message
            )
        });
    assert_eq!(
        resp1.stop,
        StopReason::ToolUse,
        "anthropic_tools_and_replay: first stop"
    );
    let calls: Vec<&Block> = resp1
        .content
        .iter()
        .filter(|b| matches!(b, Block::ToolCall { .. }))
        .collect();
    assert!(
        !calls.is_empty(),
        "anthropic_tools_and_replay: first call has no ToolCall"
    );
    println!(
        "anthropic_tools_and_replay: first call produced {} tool call(s)",
        calls.len()
    );

    let mut second = request("claude-sonnet-5-5", entry, models, Arc::new(OneKey(key)));
    second.effort = Some(Effort::Low);
    second.tools = tools;
    second.messages = vec![
        inbound(2, question),
        ModelMessage::Assistant {
            seq: 3,
            content: renumber_calls(&resp1.content, 3),
        },
    ];
    second.messages.extend(weather_results(&resp1.content, 3));

    Anthropic::new()
        .stream(second, CancelSource::new().token())
        .await
        .unwrap_or_else(|e| {
            panic!(
                "anthropic_tools_and_replay: second call (thinking replayed) should be Ok, got {:?}: {}",
                e.class, e.message
            )
        });
}

#[tokio::test]
#[ignore]
async fn anthropic_compact_shape() {
    let models = models_table();
    let entry = models
        .get("claude-sonnet-5-5")
        .expect("claude-sonnet-5-5")
        .clone();
    let key = env_key("ANTHROPIC_API_KEY", "anthropic_compact_shape");
    let question = "What is the weather in Paris and in Tokyo?";

    let mut first = request(
        "claude-sonnet-5-5",
        entry.clone(),
        models.clone(),
        Arc::new(OneKey(key.clone())),
    );
    first.effort = Some(Effort::Low);
    first.tools = vec![weather_tool()];
    first.messages = vec![inbound(2, question)];

    let resp1 = Anthropic::new()
        .stream(first, CancelSource::new().token())
        .await
        .unwrap_or_else(|e| {
            panic!(
                "anthropic_compact_shape: first call: {:?}: {}",
                e.class, e.message
            )
        });
    assert_eq!(
        resp1.stop,
        StopReason::ToolUse,
        "anthropic_compact_shape: first stop"
    );
    let calls: Vec<&Block> = resp1
        .content
        .iter()
        .filter(|b| matches!(b, Block::ToolCall { .. }))
        .collect();
    assert!(
        !calls.is_empty(),
        "anthropic_compact_shape: first call has no ToolCall"
    );

    let mut second = request("claude-sonnet-5-5", entry, models, Arc::new(OneKey(key)));
    second.effort = Some(Effort::Low);
    second.system = include_str!("../prompts/compact.md").to_string();
    second.messages = vec![
        inbound(2, question),
        ModelMessage::Assistant {
            seq: 3,
            content: renumber_calls(&resp1.content, 3),
        },
    ];
    second.messages.extend(weather_results(&resp1.content, 3));
    second.messages.push(inbound(
        8,
        "Summarize the conversation above now, following your instructions.",
    ));

    let resp2 = Anthropic::new()
        .stream(second, CancelSource::new().token())
        .await
        .unwrap_or_else(|e| {
            panic!(
                "anthropic_compact_shape: second call: {:?}: {}",
                e.class, e.message
            )
        });
    assert_eq!(
        resp2.stop,
        StopReason::EndTurn,
        "anthropic_compact_shape: stop"
    );
    assert!(
        !response_text(&resp2).trim().is_empty(),
        "anthropic_compact_shape: response_text is empty"
    );
}

#[tokio::test]
#[ignore]
async fn anthropic_bad_key() {
    let models = models_table();
    let entry = models
        .get("claude-haiku-5-5")
        .expect("claude-haiku-5-5")
        .clone();
    let mut req = request(
        "claude-haiku-5-5",
        entry,
        models,
        Arc::new(OneKey("sk-ant-invalid".to_string())),
    );
    req.messages = vec![inbound(2, "hi")];

    match Anthropic::new()
        .stream(req, CancelSource::new().token())
        .await
    {
        Err(e) => {
            assert_eq!(
                e.class,
                FailClass::Auth,
                "anthropic_bad_key: {:?}: {}",
                e.class,
                e.message
            );
            assert!(
                !e.message.contains("sk-ant-invalid"),
                "anthropic_bad_key: message leaks the key: {}",
                e.message
            );
        }
        Ok(_) => panic!("anthropic_bad_key: expected Err(Auth)"),
    }
}

#[tokio::test]
#[ignore]
async fn deepseek_text() {
    let models = models_table();
    let entry = models
        .get("deepseek-flash")
        .expect("deepseek-flash")
        .clone();
    let key = env_key("DEEPSEEK_API_KEY", "deepseek_text");
    let mut req = request("deepseek-flash", entry, models, Arc::new(OneKey(key)));
    req.messages = vec![inbound(2, "Reply with the single word: pong")];

    let resp = OpenAiCompat::new()
        .stream(req, CancelSource::new().token())
        .await
        .unwrap_or_else(|e| {
            panic!(
                "deepseek_text: expected Ok, got {:?}: {}",
                e.class, e.message
            )
        });
    assert_eq!(resp.stop, StopReason::EndTurn, "deepseek_text: stop");
    assert!(
        resp.content
            .iter()
            .any(|b| matches!(b, Block::Thinking { .. })),
        "deepseek_text: content has no Thinking block"
    );
    let text = response_text(&resp).to_lowercase();
    assert!(
        text.contains("pong"),
        "deepseek_text: text {text:?} does not contain pong"
    );
    assert!(resp.usage.input_tokens > 0, "deepseek_text: input_tokens");
}

#[tokio::test]
#[ignore]
async fn deepseek_tools_and_replay() {
    let models = models_table();
    let entry = models
        .get("deepseek-flash")
        .expect("deepseek-flash")
        .clone();
    let key = env_key("DEEPSEEK_API_KEY", "deepseek_tools_and_replay");
    let tools = vec![weather_tool()];
    let question = "What is the weather in Paris and in Tokyo?";

    let mut first = request(
        "deepseek-flash",
        entry.clone(),
        models.clone(),
        Arc::new(OneKey(key.clone())),
    );
    first.tools = tools.clone();
    first.messages = vec![inbound(2, question)];

    let resp1 = OpenAiCompat::new()
        .stream(first, CancelSource::new().token())
        .await
        .unwrap_or_else(|e| {
            panic!(
                "deepseek_tools_and_replay: first call: {:?}: {}",
                e.class, e.message
            )
        });
    assert_eq!(
        resp1.stop,
        StopReason::ToolUse,
        "deepseek_tools_and_replay: first stop"
    );
    let calls: Vec<&Block> = resp1
        .content
        .iter()
        .filter(|b| matches!(b, Block::ToolCall { .. }))
        .collect();
    assert!(
        !calls.is_empty(),
        "deepseek_tools_and_replay: first call has no ToolCall"
    );
    println!(
        "deepseek_tools_and_replay: first call produced {} tool call(s)",
        calls.len()
    );

    let mut second = request("deepseek-flash", entry, models, Arc::new(OneKey(key)));
    second.tools = tools;
    second.messages = vec![
        inbound(2, question),
        ModelMessage::Assistant {
            seq: 3,
            content: renumber_calls(&resp1.content, 3),
        },
    ];
    second.messages.extend(weather_results(&resp1.content, 3));

    OpenAiCompat::new()
        .stream(second, CancelSource::new().token())
        .await
        .unwrap_or_else(|e| {
            panic!(
                "deepseek_tools_and_replay: second call (reasoning replayed) should be Ok, got {:?}: {}",
                e.class, e.message
            )
        });
}

#[tokio::test]
#[ignore]
async fn deepseek_compact_shape() {
    let models = models_table();
    let entry = models
        .get("deepseek-flash")
        .expect("deepseek-flash")
        .clone();
    let key = env_key("DEEPSEEK_API_KEY", "deepseek_compact_shape");
    let question = "What is the weather in Paris and in Tokyo?";

    let mut first = request(
        "deepseek-flash",
        entry.clone(),
        models.clone(),
        Arc::new(OneKey(key.clone())),
    );
    first.tools = vec![weather_tool()];
    first.messages = vec![inbound(2, question)];

    let resp1 = OpenAiCompat::new()
        .stream(first, CancelSource::new().token())
        .await
        .unwrap_or_else(|e| {
            panic!(
                "deepseek_compact_shape: first call: {:?}: {}",
                e.class, e.message
            )
        });
    assert_eq!(
        resp1.stop,
        StopReason::ToolUse,
        "deepseek_compact_shape: first stop"
    );
    let calls: Vec<&Block> = resp1
        .content
        .iter()
        .filter(|b| matches!(b, Block::ToolCall { .. }))
        .collect();
    assert!(
        !calls.is_empty(),
        "deepseek_compact_shape: first call has no ToolCall"
    );
    assert!(
        resp1
            .content
            .iter()
            .any(|b| matches!(b, Block::Thinking { .. })),
        "deepseek_compact_shape: first call has no Thinking block"
    );

    let mut second = request("deepseek-flash", entry, models, Arc::new(OneKey(key)));
    second.system = include_str!("../prompts/compact.md").to_string();
    second.messages = vec![
        inbound(2, question),
        ModelMessage::Assistant {
            seq: 3,
            content: renumber_calls(&resp1.content, 3),
        },
    ];
    second.messages.extend(weather_results(&resp1.content, 3));
    second.messages.push(inbound(
        8,
        "Summarize the conversation above now, following your instructions.",
    ));

    let resp2 = OpenAiCompat::new()
        .stream(second, CancelSource::new().token())
        .await
        .unwrap_or_else(|e| {
            panic!(
                "deepseek_compact_shape: second call: {:?}: {}",
                e.class, e.message
            )
        });
    assert_eq!(
        resp2.stop,
        StopReason::EndTurn,
        "deepseek_compact_shape: stop"
    );
    assert!(
        !response_text(&resp2).trim().is_empty(),
        "deepseek_compact_shape: response_text is empty"
    );
}

#[tokio::test]
#[ignore]
async fn deepseek_thinking_only_replay() {
    let models = models_table();
    let entry = models
        .get("deepseek-flash")
        .expect("deepseek-flash")
        .clone();
    let key = env_key("DEEPSEEK_API_KEY", "deepseek_thinking_only_replay");
    let mut req = request("deepseek-flash", entry, models, Arc::new(OneKey(key)));
    req.effort = None;
    req.tools = vec![weather_tool()];
    req.messages = vec![
        inbound(2, "What is 2+2?"),
        ModelMessage::Assistant {
            seq: 3,
            content: vec![Block::Thinking {
                text: "The user asked 2+2.".to_string(),
                sig: None,
                provider: "deepseek-flash".to_string(),
            }],
        },
        inbound(4, "Reply with the single word: pong"),
    ];

    OpenAiCompat::new()
        .stream(req, CancelSource::new().token())
        .await
        .unwrap_or_else(|e| {
            panic!(
                "deepseek_thinking_only_replay: expected Ok, got {:?}: {}",
                e.class, e.message
            )
        });
}

#[tokio::test]
#[ignore]
async fn deepseek_forced_thinking_off() {
    let models = models_table();
    let entry = models
        .get("deepseek-flash")
        .expect("deepseek-flash")
        .clone();
    let key = env_key("DEEPSEEK_API_KEY", "deepseek_forced_thinking_off");
    let mut req = request("deepseek-flash", entry, models, Arc::new(OneKey(key)));
    req.effort = None;
    req.tools = vec![weather_tool()];
    // 这条 Assistant 里没有 Thinking 块（像别家条目产生、回放时去掉了思考块的消息）。
    req.messages = vec![
        inbound(2, "What is 2+2?"),
        ModelMessage::Assistant {
            seq: 3,
            content: vec![Block::Text {
                text: "4".to_string(),
            }],
        },
        inbound(4, "Reply with the single word: pong"),
    ];
    let proxy = RecordingProxy::start("https://api.deepseek.com").await;
    req.entry.base_url = proxy.base_url();

    match OpenAiCompat::new()
        .stream(req, CancelSource::new().token())
        .await
    {
        Ok(resp) => {
            assert_eq!(
                resp.stop,
                StopReason::EndTurn,
                "deepseek_forced_thinking_off: stop"
            );
            assert!(
                !resp
                    .content
                    .iter()
                    .any(|b| matches!(b, Block::Thinking { .. })),
                "deepseek_forced_thinking_off: content has a Thinking block"
            );
            let text = response_text(&resp).to_lowercase();
            assert!(
                text.contains("pong"),
                "deepseek_forced_thinking_off: text {text:?} does not contain pong"
            );
        }
        Err(e) => {
            if let Some(body) = proxy.captured().into_iter().last() {
                println!(
                    "deepseek_forced_thinking_off: raw response body: {}",
                    String::from_utf8_lossy(&body)
                );
            } else {
                println!("deepseek_forced_thinking_off: no response body captured");
            }
            panic!(
                "deepseek_forced_thinking_off: expected Ok, got {:?}: {}",
                e.class, e.message
            )
        }
    }
}

#[tokio::test]
#[ignore]
async fn deepseek_overflow() {
    let models = models_table();
    let entry = models
        .get("deepseek-flash")
        .expect("deepseek-flash")
        .clone();
    let key = env_key("DEEPSEEK_API_KEY", "deepseek_overflow");
    let mut req = request("deepseek-flash", entry, models, Arc::new(OneKey(key)));
    req.effort = None;
    req.tools = Vec::new();
    // 约 150 万 token，超过 window 1000000；请求体约 9 MB。
    req.messages = vec![inbound(2, &"hello ".repeat(1_500_000))];
    let proxy = RecordingProxy::start("https://api.deepseek.com").await;
    req.entry.base_url = proxy.base_url();

    match OpenAiCompat::new()
        .stream(req, CancelSource::new().token())
        .await
    {
        Err(e) => {
            println!("deepseek_overflow: {}", e.message);
            if let Some(body) = proxy.captured().into_iter().last() {
                println!(
                    "deepseek_overflow: raw response body: {}",
                    String::from_utf8_lossy(&body)
                );
            } else {
                println!("deepseek_overflow: no response body captured");
            }
            assert_eq!(
                e.class,
                FailClass::ContextOverflow,
                "deepseek_overflow: expected ContextOverflow, got {:?}: {}",
                e.class,
                e.message
            );
        }
        Ok(_) => panic!("deepseek_overflow: expected Err(ContextOverflow)"),
    }
}

#[tokio::test]
#[ignore]
async fn deepseek_bad_key() {
    let models = models_table();
    let entry = models
        .get("deepseek-flash")
        .expect("deepseek-flash")
        .clone();
    let mut req = request(
        "deepseek-flash",
        entry,
        models,
        Arc::new(OneKey("sk-invalid".to_string())),
    );
    req.messages = vec![inbound(2, "hi")];

    match OpenAiCompat::new()
        .stream(req, CancelSource::new().token())
        .await
    {
        Err(e) => {
            assert_eq!(
                e.class,
                FailClass::Auth,
                "deepseek_bad_key: {:?}: {}",
                e.class,
                e.message
            );
            assert!(
                !e.message.contains("sk-invalid"),
                "deepseek_bad_key: message leaks the key: {}",
                e.message
            );
        }
        Ok(_) => panic!("deepseek_bad_key: expected Err(Auth)"),
    }
}

// ───────────────────────────── 录制真机 SSE 的代理 ─────────────────────────────

/// 把 Provider 的请求原样转发到真实接口、把响应原样转回，同时记下响应体（原始 SSE 字节）。
struct RecordingProxy {
    base_url: String,
    captured: Arc<std::sync::Mutex<Vec<Vec<u8>>>>,
}

impl RecordingProxy {
    /// 在回环地址上起一个转发代理；`upstream` 是真实接口的 `base_url`（例如 `https://api.anthropic.com`）。
    async fn start(upstream: &str) -> RecordingProxy {
        let listener = tokio::net::TcpListener::bind("127.0.0.1:0")
            .await
            .expect("bind the recording proxy");
        let base_url = format!(
            "http://{}",
            listener.local_addr().expect("recording proxy address")
        );
        let captured: Arc<std::sync::Mutex<Vec<Vec<u8>>>> =
            Arc::new(std::sync::Mutex::new(Vec::new()));
        let upstream = upstream.to_string();
        let rec = captured.clone();
        tokio::spawn(async move {
            loop {
                let Ok((mut stream, _)) = listener.accept().await else {
                    break;
                };
                let upstream = upstream.clone();
                let rec = rec.clone();
                tokio::spawn(async move {
                    let _ = forward(&mut stream, &upstream, &rec).await;
                });
            }
        });
        RecordingProxy { base_url, captured }
    }

    fn base_url(&self) -> String {
        self.base_url.clone()
    }

    fn captured(&self) -> Vec<Vec<u8>> {
        self.captured.lock().unwrap().clone()
    }
}

/// 找到子串第一次出现的位置。
fn find_bytes(haystack: &[u8], needle: &[u8]) -> Option<usize> {
    haystack.windows(needle.len()).position(|w| w == needle)
}

/// 从请求头里读 `content-length`。
fn content_length(head: &[u8]) -> usize {
    let head = String::from_utf8_lossy(head);
    for line in head.split("\r\n") {
        if let Some(rest) = line
            .strip_prefix("content-length:")
            .or_else(|| line.strip_prefix("Content-Length:"))
        {
            if let Ok(n) = rest.trim().parse() {
                return n;
            }
        }
    }
    0
}

/// 拆开一条 HTTP/1.1 请求：路径、要转发的头、请求体。
fn parse_request(
    buf: &[u8],
    head_end: usize,
    content_length: usize,
) -> (String, Vec<(String, String)>, Vec<u8>) {
    let head = String::from_utf8_lossy(&buf[..head_end]);
    let mut lines = head.split("\r\n");
    let path = lines
        .next()
        .and_then(|line| line.split(' ').nth(1))
        .unwrap_or("/")
        .to_string();
    let mut headers = Vec::new();
    for line in lines {
        if line.is_empty() {
            continue;
        }
        if let Some((name, value)) = line.split_once(':') {
            let name = name.trim().to_string();
            let value = value.trim().to_string();
            let lower = name.to_ascii_lowercase();
            if matches!(
                lower.as_str(),
                "connection" | "keep-alive" | "transfer-encoding" | "content-length" | "host"
            ) {
                continue;
            }
            headers.push((name, value));
        }
    }
    let body = buf[head_end..head_end + content_length].to_vec();
    (path, headers, body)
}

/// 转发一次请求并记下响应体。记下发生在写回 Provider 之前，所以 `stream()` 返回时字节一定已经记下。
async fn forward(
    stream: &mut tokio::net::TcpStream,
    upstream: &str,
    captured: &std::sync::Mutex<Vec<Vec<u8>>>,
) -> std::io::Result<()> {
    // 读请求头，直到空行。
    let mut buf = Vec::new();
    let mut chunk = [0u8; 8192];
    let head_end;
    loop {
        let n = stream.read(&mut chunk).await?;
        if n == 0 {
            return Err(std::io::Error::new(
                std::io::ErrorKind::UnexpectedEof,
                "recording proxy: client closed before the request",
            ));
        }
        buf.extend_from_slice(&chunk[..n]);
        if let Some(pos) = find_bytes(&buf, b"\r\n\r\n") {
            head_end = pos + 4;
            break;
        }
    }
    // 按 content-length 读完请求体。
    let body_len = content_length(&buf[..head_end]);
    while buf.len() < head_end + body_len {
        let n = stream.read(&mut chunk).await?;
        if n == 0 {
            break;
        }
        buf.extend_from_slice(&chunk[..n]);
    }
    let (path, headers, body) = parse_request(&buf, head_end, body_len);

    // 转发到真实接口（Provider 只发 POST）。
    let client = reqwest::Client::builder()
        .build()
        .map_err(std::io::Error::other)?;
    let url = format!("{upstream}{path}");
    let mut request = client.post(url);
    for (name, value) in headers {
        request = request.header(name.as_str(), value.as_str());
    }
    let response = request
        .body(body)
        .send()
        .await
        .map_err(std::io::Error::other)?;
    let status = response.status();
    let body = response
        .bytes()
        .await
        .map_err(std::io::Error::other)?
        .to_vec();

    // 先记下，再把响应转回 Provider。
    captured.lock().unwrap().push(body.clone());

    let mut out = Vec::new();
    out.extend_from_slice(
        format!(
            "HTTP/1.1 {} {}\r\n",
            status.as_u16(),
            status.canonical_reason().unwrap_or("")
        )
        .as_bytes(),
    );
    out.extend_from_slice(b"content-type: text/event-stream\r\n");
    out.extend_from_slice(format!("content-length: {}\r\n\r\n", body.len()).as_bytes());
    out.extend_from_slice(&body);
    stream.write_all(&out).await?;
    stream.flush().await
}

/// 把代理记下的最后一个响应体写成 `<out_dir>/<name>.sse`。
fn write_captured(out_dir: &str, name: &str, proxy: &RecordingProxy) {
    let body = proxy
        .captured()
        .into_iter()
        .last()
        .expect("recording proxy captured a response body");
    std::fs::write(format!("{out_dir}/{name}.sse"), body).expect("write the recorded sse");
}

#[tokio::test]
#[ignore]
async fn record_streams() {
    let out_dir = format!("{}/tests/data/sse", env!("CARGO_MANIFEST_DIR"));
    std::fs::create_dir_all(&out_dir).expect("create the sse data dir");

    // anthropic_text → anthropic_text.sse
    let models = models_table();
    let entry = models
        .get("claude-haiku-5-5")
        .expect("claude-haiku-5-5")
        .clone();
    let key = env_key("ANTHROPIC_API_KEY", "record_streams");
    let mut req = request(
        "claude-haiku-5-5",
        entry,
        models.clone(),
        Arc::new(OneKey(key)),
    );
    req.messages = vec![inbound(2, "Reply with the single word: pong")];
    let proxy = RecordingProxy::start("https://api.anthropic.com").await;
    req.entry.base_url = proxy.base_url();
    Anthropic::new()
        .stream(req, CancelSource::new().token())
        .await
        .unwrap_or_else(|e| {
            panic!(
                "record_streams: anthropic_text should be Ok, got {:?}: {}",
                e.class, e.message
            )
        });
    write_captured(&out_dir, "anthropic_text", &proxy);

    // anthropic_tools_and_replay 第一次调用 → anthropic_parallel_tools.sse
    let entry = models
        .get("claude-sonnet-5-5")
        .expect("claude-sonnet-5-5")
        .clone();
    let key = env_key("ANTHROPIC_API_KEY", "record_streams");
    let tools = vec![weather_tool()];
    let mut req = request(
        "claude-sonnet-5-5",
        entry,
        models.clone(),
        Arc::new(OneKey(key)),
    );
    req.effort = Some(Effort::Low);
    req.tools = tools;
    req.messages = vec![inbound(2, "What is the weather in Paris and in Tokyo?")];
    let proxy = RecordingProxy::start("https://api.anthropic.com").await;
    req.entry.base_url = proxy.base_url();
    Anthropic::new()
        .stream(req, CancelSource::new().token())
        .await
        .unwrap_or_else(|e| {
            panic!(
                "record_streams: anthropic_parallel_tools should be Ok, got {:?}: {}",
                e.class, e.message
            )
        });
    write_captured(&out_dir, "anthropic_parallel_tools", &proxy);

    // deepseek_text → openai_compat_text.sse
    let entry = models
        .get("deepseek-flash")
        .expect("deepseek-flash")
        .clone();
    let key = env_key("DEEPSEEK_API_KEY", "record_streams");
    let mut req = request(
        "deepseek-flash",
        entry,
        models.clone(),
        Arc::new(OneKey(key)),
    );
    req.messages = vec![inbound(2, "Reply with the single word: pong")];
    let proxy = RecordingProxy::start("https://api.deepseek.com").await;
    req.entry.base_url = proxy.base_url();
    OpenAiCompat::new()
        .stream(req, CancelSource::new().token())
        .await
        .unwrap_or_else(|e| {
            panic!(
                "record_streams: openai_compat_text should be Ok, got {:?}: {}",
                e.class, e.message
            )
        });
    write_captured(&out_dir, "openai_compat_text", &proxy);

    // deepseek_tools_and_replay 第一次调用 → openai_compat_parallel_tools.sse
    let entry = models
        .get("deepseek-flash")
        .expect("deepseek-flash")
        .clone();
    let key = env_key("DEEPSEEK_API_KEY", "record_streams");
    let mut req = request("deepseek-flash", entry, models, Arc::new(OneKey(key)));
    req.tools = vec![weather_tool()];
    req.messages = vec![inbound(2, "What is the weather in Paris and in Tokyo?")];
    let proxy = RecordingProxy::start("https://api.deepseek.com").await;
    req.entry.base_url = proxy.base_url();
    OpenAiCompat::new()
        .stream(req, CancelSource::new().token())
        .await
        .unwrap_or_else(|e| {
            panic!(
                "record_streams: openai_compat_parallel_tools should be Ok, got {:?}: {}",
                e.class, e.message
            )
        });
    write_captured(&out_dir, "openai_compat_parallel_tools", &proxy);
}
