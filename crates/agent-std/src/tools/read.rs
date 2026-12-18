//! read 工具（STD4、D1、G14）：行为照 pi（偏移、行数、图片）；也读本会话的 `blob:<hash>`。

use async_trait::async_trait;

use agent_runtime::{CallInfo, Json, Tool, ToolCtx, ToolOutcome, ToolSpec};

/// read 工具（STD4）：`inspect` 报 `Shared` / `ReadOnly` 加路径；有最大字节数，不读非普通文件（G14）；只认本会话日志里出现过的 `blob:<hash>`（D1）。
pub struct ReadTool {}

impl ReadTool {
    /// 新建；`description` 是提示词表里这个工具的说明（5.2、G3）；`read_max_bytes` 是 `[limits] read_max_bytes`，比这大的文件直接返回 `Error`（G14、SEC12）。
    pub fn new(description: String, read_max_bytes: u64) -> ReadTool {
        let _ = (description, read_max_bytes);
        todo!()
    }
}

#[async_trait]
impl Tool for ReadTool {
    /// 名字 `read`、说明、参数的 JSON Schema（STD4；spec `09-std-tools.md#read`）。
    fn spec(&self) -> ToolSpec {
        todo!()
    }

    /// 报 `Shared` / `ReadOnly` 加读的路径（STD4）。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let _ = args;
        todo!()
    }

    /// 经 `ctx.env` 读文件，或经 `ctx.blobs` 读内容块（RT6、D1）。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        let _ = (ctx, args);
        todo!()
    }
}
