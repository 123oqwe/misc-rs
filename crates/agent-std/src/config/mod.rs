//! 分层配置（5.1、5.3、5.5）：按层读文件，7 张文件类的表里 Phase 1 的 5 张（模型、skills、提示词、权限档、MCP 服务）。
//!
//! 层的清单由入口程序给（5.3 规矩 3）。管权限的文件严格，不认识的键报错；管内容的文件宽松（N16）。
//! 权限档、要启动的进程、模型条目只从可信的层读（5.3 规矩 6）；提示词表只从可信层读（G3）。

use std::collections::BTreeMap;
use std::path::{Path, PathBuf};

use serde::{Deserialize, Serialize};

use agent_runtime::{Json, ModelEntry, Table};

pub mod layers;
mod loader;
pub mod mcp;
pub mod models;
pub mod profiles;
pub mod prompts;
pub mod skills;

use layers::LayerDir;
use mcp::McpServer;
use profiles::Profile;
use skills::Skill;

/// 按层读完的全部配置（5.1）。
#[derive(Debug)]
pub struct Config {
    /// 各可信层的 `config.toml` 合并后的结果（5.3 规矩 6）。
    pub file: ConfigFile,
    /// 模型表（5.2、5.7）。
    pub models: Table<ModelEntry>,
    /// 提示词表（5.2、G3）：`system`、`compact`、4 个工具说明。
    pub prompts: Table<String>,
    /// 权限档表（5.2、5.6）：`default`、`readonly`。
    pub profiles: Table<Profile>,
    /// MCP 服务表（5.2、第 8 节）：本地进程；由各可信层 `config.toml` 的 `[mcp.<名字>]` 叠成，带来源（`openagent list mcp` 用）。
    pub mcp: Table<McpServer>,
    /// 不经 shell 起的程序从哪个目录启动，`None` 是会话的当前目录。
    pub program_dir: Option<PathBuf>,
    /// skills 表（5.2、G5）。
    pub skills: Table<Skill>,
    /// 全局目录里那一份说明文件的原文（G4）：按 `AGENTS.override.md`、`AGENTS.md`、`CLAUDE.md` 的顺序取第一个能用的；
    /// 没有就是 `None`。项目里的说明文件不在这里，由 instructions 扩展装配时经 `Env` 读。
    pub instructions: Option<String>,
    /// 读配置时跳过或忽略的东西，一条一句英文，按读到的先后：跳过的 skill、不可信项目层里没读的文件。
    /// 命令行的 `openagent list`、`openagent doctor` 把它打出来；不算错误。
    pub warnings: Vec<String>,
}

/// `config.toml`（5.3、5.5）：严格，不认识的键报错（N16）；只从可信层读（5.3 规矩 6、G3）。
#[derive(Debug, Clone, Default, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ConfigFile {
    /// `model = "<模型条目名>"`：默认用哪个模型条目。命令行的 `--model` 盖过它；哪里都没给，命令行报用法错
    /// `no model selected: pass --model or set model in config.toml`。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub model: Option<String>,
    /// `profile = "<权限档名>"`：默认用哪个权限档。命令行的 `--profile` 盖过它；哪里都没给用 `default`。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub profile: Option<String>,
    /// `compactor = "<压缩器名>"`：会话用哪个压缩器（R1-8：设成 `none` 就不压缩）。哪里都没给用 `summary`。
    /// 和别的键一样只从可信层读。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub compactor: Option<String>,
    /// `[trust]`：可信的项目目录（5.3 规矩 6）。只认全局那一层的；别的层写了不报错，也不生效。
    #[serde(default)]
    pub trust: TrustSection,
    /// `[mcp.<名字>]`：要起的本地 MCP 服务（第 8 节）。不另设 `mcp.json`。
    #[serde(default)]
    pub mcp: BTreeMap<String, McpServer>,
    /// `[roles]`：压缩用的小模型（D12）。
    #[serde(default)]
    pub roles: RolesSection,
    /// `[env.local]`：本地 Env 的配置（G11）。
    #[serde(default)]
    pub env: EnvSection,
    /// `[limits]`：尺寸上限，键名定死（5.5、SEC12）。
    #[serde(default)]
    pub limits: LimitsSection,
    /// `[ext.<名字>]`：扩展自己的配置，原样交给那个扩展；钩子超时 `timeout_ms` 也在这里（5.5、R7）。
    #[serde(default)]
    pub ext: BTreeMap<String, Json>,
}

