//! mcp 扩展（STD5、第 8 节、D4、G13）：起配置里列的本地 MCP 服务，握手、列工具、代调工具。客户端自己写，只做 stdio、
//! 只做工具，不用官方 Rust SDK。
//!
//! 这是入口文件，冻结（X2）：只有模块声明、`Mcp` 和它的 `impl Extension`；方法只转调另外三个文件里的函数，
//! 自己没有逻辑。
//! 三个文件各归一张任务卡：`frame.rs`（stdio 帧和连接）在前；`handshake.rs`（起服务、两代握手、列工具、关服务）和
//! `tool.rs`（`McpTool`：调用、结果换算、取消）都排在它后面，这两张可以并行，谁也不改别人的文件。

use async_trait::async_trait;

use agent_runtime::{AssembleCtx, Assembly, ExtError, Extension, Table};

use crate::config::mcp::McpServer;

pub mod frame;
pub mod handshake;
pub mod tool;

pub use tool::McpTool;

/// mcp 扩展（第 8 节）：每次装配重新起服务、重新取工具（R18）；工具清单在一次装配内固定（SEC7）；配了的服务起不来、
/// 握手超时（整个握手 10 秒）、对方回新规范定义的错误，都算装配失败，会话不开始（第 8 节）。
/// 它登记在名字表里，所有会话共用一个：自己不拿任何服务的连接，连接只由这次装配交出的 `McpTool` 拿着。
pub struct Mcp {
    /// 只从可信层读的 MCP 服务表（5.3 规矩 6）。
    servers: Table<McpServer>,
    live: handshake::LiveServers,
}

impl Mcp {
    /// 新建；`servers` 是只从可信层读的 MCP 服务表（5.3 规矩 6）。只存下，不起进程。
    pub fn new(servers: Table<McpServer>) -> Mcp {
        Mcp {
            servers,
            live: handshake::LiveServers::new(),
        }
    }

    pub(crate) fn live(&self) -> handshake::LiveServers {
        self.live.clone()
    }
}

#[async_trait]
impl Extension for Mcp {
    /// 扩展名 `mcp`（5.2）。
    fn name(&self) -> &str {
        "mcp"
    }

    /// 装配（D4、G13）：读 `[ext.mcp] call_timeout_ms`（`handshake::call_timeout_ms`），起服务、握手、列工具
    /// （`handshake::start_all`），每个工具交成一个 `McpTool`（`tool::assembly`）。
    async fn assemble(&self, ctx: &AssembleCtx) -> Result<Assembly, ExtError> {
        let call_timeout_ms = handshake::call_timeout_ms(&ctx.config)?;
        let servers = handshake::start_all(&self.servers, &ctx.env, &self.live).await?;
        Ok(tool::assembly(servers, call_timeout_ms))
    }
}
