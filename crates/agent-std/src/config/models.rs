//! 模型表的文件 `models.toml`（5.7、G8）：严格，不认识的键报错（N16）；只从可信层读（5.3 规矩 6）。

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use agent_runtime::ModelEntry;

use super::ConfigError;

/// `models.toml` 整个文件（5.7）：每个 `[models.<名字>]` 是一个模型条目。
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ModelsFile {
    /// 名字 → 模型条目。
    #[serde(default)]
    pub models: BTreeMap<String, ModelEntry>,
}

/// 解析一份 `models.toml`（5.7、N16）。
pub fn parse(text: &str) -> Result<ModelsFile, ConfigError> {
    let file: ModelsFile = toml::from_str(text).map_err(|e| ConfigError::Parse {
        path: String::new(),
        message: e.to_string(),
    })?;
    for (name, entry) in &file.models {
        if let Some(pattern) = &entry.compat.overflow_pattern {
            if let Err(e) = regex::Regex::new(pattern) {
                return Err(ConfigError::Parse {
                    path: String::new(),
                    message: format!(
                        "models.{name}.compat.overflow_pattern is not a valid pattern: {e}"
                    ),
                });
            }
        }
    }
    Ok(file)
}

/// 内置的 `models.toml`（第 17 节资产 `crates/agent-std/models.toml`，编进程序）。
pub fn builtin() -> ModelsFile {
    parse(include_str!("../../models.toml")).expect("builtin models.toml is valid")
}
