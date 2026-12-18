//! 提示词表（5.2、G3）：只从可信层读。Phase 1 是 `system`、`compact`、4 个工具说明。

use std::collections::BTreeMap;

/// 内置的提示词（第 17 节资产 `prompts/system.md`、`prompts/compact.md`、`prompts/tools/{read,write,edit,bash}.md`，编进程序）：名字 → 正文。
pub fn builtin() -> BTreeMap<String, String> {
    let mut prompts = BTreeMap::new();
    prompts.insert(
        "system".to_string(),
        include_str!("../../prompts/system.md").to_string(),
    );
    prompts.insert(
        "compact".to_string(),
        include_str!("../../prompts/compact.md").to_string(),
    );
    prompts.insert(
        "tools/read".to_string(),
        include_str!("../../prompts/tools/read.md").to_string(),
    );
    prompts.insert(
        "tools/write".to_string(),
        include_str!("../../prompts/tools/write.md").to_string(),
    );
    prompts.insert(
        "tools/edit".to_string(),
        include_str!("../../prompts/tools/edit.md").to_string(),
    );
    prompts.insert(
        "tools/bash".to_string(),
        include_str!("../../prompts/tools/bash.md").to_string(),
    );
    prompts
}
