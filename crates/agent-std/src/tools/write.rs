//! write 工具（STD4）：行为照 pi。

use async_trait::async_trait;

use agent_runtime::{CallInfo, Json, Tool, ToolCtx, ToolOutcome, ToolSpec};

/// write 工具（STD4）：`inspect` 报 `Exclusive` / `LocalWrite` 加路径（Phase 2 改报 `Keyed{key=路径}`，P2-4）。
pub struct WriteTool {}

impl WriteTool {
    /// 新建；`description` 是提示词表里这个工具的说明（5.2、G3）。
    pub fn new(description: String) -> WriteTool {
        let _ = description;
        todo!()
    }
}

#[async_trait]
impl Tool for WriteTool {
    /// 名字 `write`、说明、参数的 JSON Schema（STD4；spec `09-std-tools.md#write`）。
    fn spec(&self) -> ToolSpec {
        todo!()
    }

    /// 报 `Exclusive` / `LocalWrite` 加写的路径（STD4）。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let _ = args;
        todo!()
    }

    /// 经 `ctx.env` 原子地写文件（RT6、D12）。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        let _ = (ctx, args);
        todo!()
    }
}
