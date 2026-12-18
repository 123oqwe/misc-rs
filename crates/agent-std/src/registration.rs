//! `register()` 的函数体（5.3 规矩 2、5.2 的 Phase 1 一列）：造好默认实现，逐个登记进 6 张代码类的表。

use std::path::Path;

use agent_runtime::{Registry, RegistryError};

use crate::config::Config;

/// 登记 agent-std 的默认实现（5.2）：模型协议 `openai_compat`、`anthropic`；工具 `read`、`write`、`edit`、`bash`
/// （说明取 `cfg.prompts` 里对应的工具说明，G3）；扩展 `instructions`、`skills`、`permissions`、`mcp`；执行环境 `local`
/// （`[env.local] pass_env`、`[env.local] shell`、`[limits]` 的采集上限）；存储 `jsonl`（会话目录 `session_dir`，`[limits]
/// blob_max_bytes`、`blob_session_max_bytes`）；
/// 压缩器 `summary`（提示词 `compact`、`[roles] small`）、`none`。每个都用 `Source::Code{package: "agent-std"}`；重名报错。
pub(crate) fn register(
    reg: &mut Registry,
    cfg: &Config,
    session_dir: &Path,
) -> Result<(), RegistryError> {
    let _ = (reg, cfg, session_dir);
    todo!()
}
