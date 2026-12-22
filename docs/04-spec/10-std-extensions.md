# 10 默认扩展和压缩器 {#std-extensions}

> 范围：`agent-std` 的 4 个扩展（`instructions`、`skills`、`permissions`、`mcp`）、遮盖的约定、两个压缩器（`summary`、`none`）。
> 架构依据：`docs/02-architecture.md` 第 4 节（R5–R7、R11、R16、R17、R21）、第 5.6 节、第 6 节 STD5–STD6、第 8 节、第 9 节。
> 接口原文（`Extension`、`Tool`、`Compactor`、各上下文类型）在 `04-runtime-contracts.md#extension`、`#tool`、`#compactor`、`#ctx`。配置文件的写法在 `06-registry-config.md`。
> 扩展和工具里不许直接用 `std::fs`、`tokio::fs`、`std::process`：碰文件、起进程一律经 `ctx.env`（D10，CI 的 grep 查 `ext/` 目录）。
> 给模型看的固定句子一律英文，测试逐字比。

## 0 四个扩展一览 {#ext-overview}

| 扩展名（`name()` 的返回值） | 实现的方法 | 配置键（`[ext.<名字>]`） | 交出什么 | `redacts` |
|---|---|---|---|---|
| `instructions` | `name`、`assemble` | 无 | 系统提示词的一段 | `false` |
| `skills` | `name`、`assemble` | 无 | 系统提示词的一段 | `false` |
| `permissions` | `name`、`before_tool` | 无 | 钩子 2 的结论 | `false`（不实现 `assemble`，用默认的空 `Assembly`） |
| `mcp` | `name`、`assemble` | `call_timeout_ms` | 工具（`McpTool`） | `false` |

- 没列的方法用 `Extension` 的默认实现（R5）。
- 四个扩展都不看 `AssembleCtx.own_events`（它们不落 `Custom`，没有要恢复的状态）。
- 四个扩展都不看 `AssembleCtx.ro_roots`（它们不开子会话；`skills` 用的是构造时给的 skills 表）。
- `[ext.<名字>] timeout_ms` 是钩子超时（R7，默认 30000），由运行时读；扩展自己不读，也不因为它报错。
- 除 `mcp` 的 `call_timeout_ms` 之外，`AssembleCtx.config` 里的东西四个扩展都不看。

## 1 权限（permissions） {#permissions}

