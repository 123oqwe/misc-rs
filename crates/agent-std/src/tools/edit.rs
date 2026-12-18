//! edit 工具（STD4）：行为照 pi，保留换行符和 BOM。

use async_trait::async_trait;

use agent_runtime::{CallInfo, Json, Tool, ToolCtx, ToolOutcome, ToolSpec};

/// edit 工具（STD4）：`inspect` 报 `Exclusive` / `LocalWrite` 加路径（Phase 2 改报 `Keyed{key=路径}`，P2-4）。
pub struct EditTool {}

impl EditTool {
    /// 新建；`description` 是提示词表里这个工具的说明（5.2、G3）。
    pub fn new(description: String) -> EditTool {
        let _ = description;
        todo!()
    }
}

#[async_trait]
impl Tool for EditTool {
    /// 名字 `edit`、说明、参数的 JSON Schema（STD4；spec `09-std-tools.md#edit`）。
    fn spec(&self) -> ToolSpec {
        todo!()
    }

    /// 报 `Exclusive` / `LocalWrite` 加改的路径（STD4）。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let _ = args;
        todo!()
    }

    /// 经 `ctx.env` 读、改、原子地写回，保留换行符和 BOM（STD4、D12）。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        let _ = (ctx, args);
        todo!()
    }
}
