//! `config::load` 的函数体（5.3 规矩 3、规矩 6、G1、G3、N16）：按层读文件，叠成 `Config`。

use std::path::Path;

use super::layers::LayerDir;
use super::{Config, ConfigError};

/// 按层读全部配置（5.3 规矩 3）：内置 < 全局 < 项目，后来的可信层盖掉前面的；不可信层只能加新名字（G1）。
/// `config.toml`、权限档、模型条目、提示词、MCP 服务只从可信层读（5.3 规矩 6、G3）；`[trust]` 只取全局那一层的。
/// 另外读全局层的说明文件放进 `Config.instructions`（G4），跳过的 skill 和不可信项目层里没读的文件记进 `Config.warnings`。
/// 全局层的 skill 目录另有一处 `<home>/.agents/skills`（`home` 是 `None` 就没有），项目层另有一处 `<项目>/.agents/skills`。
pub(crate) fn load(layers: &[LayerDir], home: Option<&Path>) -> Result<Config, ConfigError> {
    let _ = (layers, home);
    todo!()
}