### 1.1 做什么 {#permissions-what}
按会话的权限档当闸门：每次调用在钩子 2 里答 `Allow`、`Ask` 或 `Deny`。只防模型犯错和被网页内容带偏，不防恶意代码（{#permissions-limits}）。

### 1.2 代码 {#permissions-code}

<!-- include: crates/agent-std/src/ext/permissions.rs -->
```rust
//! permissions 扩展（STD5、5.6、G6、G7、W）：按权限档当闸门。路径通配用 globset，NFC 归一用 unicode-normalization。

use async_trait::async_trait;

use agent_runtime::{CallView, ExtError, Extension, HookCtx, Table, Verdict};

use crate::config::profiles::Profile;

/// permissions 扩展（STD5）：按会话的 `names.profile` 取权限档；`before_tool` 能被重复调用、不带副作用（W）。它不知道调用是否已批准（R11）。
pub struct Permissions {}

impl Permissions {
    /// 新建；`profiles` 是只从可信层读的权限档表（5.3 规矩 6）。
    pub fn new(profiles: Table<Profile>) -> Permissions {
        let _ = profiles;
        todo!()
    }
}

#[async_trait]
impl Extension for Permissions {
    /// 扩展名 `permissions`（5.2）。
    fn name(&self) -> &str {
        todo!()
    }

    /// 钩子 2：取会话的权限档，按 `evaluate` 答（G7、W）；规则答 `ask` 就照常答 `Ask`，批准过的怎么算、`ask = "deny"` 怎么算由闸门执行器管（R11）。
    async fn before_tool(&self, ctx: &HookCtx, call: &CallView) -> Result<Verdict, ExtError> {
        let _ = (ctx, call);
        todo!()
    }
}

/// 纯函数（G7）：把所有匹配到的规则都找出来取最严，一条都没匹配到用 `default`；每个路径单独匹配再取最严；没有路径的调用（bash）只匹配不带 `paths` 的规则。
/// 不分大小写：规则里的写法和路径两边都先 NFC 归一、再用标准库的 `to_lowercase` 转小写，然后才做 globset 匹配。
pub fn evaluate(profile: &Profile, call: &CallView) -> Verdict {
    let _ = (profile, call);
    todo!()
}
```

权限档的类型（`Profile`、`Rule`、`RuleVerdict`、`RuleAccess`）：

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

### 1.3 写法 {#permissions-format}
权限档文件的字段表在 `06-registry-config.md#profile-file`。一份例子，下面的例子表都用它（记作 P）：

```toml
default = "ask"
ask = "suspend"

[[rule]]            # 规则 1
tools = ["read"]
verdict = "allow"

[[rule]]            # 规则 2
tools = ["write", "edit"]
paths = ["src/**"]
access = ["write"]
verdict = "allow"

[[rule]]            # 规则 3
tools = ["*"]
paths = ["**/.env"]
verdict = "deny"

[[rule]]            # 规则 4
tools = ["bash"]
verdict = "ask"

[[rule]]            # 规则 5
tools = ["github__*"]
verdict = "deny"

[[rule]]            # 规则 6
tools = ["write"]
effect = ["LocalWrite"]
paths = ["docs/*.md"]
verdict = "allow"

[[rule]]            # 规则 7
tools = ["edit", "write"]
paths = ["Secret/**", "notes/café.md"]
verdict = "deny"
```

### 1.4 匹配：`evaluate(profile, call)` {#permissions-evaluate}
纯函数，不碰文件。规则按文件里的先后从 1 数起。
1. 规范路径：对 `call.info.paths` 的每一项，按 `/` 切段（`\` 不当分隔符），丢掉空段和 `.` 段；遇到 `..` 而前面有普通段，就弹掉前面那段，否则留下 `..`；再用 `/` 连起来。原来以 `/` 开头的，在连好的结果前面加一个 `/`：段都丢光了结果就是 `/`（例如 `/`、`/.`、`//` 都规范成 `/`，不是 `/.`）。原来不以 `/` 开头的，连好是空串就写成 `.`。下面说的“路径”都是规范后的。经钩子 2 进来的路径已经过 `agent_runtime::os::display_path`（{#permissions-hook} 第 2 步），Windows 上的 `\` 那时已经换成 `/`。
2. 比较键：`key(s)` = 先 NFC 归一（`unicode-normalization` 的 `nfc()`）、再 `str::to_lowercase()`。规则的 `paths` 和调用的路径两边都用 `key`。工具名不做 `key`，大小写敏感。
3. 一条规则“对这个调用”成立，要同时满足：
   1. `tools` 里有一项匹配 `call.name`：以 `*` 结尾的项，`call.name` 以 `*` 前面那段开头就算匹配（单独一个 `*` 匹配一切）；别的项要整串相等。
   2. `effect` 没写，或 `call.info.effect` 在里面。
4. 一条规则“对一个路径 p”成立：第 3 条成立，并且
   1. `paths` 没写，或其中一项用 `globset::GlobBuilder::new(key(那一项)).literal_separator(true)` 编出来的 glob 匹配 `key(p.path)`；
   2. `access` 没写，或 `p.access` 在里面（`Read` 对 `read`，`Write` 对 `write`）。
5. 调用没有路径（例如 bash、MCP 工具）：候选 = 第 3 条成立、并且 `paths` 和 `access` 都没写的规则。
6. 调用有路径：对每个路径 p 单独算候选 = 对 p 成立的规则。
7. 从一组候选里取结论：取最严的（`deny` > `ask` > `allow`）；同样严的取编号最小的那条。候选是空的就用 `default`。
8. 调用有几个路径就有几个结论，取最严的；同样严的取路径在 `paths` 里靠前的那个。
9. 结论变成 `Verdict`，`reason` 的原文：

| 结论来自 | `allow` | `ask` | `deny` |
|---|---|---|---|
| 第 n 条规则 | `Allow{reason: "profile rule <n> allows this call"}` | `Ask{reason: "profile rule <n> requires approval"}` | `Deny{reason: "profile rule <n> denies this call"}` |
| `default` | `Allow{reason: "profile default allows this call"}` | `Ask{reason: "profile default requires approval"}` | `Deny{reason: "profile default denies this call"}` |

   调用有路径时，在后面加 ` (path <p>)`，`<p>` 是决定结论的那个路径（第 1 步规范后的写法，大小写和归一都保持原样）。
10. 规则里的 glob 编不过（`profiles::parse` 已经挡过，正常不会出现）：`evaluate` 直接返回 `Deny{reason: "invalid path pattern in permission profile: <原样的那一项>"}`。

### 1.5 钩子 2：`before_tool(ctx, call)` {#permissions-hook}
1. 权限档名 = `ctx.state.names.profile`。在构造时拿到的权限档表里查；查不到 → `Deny{reason: "permission profile '<名字>' not found"}`。
2. 路径换成相对根目录：闸门交来的是系统原生写法的规范路径（Windows 上分隔符是 `\`）。对 `call.info.paths` 的每一项：
   1. 按路径段去掉根目录：`Path::new(&p.path).strip_prefix(ctx.env.root())`。成功 → 剩下的部分；剩下的是空的（就是根目录本身）→ `.`。不在根目录下 → 原样。
   2. 写成文字：上一步的结果一律过 `agent_runtime::os::display_path`（Windows 上 `\` 换成 `/`；Unix 上原样）。不在根目录下的路径也过。
   3. 换出一份新的 `CallView`（只改 `info.paths` 里的 `path`），交给 `evaluate`。理由里的 `<p>` 就从这个写法来（再经 {#permissions-evaluate} 第 1 步规范）。
   - 规则的 glob 一律按 `/` 写；这样 `src/**` 在 Linux、macOS、Windows 上都匹配根目录下 `src` 里的文件。
3. 返回 `evaluate(权限档, 新的 CallView)`。
- 不碰文件、不落事件、没有内存里的状态：同一个调用调多少次结果都一样（钩子 2 每一波开始前都会再调）。
- 它不知道调用是否已批准。规则答 `ask` 就照常答 `Ask`；批准过的调用答 `Ask` 时按放行算、`reason` 填这一次的 `Ask` 理由串，由闸门执行器做（`05-runtime-driver.md#gate` 第 3 步）。
- `ask = "deny"`：权限扩展不看这个键。命令行把权限档的 `ask` 原样放进 `SessionConfig.ask`（重新打开时放进 `Overrides.ask`）；闸门执行器第 4 步把汇总的 `Ask` 变成 `Deny{reason: "approval is not available in this session"}`。

### 1.6 例子表（P，会话根目录 `/work`） {#permissions-examples}

“调用”一列写 `工具名 [效果] 路径(读写)`；JSON 里的 `́` 是组合用的重音符（NFD 写法）。

| # | 调用 | 结论 |
|---|---|---|
| 1 | `read` [ReadOnly] `src/main.rs`(Read) | `Allow{"profile rule 1 allows this call (path src/main.rs)"}` |
| 2 | `read` [ReadOnly] `.env`(Read) | `Deny{"profile rule 3 denies this call (path .env)"}` |
| 3 | `write` [LocalWrite] `src/lib.rs`(Write) | `Allow{"profile rule 2 allows this call (path src/lib.rs)"}` |
| 4 | `write` [LocalWrite] `README.md`(Write) | `Ask{"profile default requires approval (path README.md)"}` |
| 5 | `edit` [LocalWrite] `src/a.rs`(Write)、`config/.env`(Write) | `Deny{"profile rule 3 denies this call (path config/.env)"}` |
| 6 | `bash` [Exec] 无路径 | `Ask{"profile rule 4 requires approval"}` |
| 7 | `github__create_issue` [External] 无路径 | `Deny{"profile rule 5 denies this call"}` |
| 8 | `write` [LocalWrite] `docs/guide.md`(Write) | `Allow{"profile rule 6 allows this call (path docs/guide.md)"}` |
| 9 | `write` [LocalWrite] `docs/sub/x.md`(Write)（`*` 不跨目录） | `Ask{"profile default requires approval (path docs/sub/x.md)"}` |
| 10 | `edit` [LocalWrite] `SECRET/key.txt`(Write)（不分大小写） | `Deny{"profile rule 7 denies this call (path SECRET/key.txt)"}` |
| 11 | `write` [LocalWrite] `"notes/Café.md"`(Write)（先 NFC 再小写） | `Deny{"profile rule 7 denies this call (path notes/Café.md)"}` |
| 12 | `write` [LocalWrite] `src/a.rs`(Read)（`access` 对不上） | `Ask{"profile default requires approval (path src/a.rs)"}` |
| 13 | `write` [Exec] `docs/a.md`(Write)（`effect` 对不上） | `Ask{"profile default requires approval (path docs/a.md)"}` |
| 14 | `read` [ReadOnly] `./src/../.env`(Read)（先规范路径） | `Deny{"profile rule 3 denies this call (path .env)"}` |
| 15 | `gitlab__search` [External] 无路径（`github__*` 不匹配） | `Ask{"profile default requires approval"}` |
| 16 | 经 `before_tool`：`write` [LocalWrite] `/work/src/lib.rs`(Write) | `Allow{"profile rule 2 allows this call (path src/lib.rs)"}` |
| 17 | 经 `before_tool`：会话的 `names.profile = "nope"`，表里没有 | `Deny{"permission profile 'nope' not found"}` |

内置的两份权限档对 Phase 1 工具的结论：

| 调用 | `default` | `readonly` |
|---|---|---|
| `read` 任何路径 | `Allow{"profile rule 1 allows this call (path <p>)"}` | `Allow{"profile rule 1 allows this call (path <p>)"}` |
| `write`、`edit` | `Ask{"profile default requires approval (path <p>)"}` | `Deny{"profile default denies this call (path <p>)"}` |
| `bash` | `Ask{"profile default requires approval"}` | `Deny{"profile default denies this call"}` |
| 任何 MCP 工具 | `Ask{"profile default requires approval"}` | `Deny{"profile default denies this call"}` |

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

### 1.7 上限和不做什么 {#permissions-limits}
- 没有数量上限：规则条数、路径个数都不限。
- 不解析 bash 的命令内容：bash 只能整体放行、要问或拒绝。“能跑命令但不能推送”靠不给凭据做到。
- 老实说法（G10）：放开 bash 之后，权限档和批准只防模型犯错和被网页内容带偏，不防恶意仓库里的代码——它能改 `~/.open-agent`、能往会话日志里写、能留后台进程。要防恶意代码靠隔离（一个工人一个容器或系统账户、令牌权限收窄、不共用会话目录）。可信的配置目录（落在会话根目录里的全局目录，可信项目的 `.open-agent`、`.agents`）在只读根里，写文件的工具写不了，bash 能写（`11-cli.md#open` 第 10 步）。
- 不做 Windows 专有的路径归一（8.3 短名、结尾的点、ADS）：闸门交来的已经是规范路径，这里只把分隔符换成 `/`（{#permissions-hook} 第 2 步）。
- 不检查路径在不在根目录里：那是 `Env::resolve` 的事（R14）。规范后以 `..` 开头或在根目录外的绝对路径照样拿去匹配（`**` 能匹配它们）。
- 不改参数（R6），不落事件，不记“已经问过”。

## 2 说明文件（instructions） {#instructions}

### 2.1 做什么 {#instructions-what}
找 `AGENTS.md` 一类的说明文件，拼成系统提示词的一段，装配时交出（`docs/02-architecture.md` 第 4 节 4.5 第 1 步）。只读两处：全局目录的一份（`config::load` 读好，经 `Instructions::new` 交进来）和会话根目录的一份；每处按 `AGENTS.override.md`、`AGENTS.md`、`CLAUDE.md` 的顺序取第一个能用的（G4）。不沿目录往上找。

### 2.2 代码 {#instructions-code}

<!-- include: crates/agent-std/src/ext/instructions.rs -->
```rust
//! instructions 扩展（STD5、G4）：说明文件只读两处（全局目录、会话根目录），交进系统提示词。

use async_trait::async_trait;

use agent_runtime::{AssembleCtx, Assembly, ExtError, Extension};

/// instructions 扩展（G4）：全局一份（`Config.instructions`，由 `config::load` 读好），会话根目录一份，全局在前；
/// 每处按 `AGENTS.override.md`、`AGENTS.md`、`CLAUDE.md` 取第一个能用的；不沿目录往上找；总量上限 32 KiB；
/// 不跟符号链接出项目根；不支持 `@import`。
pub struct Instructions {}

impl Instructions {
    /// 新建；`global` 是全局那一份说明文件的原文，即 `Config.instructions`（`register()` 传进来），没有就是 `None`。
    pub fn new(global: Option<String>) -> Instructions {
        let _ = global;
        todo!()
    }
}

#[async_trait]
impl Extension for Instructions {
    /// 扩展名 `instructions`（5.2）。
    fn name(&self) -> &str {
        todo!()
    }

    /// 经 `ctx.env` 读会话根目录的说明文件，和全局那一份拼成系统提示词的一段（G4、4.5 第 1 步）。
    async fn assemble(&self, ctx: &AssembleCtx) -> Result<Assembly, ExtError> {
        let _ = ctx;
        todo!()
    }
}
```

### 2.3 方法和配置 {#instructions-config}
- `name()` 返回 `instructions`。`assemble()` 交 `Assembly{tools: [], prompt, redacts: false}`。别的方法用默认实现。
- `Instructions::new(global)`：`global` 是全局那一份说明文件的原文，即 `Config.instructions`（`config::load` 按 `06-registry-config.md#loader` 第 9 步读好），没有就是 `None`。`register()` 给 `cfg.instructions.clone()`（`06-registry-config.md#register` 第 7 行）。
- 没有配置键。

### 2.4 步骤（`assemble`） {#instructions-steps}
1. 部分清单从空开始。
2. 全局：`global` 是 `Some(t)` 且 `t` 去掉首尾空白后不为空 → `t` 去掉末尾空白后加进清单。
3. 项目：要走的目录清单只有一项，就是会话根目录（相对路径 `.`）。只读这一处，不沿目录往上找（G4）。
4. 对清单里的每个目录，按 `AGENTS.override.md`、`AGENTS.md`、`CLAUDE.md` 的顺序试每个文件名，取第一个“能用”的：
   1. `ctx.env.resolve("<文件名>", Access::Read)`。`NotFound` → 试下一个名字。`OutsideRoot`、`ReadOnly`（例如符号链接指到项目根外面）→ 试下一个名字。别的错误 → 返回 `ExtError{message: "instructions: cannot read <文件名>: <EnvError 的 Debug 写法>"}`。
   2. `ctx.env.metadata(<解析后的路径>)`：不是 `FileKind::File` → 试下一个名字；`NotFound` → 试下一个名字；别的错误 → 返回 `ExtError{message: "instructions: cannot read <文件名>: <EnvError 的 Debug 写法>"}`。
   3. `ctx.env.read(<路径>, Some(0..32769))`：只读上限（第 7 步的 32768 字节）加 1 个字节，不先整份读进来再截（文件比这短就读到的是整份）。`NotFound` → 试下一个名字；别的错误 → 返回 `ExtError{message: "instructions: cannot read <文件名>: <EnvError 的 Debug 写法>"}`。读到的正好是 32769 字节，就记下“读满了”。
   4. 按 UTF-8 解。读满了的，末尾被截断的那一个字符不算错：`std::str::from_utf8` 出错而 `error_len()` 是 `None`（只是结尾不完整）时，取前 `valid_up_to()` 个字节。别的不是合法 UTF-8 → 试下一个名字。去掉首尾空白后是空的 → 试下一个名字。
   5. 能用：去掉末尾空白后加进清单，这个目录就算找到了，不再试后面的名字。
5. 清单是空的 → `prompt = None`。
6. 正文 = 清单各项按顺序用 `\n\n` 连起来（全局在前，近的在后）。
7. 上限 32768 字节（32 KiB，按 UTF-8 字节数）：正文超过 32768 字节，或者第 4.3 步有文件读满了，就在不超过 32768 字节的最后一个字符边界处截断（没超过就不截），再接 `\n\n[instructions truncated at 32768 bytes]`。
8. `prompt = Some("# Instructions from AGENTS.md\n\n" + 正文)`。

例子（MemEnv，根目录 `/work`，`global = Some("Be brief.\n")`）：

| 根目录里的文件 | `prompt` |
|---|---|
| 没有说明文件 | `Some("# Instructions from AGENTS.md\n\nBe brief.")` |
| `AGENTS.md` = `"Use tabs.\n"` | `Some("# Instructions from AGENTS.md\n\nBe brief.\n\nUse tabs.")` |
| `AGENTS.override.md` = `"Override.\n"`、`AGENTS.md` = `"Use tabs.\n"` | `Some("# Instructions from AGENTS.md\n\nBe brief.\n\nOverride.")` |
| `AGENTS.override.md` = `"  \n"`、`CLAUDE.md` = `"Claude rules"` | `Some("# Instructions from AGENTS.md\n\nBe brief.\n\nClaude rules")` |
| `AGENTS.md` = `"See @docs/rules.md"` | 原样：`Some("# Instructions from AGENTS.md\n\nBe brief.\n\nSee @docs/rules.md")` |
| `global = None`，没有说明文件 | `None` |
| `global = None`，`AGENTS.md` 是 40000 个 `a` | 前 32768 个 `a` 后接 `\n\n[instructions truncated at 32768 bytes]`，前面加标题 |

### 2.5 不做什么 {#instructions-limits}
- 不支持 `@import`：`@路径` 原样留在正文里，不展开。
- 不跟符号链接出项目根：路径检查对解析后的真实路径做，由 `Env::resolve` 拒绝（R14），这里只是跳过。
- 项目是否可信不影响读说明文件（G3 的例外：说明文件本来就是项目给的）。
- 不往上找仓库根：会话根目录之外的文件经 `Env` 读不到。
- 不交工具，不实现钩子，一次装配内正文固定。

## 3 skills {#skills}

### 3.1 做什么 {#skills-what}
把可用的 skill 列进系统提示词：每个只列“名字 + 一句话 + 路径”。模型要用时自己用 read 工具读 `SKILL.md` 和附带文件。

### 3.2 代码 {#skills-code}

<!-- include: crates/agent-std/src/ext/skills.rs -->
```rust
//! skills 扩展（STD5、G5）：系统提示词里只列“名字 + 一句话 + 路径”。

use async_trait::async_trait;

use agent_runtime::{AssembleCtx, Assembly, ExtError, Extension, Table};

use crate::config::skills::Skill;

/// skills 扩展（G5）：可信层的 skill 目录作为只读根交给 Env，模型用 read 读 `SKILL.md` 和附带文件；项目里和可信层重名的被忽略（G1）。
pub struct Skills {}

impl Skills {
    /// 新建；`skills` 是按层读好的 skills 表（G1、G5）。
    pub fn new(skills: Table<Skill>) -> Skills {
        let _ = skills;
        todo!()
    }
}

#[async_trait]
impl Extension for Skills {
    /// 扩展名 `skills`（5.2）。
    fn name(&self) -> &str {
        todo!()
    }

    /// 交出系统提示词的一段：每个 skill 一行“名字 + 一句话 + 路径”（G5、4.5 第 1 步）。
    async fn assemble(&self, ctx: &AssembleCtx) -> Result<Assembly, ExtError> {
        let _ = ctx;
        todo!()
    }
}
```

### 3.3 目录、头部、信任 {#skills-trust}
- 目录结构、扫哪些目录、`SKILL.md` 头部的解析子集和反例、loader 怎么叠层：`06-registry-config.md#skill-md`。
- 项目里（`<项目>/.open-agent/skills`、`<项目>/.agents/skills`）的 skill 不可信，只能加新名字；和可信层重名的被忽略（G1）。这是和 agentskills.io 客户端指南（项目级盖用户级）不同的一点。
- 可信层的 skill 目录作为只读根交给 Env（`SessionConfig.ro_roots`，命令行算，不记在日志里；清单见 `06-registry-config.md#skill-md` 末尾）。模型用 read 读它们；写会被 `Env::resolve` 以 `ReadOnly` 拒绝。skill 目录里的符号链接指到允许的根之外就拒绝，可信层的也一样（R14）。

### 3.4 方法和步骤（`assemble`） {#skills-steps}
- `name()` 返回 `skills`。`Skills::new(skills)` 存下表。没有配置键。
1. 表是空的 → `Assembly{tools: [], prompt: None, redacts: false}`。
2. 否则按表的顺序（名字排序），每个 skill 一行：`- <name>: <description> (<path>)`。`description` 里的换行和连续空白先换成一个空格。
3. `prompt = Some(<下面的开头> + 各行用 "\n" 连起来)`，开头逐字是：

```text
# Skills

A skill is a folder of instructions for one kind of task. When a task matches a skill's description, read its SKILL.md with the read tool before you start, and follow it. Paths inside a skill are relative to its folder.

```

例子：表里有 `pdf-tools`（`description = "Extract text from PDFs."`，`path = "/home/me/.agents/skills/pdf-tools/SKILL.md"`）和 `deploy`（`description = "Deploy the app.\nUse with care."`，`path = "/work/.open-agent/skills/deploy/SKILL.md"`）→ `prompt` 的最后两行是：

```text
- deploy: Deploy the app. Use with care. (/work/.open-agent/skills/deploy/SKILL.md)
- pdf-tools: Extract text from PDFs. (/home/me/.agents/skills/pdf-tools/SKILL.md)
```

### 3.5 不做什么 {#skills-limits}
- 不把 `SKILL.md` 正文放进提示词，不做激活工具，不执行 skill 里的脚本（模型要跑就用 bash，照样过闸门）。
- 不读 `allowed-tools` 等别的头部字段，不按它放宽权限。
- 不在装配时扫目录：表在 `config::load` 时就读好了。

## 4 遮盖 {#redact}

### 4.1 做什么 {#redact-what}
遮盖指扩展在钩子 3（`before_persist`）里删掉或遮掉要落盘的内容。Phase 1 的 `agent-std` 没有做遮盖的扩展（`redact` 扩展在 Phase 3 的 `agent-personal` 里）；这一节写所有扩展都要守的约定，Phase 1 的四个扩展都不实现 `before_persist`，`redacts` 都是 `false`。

### 4.2 约定 {#redact-rules}
1. 钩子 3 管所有从外面进来的内容：`Inbound`（`ContentSource::Inbound{origin}`）和工具结果（`ContentSource::ToolResult{call, name}`）。顺序：钩子 3 → 截断 → 大内容存成内容块 → 落事件（R8）。
2. 钩子 3 只能删或遮：返回的块要么是原来的块（原样或删掉一部分文字），要么换成 `Block::Gone{reason: GoneReason::Redacted}`。不许加新内容、不许改别的块种类。
3. 发给模型前，运行时把 `Gone{Redacted}` 换成固定的一句：`[content removed by a filter]`（VW6）。
4. 钩子 3 出错或超时：在工具输出上，这次调用记 `ToolResult{Error, "output withheld"}`，这一轮不停；在 `send` 上，这次 `send` 失败，什么都不落（R7）。
5. `redacts = true` 的影响（R16）：装配结果里任何一个扩展的 `Assembly.redacts` 为真，运行时就不发工具输出的 `Progress`（`ToolCtx.progress` 交来的片段丢掉，不给订阅方）；模型文字的增量照发。理由：`Progress` 不过钩子 3，会漏出还没遮的内容。
6. `Progress` 本身不落盘、不过钩子 3。

### 4.3 不做什么 {#redact-limits}
- Phase 1 不遮任何东西；不按标签遮（标签的处理在 Phase 3）。
- 遮盖不改结构：事件条数、种类、调用编号都不变。

## 5 MCP 客户端（mcp） {#mcp}

### 5.1 做什么 {#mcp-what}
起配置里列的本地 MCP 服务（stdio），握手、列工具，把每个工具交成一个 `McpTool`；模型调用时代调 `tools/call`，把结果转成 `ToolOutcome`。只接标准工具：不做 resources、prompts、sampling、roots、elicitation、订阅；不用官方 Rust SDK（D4）。Linux、macOS、Windows 行为一样；起进程、找程序、杀进程这些和系统有关的事都在 `Env` 和 `agent_runtime::os` 里，本扩展不分系统。

### 5.2 代码：四个文件 {#mcp-code}

| 文件 | 管什么 | 谁写 | 依赖 |
|---|---|---|---|
| `ext/mcp/mod.rs` | 模块声明、`Mcp`、`impl Extension for Mcp`；`assemble` 只转调另外三个文件 | 骨架写完，冻结（X2） | 另外三个文件的签名 |
| `ext/mcp/frame.rs` | stdio 帧、`Connection`（发请求和通知、等回答、分派服务发来的消息）、`_meta`（{#mcp-frame}） | 一张卡，最先做 | 无 |
| `ext/mcp/handshake.rs` | 读 `call_timeout_ms`、起服务、两代握手、列工具、`Process` 的关服务（{#mcp-handshake}、{#mcp-lifecycle}） | 一张卡，在 `frame.rs` 之后 | `frame.rs` |
| `ext/mcp/tool.rs` | `McpTool`、`assembly`、调用、结果换算、取消和超时（{#mcp-tools}、{#mcp-call}） | 一张卡，在 `frame.rs` 之后，和 `handshake.rs` 那张并行 | `frame.rs`；`handshake.rs` 只用 `Server`、`ToolDef` 两个类型（骨架里已经定好） |

- 各卡只改自己的文件，谁也不改 `mod.rs`。`tool.rs` 的测试不经 `start`：直接用 `Connection::new` 接内存通道，造 `Server{process: None, ..}`，所以不等 `handshake.rs` 的卡。
- `Mcp` 登记在名字表里，所有会话共用一个，自己不拿任何服务的连接；连接只由这次装配交出的 `McpTool` 拿着（{#mcp-lifecycle}）。`Mcp` 另存一份 `LiveServers`，`register()` 返回的 `Shutdown` 拿着它的克隆（`06-registry-config.md#register`）。
- 公开路径照旧：`agent_std::ext::mcp::Mcp`、`agent_std::ext::mcp::McpTool`（`mod.rs` 里 `pub use tool::McpTool`）。

入口文件：

<!-- include: crates/agent-std/src/ext/mcp/mod.rs -->
```rust
//! mcp 扩展（STD5、第 8 节、D4、G13）：起配置里列的本地 MCP 服务，握手、列工具、代调工具。客户端自己写，只做 stdio、
//! 只做工具，不用官方 Rust SDK。
//!
//! 这是入口文件，冻结（X2）：只有模块声明、`Mcp` 和它的 `impl Extension`；方法只转调另外三个文件里的函数，
//! 自己没有逻辑。
//! 三个文件各归一张任务卡：`frame.rs`（stdio 帧和连接）在前；`handshake.rs`（起服务、两代握手、列工具、关服务）和
//! `tool.rs`（`McpTool`：调用、结果换算、取消）都排在它后面，这两张可以并行，谁也不改别人的文件。

use async_trait::async_trait;

use agent_runtime::{AssembleCtx, Assembly, ExtError, Extension, Table};

use crate::config::mcp::McpServer;

pub mod frame;
pub mod handshake;
pub mod tool;

pub use tool::McpTool;

/// mcp 扩展（第 8 节）：每次装配重新起服务、重新取工具（R18）；工具清单在一次装配内固定（SEC7）；配了的服务起不来、
/// 握手超时（整个握手 10 秒）、对方回新规范定义的错误，都算装配失败，会话不开始（第 8 节）。
/// 它登记在名字表里，所有会话共用一个：自己不拿任何服务的连接，连接只由这次装配交出的 `McpTool` 拿着。
pub struct Mcp {
    /// 只从可信层读的 MCP 服务表（5.3 规矩 6）。
    servers: Table<McpServer>,
    live: handshake::LiveServers,
}

impl Mcp {
    /// 新建；`servers` 是只从可信层读的 MCP 服务表（5.3 规矩 6）。只存下，不起进程。
    pub fn new(servers: Table<McpServer>) -> Mcp {
        Mcp {
            servers,
            live: handshake::LiveServers::new(),
        }
    }

    pub(crate) fn live(&self) -> handshake::LiveServers {
        self.live.clone()
    }
}

#[async_trait]
impl Extension for Mcp {
    /// 扩展名 `mcp`（5.2）。
    fn name(&self) -> &str {
        "mcp"
    }

    /// 装配（D4、G13）：读 `[ext.mcp] call_timeout_ms`（`handshake::call_timeout_ms`），起服务、握手、列工具
    /// （`handshake::start_all`），每个工具交成一个 `McpTool`（`tool::assembly`）。
    async fn assemble(&self, ctx: &AssembleCtx) -> Result<Assembly, ExtError> {
        let call_timeout_ms = handshake::call_timeout_ms(&ctx.config)?;
        let servers = handshake::start_all(&self.servers, &ctx.env, &self.live).await?;
        Ok(tool::assembly(servers, call_timeout_ms))
    }
}
```

服务表的类型：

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

### 5.3 方法和配置 {#mcp-config-keys}
- `Mcp`：`name()` 返回 `mcp`；`assemble()` 按这个顺序：`handshake::call_timeout_ms(&ctx.config)`，`handshake::start_all(&self.servers, &ctx.env, &self.live)`，`tool::assembly(servers, call_timeout_ms)`。前两步的 `Err` 原样返回。别的方法用默认实现。
- `McpTool`：实现 `Tool` 的三个方法（{#mcp-tools}、{#mcp-call}）。
- 配置键 `[ext.mcp]`：

| 键 | 类型 | 默认值 | 含义 |
|---|---|---|---|
| `call_timeout_ms` | 正整数 | 300000 | 一次 `tools/call` 等回答的最长时间（毫秒） |

- `handshake::call_timeout_ms(config)`：`config` 不是对象（含 `null`）、或是对象但没有这个键 → 300000。有这个键但不是 ≥ 1 的整数 → `ExtError{message: "[ext.mcp] call_timeout_ms must be a positive integer"}`。对象里别的键不看。
- 写死的数（不设键），都是骨架里的常量：

| 常量 | 值 | 在哪 | 管什么 |
|---|---|---|---|
| `MODERN_VERSION` | `"2026-07-28"` | `frame.rs` | 新一代的版本号 |
| `MAX_LINE_BYTES` | 16777216 | `frame.rs` | 服务发来的一行最多多少字节 |
| `PROBE_TIMEOUT_MS` | 3000 | `handshake.rs` | 探测 `server/discover` 等多久 |
| `HANDSHAKE_TIMEOUT_MS` | 10000 | `handshake.rs` | 一个服务从起进程到列完工具的总时限 |
| `SHUTDOWN_WAIT_MS` | 2000 | `handshake.rs` | 关了 stdin 以后等进程自己退出多久 |
| `MAX_LIST_PAGES` | 1000 | `handshake.rs` | `tools/list` 最多翻几页 |
| `DEFAULT_CALL_TIMEOUT_MS` | 300000 | `handshake.rs` | `call_timeout_ms` 没写时的值 |
| `LEGACY_VERSION` | `"2025-11-25"` | `handshake.rs` | 旧一代 `initialize` 里写的版本号 |
| `LEGACY_ACCEPTED` | `2025-11-25`、`2025-06-18`、`2025-03-26`、`2024-11-05` | `handshake.rs` | 旧一代接受的版本号 |
| `MODERN_ERROR_CODES` | `-32020`、`-32021`、`-32022` | `handshake.rs` | 新规范自己定义的错误码（探测回它们不退回） |

### 5.4 帧和连接（`frame.rs`） {#mcp-frame}

<!-- include: crates/agent-std/src/ext/mcp/frame.rs -->
```rust
//! MCP 的 stdio 帧和连接（第 8 节 D4）：一行一条 JSON-RPC 消息；请求编号、等回答、分派服务发来的消息；新一代请求带的
//! `_meta`。本文件不起进程（起进程、关进程在 `handshake.rs`）：调用方把写给服务标准输入的发送端、服务输出的接收端
//! 交进来，所以测试直接拿内存通道当服务。

use tokio::sync::mpsc;

use agent_runtime::{Json, OutputReceiver};

/// 新一代协议的版本号（D4）：探测 `server/discover` 和新一代每个请求的 `_meta` 都写它。
pub const MODERN_VERSION: &str = "2026-07-28";

/// 服务发来的一行最多这么多字节（不含行尾的 `\n`）：切出来的一行比这长，或者切完之后缓冲里剩下的（还没见到 `\n`）
/// 比这长，连接断开。
pub const MAX_LINE_BYTES: usize = 16_777_216;

/// 一条连接用哪一代协议（D4）：由握手定（`handshake::handshake`），决定请求带不带 `_meta`。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Generation {
    /// 新一代（2026-07-28）：没有 `initialize`；每个请求的 `params` 里带 `_meta`（`with_meta`）。
    Modern,
    /// 旧一代（2025-11-25 及更早）：先 `initialize` 再用；请求不带 `_meta`。
    Legacy,
}

/// 新一代每个请求都带的 `_meta`（D4）：一个对象，正好三个键：
/// - `io.modelcontextprotocol/protocolVersion`：`MODERN_VERSION`；
/// - `io.modelcontextprotocol/clientInfo`：`{"name": "open-agent", "version": <agent-std 的 CARGO_PKG_VERSION>}`；
/// - `io.modelcontextprotocol/clientCapabilities`：`{}`（不声明 roots、sampling、elicitation，G13）。
pub fn meta() -> Json {
    todo!()
}

/// 按这一代给请求的 `params` 加 `_meta`（D4）：`Modern` 在 `params` 这个 JSON 对象里加键 `_meta`，值是 `meta()`，
/// 原有的键不动；`Legacy` 原样返回。调用方给的 `params` 一律是对象。
pub fn with_meta(generation: Generation, params: Json) -> Json {
    let _ = (generation, params);
    todo!()
}

/// 服务对一个请求的回答（D4）。
#[derive(Debug, Clone, PartialEq)]
pub enum Response {
    /// 回答里没有 `error` 键：`result` 的值原样（没有 `result` 键是 `Json::Null`）。
    Result(Json),
    /// 回答里有 `error` 键。
    Error {
        /// `error.code`；不是整数时是 0。
        code: i64,
        /// `error.message`；不是字符串时是空串。
        message: String,
    },
}

/// 连接断开了（D4）：之后发请求、发通知都返回它；断开时还在等回答的请求也都收到它。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Closed {
    /// 第一次断开时的原因，之后不变：`server exited`、`stdin closed`、
    /// `invalid message from server: <serde_json 错误>`、`message from server is larger than 16777216 bytes` 之一。
    pub reason: String,
}

/// 和一个服务的连接（D4）：写请求和通知，读回答。方法都只要 `&self`，几个任务可以同时用；放进 `Arc` 共用。
/// 私有字段由本文件的卡定。
pub struct Connection {}

impl Connection {
    /// 接上一个服务：`stdin` 是写给服务标准输入的发送端（一条消息一次 `send`），`out` 是服务输出的接收端。
    /// 立刻 `tokio::spawn` 一个读任务（切行、解析、分派），所以要在 tokio 运行时里调。写端只放在连接里这一处，
    /// 读任务回服务发来的请求时也从这里取；断开时丢掉它，服务就读到文件结束。断开以后读任务照样收输出、丢掉，
    /// 直到 `out` 收完（免得服务写满管道卡住、退不了）。
    pub fn new(stdin: mpsc::Sender<Vec<u8>>, out: OutputReceiver) -> Connection {
        let _ = (stdin, out);
        todo!()
    }

    /// 发一个请求（D4）：先分配编号（每条连接从 1 起，每个请求加 1）并登记等回答，再写一行
    /// `{"jsonrpc":"2.0","id":<编号>,"method":<method>,"params":<params>}`。`params` 原样
    /// （要带 `_meta` 的，调用方先过 `with_meta`）。
    /// 已经断开，或者写的时候发现断开：`Err(Closed)`。
    pub async fn send_request(&self, method: &str, params: Json) -> Result<PendingRequest, Closed> {
        let _ = (method, params);
        todo!()
    }

    /// 发一个通知（D4）：写一行 `{"jsonrpc":"2.0","method":<method>,"params":<params>}`；`params` 是 `None` 时
    /// 没有 `params` 这个键。
    /// 已经断开，或者写的时候发现断开：`Err(Closed)`。
    pub async fn notify(&self, method: &str, params: Option<Json>) -> Result<(), Closed> {
        let _ = (method, params);
        todo!()
    }

    /// 断开了没有：断开了给第一次断开时的原因，没断开是 `None`。不等。
    pub fn closed(&self) -> Option<Closed> {
        todo!()
    }

    /// 关 stdin（D4 关服务的第一步，`handshake.rs` 关服务时调）：丢掉写端，服务读到文件结束；连接随即算断开，原因
    /// `stdin closed`（已经断开的不改原因）。调多次和调一次一样。
    pub fn close_stdin(&self) {
        todo!()
    }
}

/// 一个发出去、还在等回答的请求（D4）。丢掉它就不再等：之后才到的这个编号的回答丢掉。私有字段由本文件的卡定。
pub struct PendingRequest {
    /// 请求的编号（`notifications/cancelled` 的 `requestId` 写它）。
    pub id: u64,
}

impl PendingRequest {
    /// 等回答（D4）：收到这个编号的回答就是 `Ok(Response)`；连接先断开就是 `Err(Closed)`。本身不设时限，时限由调用方
    /// 包在外面（探测 3 秒、整个握手 10 秒、`call_timeout_ms`）。
    pub async fn response(self) -> Result<Response, Closed> {
        let _ = self;
        todo!()
    }
}
```

1. 接上：`Connection::new(stdin, out)`。`stdin` 是写给服务标准输入的发送端，`out` 是 `OutputSink::channel` 的接收端；起进程的事在 `handshake::start`（{#mcp-handshake}）。`new` 立刻 `tokio::spawn` 一个读任务。
2. 写：一条消息 = `serde_json::to_vec(&消息)` 加一个 `b'\n'`，一次 `stdin.send(..)`。`send` 失败 = 服务退出了：连接断开，原因 `server exited`。客户端只写请求、通知和对服务请求的回绝，不写多余的东西。
   - 请求：`{"jsonrpc":"2.0","id":<编号>,"method":<method>,"params":<params>}`。编号每条连接从 1 开始，每发一个请求加 1（发失败的也占号）。先登记等回答，再写。
   - 通知：`{"jsonrpc":"2.0","method":<method>,"params":<params>}`；`params` 是 `None` 时没有 `params` 这个键。
   - 键的先后不要求：`serde_json` 不开 `preserve_order`，写出来按键名排序；测试一律解析成 JSON 值再比，不比字节。
3. 读：读任务循环 `out.recv()`：
   1. `(Stderr, _)`：丢掉（服务的日志，不算错误，不交给模型）。
   2. `(Stdout, 片段)`：接到缓冲后面；只在新到的字节里找 `\n`，缓冲里每有一个 `\n` 就切出一行，去掉行尾的 `\r`；去掉首尾空白后为空的行跳过；别的行用 `serde_json::from_slice` 解析。解析失败 → 连接断开，原因 `invalid message from server: <serde_json 错误的 to_string()>`。
   3. 切出来的一行（不含 `\n`）超过 16777216 字节，或切完之后缓冲里剩下的超过 16777216 字节 → 连接断开，原因 `message from server is larger than 16777216 bytes`。正好 16777216 字节的行照常解析。
   4. `recv()` 返回 `None`（进程退出、输出关了）→ 连接断开，原因 `server exited`。
   5. 断开以后照样收输出、丢掉，直到 `recv()` 返回 `None`：免得服务写满管道卡住、退不了。
4. 分派一条解析好的消息：
   1. 是对象、有 `id`、没有 `method`，且 `result` 和 `error` 恰好有一个 → 回答：交给等这个编号的请求（`id` 是等于编号的整数才算）；没人等（例如探测超时之后才回来的、或 `PendingRequest` 已经丢掉的）→ 丢掉。两个都有或都没有的帧丢掉，不结算 pending。
   2. 是对象、有 `method`、有 `id` → 服务发来的请求：一律回 `{"jsonrpc":"2.0","id":<原样的 id>,"error":{"code":-32601,"message":"Method not found"}}`；直接调 `try_write_message`，不另起任务，回不出去（已断开或者写队列满了）就算了。
   3. 是对象、有 `method`、没有 `id` → 通知：丢掉（含 `notifications/tools/list_changed`：工具清单在一次装配内固定）。
   4. 别的 → 丢掉。
5. 回答怎么变成 `Response`：有 `error` 键 → `Error{code, message}`，`code` 是 `error.code`（不是整数时是 0），`message` 是 `error.message`（不是字符串时是空串）；有 `result` 键 → `Result(<result 的值>)`（`result: null` 是 `Result(Null)`）。
6. 断开：第一次断开的原因记下，之后不变。断开时所有在等的请求都收到 `Closed{reason}`；之后 `send_request`、`notify` 直接返回它；`closed()` 返回它。断开时写端随之丢掉，服务读到文件结束。
7. `close_stdin()`：丢掉写端；连接随即算断开，原因 `stdin closed`（已经断开的不改原因）；调多次和调一次一样。
8. `_meta`：`meta()` 是一个对象，正好三个键：

```json
{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"open-agent","version":"<agent-std 的 CARGO_PKG_VERSION>"},"io.modelcontextprotocol/clientCapabilities":{}}
```

   `with_meta(Modern, params)` 在 `params` 对象里加键 `_meta`，值是 `meta()`，原有的键不动；`with_meta(Legacy, params)` 原样返回。新一代的每个请求都过它（探测、`tools/list`、`tools/call`）；通知不带 `_meta`。

例子（`frame.rs` 的测试照此写：内存通道当服务）：

| 服务那头 | 连接这头 |
|---|---|
| 收到第一个请求，回 `{"jsonrpc":"2.0","id":1,"result":{"x":1}}` | 第一个 `PendingRequest` 的 `response()` 是 `Ok(Result({"x":1}))` |
| 服务回 `{"jsonrpc":"2.0","id":1}`（没有 `result` 也没有 `error`） | 帧丢掉，`response()` 继续等 |
| 同一条回答分两个片段到，中间切在 JSON 里面，行尾是 `\r\n` | 照常拼成一行，`response()` 也是 `Ok(Result({"x":1}))` |
| 先回编号 2 再回编号 1 | 各自等到各自的 |
| 发 `{"jsonrpc":"2.0","id":"a","method":"roots/list"}` | 写出 `{"jsonrpc":"2.0","id":"a","error":{"code":-32601,"message":"Method not found"}}` |
| 写一行 `not json` | 在等的请求收到 `Closed`，`reason` 以 `invalid message from server: ` 开头（后面是 `serde_json` 的错误原文） |
| 关掉输出（发送端全部丢掉） | 在等的请求收到 `Closed{reason: "server exited"}`；之后 `notify` 也是它 |
| 调 `close_stdin()` | 服务那头收完已写的消息后收到 `None`；`closed()` 是 `Some(Closed{reason: "stdin closed"})` |

### 5.5 起服务、握手、列工具（`handshake.rs`） {#mcp-handshake}

<!-- include: crates/agent-std/src/ext/mcp/handshake.rs -->
```rust
//! 起 MCP 服务、两代握手、列工具、关服务（第 8 节 D4、G13）。帧和连接用 `frame.rs`；工具（`McpTool`）在 `tool.rs`，
//! 本文件不造工具，只交出 `Server`。

use std::sync::Arc;

use agent_runtime::{Env, ExtError, Json, Table};

use super::frame::{Connection, Generation};
use crate::config::mcp::McpServer;

/// 探测 `server/discover` 等回答的最长时间（毫秒）：过了按旧一代处理（D4）。
pub const PROBE_TIMEOUT_MS: u64 = 3_000;

/// 一个服务从起进程到列完工具的总时限（毫秒），探测和退回都算在里面（D4）。
pub const HANDSHAKE_TIMEOUT_MS: u64 = 10_000;

/// 关服务时关了 stdin 以后等进程自己退出的最长时间（毫秒），过了就取消（Env 整组杀，D4、D5）。
pub const SHUTDOWN_WAIT_MS: u64 = 2_000;

/// `tools/list` 最多翻这么多页，再多算失败。
pub const MAX_LIST_PAGES: usize = 1_000;

/// `[ext.mcp] call_timeout_ms` 没写时的值（毫秒）。
pub const DEFAULT_CALL_TIMEOUT_MS: u64 = 300_000;

/// 退回旧一代时 `initialize` 请求里写的版本号。
pub const LEGACY_VERSION: &str = "2025-11-25";

/// 旧一代握手接受的、服务在 `initialize` 回答里给的 `protocolVersion`。
pub const LEGACY_ACCEPTED: [&str; 4] = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"];

/// 新规范（2026-07-28）自己定义的错误码（D4）：探测回的是这几个，说明对方是新一代，不退回，按握手失败处理。
/// `-32020` HeaderMismatch、`-32021` MissingRequiredClientCapability、`-32022` UnsupportedProtocolVersion。
pub const MODERN_ERROR_CODES: [i64; 3] = [-32_020, -32_021, -32_022];

/// `tools/list` 交来的一个工具（D4），名字已经查过（格式对、同一个服务里不重名）。`tool.rs` 的 `McpTool::new` 用它。
#[derive(Debug, Clone, PartialEq)]
pub struct ToolDef {
    /// 服务自己的工具名（不带 `<服务名>__` 前缀）。
    pub name: String,
    /// `tools/list` 里这一项的原样 JSON 对象；`description`、`inputSchema`、`annotations` 由 `McpTool` 从这里取。
    pub raw: Json,
}

/// 一个握手完、列完工具的服务（D4）。`tool::assembly` 把它包进 `Arc` 交给它的每个 `McpTool`；最后一个 `Arc` 丢掉时
/// `process` 跟着丢掉，服务就关掉了。
pub struct Server {
    /// 服务名（`[mcp.<名字>]` 的名字）。
    pub name: String,
    /// 握手定下的一代。
    pub generation: Generation,
    /// 和它的连接。
    pub conn: Arc<Connection>,
    /// `tools/list` 交来的工具，按出现的顺序（跨页接起来）。
    pub tools: Vec<ToolDef>,
    /// 服务的进程，由 `start` 造；丢掉它就关服务。`None` 表示这条连接后面没有进程（测试直接用内存通道造连接时）。
    pub process: Option<Process>,
}

/// 一个 MCP 服务的进程（D4）：拿着这条连接（`Arc<Connection>`，关 stdin 用）、跑 `Env::exec` 的那个任务的句柄、
/// 这个进程自己的 `CancelSource`（它的 `token()` 就是交给 `exec` 的取消信号）。私有字段由本文件的卡定；
/// 只有 `start` 造它。
pub struct Process {}

impl Drop for Process {
    /// 关服务（D4）：先 `close_stdin()`；当前线程在 tokio 运行时里（`tokio::runtime::Handle::try_current()`
    /// 成功）就另起一个任务，最多等 exec 任务 `SHUTDOWN_WAIT_MS` 毫秒，到时还没结束就 `cancel()`；
    /// 不在运行时里就直接 `cancel()`。不阻塞、不 panic。
    fn drop(&mut self) {
        todo!()
    }
}

/// 读 `[ext.mcp] call_timeout_ms`（D4）：`config` 是 `AssembleCtx.config`。`config` 不是对象（含 `Null`）或没有这个键
/// → `DEFAULT_CALL_TIMEOUT_MS`；值是 ≥ 1 的整数 → 它；别的 → `ExtError`，`message` 是
/// `[ext.mcp] call_timeout_ms must be a positive integer`。对象里别的键不看。
pub fn call_timeout_ms(config: &Json) -> Result<u64, ExtError> {
    let _ = config;
    todo!()
}

/// 起表里的全部服务（D4）：按名字顺序给每个服务 `tokio::spawn` 一个任务跑 `start`，全部同时跑，再按名字顺序逐个等完。
/// 都成功 → 按名字顺序返回。有失败的 → 起来了的全部丢掉（随即关掉），返回名字最靠前的那个失败，
/// `ExtError` 的 `message` 是 `mcp server <服务名>: <start 给的原因>`。表是空的 → `Ok` 空清单，不起任何进程。
pub async fn start_all(
    servers: &Table<McpServer>,
    env: &Arc<dyn Env>,
    live: &LiveServers,
) -> Result<Vec<Server>, ExtError> {
    let _ = (servers, env, live);
    todo!()
}

/// 起一个服务（D4）：`env.exec` 起进程（`ExecCommand::Program`，不经 shell）、接上 `Connection`、造 `Process`，
/// 再 `handshake`、`list_tools`，造 `Server`。从起进程到列完工具不超过 `HANDSHAKE_TIMEOUT_MS`。失败返回原因（不带
/// `mcp server <服务名>: ` 前缀，由 `start_all` 加）；这时 `Process` 随之丢掉，进程照常关掉。
pub async fn start(
    name: &str,
    server: &McpServer,
    env: &Arc<dyn Env>,
    live: &LiveServers,
) -> Result<Server, String> {
    let _ = (name, server, env, live);
    todo!()
}

/// 握手（D4）：先发 `server/discover` 探测，按 `PROBE_TIMEOUT_MS` 内的回答定是新一代，还是退回旧一代的 `initialize`。
/// 返回定下的一代；失败返回原因。本身不设总时限（由 `start` 包在外面）。
pub async fn handshake(conn: &Connection) -> Result<Generation, String> {
    let _ = conn;
    todo!()
}

/// 列工具（D4）：`tools/list` 带游标翻页，最多 `MAX_LIST_PAGES` 页；新一代每页的 `params` 过 `with_meta`。
/// 查工具名的格式和重名，返回按出现顺序（跨页接起来）的工具；失败返回原因。
pub async fn list_tools(conn: &Connection, generation: Generation) -> Result<Vec<ToolDef>, String> {
    let _ = (conn, generation);
    todo!()
}
```

`start_all(servers, env, live)`：
1. 表是空的 → `Ok` 空清单，不起任何进程。`Mcp::assemble` 随后交 `Assembly{tools: [], prompt: None, redacts: false}`。
2. 按服务名的顺序，每个服务 `tokio::spawn` 一个任务跑 `start`（`live` 克隆进去），全部同时跑；再按服务名的顺序逐个等完。
3. 有失败的：起来了的 `Server` 全部丢掉（随即照 {#mcp-lifecycle} 关掉）；按服务名的顺序取第一个失败的，返回 `ExtError{message: "mcp server <服务名>: <原因>"}`。运行时把它报成装配失败，会话不开始（`docs/02-architecture.md` 第 8 节：服务起不来、握手超时、对方回新规范定义的错误，都只有这一种处理）。
4. 都成功 → 按服务名的顺序返回。

`start(name, server, env, live)`（单个服务；从起进程开始计时，到列完工具，总共不超过 10000 毫秒）：
1. 起进程：
   - `(tx, rx) = tokio::sync::mpsc::channel::<Vec<u8>>(64)`；`(sink, out) = OutputSink::channel(64)`；这个进程自己的 `CancelSource::new()`。
   - `spec = ExecSpec{command: ExecCommand::Program{program: server.command, args: server.args}, cwd: None, pass_env: server.env, timeout_ms: None, stdin: Some(rx)}`。不经 shell；`cwd: None` 用 Env 记住的当前目录，`Env` 设了 `program_dir`（不可信项目里是全局目录）时用 `program_dir`；`command` 是带分隔符的相对路径时也接在 `program_dir` 后面、没有才接在会话根后面（`08-std-store-env.md#env-exec`）；`command` 不带路径时由本地 Env 按 `PATH` 找（`agent_runtime::os::find_program`，Windows 上按 `PATHEXT` 补扩展名）。子进程的环境变量走 Env 的白名单（`agent_runtime::os::env_allowed`，按系统分）加 `server.env` 列的名字。已知限制：全局目录自己就在这个项目里面时（`11-cli.md#open` 第 10 步第 3 项那种），`npx` 往上找仍会找到项目，这种放法由用户自己负责。
   - `tokio::spawn` 一个任务跑 `env.exec(spec, sink, <CancelSource 的 token()>)`（`Arc<dyn Env>` 克隆进去）；起这个任务的同时调 `live.enter()` 占一个名额，`LiveGuard` 交给 `Process` 拿着。
   - `Connection::new(tx, out)` 包进 `Arc`；造 `Process`（拿着这条连接、exec 任务的句柄、`CancelSource`、`LiveGuard`）。
2. 在总时限里依次 `handshake(&conn)`、`list_tools(&conn, generation)`。
3. 超过总时限 → 原因 `handshake timed out after 10000 ms`。
4. 第 2 步的原因是 `server exited during the handshake` 时，在总时限剩下的时间里等 exec 任务结束：它返回 `Err(e)`（例如程序找不到）→ 原因换成 `failed to start: <EnvError 的 Debug 写法>`；别的情况原因不变。等不到也不变。
5. 失败时 `Process` 随之丢掉，进程照 {#mcp-lifecycle} 关掉。成功 → `Server{name, generation, conn, tools, process: Some(process)}`。

`handshake(conn)`（D4；官方规范 2026-07-28 的 stdio 兼容条款：先探测，按回答定一代）：
1. 探测：发 `server/discover`，`params` 是 `with_meta(Modern, {})`（新连接上编号是 1），最多等 3000 毫秒：

```json
{"jsonrpc":"2.0","id":1,"method":"server/discover","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"open-agent","version":"<agent-std 的 CARGO_PKG_VERSION>"},"io.modelcontextprotocol/clientCapabilities":{}}}}
```

   对方回的样子（官方规范的例子）：

```json
{"jsonrpc":"2.0","id":1,"result":{"resultType":"complete","supportedVersions":["2026-07-28"],"capabilities":{"tools":{}},"_meta":{"io.modelcontextprotocol/serverInfo":{"name":"ExampleServer","version":"1.0.0"}},"ttlMs":3600000,"cacheScope":"public"}}
```

   | 探测的结果 | 怎么办 |
   |---|---|
   | `result` 的 `supportedVersions` 里有 `"2026-07-28"` | 新一代：返回 `Modern` |
   | `result` 里没有 `"2026-07-28"`（或没有 `supportedVersions`） | 失败，原因 `no common protocol version (server supports: <supportedVersions 里的字符串项用 ", " 连起来>)`；没有这个数组时括号里冒号后面是空的 |
   | `error.code` 在 `MODERN_ERROR_CODES` 里（`-32020`、`-32021`、`-32022`，新规范自己定义的错误，例如版本不匹配） | 失败，原因 `server/discover failed: mcp error <code>: <message>`，不退回 |
   | 别的 `error`，不论哪个错误码（旧服务常回 `-32601` 或 `-32602`，也可能是别的） | 旧一代：做第 2 步 |
   | 3000 毫秒内没回答 | 旧一代：做第 2 步（之后才回来的编号 1 的回答丢掉） |
   | 连接断开 | 失败，原因 `server exited during the handshake` |

   - 退回旧一代不认某一个错误码：照官方规范，对方回的不是新规范定义的错误、或探测超时，就退回。
2. 旧一代握手：发 `initialize`（编号 2，`params` 不带 `_meta`），等回答（本身不设时限，由 `start` 的总时限管）：

```json
{"jsonrpc":"2.0","id":2,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"open-agent","version":"<agent-std 的 CARGO_PKG_VERSION>"}}}
```

   - 回答的 `result.protocolVersion` 在 `LEGACY_ACCEPTED` 里 → 发通知 `{"jsonrpc":"2.0","method":"notifications/initialized"}`，返回 `Legacy`。
   - 是别的值 → 失败，原因 `unsupported protocol version <版本>`；`<版本>` 是字符串时原样，不是字符串（含没有这个键）时写 `serde_json::to_string` 的结果（没有就是 `null`）。
   - `error` → 失败，原因 `initialize failed: mcp error <code>: <message>`。
   - 连接断开（含发通知时）→ 失败，原因 `server exited during the handshake`。
   - 客户端不声明 roots、sampling、elicitation（`capabilities` 是空对象）。

`list_tools(conn, generation, server)`：发 `tools/list`，第一页 `params` 是 `{}`，之后每页是 `{"cursor": <上一页的 nextCursor>}`；新一代每页的 `params` 都过 `with_meta(Modern, ..)`，旧一代不带 `_meta`。返回 `(工具有序表, 跳过记录)`。等回答本身不设时限。

```json
{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"open-agent","version":"<版本>"},"io.modelcontextprotocol/clientCapabilities":{}}}}
{"jsonrpc":"2.0","id":3,"method":"tools/list","params":{"cursor":"next-page-cursor","_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"open-agent","version":"<版本>"},"io.modelcontextprotocol/clientCapabilities":{}}}}
{"jsonrpc":"2.0","id":3,"method":"tools/list","params":{}}
```
（前两行是新一代的两页，探测占了编号 1；第三行是旧一代的第一页，探测、`initialize` 占了编号 1、2。）回答：

```json
{"jsonrpc":"2.0","id":2,"result":{"resultType":"complete","tools":[{"name":"get_weather","title":"Weather Information Provider","description":"Get current weather information for a location","inputSchema":{"type":"object","properties":{"location":{"type":"string"}},"required":["location"]},"annotations":{"readOnlyHint":true}}],"nextCursor":"next-page-cursor","ttlMs":300000,"cacheScope":"public"}}
```

每页按这个顺序查，第一个不过的就是失败的原因：
1. `error` → `tools/list failed: mcp error <code>: <message>`。
2. 新一代：`result.resultType` 有值且不是 `"complete"` → `unexpected resultType <值> in tools/list`（`<值>` 是字符串时原样，别的写 JSON 文字）；没有这个键按 `"complete"` 算。旧一代不看这个键。
3. `result` 里没有 `tools` 数组 → `tools/list returned no tools array`。
4. `tools` 逐项按顺序：不是对象或没有字符串 `name` → `tools/list returned a tool without a name`；全名 `<服务名>__<工具名>` 不合 `[A-Za-z0-9_-]{1,64}`（工具名不空、只含 `[A-Za-z0-9_-]`，且服务名长度 + 2 + 工具名长度 <= 64）→ 跳过这一个，记一条 `skipped tool <工具名>: the name is not valid for model providers`，放进跳过记录（`Server.skipped`）；和前面（含前面几页）的重名 → `duplicate tool name <name>`。过了的记成 `ToolDef{name, raw: <这一项原样>}`。
5. `nextCursor` 是非空字符串 → 翻下一页；否则结束。第 1000 页的回答里还有 `nextCursor` → `tools/list returned more than 1000 pages`，不再发第 1001 页。
6. 连接断开 → `server exited during the handshake`。

握手定下的一代记在 `Server.generation`；之后这条连接上的请求照它带不带 `_meta`（`with_meta(server.generation, ..)`）。

### 5.6 工具的样子（`tool.rs`：`assembly`、`spec`、`inspect`） {#mcp-tools}

<!-- include: crates/agent-std/src/ext/mcp/tool.rs -->
```rust
//! MCP 服务带来的工具（第 8 节、G13）：`McpTool` 的说明和 `inspect`、代调 `tools/call`、结果换算（图片、音频、
//! 带二进制的 resource 经 `ctx.blobs.put` 存成内容块）、取消和超时。连接用 `frame.rs`；`Server`、`ToolDef` 是
//! `handshake.rs` 的类型，本文件只用、不改。

use std::sync::Arc;

use async_trait::async_trait;

use agent_runtime::{Assembly, Blobs, CallInfo, Json, Tool, ToolCtx, ToolOutcome, ToolSpec};

use super::frame::Response;
use super::handshake::{Server, ToolDef};

/// MCP 服务带来的一个工具（第 8 节、G13）：名字是 `<服务名>__<工具名>`（5.3 规矩 2）。拿着它所在的服务
/// （`Arc<Server>`）、自己的 `ToolDef` 和 `call_timeout_ms`；私有字段由本文件的卡定。
pub struct McpTool {}

impl McpTool {
    /// 新建（D4）：`server` 是它所在的服务，`tool` 是 `tools/list` 交来的那一项，`call_timeout_ms` 是
    /// `[ext.mcp] call_timeout_ms`。不发任何消息。
    pub fn new(server: Arc<Server>, tool: ToolDef, call_timeout_ms: u64) -> McpTool {
        let _ = (server, tool, call_timeout_ms);
        todo!()
    }
}

/// 把握手完的服务交成装配结果（D4、R18）：按 `servers` 的顺序（`start_all` 已按服务名排好），每个服务包进一个 `Arc`，
/// 它的工具按 `tools` 的顺序各造一个 `McpTool`。返回 `Assembly{tools, prompt: None, redacts: false}`。
/// 没有工具的服务随即丢掉，也就关掉了。
pub fn assembly(servers: Vec<Server>, call_timeout_ms: u64) -> Assembly {
    let _ = (servers, call_timeout_ms);
    todo!()
}

/// 把 `tools/call` 的回答换成 `ToolOutcome`（第 8 节）：`error`、`resultType`、`isError`、`content` 逐项换算、
/// `structuredContent`。图片、音频、带二进制的 resource 先 `blobs.put` 存成内容块；有一项存不下，整个调用是 `Error`。
pub async fn outcome(response: Response, blobs: &Blobs) -> ToolOutcome {
    let _ = (response, blobs);
    todo!()
}

#[async_trait]
impl Tool for McpTool {
    /// 名字 `<服务名>__<工具名>`、服务给的说明和参数 Schema、标注原样；服务给的标注只进 `summary`（G13）。
    fn spec(&self) -> ToolSpec {
        todo!()
    }

    /// 一律报 `External` + `Exclusive`、不带路径（G13、SEC6）；参数必须是 JSON 对象。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let _ = args;
        todo!()
    }

    /// 代调 `tools/call`（D4）：同时等回答、`ctx.cancel`、`call_timeout_ms`；取消和超时先发 `notifications/cancelled`；
    /// 连接断了、服务退出、取消、超时都记 `Unknown`，不重跑（第 8 节、R17）；回答经 `outcome` 换算。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        let _ = (ctx, args);
        todo!()
    }
}
```

- `assembly(servers, call_timeout_ms)`：按 `servers` 的顺序（`start_all` 已按服务名排好），每个服务的 `tools` 拿出来，服务包进一个 `Arc`，它的工具按 `tools` 的顺序各造一个 `McpTool::new(<这个 Arc>, tool, call_timeout_ms)`。返回 `Assembly{tools, prompt: None, redacts: false}`。没有工具的服务没人拿，随即丢掉，也就关掉了。
- `spec()`：
  - `name` = `<服务名>__<工具名>`（例：服务 `weather`、工具 `get_weather` → `weather__get_weather`）。
  - `description` = `raw` 里的 `description`（字符串），没有就是空串。
  - `parameters` = `raw` 里的 `inputSchema` 原样；没有就是 `{"type":"object"}`。
  - `annotations` = `raw` 里的 `annotations`（对象）原样；没有或不是对象就是 `None`。
- `inspect(args)`：
  - `args` 不是 JSON 对象 → `Err("arguments must be a JSON object")`。
  - 否则 `Ok(CallInfo{concurrency: Exclusive, effect: External, paths: [], summary})`。一律外部、独占、不带路径（G13、SEC6）；服务给的标注不影响这三项，只进 `summary`。
  - `summary` = `mcp <服务名>/<工具名>`；`annotations.title` 是字符串时接 ` "<title>"`；再按 `readOnlyHint`、`destructiveHint`、`idempotentHint`、`openWorldHint` 的顺序，值是布尔的接 ` <键>=<true|false>`。例：`mcp weather/get_weather readOnlyHint=true`。
- 工具清单在一次装配内固定（SEC7）；服务中途说清单变了也不理。下一次装配（重新打开会话）重新取（R18）。旧调用指向的工具不在了，闸门答 `Invalid`（运行时的事）。

### 5.7 调用（`run`、`outcome`） {#mcp-call}
1. `server.conn.closed()` 有值 → `Error{content: [Text("mcp server <服务名> is not running")]}`。
2. 发 `tools/call`：`params` = `with_meta(server.generation, {"name": <服务自己的工具名，不带前缀>, "arguments": <run 收到的 args 原样>})`。`send_request` 返回 `Closed`（这时什么都没发出去）→ 同第 1 步。新一代的样子：

```json
{"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"get_weather","arguments":{"location":"New York"},"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientInfo":{"name":"open-agent","version":"<版本>"},"io.modelcontextprotocol/clientCapabilities":{}}}}
```

3. 同时等三件事（`tokio::select!` 加 `biased`，同时就绪时按这个先后）：回答、`ctx.cancel` 取消、过了 `call_timeout_ms`。

| 先到的 | 发什么 | 返回 |
|---|---|---|
| 回答 | 无 | `outcome(response, &ctx.blobs)`（下面第 4 步） |
| 连接断开（服务崩了、退出了） | 无 | `Unknown{note: "mcp server <服务名> exited during the call"}` |
| `ctx.cancel` 取消 | `{"jsonrpc":"2.0","method":"notifications/cancelled","params":{"requestId":5,"reason":"cancelled"}}` | `Unknown{note: "mcp call cancelled before the server answered"}` |
| 过了 `call_timeout_ms` | `{"jsonrpc":"2.0","method":"notifications/cancelled","params":{"requestId":5,"reason":"timeout"}}` | `Unknown{note: "mcp call timed out after <call_timeout_ms> ms"}` |

   - `requestId` 是这次请求的编号（`PendingRequest.id`）。通知发不出去（已断开，或出站通道满了写不进去）不管，照样返回；请求本身没写出去就不发通知。
   - `Unknown` 的调用不重跑（R17）。服务崩了之后同一次装配里再调它的工具走第 1 步；下一次装配重新起进程、重新握手。
4. `outcome(response, blobs)`，按这个顺序：
   1. `Error{code, message}` → `Error{content: [Text("mcp error <code>: <message>")]}`。
   2. `result.resultType` 是 `"input_required"` → `Error{content: [Text("mcp error: the server asked for user input, which this client does not support")]}`。
   3. `result.resultType` 是别的、不是 `"complete"` 的值 → `Error{content: [Text("mcp error: unsupported resultType <值>")]}`（`<值>` 是字符串时原样，别的写 JSON 文字）。没有这个键按 `"complete"` 算（旧一代就没有）。
   4. `result.content` 数组逐项按顺序换算（下表；没有这个数组当空数组）。有一项存内容块失败 → 整个调用是 `Error{content: [Text("mcp error: could not store <image|audio|resource> content: <StoreError 的 Debug 写法>")]}`，后面的项不再处理。
   5. `content` 没有或是空数组，而 `structuredContent` 有值（不是 `null`）→ 内容是一个 `Text(serde_json::to_string(structuredContent))`；否则忽略 `structuredContent`。
   6. `result.isError` 是 `true` → `Error{content}`；否则 `Ok{content, labels: 空}`。

| MCP 内容 | 转成 |
|---|---|
| `{"type":"text","text":T}` | `Text(T)` |
| `{"type":"image","data":B64,"mimeType":M}` | 解码 base64 得 n 字节，`blobs.put(<字节>, M)` → `Image{blob}` |
| `{"type":"audio","data":B64,"mimeType":M}` | 解码，`blobs.put(<字节>, M)` → `Ref{blob, preview: Some("audio <M>, <n> bytes")}` |
| `{"type":"resource","resource":{"uri":U,"text":T}}` | `Text(T)` |
| `{"type":"resource","resource":{"uri":U,"blob":B64,"mimeType":M}}` | 解码，`blobs.put(<字节>, M)` → `Ref{blob, preview: Some("resource <M>, <n> bytes")}` |
| `{"type":"resource_link","uri":U,"name":N}` | `Text("resource link: <N> <U>")`；没有 `name` 是 `Text("resource link: <U>")` |
| 别的 `type` | `Text("[unsupported mcp content type: <type>]")` |
| base64 解不开 | `Text("[<image\|audio\|resource> content: invalid base64 data]")`，不存 |

   - 没有 `mimeType`（图片、音频、二进制 resource 都一样）→ 写 `application/octet-stream`。
   - 单块上限、会话总量上限都由 Store 把关（`06-registry-config.md#limits`），这里不另查：超了的 `BlobTooLarge`、`BlobQuota` 和别的 Store 错误都按第 4 步的“存内容块失败”处理。
   - 已经存好的内容块在后面失败时没人引用，字节留在盘上、只占配额，等 Phase 3 的擦除和清理。
   - base64 用标准字母表（`A–Z a–z 0–9 + /`），末尾的 `=` 可有可无；不加新依赖，手写解码。
   - 转完之后和别的工具输出一样，由运行时走钩子 3、截断。钩子 3 管的是文字：二进制在它之前已经存成内容块。

### 5.8 关闭和崩溃（`Process` 的 `Drop`） {#mcp-lifecycle}
1. 一个 `Server` 被所有 `McpTool` 放掉时（最后一个 `Arc` 丢掉，例如会话结束、重新装配、驱动任务 panic 时随任务丢掉），它的 `Process` 跟着丢掉，`Drop` 关服务：
   1. `close_stdin()`：服务读到文件结束，在等的请求收到 `Closed{reason: "stdin closed"}`。
   2. 当前线程在 tokio 运行时里：另起一个任务，最多等 exec 任务 2000 毫秒；到时还没结束 → 调这个进程的 `CancelSource::cancel()`，再等 exec 任务结束最多 2000 毫秒；之后才放掉这个进程占的 `LiveGuard`。不在运行时里 → 直接 `cancel()`（`LiveGuard` 随 `Process` 一起丢掉）。
   3. `Env` 在取消时整组杀进程（`08-std-store-env.md#env-exec`）：Unix 上杀进程组（先 `SIGTERM` 再 `SIGKILL`）；Windows 上用作业对象整个结束，没有温和的信号。
   4. `Drop` 不阻塞、不 panic。
2. `Process::close`（`doctor` 等显式 await 的关闭）：关 stdin，最多等 2000 毫秒，到时间还没完就取消，再等 exec 任务结束最多 2000 毫秒；然后才放掉 `LiveGuard`。
3. `LiveServers`（可克隆，`handshake.rs`）：还没收完的 MCP 服务进程数。`Process` 从造出来到收尾做完都占一个（`start` 在起 exec 任务的同时 `enter()` 占上，`LiveGuard` 丢掉时减一）。`wait_empty(limit)`：数已经是 0 就立刻返回，否则等到 0 或者到时间。`Mcp` 存一份 `LiveServers`，`assemble` 时传给 `start_all`；`register` 返回的 `Shutdown` 拿着同一份，命令行等会话都丢掉以后调 `Shutdown::wait`。`start`、`start_all` 各多一个 `live: &LiveServers` 参数。
4. 装配失败时，已经起来的服务马上照第 1 条关掉（`start_all` 丢掉它们）。
5. 服务在两次调用之间退出：读任务看到输出关了，连接记成断开；之后的调用返回 {#mcp-call} 第 1 步的 `Error`。
6. 不自动重启：harness 对外部进程只保证两件事——调用途中它崩了，这次调用记 `Unknown`、不重跑；下一次装配重新握手。
7. 本地 MCP 服务器是完全可信的代码（G13）；它经 `Env` 起，和 bash 起的进程同等对待。

### 5.9 不做什么 {#mcp-limits}
- 不做远程 MCP（HTTP）、OAuth：Phase 3。
- 不做 resources、prompts、`subscriptions/listen`、list_changed、sampling、roots、elicitation、输入请求（`input_required`）。
- 不按服务给的标注放宽或收紧：标注不可信，只进 `summary`。
- 不加可有可无的服务器：配了的服务起不来，会话就不开。
- 不读 stderr，不把它交给模型。
- 本包的测试不起真进程：`frame.rs`、`tool.rs` 的测试用内存通道，`handshake.rs` 的测试用内存通道和测试文件里写的替身 Env。真起子进程只在验收 A6 里测，夹具 `crates/agent-cli/tests/fixtures/mcp_echo.py` 归命令行那一块（不归本块的卡）。它在 Linux、macOS、Windows 三个系统都跑：测试按顺序试 `python3`、`python`（`agent_runtime::os::find_program`），取第一个让 `<它> -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)"` 以 0 退出的；都不行就失败并说明要装 Python 3，不跳过。脚本用二进制方式读写标准输入输出（`sys.stdin.buffer`、`sys.stdout.buffer`），行尾只写 `\n`，每条写完就 flush。

## 6 压缩器 {#compactor}

两个压缩器实现 `Compactor::maybe_compact(ctx)`，只在调模型前、`Prepare` 执行器里跑（`05-runtime-driver.md#prepare`）。`ctx.cuts` 是内核给的合法切点（升序），`ctx.force` 为真表示上一次调模型报了上下文超长（T4）。返回 `None` = 不压。

### 6.1 none {#compact-none}

<!-- include: crates/agent-std/src/compact/none.rs -->
```rust
//! none 压缩器（STD6、R1-8）：从不压缩。

use async_trait::async_trait;

use agent_runtime::{CompactCtx, CompactError, CompactionDraft, Compactor};

/// none 压缩器（STD6）：会话可设成不压缩（R1-8）；`force = true` 时也不压，内核落 `Interrupted{Failed{ContextOverflow}}`（T2）。
#[derive(Debug, Clone, Copy, Default)]
pub struct NoneCompactor;

#[async_trait]
impl Compactor for NoneCompactor {
    /// 永远返回不压（STD6）。
    async fn maybe_compact(
        &self,
        ctx: &CompactCtx,
    ) -> Result<Option<CompactionDraft>, CompactError> {
        let _ = ctx;
        todo!()
    }
}
```

- 步骤：任何情况都返回 `Ok(None)`。不看 `cuts`、`force`、用量，不调模型。
- `force = true` 时也返回 `None`：内核按 T2 第 3 种情况落 `Suspended{Interrupted{Failed{ContextOverflow, "context overflow: compaction produced no result"}}}`。
- 用途：会话设成不压缩（R1-8）。

### 6.2 summary（默认） {#compact-summary}

<!-- include: crates/agent-std/src/compact/summary.rs -->
```rust
//! summary 压缩器（STD6、D12、R21）：到阈值就用 compact 提示词做摘要。

use async_trait::async_trait;

use agent_runtime::{CompactCtx, CompactError, CompactionDraft, Compactor};

/// summary 压缩器（STD6）：默认到窗口的 75% 触发，用 `[roles] small` 指的小模型（D12）；切点只从 `ctx.cuts` 里选，`cuts` 为空不压（R21、N44）。
pub struct SummaryCompactor {}

impl SummaryCompactor {
    /// 新建；`prompt` 是提示词表里的 `compact`（G3），`small_model` 是 `[roles] small`（D12），没写就用会话当前的模型。
    pub fn new(prompt: String, small_model: Option<String>) -> SummaryCompactor {
        let _ = (prompt, small_model);
        todo!()
    }
}

#[async_trait]
impl Compactor for SummaryCompactor {
    /// 没到阈值且 `force = false` 就不压；否则选一个切点，用 `ctx.model.call(small_model, prompt, 要概括的视图)` 做摘要，
    /// 回答的用量放进 `CompactionDraft.usage`（R21、STD6）。
    async fn maybe_compact(
        &self,
        ctx: &CompactCtx,
    ) -> Result<Option<CompactionDraft>, CompactError> {
        let _ = ctx;
        todo!()
    }
}
```

`SummaryCompactor::new(prompt, small_model)`：`prompt` 是提示词表的 `compact`，`small_model` 是 `[roles] small`（没写是 `None`，用会话当前的模型）。

步骤：
1. `ctx.cuts` 是空的 → `Ok(None)`（`force` 为真也一样；内核随后按 T2 落上下文超长的中断）。
2. 要不要压：`ctx.force` 为真 → 要。否则看 `ctx.usage`：是 `Some(u)`、`u.context_window > 0`、并且 `u.context_used * 4 >= u.context_window * 3`（到窗口的 75%）→ 要。别的情况 → `Ok(None)`。阈值写死 75%，不设键。
3. 选切点：`cut` = `ctx.cuts` 的最后一个（最大的）。
4. 要概括的消息 = `ctx.view` 里依次取：`Summary`（全取）、`Inbound`、`Assistant`、`ToolResult` 中 `seq <= cut` 的，保持原来的顺序。`ToolResult` 的内容里每个 `Text` 块换成 `agent_runtime::truncate(文字, &TruncateLimits{max_lines: 100, max_bytes: 4096}, TruncateMode::HeadTail).text`（留头留尾，和给模型看的截断是同一个函数；上限写死，不设键），别的块原样；只改发给压缩模型的这一份，日志和视图都不动。理由：上下文里大头是工具输出（每条最多 51200 字节），摘要只要它的要点和结尾的报错；不截的话，`force` 为真（已经超长）或 `[roles] small` 的窗口比会话的模型小时，压缩这一次自己就超长，会话卡在上下文超长上。末尾再加一条 `ModelMessage::Inbound{seq: cut, origin: Origin::User, content: [Text("Summarize the conversation above now, following your instructions.")]}`。
5. 调模型：`ctx.model.call(small_model.as_deref(), prompt.clone(), 消息)`。不带工具。
6. 调模型失败 `Err(e)` → `Err(CompactError{message: "compaction model call failed (<class>): <e.message>", usage: e.usage})`，`<class>` 是 `e.class` 经 `serde_json::to_value` 得到的字符串（例如 `Transient`）。
7. 成功 `Ok(r)`：先看结束原因，不是 `EndTurn` → `Err(CompactError{message: "compaction model did not finish normally (<stop>)", usage: Some(r.usage)})`，`<stop>` 是 `r.stop` 经 `serde_json::to_value` 得到的字符串（例如 `MaxTokens`）；然后才是把 `r.content` 里所有 `Text` 块的文字用 `\n` 连起来，去掉首尾空白；别的块（思考、工具调用等）丢掉。结果是空的 → `Err(CompactError{message: "compaction model returned no text", usage: Some(r.usage)})`。
8. 返回 `Ok(Some(CompactionDraft{upto: cut, summary: [Text(摘要)], usage: Some(r.usage)}))`。

- 返回的 `upto` 一定是 `cuts` 里的一个；不是的话内核会落 `compaction cut <upto> is not a legal cut` 的中断（T2 第 2 种情况）。
- 摘要上的标签 Phase 1–2 恒为空（内核落 `Compacted` 时 `labels` 为空）。
- 第 6、7 步失败时用量不丢：这次调模型花的用量放进 `CompactError.usage`，运行时把它放进 `PrepareFailed.usage`（I14）。

压缩用的提示词（系统提示词，真内容）：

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

例子（`cuts = [5, 9]`，`view` = `Inbound 2, Assistant 3, ToolResult 4, Assistant 5, Inbound 6, Assistant 7, ToolResult 8, Assistant 9, Inbound 10`）：

| `force` | `usage` | 结果 |
|---|---|---|
| `false` | `None` | `None`，不调模型 |
| `false` | `context_used = 740, context_window = 1000` | `None`，不调模型 |
| `false` | `context_used = 750, context_window = 1000` | 调模型，消息是 seq 2–9 的 8 条加末尾那句；返回 `upto = 9` |
| `false` | `context_used = 900, context_window = 0` | `None` |
| `true` | `None` | 调模型，`upto = 9` |
| `true`，`cuts = []` | 任意 | `None`，不调模型 |

### 6.3 不做什么 {#compact-limits}
- 不自己决定切在一批中间：只从 `cuts` 里选。
- 不压缩工具结果的一部分、不清旧结果（`Compacted` 表达不了）。第 4 步截短的只是发给压缩模型的那一份。
- 不在别的时机跑：只在 `Prepare` 里。
