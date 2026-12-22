# 06 名字表和配置 {#registry-config}

> 范围：13 张名字表、配置的层和信任、每种配置文件的写法和报错、名字怎么解析、`agent-std` 的 `register()`。
> 架构依据：`docs/02-architecture.md` 第 5 节（5.1–5.7）、第 9 节 SEC12、第 17 节“运行时目录”。
> 本文件的锚点给任务卡的 `read` 用。代码一律 include 源码原文；表格和步骤是规则。
> 读写文件：`config/` 下的代码直接用 `std::fs`（D10 只管 `tools/`、`ext/` 两个目录）。

## 1 十三张表总览 {#tables}

结论：6 张代码类的表在 `agent-runtime` 的 `Registry` 里，由各包的 `register()` 填；7 张文件类的表在 `agent-std` 的 `Config` 里，由 `config::load` 按层读；Phase 1 有内容的文件类表是 5 张（角色、命令到 Phase 2 才有）。

| # | 表名（`openagent list <表名>` 用这个） | 放什么 | 类 | 键 | 在哪 | 哪个 phase 起有内容 | Phase 1 的条目 |
|---|---|---|---|---|---|---|---|
| 1 | `providers` | 模型协议的实现 | 代码 | 协议名 | `Registry.providers` | 1 | `openai_compat`、`anthropic` |
| 2 | `tools` | 工具的实现 | 代码 | 工具名 | `Registry.tools` | 1 | `read`、`write`、`edit`、`bash` |
| 3 | `extensions` | 扩展的实现 | 代码 | 扩展名 | `Registry.extensions` | 1 | `instructions`、`skills`、`permissions`、`mcp` |
| 4 | `envs` | 造执行环境的函数 | 代码 | 环境名 | `Registry.envs` | 1 | `local` |
| 5 | `stores` | 存储的实现 | 代码 | 存储名 | `Registry.stores` | 1 | `jsonl` |
| 6 | `compactors` | 压缩器的实现 | 代码 | 压缩器名 | `Registry.compactors` | 1 | `summary`、`none` |
| 7 | `models` | 模型条目 | 文件 | 条目名 | `Config.models` | 1 | 内置 `models.toml` 里的全部条目 |
| 8 | `skills` | skill（名字、一句话、`SKILL.md` 路径） | 文件 | skill 名 | `Config.skills` | 1（机制，内置没有 skill） | 各层 `skills/` 目录里扫到的 |
| 9 | `prompts` | 提示词正文 | 文件 | 提示词名 | `Config.prompts` | 1 | `system`、`compact`、`tools/read`、`tools/write`、`tools/edit`、`tools/bash` |
| 10 | `profiles` | 权限档 | 文件 | 权限档名 | `Config.profiles` | 1 | `default`、`readonly` |
| 11 | `mcp` | 本地 MCP 服务 | 文件（写在 `config.toml` 里） | 服务名 | `Config.mcp` | 1（机制，内置没有服务） | 各可信层 `config.toml` 的 `[mcp.<名字>]` |
| 12 | `roles` | 角色文件 | 文件 | 角色名 | Phase 2 由骨架卡加 | 2 | 无 |
| 13 | `commands` | 命令模板 | 文件 | 命令名 | Phase 2 由骨架卡加 | 2 | 无 |

