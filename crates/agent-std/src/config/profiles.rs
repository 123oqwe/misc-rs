//! 权限档（5.6、G6、G7）：严格，不认识的键报错（N16）；只从可信层读（5.3 规矩 6）。

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use agent_runtime::{AskMode, EffectClass, Table};
use unicode_normalization::UnicodeNormalization;

use super::mcp::McpServer;
use super::ConfigError;

/// 一份权限档（5.6）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Profile {
    /// 一条规则都没匹配到时的结论（G7）。
    pub default: RuleVerdict,
    /// 钩子 2 汇总是 `Ask` 时：停下等批准，或按拒绝；默认 `suspend`（G6）。和运行时的 `SessionConfig.ask` 是同一个类型，
    /// 命令行把这个值传进去（R11 第 4 步）。
    #[serde(default)]
    pub ask: AskMode,
    /// `[[rule]]`：一次调用把所有匹配到的规则都找出来，取最严的（G7）。
    #[serde(default)]
    pub rule: Vec<Rule>,
}

/// 一条规则（5.6 的 `[[rule]]`）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Rule {
    /// 工具名，可用 `*` 结尾（5.6）。
    pub tools: Vec<String>,
    /// 按 `CallInfo.effect` 匹配；可选（5.6）。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub effect: Option<Vec<EffectClass>>,
    /// 按 `CallInfo.paths` 匹配，相对会话根目录；可选；没有路径的调用（bash）只匹配不带 `paths` 的规则（G7）。
    /// 通配用 globset（`literal_separator(true)`：`*` 不跨 `/`，`**` 跨）。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub paths: Option<Vec<String>>,
    /// 按路径的读写匹配（5.6）。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub access: Option<Vec<RuleAccess>>,
    /// 结论。
    pub verdict: RuleVerdict,
}

/// 规则的结论（5.6）：`allow | ask | deny`。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum RuleVerdict {
    /// 放行。
    Allow,
    /// 要问。
    Ask,
    /// 拒绝。
    Deny,
}

/// 规则里的读写（5.6 的 `access`）：`read | write`。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum RuleAccess {
    /// 读。
    Read,
    /// 写。
    Write,
}

/// 解析一份权限档（5.6、N16）。
pub fn parse(text: &str) -> Result<Profile, ConfigError> {
    let profile: Profile = toml::from_str(text).map_err(|err| ConfigError::Parse {
        path: String::new(),
        message: err.to_string(),
    })?;
    for (index, rule) in profile.rule.iter().enumerate() {
        let n = index + 1;
        if rule.tools.is_empty() {
            return Err(ConfigError::Parse {
                path: String::new(),
                message: format!("rule {n} has an empty tools list"),
            });
        }
        if let Some(paths) = &rule.paths {
            for path in paths {
                let normalized: String = path.nfc().collect::<String>().to_lowercase();
                if let Err(err) = globset::GlobBuilder::new(&normalized)
                    .literal_separator(true)
                    .build()
                {
                    return Err(ConfigError::Parse {
                        path: String::new(),
                        message: format!("invalid glob in rule {n}: {path}: {err}"),
                    });
                }
            }
        }
    }
    Ok(profile)
}

/// 内置的两份权限档 `default`、`readonly`（5.2；第 17 节资产 `profiles/default.toml`、`profiles/readonly.toml`，编进程序）。
pub fn builtin() -> BTreeMap<String, Profile> {
    let mut profiles = BTreeMap::new();
    let default = parse(include_str!("../../profiles/default.toml"))
        .expect("builtin default profile is valid");
    let readonly = parse(include_str!("../../profiles/readonly.toml"))
        .expect("builtin readonly profile is valid");
    profiles.insert("default".to_string(), default);
    profiles.insert("readonly".to_string(), readonly);
    profiles
}

/// 查权限档里写到的工具名都认得（5.3 规矩 4）：规则按先后、每条的 `tools` 按先后逐项查，第一个不认得的报
/// `UnknownTool{profile: profile_name, tool: <那一项原样>}`。以 `*` 结尾的项不查；含 `__` 的项，第一个 `__` 前面那段必须是
/// `mcp` 表里的服务名（后面的工具名要到装配时才知道，不查）；别的项必须在 `tools` 里。`tools` 是调用方给的已知工具名
/// （Phase 1 是工具表的全部名字；Phase 2 开了 agents 扩展时调用方把 `agent` 也放进去）。命令行在 `register()` 之后、
/// 开会话之前，只对会话要用的那一份权限档调。
pub fn check_tools(
    profile_name: &str,
    profile: &Profile,
    tools: &[String],
    mcp: &Table<McpServer>,
) -> Result<(), ConfigError> {
    for rule in &profile.rule {
        for tool in &rule.tools {
            if tool.ends_with('*') {
                continue;
            }
            if let Some((server, _)) = tool.split_once("__") {
                if mcp.get(server).is_some() {
                    continue;
                }
                return Err(ConfigError::UnknownTool {
                    profile: profile_name.to_string(),
                    tool: tool.clone(),
                });
            }
            if !tools.iter().any(|known| known == tool) {
                return Err(ConfigError::UnknownTool {
                    profile: profile_name.to_string(),
                    tool: tool.clone(),
                });
            }
        }
    }
    Ok(())
}
