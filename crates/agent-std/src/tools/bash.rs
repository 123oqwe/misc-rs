//! bash 工具（STD4）：行为照 pi（超时、输出流）。不解析命令内容（N25）。

use async_trait::async_trait;

use agent_runtime::{CallInfo, Json, Tool, ToolCtx, ToolOutcome, ToolSpec};

/// bash 工具（STD4）：`inspect` 报 `Exclusive` / `Exec`，不带路径（G7）。
pub struct BashTool {}

impl BashTool {
    /// 新建；`description` 是提示词表里这个工具的说明（5.2、G3）。
    pub fn new(description: String) -> BashTool {
        let _ = description;
        todo!()
    }
}

#[async_trait]
impl Tool for BashTool {
    /// 名字 `bash`、说明、参数的 JSON Schema（STD4；spec `09-std-tools.md#bash`）。
    fn spec(&self) -> ToolSpec {
        todo!()
    }

    /// 报 `Exclusive` / `Exec`，不带路径（STD4、N25）。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let _ = args;
        todo!()
    }

    /// 经 `ctx.env.exec` 跑命令：自己用 `OutputSink::channel` 建出口，边跑边把读到的片段转给 `ctx.progress`（RT6、R1、R16）。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        let _ = (ctx, args);
        todo!()
    }
}
