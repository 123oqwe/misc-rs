//! 提示词表（5.2、G3）：只从可信层读。Phase 1 是 `system`、`compact`、4 个工具说明。

use std::collections::BTreeMap;

/// 内置的提示词（第 17 节资产 `prompts/system.md`、`prompts/compact.md`、`prompts/tools/{read,write,edit,bash}.md`，编进程序）：名字 → 正文。
pub fn builtin() -> BTreeMap<String, String> {
    todo!()
}
