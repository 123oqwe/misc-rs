//! skills 表（5.2、G5）：按 agentskills.io 的 `SKILL.md`。管内容的文件，宽松：开头有不认识的字段就忽略（N16）。

use serde::{Deserialize, Serialize};

use super::ConfigError;

/// 一个 skill（G5）：系统提示词里只列“名字 + 一句话 + 路径”。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct Skill {
    /// 名字。
    pub name: String,
    /// 一句话说明。
    pub description: String,
    /// `SKILL.md` 的路径；可信层的 skill 目录作为只读根交给 Env（G5）。
    pub path: String,
}

/// `SKILL.md` 开头的字段（G5）：只取用得上的两个，别的忽略（N16），不提示。不用 YAML 库，手写解析。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SkillFrontmatter {
    /// 名字。
    pub name: String,
    /// 一句话说明。
    pub description: String,
}

/// 解析一份 `SKILL.md` 的开头（G5、N16）：开头 `---` 行和下一个 `---` 行之间，只认这个子集：
/// `键: 值` 的单行标量（值可带单引号或双引号）、值是 `|` 或 `>` 开头的多行块、缩进的子项整体跳过。只取 `name`、`description`。
/// 超出子集或缺这两个键，报 `ConfigError::Parse`：这个 skill 跳过，记进 `Config.warnings`，`openagent list`、`openagent doctor` 把它打出来。
pub fn parse_frontmatter(text: &str) -> Result<SkillFrontmatter, ConfigError> {
    let _ = text;
    todo!()
}
