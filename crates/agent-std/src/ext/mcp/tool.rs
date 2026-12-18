//! MCP 服务带来的工具（第 8 节、G13）：`McpTool` 的说明和 `inspect`、代调 `tools/call`、结果换算（图片、音频、
//! 带二进制的 resource 经 `ctx.blobs.put` 存成内容块）、取消和超时。连接用 `frame.rs`；`Server`、`ToolDef` 是
//! `handshake.rs` 的类型，本文件只用、不改。

use std::sync::Arc;

use async_trait::async_trait;

use agent_runtime::{Assembly, Blobs, CallInfo, Json, Tool, ToolCtx, ToolOutcome, ToolSpec};

use super::frame::Response;
use super::handshake::{Server, ToolDef};

/// MCP 服务带来的一个工具（第 8 节、G13）：名字是 `<服务名>__<工具名>`（5.3 规矩 2）。拿着它所在的服务
/// （`Arc<Server>`）、自己的 `ToolDef` 和 `call_timeout_ms`；私有字段由本文件的卡定。
pub struct McpTool {}

impl McpTool {
    /// 新建（D4）：`server` 是它所在的服务，`tool` 是 `tools/list` 交来的那一项，`call_timeout_ms` 是
    /// `[ext.mcp] call_timeout_ms`。不发任何消息。
    pub fn new(server: Arc<Server>, tool: ToolDef, call_timeout_ms: u64) -> McpTool {
        let _ = (server, tool, call_timeout_ms);
        todo!()
    }
}

/// 把握手完的服务交成装配结果（D4、R18）：按 `servers` 的顺序（`start_all` 已按服务名排好），每个服务包进一个 `Arc`，
/// 它的工具按 `tools` 的顺序各造一个 `McpTool`。返回 `Assembly{tools, prompt: None, redacts: false}`。
/// 没有工具的服务随即丢掉，也就关掉了。
pub fn assembly(servers: Vec<Server>, call_timeout_ms: u64) -> Assembly {
    let _ = (servers, call_timeout_ms);
    todo!()
}

/// 把 `tools/call` 的回答换成 `ToolOutcome`（第 8 节）：`error`、`resultType`、`isError`、`content` 逐项换算、
/// `structuredContent`。图片、音频、带二进制的 resource 先 `blobs.put` 存成内容块；有一项存不下，整个调用是 `Error`。
pub async fn outcome(response: Response, blobs: &Blobs) -> ToolOutcome {
    let _ = (response, blobs);
    todo!()
}

#[async_trait]
impl Tool for McpTool {
    /// 名字 `<服务名>__<工具名>`、服务给的说明和参数 Schema、标注原样；服务给的标注只进 `summary`（G13）。
    fn spec(&self) -> ToolSpec {
        todo!()
    }

    /// 一律报 `External` + `Exclusive`、不带路径（G13、SEC6）；参数必须是 JSON 对象。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let _ = args;
        todo!()
    }

    /// 代调 `tools/call`（D4）：同时等回答、`ctx.cancel`、`call_timeout_ms`；取消和超时先发 `notifications/cancelled`；
    /// 连接断了、服务退出、取消、超时都记 `Unknown`，不重跑（第 8 节、R17）；回答经 `outcome` 换算。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        let _ = (ctx, args);
        todo!()
    }
}