- 13 是 Phase 0–2 的数，不是上限。加表的门槛：同一类东西出现第二个真实实现，并且要在配置里按名字选；加表写 ADR，并改这张表。
- 规矩（`docs/02-architecture.md` 第 5 节 5.3）：一种东西一张表；按名字登记、按名字取；遍历按名字排序（`Table` 底下是 `BTreeMap`）。
- 代码类的表用 `Table::add`：重名报 `RegistryError::Duplicate{name}`。文件类的表用 `Table::overlay`：按层叠，规则见 {#layers}。两个方法的函数体归注册表那张卡（`05-runtime-driver.md#registry`）；本文件 {#layers} 的第 4 步写的是它们要守的规矩，两处不一致算 spec 的 bug。
- 另一个进程只能带来工具（MCP 服务）。它带来的工具不进 `tools` 表，由 `mcp` 扩展在装配时交出，名字是 `<服务名>__<工具名>`（{#table-mcp}）。

名字表的类型（`Table`、`Entry`、`Source`、`Layer`、`Registry`）：

<!-- include: crates/agent-runtime/src/registry.rs -->
```rust
//! 名字表（5.1、5.3）：通用的 `Table<T>`（名字 → 条目 + 来源），加 6 张代码类的表。
//!
//! 文件类的 7 张表也用 `Table<T>`，由 agent-std 的 `config/` 按层读进来（5.1）。

use std::collections::BTreeMap;
use std::sync::Arc;

use crate::traits::{Compactor, EnvFactory, Extension, Provider, Store, Tool};

/// 一张名字表（5.1、5.3 规矩 1）：一种东西一张表，按名字登记、按名字取，遍历按名字排序。
#[derive(Debug)]
pub struct Table<T> {
    entries: BTreeMap<String, Entry<T>>,
}

impl<T> Table<T> {
    /// 空表（5.1）。
    pub fn new() -> Table<T> {
        Table {
            entries: BTreeMap::new(),
        }
    }

    /// 登记代码类的条目（5.3 规矩 3）：重名直接报错。
    pub fn add(&mut self, name: &str, value: T, source: Source) -> Result<(), RegistryError> {
        let _ = (name, value, source);
        todo!()
    }

    /// 按层叠文件类的条目（5.3 规矩 3、G1）：后来的可信层盖掉前面的；不可信层只能加新名字，重名的记进 `ignored`。
    pub fn overlay(&mut self, name: &str, value: T, source: Source) {
        let _ = (name, value, source);
        todo!()
    }

    /// 按名字取（5.3 规矩 1）。
    pub fn get(&self, name: &str) -> Option<&T> {
        self.entries.get(name).map(|entry| &entry.value)
    }

    /// 按名字取整条，含来源、盖掉了谁、哪些被忽略（5.3 规矩 5，`openagent list` 用）。
    pub fn entry(&self, name: &str) -> Option<&Entry<T>> {
        self.entries.get(name)
    }

    /// 全部名字，按名字排序（5.3 规矩 1）。
    pub fn names(&self) -> Vec<String> {
        self.entries.keys().cloned().collect()
    }
}

impl<T> Default for Table<T> {
    /// 同 `Table::new()`（5.1）。
    fn default() -> Table<T> {
        Table::new()
    }
}

/// 名字表里的一条（5.3 规矩 5）：值、来源、盖掉了谁、因为不可信被忽略的同名条目。
#[derive(Debug)]
pub struct Entry<T> {
    /// 值。
    pub value: T,
    /// 来自哪里。
    pub source: Source,
    /// 被它盖掉的条目的来源（按层从低到高）。
    pub shadowed: Vec<Source>,
    /// 因为不可信被忽略的同名条目的来源（G1：“不可信的同名条目已忽略”）。
    pub ignored: Vec<Source>,
}

/// 条目的来源（5.3 规矩 2）：编译进来的 Rust、md 或 toml 文件、另一个进程。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Source {
    /// 编译进来的 Rust：哪个包的 `register()`。
    Code {
        /// 包名。
        package: String,
    },
    /// md 或 toml 文件。
    File {
        /// 哪一层。
        layer: Layer,
        /// 文件路径。
        path: String,
    },
    /// 另一个进程带来的工具（MCP 服务），工具名是 `<服务名>__<工具名>`。
    Process {
        /// 服务名。
        server: String,
    },
}

/// 文件类的层（5.3 规矩 3）：内置 < 全局 < 项目。包（Phase 2）由 P2-0 加。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Layer {
    /// 内置（编进程序的资产文件），可信。
    Builtin,
    /// 全局 `~/.open-agent`，可信。
    Global,
    /// 项目 `<项目>/.open-agent`：默认不可信，在全局配置里列出来才可信（5.3 规矩 6）。
    Project {
        /// 是否被列为可信。
        trusted: bool,
    },
}

/// 名字表的错误（5.3 规矩 3）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum RegistryError {
    /// 代码类重名。
    Duplicate {
        /// 重名的名字。
        name: String,
    },
}

/// 6 张代码类的表（5.1、5.2）。由各包的 `register()` 填（5.3 规矩 2）。
pub struct Registry {
    /// 模型协议表：`openai_compat`、`anthropic`。
    pub providers: Table<Arc<dyn Provider>>,
    /// 工具表：`read`、`write`、`edit`、`bash`。
    pub tools: Table<Arc<dyn Tool>>,
    /// 扩展表：`instructions`、`skills`、`permissions`、`mcp`。
    pub extensions: Table<Arc<dyn Extension>>,
    /// 执行环境表：`local`；条目是按根目录造 Env 的函数（R14）。
    pub envs: Table<EnvFactory>,
    /// 存储表：`jsonl`。
    pub stores: Table<Arc<dyn Store>>,
    /// 压缩器表：`summary`、`none`。
    pub compactors: Table<Arc<dyn Compactor>>,
}

impl Registry {
    /// 6 张空表（5.1、5.2）。
    pub fn new() -> Registry {
        todo!()
    }
}

impl Default for Registry {
    /// 同 `Registry::new()`（5.1）。
    fn default() -> Registry {
        Registry::new()
    }
}
```

### 1.1 providers：模型协议 {#table-providers}
- 放 `Arc<dyn Provider>`。键是协议名，也是模型条目里 `protocol` 的取值。
- Phase 1：`openai_compat`（`/chat/completions`）、`anthropic`（`/v1/messages`）。Phase 3 加 `attested`。
- 由 `register()` 用 `Source::Code{package: "agent-std"}` 登记（{#register}）。
- 模型条目的 `protocol` 写了表里没有的名字：装配时 `RuntimeError::UnknownName{table: "providers", name}`（{#resolve}）。

### 1.2 tools：工具 {#table-tools}
- 放 `Arc<dyn Tool>`。键是工具名。会话的 `names.tools` 只记这张表里的名字。
- Phase 1：`read`、`write`、`edit`、`bash`。Phase 2 加 `grep`、`find`、`ls`、`agent`；Phase 3 加 `browser`、`schedule`。
- 每个工具给模型看的说明取提示词表的 `tools/<工具名>`（{#table-prompts}）。
- MCP 服务带来的工具不在这张表里（{#table-mcp}）。

### 1.3 extensions：扩展 {#table-extensions}
- 放 `Arc<dyn Extension>`。键是扩展名，等于 `Extension::name()` 的返回值。
- Phase 1：`instructions`、`skills`、`permissions`、`mcp`（行为见 `10-std-extensions.md`）。Phase 2 加 `agents`；Phase 3 加 `memory`、`redact`、`limits`、`remote_mcp`、`stop`（`stop` 由宿主登记，见 `15-phase3.md#stop-all`）。
- `runtime`、`kernel` 两个名字保留，扩展不许叫这两个名字。
- 钩子的先后 = 会话 `names.extensions` 里的顺序（不是表的排序）。

### 1.4 envs：执行环境 {#table-envs}
- 放 `EnvFactory`：`Fn(&Path 根目录, &[PathBuf] 只读根) -> Result<Arc<dyn Env>, EnvError>`。造不出来会话就不开（R14）。
- Phase 1：`local`。Phase 3 加 `vm`。

### 1.5 stores：存储 {#table-stores}
- 放 `Arc<dyn Store>`。Phase 1：`jsonl`，会话目录是 `register()` 的参数 `session_dir`。Phase 3 加 `db`。

### 1.6 compactors：压缩器 {#table-compactors}
- 放 `Arc<dyn Compactor>`。Phase 1：`summary`（默认）、`none`。Phase 3 加 `personal`。

### 1.7 models：模型条目 {#table-models}
- 放 `ModelEntry`。来源：内置的 `crates/agent-std/models.toml`（编进程序），再叠各可信层的 `models.toml`（{#models-toml}）。
- 只从可信层读（规矩 6）。不可信的项目层里的 `models.toml` 不读。

### 1.8 skills {#table-skills}
- 放 `Skill { name, description, path }`。来源：各层的 skill 目录（{#skill-md}）。内置层没有 skill。
- 项目层（不可信）的 skill 只能加新名字；和可信层重名的被忽略（G1）。

### 1.9 prompts：提示词 {#table-prompts}
- 放 `String`（正文）。名字 = 文件在 `prompts/` 下的相对路径去掉 `.md`。
- Phase 1 的 6 个名字：`system`、`compact`、`tools/read`、`tools/write`、`tools/edit`、`tools/bash`。Phase 2 加 `coding`、`tools/grep`、`tools/find`、`tools/ls`、`tools/agent`。
- 只从可信层读（G3）。内置的 6 个永远在；可信层可以盖掉，不能删掉。

### 1.10 profiles：权限档 {#table-profiles}
- 放 `Profile`。名字 = 文件名去掉 `.toml`。内置 `default`、`readonly`。只从可信层读。写法见 {#profile-file}。

### 1.11 mcp：MCP 服务 {#table-mcp}
- 放 `McpServer { command, args, env }`。来源：各可信层 `config.toml` 的 `[mcp.<名字>]`（{#config-toml}）。不另设 `mcp.json`。
- 服务带来的工具名一律 `<服务名>__<工具名>`。服务名只许 `[A-Za-z0-9-]{1,64}`（不许有下划线，所以 `__` 一定是分隔符）。

### 1.12 roles：角色 {#table-roles}
- Phase 2 才有（机制 + 一个示例）。Phase 1 的 `Config` 里没有这张表；`openagent list roles` 列空表。

### 1.13 commands：命令 {#table-commands}
- Phase 2 才有（机制 + 一个示例）。Phase 1 的 `Config` 里没有这张表；`openagent list commands` 列空表。

## 2 层和信任 {#layers}

结论：文件类的表按层叠，后面的可信层盖掉前面的；不可信的层只能加新名字；管权限的东西只从可信层读。

### 2.1 有哪些层 {#layers-list}

| 先后 | 层（`Layer`） | 目录 | 可信 | Phase |
|---|---|---|---|---|
| 1 | `Builtin` | 没有目录：资产文件编进程序（`crates/agent-std/models.toml`、`prompts/`、`profiles/`） | 是 | 1 |
| 2 | `Global` | `~/.open-agent` | 是 | 1 |
| 3 | 包 | `~/.open-agent/packs/<名字>/` 或 `--pack <目录>` | 是 | 2（Phase 1 没有） |
| 4 | `Project{trusted}` | `<项目>/.open-agent` | 默认不可信；全局 `config.toml` 的 `[trust] projects` 列了这个项目才可信 | 1 |

- Phase 3 的账户层就是虚拟机里的全局目录，不另加一层。
- 层的清单和主目录由入口程序给（`config::load(layers, home)`）。标准做法是 `layers::standard(global, project, project_trusted)`（{#layers-code}）。
- skill 目录在全局层和项目层各另有一处：全局层是主目录下的 `.agents/skills`（`~/.agents/skills`，`~` 是主目录，设了 `OPEN_AGENT_HOME` 也不变），项目层是 `<项目>/.agents/skills`（{#skill-md}）。

### 2.2 每层读哪些文件 {#layers-files}

| 文件 | 内置 | 全局 | 项目（不可信） | 项目（可信） |
|---|---|---|---|---|
| `config.toml` | 无 | 读 | 不读 | 读（`[trust]` 除外） |
| `models.toml` | 读（资产） | 读 | 不读 | 读 |
| `profiles/<名字>.toml` | 读（资产） | 读 | 不读 | 读 |
| `prompts/<名字>.md`、`prompts/tools/<工具>.md` | 读（资产） | 读 | 不读 | 读 |
| `skills/<名字>/SKILL.md`、`<主目录或项目>/.agents/skills/<名字>/SKILL.md` | 无 | 读 | 读（只能加新名字） | 读 |
| `AGENTS.md` 等说明文件 | 无 | 读（全局一份，loader 读进 `Config.instructions`，见 {#loader}） | 读（会话根目录一份，instructions 扩展装配时经 `Env` 读，G3 的例外，见 `10-std-extensions.md#instructions`） | 读（同左） |

- “不读”就是当它不存在：不报错。不可信项目层里存在而没读的文件和目录各记一条警告，放进 `Config.warnings`（{#loader} 第 8 步）。
- 文件不存在不报错；存在而读不了报 `ConfigError::Io`。

### 2.3 叠表的算法（`Table::overlay` 的规矩，loader 照此调用） {#layers-overlay}

对一张文件类的表，按层的先后，对每层的每个条目调一次 `overlay(name, value, source)`：
1. 算这条来源可不可信：`Source::File{layer: Builtin | Global}` 可信；`Source::File{layer: Project{trusted}}` 看 `trusted`；`Source::Code`、`Source::Process` 算可信。
2. 表里没有这个名字：放进去，`shadowed`、`ignored` 都是空的。
3. 表里有这个名字，新来的可信：新值和新来源替换旧的；旧来源追加到 `shadowed` 末尾；`ignored` 不动。
4. 表里有这个名字，新来的不可信：表里的不动；新来源追加到 `ignored` 末尾（`openagent list` 标“不可信的同名条目已忽略”）。表里那条本身也不可信时一样：先到的留下。
5. 同一层里不会出现同一个名字两次（loader 先在层内去重，见各文件的小节）。

### 2.4 例子：两层冲突 {#layers-example}

全局 `~/.open-agent/skills/` 有 `deploy`；项目 `<项目>/.open-agent/skills/` 有 `deploy`、`lint`。

| 情况 | `skills` 表的结果 |
|---|---|
| 项目不可信 | `deploy`：值和来源取全局，`ignored = [项目的 deploy]`；`lint`：来自项目 |
| 项目在 `[trust] projects` 里（可信） | `deploy`：值和来源取项目，`shadowed = [全局的 deploy]`；`lint`：来自项目 |

同理，全局 `prompts/system.md` 盖掉内置的 `system`：`entry("system").source = File{Global, "<全局>/prompts/system.md"}`，`shadowed = [File{Builtin, "builtin:prompts/system.md"}]`。

### 2.5 层的代码 {#layers-code}

<!-- include: crates/agent-std/src/config/layers.rs -->
```rust
//! 层（5.3 规矩 3、规矩 6、G1、G2）：内置 < 全局 `~/.open-agent` < 项目 `<项目>/.open-agent`。包（Phase 2，G9）由 P2-0 加。

use std::path::{Path, PathBuf};

use agent_runtime::Layer;

use super::ConfigError;

/// 一层目录（5.3 规矩 3）：层的清单由入口程序给。内置层没有目录，资产编进程序（第 17 节）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct LayerDir {
    /// 哪一层，含是否可信（5.3 规矩 6）。
    pub layer: Layer,
    /// 这一层的目录。
    pub dir: PathBuf,
}

impl LayerDir {
    /// 这一层可不可信：内置、全局可信；项目只有被列为可信时才可信（5.3 规矩 6）。
    pub fn trusted(&self) -> bool {
        todo!()
    }
}

/// 项目可不可信（5.3 规矩 6）：读全局那一层的 `<global>/config.toml` 的 `[trust] projects`，`project` 和其中一项
/// 按解析后的真实路径整项相等就可信，不做前缀匹配。`config.toml` 不存在算空清单。
pub fn project_trusted(global: &Path, project: &Path) -> Result<bool, ConfigError> {
    let _ = (global, project);
    todo!()
}

/// 标准的两层目录（第 17 节“运行时目录”）：全局 `global`（即 `~/.open-agent`）和项目 `<project>/.open-agent`；
/// 项目默认不可信，`project_trusted` 为真才可信（5.3 规矩 6）。
pub fn standard(global: &Path, project: &Path, project_trusted: bool) -> Vec<LayerDir> {
    let _ = (global, project, project_trusted);
    todo!()
}
```

函数的规则：
1. `LayerDir::trusted()`：`Builtin` → `true`；`Global` → `true`；`Project{trusted}` → `trusted`。
2. `project_trusted(global, project)`：
   1. 读 `<global>/config.toml`。不存在 → `Ok(false)`。读不了 → `Io{path, message}`（`message` 是 `std::io::Error` 的 `to_string()`）。
   2. 按 `ConfigFile` 严格解析；不过 → `Parse{path, message}`（`message` 是 toml 库错误的 `to_string()`）。
   3. `[trust] projects` 里每一项必须是绝对路径；有一项不是 → `Parse{path, message: "[trust] projects entry is not an absolute path: <原样的那一项>"}`。
   4. `project` 做 `agent_runtime::os::real_path`；失败 → `Ok(false)`。路径的规范化一律用它，不用标准库的：标准库的在 Windows 上给出带 `\\?\` 前缀的路径，不能当会话根目录和只读根，给模型看也不能直接用。
   5. 每一项做 `agent_runtime::os::real_path`；失败的跳过。有一项和第 4 步的结果整项相等 → `Ok(true)`。不做前缀匹配：列了 `/w/app`，`/w/app/sub` 不可信。
   6. 都不等 → `Ok(false)`。
   - `path` 一律写 `<global>/config.toml` 拼出来的原样路径（不取真实路径）。
3. `standard(global, project, project_trusted)` 返回两项，顺序固定：
   1. `LayerDir{layer: Global, dir: global}`；
   2. `LayerDir{layer: Project{trusted: project_trusted}, dir: project.join(".open-agent")}`。
   - 不检查目录在不在。

## 3 配置文件 {#config-files}

### 3.1 config.toml {#config-toml}

- 路径：`~/.open-agent/config.toml`（全局）；`<项目>/.open-agent/config.toml`（只在项目可信时读）。
- 严格：不认识的键报错（`#[serde(deny_unknown_fields)]`）。只从可信层读。
- 类型：

<!-- include: crates/agent-std/src/config/mod.rs -->
```rust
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
```

完整例子（全局那一份）：

```toml
model = "deepseek-flash"
profile = "default"
compactor = "summary"

[trust]
projects = ["/home/me/work/app"]

[mcp.github]
command = "github-mcp-server"
args = ["stdio"]
env = ["GITHUB_PERSONAL_ACCESS_TOKEN"]

[mcp.files]
command = "python3"
args = ["/home/me/mcp/files_server.py"]

[roles]
small = "deepseek-flash"

[env.local]
pass_env = ["CARGO_HOME", "RUSTUP_HOME"]
# shell = "bash"

[limits]
tool_output_max_bytes = 51200
tool_output_max_lines = 2000
capture_head_bytes = 1048576
capture_tail_bytes = 1048576
blob_max_bytes = 16777216
blob_session_max_bytes = 1073741824
read_max_bytes = 10485760

[ext.mcp]
call_timeout_ms = 300000
timeout_ms = 30000
```

字段表：

| 键 | 类型 | 默认值 | 含义 | 取值范围、限制 |
|---|---|---|---|---|
| `model` | 字符串 | 无 | 默认用哪个模型条目；`--model` 盖过它 | 必须是 `models` 表里的名字（{#resolve}） |
| `profile` | 字符串 | 无（等于用 `default`） | 默认用哪个权限档；`--profile` 盖过它 | 必须是 `profiles` 表里的名字 |
| `compactor` | 字符串 | 无（等于用 `summary`） | 会话用哪个压缩器；设成 `none` 就不压缩（R1-8） | 必须是 `compactors` 表里的名字（{#resolve}） |
| `[trust] projects` | 字符串数组 | `[]` | 可信的项目目录 | 每项必须是绝对路径；只认全局层；按真实路径整项相等比 |
| `[mcp.<名字>] command` | 字符串 | 必填 | 要起的程序 | 经 `Env` 起（`ExecCommand::Program`，不经 shell）；不带路径的名字按 `PATH` 找（`agent_runtime::os::find_program`，Windows 上按 `PATHEXT` 补扩展名） |
| `[mcp.<名字>] args` | 字符串数组 | `[]` | 参数 | 原样传 |
| `[mcp.<名字>] env` | 字符串数组 | `[]` | 环境变量白名单（`agent_runtime::os::env_allowed`）之外要透传给服务的环境变量名 | 只写变量名，不写值 |
| `[roles] small` | 字符串 | 无（压缩用会话当前的模型） | 压缩器用的小模型 | `models` 表里的名字 |
| `[env.local] pass_env` | 字符串数组 | `[]` | 环境变量白名单之外，还要传给子进程的环境变量名；白名单按系统分（`agent_runtime::os::env_allowed`：Unix 是 `UNIX_ENV`，分大小写；Windows 是 `WINDOWS_ENV`，不分） | 只写变量名，按名字整个比 |
| `[env.local] shell` | 字符串 | 无（按系统的默认顺序找，见 `agent_runtime::os::find_shell`） | 点名本地执行环境用哪个 shell，原样交给 `agent_runtime::os::find_shell` | 只写名字就在 `PATH` 里找，带分隔符的必须是绝对路径；配置了就只找它，找不到时本地环境起不来，说明是 `agent_runtime::os::CONFIGURED_SHELL_NOT_FOUND`；和 `pass_env` 一样只从可信层来 |
| `[limits] <键>` | 整数 | 见 {#limits} | 尺寸上限 | 每个 ≥ 1 |
| `[ext.<名字>]` | 表 | 无（扩展拿到 `null`） | 原样交给那个扩展（`AssembleCtx.config`） | 各扩展自己定；`timeout_ms` 是钩子超时（R7），由运行时读，默认 30000 |

- `[mcp.<名字>]` 的名字不合 `[A-Za-z0-9-]{1,64}` → `Parse{path, message: "mcp server name must match [A-Za-z0-9-]{1,64}: <名字>"}`。
- `[limits]` 里有值是 0 → `Parse{path, message: "[limits] <键> must be at least 1"}`。
- 多个可信层都有 `config.toml` 时的合并规则见 {#loader} 第 3 步。

报错原文（`ConfigError` 的字段内容；命令行按 {#errors} 的格式打印，退出码 1）：

| 情况 | `ConfigError` |
|---|---|
| 文件存在但读不了 | `Io{path, message: <std::io::Error 的 to_string()>}` |
| 不是合法 TOML、类型不对、有不认识的键 | `Parse{path, message: <toml 库错误的 to_string()>}`；不认识的键时 `message` 里含 ``unknown field `<键>` `` |
| `[trust] projects` 有相对路径 | `Parse{path, message: "[trust] projects entry is not an absolute path: <那一项>"}` |
| MCP 服务名不合格式 | `Parse{path, message: "mcp server name must match [A-Za-z0-9-]{1,64}: <名字>"}` |
| `[limits]` 有 0 | `Parse{path, message: "[limits] <键> must be at least 1"}` |

### 3.2 [limits] 总表 {#limits}

这是 `[limits]` 的唯一总表，别的 spec 只引用它。键名定死；没写的键取默认值；类型和默认值以 `LimitsSection`（`config/mod.rs`，见 {#config-toml}）为准。

| 键 | 类型 | 默认值 | 管什么 | 谁执行 |
|---|---|---|---|---|
| `tool_output_max_bytes` | `u64` | 51200 | 给模型看的截断，对应内核 `TruncateLimits.max_bytes` | 运行时 `ingest.rs` |
| `tool_output_max_lines` | `u32` | 2000 | 给模型看的截断，对应内核 `TruncateLimits.max_lines` | 运行时 `ingest.rs` |
| `capture_head_bytes` | `u64` | 1048576 | 采集进程输出时留头的字节数，中间的丢掉，记总字节数 | `env/local.rs`（`LocalEnv::new` 的参数） |
| `capture_tail_bytes` | `u64` | 1048576 | 采集进程输出时留尾的字节数 | `env/local.rs` |
| `blob_max_bytes` | `u64` | 16777216 | 单个内容块的上限：`put_blob` 收到比它长的报 `BlobTooLarge`，什么都不存；运行时存被截断的输出时遇到它记 `Gone{NotKept}`，工具经 `Blobs::put` 遇到它自己处理 | `store/jsonl.rs`（`JsonlStore::new` 的参数） |
| `blob_session_max_bytes` | `u64` | 1073741824 | 每个会话内容块总量上限，超了 `put_blob` 报 `BlobQuota`，那次工具结果记成 `Error` | `store/jsonl.rs`（`JsonlStore::new` 的参数） |
| `read_max_bytes` | `u64` | 10485760 | 比这大的文件 read 直接返回 `Error` | `tools/read.rs`（`ReadTool::new` 的参数） |

- 每个值必须 ≥ 1，否则 `Parse{path, message: "[limits] <键> must be at least 1"}`。
- 只从可信层读；多个可信层按键合并（后面的层写了哪个键就盖哪个键）。

### 3.3 models.toml {#models-toml}

- 路径：内置 `crates/agent-std/models.toml`（编进程序，`models::builtin()`）；`~/.open-agent/models.toml`；可信项目的 `<项目>/.open-agent/models.toml`。
- 严格：不认识的键报错。只从可信层读。条目按名字整条替换（后面的可信层盖前面的，不按字段合并）。
- 文件的类型：

<!-- include: crates/agent-std/src/config/models.rs -->
```rust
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
    let _ = text;
    todo!()
}

/// 内置的 `models.toml`（第 17 节资产 `crates/agent-std/models.toml`，编进程序）。
pub fn builtin() -> ModelsFile {
    todo!()
}
```

- 条目的类型是 `agent-runtime` 的 `ModelEntry`（`traits.rs`，全文见 `04-runtime-contracts.md#provider`）。字段表（名字和类型以源码为准）：

| 键 | 类型 | 默认值 | 含义 | 取值范围 |
|---|---|---|---|---|
| `vendor` | 字符串 | 必填 | 厂商，只用于显示 | 任意 |
| `protocol` | 字符串 | 必填 | 模型协议表里的名字 | `openai_compat`、`anthropic` |
| `id` | 字符串 | 必填 | 厂商的模型 id | 任意 |
| `base_url` | 字符串 | 必填 | 接口地址 | 以 `http://` 或 `https://` 开头（由 Provider 用；loader 不查） |
| `key` | 表 `{ env = "<变量名>" }` | 必填 | 密钥从哪个环境变量取；Phase 3 加 `{ vault = "<名字>" }` | Phase 1 只有 `env` |
| `window` | 整数 | 必填 | 上下文窗口（token） | ≥ 0；0 表示不知道，压缩器不按阈值触发 |
| `price` | 表 `{ input, output, cache_read, cache_write }`，可另加 `above` | 必填，四个键都要写 | 每百万 token 的价格，单位是百万分之一个货币单位 | 每项 ≥ 0 |
| `price.above` | 表 `{ prompt_tokens, input, output, cache_read, cache_write }` | 不写（只有一档，一直用 `price` 的四项） | 提示超过门槛时的那一档：一次调用的提示 token（`input_tokens + cache_read + cache_write`）大于 `prompt_tokens` 时，这一次调用的四项都按这一档算；等于门槛仍用 `price` 自己的四项。两个 Provider 算花费时看（算法和算例见 `07-std-providers.md#usage`） | 写了就五个键都要写；每项 ≥ 0；单位同 `price` |
| `caps` | 表 `{ images, parallel_tools, thinking }` | 必填，三个键都要写 | 能力 | 布尔 |
| `compat` | 表 | 空表 | 这家的怪癖，封闭的键清单 | 见下表 |
| `options` | 表 | 空表 | 原样带给厂商的参数。提醒：Anthropic 在 `anthropic-version: 2026-10-21` 上对 `temperature`、`top_p`、`top_k` 一律回 400（https://platform.claude.com/docs/en/api/versioning ）；这里不拦，写了就照发，厂商拒了是 `Invalid`，信息里带厂商的原文 | 任意 |
| `timeouts` | 表 `{ connect_ms, headers_ms, idle_ms }` | 不写的键分别取 `connect_ms = 5000`、`headers_ms = 600000`、`idle_ms = 300000` | 三个超时（毫秒）：建连接、请求发出后等响应头、流里两次收到字节之间的空闲。两个 Provider 的 HTTP 客户端看（`07-std-providers.md#timeouts`） | 每项 ≥ 0；`0` 表示不设上限；不认识的键报错 |

`compat` 的键（封闭清单，不认识的键报错；以 `Compat` 的源码为准，键的作用由 `07-std-providers.md` 定）：

| 键 | 类型 | 默认值 | 含义 |
|---|---|---|---|
| `headers` | 表：头名 → 字符串，或 `{ env = "<变量名>" }` | 空表 | 额外的请求头；和 Provider 自己的头同名时换掉那一条，只有 `anthropic-beta` 是并进去（`07-std-providers.md#compat`、`07-std-providers.md#thinking-prefix`） |
| `thinking_replay` | 字符串 | 不写 = `all` | 历史里的思考块回给厂商的范围：`all`、`last_turn`、`none`（`07-std-providers.md#thinking`） |
| `overflow_pattern` | 字符串（正则） | 不写 | 判“上下文超长”的正则，用 `regex`（线性时间）。`models::parse` 时就编译一次查过，编不过报 `Parse`（见下面的“报错”） |
| `thinking_format` | 字符串：`"openai"`、`"deepseek"`、`"none"` 之一 | 不写 = `openai` | 只有 `openai_compat` 看（`anthropic` 协议不看）：思考参数怎么发、`reasoning_content` 回不回（`07-std-providers.md#compat`） |
| `stream_usage` | 布尔 | 不写 = `true` | 只有 `openai_compat` 看（`anthropic` 协议不看）：发不发 `"stream_options": {"include_usage": true}`（`07-std-providers.md#compat`） |
| `prefix_mismatch` | 字符串：`"drop_block"`、`"error"` 之一 | 不写 = 什么都不发 | 只有 `anthropic` 看（`openai_compat` 协议不看）：思考块过不了厂商的前缀检查时怎么办。写了并且 `caps.thinking` 是 `true`，请求就带 `anthropic-beta: thinking-binding-controls-2026-08-01` 头和 `thinking.block_binding.prefix_mismatch_behavior`（`07-std-providers.md#thinking-prefix`）。内置的三个 Claude 条目写 `"drop_block"`；`"error"` 给测试用 |

完整例子：

```toml
[models.deepseek-flash]
vendor = "deepseek"
protocol = "openai_compat"
id = "deepseek-flash"
base_url = "https://api.deepseek.com"
key = { env = "DEEPSEEK_API_KEY" }
window = 1000000
price = { input = 300000, output = 1200000, cache_read = 6000, cache_write = 0 }
caps = { images = false, parallel_tools = true, thinking = true }
compat = { thinking_replay = "all", thinking_format = "deepseek", overflow_pattern = "(?i)context length|too long" }
options = { }
```

- 内置的条目全文见 `07-std-providers.md`（`crates/agent-std/models.toml`，由那一份 spec include）。
- `models::parse(text)` 的步骤：
  1. `toml::from_str::<ModelsFile>(text)`；失败 → `Parse{path: "", message: <toml 库错误的 Display>}`。
  2. 按名字顺序（`BTreeMap` 的顺序）看每个条目：`compat.overflow_pattern` 是 `Some(p)` 时 `regex::Regex::new(p)`；第一个编不过的 → `Parse{path: "", message: "models.<名字>.compat.overflow_pattern is not a valid pattern: <regex 的错误>"}`，`<名字>` 是条目名，`<regex 的错误>` 是 `regex::Error` 的 `Display` 原样。编过的正则不留（Provider 用的时候自己编）。
  3. 返回 `Ok(ModelsFile)`。
- 报错：读不了 `Io{path, message}`；解析不过、正则编不过都是 `Parse`（上面第 1、2 步）。`models::parse(text)` 自己不知道文件名，返回的 `Parse.path` 是空串，由 loader 填上真实路径。内置的 `models::builtin()` 也走 `parse`，所以内置条目的正则同样查过。

### 3.4 权限档 profiles/<名字>.toml {#profile-file}

- 路径：内置 `crates/agent-std/profiles/default.toml`、`readonly.toml`（编进程序，`profiles::builtin()`）；`~/.open-agent/profiles/<名字>.toml`；可信项目的 `<项目>/.open-agent/profiles/<名字>.toml`。
- 名字 = 文件名去掉 `.toml`，必须合 `[A-Za-z0-9_-]{1,64}`，否则 `Parse{path, message: "profile file name must match [A-Za-z0-9_-]{1,64}: <文件名>"}`。`profiles/` 下别的扩展名的文件不管。
- 严格：不认识的键报错。只从可信层读。按名字整份替换。
- 类型：

<!-- include: crates/agent-std/src/config/profiles.rs -->
```rust
//! 权限档（5.6、G6、G7）：严格，不认识的键报错（N16）；只从可信层读（5.3 规矩 6）。

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use agent_runtime::{AskMode, EffectClass, Table};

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
    let _ = text;
    todo!()
}

/// 内置的两份权限档 `default`、`readonly`（5.2；第 17 节资产 `profiles/default.toml`、`profiles/readonly.toml`，编进程序）。
pub fn builtin() -> BTreeMap<String, Profile> {
    todo!()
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
    let _ = (profile_name, profile, tools, mcp);
    todo!()
}
```

字段表：

| 键 | 类型 | 默认值 | 含义 | 取值 |
|---|---|---|---|---|
| `default` | 字符串 | 必填 | 一条规则都没匹配到时的结论 | `allow`、`ask`、`deny` |
| `ask` | 字符串 | `suspend` | 钩子 2 汇总是 `Ask` 时：停下等批准，或按拒绝 | `suspend`、`deny` |
| `[[rule]] tools` | 字符串数组 | 必填，不能为空 | 工具名；以 `*` 结尾的是前缀匹配，单独一个 `*` 匹配全部 | 工具名或 `前缀*` |
| `[[rule]] effect` | 字符串数组 | 不写 = 不按效果筛 | 按 `CallInfo.effect` 匹配 | `ReadOnly`、`LocalWrite`、`Exec`、`External` |
| `[[rule]] paths` | 字符串数组 | 不写 = 不按路径筛 | 按 `CallInfo.paths` 匹配，相对会话根目录，分隔符一律按 `/` 比（Windows 上的 `\` 在匹配前换成 `/`，见 `10-std-extensions.md#permissions-hook`）；globset，`*` 不跨 `/`，`**` 跨 | glob |
| `[[rule]] access` | 字符串数组 | 不写 = 不按读写筛 | 按路径的读写匹配 | `read`、`write` |
| `[[rule]] verdict` | 字符串 | 必填 | 这条规则的结论 | `allow`、`ask`、`deny` |

- 匹配的算法和例子表在 `10-std-extensions.md#permissions`。
- `profiles::parse(text)` 做完 TOML 解析后再查两件事，按规则的先后（从 1 数起）：
  1. `tools` 为空 → `Parse{path: "", message: "rule <n> has an empty tools list"}`。
  2. `paths` 里每一项先 NFC、再 `to_lowercase`，用 `globset::GlobBuilder::new(<那一项>).literal_separator(true).build()` 编译；失败 → `Parse{path: "", message: "invalid glob in rule <n>: <原样的那一项>: <globset 错误的 to_string()>"}`。
  - `path` 由 loader 填上真实路径。
- 工具名的检查（规矩 4：写到的工具名在表里查不到报错）由 `check_tools` 做，规则见 {#resolve} 第 4 条。

内置的两份（真内容）：

<!-- include: crates/agent-std/profiles/default.toml -->
```toml
# Built-in permission profile "default" (docs/04-spec/10-std-extensions.md#permissions).
# Reading is allowed. Every other call (write, edit, bash, MCP tools) asks for approval first.
default = "ask"
ask = "suspend"

[[rule]]
tools = ["read"]
verdict = "allow"
```

<!-- include: crates/agent-std/profiles/readonly.toml -->
```toml
# Built-in permission profile "readonly" (docs/04-spec/10-std-extensions.md#permissions).
# Only reading is allowed. Every other call is denied; nothing waits for approval.
default = "deny"
ask = "deny"

[[rule]]
tools = ["read"]
verdict = "allow"
```

### 3.5 MCP 服务表 {#mcp-config}

- 写在可信层 `config.toml` 的 `[mcp.<名字>]` 下（例子见 {#config-toml}）。没有单独的文件。
- 类型：

<!-- include: crates/agent-std/src/config/mcp.rs -->
```rust
//! MCP 服务表（5.2、第 8 节、G13）：本地进程，只从可信层读（5.3 规矩 6：要启动的进程）。

use serde::{Deserialize, Serialize};

/// 一个本地 MCP 服务（第 8 节）：通过 `Env` 起进程，只做 stdio、只做工具（D4、G13）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct McpServer {
    /// 要起的程序。
    pub command: String,
    /// 参数。
    #[serde(default)]
    pub args: Vec<String>,
    /// 白名单之外要传给服务的环境变量名，逐个写明（第 8 节、G11）。
    #[serde(default)]
    pub env: Vec<String>,
}
```

| 键 | 类型 | 默认值 | 含义 |
|---|---|---|---|
| `command` | 字符串 | 必填 | 程序 |
| `args` | 字符串数组 | `[]` | 参数 |
| `env` | 字符串数组 | `[]` | 环境变量白名单（`agent_runtime::os::env_allowed`）之外要透传的环境变量名，经 `ExecSpec.pass_env` 交给 Env |

- 严格：`[mcp.<名字>]` 下有别的键报错（`unknown field`）。
- 同一个服务名在几个可信层都写了：整条替换，后面的层赢（`shadowed` 记前面的）。
- 握手超时不设键（探测 3 秒、整个握手 10 秒，写死在 `ext/mcp/handshake.rs` 的常量里，见 `10-std-extensions.md#mcp-handshake`）。调用超时在 `[ext.mcp] call_timeout_ms`（`10-std-extensions.md#mcp`）。

### 3.6 SKILL.md {#skill-md}

- 目录结构（agentskills.io）：`<skill 目录>/<名字>/SKILL.md`，同一目录下可放 `scripts/`、`references/`、`assets/` 等附带文件。
- 全局层和项目层各扫两个 skill 目录，先后固定：
  1. `<层目录>/skills`（全局 `~/.open-agent/skills`，项目 `<项目>/.open-agent/skills`）；
  2. 全局层是 `<home>/.agents/skills`（`home` 是 `config::load` 收到的主目录，不跟 `OPEN_AGENT_HOME` 走；是 `None` 就没有这一处），项目层是 `<项目>/.agents/skills`（层目录的上一级）。
- 宽松：开头有不认识的字段不报错，也不读。只取 `name`、`description`。
- 类型和解析函数：

<!-- include: crates/agent-std/src/config/skills.rs -->
```rust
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
```

`parse_frontmatter(text)` 的子集（手写，不用 YAML 库）：
1. 去掉开头的 UTF-8 BOM。每行去掉行尾的 `\r`。
2. 第一行（去掉行尾空白）必须是 `---`；不是 → 错误 `SKILL.md must start with a --- line`。
3. 往下找第一个（去掉行尾空白后）等于 `---` 的行；找不到 → 错误 `SKILL.md front matter is not closed with a --- line`。两行之间是头部。
4. 头部逐行处理：
   1. 空行、去掉前导空白后以 `#` 开头的行：跳过。
   2. 以空格或制表符开头的行（缩进行）：属于上一个键。上一个键是 `|`、`>` 块时是块的内容；否则是子项，整体跳过。
   3. 顶格的行必须是 `键: 值` 或 `键:`：键只含 `A-Z a-z 0-9 _ -`，后面紧跟 `:`，`:` 后面是空格或行尾。不是 → 错误 `unsupported front matter line <行号>: <原样的行>`（行号从文件第 1 行数起）。
   4. 键不是 `name`、`description`：值不看，跳过（它下面的缩进行也跳过）。
   5. 键是 `name` 或 `description`，值去掉首尾空白后：
      - 是 `|`、`|-`、`|+`、`>`、`>-`、`>+` 之一：块。后面连续的缩进行和空行是块的内容；每行去掉首尾空白，丢掉空行，用一个空格连起来。
      - 以 `"` 开头：必须以 `"` 结尾且长度 ≥ 2，取中间；`\"` 换成 `"`，`\\` 换成 `\`，别的 `\` 原样留下。不以 `"` 结尾 → 错误 `unterminated quoted value for <键>`。
      - 以 `'` 开头：必须以 `'` 结尾且长度 ≥ 2，取中间；`''` 换成 `'`。不以 `'` 结尾 → 错误 `unterminated quoted value for <键>`。
      - 以 `[`、`{`、`&`、`*`、`!` 开头，或值为空：错误 `<键> must be a single-line value or a | or > block`。
      - 别的（普通标量）：有 ` #` 的从那里截掉，再去掉首尾空白。
   6. 同一个键（`name` 或 `description`）出现两次 → 错误 `duplicate key <键>`。
5. 查结果：
   1. 没有 `name` 或值为空 → 错误 `SKILL.md front matter has no name`；`description` 同理 → `SKILL.md front matter has no description`。
   2. `name` 必须 1–64 个字符，只含小写字母、数字、`-`，不以 `-` 开头或结尾，没有连续的 `--`；否则错误 `invalid skill name: <name>`。
   3. `description` 去掉首尾空白后 1–1024 个字符（按 `char` 数）；超了 → 错误 `description is longer than 1024 characters`。
6. 所有错误都是 `ConfigError::Parse{path: "", message: <上面的原文>}`，`path` 由 loader 填。

反例（每条都返回错误）：

| 头部内容 | 错误原文 |
|---|---|
| 文件第一行是 `# Deploy` | `SKILL.md must start with a --- line` |
| 只有开头的 `---`，没有结尾的 | `SKILL.md front matter is not closed with a --- line` |
| 第 2 行是 `- item` | `unsupported front matter line 2: - item` |
| `name: [deploy]` | `name must be a single-line value or a \| or > block` |
| `description:`（值为空，下面是缩进的列表） | `description must be a single-line value or a \| or > block` |
| `name: "deploy` | `unterminated quoted value for name` |
| 两行 `name: a` | `duplicate key name` |
| 没有 `description` | `SKILL.md front matter has no description` |
| `name: Deploy_Tool` | `invalid skill name: Deploy_Tool` |

正例：

```markdown
---
name: pdf-tools
description: >
  Extract text and tables from PDF files.
  Use when the user mentions PDFs.
license: Apache-2.0
metadata:
  author: someone
---
# PDF tools
```
→ `name = "pdf-tools"`，`description = "Extract text and tables from PDF files. Use when the user mentions PDFs."`。

loader 怎么用它（每一层，每个 skill 目录，按上面的先后）：
1. skill 目录不存在 → 跳过。
2. 列出它的直接子目录，按名字排序。子目录里没有 `SKILL.md` 普通文件 → 跳过。
3. `SKILL.md` 做 `agent_runtime::os::real_path`，必须在 skill 目录做 `agent_runtime::os::real_path` 之后的结果下面；不在（符号链接指到外面）→ 跳过，记一条警告 `skill <SKILL.md 路径> skipped: it links outside <skill 目录>`。
4. 先用 `std::fs::metadata` 看第 3 步的真实路径的长度：大于 1048576 字节 → 跳过，不读，警告 `skill <路径> skipped: it is larger than 1048576 bytes`。不大于才读文件（不是 UTF-8 → 跳过，警告 `skill <路径> skipped: not valid UTF-8`），`parse_frontmatter`。出错 → 跳过，警告 `skill <路径> skipped: <错误原文>`。
5. `name` 和子目录名不同 → 跳过，警告 `skill <路径> skipped: name <name> does not match folder <子目录名>`。
6. 同一层里已经有这个名字（第 1 个 skill 目录先到）→ 跳过，不警告。
7. 得到 `Skill{name, description, path: <agent_runtime::os::real_path 之后的 SKILL.md 路径，转成字符串>}`，调 `overlay(name, skill, Source::File{layer, path})`。
- 警告的去处：按产生的先后追加进 `Config.warnings`（{#loader}）。警告里的 `<路径>`、`<skill 目录>` 是拼出来的路径（`<skill 目录>/<子目录名>/SKILL.md`，不取真实路径），用 `agent_runtime::os::display_path` 写成文字。`openagent list`、`openagent doctor` 把它打出来；它不算错误。

只读根（`SessionConfig.ro_roots`，命令行按可信层只给主会话算；子会话沿用父会话的那一份，`agents` 扩展装配时从 `AssembleCtx.ro_roots` 拿，`14-phase2.md#agents-ext`）：清单、顺序、取真实路径和去重的规矩以 `11-cli.md#open` 第 10 步为准。按顺序是：全局目录下的 `skills`；主目录下的 `.agents/skills`；全局目录本身（它在项目目录里面时）；项目被列为可信时，项目的 `.open-agent`、`.agents`；项目的 `.git`（可信不可信都列）。前两项是可信层的 skill 目录，模型用 read 读它们；后面几项本来就在会话根目录里面，列进来只为让 `Env::resolve` 对它们的写一律回 `ReadOnly`（只读根放在根目录里面时只读根优先，`08-std-store-env.md#env-resolve`）：这些目录里的东西下次打开时带着权限生效（`.git` 里的钩子和配置下次跑 git 时执行），模型不能用写文件的工具改它们。不可信项目的 `.open-agent`、`.agents` 不列：那一层本来就带不了权限。

### 3.7 提示词文件 {#prompt-files}

- 路径：内置 `crates/agent-std/prompts/system.md`、`compact.md`、`prompts/tools/{read,write,edit,bash}.md`；可信层的 `<层目录>/prompts/<名字>.md` 和 `<层目录>/prompts/tools/<工具名>.md`。
- 名字：`prompts/x.md` → `x`；`prompts/tools/y.md` → `tools/y`。只看这两级，更深的目录不管；不是 `.md` 的文件不管。
- 正文原样（不去空白）。不是 UTF-8 → `Parse{path, message: "not valid UTF-8"}`。
- 只从可信层读（G3）。不可信项目层的 `prompts/` 不读。

<!-- include: crates/agent-std/src/config/prompts.rs -->
```rust
//! 提示词表（5.2、G3）：只从可信层读。Phase 1 是 `system`、`compact`、4 个工具说明。

use std::collections::BTreeMap;

/// 内置的提示词（第 17 节资产 `prompts/system.md`、`prompts/compact.md`、`prompts/tools/{read,write,edit,bash}.md`，编进程序）：名字 → 正文。
pub fn builtin() -> BTreeMap<String, String> {
    todo!()
}
```

`prompts::builtin()` 返回 6 项：`system` → `prompts/system.md` 的全文；`compact` → `prompts/compact.md`；`tools/read`、`tools/write`、`tools/edit`、`tools/bash` → `prompts/tools/<名字>.md`。用 `include_str!` 编进程序。

内置的系统提示词（真内容）：

<!-- include: crates/agent-std/prompts/system.md -->
```markdown
You are an agent working in a project directory on the user's machine. You act only through the tools you are given.

How to work:
- Read before you change. Look at the relevant files first; do not guess what a file contains.
- Make the smallest change that does the job, and keep the existing style of the code.
- After a change, check it: run the build or the tests with the shell tool when the project has them.
- Paths are relative to the project root unless they are absolute.
- Some tool calls need the user's approval. If a call is denied, do not repeat it unchanged; find another way or ask the user.
- If a tool result says the outcome is unknown, the call may or may not have taken effect. Check the current state before you retry.
- When you are done, say briefly what you changed and how you checked it. If you could not finish, say what is left and why.
```

内置的压缩提示词（真内容，用法见 `10-std-extensions.md#compact-summary`）：

<!-- include: crates/agent-std/prompts/compact.md -->
```markdown
You are summarizing the earlier part of a conversation between a user and an agent. The agent will continue the work with only your summary and the messages that come after it, so the summary must keep everything needed to continue.

Cover, in this order:
1. The user's goal, and every explicit instruction or constraint the user gave.
2. What has been done: files read, created or changed (with their paths), commands run and their important results.
3. Decisions that were made, and why.
4. Errors that came up, how they were handled, and anything still failing.
5. What remains to be done, in order.

Rules:
- Be specific: keep file paths, names, numbers and exact error messages.
- Do not add anything that is not in the conversation.
- Do not call tools. Reply with the summary only, in plain Markdown, in at most 1500 words.
```

4 个工具说明的全文在 `09-std-tools.md`（各工具一节）。

## 4 读配置的步骤（config::load） {#loader}

<!-- include: crates/agent-std/src/config/loader.rs -->
```rust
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
```

`load(layers, home)` 按这个顺序做；任何一步报错就整个返回那个错误：
1. 建内置层：
   1. `models`：`models::builtin()` 的每个条目，`overlay(name, entry, File{Builtin, "builtin:models.toml"})`。
   2. `prompts`：`prompts::builtin()` 的每项，来源 `File{Builtin, "builtin:prompts/<名字>.md"}`。
   3. `profiles`：`profiles::builtin()` 的每项，来源 `File{Builtin, "builtin:profiles/<名字>.toml"}`。
   4. `skills`、`mcp`：空表。
2. 按 `layers` 给的顺序处理每一层。`layer` 是 `Builtin` 的项跳过（内置层在第 1 步已经建好，它的 `dir` 不看）。可信性用 `LayerDir::trusted()`。
3. 可信层的 `config.toml`（`<dir>/config.toml`）：
   1. 不存在跳过。读不了 `Io`。
   2. `toml::from_str::<ConfigFile>` 严格检查；失败 `Parse{path, message}`。再查 MCP 服务名和 `[limits]` 的 0（{#config-toml}）。
   3. 同一段文字再解析成 `toml::Table`，按键合并进“合并表”：
      - `trust`：只取 `Global` 层的；别的层的 `trust` 不合并、不报错。
      - `mcp`、`ext`：按子表的名字整张替换（`[mcp.github]` 后来的整张替换前面的整张）。
      - 别的表（`roles`、`env`、`env.local`、`limits`）：逐键合并，后来的层写了哪个键就盖哪个键（`[env.local] shell` 也是这样：和 `model` 一样，后面的可信层写了就盖前面的）。
      - 顶层标量（`model`、`profile`、`compactor`）和数组：后来的层写了就整个替换。
   4. 对这一层的每个 `[mcp.<名字>]`：`overlay(名字, McpServer, File{layer, "<dir>/config.toml"})`。
4. 可信层的 `models.toml`：读、`models::parse`（`Parse.path` 填成文件路径），每个条目 `overlay`，来源 `File{layer, "<dir>/models.toml"}`。`models::parse` 里已经查过每个条目的 `compat.overflow_pattern` 能不能编译（{#models-toml}），编不过就是这一步的 `Parse`，整个 `load` 返回它。
5. 可信层的 `profiles/*.toml`：按文件名排序，每个文件查名字格式、读、`profiles::parse`，`overlay`。
6. 可信层的 `prompts/*.md`、`prompts/tools/*.md`：按名字排序，`overlay`。
7. 每一层（可信和不可信都做）的 skills：照 {#skill-md} 的“loader 怎么用它”。跳过的 skill 各记一条警告。
8. 不可信的项目层：第 3–6 步一概不做，不报错。层目录下的 `config.toml`、`models.toml`、`profiles`、`prompts`，按这个顺序，存在的（`symlink_metadata` 成功）各记一条警告 `<路径> ignored: the project is not trusted`，`<路径>` 是 `<dir>/<名字>` 经 `agent_runtime::os::display_path` 的文字。`layers` 里有 `Layer::Project{trusted: false}` 时，`program_dir` 是 `layers` 里 `Layer::Global` 那一项的 `dir`（`layers` 里没有 `Global` 层时它也是 `None`）；其余情况是 `None`。
9. 全局层的说明文件（G4）：`layers` 里 `layer` 是 `Global` 的那一项（`layers::standard` 只给一项），按 `AGENTS.override.md`、`AGENTS.md`、`CLAUDE.md` 的顺序试 `<dir>/<文件名>`，取第一个能用的：
   1. 不存在，或不是普通文件（跟着符号链接看）→ 试下一个名字。
   2. 存在而读不了 → `Io{path, message}`，`path` 是 `<dir>/<文件名>` 的原样文字。
   3. 不是合法 UTF-8，或去掉首尾空白后是空的 → 试下一个名字。
   4. 能用：原文（不去空白）就是 `instructions`，不再试后面的名字。
   - 三个都不能用、或 `layers` 里没有 `Global` 项 → `instructions = None`。项目里的说明文件 loader 不读（由 instructions 扩展装配时经 `Env` 读，`10-std-extensions.md#instructions`）。
10. 合并表反序列化成 `ConfigFile` 放进 `Config.file`（合并表是空的时候就是 `ConfigFile::default()`）。
11. 返回 `Config{file, models, prompts, profiles, mcp, program_dir, skills, instructions, warnings}`。

- 层内去重：一层只有一个 `config.toml`、一个 `models.toml`；`profiles/`、`prompts/` 里文件名就是名字，不会重；skills 见 {#skill-md} 第 6 步。
- `warnings` 的顺序：层按 `layers` 的顺序；同一层里先第 7 步的 skill 警告（按 {#skill-md} 的先后），再第 8 步的忽略警告。没有警告是空数组。

## 5 名字怎么解析 {#resolve}

会话里只写名字（`SessionStarted.names`）。名字 → 实现的对照：

| `Names` 的字段 | 查哪张表 | 由谁给 | 默认值 | 查不到时 |
|---|---|---|---|---|
| `model` | `models` | `--model` > 可信层 `config.toml` 的 `model` | 无 | 都没给：用法错 `no model selected: pass --model or set model in config.toml`（命令行，退出码 1）；给了查不到：`unknown model '<名字>' (see openagent list models)` |
| `profile` | `profiles` | `--profile` > `config.toml` 的 `profile` | `default` | `unknown permission profile '<名字>' (see openagent list profiles)` |
| `env` | `envs` | 命令行 | `local` | `RuntimeError::UnknownName{table: "envs", name}` |
| `compactor` | `compactors` | 可信层 `config.toml` 的 `compactor`（命令行照它写进 `SessionConfig`） | `summary` | `RuntimeError::UnknownName{table: "compactors", name}` |
| `tools` | `tools` | 命令行 | `["bash", "edit", "read", "write"]` | `RuntimeError::UnknownName{table: "tools", name}` |
| `extensions` | `extensions` | 命令行 | `["instructions", "skills", "permissions", "mcp"]`（这个顺序就是钩子的顺序） | `RuntimeError::UnknownName{table: "extensions", name}` |
| 模型条目的 `protocol` | `providers` | `models.toml` | 无 | `RuntimeError::UnknownName{table: "providers", name}` |
| 存储 | `stores` | 命令行 | `jsonl` | `RuntimeError::UnknownName{table: "stores", name}` |

规则：
1. 名字解析只查表，不猜：大小写敏感，不做前缀匹配。
2. 文件类的表里一个名字只有一条有效值：`Table::get(name)` 返回的就是叠完之后的那条（{#layers}）。`entry(name)` 另外给出来源、`shadowed`、`ignored`，`openagent list` 用。
3. 重新打开会话时按日志里记下的名字重新查；任何一个查不到，会话不开（`docs/02-architecture.md` 第 4 节 4.4）。中途只有模型能换。
4. 权限档写到的工具名（规矩 4）由 `config::profiles::check_tools(profile_name, profile, tools, mcp)` 查（代码见 {#profile-file}）：
   1. 规则按先后，每条的 `tools` 按先后逐项查；第一个不合的 → `ConfigError::UnknownTool{profile: profile_name, tool: <那一项原样>}`，后面的不再查。
   2. 以 `*` 结尾的项不查（含单独一个 `*`）。
   3. 含 `__` 的项：第一个 `__` 前面那段必须是 `mcp` 表里的服务名；后面的工具名要到装配时才知道，不查。
   4. 别的项必须在 `tools` 里（按整个名字比，大小写敏感）。
   5. `tools` 是调用方给的已知工具名：Phase 1 是 `tools` 表的全部名字；Phase 2 开了 agents 扩展时调用方把 `agent` 也放进去。
   6. 命令行在 `register()` 之后、开会话之前，只对会话要用的那一份权限档调一次。
5. 默认值那一列里，`env`、`tools`、`extensions`、`stores` 由命令行写进 `SessionConfig`，配置文件里没有改它们的键。`compactor` 也由命令行写进去：取合并后的 `config.toml` 的 `compactor`（只从可信层读），没有就是 `summary`；设成 `none` 就不压缩（R1-8）。

### 5.1 报错的打印格式 {#errors}

`ConfigError` 没有 `Display`；下表是一行报错的原文，命令行在前面加 `openagent: ` 打印一行到 stderr（`11-cli.md#errors-cli`），退出码 1：

| 变体 | 打印 |
|---|---|
| `Io{path, message}` | `config error: cannot read <path>: <message>` |
| `Parse{path, message}` | `config error: <path>: <message>` |
| `UnknownTool{profile, tool}` | `config error: permission profile '<profile>' names unknown tool '<tool>'` |

`Parse` 的 `message` 有两种来源：toml 库错误的原文；模型条目的正则编不过时的 `models.<名字>.compat.overflow_pattern is not a valid pattern: <regex 的错误>`（{#models-toml}）。例：`config error: /home/u/.open-agent/models.toml: models.my-model.compat.overflow_pattern is not a valid pattern: <regex 的错误>`。

## 6 register()：把默认实现装进名字表 {#register}

<!-- include: crates/agent-std/src/lib.rs -->
```rust
//! agent-std：6 个接口的默认实现和文件格式（第 6 节）。没有任何 runtime 不给第三方的能力（第 2 节）。
//!
//! 模块按第 17 节：`config/`（7 张文件类的表里 Phase 1 的 5 张，5.1）、`provider/`（STD1）、`env/local`（STD2）、
//! `store/jsonl`（STD3）、`tools/`（STD4）、`ext/`（STD5）、`compact/`（STD6）、`testkit/`（STD7、D9）。
//! `tools/`、`ext/` 里不许直接用 `std::fs`、`tokio::fs`、`std::process`，都走 `Env`（D10，CI 的 grep 脚本查）。

use std::path::Path;
use std::time::Duration;

use agent_runtime::{Registry, RegistryError};

pub mod config;
pub mod provider;
mod registration;

/// 执行环境（STD2）。
pub mod env {
    pub mod local;
    mod local_exec;
    mod local_files;
    pub mod os_spawn;
}

/// 存储（STD3）。
pub mod store {
    pub mod jsonl;
    mod jsonl_blobs;
    pub mod jsonl_line;
    mod jsonl_lock;
    mod jsonl_log;
}

/// 工具（STD4）：Phase 1 只有 4 个（5.2）。
pub mod tools {
    pub mod bash;
    pub mod edit;
    pub mod read;
    pub mod write;
}

/// 扩展（STD5）。
pub mod ext {
    pub mod instructions;
    pub mod mcp;
    pub mod permissions;
    pub mod skills;
}

/// 压缩器（STD6）。
pub mod compact {
    pub mod none;
    pub mod summary;
}

#[cfg(feature = "testkit")]
pub mod testkit;

/// 默认实现里要在进程退出前收尾的东西。`register` 返回它，会话都丢掉以后调 `wait`。
#[derive(Clone, Debug)]
pub struct Shutdown {
    mcp: ext::mcp::handshake::LiveServers,
}

impl Shutdown {
    /// 等收尾做完，最多等 `limit`。没有要收的立刻返回。
    pub async fn wait(&self, limit: Duration) {
        self.mcp.wait_empty(limit).await;
    }
}

/// 把 agent-std 的默认实现登记进 6 张代码类的表（5.3 规矩 2、5.2 的 Phase 1 一列）：
/// 模型协议 `openai_compat`、`anthropic`；工具 `read`、`write`、`edit`、`bash`；
/// 扩展 `instructions`、`skills`、`permissions`、`mcp`；执行环境 `local`；存储 `jsonl`（会话目录 `session_dir`）；压缩器 `summary`、`none`。
pub fn register(
    reg: &mut Registry,
    cfg: &config::Config,
    session_dir: &Path,
) -> Result<Shutdown, RegistryError> {
    registration::register(reg, cfg, session_dir)
}
```

<!-- include: crates/agent-std/src/registration.rs -->
```rust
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
```

`register(reg, cfg, session_dir)` 按这个顺序登记，每一个都用 `Table::add(name, value, Source::Code{package: "agent-std"})`；第一个 `Err` 原样返回，后面的不再登记；成功返回 `Shutdown{mcp}`：

| 顺序 | 表 | 名字 | 值 |
|---|---|---|---|
| 1 | `providers` | `openai_compat` | `Arc::new(OpenAiCompat::new())` |
| 2 | `providers` | `anthropic` | `Arc::new(Anthropic::new())` |
| 3 | `tools` | `read` | `Arc::new(ReadTool::new(<prompts 的 tools/read>, cfg.file.limits.read_max_bytes))` |
| 4 | `tools` | `write` | `Arc::new(WriteTool::new(<prompts 的 tools/write>))` |
| 5 | `tools` | `edit` | `Arc::new(EditTool::new(<prompts 的 tools/edit>, cfg.file.limits.read_max_bytes))` |
| 6 | `tools` | `bash` | `Arc::new(BashTool::new(<prompts 的 tools/bash>))` |
| 7 | `extensions` | `instructions` | `Arc::new(Instructions::new(cfg.instructions.clone()))`（全局那一份说明文件，{#loader} 第 9 步） |
| 8 | `extensions` | `skills` | `Arc::new(Skills::new(<cfg.skills 的副本>))` |
| 9 | `extensions` | `permissions` | `Arc::new(Permissions::new(<cfg.profiles 的副本>))` |
| 10 | `extensions` | `mcp` | `Arc::new(Mcp::new(<cfg.mcp 的副本>))`；`Mcp` 里存一份 `LiveServers`，`register` 返回的 `Shutdown` 拿着它的克隆 |
| 11 | `envs` | `local` | 一个 `EnvFactory`：`move \|root, ro_roots\| LocalEnv::new(root.to_path_buf(), ro_roots.to_vec(), pass_env.clone(), shell.clone(), head, tail).with_program_dir(program_dir.clone())`，成功时包成 `Arc<dyn Env>`；`pass_env` = `cfg.file.env.local.pass_env`，`shell` = `cfg.file.env.local.shell`，`head`、`tail` = `cfg.file.limits.capture_head_bytes`、`capture_tail_bytes`，`program_dir` = `cfg.program_dir` |
| 12 | `stores` | `jsonl` | `Arc::new(JsonlStore::new(session_dir.to_path_buf(), cfg.file.limits.blob_max_bytes, cfg.file.limits.blob_session_max_bytes))` |
| 13 | `compactors` | `summary` | `Arc::new(SummaryCompactor::new(<prompts 的 compact>, cfg.file.roles.small.clone()))` |
| 14 | `compactors` | `none` | `Arc::new(NoneCompactor)` |

- “提示词表里的 X”：`cfg.prompts.get("X")` 的克隆；查不到用空串（内置层总有这 6 项，正常不会查不到）。
- “表的副本”：`Table` 不能克隆。新建一张空表，按 `names()` 的顺序，对每个名字取 `entry(name)`，调 `add(name, entry.value.clone(), entry.source.clone())`。副本里没有 `shadowed`、`ignored`（扩展用不到）。
- `Shutdown{mcp: LiveServers}`（`10-std-extensions.md#mcp-lifecycle`）：`Mcp` 装配时用同一个 `LiveServers` 记还没收完的服务进程数；命令行等会话都丢掉以后调 `Shutdown::wait`。以后 agent-std 里再有要收尾的进程，加进 `Shutdown` 就行，命令行不用再改。
- `EnvFactory` 只登记，不调用：`register()` 不碰会话根目录。
- 同一个 `Registry` 上调两次 `register()`：第二次第一步就报 `Duplicate{name: "openai_compat"}`。
- 测试只查“每张表里登记了哪些名字”（`names()`）和重名报错，不调用被登记东西的方法。