/// `[trust]`（5.3 规矩 6）。
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct TrustSection {
    /// `projects = ["<绝对路径>"]`：可信的项目目录。按解析后的真实路径整项相等来比，不做前缀匹配（`layers::project_trusted`）。
    #[serde(default)]
    pub projects: Vec<PathBuf>,
}

/// `[roles]`（D12）。
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RolesSection {
    /// `small`：压缩器用的小模型，值是模型条目名（D12）。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub small: Option<String>,
}

/// `[env]`（G11）。
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct EnvSection {
    /// `[env.local]`。
    #[serde(default)]
    pub local: LocalEnvSection,
}

/// `[env.local]`（G11）。
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct LocalEnvSection {
    /// 白名单（`agent_runtime::os::env_allowed`，按系统分）之外，还要传给子进程的环境变量名（G11）。
    #[serde(default)]
    pub pass_env: Vec<String>,
    /// `shell = "<名字或绝对路径>"`：点名用哪个 shell，原样交给 `agent_runtime::os::find_shell`；只写名字就在 `PATH` 里找，
    /// 带分隔符的必须是绝对路径。没写是 `None`（按系统的默认顺序找）。和 `pass_env` 一样只从可信层来。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub shell: Option<String>,
}

/// `[limits]`（SEC12）：键名定死，没写的键取表里的默认值；别处提到的默认值以这张表为准。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct LimitsSection {
    /// 给模型看的截断，对应内核 `TruncateLimits.max_bytes`（3.9）；默认 51200。
    pub tool_output_max_bytes: u64,
    /// 给模型看的截断，对应内核 `TruncateLimits.max_lines`（3.9，同为 `u32`）；默认 2000。
    pub tool_output_max_lines: u32,
    /// 采集进程输出时留头的字节数（G14）；默认 1048576。
    pub capture_head_bytes: u64,
    /// 采集进程输出时留尾的字节数（G14）；默认 1048576。
    pub capture_tail_bytes: u64,
    /// 单个内容块的上限，超过的不存，记 `Gone{NotKept}`；默认 16777216。
    pub blob_max_bytes: u64,
    /// 每个会话内容块总量上限，超了 `put_blob` 报错（D1）；默认 1073741824。
    pub blob_session_max_bytes: u64,
    /// 比这大的文件 read 直接返回 `Error`（STD4）；默认 10485760。
    pub read_max_bytes: u64,
}

impl Default for LimitsSection {
    /// SEC12 那张表的默认值。
    fn default() -> LimitsSection {
        LimitsSection {
            tool_output_max_bytes: 51_200,
            tool_output_max_lines: 2_000,
            capture_head_bytes: 1_048_576,
            capture_tail_bytes: 1_048_576,
            blob_max_bytes: 16_777_216,
            blob_session_max_bytes: 1_073_741_824,
            read_max_bytes: 10_485_760,
        }
    }
}

/// 读配置出错（5.5、N16）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ConfigError {
    /// 文件读不了。
    Io {
        /// 文件路径。
        path: String,
        /// 原因。
        message: String,
    },
    /// 解析不过，含严格文件里不认识的键（N16）。
    Parse {
        /// 文件路径。
        path: String,
        /// 原因。
        message: String,
    },
    /// 权限档里写到的工具名在工具表里查不到（5.3 规矩 4）。
    UnknownTool {
        /// 权限档名。
        profile: String,
        /// 查不到的工具名。
        tool: String,
    },
}

/// 按层读全部配置（5.3 规矩 3）：内置 < 全局 < 项目；不可信层只能加新名字（G1）。
/// `home` 是主目录，只用来找全局那一处 skill 目录 `<home>/.agents/skills`（5.3）；是 `None` 就不扫这一处。
pub fn load(layers: &[LayerDir], home: Option<&Path>) -> Result<Config, ConfigError> {
    loader::load(layers, home)
}
