# 04 运行时的接口、上下文和七个调用 {#runtime-contracts}

结论：
- 运行时包 `agent-runtime` 对外有六个接口、四种上下文、七个调用加只读的 `status`、一条 `Update` 流、两个错误类型。
- 类型和签名以源码为准，本文件用 include 引原文。本文件只写：什么时候调、每个字段什么意思、返回什么、不许做什么、超时和取消怎么表现。
- 驱动循环、四个执行器、钩子、内容入口、名字表、装配、订阅、恢复的步骤在 `05-runtime-driver.md`。
- 依据：`docs/02-architecture.md` 第 4 节（4.1–4.5）、3.9、第 5 节 5.1–5.3、第 9 节 SEC12。

## 1 六个接口 {#interfaces}

六个接口和它们用到的纯数据类型都在 `traits.rs`，原文只在这里展开一次；1.1–1.6 各小节逐个方法说明。带函数体的小类型（出口、取消信号、内容块口、句柄）在 `handles.rs`，见 {#ctx}。

<!-- include: crates/agent-runtime/src/traits.rs -->
```rust
//! 六个接口和上下文类型（4.1、R1–R5、R13、R14、R21、RT6），以及接口用到的纯数据类型。
//!
//! 六个接口都用 async-trait，`Send + Sync`，方法参数里不出现生命周期参数（R1）。
//! 上下文类型自己持有数据、可克隆、`#[non_exhaustive]`；`ToolCtx` 按值传，别的按引用传（R1）。
//! 带函数体的具体小类型（三个出口、取消信号等）在 `handles.rs`。
//!
//! 外来代码出错（R7、R10）：运行时调用这些接口的实现（工具、钩子、压缩器、Provider）的每一处都要接得住 panic：
//! 那次调用按出错算（工具记 `Unknown`，R10），会话不能挂住，每个 effect 都要回报。所以工作区的构建配置不许设
//! `panic = "abort"`。统一用 `guarded`（`guard.rs`）去调。

use std::any::Any;
use std::collections::BTreeMap;
use std::ops::Range;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

use async_trait::async_trait;
use serde::{Deserialize, Serialize};
use tokio::sync::mpsc;

use agent_kernel::{
    Access, BlobRef, Block, CallId, CallInfo, Event, EventBody, FailClass, GoneReason,
    InboundDraft, Json, Origin, ResultStatus, Seq, SessionId, State, StopReason, ToolOutcome,
    Usage,
};

use crate::handles::{
    Blobs, CancelToken, DeltaSink, Emitter, ModelCaller, OutputSink, ProgressSink, RuntimeHandle,
};
use crate::registry::Table;
use crate::runtime::Secrets;

// ───────────────────────────── 运行时自己落的 Custom ─────────────────────────────

/// 运行时自己落的 `Custom`（`owner = "runtime"`）的 `kind`：装配记录（4.4）。`kind` 是封闭清单，Phase 1 只有这三个。
pub const KIND_ASSEMBLY: &str = "assembly";

/// 运行时自己落的 `Custom` 的 `kind`：中途换模型的记录（N22，`Overrides.model`）。
pub const KIND_MODEL_SWITCH: &str = "model_switch";

/// 运行时自己落的 `Custom` 的 `kind`：钩子出错（R7），`data = { "ext": 扩展名, "hook": 方法名, "message": 错误文字 }`。
pub const KIND_HOOK_FAILED: &str = "hook_failed";

// ───────────────────────────── Provider ─────────────────────────────

/// 模型协议接口（4.1、STD1）：发一次请求，增量交给请求里的 `sink`，返回整条回答；重试在实现里做。
#[async_trait]
pub trait Provider: Send + Sync {
    /// 调一次模型（4.1）；增量的出口在 `req.sink` 里，参数里没有 `&dyn`（R1）；认取消：被取消时可以返回已经得到的回答，
    /// 也可以返回 `class = Cancelled` 的错误；两种运行时都因 epoch 作废，带的用量照记（R10）。
    async fn stream(
        &self,
        req: ModelRequest,
        cancel: CancelToken,
    ) -> Result<ModelResponse, ModelError>;
}

/// 一次模型请求（4.5 的五步拼好的上下文；RT1b、R12、SEC2、R1）。
#[derive(Clone)]
pub struct ModelRequest {
    /// 增量的出口（R1）：运行时自己的具体类型，按值放在请求里。
    pub sink: DeltaSink,
    /// 模型条目名（`Names.model`）。
    pub model: String,
    /// 这个条目的内容（5.7）。
    pub entry: ModelEntry,
    /// 全部模型条目：按 `served_by` 找价格用，找不到用请求的条目（R12）。
    pub models: Arc<Table<ModelEntry>>,
    /// 秘密来源（RT1）：密钥只在 Provider 里取、只在 Provider 里用（SEC2、G11）。
    pub secrets: Arc<dyn Secrets>,
    /// 统一的思考强度档位（RT1b）；没有表示会话没指定（`Names.effort` 为空）。
    pub effort: Option<Effort>,
    /// 系统提示词：一次装配内固定不变（4.4、N17）。
    pub system: String,
    /// 工具说明，按名字排序（4.4）。
    pub tools: Vec<ToolSpec>,
    /// 历史：内核视图截到 `CallModel.upto`，`Ref`、`Gone` 已换成内容或占位话（4.5 第 2–4 步、VW6）。
    pub messages: Vec<ModelMessage>,
    /// 图片的字节，键是内容块的 hash；运行时在发调用前读好（条目的 `caps.images` 为真时读视图里每个 `Image` 块，读不到的不放；
    /// 为假一个都不读）。没拿到字节的图片由 Provider 换成占位行。
    pub images: BTreeMap<String, Arc<Vec<u8>>>,
}

/// 视图里的一条，自己持有数据（3.8 的 `ViewEntry` 的持有版；4.5 第 4 步之后）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ModelMessage {
    /// 最近一次压缩的摘要（VW1）。
    Summary {
        /// 摘要概括到哪条 seq。
        upto: Seq,
        /// 摘要内容。
        summary: Vec<Block>,
    },
    /// 用户一侧的消息，带着 origin（VW2）。
    Inbound {
        /// 这条 `Inbound` 的 seq。
        seq: Seq,
        /// 是谁说的。
        origin: Origin,
        /// 内容。
        content: Vec<Block>,
    },
    /// 助手消息。
    Assistant {
        /// 这条 `AssistantMessage` 的 seq。
        seq: Seq,
        /// 内容。
        content: Vec<Block>,
    },
    /// 工具结果，按调用顺序紧跟助手消息（VW3）。
    ToolResult {
        /// 这条 `ToolResult` 的 seq。
        seq: Seq,
        /// 哪个调用。
        call: CallId,
        /// 结果种类。
        status: ResultStatus,
        /// 结果内容。
        content: Vec<Block>,
    },
}

/// 流里的一条增量（R16：不落盘、不过钩子 3）。经 `ModelRequest.sink` 交给运行时。
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(tag = "type")]
pub enum ModelDelta {
    /// 回答文字的增量；运行时转成 `Progress::ModelDelta{thinking: false}`。
    Text {
        /// 增量文字。
        text: String,
    },
    /// 思考内容的增量；运行时转成 `Progress::ModelDelta{thinking: true}`。
    Thinking {
        /// 增量文字。
        text: String,
    },
    /// Provider 这次失败了、等一会儿要重试（STD1）。运行时收到后做两件事（R16）：给诊断出口写一行（第 7 节 `--debug`）；
    /// 发一条 `Progress::Warning`，原文 `model call failed (<class>); retrying in <秒，一位小数>s (attempt <n>)`，
    /// `<class>` 是 `FailClass` 序列化出来的名字。不落盘。
    Retry {
        /// 第几次失败，从 1 数起。
        attempt: u32,
        /// 这次失败的种类。
        class: FailClass,
        /// 等多久再试（毫秒）。
        delay_ms: u64,
    },
}

/// 一次模型调用的整条回答（对应内核输入 `ModelDone`，T3）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ModelResponse {
    /// 回答内容；`ToolCall` 块的 id 由内核分配，这里先放占位（3.1）。
    pub content: Vec<Block>,
    /// 停下的原因。
    pub stop: StopReason,
    /// 实际应答的模型条目（STD1）。
    pub served_by: String,
    /// 用量，口径见 R12。
    pub usage: Usage,
}

/// 模型调用失败，重试已在 Provider 里做完（对应内核输入 `ModelFailed`，T4、STD1）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ModelError {
    /// 失败的种类；Provider 只产出除 `Prepare` 外的七类（STD1）。
    pub class: FailClass,
    /// 出错信息，密钥已抹掉（G11）。
    pub message: String,
    /// 失败前已经花的用量。
    #[serde(skip_serializing_if = "Option::is_none")]
    pub usage: Option<Usage>,
}

/// 统一的思考强度档位（RT1b）：各 Provider 按条目的 `compat` 换成那一家的参数。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum Effort {
    /// 不思考。
    Off,
    /// 低。
    Low,
    /// 中。
    Medium,
    /// 高。
    High,
}

/// 模型条目（5.7）：`models.toml` 里 `[models.<名字>]` 的一节。不认识的键报错（N16）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ModelEntry {
    /// 厂商。
    pub vendor: String,
    /// 模型协议表里的名字（5.2：`openai_compat`、`anthropic`）。
    pub protocol: String,
    /// 厂商的模型 id。
    pub id: String,
    /// 接口地址。
    pub base_url: String,
    /// 密钥从哪取（5.7）。
    pub key: KeyRef,
    /// 上下文窗口。
    pub window: u64,
    /// 价格。
    pub price: Price,
    /// 能力。
    pub caps: Caps,
    /// 这家的怪癖，封闭的键清单（G8）。
    #[serde(default)]
    pub compat: Compat,
    /// 原样带给厂商的参数（5.7）。
    #[serde(default)]
    pub options: BTreeMap<String, Json>,
    /// 三个超时（毫秒，STD1 D5）；不写的键取默认值，0 表示不设上限。
    #[serde(default)]
    pub timeouts: Timeouts,
}

/// 密钥从哪取（5.7）：Phase 1 只有环境变量；Phase 3 加 `{ vault = "名字" }`。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum KeyRef {
    /// `{ env = "名字" }`：读这个环境变量。
    Env(String),
}

/// 价格（5.7）：每百万 token，微元。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Price {
    /// 不走缓存的输入。
    pub input: u64,
    /// 输出（含思考）。
    pub output: u64,
    /// 缓存读。
    pub cache_read: u64,
    /// 缓存写。
    pub cache_write: u64,
    /// 提示超过门槛时的那一档；没有就一直用上面四个。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub above: Option<PriceAbove>,
}

/// 提示超过一个门槛时改用的那一档单价（5.7）：一次调用的提示 token（`input_tokens + cache_read + cache_write`）
/// 大于 `prompt_tokens` 时，这一次调用的四项都按这一档算。单位同 `Price`。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PriceAbove {
    /// 门槛：提示 token 大于它才用这一档。
    pub prompt_tokens: u64,
    /// 不走缓存的输入。
    pub input: u64,
    /// 输出（含思考）。
    pub output: u64,
    /// 缓存读。
    pub cache_read: u64,
    /// 缓存写。
    pub cache_write: u64,
}

/// 模型能力（5.7、4.5 第 5 步）。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Caps {
    /// 能不能收图片。
    pub images: bool,
    /// 一次回答能不能带多个工具调用。
    pub parallel_tools: bool,
    /// 有没有思考。
    pub thinking: bool,
}

/// 模型条目的三个超时（毫秒，5.7、STD1 D5）。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default, deny_unknown_fields)]
pub struct Timeouts {
    /// 建连接。
    pub connect_ms: u64,
    /// 请求发出后等响应头。
    pub headers_ms: u64,
    /// 流里两次收到字节之间的空闲。
    pub idle_ms: u64,
}

impl Default for Timeouts {
    /// 5000、600000、300000（出处见 spec 07-std-providers.md#timeouts）。
    fn default() -> Timeouts {
        Timeouts {
            connect_ms: 5_000,
            headers_ms: 600_000,
            idle_ms: 300_000,
        }
    }
}

/// 这家的怪癖（G8）：封闭的键清单，不认识的键报错。
#[derive(Debug, Clone, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Compat {
    /// 额外的请求头；值可以是原文，也可以是 `{ env = "名字" }`（G8）。
    #[serde(default)]
    pub headers: BTreeMap<String, HeaderValue>,
    /// 历史里的思考块回给厂商的范围（G8、D7）；没写由 Provider 定。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub thinking_replay: Option<ThinkingReplay>,
    /// 判“上下文超长”的正则，给错误码不标准的厂商用（G8、STD1）。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub overflow_pattern: Option<String>,
    /// openai_compat 的思考参数和 reasoning_content 的写法（G8）；没写是 openai。anthropic 协议不看它。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub thinking_format: Option<ThinkingFormat>,
    /// openai_compat 发不发 stream_options.include_usage（G8）；没写是发。anthropic 协议不看它。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub stream_usage: Option<bool>,
    /// anthropic 协议：思考块的前缀对不上时怎么办（G8）；没写就不发。openai_compat 协议不看它。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub prefix_mismatch: Option<PrefixMismatch>,
}

/// 请求头的值（G8）：原文，或从秘密来源取。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(untagged)]
pub enum HeaderValue {
    /// 原文。
    Text(String),
    /// `{ env = "名字" }`。
    Secret(KeyRef),
}

/// 思考块回给厂商的范围（G8、D7）。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ThinkingReplay {
    /// 全部带回（D6：DeepSeek 带工具时要全部带回）。
    All,
    /// 只带最后一轮。
    LastTurn,
    /// 不带。
    None,
}

/// openai_compat 的思考参数写法（G8）。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ThinkingFormat {
    /// reasoning_effort。
    Openai,
    /// thinking{type} 加 reasoning_effort，回放 reasoning_content（D6）。
    Deepseek,
    /// 不发思考参数。
    None,
}

/// 思考块的前缀对不上时怎么办（G8；只有 anthropic 协议看）：原样发成 `thinking.block_binding.prefix_mismatch_behavior`。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum PrefixMismatch {
    /// `"drop_block"`：厂商丢掉对不上的思考块，请求照常成功。
    DropBlock,
    /// `"error"`：对不上就报错（测试用）。
    Error,
}

// ───────────────────────────── Env ─────────────────────────────

/// 执行环境接口（4.1、R14）：根目录、路径解析、起进程、读写文件。工具和扩展只经它碰文件和进程（RT6、D10）。
/// 七个方法都必须实现，没有默认实现：远程或沙箱的 Env 漏写一个就编不过，不会悄悄以进程自己的身份读写本机磁盘；
/// 要本机磁盘的行为，就包一个 agent-std 的 `LocalEnv` 转调。
#[async_trait]
pub trait Env: Send + Sync {
    /// 这个会话的根目录（3.3 `SessionStarted.root`）。
    fn root(&self) -> &Path;

    /// 返回规范路径；出了根目录就报错，除非是只读根且 `access = Read`（R14、G5）。
    fn resolve(&self, path: &str, access: Access) -> Result<PathBuf, EnvError>;

    /// 起一个进程，输出边跑边交给 `out`（按值传，R1；正常退出时不丢，满了就等），跑完返回状态；超时或取消时整组杀掉（STD2、D5），之后不再等接收方，接收方没就绪的输出只试送一次、送不进就丢。
    async fn exec(
        &self,
        spec: ExecSpec,
        out: OutputSink,
        cancel: CancelToken,
    ) -> Result<ExecStatus, EnvError>;

    /// 读文件，可只读一段（4.1）。`path` 是 `resolve` 解析过的路径。
    async fn read(&self, path: &Path, range: Option<Range<u64>>) -> Result<Vec<u8>, EnvError>;

    /// 写文件（4.1）。`path` 是 `resolve` 解析过的路径。缺的上级目录要建好：每个实现都照做
    /// （write 工具靠它建目录，Env 没有单独的建目录方法）。
    async fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), EnvError>;

    /// 查文件信息（4.1）。`path` 是 `resolve` 解析过的路径。
    async fn metadata(&self, path: &Path) -> Result<FileMeta, EnvError>;

    /// 列目录（4.1）。`path` 是 `resolve` 解析过的路径。
    async fn read_dir(&self, path: &Path) -> Result<Vec<DirEntry>, EnvError>;
}

/// 执行环境表的条目（5.2 执行环境表）：按根目录和只读根造一个 Env；造不出来会话就不开（R14、G5）。
pub type EnvFactory =
    Arc<dyn Fn(&Path, &[PathBuf]) -> Result<Arc<dyn Env>, EnvError> + Send + Sync>;

/// 起进程的参数（4.1 `exec`、STD2、G11、G13）。
#[derive(Debug)]
pub struct ExecSpec {
    /// 起什么：直接起一个程序，还是把一行命令交给这个环境的 shell（见 `ExecCommand`）。
    pub command: ExecCommand,
    /// 工作目录，相对根目录；`None` 是 Env 记住的目录（D12：`Shell` 命令跑完后记下的那个，还没记过就是根目录）；本地 Env 设了
    /// `program_dir` 时，`Program` 命令的 `None` 用 `program_dir`（`08-std-store-env.md#env-exec`）。
    pub cwd: Option<String>,
    /// 白名单之外还要传的环境变量名（G11 的 `pass_env`、第 8 节 MCP 服务逐个写明的变量）。
    pub pass_env: Vec<String>,
    /// 超时（毫秒）；没有就不限。
    pub timeout_ms: Option<u64>,
    /// 子进程的标准输入；没有就是空输入。发送端关掉就是关 stdin（D4 的关闭顺序）。
    pub stdin: Option<mpsc::Receiver<Vec<u8>>>,
}

/// `ExecSpec` 要起的东西（4.1 `exec`、STD2），封闭的两种。用哪个 shell、程序怎么找，只有 Env 自己知道：工具不自己写
/// “程序是 bash”，要跑 shell 命令就用 `Shell`。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ExecCommand {
    /// 直接起一个程序，不经 shell：参数原样交给程序，没有 shell 的展开和引号处理。`program` 由 Env 按自己的规矩找（本地环境
    /// 按 `PATH` 找，在 Windows 上再按 `PATHEXT` 补扩展名）。MCP 服务、技能脚本用这种。
    Program {
        /// 程序：名字或路径。
        program: String,
        /// 参数，按顺序原样交给程序。
        args: Vec<String>,
    },
    /// 把一行命令交给这个环境的 shell 去跑；用哪个 shell 是 Env 的事。bash 工具用这种。只有这种命令会改 Env 记住的目录
    /// （D12）：本地环境在命令跑完后取 shell 最后所在的目录，还在根目录里就记下，出了根目录就回到根目录；之后 `cwd` 为
    /// `None` 的 `Shell` 命令就在记下的目录里跑（`Program` 命令的 `None` 见 `ExecSpec.cwd`）。
    Shell {
        /// 一行命令，原样交给 shell。
        command: String,
    },
}

/// 一段进程输出来自哪一路（4.1 `exec`）：`OutputSink::output` 和 `OutputReceiver::recv` 用。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum OutputStream {
    /// 标准输出。
    Stdout,
    /// 标准错误。
    Stderr,
}

/// 进程跑完的状态（4.1 `exec`、G14）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ExecStatus {
    /// 退出码；被信号杀掉时没有。
    pub code: Option<i32>,
    /// 是否因超时被杀。
    pub timed_out: bool,
    /// 是否因取消被杀。
    pub cancelled: bool,
    /// 采集到的输出，按到达顺序，采集时就封顶（G14）。
    pub output: Captured,
}

/// 封顶的输出（G14）：留头留尾，带总字节数。
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Captured {
    /// 开头一段。
    pub head: Vec<u8>,
    /// 结尾一段；总量没超上限时为空。
    pub tail: Vec<u8>,
    /// 总字节数。
    pub total_bytes: u64,
}

/// 文件信息（4.1 `metadata`、G14）。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct FileMeta {
    /// 种类；read 不读非普通文件（G14）。
    pub kind: FileKind,
    /// 字节数。
    pub len: u64,
}

/// 文件的种类（G14）。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum FileKind {
    /// 普通文件。
    File,
    /// 目录。
    Dir,
    /// 符号链接。
    Symlink,
    /// 别的（设备、管道、套接字）。
    Other,
}

/// 目录里的一项（4.1 `read_dir`）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct DirEntry {
    /// 名字。
    pub name: String,
    /// 种类。
    pub kind: FileKind,
}

/// Env 的错误（R14、G5、G14）。
///
/// 给模型看的文字只有这一个出处：它的 `Display`（每个变体一句，原文见 `fmt`），别处不许另写。闸门、工具都用它；要补上下文
/// 就写成 `<上下文>: <e>`。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum EnvError {
    /// 出了根目录（R14）。
    OutsideRoot {
        /// 原样的路径。
        path: String,
    },
    /// 只读根上要写（G5）。
    ReadOnly {
        /// 原样的路径。
        path: String,
    },
    /// 不存在。
    NotFound {
        /// 原样的路径。
        path: String,
    },
    /// 起不来（R14：指定的 Env 起不来，会话就不开）。
    Unavailable {
        /// 原因。
        message: String,
    },
    /// 进程起不来。
    Spawn {
        /// 原因。
        message: String,
    },
    /// 读写出错。
    Io {
        /// 原因。
        message: String,
    },
}

impl core::fmt::Display for EnvError {
    /// 给模型看的一句（英文，测试逐字比）：
    /// - `OutsideRoot{path}` → `path is outside the allowed roots: <path>`
    /// - `ReadOnly{path}` → `path is in a read-only root: <path>`
    /// - `NotFound{path}` → `path not found: <path>`
    /// - `Unavailable{message}` → `the environment is unavailable: <message>`
    /// - `Spawn{message}` → `could not start a process: <message>`
    /// - `Io{message}` → `i/o error: <message>`
    fn fmt(&self, f: &mut core::fmt::Formatter<'_>) -> core::fmt::Result {
        match self {
            EnvError::OutsideRoot { path } => {
                write!(f, "path is outside the allowed roots: {path}")
            }
            EnvError::ReadOnly { path } => write!(f, "path is in a read-only root: {path}"),
            EnvError::NotFound { path } => write!(f, "path not found: {path}"),
            EnvError::Unavailable { message } => {
                write!(f, "the environment is unavailable: {message}")
            }
            EnvError::Spawn { message } => write!(f, "could not start a process: {message}"),
            EnvError::Io { message } => write!(f, "i/o error: {message}"),
        }
    }
}

// ───────────────────────────── Store ─────────────────────────────

/// 存储接口（4.1、R13、STD3）：一个会话一个写入者；整批要么都在要么都不在；内容块按会话放（D1）。
///
/// 每个带会话编号的方法（`create`、`lock`、`append`、`read`、`put_blob`、`get_blob`）先查编号格式，再查会话在不在：
/// 编号格式一律调本包的 `is_session_id` 查（G12：`[a-z0-9][a-z0-9_-]{0,63}`，且不是 Windows 的保留设备名），不合是
/// `BadSessionId{id}`；会话没建过是 `NotFound{id}`（`create` 反过来：已经有了是 `Exists{id}`）。各方法文档写的规矩，和 Store 一致性测试套件（testkit 的 `run_store_suite`）查的逐条对得上。
#[async_trait]
pub trait Store: Send + Sync {
    /// 新建一个空会话（G12 查编号）：已经有了是 `Exists{id}`；建好的会话 `read(id, 1)` 是空列表。
    async fn create(&self, id: &SessionId) -> Result<(), StoreError>;

    /// 拿写锁：一个会话一个写入者；别的进程占着就是 `Locked`（RT11、N13）。同时有两个调用方 `lock` 同一个会话，恰好一个拿到，
    /// 另一个是 `Locked{id}`。拿着 `WriterLock` 才能 `append`；丢掉就放锁，之后能再拿到。
    async fn lock(&self, id: &SessionId) -> Result<WriterLock, StoreError>;

    /// 追加一批（R13）：`expected` 是日志里最后一条的 seq（空日志是 0），要求 `batch[0].seq == expected + 1` 且连续；
    /// 不是的话是 `Conflict{expected, actual: 日志里最后一条的 seq}`，日志一条不多。空的 `batch`：`expected` 对就什么都不做、
    /// 返回 `Ok`；`expected` 不对是 `Conflict{expected, actual}`。事件原样存，不查 `v`（版本在 `read` 查，S6）。
    /// 调用方必须拿着这个会话的 `WriterLock`；没拿着就调，行为不保证（编号格式、会话在不在照样先查，见上）。
    async fn append(
        &self,
        id: &SessionId,
        expected: Seq,
        batch: &[Event],
    ) -> Result<(), StoreError>;

    /// 读 `seq >= from` 的事件，原样、按 seq 升序（`from` 是 0 或 1 都是从头读，比最后一条大是空列表）；读到的事件里有 `v`
    /// 比本程序的 `LOG_VERSION` 新的，报 `UnsupportedLogVersion{v}`（S6）。
    async fn read(&self, id: &SessionId, from: Seq) -> Result<Vec<Event>, StoreError>;

    /// 列出会话（4.1、4.2 `list`，`openagent sessions`）：每个有事件的会话一条，`id`、`started_at_ms`、`root` 取自它的第一条事件；
    /// 还没有事件的会话不列；按 `(started_at_ms, id)` 升序。有会话的第一条事件不是 `SessionStarted`，报 `Corrupt`。
    async fn list(&self) -> Result<Vec<SessionMeta>, StoreError>;

    /// 存一个内容块；先写内容块，后写引用它的事件（D1、RT9）。返回的引用：`hash` 是内容的 sha256（64 位小写十六进制），
    /// `len` 是字节数，`media_type` 取自 `meta`；同一个会话存两次一样的内容，两次返回的引用相同。
    ///
    /// 两个上限都由 Store 把关（D1、SEC12），数值在造 Store 时给（`[limits] blob_max_bytes`、`blob_session_max_bytes`）。
    /// 按这个顺序查，第一个不过的就是结果，什么都不存：
    /// 1. 编号格式：`BadSessionId{id}`。
    /// 2. 会话在不在：`NotFound{id}`。
    /// 3. 单块上限：`bytes` 比它长是 `BlobTooLarge{limit}`。
    /// 4. 总量上限：这块存进去会让这个会话的内容块总量超过它，是 `BlobQuota{limit}`；这个会话已经存过一样的内容，不再占量。
    async fn put_blob(
        &self,
        id: &SessionId,
        bytes: &[u8],
        meta: BlobMeta,
    ) -> Result<BlobRef, StoreError>;

    /// 读一个内容块（D1），只看 `r.hash`：hash 不是 64 位小写十六进制是 `BadBlobHash{hash}`（G12）；会话不存在是 `NotFound{id}`；
    /// 会话在而这块不在（这个会话没存过，别的会话存的也算没存过）或 sha256 对不上，读成 `Ok(Gone(NotKept))`。
    /// `range` 是字节偏移、左闭右开：超出末尾的部分不读；起点不小于终点或不小于长度，读出空内容；`None` 是整块。
    async fn get_blob(
        &self,
        id: &SessionId,
        r: &BlobRef,
        range: Option<Range<u64>>,
    ) -> Result<BlobRead, StoreError>;
}

/// 写锁（4.1 `lock`、RT11）：拿着它才是这个会话唯一的写入者，丢掉就放锁。
pub struct WriterLock {
    #[allow(dead_code, reason = "只为持有：丢掉时放锁")]
    guard: Box<dyn Any + Send + Sync>,
}

impl WriterLock {
    /// 由 Store 的实现把自己的锁包进来（4.1 `lock`）：`guard` 被丢掉时放锁。
    pub fn new(guard: Box<dyn Any + Send + Sync>) -> WriterLock {
        WriterLock { guard }
    }
}

/// 一个会话的概要（4.1 `list`、4.2 `list`）：三项都取自这个会话的第一条事件 `SessionStarted`。
#[derive(Debug, Clone, PartialEq, Eq)]
#[non_exhaustive]
pub struct SessionMeta {
    /// 会话编号（`SessionStarted.session`）。
    pub id: SessionId,
    /// 开始时间（毫秒，第一条事件的 `at_ms`）。
    pub started_at_ms: u64,
    /// 会话的工作目录（`SessionStarted.root`）。
    pub root: String,
}

impl SessionMeta {
    /// 从会话的第一条事件取概要；它不是 `SessionStarted` 就给 `None`（Store 实现按日志损坏处理）。
    pub fn from_first_event(event: &Event) -> Option<SessionMeta> {
        match &event.body {
            EventBody::SessionStarted { session, root, .. } => Some(SessionMeta {
                id: session.clone(),
                started_at_ms: event.at_ms,
                root: root.clone(),
            }),
            _ => None,
        }
    }
}

/// 存内容块时给的信息（4.1 `put_blob`）；内容块上不带标签（D1）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct BlobMeta {
    /// 媒体类型。
    pub media_type: String,
}

/// 读内容块的结果（4.1 `get_blob`、D1）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum BlobRead {
    /// 内容。
    Bytes(Vec<u8>),
    /// 已经不在，只留原因。
    Gone(GoneReason),
}

/// Store 的错误（R13、S6、G12、D1、RT11）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum StoreError {
    /// 没有这个会话。
    NotFound {
        /// 会话编号。
        id: SessionId,
    },
    /// 已经有这个会话。
    Exists {
        /// 会话编号。
        id: SessionId,
    },
    /// 会话被别的进程占着（RT11，命令行退出码 7）。
    Locked {
        /// 会话编号。
        id: SessionId,
    },
    /// 序号对不上（R13）。
    Conflict {
        /// 调用方以为的最后一条 seq。
        expected: Seq,
        /// 日志里实际的最后一条 seq。
        actual: Seq,
    },
    /// 日志中间有坏行，不开（STD3）。
    Corrupt {
        /// 原因。
        message: String,
    },
    /// 日志版本比程序新（S6，命令行退出码 1）。
    UnsupportedLogVersion {
        /// 日志里的版本。
        v: u16,
    },
    /// 会话编号不合格式（G12）：`is_session_id` 说不行的，即不匹配 `[a-z0-9][a-z0-9_-]{0,63}`（只许小写字母、数字、`_`、`-`，
    /// 1 到 64 个字符，第一个是字母或数字），或者是 Windows 的保留设备名。各 Store 实现都调 `is_session_id` 查，不自己写。
    BadSessionId {
        /// 原样的编号。
        id: String,
    },
    /// 内容块的 hash 不是 64 位小写十六进制（G12）。
    BadBlobHash {
        /// 原样的 hash。
        hash: String,
    },
    /// 单个内容块超了单块上限（D1、SEC12）：`put_blob` 什么都不存。
    BlobTooLarge {
        /// 单块上限（字节）。
        limit: u64,
    },
    /// 这个会话的内容块总量超了上限（D1、SEC12）：`put_blob` 什么都不存。
    BlobQuota {
        /// 上限（字节）。
        limit: u64,
    },
    /// 读写出错。
    Io {
        /// 原因。
        message: String,
    },
}

// ───────────────────────────── Tool ─────────────────────────────

/// 工具接口（4.1、R2）：`spec`、纯函数 `inspect`、`run`。没有 `attempt` 参数，没有 `cancel` 方法（R2）。
#[async_trait]
pub trait Tool: Send + Sync {
    /// 名字、说明、参数的 JSON Schema、annotations（4.1）。
    fn spec(&self) -> ToolSpec;

    /// 纯函数：报这次调用的事实；`Err` = 参数不合法，闸门答 `Invalid`（R11、RT12）。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String>;

    /// 执行；要报用量用 `ctx.add_usage`，任何结果都能带（R2）。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome;
}

/// 工具说明（4.1 `spec`）：装配时写进装配记录（4.4）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ToolSpec {
    /// 工具名；进程带来的是 `<服务名>__<工具名>`（5.3 规矩 2）。
    pub name: String,
    /// 给模型看的说明。
    pub description: String,
    /// 参数的 JSON Schema。
    pub parameters: Json,
    /// 标注（第 10 节“字段”一行）；MCP 服务器给的标注只进 `summary`（G13）。
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub annotations: Option<Json>,
}

// ───────────────────────────── Extension ─────────────────────────────

/// 扩展接口（4.1、R5、R6）：装配时交工具和提示词，加 4 个钩子点。五个方法都有默认实现（R5）。
///
/// 钩子“出错”（R7、RT3）：钩子返回 `Err`、这次调用 panic、超时，三种一律照 R7 的表处理（见 `ExtError`）。
/// 有意的失败（例如规则读不了、遮盖做不了）返回 `Err`，不要 panic：运行时接得住 panic，但它照样经进程的 panic hook 打出来。
#[async_trait]
pub trait Extension: Send + Sync {
    /// 扩展名，和名字表里的名字一致（5.3）。
    fn name(&self) -> &str;

    /// 装配时交出工具和系统提示词的一段（4.4）；默认什么都不交（R5）。
    async fn assemble(&self, ctx: &AssembleCtx) -> Result<Assembly, ExtError> {
        let _ = ctx;
        Ok(Assembly::default())
    }

    /// 钩子 1：每轮注入，落成 `Inbound(origin=Extension)`（4.5 第 3 步）；默认不注入（R5）。
    async fn before_model(&self, ctx: &HookCtx) -> Result<Vec<InboundDraft>, ExtError> {
        let _ = ctx;
        Ok(Vec::new())
    }

    /// 钩子 2：闸门，答 `Allow | Ask | Deny`，必须能被重复调用（W、R6）；出错算 `Deny`（R7）；默认放行（R5）。
    async fn before_tool(&self, ctx: &HookCtx, call: &CallView) -> Result<Verdict, ExtError> {
        let _ = (ctx, call);
        Ok(Verdict::Allow {
            reason: String::new(),
        })
    }

    /// 钩子 3：落盘前只能删或遮（R8、RT2）；出错照 R7 处理；默认原样返回（R5）。
    async fn before_persist(
        &self,
        ctx: &HookCtx,
        src: ContentSource,
        content: Vec<Block>,
    ) -> Result<Vec<Block>, ExtError> {
        let _ = (ctx, src);
        Ok(content)
    }

    /// 钩子 4：落盘后只看（4.3）；出错记一条 `Custom{owner="runtime", kind="hook_failed"}`，忽略（R7）；默认什么都不做（R5）。
    async fn on_event(&self, ctx: &HookCtx, event: &Event) -> Result<(), ExtError> {
        let _ = (ctx, event);
        Ok(())
    }
}

/// 一个扩展装配时交出的东西（4.4、R16、R18）。
#[derive(Clone, Default)]
pub struct Assembly {
    /// 交出的工具（MCP 的工具每次装配重新取，R18）。
    pub tools: Vec<Arc<dyn Tool>>,
    /// 系统提示词的一段。
    pub prompt: Option<String>,
    /// 声明会遮盖内容；任何一个扩展为 true，运行时就不发工具输出的 `Progress`（R16）。
    pub redacts: bool,
    /// 装配时记下的警告（`05-runtime-driver.md#assemble`），按扩展顺序；不落盘，订阅时补发。
    pub warnings: Vec<String>,
}

/// 钩子 2 的结论（4.1、R6、RT4）：多个扩展取最严，`Deny > Ask > Allow`。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Verdict {
    /// 放行。
    Allow {
        /// 理由，进 `ToolStarted.grant.reason`。
        reason: String,
    },
    /// 要人工批准。
    Ask {
        /// 为什么要问。
        reason: String,
    },
    /// 拒绝。
    Deny {
        /// 拒绝理由。
        reason: String,
    },
}

/// 钩子 2 看到的一次调用（4.1、W、R11）。扩展不能改参数（R6）。不带“是否已批准”：批准过的调用答 `Ask` 怎么算由闸门执行器管（R11）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CallView {
    /// 调用编号。
    pub call: CallId,
    /// 工具名。
    pub name: String,
    /// 有效参数：这一批里最新的 `edited_args`，没有就是原参数（R11）。
    pub args: Json,
    /// 工具 `inspect` 报的事实。
    pub info: CallInfo,
}

/// 钩子 3 处理的内容从哪来（RT2：`Inbound` 和 `ToolResult`）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ContentSource {
    /// 进来的一条消息（`send` 或钩子 1 的注入）。
    Inbound {
        /// 是谁说的。
        origin: Origin,
    },
    /// 一个工具的输出。
    ToolResult {
        /// 哪个调用。
        call: CallId,
        /// 工具名。
        name: String,
    },
}

/// 扩展出错（R7）：钩子返回的 `Err`。钩子“出错”指返回 `Err`、这次调用 panic、超时三种，运行时一律照 R7 处理：
/// 钩子 1 → `PrepareFailed`；钩子 2 → 算 `Deny`；钩子 3 在工具输出上 → 这次调用记 `ToolResult{Error, "output withheld"}`，
/// 在 `send` 上 → 这次 `send` 失败、什么都不落；钩子 4 → 记 `Custom{owner="runtime", kind="hook_failed"}`，然后照常往下走。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ExtError {
    /// 原因。
    pub message: String,
}

// ───────────────────────────── Compactor ─────────────────────────────

/// 压缩器接口（4.1、R21、STD6）：只在调模型前跑；`force` 在 ctx 里。
#[async_trait]
pub trait Compactor: Send + Sync {
    /// 判断要不要压、压到哪；`upto` 必须是 `ctx.cuts` 里的一个，`cuts` 为空必须返回不压（R21）。
    async fn maybe_compact(
        &self,
        ctx: &CompactCtx,
    ) -> Result<Option<CompactionDraft>, CompactError>;
}

/// 压缩结果（对应内核输入 `Prepared` 的 `compaction` 和 `usage`，3.4、T2）；摘要上的标签 Phase 1–2 恒为空（STD6）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CompactionDraft {
    /// 摘要概括到哪条 seq（含），必须在 `cuts` 里（R21、I11）。
    pub upto: Seq,
    /// 摘要内容。
    pub summary: Vec<Block>,
    /// 压缩花的用量。
    pub usage: Option<Usage>,
}

/// 压缩器出错（R7：→ `PrepareFailed`）。出错之前已经花掉的用量放在 `usage` 里，运行时把它放进 `PrepareFailed.usage`（I14）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct CompactError {
    /// 原因。
    pub message: String,
    /// 出错之前已经花掉的用量（例如摘要调用失败了，但模型报了用量）；没花就是 `None`。
    pub usage: Option<Usage>,
}

// ───────────────────────────── 上下文 ─────────────────────────────

/// 工具的上下文（R3、RT6）：公开字段只有这一份清单。按值传（R1）。
#[derive(Clone)]
#[non_exhaustive]
pub struct ToolCtx {
    /// 会话编号。
    pub session: SessionId,
    /// 调用编号。
    pub call: CallId,
    /// 执行环境：工具只经它碰文件和进程（RT6、D10）。
    pub env: Arc<dyn Env>,
    /// 本会话的内容块口（D1）：read 工具读 `blob:<hash>` 用 `get`；产生图片或别的二进制的工具先 `put`，再在结果里引用（见 `Blobs`）。
    pub blobs: Blobs,
    /// 取消信号（R3）。
    pub cancel: CancelToken,
    /// 进度出口：工具的输出片段（R16）。
    pub progress: ProgressSink,
    /// 发 `CustomEmit`；`owner` 由运行时填（N29、SEC3）。
    pub emit: Emitter,
    /// 运行时句柄：只有 start、open、send、continue_、cancel、subscribe、status（R3）。
    pub rt: RuntimeHandle,
    /// `add_usage` 加总的用量，没报过是 `None`（R2）；克隆的 `ToolCtx` 共用同一份。不公开：工具只经 `add_usage` 写。
    pub(crate) usage: Arc<Mutex<Option<Usage>>>,
}

/// 钩子的上下文（R4、RT5）：会话编号、只读状态、env。没有运行时句柄。
#[derive(Clone)]
#[non_exhaustive]
pub struct HookCtx {
    /// 会话编号。
    pub session: SessionId,
    /// 只读的内核状态。
    pub state: Arc<State>,
    /// 执行环境。
    pub env: Arc<dyn Env>,
}

/// 装配的上下文（4.4、R17）：没有运行时句柄。
#[derive(Clone)]
#[non_exhaustive]
pub struct AssembleCtx {
    /// 会话编号。
    pub session: SessionId,
    /// 这个扩展自己在配置里的那张表 `[ext.<名字>]`，原样（R17、5.5）；没写是 `Json::Null`。
    pub config: Json,
    /// 执行环境：读说明文件、扫 skills、起 MCP 服务都经它（STD5、G13）。
    pub env: Arc<dyn Env>,
    /// 这个会话的只读根：和建 `env` 时交给 `EnvFactory` 的那一份相同（`start` 的 `SessionConfig.ro_roots`、
    /// `open` 的 `Overrides.ro_roots`，原样）。要再开同一个根目录的子会话的扩展，把它原样传给子会话（G5）。
    pub ro_roots: Vec<PathBuf>,
    /// 这个扩展自己以前落过的 `Custom` 事件，按序号排；新会话是空的（R17）。
    pub own_events: Vec<Event>,
}

/// 压缩器的上下文（R21）。
#[derive(Clone)]
#[non_exhaustive]
pub struct CompactCtx {
    /// 会话编号。
    pub session: SessionId,
    /// 内核在 `Prepare` 里给的合法切点，升序（R21）。
    pub cuts: Vec<Seq>,
    /// 是否强制压缩（R21、T4）。
    pub force: bool,
    /// 当前视图（4.5 第 4 步之后）。
    pub view: Vec<ModelMessage>,
    /// 最近一次用量：已用量和窗口大小（R1-8）。
    pub usage: Option<Usage>,
    /// 调模型的口：summary 压缩器用它调 `[roles] small`（STD6、D12）；不带工具，密钥、取消、条目查找都在里面做。
    pub model: ModelCaller,
}
```

六个接口共同的规矩：
1. 全部 `Send + Sync`，用 `async-trait`；参数里没有生命周期参数（R1）。
2. 运行时调外来代码只经 `agent_runtime::guarded(call, limit)`：`Provider::stream`、`Tool::inspect`、`Tool::run`、`Extension` 的 `assemble` 和四个钩子、`Compactor::maybe_compact`。panic 被接住，按 `05-runtime-driver.md#once` 的表换成结果。`Store`、`Env` 的调用不包。
3. 实现里不许 `std::process::exit`，不许改进程的环境变量和当前目录。
4. 实现里每个 `.await` 都要经得起被丢掉：超时和中止就是丢掉这次调用的 future。

### 1.1 Provider {#provider}

源码：{#interfaces} 展开的 `traits.rs` 里的 `Provider`、`ModelRequest`、`ModelMessage`、`ModelDelta`、`ModelResponse`、`ModelError`、`Effort`、`ToolSpec`、`ModelEntry`、`Caps`、`Compat`、`ThinkingFormat`、`PrefixMismatch`、`Timeouts`、`Price`、`PriceAbove`、`KeyRef`。

`stream(req, cancel) -> Result<ModelResponse, ModelError>`

- 什么时候调：`CallModel` 执行器每次调一次（`05-runtime-driver.md#model`）。压缩器经 `CompactCtx.model` 也会调到它（不带工具，增量丢掉，见 `05-runtime-driver.md#links`）。
- `req` 的字段：

| 字段 | 含义 |
|---|---|
| `sink` | 增量出口。文字增量交 `ModelDelta::Text{text}`，思考增量交 `ModelDelta::Thinking{text}`，要重试前交 `ModelDelta::Retry{attempt, class, delay_ms}`。`delta` 不阻塞、可丢 |
| `model` | 模型条目名（名字表里的键），不是厂商的模型 id |
| `entry` | 这个条目的内容：厂商 id 在 `entry.id`，接口地址 `entry.base_url`，密钥引用 `entry.key`，能力 `entry.caps`，怪癖 `entry.compat`，原样带给厂商的参数 `entry.options` |
| `models` | 全部模型条目：`served_by` 和请求的条目不同时按它找价格，找不到用 `entry` 的价格（R12） |
| `secrets` | 取密钥只在这里：`secrets.get(&entry.key)` |
| `effort` | 思考强度 `off`、`low`、`medium`、`high`；`None` 表示会话没指定（`Names.effort` 为空）。按 `entry.compat` 换成这一家的参数（RT1b） |
| `system` | 系统提示词，一次装配内不变 |
| `tools` | 工具说明，按名字排序；经 `CompactCtx.model` 调时为空 |
| `messages` | 历史：内核视图截到 `CallModel.upto`。`Ref`、`Gone` 已换成文字，非 `Ok` 的工具结果最前面已加固定的一行（`05-runtime-driver.md#model` 第 3 步）。`Image` 块原样 |
| `images` | `BTreeMap<String, Arc<Vec<u8>>>`：图片的字节，键是内容块的 hash。运行时在调 `stream` 之前填好（`CallModel` 执行器和 `CompactCtx.model` 用同一个函数 `load_images`，`05-runtime-driver.md#model`）：`entry.caps.images` 为真时，`messages` 里每个 `Image{blob}` 经 `Blobs` 读出字节（一次调模型只读一遍日志）放进去，读不到的不放；为假是空表。Provider 只看这张表、不读存储；表里没有这个 hash 的图片换成一行占位文字，不让调用失败（`07-std-providers.md#images`） |

- `cancel`：取消信号。被取消时可以返回已经得到的回答，也可以返回 `class = Cancelled` 的错误；两种都因 epoch 作废，带的用量照记（R10）。
- 返回 `Ok(ModelResponse{content, stop, served_by, usage})`：
  - `content` 是助手消息的块：`Text`、`Thinking`、`ToolCall`、`Opaque`。工具调用的 `id` 随便填，内核按 `c<seq>_<序号>` 重新编号。
  - `ToolCall.args` 是解析好的 JSON；厂商给的参数不是合法 JSON 时原文放 `raw`（闸门见 `raw` 有值就答 `Invalid`，不看 `args`）。
  - `served_by` 是厂商实际回报的模型名；`usage` 必须给，厂商没给就全填 0，`model` 填条目名。
- 返回 `Err(ModelError{class, message, usage})`：`class` 是封闭的 `FailClass`；`message` 是一句英文；`usage` 是出错前已经花掉的，没有是 `None`。
- 不许做：写日志、调钩子、读写文件、起进程、改 `messages`；在任何文字（`message`、`served_by`、`Opaque.data`）里带密钥或请求头。
- 超时：运行时不给 `stream` 设超时。网络超时、重试、退避都由 Provider 自己做（`07-std-providers.md`）。
- 取消：`cancel` 触发后运行时最多再等 `abort_grace_ms`（默认 2000 毫秒）；还没返回就丢掉这次调用，回 `ModelFailed{class: Cancelled, message: "cancelled", usage: None}`。
- panic：回 `ModelFailed{class: Invalid, message: "the provider panicked: <panic 文字>", usage: None}`。

`entry` 里几个只有 Provider 看的字段（运行时原样传，不解释）：
- `entry.timeouts`（`Timeouts{connect_ms, headers_ms, idle_ms}`，毫秒）：建连接、等响应头、流里两次收到字节之间的空闲三个超时；不写的键取默认值 5000、600000、300000，`0` 表示不设上限。怎么用见 `07-std-providers.md#timeouts`。
- `entry.compat.thinking_format`（`openai`、`deepseek`、`none`，不写是 `openai`）：只有 `openai_compat` 看，管思考参数怎么发、`reasoning_content` 回不回；anthropic 协议不看。见 `07-std-providers.md#compat`。
- `entry.compat.stream_usage`（布尔，不写是 `true`）：只有 `openai_compat` 看，管发不发 `"stream_options": {"include_usage": true}`；anthropic 协议不看。见 `07-std-providers.md#compat`。
- `entry.compat.prefix_mismatch`（`Option<PrefixMismatch>`：`drop_block` 或 `error`，不写是 `None`）：只有 anthropic 协议看，细节见 `07-std-providers.md#thinking-prefix`；`openai_compat` 不看。
- `entry.price.above`（`Option<PriceAbove>`）：提示超过门槛时改用的那一档单价；一次调用的提示 token（`input_tokens + cache_read + cache_write`）大于 `above.prompt_tokens` 时，这一次调用的四项都按这一档算，没有就一直用 `price` 的四项。算法见 `07-std-providers.md#usage`。

### 1.2 Env {#env}

源码：{#interfaces} 展开的 `traits.rs` 里的 `Env`、`EnvFactory`、`ExecSpec`、`ExecCommand`、`ExecStatus`、`OutputStream`、`FileMeta`、`FileKind`、`DirEntry`、`EnvError`。本地实现在 `agent-std`（`08-std-store-env.md`）；本节写接口的约定。七个方法都必须实现，没有默认实现。

| 方法 | 谁调、什么时候 | 参数 | 返回 |
|---|---|---|---|
| `root()` | 运行时开会话时取一次，写进 `SessionStarted.root`；工具和扩展随时可调 | 无 | 会话根目录（规范路径） |
| `resolve(path, access)` | 闸门对 `CallInfo.paths` 每一项按顺序调（`05-runtime-driver.md#gate` 第 3 步）；工具在动手前调 | `path` 是工具报的原文；`access` 是 `Read` 或 `Write` | 规范路径；出了根目录 `OutsideRoot{path}`，在只读根里要写 `ReadOnly{path}`；错误里的 `path` 是传进来的原文 |
| `exec(spec, out, cancel)` | 工具（bash）和 MCP 扩展起进程 | `spec.command` 是 `Program{program, args}` 或 `Shell{command}`；`out` 按段交输出，满了就等；`cancel` 触发时整组杀掉 | 进程结束的状态；起不来 `Spawn{message}` |
| `read(path, range)` | 工具 | `path` 是 `resolve` 过的；`range` 是字节偏移，左闭右开 | 文件内容 |
| `write(path, bytes)` | 工具 | `path` 是 `resolve` 过的 | `Ok(())`；整份覆盖，不存在就新建；缺的上级目录要建好（每个实现都一样） |
| `metadata(path)` | 工具 | `path` 是 `resolve` 过的 | `FileMeta{kind, len}`，不跟符号链接 |
| `read_dir(path)` | 工具、扩展 | `path` 是 `resolve` 过的 | 目录里的项，按名字排序 |

- 不许做：越过 `resolve` 直接碰根目录外的东西；在 `exec` 里继承调用方进程的全部环境变量（白名单见 `08-std-store-env.md#env-exec`）。
- 超时：`exec` 用 `spec.timeout_ms`，到点整组杀掉；别的方法运行时不设超时。
- 取消：只有 `exec` 收取消信号；别的方法被丢掉 future 即停。

七个方法都必须实现：`Env` 没有默认实现。理由：默认实现以进程自己的身份读写本机磁盘。远程或沙箱的 Env 少重写一个方法也编得过，然后悄悄读写宿主的盘。改成必须实现，漏写就编不过。要本地行为的 Env 自己包一个 `LocalEnv` 转调。

本地 Env 的四个文件方法（`read`、`write`、`metadata`、`read_dir`）的步骤和错误换算在 `08-std-store-env.md#env-files`。

`EnvError` 给模型看的文字：`EnvError` 的 `Display`（`traits.rs` 里的真代码）给出六句，是唯一出处：`OutsideRoot{path}` → `path is outside the allowed roots: <path>`；`ReadOnly{path}` → `path is in a read-only root: <path>`；`NotFound{path}` → `path not found: <path>`；`Unavailable{message}` → `the environment is unavailable: <message>`；`Spawn{message}` → `could not start a process: <message>`；`Io{message}` → `i/o error: <message>`。闸门写 `e.to_string()`（`05-runtime-driver.md#gate` 第 3.3 步）；工具要把 `EnvError` 给模型看也用 `e.to_string()`，要补上下文写成 `<上下文>: <e>`；别处不许另写一套。

### 1.3 Store {#store}

源码：{#interfaces} 展开的 `traits.rs` 里的 `Store`、`WriterLock`、`SessionMeta`、`BlobMeta`、`BlobRead`、`StoreError`。每个方法的细则（编号格式先查、空批次、`list` 的顺序、两个内容块上限的检查顺序、`get_blob` 的两种缺失）以 `traits.rs` 里各方法的文档注释为准，本节只写运行时怎么用。

| 方法 | 运行时什么时候调 | 运行时拿到错误怎么办 |
|---|---|---|
| `create(id)` | `start` 第 12 步（`05-runtime-driver.md#assemble`） | `Exists` 先不报错，`start` 拿到锁后用 `read(id, 1)` 查：空会话（上次 `start` 中途崩了）当新会话接着开，不空返回 `Store(Exists{id})`；别的错 `start` 返回 `Store(e)` |
| `lock(id)` | `start` 第 13.1 步、`open` 第 4 步；拿到的 `WriterLock` 由驱动任务拿着，驱动退出时丢掉 | 返回 `Store(e)`（别的进程占着是 `Locked`） |
| `append(id, expected, batch)` | 驱动循环每个被接受、带事件的输入一次；`expected` 是当前状态的 `last_seq` | 驱动循环停掉这个会话（`05-runtime-driver.md#driver` 第 8 步） |
| `read(id, 1)` | `open` 第 5 步，读整份日志；`start` 第 13.2 步（`create` 报了 `Exists` 时查是不是空会话） | 返回 `Store(e)`（`start` 先放锁） |
| `list()` | `Runtime::list` | 返回 `Store(e)` |
| `put_blob(id, bytes, meta)` | 内容入口存被截断的全文（`05-runtime-driver.md#ingest`）；装配存系统提示词和工具说明；工具经 `Blobs::put` | 见各处 |
| `get_blob(id, r, range)` | 只经 `Blobs` 调（`get`、`get_ref`）：工具读内容块；模型调用前读图片的字节（`load_images`，`05-runtime-driver.md#model`） | 工具：结果原样交给工具；`load_images`：出错和 `Gone` 都当读不到，这张图不放进 `images` |

- 不许做：运行时不包 `guarded` 调 Store（Store panic 就是驱动任务 panic，`05-runtime-driver.md#driver` 第 13 步）；没拿 `WriterLock` 不调 `append`（没拿锁就调，行为不保证；文件实现的做法是拒绝（`Locked`），内存替身照常追加）。
- 超时和取消：运行时不设；Store 的方法要快。

### 1.4 Tool {#tool}

源码：{#interfaces} 展开的 `traits.rs` 里的 `Tool`、`ToolSpec`、`ToolCtx`；内核的 `CallInfo`、`ToolOutcome`。

`spec() -> ToolSpec`
- 什么时候调：装配时（写装配记录、拼系统提示词的工具一节），每次 `CallModel`（组 `req.tools`）。
- 返回：`name` 必须等于它在名字表或扩展装配里的名字；`description` 给模型看；`parameters` 是 JSON Schema；`annotations` 原样带给厂商。
- 不许做：每次返回不一样的东西；做 IO。

`inspect(args) -> Result<CallInfo, String>`
- 什么时候调：闸门每次过这个调用都调（含批准后改了参数再过）；可能被调多次。
- 参数：`args` 是有效参数（批准人改过的就是改后的）。
- 返回 `Ok(CallInfo)`：
  - `concurrency`：`Shared`、`Keyed{key}`、`Exclusive`。`key` 写成某个 `paths[i].path` 的原文时，闸门把它换成那个路径规范化之后的小写文字。
  - `effect`：这次调用的副作用类别。
  - `paths`：要碰的路径原文和读写方式，闸门逐个 `Env::resolve` 换成规范路径。
  - `summary`：一句给人看的话，批准时显示。
- 返回 `Err(文字)`：参数不合法，闸门答 `Invalid{error: 文字}`。
- 不许做：IO、等待、记状态（必须是纯函数）。
- 超时：无。panic → 闸门答 `Invalid{error: "the tool panicked while checking the arguments: <panic 文字>"}`。

`run(ctx, args) -> ToolOutcome`
- 什么时候调：`Exec` 执行器每个调用一次。
- 参数：`ctx` 见 {#ctx} 的 `ToolCtx`；`args` 是有效参数。
- 返回：`Ok{content, labels}`、`Error{content}`（工具自己判断失败，例如文件不存在）、`Unknown{note}`（做了一半、结果不明）。图片和别的二进制先 `ctx.blobs.put`，再在 `content` 里放 `Image{blob}` 或 `Ref{blob, preview}`；`put` 报 `BlobTooLarge`、`BlobQuota` 时返回 `Error`，写明原因。
- 不许做：直接碰文件系统、起进程（只经 `ctx.env`）；`run` 返回之后还留着 `ctx` 的克隆（驱动收尾时等不到它放手）；自己截断输出（运行时统一截断）。
- 超时：运行时不设；工具自己的超时（例如 bash 的 `timeout_ms`）自己管，到点返回 `Error` 或 `Unknown`。
- 取消：`ctx.cancel` 触发后尽快返回。运行时最多再等 `abort_grace_ms`（默认 2000 毫秒），还没回就丢掉它，记 `Unknown{note: "the tool did not stop within <n> ms after it was cancelled"}`，`<n>` 是 `abort_grace_ms` 的十进制。
- panic：记 `Unknown{note: "the tool panicked: <panic 文字>"}`（副作用可能已经发生）。

### 1.5 Extension {#extension}

源码：{#interfaces} 展开的 `traits.rs` 里的 `Extension`、`Assembly`、`Verdict`、`CallView`、`ContentSource`、`ExtError`、`HookCtx`、`AssembleCtx`。五个方法都有默认实现（R5）。多个扩展的先后、结论怎么合、出错怎么算，统一见 `05-runtime-driver.md#hooks`。

| 方法 | 什么时候调 | 参数 | 返回 | 出错（`Err`、panic、超时） |
|---|---|---|---|---|
| `name()` | 装配时 | 无 | 必须等于名字表里的键；不等是装配失败 | 无 |
| `assemble(ctx)` | 每次装配（`start`、`open`）一次 | `ctx.config` 是 `[ext.<名字>]` 原样，没写是 `Json::Null`；`ctx.own_events` 是它自己以前落过的 `Custom` | `Assembly{tools, prompt, redacts, warnings}` | 装配失败，会话不开：`RuntimeError::Assemble{name, message}`。运行时不设超时 |
| `before_model(ctx)`（钩子 1） | 每次 `Prepare`，在压缩之后 | `ctx.state` 是发这个 `Prepare` 时的状态 | 要注入的消息；`origin` 由运行时改成 `Extension{name}` | 这次 `Prepare` 回 `PrepareFailed` |
| `before_tool(ctx, call)`（钩子 2） | 闸门每次过每个调用 | `call.args` 是有效参数；`call.info.paths` 已是规范路径；没有“是否已批准”这个信息 | `Allow{reason}`、`Ask{reason}`、`Deny{reason}` | 算 `Deny` |
| `before_persist(ctx, src, content)`（钩子 3） | 每段从外面进来的内容落盘前：`send` 的消息、钩子 1 注入的消息、工具结果 | `src` 是来源；`content` 是前面的扩展处理过的 | 只许删块或把块换成 `Gone{Redacted}` | 工具结果记 `Error`、内容 `output withheld`；`send` 失败；注入的消息让 `Prepare` 失败 |
| `on_event(ctx, event)`（钩子 4） | 每条落盘的事件一次，按 seq | `ctx.state` 是这一批折叠之后的状态 | `Ok(())` | 记一条 `Custom{owner: "runtime", kind: "hook_failed"}`，忽略 |

- 不许做：钩子里调运行时（`HookCtx` 没有句柄，等它会死锁）；钩子 2 有副作用（它会被重复调用）；钩子 4 做慢事（驱动循环在等它，慢事自己起任务）；在内存里记“注入过了”（以日志里有没有自己的 `Inbound(origin=Extension)` 为准）。
- 超时：钩子 1–4 每次调用的时限是 `[ext.<名字>] timeout_ms`，没写或不是正整数用 30000 毫秒（R7）。`assemble` 不设时限（MCP 握手有自己的时限）。
- 取消：钩子调用被丢掉即停，没有取消信号。

### 1.6 Compactor {#compactor}

源码：{#interfaces} 展开的 `traits.rs` 里的 `Compactor`、`CompactCtx`、`CompactionDraft`、`CompactError`。

`maybe_compact(ctx) -> Result<Option<CompactionDraft>, CompactError>`
- 什么时候调：每次 `Prepare` 都调一次，在钩子 1 之前（`05-runtime-driver.md#prepare` 第 4 步）。要不要压由它自己按阈值判断；`ctx.force` 为真时必须压（能压的话）。
- 参数：见 {#ctx} 的 `CompactCtx`。
- 返回 `Ok(None)`：不压。`ctx.cuts` 为空必须返回这个。
- 返回 `Ok(Some(CompactionDraft{upto, summary, usage}))`：`upto` 必须是 `ctx.cuts` 里的一个（不是的话内核落 `Suspended{Interrupted{Failed{Prepare}}}`）；`summary` 是摘要的块；`usage` 是它经 `ctx.model` 花掉的用量。
- 返回 `Err(CompactError{message, usage})`：`Prepare` 回 `PrepareFailed{message: "compaction failed: <message>", usage}`。
- 不许做：写日志、改视图、调钩子。
- 超时：运行时不设；它经 `ctx.model` 调模型，模型的超时由 Provider 管。
- 取消：`ctx.model` 带着这个 `Prepare` 的取消信号；取消后运行时最多再等 `abort_grace_ms`。panic → `PrepareFailed{message: "the compactor panicked: <panic 文字>", usage: None}`。

## 2 上下文和句柄 {#ctx}

四种上下文的类型在 `traits.rs`（{#interfaces} 已展开）；句柄、出口、取消信号、内容块口的真实现在 `handles.rs`（冻结），原文：

<!-- include: crates/agent-runtime/src/handles.rs -->
```rust
//! 运行时自己的具体小类型（R1、R3、R16、R21、RT6）：三个出口和它们的接收端、内容块口、发 `CustomEmit` 的口、
//! 取消信号、压缩器调模型的口、给工具的运行时句柄，以及 `ToolCtx::add_usage`。接口里只按值传它们，参数里没有 `&dyn`（R1）。
//! 另有各 Store 实现共用的会话编号检查 `is_session_id` 和内容块 hash 的格式检查 `is_blob_hash`（G12）。
//! 它们都是 `Send + Sync + 'static`，能克隆的克隆出来共用同一份（出口的克隆交进同一个接收端）。
//!
//! 这个文件是真实现，冻结。能自成一体的自成一体：三个出口、取消信号、`Blobs`、`add_usage`。要真运行时才能做的
//! （`Emitter`、`ModelCaller`、`RuntimeHandle`）只做转发，转给包内私有的接口 `EmitLink`、`ModelLink`、`RuntimeLink`：
//! 真运行时那一侧的实现 `EmitLink`、`ModelLink` 在 `links.rs`，`RuntimeLink` 在 `runtime.rs`；测试件那一侧的实现在
//! `testkit/ctx.rs`。
//!
//! 三个出口的语义（R1）：
//! - `DeltaSink`（模型增量）、`ProgressSink`（工具进度）：不保证送达，发送方永不阻塞（交东西的方法不是 `async`）。
//!   没被取走的攒满了，再交一条就丢掉最旧的那条；接收端已经丢了，交进来的直接丢掉。里面是 tokio 的 `broadcast` 发送端。
//! - `OutputSink`（`Env::exec` 的进程输出）：不丢，有界，攒满了 `output` 就等，等到接收端取走一段（有背压）；
//!   接收端已经丢了，`output` 直接返回，这段丢掉，不 panic。里面是 tokio 的有界 `mpsc` 发送端。
//!   理由：MCP 走 stdio，一个字节都不能丢；界面上的进度丢几条没关系。
//!
//! 三个 `channel` 的 `capacity`：先夹在 1 到 65536 之间（0 按 1 算，大于 65536 按 65536 算）。两个可丢的出口再向上取到
//! 2 的幂（3 按 4 算，5 按 8 算），能攒的条数就是取完的数。`OutputSink` 不取整，能攒的段数就是夹完的数。

use std::collections::BTreeMap;
use std::ops::Range;
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};

use async_trait::async_trait;
use tokio::sync::{broadcast, mpsc, watch};

use agent_kernel::{
    BlobRef, Block, CancelMode, EventBody, GoneReason, InboundDraft, Json, Reject, Seq, SessionId,
    Status, Usage,
};

use crate::runtime::{CallError, Overrides, RuntimeError, SessionConfig};
use crate::subscribe::UpdateStream;
use crate::traits::{
    BlobMeta, BlobRead, ModelDelta, ModelError, ModelMessage, ModelResponse, OutputStream, Store,
    StoreError, ToolCtx,
};

/// 三个出口 `capacity` 的上限（见文件开头）。
const MAX_CAPACITY: usize = 65536;

/// 把 `capacity` 夹在 1 到 `MAX_CAPACITY` 之间（`OutputSink` 用这个数）。
fn clamp_capacity(capacity: usize) -> usize {
    capacity.clamp(1, MAX_CAPACITY)
}

/// 两个可丢出口的实际容量：夹完再向上取到 2 的幂。`MAX_CAPACITY` 本身是 2 的幂，所以结果不超过它。
fn lossy_capacity(capacity: usize) -> usize {
    clamp_capacity(capacity).next_power_of_two()
}

/// 从可丢出口的接收端取下一条：因为满了被丢掉的（`Lagged`）跳过；发送端全丢了且取完了给 `None`。
async fn lossy_recv<T: Clone>(rx: &mut broadcast::Receiver<T>) -> Option<T> {
    loop {
        match rx.recv().await {
            Ok(value) => return Some(value),
            Err(broadcast::error::RecvError::Lagged(_)) => continue,
            Err(broadcast::error::RecvError::Closed) => return None,
        }
    }
}

/// 拿 `std::sync::Mutex` 的锁；别的线程拿着锁时 panic 过（锁被毒化）也照样拿。
///
/// 包内用：这个文件和 `testkit/` 里锁住的都只是一份数据，改的时候不会半途 panic，毒化不代表数据坏了。
/// 拿到的锁一律不跨 `.await` 持有。
pub(crate) fn lock_unpoisoned<T>(mutex: &Mutex<T>) -> MutexGuard<'_, T> {
    mutex.lock().unwrap_or_else(PoisonError::into_inner)
}

/// `hash` 是不是 64 位小写十六进制（G12：内容块的 hash 的格式）。
///
/// 内容块 hash 的格式只在这里写一处：`Blobs`、每个 Store 实现（真的和测试件的）都调它，不合的报 `StoreError::BadBlobHash{hash}`。
pub fn is_blob_hash(hash: &str) -> bool {
    hash.len() == 64
        && hash
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

/// `text` 能不能当会话编号（G12）。能，要同时满足两条：
/// - 匹配 `[a-z0-9][a-z0-9_-]{0,63}`：只许小写字母、数字、`_`、`-`，1 到 64 个字符，第一个是字母或数字。
/// - 不是 Windows 的保留设备名：整个编号交给 `os::is_windows_device_name` 判断，清单见那里。整个编号等于其中一个才算，
///   `con1`、`com10`、`null`、`aux-1` 都能用。在每个系统上都这样查，会话目录才能在不同系统的机器之间拷来拷去。
///
/// 会话编号的格式只在这里写一处：每个 Store 实现（真的和测试件的）都调它，不合的报 `StoreError::BadSessionId{id}`。
pub fn is_session_id(text: &str) -> bool {
    let lower_or_digit = |b: u8| b.is_ascii_lowercase() || b.is_ascii_digit();
    text.len() <= 64
        && text.bytes().next().is_some_and(lower_or_digit)
        && text
            .bytes()
            .all(|b| lower_or_digit(b) || b == b'_' || b == b'-')
        && !crate::os::is_windows_device_name(text)
}

// ───────────────────────────── 模型增量的出口 ─────────────────────────────

/// 模型增量的出口（R1、R16）：放在 `ModelRequest.sink` 里，Provider 边收边交。可克隆，`Send + Sync + 'static`。
///
/// 不保证送达，`delta` 永不阻塞：攒满了丢最旧的，接收端不在了直接丢（见文件开头）。
/// 谁造：真运行时调模型前用 `DeltaSink::channel` 建一对，边调边从 `DeltaReceiver` 取；测 Provider 用
/// `testkit::delta_sink`（不丢，全记下）。要一个什么都不收的出口：`DeltaSink::channel(1).0`（接收端随即丢掉）。
#[derive(Clone)]
#[non_exhaustive]
pub struct DeltaSink {
    /// 交到哪里。
    pub(crate) out: DeltaOut,
}

/// `DeltaSink` 交到哪里。
#[derive(Clone)]
pub(crate) enum DeltaOut {
    /// 可丢的通道（文件开头的语义）。
    Channel(broadcast::Sender<ModelDelta>),
    /// 测试件：不丢，按到达顺序全记下（`testkit::delta_sink`）。
    #[cfg(feature = "testkit")]
    Log(Arc<Mutex<Vec<ModelDelta>>>),
}

impl DeltaSink {
    /// 建一对出口和接收端（R1）。`capacity` 的算法见文件开头：能攒的条数是夹到 1–65536 再向上取到 2 的幂的数。
    pub fn channel(capacity: usize) -> (DeltaSink, DeltaReceiver) {
        let (tx, rx) = broadcast::channel(lossy_capacity(capacity));
        (
            DeltaSink {
                out: DeltaOut::Channel(tx),
            },
            DeltaReceiver { rx },
        )
    }

    /// 交一条增量（R16：不落盘、不过钩子 3）。立刻返回，不等：攒满了就丢掉最旧的一条；接收端已经不在，这一条直接丢掉。
    pub fn delta(&self, delta: ModelDelta) {
        match &self.out {
            DeltaOut::Channel(tx) => {
                let _ = tx.send(delta);
            }
            #[cfg(feature = "testkit")]
            DeltaOut::Log(log) => lock_unpoisoned(log).push(delta),
        }
    }
}

/// 模型增量的接收端（R1）：和 `DeltaSink` 成对，由 `DeltaSink::channel` 建。不可克隆，只有一个。
#[non_exhaustive]
pub struct DeltaReceiver {
    /// 可丢通道的接收端。
    rx: broadcast::Receiver<ModelDelta>,
}

impl DeltaReceiver {
    /// 取下一条增量，按交进来的顺序；攒满时被丢掉的直接跳过，不报。所有 `DeltaSink`（含克隆）都丢了且已取完，给 `None`。
    /// 可以放在 `select!` 里：被丢掉的这次调用不会吞掉增量。
    pub async fn recv(&mut self) -> Option<ModelDelta> {
        lossy_recv(&mut self.rx).await
    }
}

// ───────────────────────────── 进程输出的出口 ─────────────────────────────

/// 进程输出的出口（4.1 `exec`、R1）：按值传给 `Env::exec`，可克隆，`Send + Sync + 'static`。
///
/// 不丢，有界：攒满了 `output` 就等，接收端取走一段才继续（有背压）。接收端丢了以后 `output` 直接返回，这段丢掉。
/// 谁造：工具和 MCP 客户端调 `Env::exec` 前自己用 `OutputSink::channel` 建，边跑边从 `OutputReceiver` 取；
/// bash 工具自己把读到的片段转给 `ProgressSink`。
#[derive(Clone)]
#[non_exhaustive]
pub struct OutputSink {
    /// 有界通道的发送端。
    tx: mpsc::Sender<(OutputStream, Vec<u8>)>,
}

impl OutputSink {
    /// 建一对出口和接收端（R1）：`capacity` 是最多攒几段没被取走的输出，夹在 1 到 65536 之间（0 按 1 算）；攒满了 `output` 就等。
    pub fn channel(capacity: usize) -> (OutputSink, OutputReceiver) {
        let (tx, rx) = mpsc::channel(clamp_capacity(capacity));
        (OutputSink { tx }, OutputReceiver { rx })
    }

    /// 交一段输出，按到达顺序（4.1 `exec`）。攒满了就等到有空位再返回；接收端已经丢了（含等的时候丢了），这段直接丢掉、
    /// 立刻返回，不 panic。等的时候这次调用被丢掉（比如 `select!` 的别的分支先完成），这段就没交出去。
    pub async fn output(&self, stream: OutputStream, chunk: Vec<u8>) {
        let _ = self.tx.send((stream, chunk)).await;
    }
}

/// 进程输出的接收端（R1）：和 `OutputSink` 成对，由 `OutputSink::channel` 建。不可克隆，只有一个。
#[non_exhaustive]
pub struct OutputReceiver {
    /// 有界通道的接收端。
    rx: mpsc::Receiver<(OutputStream, Vec<u8>)>,
}

impl OutputReceiver {
    /// 取下一段输出，按交进来的顺序；所有出口（含克隆）都丢了（`exec` 已返回）且已取完，给 `None`。
    /// 取走一段就空出一个位置，等着的 `output` 随即继续。可以放在 `select!` 里：被丢掉的这次调用不会吞掉输出。
    pub async fn recv(&mut self) -> Option<(OutputStream, Vec<u8>)> {
        self.rx.recv().await
    }
}

// ───────────────────────────── 工具进度的出口 ─────────────────────────────

/// 进度出口（R3、R16）：放在 `ToolCtx.progress` 里，工具的输出片段交给它，运行时转成 `Progress::ToolOutput`，不落盘。
/// 可克隆，`Send + Sync + 'static`。
///
/// 不保证送达，`output` 永不阻塞：攒满了丢最旧的，接收端不在了直接丢（见文件开头）。
/// 谁造：真运行时每次调用工具前用 `ProgressSink::channel` 建一对，从 `ProgressReceiver` 取出来、带上调用编号发给订阅方；
/// 有扩展声明 `redacts` 时（R16）给一个什么都不收的出口：`ProgressSink::channel(1).0`（接收端随即丢掉）。
/// 测工具用 `testkit::tool_ctx`（收下就丢）或 `testkit::progress_sink`（不丢，全记下）。
#[derive(Clone)]
#[non_exhaustive]
pub struct ProgressSink {
    /// 交到哪里。
    pub(crate) out: ProgressOut,
}

/// `ProgressSink` 交到哪里。
#[derive(Clone)]
pub(crate) enum ProgressOut {
    /// 可丢的通道（文件开头的语义）。
    Channel(broadcast::Sender<String>),
    /// 测试件：不丢，按到达顺序全记下（`testkit::progress_sink`）。
    #[cfg(feature = "testkit")]
    Log(Arc<Mutex<Vec<String>>>),
}

impl ProgressSink {
    /// 建一对出口和接收端（R1）。`capacity` 的算法见文件开头：能攒的条数是夹到 1–65536 再向上取到 2 的幂的数。
    pub fn channel(capacity: usize) -> (ProgressSink, ProgressReceiver) {
        let (tx, rx) = broadcast::channel(lossy_capacity(capacity));
        (
            ProgressSink {
                out: ProgressOut::Channel(tx),
            },
            ProgressReceiver { rx },
        )
    }

    /// 交一段输出（R16：不落盘、不过钩子 3）。立刻返回，不等：攒满了就丢掉最旧的一段；接收端已经不在，这一段直接丢掉。
    pub fn output(&self, text: &str) {
        match &self.out {
            ProgressOut::Channel(tx) => {
                let _ = tx.send(text.to_string());
            }
            #[cfg(feature = "testkit")]
            ProgressOut::Log(log) => lock_unpoisoned(log).push(text.to_string()),
        }
    }
}

/// 工具进度的接收端（R1）：和 `ProgressSink` 成对，由 `ProgressSink::channel` 建。不可克隆，只有一个。
#[non_exhaustive]
pub struct ProgressReceiver {
    /// 可丢通道的接收端。
    rx: broadcast::Receiver<String>,
}

impl ProgressReceiver {
    /// 取下一段输出，按交进来的顺序；攒满时被丢掉的直接跳过，不报。所有 `ProgressSink`（含克隆）都丢了且已取完，给 `None`。
    /// 可以放在 `select!` 里：被丢掉的这次调用不会吞掉输出。
    pub async fn recv(&mut self) -> Option<String> {
        lossy_recv(&mut self.rx).await
    }
}

// ───────────────────────────── 内容块口 ─────────────────────────────

/// 本会话的内容块口（R3、D1）：放在 `ToolCtx.blobs` 里。`put` 存，`get` 读（只读本会话日志里引用过的内容块，read 工具读
/// `blob:<hash>` 用）。可克隆，`Send + Sync + 'static`。
///
/// 二进制内容就从这里进系统：产生图片或别的二进制的工具先 `put`，再在结果里放 `Block::Image{blob}` 或
/// `Block::Ref{blob, preview}`；调用方要随消息带图片，先 `Blobs::new(store, session).put(..)`，再 `send`。
/// 存了但还没有被落盘的事件引用的内容块，`get` 读不出来（读成 `Gone(NotKept)`），这是有意的。同样的字节存两次，
/// 得到同一个引用。
///
/// 谁造：真运行时和测试件都用 `Blobs::new`（`testkit::tool_ctx` 里接的是传进去的 Store）。
#[derive(Clone)]
#[non_exhaustive]
pub struct Blobs {
    /// 存到哪个 Store、从哪个 Store 读。
    store: Arc<dyn Store>,
    /// 只管这个会话的。
    session: SessionId,
}

impl Blobs {
    /// 管 `store` 里会话 `session` 的内容块（D1）。
    pub fn new(store: Arc<dyn Store>, session: SessionId) -> Blobs {
        Blobs { store, session }
    }

    /// 存一个内容块到本会话（D1）：转给 `Store::put_blob(session, bytes, BlobMeta{media_type})`，结果原样返回。两个上限由
    /// Store 把关，这里不另查：超了单块上限的 `BlobTooLarge`、超了总量上限的 `BlobQuota`、会话不在的 `NotFound` 这些错误
    /// 也原样返回，由调用方自己处理（SEC12）。存好的引用要等引用它的事件落盘后才读得到，见类型的说明。
    pub async fn put(&self, bytes: &[u8], media_type: &str) -> Result<BlobRef, StoreError> {
        let meta = BlobMeta {
            media_type: media_type.to_string(),
        };
        self.store.put_blob(&self.session, bytes, meta).await
    }

    /// 读本会话的一个内容块（D1、STD4），按这个顺序：
    /// 1. `hash` 不是 64 位小写十六进制：`Err(BadBlobHash{hash})`（G12，和 `Store::get_blob` 一样）。
    /// 2. 从 Store 读本会话的整个日志（`read(session, 1)`，出错原样返回，例如会话不在是 `NotFound`），找引用了这个 hash 的块：
    ///    只看 `Inbound.content`、`AssistantMessage.content`、`ToolResult.content`、`Compacted.summary` 里的
    ///    `Block::Ref{blob}` 和 `Block::Image{blob}`，按 seq 从小到大取第一个。找不到（没引用过，包括别的会话引用过的）：
    ///    `Ok(Gone(NotKept))`。
    /// 3. 找到了：用那个块里的 `BlobRef` 调 `Store::get_blob(session, blob, range)`，结果原样返回：缺了或对不上是
    ///    `Gone(NotKept)`；`range` 的规矩就是 `get_blob` 的。
    ///
    /// 每次调用都读一遍日志，要读很多块时用 `refs` 一次查完（`load_images` 就是这样）。
    pub async fn get(&self, hash: &str, range: Option<Range<u64>>) -> Result<BlobRead, StoreError> {
        if !is_blob_hash(hash) {
            return Err(StoreError::BadBlobHash {
                hash: hash.to_string(),
            });
        }
        let refs = self.refs().await?;
        match refs.get(hash) {
            Some(blob) => self.get_ref(blob, range).await,
            None => Ok(BlobRead::Gone(GoneReason::NotKept)),
        }
    }

    /// 读一遍本会话的日志（`read(session, 1)`，出错原样返回），把每个 hash 第一次被引用时的 `BlobRef` 收成表：
    /// 只看 `Inbound.content`、`AssistantMessage.content`、`ToolResult.content`、`Compacted.summary` 里的
    /// `Block::Ref{blob}` 和 `Block::Image{blob}`，按 seq 从小到大取第一个。
    pub(crate) async fn refs(&self) -> Result<BTreeMap<String, BlobRef>, StoreError> {
        let events = self.store.read(&self.session, 1).await?;
        let mut refs = BTreeMap::new();
        for event in &events {
            let blocks: &[Block] = match &event.body {
                EventBody::Inbound { content, .. }
                | EventBody::AssistantMessage { content, .. }
                | EventBody::ToolResult { content, .. } => content,
                EventBody::Compacted { summary, .. } => summary,
                _ => &[],
            };
            for block in blocks {
                if let Block::Ref { blob, .. } | Block::Image { blob } = block {
                    refs.entry(blob.hash.clone())
                        .or_insert_with(|| blob.clone());
                }
            }
        }
        Ok(refs)
    }

    /// 直接读一个已经找到引用的内容块：`Store::get_blob(session, blob, range)`，结果原样返回。
    pub(crate) async fn get_ref(
        &self,
        blob: &BlobRef,
        range: Option<Range<u64>>,
    ) -> Result<BlobRead, StoreError> {
        self.store.get_blob(&self.session, blob, range).await
    }
}

// ───────────────────────────── 发 CustomEmit 的口 ─────────────────────────────

/// 发 `CustomEmit` 的口（R3、T15）：放在 `ToolCtx.emit` 里。`owner` 由运行时填，扩展冒充不了别人（N29、SEC3）。
/// 可克隆，`Send + Sync + 'static`。只做转发：真运行时那一侧（`links.rs`）把它变成信箱里的一条 `CustomEmit` 输入；
/// 测试件那一侧收下就丢，或全记下（`testkit::tool_ctx`、`testkit::emitter`）。
#[derive(Clone)]
#[non_exhaustive]
pub struct Emitter {
    /// 转给谁。
    pub(crate) link: Arc<dyn EmitLink>,
}

/// `Emitter` 背后的包内私有接口：真运行时一个实现（`links.rs`），测试件一个实现（`testkit/ctx.rs`）。
#[async_trait]
pub(crate) trait EmitLink: Send + Sync {
    /// 落一条 `Custom{owner, kind, data}`：`owner` 由实现填；等内核接受（`Ok`）或拒绝（`Err`，例如 T15 的 `Ended` 之后）。
    async fn emit(&self, kind: String, data: Json) -> Result<(), Reject>;
}

impl Emitter {
    /// 发一条 `CustomEmit`，等内核接受或拒绝（T15：`Ended` 之后被拒）。原样转给背后的实现，不改 `kind`、`data`。
    pub async fn emit(&self, kind: &str, data: Json) -> Result<(), Reject> {
        self.link.emit(kind.to_string(), data).await
    }
}

// ───────────────────────────── 取消信号 ─────────────────────────────

/// 取消信号的接收端（R3）：运行时自己的小类型，包一个 `tokio::sync::watch`，不引 tokio-util。放在 `ToolCtx.cancel` 里，
/// 也是 `Provider::stream`、`Env::exec` 的参数。可克隆，克隆出来的看到的是同一个信号。
///
/// 一旦取消就一直是取消的，不能撤回。发送端 `CancelSource` 被丢掉而没取消过，就永远不会取消
/// （“源没了”不算“取消了”）；取消以后再丢掉发送端，仍然是取消的。
#[derive(Debug, Clone)]
pub struct CancelToken {
    /// 值是“是否已取消”。
    rx: watch::Receiver<bool>,
}

impl CancelToken {
    /// 是否已经取消（R3）。不等，立刻返回。
    pub fn is_cancelled(&self) -> bool {
        *self.rx.borrow()
    }

    /// 等到取消为止（R3）。已经取消就立刻返回；还没取消，之后 `CancelSource::cancel` 一定能把它叫醒：先看当前值和
    /// 开始等是同一步做的，中间不会漏掉取消。`CancelSource` 被丢掉而没取消过，这个调用永远不返回。
    /// 可以放在 `select!` 里，被丢掉不影响信号本身。
    pub async fn cancelled(&self) {
        let mut rx = self.rx.clone();
        let source_gone = rx.wait_for(|cancelled| *cancelled).await.is_err();
        if source_gone {
            std::future::pending::<()>().await;
        }
    }
}

/// 取消信号的发送端（R3、R10）：运行时拿着它，`Abort` 时先发取消。测试里用它造 `CancelToken`。
#[derive(Debug)]
pub struct CancelSource {
    /// 值是“是否已取消”。
    tx: watch::Sender<bool>,
}

impl CancelSource {
    /// 新建一个还没取消的信号（R3）。
    pub fn new() -> CancelSource {
        let (tx, _rx) = watch::channel(false);
        CancelSource { tx }
    }

    /// 拿一个接收端（R3）。取消以前拿的、以后拿的，看到的都是同一个信号。
    pub fn token(&self) -> CancelToken {
        CancelToken {
            rx: self.tx.subscribe(),
        }
    }

    /// 发取消（R3、R10）：之后所有接收端（含以后才拿的）`is_cancelled()` 都是 true，正在等 `cancelled()` 的都被叫醒。
    /// 没有接收端时也生效；调多次和调一次一样。
    pub fn cancel(&self) {
        self.tx.send_replace(true);
    }
}

impl Default for CancelSource {
    /// 同 `CancelSource::new()`（R3）。
    fn default() -> CancelSource {
        CancelSource::new()
    }
}

// ───────────────────────────── 压缩器调模型的口 ─────────────────────────────

/// 压缩器调模型的口（R21、STD6）：放在 `CompactCtx.model` 里。可克隆，`Send + Sync + 'static`。
/// 只做转发：密钥、取消、模型条目的查找都由真运行时那一侧（`links.rs`）在里面做；测试件那一侧
/// （`testkit::model_caller`）转给一个 Provider。
#[derive(Clone)]
#[non_exhaustive]
pub struct ModelCaller {
    /// 转给谁。
    pub(crate) link: Arc<dyn ModelLink>,
}

/// `ModelCaller` 背后的包内私有接口：真运行时一个实现（`links.rs`），测试件一个实现（`testkit/ctx.rs`）。
#[async_trait]
pub(crate) trait ModelLink: Send + Sync {
    /// 调一次模型，不带工具：`model` 是条目名，`None` 用会话当前的模型条目（R21）。
    async fn call(
        &self,
        model: Option<String>,
        system: String,
        messages: Vec<ModelMessage>,
    ) -> Result<ModelResponse, ModelError>;
}

impl ModelCaller {
    /// 调一次模型，不带工具（STD6）。`model` 是模型条目名，`None` 用会话当前的模型条目；summary 压缩器传
    /// `[roles] small`（D12）。`system` 是系统提示词，`messages` 是要发的历史。增量不转给订阅方。
    /// 回答里的用量由压缩器放进 `CompactionDraft.usage`。原样转给背后的实现。
    pub async fn call(
        &self,
        model: Option<&str>,
        system: String,
        messages: Vec<ModelMessage>,
    ) -> Result<ModelResponse, ModelError> {
        self.link
            .call(model.map(str::to_string), system, messages)
            .await
    }
}

// ───────────────────────────── 给工具的运行时句柄 ─────────────────────────────

/// 给工具用的运行时句柄（R3）：放在 `ToolCtx.rt` 里。只有 start、open、send、continue_、cancel、subscribe、status；
/// 没有批准、没有加预算。可克隆，`Send + Sync + 'static`。
/// 只做转发：真运行时那一侧（`runtime.rs`）转给本进程里的运行时；测试件那一侧（`testkit::tool_ctx`）什么都不连，
/// 每个方法都返回 `NotOpen`。
#[derive(Clone)]
#[non_exhaustive]
pub struct RuntimeHandle {
    /// 转给谁。
    pub(crate) link: Arc<dyn RuntimeLink>,
}

/// `RuntimeHandle` 背后的包内私有接口，方法和 `RuntimeHandle` 的一一对应：真运行时一个实现（`runtime.rs`），
/// 测试件一个实现（`testkit/ctx.rs`）。
#[async_trait]
pub(crate) trait RuntimeLink: Send + Sync {
    /// 见 `RuntimeHandle::start`。
    async fn start(&self, cfg: SessionConfig) -> Result<SessionId, RuntimeError>;
    /// 见 `RuntimeHandle::open`。
    async fn open(
        &self,
        store: &str,
        id: &SessionId,
        over: Overrides,
    ) -> Result<SessionId, RuntimeError>;
    /// 见 `RuntimeHandle::send`：成功时返回接受点。
    async fn send(
        &self,
        id: &SessionId,
        inbound: InboundDraft,
        request_id: Option<String>,
    ) -> Result<Seq, CallError>;
    /// 见 `RuntimeHandle::continue_`：成功时返回接受点。
    async fn continue_(&self, id: &SessionId) -> Result<Seq, CallError>;
    /// 见 `RuntimeHandle::cancel`：成功时返回接受点。
    async fn cancel(&self, id: &SessionId, mode: CancelMode) -> Result<Seq, CallError>;
    /// 见 `RuntimeHandle::subscribe`。
    fn subscribe(&self, id: &SessionId, from: Seq) -> Result<UpdateStream, RuntimeError>;
    /// 见 `RuntimeHandle::status`。
    fn status(&self, id: &SessionId) -> Result<Status, RuntimeError>;
}

impl RuntimeHandle {
    /// 开一个新会话，返回编号（R3、P2-A）。
    pub async fn start(&self, cfg: SessionConfig) -> Result<SessionId, RuntimeError> {
        self.link.start(cfg).await
    }

    /// 重新打开一个会话，返回编号（R3、P2-A 的 `resume` 参数）。
    pub async fn open(
        &self,
        store: &str,
        id: &SessionId,
        over: Overrides,
    ) -> Result<SessionId, RuntimeError> {
        self.link.open(store, id, over).await
    }

    /// 给本进程里打开着的会话发一条消息（R3、T1）。
    ///
    /// 成功时返回接受点：这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内；一条没落就是原来的最后
    /// 一条）。调用方等结果的规矩同 `Session::send`：在这个会话的订阅流上读，见过的最大 seq 不小于接受点之后读到的第一条
    /// `Settled` 才算数。Phase 2 的 `agent` 工具给子会话发消息时，`base` 直接用这个返回值。
    pub async fn send(
        &self,
        id: &SessionId,
        inbound: InboundDraft,
        request_id: Option<String>,
    ) -> Result<Seq, CallError> {
        self.link.send(id, inbound, request_id).await
    }

    /// 让会话接着做，只发 `Resume{Continue}`（R3、T12）。成功时返回接受点，含义和等结果的规矩同 `RuntimeHandle::send`。
    pub async fn continue_(&self, id: &SessionId) -> Result<Seq, CallError> {
        self.link.continue_(id).await
    }

    /// 停一个会话（R3、T9–T11）。成功时返回接受点，含义和等结果的规矩同 `RuntimeHandle::send`。
    pub async fn cancel(&self, id: &SessionId, mode: CancelMode) -> Result<Seq, CallError> {
        self.link.cancel(id, mode).await
    }

    /// 订阅一个会话（R3、RT8）。
    pub fn subscribe(&self, id: &SessionId, from: Seq) -> Result<UpdateStream, RuntimeError> {
        self.link.subscribe(id, from)
    }

    /// 查一个会话的对外状态（R3、R15）。
    pub fn status(&self, id: &SessionId) -> Result<Status, RuntimeError> {
        self.link.status(id)
    }
}

// ───────────────────────────── 工具报用量 ─────────────────────────────

impl ToolCtx {
    /// 报用量（R2）：可以调多次，运行时加总成一条，记进这次调用的 `ToolDone.usage`，落成 `Usage{call}`（T7）。
    /// 任何结果（`Ok`、`Error`、`Unknown`）都能带。克隆出来的 `ToolCtx` 加进同一份。
    ///
    /// 加总：`input_tokens`、`output_tokens`、`cache_read`、`cache_write`、`cost_micros` 相加（到 `u64::MAX` 为止，不回绕）；
    /// `model`、`served_by`、`context_used`、`context_window` 取最后一次的；`call` 不管传进来的是什么，
    /// 一律是 `Some(这个 ToolCtx 的 call)`。只调一次时，结果就是传进来的那份，只是 `call` 换掉。
    pub fn add_usage(&self, usage: Usage) {
        let mut slot = lock_unpoisoned(&self.usage);
        let merged = match slot.take() {
            None => Usage {
                call: Some(self.call.clone()),
                ..usage
            },
            Some(prev) => Usage {
                model: usage.model,
                served_by: usage.served_by,
                input_tokens: prev.input_tokens.saturating_add(usage.input_tokens),
                output_tokens: prev.output_tokens.saturating_add(usage.output_tokens),
                cache_read: prev.cache_read.saturating_add(usage.cache_read),
                cache_write: prev.cache_write.saturating_add(usage.cache_write),
                context_used: usage.context_used,
                context_window: usage.context_window,
                cost_micros: prev.cost_micros.saturating_add(usage.cost_micros),
                call: Some(self.call.clone()),
            },
        };
        *slot = Some(merged);
    }
}
```

`ToolCtx`（`Exec` 执行器每个调用造一个，按值交给 `Tool::run`）：

| 字段 | 运行时填什么 |
|---|---|
| `session` | 会话编号 |
| `call` | 调用编号（`c<seq>_<序号>`） |
| `env` | 会话的 Env |
| `blobs` | `Blobs::new(store, session)`：`put` 存进本会话，`get` 只读本会话日志里 `Ref`、`Image` 引用过的块 |
| `cancel` | 这一代的取消信号（`Abort` 时触发，`05-runtime-driver.md#driver` 第 11 步） |
| `progress` | 有扩展声明 `redacts` 时是 `ProgressSink::channel(1).0`（交了就丢）；否则是运行时取走、转成 `Progress::ToolOutput{call, text}` 的出口 |
| `emit` | 发 `CustomEmit`：`owner` 由运行时定，工具表里的工具是工具名，扩展交出来的工具是扩展名 |
| `rt` | 运行时句柄，见下 |
| `usage`（不公开） | `add_usage` 加总的地方；运行时在 `run` 返回后读出，放进 `ToolDone.usage` |

`HookCtx`（钩子 1–4）：`session` 会话编号；`state` 只读的内核状态（钩子 1、2 是发这个 effect 时的状态，钩子 3 是调 `ingest` 时驱动最新的状态，钩子 4 是这一批折叠之后的状态）；`env` 会话的 Env。没有视图、没有句柄。钩子 1 看不到压缩之后的视图和前面扩展注入的内容（Phase 1 不加视图字段）；扩展要记住的东西经自己的 `Custom` 事件落盘，重开时从 `AssembleCtx.own_events` 拿回（R17）。写 `Custom` 的口只有一个：扩展在 `assemble` 交出的工具，它的 `ToolCtx.emit`（`owner` 是扩展名，`05-runtime-driver.md#assemble` 第 3 步）；`HookCtx`、`AssembleCtx` 都不带 `Emitter`。

`AssembleCtx`（`Extension::assemble`）：`session` 会话编号；`config` 这个扩展的 `[ext.<名字>]` 原样，没写是 `Json::Null`；`env` 会话的 Env；`ro_roots` 这个会话的只读根，和建 `env` 时交给 Env 工厂的那一份相同（`start` 的 `SessionConfig.ro_roots`、`open` 的 `Overrides.ro_roots`，原样，顺序不变），要再开同一个根目录的子会话的扩展把它原样传给子会话；`own_events` 日志里 `Custom` 且 `owner` 等于这个扩展名的事件，按 seq 升序，新会话是空的。没有句柄。

`CompactCtx`（`Compactor::maybe_compact`）：`session` 会话编号；`cuts` 是 `Effect::Prepare.cuts` 原样（升序）；`force` 是 `Effect::Prepare.force`；`view` 是截到日志最后一条的视图、已做完 4.5 第 4 步的替换（同 `CallModel` 发给模型的形状）；`usage` 是从日志末尾往前找到的第一条 `call` 为 `None` 的 `Usage` 事件的内容，往前找的路上先碰到 `Compacted` 就是 `None`，找不到也是 `None`（`05-runtime-driver.md#prepare` 第 3 步）；`model` 是调模型的口，带着这个 `Prepare` 的取消信号。

运行时句柄 `RuntimeHandle`（`ToolCtx.rt`）能做的七件事，全部转给本进程里的运行时：

| 方法 | 做什么 | 错误 |
|---|---|---|
| `start(cfg)` | 开一个新会话，返回编号；会话留在运行时的表里，之后按编号用 | 同 `Runtime::start`；运行时已经没了是 `Stopped{message: "the runtime is gone"}` |
| `open(store, id, over)` | 重新打开一个会话，返回编号 | 同 `Runtime::open`；运行时已经没了是 `Stopped{message: "the runtime is gone"}` |
| `send(id, inbound, request_id)` | 给本进程里打开着的会话发消息；返回 `Result<Seq, CallError>`，接受时是接受点（同 `Session::send`） | 没打开是 `Failed(NotOpen{id})`；别的同 `Session::send` |
| `continue_(id)` | 只发 `Resume{Continue}`；返回 `Result<Seq, CallError>`，接受时是接受点 | 没打开是 `Failed(NotOpen{id})`；别的同 `Session::resume` |
| `cancel(id, mode)` | 停一个会话；返回 `Result<Seq, CallError>`，接受时是接受点 | 没打开是 `Failed(NotOpen{id})`；别的同 `Session::cancel` |
| `subscribe(id, from)` | 订阅 | 没打开是 `NotOpen{id}` |
| `status(id)` | 对外状态 | 没打开是 `NotOpen{id}` |

不能做的：批准（`Resume{Approval}`）、加预算（`Resume{Budget}`）、列会话、关会话、碰别的进程里的会话。

等 `send`、`continue_`、`cancel` 的结果照 `05-runtime-driver.md#wait`：在订阅流上读到“见过的最大 seq 不小于接受点”之后的第一条 `Settled`。

`Emitter`（`ToolCtx.emit`）：`emit(kind, data)` 变成一条 `Input::CustomEmit{owner, kind, data}` 交给这个会话的驱动循环，等内核接受（`Ok(())`，接受点不往外给）或拒绝（`Err(reject)`）；会话已经停掉时是 `Err(Reject::Ended)`。

`ModelCaller`（`CompactCtx.model`）：`call(model, system, messages)` 调一次模型，不带工具，增量丢掉，请求的 `images` 和 `CallModel` 执行器一样用 `load_images` 读好；`model` 是条目名，`None` 用会话当前的条目；条目找不到是 `ModelError{class: Invalid, message: "unknown model entry: <名字>"}`。实现见 `05-runtime-driver.md#links`。

## 3 七个调用和 status {#api}

源码（`Runtime`、`Session`、`SessionConfig`、`Overrides`、`AskMode`、`CallError`、`RuntimeError`、构造参数）：

<!-- include: crates/agent-runtime/src/runtime.rs -->
```rust
//! 运行时和会话（4.2、R15）：七个调用 `start`、`open`、`list`、`send`、`resume`、`cancel`、`subscribe`，加只读的 `status`。
//!
//! 另有：构造参数（RT1）、`SessionConfig` 和 `Overrides`（R15、G5）、`AskMode`（G6、R11 第 4 步）、`CallError`，
//! 以及 `handles.rs` 里给工具的运行时句柄在真运行时这一侧的实现（R3）。`Emitter`、`ModelCaller` 在真运行时这一侧的实现，
//! 和默认的时钟、编号生成器、秘密来源的 `impl`，在 `links.rs`（R3、R21、RT1）。

use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Arc;

use async_trait::async_trait;
use serde::{Deserialize, Serialize};

use agent_kernel::{
    CancelMode, InboundDraft, Json, Labels, Limits, Names, Reject, ResumeCause, Seq, SessionId,
    Status, TruncateLimits,
};

use crate::driver::Core;
use crate::handles::RuntimeLink;
use crate::registry::{Registry, Table};
use crate::subscribe::UpdateStream;
use crate::traits::{EnvError, KeyRef, ModelEntry, SessionMeta, StoreError};

/// 时钟（RT1）：事件的 `at_ms` 和内核的 `now_ms` 都从这里来。
pub trait Clock: Send + Sync {
    /// 现在的毫秒数（RT1）。
    fn now_ms(&self) -> u64;
}

/// 编号生成器（RT1）：调用方没指定会话编号时用它生成，格式见 G12。
pub trait IdGen: Send + Sync {
    /// 生成一个新的会话编号（RT1、G12）。
    fn session_id(&self) -> SessionId;
}

/// 秘密来源（RT1、N15）：默认读环境变量；Phase 3 换成保险箱。
pub trait Secrets: Send + Sync {
    /// 按引用取一个密钥；只在 Provider 里调（SEC2）。
    fn get(&self, key: &KeyRef) -> Result<String, SecretError>;
}

/// 取密钥失败（RT1）：信息里不许带密钥本身（G11）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SecretError {
    /// 原因。
    pub message: String,
}

/// 诊断出口（第 7 节 `--debug`）：运行时把每件事的开始和结束、Provider 的重试（`ModelDelta::Retry`）、钩子耗时，
/// 一行一条交给它。只是诊断：不影响事件、结果和退出码。行的写法见 `05-runtime-driver.md#diagnostics`。
pub trait Diagnostics: Send + Sync {
    /// 交一行诊断，不带换行符。
    fn line(&self, text: &str);
}

/// 默认的时钟（RT1）：系统时间。`impl Clock` 在 `links.rs`。
#[derive(Debug, Clone, Copy, Default)]
pub struct SystemClock;

/// 默认的编号生成器（RT1）：生成符合 G12 的随机编号。`impl IdGen` 在 `links.rs`。
#[derive(Debug, Clone, Copy, Default)]
pub struct RandomIds;

/// 默认的秘密来源（RT1）：读环境变量。`impl Secrets` 在 `links.rs`。
#[derive(Debug, Clone, Copy, Default)]
pub struct EnvSecrets;

/// 运行时自己可配的几个数（R7、R10、3.9、SEC12）。运行时不读文件，由调用方从配置里取好交进来（第 2 节）。内容块的两个上限
/// 不在这里：由 Store 把关，造 Store 时给（D1、SEC12）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RuntimeOptions {
    /// 各扩展在配置里的那张表 `[ext.<名字>]`，原样：装配时交给那个扩展（`AssembleCtx.config`，R17）；钩子超时取其中的 `timeout_ms`，没写的用 30000（R7、5.5）。
    pub ext: BTreeMap<String, Json>,
    /// `Abort` 时等工具回来的宽限（毫秒），默认 2000（R10、RT10）。
    pub abort_grace_ms: u64,
    /// 给模型看的截断上限：`[limits] tool_output_max_lines`、`tool_output_max_bytes`（3.9、SEC12）。
    pub truncate: TruncateLimits,
}

/// 构造运行时要给的东西（RT1、4.4）：名字表、运行时要读的两张文件表、时钟、编号生成器、秘密来源、可配的数。
pub struct RuntimeParts {
    /// 6 张代码类的表（5.1）。
    pub registry: Registry,
    /// 模型表（5.2）：按 `Names.model` 取条目，按条目的 `protocol` 取 Provider。
    pub models: Table<ModelEntry>,
    /// 提示词表（5.2）：装配时取 `system`（4.4）。
    pub prompts: Table<String>,
    /// 时钟（RT1）。
    pub clock: Arc<dyn Clock>,
    /// 编号生成器（RT1）。
    pub ids: Arc<dyn IdGen>,
    /// 秘密来源（RT1）。
    pub secrets: Arc<dyn Secrets>,
    /// 诊断出口（第 7 节 `--debug`）；`None` 就不出诊断。
    pub diagnostics: Option<Arc<dyn Diagnostics>>,
    /// 可配的数。
    pub options: RuntimeOptions,
}

/// 运行时（4.2）：开会话、重新打开会话、列会话。
#[non_exhaustive]
pub struct Runtime {}

impl Runtime {
    /// 构造运行时（RT1）。
    pub fn new(parts: RuntimeParts) -> Runtime {
        let _ = parts;
        todo!()
    }

    /// 调用 1：开一个新会话；按名字装配，记进 `SessionStarted.names`（4.4、R15）。
    ///
    /// 编号已经在、但日志是空的会话（上次 `start` 做到一半进程没了），照新会话接着开；日志不空才是 `Store(Exists{id})`。
    pub async fn start(&self, cfg: SessionConfig) -> Result<Session, RuntimeError> {
        let _ = cfg;
        todo!()
    }

    /// 调用 2：重新打开会话；用 `SessionStarted.root` 重建 Env，按记下的名字重新装配，然后发 `Recover`（4.4、T14）。
    pub async fn open(
        &self,
        store: &str,
        id: &SessionId,
        over: Overrides,
    ) -> Result<Session, RuntimeError> {
        let _ = (store, id, over);
        todo!()
    }

    /// 调用 3：列出某个存储里的全部会话（4.2、R15，`openagent sessions`）。
    pub async fn list(&self, store: &str) -> Result<Vec<SessionMeta>, RuntimeError> {
        let _ = store;
        todo!()
    }
}

/// 一个打开着的会话（4.2）：一个会话一个驱动任务、一个信箱（4.3）。五个方法原样转给驱动的 `Core`（`driver.rs`）。
#[derive(Clone)]
#[non_exhaustive]
pub struct Session {
    /// 会话对外的那一半：信箱的发送端、快照、停止原因、广播（4.3）。
    pub(crate) core: Arc<Core>,
}

impl Session {
    /// 调用 4：发一条消息（T1）；在跑时排队，提交时落盘（R1-6）。钩子 3 在这条消息上出错或超时：
    /// 什么都不落，返回 `Failed(Withheld{message})`（R7）。
    ///
    /// 成功时返回接受点：这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内；一条没落就是原来的最后
    /// 一条）。
    ///
    /// 调用方等结果的唯一规矩：在订阅流上读，记“见过的最大 seq”= max（读到的事件的 seq，这条订阅的 `head()`）；
    /// 见过的最大 seq 不小于接受点之后读到的第一条 `Settled` 才算数，之前读到的 `Settled` 丢掉。`Lagged` 之后重新订阅：
    /// 新订阅的 `head()` 一定不小于接受点，这时先看 `settled()`，`Some` 就是结果，`None` 接着读到第一条 `Settled`。一次
    /// 等待里又发了命令（例如收到停止信号时发的 `cancel`）被接受：接受点取大的那个。
    pub async fn send(
        &self,
        inbound: InboundDraft,
        request_id: Option<String>,
    ) -> Result<Seq, CallError> {
        self.core.send(inbound, request_id).await
    }

    /// 调用 5：继续，`Continue`、`Approval{of, decisions}` 或 `Budget{limits}`（T6、T12、T13）。
    ///
    /// 成功时返回接受点：这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内；一条没落就是原来的最后
    /// 一条）。调用方等结果的规矩同 `send`。
    pub async fn resume(&self, cause: ResumeCause) -> Result<Seq, CallError> {
        self.core.resume(cause).await
    }

    /// 调用 6：停，`Graceful`、`Now` 或 `End`（T9–T11）。
    ///
    /// 成功时返回接受点：这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内；一条没落就是原来的最后
    /// 一条）。调用方等结果的规矩同 `send`。
    pub async fn cancel(&self, mode: CancelMode) -> Result<Seq, CallError> {
        self.core.cancel(mode).await
    }

    /// 调用 7：订阅；先补 `seq >= from` 的落盘事件，再接实时的（RT8）。
    pub fn subscribe(&self, from: Seq) -> UpdateStream {
        self.core.subscribe(from)
    }

    /// 只读查询：当前对外状态（R15，不算在七个调用里）。
    pub fn status(&self) -> Status {
        self.core.status()
    }
}

// ───────────────────────────── 句柄背后的真实现 ─────────────────────────────
// `handles.rs` 里的 `RuntimeHandle` 只做转发，转给下面的实现（包内私有接口 `RuntimeLink`）。字段由补这个文件的卡按 spec 定。
// `Emitter`、`ModelCaller` 的真实现在 `links.rs`。测试件那一侧的实现在 `testkit/ctx.rs`。

/// `RuntimeHandle` 在真运行时这一侧的实现（R3）：转给本进程里的运行时，每个方法的意思见 `RuntimeHandle` 上的同名方法。
#[allow(dead_code, reason = "骨架")]
pub(crate) struct LiveRuntimeLink {}

#[async_trait]
impl RuntimeLink for LiveRuntimeLink {
    /// 开一个新会话，返回编号（R3、P2-A）。
    async fn start(&self, cfg: SessionConfig) -> Result<SessionId, RuntimeError> {
        let _ = cfg;
        todo!()
    }

    /// 重新打开一个会话，返回编号（R3、P2-A 的 `resume` 参数）。
    async fn open(
        &self,
        store: &str,
        id: &SessionId,
        over: Overrides,
    ) -> Result<SessionId, RuntimeError> {
        let _ = (store, id, over);
        todo!()
    }

    /// 给本进程里打开着的会话发一条消息（R3、T1），返回 `Session::send` 给的接受点；会话没在本进程里打开是 `Failed(NotOpen)`。
    async fn send(
        &self,
        id: &SessionId,
        inbound: InboundDraft,
        request_id: Option<String>,
    ) -> Result<Seq, CallError> {
        let _ = (id, inbound, request_id);
        todo!()
    }

    /// 让会话接着做，只发 `Resume{Continue}`（R3、T12），返回 `Session::resume` 给的接受点。
    async fn continue_(&self, id: &SessionId) -> Result<Seq, CallError> {
        let _ = id;
        todo!()
    }

    /// 停一个会话（R3、T9–T11），返回 `Session::cancel` 给的接受点。
    async fn cancel(&self, id: &SessionId, mode: CancelMode) -> Result<Seq, CallError> {
        let _ = (id, mode);
        todo!()
    }

    /// 订阅一个会话（R3、RT8）。
    fn subscribe(&self, id: &SessionId, from: Seq) -> Result<UpdateStream, RuntimeError> {
        let _ = (id, from);
        todo!()
    }

    /// 查一个会话的对外状态（R3、R15）。
    fn status(&self, id: &SessionId) -> Result<Status, RuntimeError> {
        let _ = id;
        todo!()
    }
}

/// 开会话的参数（4.2 `start`、R15、G5）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SessionConfig {
    /// 调用方指定的会话编号；没有就由编号生成器生成（R15、3.1、G12）。
    pub id: Option<SessionId>,
    /// 存储表里的名字。
    pub store: String,
    /// 工作目录（Env 的根），记进 `SessionStarted.root`（3.3）。
    pub root: PathBuf,
    /// 只读根：可信层的 skill 目录、可信的配置目录和项目的 `.git`（清单和顺序由调用方定，命令行的见 `11-cli.md#open` 第 10 步）。交给 Env，也原样放进各扩展的 `AssembleCtx.ro_roots`；不记在日志里（G5）。
    pub ro_roots: Vec<PathBuf>,
    /// 装配用到的名字，记进 `SessionStarted.names`（4.4）。
    pub names: Names,
    /// 预算上限，记进 `SessionStarted.limits`（3.3）。
    pub limits: Limits,
    /// 标签，记进 `SessionStarted.labels`（3.3）。
    pub labels: Labels,
    /// 钩子 2 汇总是 `Ask` 时怎么办（G6、R11 第 4 步）；不记在日志里，重新打开时由 `Overrides.ask` 重新给。
    pub ask: AskMode,
}

/// 重新打开时能改的和要重新给的（4.2 `open`、4.4、G5）：中途只有模型能换（N22）；根目录改不了（3.3）。
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Overrides {
    /// 换模型；记成 `Custom{owner="runtime", kind=KIND_MODEL_SWITCH}`（N22）。
    pub model: Option<String>,
    /// 只读根：可信层的 skill 目录、可信的配置目录和项目的 `.git`（清单和顺序由调用方定，命令行的见 `11-cli.md#open` 第 10 步）。交给 Env，也原样放进各扩展的 `AssembleCtx.ro_roots`；不在日志里，重新打开时要重新给（G5）。
    pub ro_roots: Vec<PathBuf>,
    /// 钩子 2 汇总是 `Ask` 时怎么办，不在日志里，重新打开时要重新给（G6、R11 第 4 步）。
    pub ask: AskMode,
}

/// 钩子 2 汇总是 `Ask` 时怎么办（G6、R11 第 4 步）：`suspend | deny`，默认 `suspend`。
/// 闸门执行器第 4 步读它；agent-std 的权限档 `ask` 键用同一个类型，命令行把权限档里的值传进 `SessionConfig.ask`。
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum AskMode {
    /// 停下等批准（默认）。
    #[default]
    Suspend,
    /// 按拒绝，理由固定为 `approval is not available in this session`（G6）。
    Deny,
}

/// `send`、`resume`、`cancel`（`Session` 上的和 `RuntimeHandle` 上的）的错误（4.2）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CallError {
    /// 内核拒绝（T16），什么都没落。
    Rejected(Reject),
    /// 运行时出错：钩子 3 在 `send` 上失败（R7）、会话已经停掉（R13）、会话没在本进程里打开等。
    Failed(RuntimeError),
}

/// 运行时的错误（4.2、R13、R14、4.4、第 8 节）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum RuntimeError {
    /// 存储出错，含 `Locked`（RT11）、`UnsupportedLogVersion`（S6）、`BadSessionId`（G12）。
    Store(StoreError),
    /// 指定的 Env 起不来，会话不开（R14）。
    Env(EnvError),
    /// 名字表里查不到（4.4、5.3 规矩 4）。
    UnknownName {
        /// 哪张表。
        table: String,
        /// 查不到的名字。
        name: String,
    },
    /// 装配失败，报出是哪个扩展（第 8 节：MCP 服务起不来或握手超时）。
    Assemble {
        /// 扩展名。
        name: String,
        /// 原因。
        message: String,
    },
    /// 会话已经停掉（R13：append 失败），只能重新 `open`。
    Stopped {
        /// 原因。
        message: String,
    },
    /// 这个会话没在本进程里打开（句柄用，RT11）。
    NotOpen {
        /// 会话编号。
        id: SessionId,
    },
    /// 钩子 3 在 send 进来的内容上出错（R7），什么都没落。
    Withheld {
        /// 原因。
        message: String,
    },
}
```

| 调用 | 前提 | 效果 | 错误 |
|---|---|---|---|
| 1 `Runtime::start(cfg)` | 编号合法、没打开、存储里还没有（或者有、但日志是空的：上次 `start` 在 `SessionStarted` 落盘之前中断，这次接手它，`05-runtime-driver.md#assemble` 第 12、13 步） | 装配、建会话、落 `SessionStarted`（seq 1）和装配记录，起驱动任务。返回时第一步已处理完（含钩子 4 和 `Settled`） | `Store(BadSessionId)`、`Store(Locked)`、`UnknownName`、`Env`、`Assemble`、`Store(Exists)`、`Store(e)` |
| 2 `Runtime::open(store, id, over)` | 会话存在、没被打开 | 读日志、折叠、重新装配，落装配记录、（换了模型时）`model_switch`，发 `Recover`。返回时这一步已处理完 | `Store(BadSessionId)`、`Store(Locked)`、`Store(NotFound)`、`Store(Corrupt)`、`Store(UnsupportedLogVersion)`、`UnknownName`、`Env`、`Assemble` |
| 3 `Runtime::list(store)` | 无 | 列出存储里有事件的会话 | `UnknownName{table: "stores"}`、`Store(e)` |
| 4 `Session::send(inbound, request_id)` | 会话没停掉 | 钩子 3 → 交内核 T1；接受时消息已落盘、订阅方已收到、钩子 4 已调完才返回 `Ok(接受点)` | `Rejected(r)`、`Failed(Withheld)`、`Failed(Stopped)`、`Failed(Store)` |
| 5 `Session::resume(cause)` | 会话没停掉 | 交内核 T6、T12、T13；接受时返回 `Ok(接受点)` | `Rejected(r)`、`Failed(Stopped)` |
| 6 `Session::cancel(mode)` | 会话没停掉 | 交内核 T9–T11；`Now`、`End` 时驱动中止在途的事；接受时返回 `Ok(接受点)` | `Rejected(r)`、`Failed(Stopped)` |
| 7 `Session::subscribe(from)` | 无 | 先补 `seq >= from` 的落盘事件，再接实时的；`from <= 1` 且驱动未停时先给装配警告（`Progress::Warning`），再给补发的事件；流上的 `head()`、`settled()` 是登记那一刻取的两个值（{#update}） | 流里给 `Err(Stopped)`（见 {#update}） |
| `Session::status()` | 无 | 对外状态，不等、不出错；驱动停掉后是最后一次折叠出的状态 | 无 |

- `send`、`resume`、`cancel` 的返回值是 `Result<Seq, CallError>`。`Ok(a)` 的 `a` 是接受点：这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内，也含因它落的 `hook_failed`（`05-runtime-driver.md#driver` 第 10.3 步）；一条没落，例如重复 `request_id` 的 `send`，就是原来的最后一条），见 `05-runtime-driver.md#driver` 第 10.4 步。等这条命令的结果只有一种等法：`05-runtime-driver.md#wait`（在订阅流上读，见过的最大 seq 不小于接受点之后读到的第一条 `Settled` 才算数）。
- `start` 的步骤和每一步的错误见 `05-runtime-driver.md#assemble`；`open` 见 `05-runtime-driver.md#recover`。
- 已经打开的会话再 `open`（本进程或别的进程）：`Store(Locked{id})`。运行时先查自己的表，查到就直接返回，不碰锁文件。`Overrides` 只在真正打开时生效（RT11）。
- 本进程里要共用一个会话：克隆 `Session`，或者用运行时句柄按编号调。
- 驱动停掉之后还拿着 `Session`：`status()` 照旧；`send`、`resume`、`cancel` 返回 `Failed(Stopped{message})`；`subscribe` 的流第一项是 `Err(Stopped{message})`，然后结束。
- 关掉一个没结束的会话（`close`）：Phase 1 不提供。

`SessionConfig`：

| 字段 | 含义 | 记进日志 |
|---|---|---|
| `id` | 会话编号；`None` 用 `IdGen::session_id()` 生成。必须过 `is_session_id` | `SessionStarted.session` |
| `store` | 存储表里的名字（Phase 1 是 `jsonl`） | 否 |
| `root` | Env 的根目录，交给 Env 工厂；`SessionStarted.root` 记的是 `Env::root()` 返回的规范路径 | 是 |
| `ro_roots` | 只读根：可信层的 skill 目录、可信的配置目录和项目的 `.git`（清单和顺序由调用方定，命令行的见 `11-cli.md#open` 第 10 步）。交给 Env 工厂，也原样放进各扩展的 `AssembleCtx.ro_roots` | 否 |
| `names` | 装配用到的名字 | `SessionStarted.names` |
| `limits` | 预算上限 | `SessionStarted.limits` |
| `labels` | 标签 | `SessionStarted.labels` |
| `ask` | 钩子 2 汇总是 `Ask` 时：`suspend` 停下等批准，`deny` 按拒绝 | 否 |

`Overrides`（`open` 用）：

| 字段 | 含义 |
|---|---|
| `model` | 换模型：和当前条目不同时，先查模型表（查不到是 `UnknownName{table: "models", name}`），再落一条 `Custom{owner: "runtime", kind: "model_switch", data: {"from": <旧>, "to": <新>}}`；和当前相同什么都不落 |
| `ro_roots` | 只读根，同 `SessionConfig.ro_roots`：交给 Env 工厂，也原样放进各扩展的 `AssembleCtx.ro_roots`；不在日志里，每次打开重新给 |
| `ask` | 同 `SessionConfig.ask`，不在日志里，每次打开重新给 |
| `root` | 调用方期望的项目根（已经是真实路径）；`Some(want)` 时 `open` 要求 `real_path(SessionStarted.root) == want`，否则 `WrongRoot{session_root, cwd_root}`；`None` 不查，给嵌入的调用方 |

“当前条目”：日志里最后一条 `model_switch` 的 `to`；没有就是 `SessionStarted.names.model`。

构造参数 `RuntimeParts`：`registry` 六张代码类的表；`models` 模型表；`prompts` 提示词表；`clock`、`ids`、`secrets` 见 RT1；`diagnostics` 诊断出口，`None` 不出诊断；`options.ext` 各扩展的 `[ext.<名字>]` 原样；`options.abort_grace_ms` 中止宽限（`[limits]` 没有这个键，调用方给 2000）；`options.truncate` 是 `[limits] tool_output_max_lines`、`tool_output_max_bytes`（默认 2000、51200）。

默认的三样（`SystemClock`、`RandomIds`、`EnvSecrets`）的行为见 `05-runtime-driver.md#links`。

## 4 更新流 {#update}

`Update`、`Progress`、`Command` 是内核 `wire.rs` 的类型，运行时重新导出：

<!-- include: crates/agent-kernel/src/wire.rs -->
```rust
//! 对外的命令和更新：库、命令行 `--json`、以后的宿主接口共用一套。

use crate::prelude::*;

/// 调用方能发的命令。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum Command {
    /// 发一条消息，对应 `Input::Send`。
    Send {
        /// 要落成 `Inbound` 的消息。
        inbound: InboundDraft,
        /// 去重编号：见过就接受但不产生事件。
        #[serde(default, skip_serializing_if = "Option::is_none")]
        request_id: Option<String>,
    },
    /// 继续，对应 `Input::Resume`。
    Resume {
        /// 怎么继续：`Continue`、`Approval{of, decisions}`、`Budget{limits}`。
        cause: ResumeCause,
    },
    /// 停，对应 `Input::Cancel`。
    Cancel {
        /// 怎么停。
        mode: CancelMode,
    },
}

impl From<Command> for Input {
    /// 三个命令一一对应调用方的三种输入。
    fn from(command: Command) -> Input {
        match command {
            Command::Send {
                inbound,
                request_id,
            } => Input::Send {
                inbound,
                request_id,
            },
            Command::Resume { cause } => Input::Resume { cause },
            Command::Cancel { mode } => Input::Cancel { mode },
        }
    }
}

/// 订阅方收到的更新。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
#[non_exhaustive]
#[allow(
    clippy::large_enum_variant,
    reason = "事件是这个枚举的主要内容；把它装箱只会让每条事件多一次分配"
)]
pub enum Update {
    /// 已落盘的事件。
    Event {
        /// 那条事件。
        event: Event,
    },
    /// 不落盘的进度。
    Progress {
        /// 进度内容。
        progress: Progress,
    },
    /// 会话停稳了。
    Settled {
        /// 停稳时的对外状态。
        status: Status,
    },
    /// 订阅方太慢，丢了更新。
    Lagged {
        /// 自己从这个序号重读。
        resume_from: Seq,
    },
}

/// 不落盘的进度。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
#[non_exhaustive]
pub enum Progress {
    /// 模型的增量。
    ModelDelta {
        /// 增量文字。
        text: String,
        /// true 表示是思考内容。
        thinking: bool,
    },
    /// 工具的输出片段。
    ToolOutput {
        /// 哪个调用。
        call: CallId,
        /// 输出片段。
        text: String,
    },
    /// 警告。
    Warning {
        /// 警告内容。
        message: String,
    },
    /// 扩展自己的进度。
    Custom {
        /// 哪个扩展。
        owner: String,
        /// 种类。
        kind: String,
        /// 数据。
        data: Json,
    },
}
```

`Update` 四种：

| 变体 | 什么时候发 |
|---|---|
| `Event{event}` | 每条落盘的事件一条，按 seq；补发的落盘事件也是这种 |
| `Progress{progress}` | 不落盘的进度，见下表 |
| `Settled{status}` | 驱动循环每处理完一封信（信里的输入被接受还是被拒都算）查一次：欠着一条停稳通知（见下面第 1 条）、信箱空、没有在途的事（钩子 4 也已调完）→ 发一条，带当时的对外状态 |
| `Lagged{resume_from}` | 订阅方太慢、丢了更新：这一条之后流结束；拿 `resume_from` 重新 `subscribe` |

`Progress` 四种：

| 变体 | 谁产生 | 内容 |
|---|---|---|
| `ModelDelta{text, thinking}` | `CallModel` 执行器转发 `ModelDelta::Text`（`thinking: false`）、`ModelDelta::Thinking`（`thinking: true`） | 增量原文 |
| `ToolOutput{call, text}` | `Exec` 执行器转发 `ToolCtx.progress` 交来的片段；有扩展声明 `redacts` 时不发 | 片段原文 |
| `Warning{message}` | `CallModel` 执行器收到 `ModelDelta::Retry` 时 | `model call failed (<class>); retrying in <秒>s (attempt <n>)` |
| `Custom{owner, kind, data}` | Phase 1 没有接口产生它，运行时不发 | 无 |

`Settled` 的规矩（RT7）：
1. 驱动记一个标记“欠一条停稳通知”：任何输入被接受（命令、effect 回报、`emit`、内部输入；落没落事件都算，重复 `request_id` 的 `send` 也算）就置成欠；每处理完一封信（不管接受还是拒绝）都查一次，欠着、在途数是 0、信箱空 → 在快照锁里清掉标记并发一条 `Settled`。被拒的输入自己不引出 `Settled`（不碰标记），但不妨碍补发之前欠下的那条（例如最后一个回报被接受时信箱里排着一个会被拒的 `cancel`；`Cancel{Now}` 中止之后模型调用回来的回报被拒成 `Stale`）。步骤见 `05-runtime-driver.md#driver` 第 7、10.1、12 步。同一个状态可能连着发几次：当成“此刻停稳了”，不当成“状态变了”。
2. `start`、`open` 返回前第一步已处理完；那时停稳了的话，那条 `Settled` 已经发过（没有订阅方），标记是不欠。`Settled` 不带归属（扩展在会话空闲时 `emit`、调用方自己发的 `cancel` 都会多出一条），所以不许用“先 `subscribe`、再发命令、读到下一条 `Settled` 为止”等命令的结果；等法只有 `05-runtime-driver.md#wait` 一种（用命令返回的接受点和订阅流的 `head()`）。
3. `subscribe` 补完落盘事件之后不补发 `Settled`。订阅流另有两个登记那一刻取的只读值，整个流的生命期里不变：`head() -> Seq` 是那一刻日志里最后一条已落盘事件的 seq；`settled() -> Option<&Status>` 是 `Some(状态)` 表示那一刻不欠（登记之前接受的输入该发的 `Settled` 都已经发过），`None` 表示欠着（这一轮的 `Settled` 一定会到这条订阅上，除非先收到 `Lagged` 或流先结束）。订阅时驱动已经停了：`head()`、`settled()` 照同一条规矩取（快照在驱动停了以后还在）：标记不欠是 `Some(最后一次折叠出的状态)`，欠着（例如驱动在一轮中途落盘失败）是 `None`，这条流第一项就是 `Err(Stopped{message})`。见 `05-runtime-driver.md#subscribe`。

`Lagged` 的处理：
1. 订阅方的缓冲是 1024 条更新（事件、进度、停稳合计）。
2. 落后超过缓冲时，流给一条 `Ok(Lagged{resume_from})` 后结束（下一次 `next()` 是 `None`）。`resume_from` = 这个流已经交出的最后一条事件的 seq 加 1；一条事件都没交出时是 `max(from, 1)`。
3. 调用方原样调 `subscribe(resume_from)` 接着读：不会漏事件，也不会重复。丢掉的 `Progress` 和 `Settled` 不补；正在等一条命令的结果时，先看新流的 `settled()`（`05-runtime-driver.md#wait` 第 4 步）。

流的结束：
- 驱动停掉（落盘失败、驱动 panic、会话被丢掉）：先把已经发出的更新交完，再给一条 `Err(RuntimeError::Stopped{message})`，然后 `None`。
- 订阅时驱动已经停掉：第一项就是 `Err(Stopped{message})`，然后 `None`，不补事件。

## 5 运行时的错误 {#errors}

`CallError`（`send`、`resume`、`cancel` 和句柄上的同名方法）：

| 变体 | 含义 | 调用方该怎么办 |
|---|---|---|
| `Rejected(reject)` | 内核拒绝，什么都没落。`reject` 的含义见 `01-kernel-types.md` | 按 `reject` 处理：`Ended` 不再发；`Stale` 忽略；`NothingToResume`、`NothingRunning`、`AlreadyStopped` 当成提示 |
| `Failed(error)` | 运行时出错，见下表 | 见下表 |

`RuntimeError`：

| 变体 | 含义 | 谁产生 | 调用方该怎么办 |
|---|---|---|---|
| `Store(e)` | 存储出错。含 `Locked`（已被打开）、`Exists`（编号已用，日志不空）、`NotFound`、`BadSessionId`（编号不合 G12）、`Corrupt`、`UnsupportedLogVersion`、`BlobQuota`、`Io` | `start`、`open`、`list`；`send` 的内容入口 | `Locked`：等别人关掉或换编号；`Exists`：换编号或 `open`；别的报给用户 |
| `Env(e)` | 指定的 Env 起不来（根目录不对、找不到 shell），会话不开 | `start`、`open` | 报给用户，改配置 |
| `UnknownName{table, name}` | 名字表里查不到。`table` 是 `stores`、`models`、`providers`、`envs`、`compactors`、`tools`、`extensions`、`prompts`，或 `effort`（思考强度不是 `off`、`low`、`medium`、`high`） | `start`、`open`、`list` | 报给用户，改配置或名字 |
| `Assemble{name, message}` | 装配失败：哪个扩展、原因 | `start`、`open` | 报给用户 |
| `Stopped{message}` | 会话的驱动已停掉（落盘失败、驱动 panic、会话被丢掉），只能重新 `open` | 驱动停掉之后的 `send`、`resume`、`cancel`、订阅流；运行时已经没了的句柄 `start`、`open` | 重新 `open` |
| `NotOpen{id}` | 会话没在本进程里打开 | 运行时句柄 | 先 `open` |
| `WrongRoot{session_root, cwd_root}` | 日志里的会话根和调用方期望的项目根不一样，或日志里的根目录已经解析不了（`open` 查） | `open` | 到 `session_root` 那个目录再跑；目录不在就恢复它或新开会话 |
| `Withheld{message}` | 钩子 3 在 `send` 进来的内容上出错，内容被扣下，什么都没落。`message` 是 `05-runtime-driver.md#hooks` 出错原文表里给 `Withheld` 的整句，三种之一：`extension <名字>: before_persist failed: <m>`、`extension <名字>: before_persist panicked: <m>`、`extension <名字>: before_persist timed out after <ms> ms` | `send`（经 `Failed(Withheld{message})`），句柄上的 `send` 同样 | 报给用户；这条消息没发出去，改了内容或扩展配置再发 |

- 钩子 3 在 `send` 的消息上出错：`send` 返回 `Err(Failed(Withheld{message}))`（`05-runtime-driver.md#ingest`）。
- `Stopped.message` 的原文见 `05-runtime-driver.md#strings`。

## 6 testkit 假件清单 {#testkit}

`testkit` 只在 feature `testkit` 后面，全部是冻结的真实现。每个假件的行为以源文件的文档注释为准；运行时的卡的测试都靠它们。

<!-- include: crates/agent-runtime/src/testkit/mod.rs -->
```rust
//! 测试件（R19）：只在 `testkit` feature 后面，只有内存里的假件，不含 HTTP。
//!
//! 照脚本回答的假 Provider、照脚本回答的假工具、照脚本回答的假压缩器、内存 Store、假 Env、假时钟和固定编号、收集诊断的
//! 出口、测钩子用的扩展、Store 一致性测试套件、装配（`assemble`，装配卡的测试直接调），外加造上下文、模型增量出口、
//! 调模型的口、不经 `Runtime` 起会话、直接造订阅的函数（在 `ctx.rs`）：这些类型是 `#[non_exhaustive]`（R1），
//! 别的包的测试只能经这里拿到。进程输出的出口用公开的 `OutputSink::channel`，不在这里。
//!
//! 照脚本回答的假件（`FakeProvider`、`FakeTool`、`MemEnv` 的 `exec`）脚本用完就 panic，可运行时把调用放在自己的任务里跑、
//! 还会接住 panic（R10），脚本写短了不一定让测试失败。所以测试结束时断言调用次数或 `remaining() == 0`。

pub mod chaos;
mod copy_stats;
mod ctx;
mod diag_log;
mod fake_clock;
mod fake_compactor;
mod fake_provider;
mod fake_tool;
mod fixture_ext;
pub mod leaks;
mod mem_env;
mod mem_store;
pub mod probe;
mod store_suite;

pub use crate::assemble::{assemble, Assembled};
pub use copy_stats::{dispatch_log, take_copy_stats, CopyStats};
pub use ctx::{
    assemble_ctx, compact_ctx, delta_sink, effect_ctx, emitter, hook_ctx, model_caller,
    progress_sink, spawn_session, tool_ctx, tool_usage, update_stream, DeltaLog, EmitLog,
    ProgressLog,
};
pub use diag_log::DiagLog;
pub use fake_clock::{FakeClock, FixedIds};
pub use fake_compactor::{CompactCall, FakeCompactor};
pub use fake_provider::{FakeProvider, FakeReply};
pub use fake_tool::{FakeAction, FakeInspect, FakeRun, FakeTool};
pub use fixture_ext::{FixtureExt, FixturePlan, HookPoint};
pub use mem_env::{ExecScript, MemEnv};
pub use mem_store::MemStore;
pub use store_suite::run_store_suite;

/// AUD11 的有界作用域与分号接口（P1-X47 定接口，P15-X01 填第 11 条）。
/// 一次调用一个编号，重试另起一个分号；作用域关掉以后不再发号。
pub struct Scope {
    session: String,
    generation: u64,
    next: std::sync::atomic::AtomicU64,
    closed: std::sync::atomic::AtomicBool,
    limit: u64,
}

impl Scope {
    pub fn new(session: impl Into<String>, generation: u64) -> Self {
        Scope {
            session: session.into(),
            generation,
            next: std::sync::atomic::AtomicU64::new(1),
            closed: std::sync::atomic::AtomicBool::new(false),
            limit: 1 << 20,
        }
    }

    pub fn session(&self) -> &str {
        &self.session
    }

    pub fn generation(&self) -> u64 {
        self.generation
    }

    pub fn next_seq(&self) -> Option<u64> {
        use std::sync::atomic::Ordering;
        if self.closed.load(Ordering::SeqCst) {
            return None;
        }
        let value = self.next.fetch_add(1, Ordering::SeqCst);
        if value > self.limit {
            return None;
        }
        Some(value)
    }

    pub fn close(&self) {
        use std::sync::atomic::Ordering;
        self.closed.store(true, Ordering::SeqCst);
    }

    pub fn is_closed(&self) -> bool {
        use std::sync::atomic::Ordering;
        self.closed.load(Ordering::SeqCst)
    }
}
```

<!-- include: crates/agent-runtime/src/testkit/ctx.rs -->
```rust
//! 造上下文和小类型的函数（R19）：`ToolCtx`、`HookCtx`、`AssembleCtx`、`CompactCtx`、`EffectCtx`、模型增量出口、调模型的口，
//! 不经 `Runtime` 起会话的 `spawn_session`、直接造订阅的 `update_stream`，
//! 以及看工具交出了什么的几个观察口（进度、`emit`、`add_usage`）。这些类型是 `#[non_exhaustive]`（R1），
//! 别的包的测试只能经这里拿到；拿到以后公开字段可以直接改（例如 `ctx.cancel = source.token()`）。
//!
//! 固定值：会话编号一律是 `test-session`，`tool_ctx` 的调用编号是 `c3_0`（格式 `c<助手消息的 seq>_<序号>`，3.1）。
//! 这里造的东西都不连真的运行时，不读真实时间，不联网。

use std::collections::BTreeMap;
use std::sync::{Arc, Mutex, OnceLock};

use async_trait::async_trait;
use tokio::sync::{broadcast, mpsc};

use agent_kernel::{
    CallId, CancelMode, Event, InboundDraft, Input, Json, Reject, Seq, SessionId, State, Status,
    TruncateLimits, Update, Usage,
};

use crate::driver::{self, DriverStart};
use crate::effect_ctx::EffectCtx;
use crate::handles::{
    lock_unpoisoned, Blobs, CancelSource, CancelToken, DeltaOut, DeltaSink, EmitLink, Emitter,
    ModelCaller, ModelLink, ProgressOut, ProgressSink, RuntimeHandle, RuntimeLink,
};
use crate::registry::Table;
use crate::runtime::{
    AskMode, CallError, Clock, Overrides, RuntimeError, SecretError, Secrets, Session,
    SessionConfig,
};
use crate::subscribe::UpdateStream;
use crate::testkit::fake_provider::FakeProvider;
use crate::traits::{
    AssembleCtx, Caps, CompactCtx, CompactError, CompactionDraft, Compactor, Compat, Env, HookCtx,
    KeyRef, ModelDelta, ModelEntry, ModelError, ModelMessage, ModelRequest, ModelResponse, Price,
    Provider, Store, Timeouts, ToolCtx, WriterLock,
};

/// 测试出口记下的增量，按到达顺序（R19）。
pub type DeltaLog = Arc<Mutex<Vec<ModelDelta>>>;

/// 测试出口记下的工具进度，按到达顺序（R19）。
pub type ProgressLog = Arc<Mutex<Vec<String>>>;

/// 测试用 `Emitter` 记下的 `(kind, data)`，按调用顺序（R19）。
pub type EmitLog = Arc<Mutex<Vec<(String, Json)>>>;

/// 这里造的上下文用的会话编号。
const TEST_SESSION: &str = "test-session";

/// `tool_ctx` 用的调用编号。
const TEST_CALL: &str = "c3_0";

/// 会话编号 `test-session`。
fn test_session() -> SessionId {
    SessionId(TEST_SESSION.to_string())
}

/// 造一个工具上下文（R3、RT6）：
/// - `session` 是 `test-session`，`call` 是 `c3_0`，`env` 是传进来的。
/// - `blobs` 是 `Blobs::new(store, test-session)`：存、读 `store` 里 `test-session` 这个会话的内容块，规矩见 `Blobs`
///   （所以测试要先在 `store` 里建这个会话，再把引用内容块的事件追加进日志）。
/// - `cancel` 永远不会取消（发送端随即丢掉）；要测取消就换掉：`ctx.cancel = source.token()`。
/// - `progress` 收下就丢；要看工具交了什么，换成 `progress_sink()` 的。
/// - `emit` 收下就丢，每次都返回 `Ok(())`；要看交了什么，换成 `emitter()` 的。
/// - `rt` 句柄不连真的运行时：每个方法都返回 `NotOpen`，不 panic。`start(cfg)` 是 `NotOpen{id: cfg.id}`，`cfg.id` 为空时
///   是 `NotOpen{id: ""}`（空编号）；`open`、`subscribe`、`status` 是 `NotOpen{id}`；`send`、`continue_`、`cancel` 是
///   `Failed(NotOpen{id})`。
/// - 还没报过用量：`tool_usage(&ctx)` 是 `None`。
pub fn tool_ctx(env: Arc<dyn Env>, store: Arc<dyn Store>) -> ToolCtx {
    let session = test_session();
    ToolCtx {
        blobs: Blobs::new(store, session.clone()),
        session,
        call: CallId(TEST_CALL.to_string()),
        env,
        cancel: CancelSource::new().token(),
        progress: ProgressSink::channel(1).0,
        emit: Emitter {
            link: Arc::new(LogEmit { log: None }),
        },
        rt: RuntimeHandle {
            link: Arc::new(Detached),
        },
        usage: Arc::new(Mutex::new(None)),
    }
}

/// 工具到现在为止经 `add_usage` 报的用量，已经按 `add_usage` 的规矩加总（R2）；没报过是 `None`。
/// `ToolCtx` 的克隆共用同一份，所以把 `ctx.clone()` 交给工具、留着原来的这个来看。
pub fn tool_usage(ctx: &ToolCtx) -> Option<Usage> {
    lock_unpoisoned(&ctx.usage).clone()
}

/// 造一个工具进度出口（R19）：交进来的不丢，按顺序记进返回的列表。测工具用：`ctx.progress = sink`。
pub fn progress_sink() -> (ProgressSink, ProgressLog) {
    let log: ProgressLog = Arc::new(Mutex::new(Vec::new()));
    (
        ProgressSink {
            out: ProgressOut::Log(Arc::clone(&log)),
        },
        log,
    )
}

/// 造一个发 `CustomEmit` 的口（R19）：每次 `emit` 都按顺序把 `(kind, data)` 记进返回的列表，返回 `Ok(())`。
/// 测工具或扩展用：`ctx.emit = emitter`。
pub fn emitter() -> (Emitter, EmitLog) {
    let log: EmitLog = Arc::new(Mutex::new(Vec::new()));
    (
        Emitter {
            link: Arc::new(LogEmit {
                log: Some(Arc::clone(&log)),
            }),
        },
        log,
    )
}

/// 造一个钩子上下文（R4）：会话编号是 `test-session`，`state` 原样放进去（只读）。
pub fn hook_ctx(state: State, env: Arc<dyn Env>) -> HookCtx {
    HookCtx {
        session: test_session(),
        state: Arc::new(state),
        env,
    }
}

/// 造一个装配上下文（4.4、R17）：会话编号是 `test-session`，`config`、`own_events` 原样放进去；`ro_roots` 是空的，
/// 要用的测试自己改这个字段。
pub fn assemble_ctx(env: Arc<dyn Env>, config: Json, own_events: Vec<Event>) -> AssembleCtx {
    AssembleCtx {
        session: test_session(),
        config,
        env,
        ro_roots: Vec::new(),
        own_events,
    }
}

/// 造一个压缩器上下文（R21）：会话编号是 `test-session`，别的字段原样放进去；`model` 一般用 `model_caller` 造。
pub fn compact_ctx(
    cuts: Vec<Seq>,
    force: bool,
    view: Vec<ModelMessage>,
    usage: Option<Usage>,
    model: ModelCaller,
) -> CompactCtx {
    CompactCtx {
        session: test_session(),
        cuts,
        force,
        view,
        usage,
        model,
    }
}

/// 造一个模型增量出口（R19）：交进来的增量不丢，按顺序记进返回的列表，测 Provider 用。
pub fn delta_sink() -> (DeltaSink, DeltaLog) {
    let log: DeltaLog = Arc::new(Mutex::new(Vec::new()));
    (
        DeltaSink {
            out: DeltaOut::Log(Arc::clone(&log)),
        },
        log,
    )
}

/// 造一个调模型的口（R19）：每次 `call` 都转给 `provider.stream`，测压缩器用（配 `FakeProvider` 看它请求了哪个条目）。
/// 发出去的 `ModelRequest`：
/// - `model` 是传进来的条目名，`None` 时是 `fake`；`system`、`messages` 原样；`tools` 为空；`images` 为空；`effort` 为 `None`。
/// - `entry` 是固定的假条目：`vendor`、`protocol`、`id` 都是 `fake`，`base_url` 为空串，`key` 是 `{ env = "FAKE_API_KEY" }`，
///   `window` 为 0，价格全是 0（`above` 为 `None`），`caps` 全是 false，`compat` 是默认值，`options` 为空，`timeouts` 是默认值。
/// - `models` 是空表；`secrets` 对任何引用都返回 `fake-key`。
/// - `sink` 不连任何接收端：增量丢掉。
///
/// 取消信号永远不会取消，所以 `FakeReply::UntilCancelled` 经这里调会一直不回。
pub fn model_caller(provider: Arc<dyn Provider>) -> ModelCaller {
    ModelCaller {
        link: Arc::new(ProviderLink { provider }),
    }
}

/// 造一个执行器上下文（R9），测四个执行器和驱动用；拿到以后公开字段可以直接改。默认值：
/// - `session` 是 `test-session`；`store`、`env` 是传进来的；`log` 空；`state` 是 `State::new()`；`system` 是空串；
///   `tools`、`extensions` 空。
/// - `compactor` 总回 `Ok(None)`（不压）；要看它收到了什么、按脚本压，换成 `FakeCompactor`。
/// - `provider` 是 `FakeProvider::new(vec![])`（一被调就 panic：脚本是空的）；`model` 是 `fake`；`entry` 是 `model_caller`
///   文档里那个假条目；`models` 是空表；`secrets` 对任何引用都返回 `fake-key`；`effort` 是 `None`。
/// - `model_caller` 对任何取消信号都造 `model_caller(那个空的 FakeProvider)`。
/// - `rt` 什么都不连（同 `tool_ctx`）。
/// - `updates` 是 `broadcast::channel(1024)` 的发送端（接收端随即丢掉）；测试用 `ctx.updates.subscribe()` 看进度。
/// - `diagnostics` 是 `None`；`cancel` 永远不会取消；`abort_grace_ms` 是 2000；`truncate` 是
///   `{max_lines: 2000, max_bytes: 51200}`；`ask` 是 `Suspend`；`redacts` 是 `false`。
pub fn effect_ctx(env: Arc<dyn Env>, store: Arc<dyn Store>) -> EffectCtx {
    let provider = Arc::new(FakeProvider::new(Vec::new()));
    let caller_provider: Arc<dyn Provider> = provider.clone();
    EffectCtx {
        session: test_session(),
        store,
        env,
        log: Arc::new(Vec::new()),
        state: Arc::new(State::new()),
        system: String::new(),
        tools: Arc::new(BTreeMap::new()),
        extensions: Arc::new(Vec::new()),
        compactor: Arc::new(NeverCompact),
        provider,
        model: "fake".to_string(),
        entry: fake_entry(),
        models: Arc::new(Table::new()),
        secrets: Arc::new(FakeSecrets),
        effort: None,
        model_caller: Arc::new(move |_: CancelToken| model_caller(Arc::clone(&caller_provider))),
        rt: RuntimeHandle {
            link: Arc::new(Detached),
        },
        updates: broadcast::channel(1024).0,
        diagnostics: None,
        cancel: CancelSource::new().token(),
        abort_grace_ms: 2000,
        truncate: TruncateLimits {
            max_lines: 2000,
            max_bytes: 51200,
        },
        ask: AskMode::Suspend,
        redacts: false,
    }
}

/// 不经 `Runtime` 起一个会话的驱动（4.3），驱动卡的测试用：建容量 64 的信箱，`on_exit` 什么都不做，其余原样交给驱动的
/// `spawn`。`started` 有值就先直接落盘（`start` 的做法），再依次处理 `inputs`；结果同 `spawn`：第一步里 `append` 失败是
/// `Store(e)`，第一步里 panic 是 `Stopped{message}`。
pub async fn spawn_session(
    ctx: EffectCtx,
    lock: WriterLock,
    started: Option<Event>,
    inputs: Vec<Input>,
    clock: Arc<dyn Clock>,
) -> Result<Session, RuntimeError> {
    let (mailbox, inbox) = mpsc::channel(64);
    driver::spawn(DriverStart {
        ctx,
        lock,
        mailbox,
        inbox,
        started,
        inputs,
        clock,
        on_exit: Box::new(|| {}),
    })
    .await
}

/// 直接造一个订阅（RT8），订阅卡的单测用：参数原样交给 `UpdateStream::new`（含义见那里）。
pub fn update_stream(
    backlog: Vec<Event>,
    from: Seq,
    live: Option<broadcast::Receiver<Update>>,
    stopped: Arc<OnceLock<String>>,
    head: Seq,
    settled: Option<Status>,
) -> UpdateStream {
    UpdateStream::new(backlog, from, live, stopped, head, settled)
}

/// `effect_ctx` 用的压缩器：总回 `Ok(None)`（不压）。
struct NeverCompact;

#[async_trait]
impl Compactor for NeverCompact {
    /// 回 `Ok(None)`。
    async fn maybe_compact(
        &self,
        ctx: &CompactCtx,
    ) -> Result<Option<CompactionDraft>, CompactError> {
        let _ = ctx;
        Ok(None)
    }
}

/// 测试件的 `Emitter` 背后：有列表就记进去，都返回 `Ok(())`。
struct LogEmit {
    /// 记到哪里；`None` 是收下就丢。
    log: Option<EmitLog>,
}

#[async_trait]
impl EmitLink for LogEmit {
    /// 记下 `(kind, data)`（有列表的话），返回 `Ok(())`。
    async fn emit(&self, kind: String, data: Json) -> Result<(), Reject> {
        if let Some(log) = &self.log {
            lock_unpoisoned(log).push((kind, data));
        }
        Ok(())
    }
}

/// 测试件的运行时句柄背后：什么都不连，每个方法都是 `NotOpen`。
struct Detached;

#[async_trait]
impl RuntimeLink for Detached {
    /// `NotOpen{id: cfg.id}`，`cfg.id` 为空时是空编号。
    async fn start(&self, cfg: SessionConfig) -> Result<SessionId, RuntimeError> {
        Err(RuntimeError::NotOpen {
            id: cfg.id.unwrap_or_default(),
        })
    }

    /// `NotOpen{id}`。
    async fn open(
        &self,
        store: &str,
        id: &SessionId,
        over: Overrides,
    ) -> Result<SessionId, RuntimeError> {
        let _ = (store, over);
        Err(RuntimeError::NotOpen { id: id.clone() })
    }

    /// `Failed(NotOpen{id})`。
    async fn send(
        &self,
        id: &SessionId,
        inbound: InboundDraft,
        request_id: Option<String>,
    ) -> Result<Seq, CallError> {
        let _ = (inbound, request_id);
        Err(CallError::Failed(RuntimeError::NotOpen { id: id.clone() }))
    }

    /// `Failed(NotOpen{id})`。
    async fn continue_(&self, id: &SessionId) -> Result<Seq, CallError> {
        Err(CallError::Failed(RuntimeError::NotOpen { id: id.clone() }))
    }

    /// `Failed(NotOpen{id})`。
    async fn cancel(&self, id: &SessionId, mode: CancelMode) -> Result<Seq, CallError> {
        let _ = mode;
        Err(CallError::Failed(RuntimeError::NotOpen { id: id.clone() }))
    }

    /// `NotOpen{id}`。
    fn subscribe(&self, id: &SessionId, from: Seq) -> Result<UpdateStream, RuntimeError> {
        let _ = from;
        Err(RuntimeError::NotOpen { id: id.clone() })
    }

    /// `NotOpen{id}`。
    fn status(&self, id: &SessionId) -> Result<Status, RuntimeError> {
        Err(RuntimeError::NotOpen { id: id.clone() })
    }
}

/// 测试件的 `ModelCaller` 背后：拼一个假请求转给 Provider（见 `model_caller`）。
struct ProviderLink {
    /// 转给谁。
    provider: Arc<dyn Provider>,
}

#[async_trait]
impl ModelLink for ProviderLink {
    /// 拼好假请求，调 `provider.stream`，取消信号永远不会取消。
    async fn call(
        &self,
        model: Option<String>,
        system: String,
        messages: Vec<ModelMessage>,
    ) -> Result<ModelResponse, ModelError> {
        let req = ModelRequest {
            sink: DeltaSink::channel(1).0,
            model: model.unwrap_or_else(|| "fake".to_string()),
            entry: fake_entry(),
            models: Arc::new(Table::new()),
            secrets: Arc::new(FakeSecrets),
            effort: None,
            system,
            tools: Vec::new(),
            messages,
            images: BTreeMap::new(),
        };
        self.provider.stream(req, CancelSource::new().token()).await
    }
}

/// `model_caller` 用的假模型条目（值见 `model_caller`）。
fn fake_entry() -> ModelEntry {
    ModelEntry {
        vendor: "fake".to_string(),
        protocol: "fake".to_string(),
        id: "fake".to_string(),
        base_url: String::new(),
        key: KeyRef::Env("FAKE_API_KEY".to_string()),
        window: 0,
        price: Price {
            input: 0,
            output: 0,
            cache_read: 0,
            cache_write: 0,
            above: None,
        },
        caps: Caps {
            images: false,
            parallel_tools: false,
            thinking: false,
        },
        compat: Compat::default(),
        options: BTreeMap::new(),
        timeouts: Timeouts::default(),
    }
}

/// `model_caller` 用的假秘密来源：对任何引用都返回 `fake-key`。
struct FakeSecrets;

impl Secrets for FakeSecrets {
    /// 返回 `fake-key`。
    fn get(&self, key: &KeyRef) -> Result<String, SecretError> {
        let _ = key;
        Ok("fake-key".to_string())
    }
}
```

<!-- include: crates/agent-runtime/src/testkit/fake_provider.rs -->
```rust
//! 照脚本回答的假 Provider（R19）：不联网，按顺序一次调用用掉一条应答，记下收到的每个请求。

use std::collections::VecDeque;
use std::sync::Mutex;

use async_trait::async_trait;

use agent_kernel::FailClass;

use crate::handles::{lock_unpoisoned, CancelToken, DeltaSink};
use crate::traits::{ModelDelta, ModelError, ModelRequest, ModelResponse, Provider};

/// 假 Provider 的一次应答（R19）：按顺序一次调用用掉一条。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum FakeReply {
    /// 先把这些增量按顺序交给请求里的 `sink`，再交这条回答。不看取消：已经取消了也照样回答（R10 允许被中止的调用回 `ModelDone`）。
    /// 每交一条增量就让出一次（`tokio::task::yield_now`），给同一个运行时里的接收端一个取走的机会，像真的流一样一条条到；
    /// 出口还是可丢的（R1），接收端不取，攒满了照样丢最旧的。
    Respond {
        /// 增量。
        deltas: Vec<ModelDelta>,
        /// 回答。
        response: ModelResponse,
    },
    /// 立刻返回这个错误（`class` 可以是任何一种，用来测各种 `ModelError`）。
    Fail {
        /// 错误。
        error: ModelError,
    },
    /// 一直不回，直到收到取消，然后返回 `ModelError{class: Cancelled, message: "cancelled", usage: None}`（测 R10）。
    /// 调用时已经取消了就立刻返回这个错误。`CancelSource` 被丢掉而没取消过，就永远不回。
    UntilCancelled,
    /// 永远不回（`std::future::pending`），也不看取消：测运行时自己的时限和中止宽限（R10），例如 Provider 不理取消时
    /// 驱动等满 `abort_grace_ms` 就当它被中止。请求照常先记下。
    Hang,
}

/// 照脚本回答的假 Provider（R19）。`Send + Sync`，放进 `Arc` 同时交给运行时（或 `testkit::model_caller`）和测试自己。
///
/// 每次 `stream` 先记下请求，再取脚本的下一条应答（两步在同一把锁里做，并发调用也是第 k 个请求配第 k 条应答）。
/// 脚本用完再被调用算测试写错：panic，消息是 `FakeProvider: script exhausted (call <n>)`，`<n>` 是这是第几次调用，从 1 数起。
///
/// 运行时把调用放在自己的任务里跑，还会接住 panic（R10），所以脚本写短了不一定让测试失败。测试结束时要断言调用次数
/// （`requests().len()`）或 `remaining() == 0`。
#[non_exhaustive]
pub struct FakeProvider {
    /// 脚本和收到的请求。
    state: Mutex<ProviderState>,
}

/// `FakeProvider` 里会变的东西。
struct ProviderState {
    /// 还没用掉的应答。
    script: VecDeque<FakeReply>,
    /// 收到的请求，按顺序。
    requests: Vec<ModelRequest>,
}

impl FakeProvider {
    /// 用一份脚本造一个假 Provider（R19）。
    pub fn new(script: Vec<FakeReply>) -> FakeProvider {
        FakeProvider {
            state: Mutex::new(ProviderState {
                script: script.into(),
                requests: Vec::new(),
            }),
        }
    }

    /// 到现在为止收到的全部请求，按顺序（R19），含脚本用完那一次。记下的请求里 `sink` 换成了一个不连任何接收端的出口：
    /// 记录不拖住调用方的 `DeltaReceiver`（调用一返回，原来的 `sink` 就随请求丢掉，接收端能收到 `None`）。别的字段原样。
    pub fn requests(&self) -> Vec<ModelRequest> {
        lock_unpoisoned(&self.state).requests.clone()
    }

    /// 脚本里还没用掉的应答条数（R19）。测试结束时断言它是 0，就知道脚本正好用完。
    pub fn remaining(&self) -> usize {
        lock_unpoisoned(&self.state).script.len()
    }
}

#[async_trait]
impl Provider for FakeProvider {
    /// 先记下请求，再取脚本的下一条应答，照 `FakeReply` 的说明回答（R19）。
    async fn stream(
        &self,
        req: ModelRequest,
        cancel: CancelToken,
    ) -> Result<ModelResponse, ModelError> {
        let mut recorded = req.clone();
        recorded.sink = DeltaSink::channel(1).0;
        let (reply, call_number) = {
            let mut state = lock_unpoisoned(&self.state);
            state.requests.push(recorded);
            (state.script.pop_front(), state.requests.len())
        };
        let Some(reply) = reply else {
            panic!("FakeProvider: script exhausted (call {call_number})");
        };
        match reply {
            FakeReply::Respond { deltas, response } => {
                for delta in deltas {
                    req.sink.delta(delta);
                    tokio::task::yield_now().await;
                }
                Ok(response)
            }
            FakeReply::Fail { error } => Err(error),
            FakeReply::UntilCancelled => {
                cancel.cancelled().await;
                Err(ModelError {
                    class: FailClass::Cancelled,
                    message: "cancelled".to_string(),
                    usage: None,
                })
            }
            FakeReply::Hang => std::future::pending::<Result<ModelResponse, ModelError>>().await,
        }
    }
}
```

<!-- include: crates/agent-runtime/src/testkit/fake_tool.rs -->
```rust
//! 照脚本回答的假工具（R19）：名字、参数 Schema、`inspect` 怎么答都是给定的，`run` 按顺序一次调用用掉一条脚本，
//! 记下每次调用的编号和参数。驱动、闸门、执行器、并行分波、崩溃点的测试都用它，不用各自手写工具。

use std::collections::VecDeque;
use std::sync::Mutex;

use async_trait::async_trait;

use agent_kernel::{CallId, CallInfo, Json, ToolOutcome, Usage};

use crate::handles::lock_unpoisoned;
use crate::traits::{Tool, ToolCtx, ToolSpec};

/// 假工具的 `inspect` 怎么答（R11、RT12）：每次调用都一样，不看参数。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum FakeInspect {
    /// 返回 `Ok(这份事实)`。要测分波，就造几个 `CallInfo` 不同的假工具（例如一个 `Exclusive`、一个 `Shared`、两个
    /// `Keyed` 键相同或不同）。
    Info(CallInfo),
    /// 返回 `Err(这段文字)`：参数不合法，闸门答 `Invalid`（R11）。
    Error(String),
    /// panic，消息是 `FakeTool <名字>: scripted inspect panic`：测运行时接住 `inspect` 的 panic。
    Panic,
}

/// 假工具这一次怎么回答（R19、R10）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum FakeAction {
    /// 直接返回这个结果，不看取消。
    Return {
        /// 结果。
        outcome: ToolOutcome,
    },
    /// 一直等到取消信号（`ctx.cancel`），再返回这个结果；调用时已经取消了就立刻返回。`CancelSource` 被丢掉而没取消过，
    /// 就永远不回。
    UntilCancelled {
        /// 取消以后返回的结果。
        outcome: ToolOutcome,
    },
    /// 不理取消，永远不返回：测中止时宽限期满、丢掉它报 `Unknown`（R10）。
    IgnoreCancel,
    /// panic，消息是 `FakeTool <名字>: scripted panic (call <n>)`，`<n>` 是这是第几次 `run`，从 1 数起：测运行时接住工具的
    /// panic、记 `Unknown`（R10）。
    Panic,
}

/// 假工具一次 `run` 的脚本（R19）：先按顺序交 `progress`，再报 `usage`，最后照 `action` 回答。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct FakeRun {
    /// 按顺序交给 `ctx.progress` 的进度片段（R16）；不要就空着。每交一段就让出一次（`tokio::task::yield_now`），给同一个
    /// 运行时里的接收端一个取走的机会；出口还是可丢的（R1）。
    pub progress: Vec<String>,
    /// 经 `ctx.add_usage` 报的用量（R2）；不报是 `None`。
    pub usage: Option<Usage>,
    /// 怎么回答。
    pub action: FakeAction,
}

/// 照脚本回答的假工具（R19）。`Send + Sync`，放进 `Arc` 同时交给运行时（工具表或扩展的装配）和测试自己。
///
/// - `spec()`：`name` 和 `parameters` 是 `new` 时给的，`description` 是 `fake tool <名字>`，`annotations` 是 `None`。
/// - `inspect(args)`：不看参数，照 `new` 时给的 `FakeInspect` 答，不记录、不用脚本。
/// - `run(ctx, args)`：先记下 `(ctx.call, args)`，再取脚本的下一条，照 `FakeRun` 的说明做。所以 panic、不回的那几次也在
///   记录里。脚本用完再被调用算测试写错：panic，消息是 `FakeTool <名字>: script exhausted (call <n>)`。
///
/// 运行时把工具放在自己的任务里跑，还会接住 panic（R10），所以脚本写短了不一定让测试失败：测试结束时要断言调用次数
/// （`runs().len()`）或 `remaining() == 0`。
#[non_exhaustive]
pub struct FakeTool {
    /// 工具名。
    name: String,
    /// 参数的 JSON Schema。
    parameters: Json,
    /// `inspect` 怎么答。
    inspect: FakeInspect,
    /// 脚本和调用记录。
    state: Mutex<FakeToolState>,
}

/// `FakeTool` 里会变的东西。
struct FakeToolState {
    /// 还没用掉的脚本。
    script: VecDeque<FakeRun>,
    /// 每次 `run` 的调用编号和参数，按顺序。
    runs: Vec<(CallId, Json)>,
}

impl FakeTool {
    /// 用名字、参数 Schema、`inspect` 怎么答和一份脚本造一个假工具（R19）。
    pub fn new(
        name: &str,
        parameters: Json,
        inspect: FakeInspect,
        script: Vec<FakeRun>,
    ) -> FakeTool {
        FakeTool {
            name: name.to_string(),
            parameters,
            inspect,
            state: Mutex::new(FakeToolState {
                script: script.into(),
                runs: Vec::new(),
            }),
        }
    }

    /// 到现在为止每次 `run` 的调用编号和参数，按调用顺序（R19），含 panic、不回、脚本用完的那几次。
    pub fn runs(&self) -> Vec<(CallId, Json)> {
        lock_unpoisoned(&self.state).runs.clone()
    }

    /// 脚本里还没用掉的条数（R19）。测试结束时断言它是 0，就知道脚本正好用完。
    pub fn remaining(&self) -> usize {
        lock_unpoisoned(&self.state).script.len()
    }
}

#[async_trait]
impl Tool for FakeTool {
    /// 名字、`fake tool <名字>`、参数 Schema，没有 annotations（4.1）。
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: self.name.clone(),
            description: format!("fake tool {}", self.name),
            parameters: self.parameters.clone(),
            annotations: None,
        }
    }

    /// 不看参数，照 `new` 时给的 `FakeInspect` 答（R11）。
    fn inspect(&self, args: &Json) -> Result<CallInfo, String> {
        let _ = args;
        match &self.inspect {
            FakeInspect::Info(info) => Ok(info.clone()),
            FakeInspect::Error(text) => Err(text.clone()),
            FakeInspect::Panic => panic!("FakeTool {}: scripted inspect panic", self.name),
        }
    }

    /// 记下这次调用，取脚本的下一条：交进度、报用量，再照 `action` 回答（R2、R10）。
    async fn run(&self, ctx: ToolCtx, args: Json) -> ToolOutcome {
        let (next, call_number) = {
            let mut state = lock_unpoisoned(&self.state);
            state.runs.push((ctx.call.clone(), args));
            (state.script.pop_front(), state.runs.len())
        };
        let Some(script) = next else {
            panic!(
                "FakeTool {}: script exhausted (call {call_number})",
                self.name
            );
        };
        for chunk in &script.progress {
            ctx.progress.output(chunk);
            tokio::task::yield_now().await;
        }
        if let Some(usage) = script.usage {
            ctx.add_usage(usage);
        }
        match script.action {
            FakeAction::Return { outcome } => outcome,
            FakeAction::UntilCancelled { outcome } => {
                ctx.cancel.cancelled().await;
                outcome
            }
            FakeAction::IgnoreCancel => std::future::pending::<ToolOutcome>().await,
            FakeAction::Panic => panic!(
                "FakeTool {}: scripted panic (call {call_number})",
                self.name
            ),
        }
    }
}
```

<!-- include: crates/agent-runtime/src/testkit/fixture_ext.rs -->
```rust
//! 测钩子用的扩展（R19、R6、R7）：按计划回答四个钩子点，记下每次被调到时看到的东西。

use std::sync::Mutex;

use async_trait::async_trait;

use agent_kernel::{Block, Event, GoneReason, InboundDraft};

use crate::handles::lock_unpoisoned;
use crate::traits::{
    AssembleCtx, Assembly, CallView, ContentSource, ExtError, Extension, HookCtx, Verdict,
};

/// 钩子点（4.1、R6）：`before_model`、`before_tool`、`before_persist`、`on_event`。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum HookPoint {
    /// 钩子 1。
    BeforeModel,
    /// 钩子 2。
    BeforeTool,
    /// 钩子 3。
    BeforePersist,
    /// 钩子 4。
    OnEvent,
}

/// 测钩子用的扩展要怎么回答（R6、R7）。`FixturePlan::default()` 是“什么都不做”：交空的装配、不注入、放行、原样返回。
#[derive(Clone, Default)]
pub struct FixturePlan {
    /// `assemble` 交出什么（每次交一份克隆）。
    pub assembly: Assembly,
    /// 钩子 1 每轮注入什么（每次交一份克隆）。
    pub inject: Vec<InboundDraft>,
    /// 钩子 2 答什么；没有就放行，`Allow{reason: ""}`。
    pub verdict: Option<Verdict>,
    /// 钩子 3：true 就把内容里的每一块都换成一块 `Gone{Redacted}`（块数不变；空内容还是空的）。
    pub redact: bool,
    /// 这些钩子点报错（R7）：返回 `Err(ExtError{message: "fixture <名字>: <方法名> failed"})`，不 panic
    /// （`<方法名>` 是 `before_model`、`before_tool`、`before_persist`、`on_event`）。
    pub fail: Vec<HookPoint>,
    /// 这些钩子点一直不回，直到调用方超时把它丢掉（R7）。同一个钩子点同时在 `hang` 和 `fail` 里，按 `hang` 算。
    pub hang: Vec<HookPoint>,
}

/// 测钩子用的扩展（R19）。`Send + Sync`，放进 `Arc` 同时交给运行时（扩展表）和测试自己。
///
/// 每个钩子点被调到时，先记下来（`hook_calls` 和各自的记录），再照计划处理 `hang`、`fail`，最后照计划回答。
/// 所以超时、报错的那几次也在记录里。它从不 panic。
#[non_exhaustive]
pub struct FixtureExt {
    /// 扩展名。
    name: String,
    /// 计划。
    plan: FixturePlan,
    /// 被调到的钩子点，按顺序。
    hook_calls: Mutex<Vec<HookPoint>>,
    /// `assemble` 收到的上下文，按顺序。
    assembled: Mutex<Vec<AssembleCtx>>,
    /// 钩子 2 收到的调用，按顺序。
    tool_views: Mutex<Vec<CallView>>,
    /// 钩子 3 收到的来源和内容，按顺序。
    persist_inputs: Mutex<Vec<(ContentSource, Vec<Block>)>>,
    /// 钩子 4 收到的事件，按顺序。
    seen: Mutex<Vec<Event>>,
}

impl FixtureExt {
    /// 用名字和计划造一个扩展（R19）。名字就是 `Extension::name` 的返回值，也出现在报错消息里。
    pub fn new(name: &str, plan: FixturePlan) -> FixtureExt {
        FixtureExt {
            name: name.to_string(),
            plan,
            hook_calls: Mutex::new(Vec::new()),
            assembled: Mutex::new(Vec::new()),
            tool_views: Mutex::new(Vec::new()),
            persist_inputs: Mutex::new(Vec::new()),
            seen: Mutex::new(Vec::new()),
        }
    }

    /// 钩子 4 看到的全部事件，按顺序（R6）。
    pub fn seen(&self) -> Vec<Event> {
        lock_unpoisoned(&self.seen).clone()
    }

    /// 四个钩子点被调到的顺序（R6），每调一次记一条，含报错和不回的那几次。`assemble` 不在里面（见 `assembled`）。
    pub fn hook_calls(&self) -> Vec<HookPoint> {
        lock_unpoisoned(&self.hook_calls).clone()
    }

    /// `assemble` 每次收到的上下文，按顺序（4.4、R17）：看运行时交了哪张配置表、哪些自己以前落过的事件。
    pub fn assembled(&self) -> Vec<AssembleCtx> {
        lock_unpoisoned(&self.assembled).clone()
    }

    /// 钩子 2 每次收到的调用，按顺序（R6、R11）：看有效参数、`inspect` 报的事实，以及取最严时后面的扩展有没有被调到。
    pub fn tool_views(&self) -> Vec<CallView> {
        lock_unpoisoned(&self.tool_views).clone()
    }

    /// 钩子 3 每次收到的来源和内容（遮盖之前的），按顺序（R6、R8）：看钩子 3 是不是按顺序串起来的。
    pub fn persist_inputs(&self) -> Vec<(ContentSource, Vec<Block>)> {
        lock_unpoisoned(&self.persist_inputs).clone()
    }

    /// 记下一次钩子点调用；照计划，`hang` 就一直不回，否则 `fail` 时返回 true。
    async fn enter(&self, point: HookPoint) -> bool {
        lock_unpoisoned(&self.hook_calls).push(point);
        if self.plan.hang.contains(&point) {
            std::future::pending::<()>().await;
        }
        self.plan.fail.contains(&point)
    }

    /// 计划里要报错的那个钩子点返回的错误：`fixture <名字>: <方法名> failed`。
    fn failure(&self, method: &str) -> ExtError {
        ExtError {
            message: format!("fixture {}: {method} failed", self.name),
        }
    }
}

#[async_trait]
impl Extension for FixtureExt {
    /// 扩展名（5.3）：`new` 时给的名字。
    fn name(&self) -> &str {
        &self.name
    }

    /// 记下上下文，交出计划里的装配（4.4）。不报错、不挂起（`hang`、`fail` 管不到它）。
    async fn assemble(&self, ctx: &AssembleCtx) -> Result<Assembly, ExtError> {
        lock_unpoisoned(&self.assembled).push(ctx.clone());
        Ok(self.plan.assembly.clone())
    }

    /// 钩子 1：按计划不回、报错，或注入 `plan.inject`（R6、R7）。
    async fn before_model(&self, ctx: &HookCtx) -> Result<Vec<InboundDraft>, ExtError> {
        let _ = ctx;
        if self.enter(HookPoint::BeforeModel).await {
            return Err(self.failure("before_model"));
        }
        Ok(self.plan.inject.clone())
    }

    /// 钩子 2：记下调用；按计划不回、报错，或答 `plan.verdict`（没有就 `Allow{reason: ""}`）（R6、R7）。
    async fn before_tool(&self, ctx: &HookCtx, call: &CallView) -> Result<Verdict, ExtError> {
        let _ = ctx;
        lock_unpoisoned(&self.tool_views).push(call.clone());
        if self.enter(HookPoint::BeforeTool).await {
            return Err(self.failure("before_tool"));
        }
        Ok(self.plan.verdict.clone().unwrap_or(Verdict::Allow {
            reason: String::new(),
        }))
    }

    /// 钩子 3：记下来源和内容；按计划不回、报错，或遮盖（`redact`）、原样返回（R8、R7）。
    async fn before_persist(
        &self,
        ctx: &HookCtx,
        src: ContentSource,
        content: Vec<Block>,
    ) -> Result<Vec<Block>, ExtError> {
        let _ = ctx;
        lock_unpoisoned(&self.persist_inputs).push((src, content.clone()));
        if self.enter(HookPoint::BeforePersist).await {
            return Err(self.failure("before_persist"));
        }
        if self.plan.redact {
            Ok(vec![
                Block::Gone {
                    reason: GoneReason::Redacted,
                };
                content.len()
            ])
        } else {
            Ok(content)
        }
    }

    /// 钩子 4：记下事件；按计划不回、报错（R6、R7）。
    async fn on_event(&self, ctx: &HookCtx, event: &Event) -> Result<(), ExtError> {
        let _ = ctx;
        lock_unpoisoned(&self.seen).push(event.clone());
        if self.enter(HookPoint::OnEvent).await {
            return Err(self.failure("on_event"));
        }
        Ok(())
    }
}
```

<!-- include: crates/agent-runtime/src/testkit/mem_env.rs -->
```rust
//! 假 Env（R19）：文件在内存里，`exec` 照预先排好的脚本回答，路径只做字面上的处理；符号链接用 `alias` 模拟。

use std::collections::{BTreeMap, VecDeque};
use std::ops::Range;
use std::path::{Component, Path, PathBuf};
use std::sync::Mutex;

use async_trait::async_trait;

use agent_kernel::Access;

use crate::handles::{lock_unpoisoned, CancelToken, OutputSink};
use crate::testkit::mem_store::byte_range;
use crate::traits::{
    DirEntry, Env, EnvError, ExecSpec, ExecStatus, FileKind, FileMeta, OutputStream,
};

/// 假 Env（R19）：根目录和只读根只是名字，文件都在内存里。`Send + Sync`，放进 `Arc<dyn Env>` 交给运行时或上下文，
/// 测试自己也拿着同一个 `Arc` 放文件、排 `exec` 的脚本、看收到的 `exec` 参数。
///
/// 路径（R14、G5）：
/// - 规范写法：去掉 `.`，`..` 退一级（在 `/` 上退不动就停在 `/`），只看字面，不碰真的文件系统。根目录和只读根在造的时候
///   也这样规范一遍。
/// - 别名（`alias`）：规范以后，落在某个别名下面（含别名本身）的路径，把这段前缀换成别名指向的真实路径，再做下面的事。
/// - `resolve(path, access)`：相对路径接在根目录后面，绝对路径原样，再规范、换别名。落在某个只读根下面（含只读根本身）：
///   `access = Read` 返回它，`Write` 是 `ReadOnly{path}`；否则落在根目录下面（含根目录本身）返回它；都不是是
///   `OutsideRoot{path}`。只读根放在根目录里面时，只读根优先。“下面”按路径的段比，`/work2` 不在 `/work` 下面。
///   错误里的 `path` 是传进来的原样。
/// - `read`、`write`、`metadata`、`read_dir`：照 `Env` 的约定，`path` 应当是 `resolve` 过的；这里不再查根目录，
///   只把它接在根目录后面（绝对路径不变）再规范、换别名，然后查内存里的文件。
///
/// 文件和目录：
/// - 文件就是 `insert_file`、`write` 放进去的那些路径。
/// - 目录是隐含的：根目录、只读根，以及它们和任何文件的上级，都算存在的目录。写文件不要求上级目录事先存在。
/// - 一个路径不会既是文件又是目录：往目录上写文件、往文件下面写文件都是 `Io` 错误。
#[non_exhaustive]
pub struct MemEnv {
    /// 根目录，规范过。
    root: PathBuf,
    /// 只读根，规范过。
    ro_roots: Vec<PathBuf>,
    /// 文件、别名、排好的 `exec` 脚本、收到的 `exec` 参数。
    state: Mutex<MemEnvState>,
}

/// `MemEnv::exec` 的脚本里的一条（R19）：按顺序一次调用用掉一条。用 `MemEnv::push_script` 排进去。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ExecScript {
    /// 把 `segments` 按顺序交给 `out`，再返回 `status`。不看取消。
    Finish {
        /// 交给 `out` 的输出段，按顺序，每段标明是标准输出还是标准错误；空的段也照交。
        segments: Vec<(OutputStream, Vec<u8>)>,
        /// 返回的状态。
        status: ExecStatus,
    },
    /// 先把 `segments` 按顺序交完，再一直等到取消，然后返回 `status`（真 Env 被取消时整组杀掉，所以一般把 `status.cancelled`
    /// 设成 true）。调用时已经取消了，交完就立刻返回。`CancelSource` 被丢掉而没取消过，就永远不回。
    UntilCancelled {
        /// 交给 `out` 的输出段，按顺序；空的段也照交。
        segments: Vec<(OutputStream, Vec<u8>)>,
        /// 取消以后返回的状态。
        status: ExecStatus,
    },
    /// 立刻返回这个错误（例如 `Spawn`：程序起不来），什么都不交。
    Fail {
        /// 错误。
        error: EnvError,
    },
}

/// `MemEnv` 里会变的东西。
struct MemEnvState {
    /// 文件：规范过的路径 → 内容。
    files: BTreeMap<PathBuf, Vec<u8>>,
    /// 别名：规范过的路径 → 规范过的真实路径。
    aliases: Vec<(PathBuf, PathBuf)>,
    /// 排好的 `exec` 脚本，按顺序一次用掉一条。
    execs: VecDeque<ExecScript>,
    /// 收到的 `exec` 参数，按顺序。
    specs: Vec<ExecSpec>,
}

impl MemEnv {
    /// 用一个根目录造一个空的假 Env，没有只读根（R19）。
    pub fn new(root: PathBuf) -> MemEnv {
        MemEnv::with_ro_roots(root, Vec::new())
    }

    /// 用一个根目录和几个只读根造一个空的假 Env（R19、G5）：测“只读根只许读”用。
    pub fn with_ro_roots(root: PathBuf, ro_roots: Vec<PathBuf>) -> MemEnv {
        MemEnv {
            root: normalize(&root),
            ro_roots: ro_roots.into_iter().map(|r| normalize(&r)).collect(),
            state: Mutex::new(MemEnvState {
                files: BTreeMap::new(),
                aliases: Vec::new(),
                execs: VecDeque::new(),
                specs: Vec::new(),
            }),
        }
    }

    /// 放一个文件（R19）：相对路径接在根目录后面，绝对路径原样（可以放进只读根），再规范；已有的整份覆盖。
    /// 和 `write` 一样不许和目录冲突，冲突了算测试写错：panic，消息以 `MemEnv: cannot insert file` 开头。
    pub fn insert_file(&self, path: &str, bytes: Vec<u8>) {
        let mut state = lock_unpoisoned(&self.state);
        let key = self.key(&state, Path::new(path));
        let slot = self.check_file_slot(&state.files, &key, Path::new(path));
        if let Err(error) = slot {
            drop(state);
            panic!("MemEnv: cannot insert file {path}: {error:?}");
        }
        state.files.insert(key, bytes);
    }

    /// 排一条 `exec` 脚本（R19）：和下面两个方法排在同一个队列里，按顺序一次调用用掉一条。
    pub fn push_script(&self, entry: ExecScript) {
        lock_unpoisoned(&self.state).execs.push_back(entry);
    }

    /// 排一个 `exec` 的结果（R19）：等于 `push_script(Finish{segments, status})`，`segments` 是 `status.output` 的 `head`、`tail`
    /// 两段，都标成 `Stdout`，空的不要。
    pub fn push_exec(&self, status: ExecStatus) {
        let segments = [&status.output.head, &status.output.tail]
            .into_iter()
            .filter(|chunk| !chunk.is_empty())
            .map(|chunk| (OutputStream::Stdout, chunk.clone()))
            .collect();
        self.push_script(ExecScript::Finish { segments, status });
    }

    /// 排一个 `exec` 的错误（例如 `Spawn`：程序起不来）（R19）：等于 `push_script(Fail{error})`。
    pub fn push_exec_error(&self, error: EnvError) {
        self.push_script(ExecScript::Fail { error });
    }

    /// 脚本里还没用掉的条数（R19）。运行时把调用放在自己的任务里跑，还会接住 panic（R10），所以脚本写短了不一定让测试
    /// 失败：测试结束时要断言调用次数（`take_execs().len()`）或 `remaining() == 0`。
    pub fn remaining(&self) -> usize {
        lock_unpoisoned(&self.state).execs.len()
    }

    /// 加一个别名，模拟符号链接（R14、G5）：`path` 指向 `real`。两个都是相对路径接在根目录后面、绝对路径原样，再按字面规范。
    /// 之后每个路径（`resolve`、`read`、`write`、`metadata`、`read_dir`、`insert_file`）规范以后，落在 `path` 下面（含 `path`
    /// 本身）的，把这段前缀换成 `real`，再做别的检查：所以 `resolve` 返回的是换过的真实路径，越界、只读也按真实路径查。
    /// 几个别名都对得上时用段数最多的那个；只换一次，不追链。同一个 `path` 再加一次就换掉原来的。别名本身不算文件也不算
    /// 目录，`read_dir` 不列它。
    pub fn alias(&self, path: &str, real: &str) {
        let from = normalize(&self.root.join(path));
        let to = normalize(&self.root.join(real));
        let mut state = lock_unpoisoned(&self.state);
        state.aliases.retain(|(existing, _)| *existing != from);
        state.aliases.push((from, to));
    }

    /// 把到现在为止收到的 `exec` 参数按顺序全部取走（R19），含脚本用完那一次；取走以后再调只返回之后收到的。
    /// 参数原样：`command` 是 `Program` 还是 `Shell`、里面写的什么，都和传进来的一样，测试可以查工具起的是什么。
    /// 参数里的 `stdin` 接收端也在里面，测试可以读出工具往标准输入写了什么。
    pub fn take_execs(&self) -> Vec<ExecSpec> {
        std::mem::take(&mut lock_unpoisoned(&self.state).specs)
    }

    /// 内存里的键：接在根目录后面（绝对路径不变），再规范，再换别名（段数最多的那个，只换一次）。
    fn key(&self, state: &MemEnvState, path: &Path) -> PathBuf {
        let full = normalize(&self.root.join(path));
        let alias = state
            .aliases
            .iter()
            .filter(|(from, _)| full.starts_with(from))
            .max_by_key(|(from, _)| from.components().count());
        match alias {
            Some((from, to)) => match full.strip_prefix(from) {
                Ok(rest) => normalize(&to.join(rest)),
                Err(_) => full,
            },
            None => full,
        }
    }

    /// `key` 是不是一个（隐含的）目录：根目录、只读根，或者它们和任何文件的上级。
    fn is_dir(&self, files: &BTreeMap<PathBuf, Vec<u8>>, key: &Path) -> bool {
        std::iter::once(&self.root)
            .chain(self.ro_roots.iter())
            .any(|anchor| anchor.starts_with(key))
            || files
                .keys()
                .any(|file| file.as_path() != key && file.starts_with(key))
    }

    /// `key` 上能不能放文件：它是目录，或者它的某一级上级是文件，都不行（`Io`）。`shown` 是错误消息里显示的路径。
    fn check_file_slot(
        &self,
        files: &BTreeMap<PathBuf, Vec<u8>>,
        key: &Path,
        shown: &Path,
    ) -> Result<(), EnvError> {
        if self.is_dir(files, key) {
            return Err(EnvError::Io {
                message: format!("is a directory: {}", shown.display()),
            });
        }
        if let Some(parent) = key.ancestors().skip(1).find(|p| files.contains_key(*p)) {
            return Err(EnvError::Io {
                message: format!("not a directory: {}", parent.display()),
            });
        }
        Ok(())
    }
}

/// 把脚本里的输出段按顺序交给 `out`（攒满了就等）。
async fn send_segments(out: &OutputSink, segments: Vec<(OutputStream, Vec<u8>)>) {
    for (stream, chunk) in segments {
        out.output(stream, chunk).await;
    }
}

/// 只看字面的规范写法：去掉 `.`，`..` 退一级（退到 `/` 为止）。
fn normalize(path: &Path) -> PathBuf {
    let mut out = PathBuf::new();
    for component in path.components() {
        match component {
            Component::Prefix(_) | Component::RootDir => out.push(component.as_os_str()),
            Component::CurDir => {}
            Component::ParentDir => {
                out.pop();
            }
            Component::Normal(part) => out.push(part),
        }
    }
    out
}

#[async_trait]
impl Env for MemEnv {
    /// 根目录（4.1），规范过的。
    fn root(&self) -> &Path {
        &self.root
    }

    /// 只做字面上的拼接、换别名和越界检查（R14、G5），规则见类型的说明。
    fn resolve(&self, path: &str, access: Access) -> Result<PathBuf, EnvError> {
        let full = self.key(&lock_unpoisoned(&self.state), Path::new(path));
        if self.ro_roots.iter().any(|ro| full.starts_with(ro)) {
            return match access {
                Access::Read => Ok(full),
                Access::Write => Err(EnvError::ReadOnly {
                    path: path.to_string(),
                }),
            };
        }
        if full.starts_with(&self.root) {
            return Ok(full);
        }
        Err(EnvError::OutsideRoot {
            path: path.to_string(),
        })
    }

    /// 取脚本的下一条（4.1 `exec`）：先记下 `spec`，再照 `ExecScript` 的说明回答。交给 `out` 的段攒满了照样等（有背压，
    /// 和真 Env 一样），所以调用方要边跑边取，或者容量不小于段数。只有 `UntilCancelled` 看 `cancel`；不看 `spec` 里的命令
    /// （`Program` 和 `Shell` 一样对待）、目录、超时，也不记当前目录（D12 是真 Env 的事）。脚本用完了再被调用算测试写错：panic，消息是 `MemEnv: no scripted exec result left (call <n>)`，`<n>` 是这是
    /// 第几次调用，从 1 数起。
    async fn exec(
        &self,
        spec: ExecSpec,
        out: OutputSink,
        cancel: CancelToken,
    ) -> Result<ExecStatus, EnvError> {
        let (next, call_number) = {
            let mut state = lock_unpoisoned(&self.state);
            state.specs.push(spec);
            let call_number = state.specs.len();
            (state.execs.pop_front(), call_number)
        };
        let Some(entry) = next else {
            panic!("MemEnv: no scripted exec result left (call {call_number})");
        };
        match entry {
            ExecScript::Finish { segments, status } => {
                send_segments(&out, segments).await;
                Ok(status)
            }
            ExecScript::UntilCancelled { segments, status } => {
                send_segments(&out, segments).await;
                cancel.cancelled().await;
                Ok(status)
            }
            ExecScript::Fail { error } => Err(error),
        }
    }

    /// 读内存里的文件（4.1 `read`）：`range` 是字节偏移、左闭右开，超出末尾的部分不读，起点不小于终点读出空内容。
    /// 是目录是 `Io{"is a directory: <path>"}`；不存在是 `NotFound{path}`。
    async fn read(&self, path: &Path, range: Option<Range<u64>>) -> Result<Vec<u8>, EnvError> {
        let state = lock_unpoisoned(&self.state);
        let key = self.key(&state, path);
        if let Some(bytes) = state.files.get(&key) {
            return Ok(byte_range(bytes, range));
        }
        if self.is_dir(&state.files, &key) {
            return Err(EnvError::Io {
                message: format!("is a directory: {}", path.display()),
            });
        }
        Err(EnvError::NotFound {
            path: path.display().to_string(),
        })
    }

    /// 写内存里的文件（4.1 `write`）：整份覆盖，不存在就新建，上级目录不用事先存在。是目录是 `Io{"is a directory: <path>"}`；
    /// 某一级上级是文件是 `Io{"not a directory: <那个上级>"}`。
    async fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), EnvError> {
        let mut state = lock_unpoisoned(&self.state);
        let key = self.key(&state, path);
        self.check_file_slot(&state.files, &key, path)?;
        state.files.insert(key, bytes.to_vec());
        Ok(())
    }

    /// 查内存里的文件信息（4.1 `metadata`）：文件是 `File` 加字节数；目录是 `Dir`，`len` 为 0；都不是是 `NotFound{path}`。
    async fn metadata(&self, path: &Path) -> Result<FileMeta, EnvError> {
        let state = lock_unpoisoned(&self.state);
        let key = self.key(&state, path);
        if let Some(bytes) = state.files.get(&key) {
            return Ok(FileMeta {
                kind: FileKind::File,
                len: bytes.len() as u64,
            });
        }
        if self.is_dir(&state.files, &key) {
            return Ok(FileMeta {
                kind: FileKind::Dir,
                len: 0,
            });
        }
        Err(EnvError::NotFound {
            path: path.display().to_string(),
        })
    }

    /// 列内存里的目录（4.1 `read_dir`）：直接下级，每个名字一条，按名字排序；下级是文件为 `File`，否则为 `Dir`。
    /// 是文件是 `Io{"not a directory: <path>"}`；不存在是 `NotFound{path}`。
    async fn read_dir(&self, path: &Path) -> Result<Vec<DirEntry>, EnvError> {
        let state = lock_unpoisoned(&self.state);
        let key = self.key(&state, path);
        if state.files.contains_key(&key) {
            return Err(EnvError::Io {
                message: format!("not a directory: {}", path.display()),
            });
        }
        if !self.is_dir(&state.files, &key) {
            return Err(EnvError::NotFound {
                path: path.display().to_string(),
            });
        }
        let mut children: BTreeMap<String, FileKind> = BTreeMap::new();
        let anchors = std::iter::once(&self.root).chain(self.ro_roots.iter());
        for candidate in state.files.keys().chain(anchors) {
            let Ok(rest) = candidate.strip_prefix(&key) else {
                continue;
            };
            let Some(first) = rest.components().next() else {
                continue;
            };
            let name = first.as_os_str().to_string_lossy().into_owned();
            let kind = if state.files.contains_key(&key.join(&name)) {
                FileKind::File
            } else {
                FileKind::Dir
            };
            children.insert(name, kind);
        }
        Ok(children
            .into_iter()
            .map(|(name, kind)| DirEntry { name, kind })
            .collect())
    }
}
```

<!-- include: crates/agent-runtime/src/testkit/mem_store.rs -->
```rust
//! 内存 Store（R19）：守 `Store` 接口和 R13、D1、G12、RT11 的全部约定，不碰磁盘。过 `run_store_suite` 的全部检查。

use std::collections::BTreeMap;
use std::ops::Range;
use std::sync::{Arc, Mutex};

use async_trait::async_trait;

use agent_kernel::{BlobRef, Event, GoneReason, Seq, SessionId, LOG_VERSION};

use crate::handles::{is_blob_hash, is_session_id, lock_unpoisoned};
use crate::traits::{BlobMeta, BlobRead, SessionMeta, Store, StoreError, WriterLock};

/// `MemStore::new()` 的单块上限：`[limits] blob_max_bytes` 的默认值（SEC12），16 MiB。
const DEFAULT_BLOB_MAX: u64 = 16_777_216;

/// `MemStore::new()` 的每个会话内容块总量上限：`[limits] blob_session_max_bytes` 的默认值（SEC12），1 GiB。
const DEFAULT_BLOB_QUOTA: u64 = 1_073_741_824;

/// 内存 Store（R19）。`Send + Sync`，放进 `Arc<dyn Store>` 交给运行时；测试自己也能拿着同一个 `Arc` 直接读写。
///
/// 每个方法的行为（和 `run_store_suite` 查的一致；`id` 先查格式，再查会话在不在）：
/// - 会话编号 `is_session_id` 说不行（不合 `[a-z0-9][a-z0-9_-]{0,63}`，或是 Windows 的保留设备名）：任何带编号的方法都是
///   `BadSessionId{id}`（G12）。
/// - 会话没建过：`lock`、`append`、`read`、`put_blob`、`get_blob` 都是 `NotFound{id}`。
/// - `create`：建一个空日志；已经有了是 `Exists{id}`。
/// - `lock`：同一个会话同时只给一把锁，别人拿着是 `Locked{id}`（RT11）；`WriterLock` 丢掉就放锁。`append` 不查锁
///   （接口说没拿锁就调行为不保证，这里的做法是照常追加，所以测试可以不拿锁直接往 `MemStore` 里放日志）。
/// - `append(id, expected, batch)`：日志里最后一条的 seq（空日志是 0）不等于 `expected`，或 `batch` 的 seq 不是从
///   `expected + 1` 起连续，都是 `Conflict{expected, actual: 最后一条的 seq}`，日志不变（整批要么都在要么都不在，R13）。
///   空的 `batch` 在 `expected` 对的时候什么都不做、返回 `Ok`。事件原样存，不看内容。
/// - `read(id, from)`：`seq >= from` 的事件，按 seq 升序（`from` 是 0 或 1 都是从头）；读到的事件里有 `v` 比 `LOG_VERSION`
///   大的，报第一条这样的事件的 `UnsupportedLogVersion{v}`（S6）。
/// - `list`：每个有事件的会话一条 `SessionMeta`，三项取自它的第一条事件；按 `started_at_ms` 升序，一样的按编号升序；
///   还没有事件的会话不列；第一条事件不是 `SessionStarted` 是 `Corrupt`。
/// - `put_blob`：hash 是内容的 sha256（64 位小写十六进制），`len` 是字节数，`media_type` 取自 `meta`；同一个会话里存过
///   一样的内容就不再占量。查的顺序同 `Store::put_blob`：编号格式、会话在不在、单块上限、总量上限。内容比单块上限长是
///   `BlobTooLarge{limit}`；新内容存进去会让这个会话的总量超过上限，是 `BlobQuota{limit}`；两种都什么都不存（D1、SEC12）。
/// - `get_blob(id, r, range)`：只看 `r.hash`。hash 格式不对是 `BadBlobHash{hash}`（G12）；这个会话没存过这块是
///   `Ok(Gone(NotKept))`（内容块按会话放，别的会话存的读不到，D1）；`range` 是字节偏移、左闭右开，超出末尾的部分不读，
///   起点不小于终点（或不小于长度）读出空内容；`None` 是整块。
///
/// 注入故障（R13）：`fail_append(n)` 让之后第 `n` 次 `append` 报错，测“追加失败，会话立刻停”；`panic_append(n)` 让之后
/// 第 `n` 次 `append` panic，测“落盘时 panic，驱动接住、会话停掉”。两个共用同一个 `append` 计数。
#[non_exhaustive]
pub struct MemStore {
    /// 全部会话；`WriterLock` 里的守卫也拿着它，丢掉时放锁。
    inner: Arc<Mutex<BTreeMap<SessionId, MemSession>>>,
    /// 单块上限（字节）。
    blob_max: u64,
    /// 每个会话内容块总量上限（字节）。
    blob_quota: u64,
    /// `append` 的调用次数和要报错、要 panic 的那一次。
    appends: Mutex<AppendFault>,
}

/// `append` 的计数：调过几次，第几次要报错、第几次要 panic（从造 `MemStore` 起数）。
struct AppendFault {
    /// 到现在为止 `append` 被调了几次，所有会话一起数。
    calls: u64,
    /// 第几次调用要报错；`None` 是不注入。
    fail_at: Option<u64>,
    /// 第几次调用要 panic；`None` 是不注入。
    panic_at: Option<u64>,
}

/// 一个会话在内存里的样子。
struct MemSession {
    /// 日志，按 seq 升序。
    events: Vec<Event>,
    /// 内容块：hash → 内容。
    blobs: BTreeMap<String, Vec<u8>>,
    /// `blobs` 里内容的总字节数。
    blob_bytes: u64,
    /// 写锁是否有人拿着。
    locked: bool,
}

/// `MemStore` 的写锁守卫：丢掉时把会话的 `locked` 清掉。
struct MemLockGuard {
    /// 和 `MemStore` 共用的会话表。
    inner: Arc<Mutex<BTreeMap<SessionId, MemSession>>>,
    /// 锁的是哪个会话。
    id: SessionId,
}

impl Drop for MemLockGuard {
    /// 放锁。
    fn drop(&mut self) {
        if let Some(session) = lock_unpoisoned(&self.inner).get_mut(&self.id) {
            session.locked = false;
        }
    }
}

impl MemStore {
    /// 空的内存 Store（R19）；两个上限取 SEC12 的默认值：单块 16777216 字节（`[limits] blob_max_bytes`），每个会话总量
    /// 1073741824 字节（`[limits] blob_session_max_bytes`）。
    pub fn new() -> MemStore {
        MemStore::with_blob_limits(DEFAULT_BLOB_MAX, DEFAULT_BLOB_QUOTA)
    }

    /// 空的内存 Store，两个上限照给的（R19、SEC12）：单块上限 `blob_max_bytes`，每个会话内容块总量上限
    /// `blob_session_max_bytes`，都按字节算，顺序和 `[limits]` 的两个键一样。测“超了上限 `put_blob` 报错”（D1）用。
    pub fn with_blob_limits(blob_max_bytes: u64, blob_session_max_bytes: u64) -> MemStore {
        MemStore {
            inner: Arc::new(Mutex::new(BTreeMap::new())),
            blob_max: blob_max_bytes,
            blob_quota: blob_session_max_bytes,
            appends: Mutex::new(AppendFault {
                calls: 0,
                fail_at: None,
                panic_at: None,
            }),
        }
    }

    /// 注入一次追加失败（R13）：从现在起数，第 `n` 次 `append`（从 1 数起，所有会话的调用一起数）不管参数是什么，都返回
    /// `Io{message: "MemStore: injected append failure"}`，什么都不存；之后的 `append` 照常。只管一次：再调一次就换成新的设定，
    /// `n` 是 0 等于不注入。
    pub fn fail_append(&self, n: u64) {
        let mut appends = lock_unpoisoned(&self.appends);
        let at = appends.calls.saturating_add(n);
        appends.fail_at = if n == 0 { None } else { Some(at) };
    }

    /// 注入一次追加时的 panic（R10、R13）：从现在起数，第 `n` 次 `append`（从 1 数起，和 `fail_append` 共用同一个计数，所有
    /// 会话的调用一起数）不管参数是什么都 panic，消息是 `MemStore: injected append panic`，什么都不存；之后的 `append` 照常。
    /// 只管一次：再调一次就换成新的设定，`n` 是 0 等于不注入。和 `fail_append` 落在同一次调用上时 panic 优先。panic 时不拿着
    /// 任何锁，之后照常能用。
    pub fn panic_append(&self, n: u64) {
        let mut appends = lock_unpoisoned(&self.appends);
        let at = appends.calls.saturating_add(n);
        appends.panic_at = if n == 0 { None } else { Some(at) };
    }

    /// 查编号格式和会话在不在，在就对它做 `f`。锁只在 `f` 里拿着，不跨 `.await`。
    fn with_session<T>(
        &self,
        id: &SessionId,
        f: impl FnOnce(&mut MemSession) -> Result<T, StoreError>,
    ) -> Result<T, StoreError> {
        check_session_id(id)?;
        let mut sessions = lock_unpoisoned(&self.inner);
        match sessions.get_mut(id) {
            Some(session) => f(session),
            None => Err(StoreError::NotFound { id: id.clone() }),
        }
    }
}

impl Default for MemStore {
    /// 同 `MemStore::new()`（R19）。
    fn default() -> MemStore {
        MemStore::new()
    }
}

#[async_trait]
impl Store for MemStore {
    /// 新建一个空会话（G12 查编号）；已经有了是 `Exists`。
    async fn create(&self, id: &SessionId) -> Result<(), StoreError> {
        check_session_id(id)?;
        let mut sessions = lock_unpoisoned(&self.inner);
        if sessions.contains_key(id) {
            return Err(StoreError::Exists { id: id.clone() });
        }
        sessions.insert(
            id.clone(),
            MemSession {
                events: Vec::new(),
                blobs: BTreeMap::new(),
                blob_bytes: 0,
                locked: false,
            },
        );
        Ok(())
    }

    /// 拿写锁；同一个会话别人拿着是 `Locked`（RT11）。
    async fn lock(&self, id: &SessionId) -> Result<WriterLock, StoreError> {
        self.with_session(id, |session| {
            if session.locked {
                return Err(StoreError::Locked { id: id.clone() });
            }
            session.locked = true;
            Ok(())
        })?;
        Ok(WriterLock::new(Box::new(MemLockGuard {
            inner: Arc::clone(&self.inner),
            id: id.clone(),
        })))
    }

    /// 追加一批，核对期望序号；不对是 `Conflict`，日志不变（R13）。`fail_append` 定的那一次报 `Io`。
    async fn append(
        &self,
        id: &SessionId,
        expected: Seq,
        batch: &[Event],
    ) -> Result<(), StoreError> {
        let (panics, injected) = {
            let mut appends = lock_unpoisoned(&self.appends);
            appends.calls = appends.calls.saturating_add(1);
            let panics = appends.panic_at == Some(appends.calls);
            if panics {
                appends.panic_at = None;
            }
            let hit = appends.fail_at == Some(appends.calls);
            if hit {
                appends.fail_at = None;
            }
            (panics, hit)
        };
        if panics {
            panic!("MemStore: injected append panic");
        }
        if injected {
            return Err(StoreError::Io {
                message: "MemStore: injected append failure".to_string(),
            });
        }
        self.with_session(id, |session| {
            let actual = session.events.last().map_or(0, |event| event.seq);
            let conflict = StoreError::Conflict { expected, actual };
            if expected != actual {
                return Err(conflict);
            }
            let mut want = expected;
            for event in batch {
                want = match want.checked_add(1) {
                    Some(next) => next,
                    None => return Err(conflict),
                };
                if event.seq != want {
                    return Err(conflict);
                }
            }
            session.events.extend_from_slice(batch);
            Ok(())
        })
    }

    /// 读 `seq >= from` 的事件；`v` 比 `LOG_VERSION` 大报 `UnsupportedLogVersion`（4.1 `read`、S6）。
    async fn read(&self, id: &SessionId, from: Seq) -> Result<Vec<Event>, StoreError> {
        self.with_session(id, |session| {
            let events: Vec<Event> = session
                .events
                .iter()
                .filter(|event| event.seq >= from)
                .cloned()
                .collect();
            match events.iter().find(|event| event.v > LOG_VERSION) {
                Some(newer) => Err(StoreError::UnsupportedLogVersion { v: newer.v }),
                None => Ok(events),
            }
        })
    }

    /// 列出全部有事件的会话，按 `started_at_ms` 再按编号升序（4.1 `list`）。
    async fn list(&self) -> Result<Vec<SessionMeta>, StoreError> {
        let sessions = lock_unpoisoned(&self.inner);
        let mut metas = Vec::new();
        for (id, session) in sessions.iter() {
            let Some(first) = session.events.first() else {
                continue;
            };
            match SessionMeta::from_first_event(first) {
                Some(meta) => metas.push(meta),
                None => {
                    return Err(StoreError::Corrupt {
                        message: format!("session {}: first event is not SessionStarted", id.0),
                    })
                }
            }
        }
        metas.sort_by(|a, b| {
            a.started_at_ms
                .cmp(&b.started_at_ms)
                .then_with(|| a.id.cmp(&b.id))
        });
        Ok(metas)
    }

    /// 存一个内容块（D1）：hash 是 sha256（在锁外算）；超了单块上限是 `BlobTooLarge`，超了总量上限是 `BlobQuota`，
    /// 都什么都不存（顺序见 `Store::put_blob`）。
    async fn put_blob(
        &self,
        id: &SessionId,
        bytes: &[u8],
        meta: BlobMeta,
    ) -> Result<BlobRef, StoreError> {
        check_session_id(id)?;
        let blob_max = self.blob_max;
        let quota = self.blob_quota;
        let hash = sha256_hex(bytes);
        let len = bytes.len() as u64;
        self.with_session(id, |session| {
            if len > blob_max {
                return Err(StoreError::BlobTooLarge { limit: blob_max });
            }
            if !session.blobs.contains_key(&hash) {
                let total = session.blob_bytes.saturating_add(len);
                if total > quota {
                    return Err(StoreError::BlobQuota { limit: quota });
                }
                session.blobs.insert(hash.clone(), bytes.to_vec());
                session.blob_bytes = total;
            }
            Ok(BlobRef {
                hash,
                len,
                media_type: meta.media_type,
            })
        })
    }

    /// 读一个内容块（D1）：只看 `r.hash`；这个会话没存过是 `Gone(NotKept)`。
    async fn get_blob(
        &self,
        id: &SessionId,
        r: &BlobRef,
        range: Option<Range<u64>>,
    ) -> Result<BlobRead, StoreError> {
        check_session_id(id)?;
        if !is_blob_hash(&r.hash) {
            return Err(StoreError::BadBlobHash {
                hash: r.hash.clone(),
            });
        }
        self.with_session(id, |session| {
            Ok(match session.blobs.get(&r.hash) {
                Some(bytes) => BlobRead::Bytes(byte_range(bytes, range)),
                None => BlobRead::Gone(GoneReason::NotKept),
            })
        })
    }
}

/// 用 `is_session_id` 查会话编号（G12）；不合是 `BadSessionId`。
fn check_session_id(id: &SessionId) -> Result<(), StoreError> {
    if is_session_id(&id.0) {
        Ok(())
    } else {
        Err(StoreError::BadSessionId { id: id.0.clone() })
    }
}

/// 取一段字节（`MemStore::get_blob`、`MemEnv::read` 共用）：`range` 是字节偏移、左闭右开；两端都截到长度以内，
/// 起点不小于终点读出空内容；`None` 是全部。
pub(crate) fn byte_range(bytes: &[u8], range: Option<Range<u64>>) -> Vec<u8> {
    let len = bytes.len() as u64;
    let (start, end) = match range {
        Some(r) => (r.start.min(len), r.end.min(len)),
        None => (0, len),
    };
    if start >= end {
        return Vec::new();
    }
    // start < end <= len，两个都放得进 usize。
    bytes
        .get(start as usize..end as usize)
        .map(<[u8]>::to_vec)
        .unwrap_or_default()
}

/// SHA-256 的 64 个轮常量（FIPS 180-4）。
const SHA256_K: [u32; 64] = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
];

/// SHA-256 的初始值（FIPS 180-4）。
const SHA256_H0: [u32; 8] = [
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
];

/// 内容的 sha256，64 位小写十六进制（D1、G12）。手写：本包不依赖 sha2（第 18 节只给 agent-std）。
fn sha256_hex(data: &[u8]) -> String {
    // 补位：一个 0x80，再补 0 到长度模 64 余 56，最后 8 字节是原长度的位数（大端）。
    let bit_len = (data.len() as u64).wrapping_mul(8);
    let mut message = data.to_vec();
    message.push(0x80);
    while message.len() % 64 != 56 {
        message.push(0);
    }
    message.extend_from_slice(&bit_len.to_be_bytes());

    let mut state = SHA256_H0;
    for block in message.as_chunks::<64>().0 {
        let mut w = [0u32; 64];
        for (slot, word) in w.iter_mut().zip(block.as_chunks::<4>().0) {
            *slot = u32::from_be_bytes(*word);
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16]
                .wrapping_add(s0)
                .wrapping_add(w[i - 7])
                .wrapping_add(s1);
        }
        let [mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut h] = state;
        for (k, wi) in SHA256_K.iter().zip(w.iter()) {
            let big_s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ (!e & g);
            let t1 = h
                .wrapping_add(big_s1)
                .wrapping_add(ch)
                .wrapping_add(*k)
                .wrapping_add(*wi);
            let big_s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let t2 = big_s0.wrapping_add(maj);
            h = g;
            g = f;
            f = e;
            e = d.wrapping_add(t1);
            d = c;
            c = b;
            b = a;
            a = t1.wrapping_add(t2);
        }
        for (slot, add) in state.iter_mut().zip([a, b, c, d, e, f, g, h]) {
            *slot = slot.wrapping_add(add);
        }
    }

    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut out = String::with_capacity(64);
    for byte in state.iter().flat_map(|word| word.to_be_bytes()) {
        out.push(char::from(HEX[usize::from(byte >> 4)]));
        out.push(char::from(HEX[usize::from(byte & 0x0f)]));
    }
    out
}
```

<!-- include: crates/agent-runtime/src/testkit/fake_clock.rs -->
```rust
//! 假时钟和固定编号（RT1、R19）：构造运行时（`RuntimeParts.clock`、`RuntimeParts.ids`）时替换系统时间和随机编号，
//! 让事件的 `at_ms` 和会话编号在测试里是定值。都不读真实时间。

use std::collections::VecDeque;
use std::sync::Mutex;

use agent_kernel::SessionId;

use crate::handles::lock_unpoisoned;
use crate::runtime::{Clock, IdGen};

/// 假时钟（RT1、R19）：只在测试调 `advance` 时才走，不读真实时间。可以放进 `Arc` 同时交给运行时和测试自己：
/// 测试拿着 `Arc<FakeClock>` 拨，运行时经 `Arc<dyn Clock>` 读。
///
/// 它只管事件的 `at_ms` 和内核的 `now_ms`；钩子超时、中止宽限这类“等多久”用的是 tokio 的时间，
/// 测试用 `#[tokio::test(start_paused = true)]` 暂停、快进，和这个时钟无关。
#[non_exhaustive]
pub struct FakeClock {
    /// 现在的毫秒数。
    now: Mutex<u64>,
}

impl FakeClock {
    /// 从 `start_ms` 开始的假时钟（RT1、R19）。
    pub fn new(start_ms: u64) -> FakeClock {
        FakeClock {
            now: Mutex::new(start_ms),
        }
    }

    /// 往前走 `ms` 毫秒（R19）；加到 `u64::MAX` 为止，不回绕。
    pub fn advance(&self, ms: u64) {
        let mut now = lock_unpoisoned(&self.now);
        *now = now.saturating_add(ms);
    }
}

impl Clock for FakeClock {
    /// 现在的假时间（RT1）：`start_ms` 加上到现在为止 `advance` 的总和。
    fn now_ms(&self) -> u64 {
        *lock_unpoisoned(&self.now)
    }
}

/// 固定编号（RT1、R19）：按给定的顺序一个个发。
#[non_exhaustive]
pub struct FixedIds {
    /// 还没发出去的编号。
    ids: Mutex<VecDeque<SessionId>>,
}

impl FixedIds {
    /// 用一串编号造一个生成器（RT1、R19）。编号原样发，不查格式（格式由 Store 查，G12）。
    pub fn new(ids: Vec<SessionId>) -> FixedIds {
        FixedIds {
            ids: Mutex::new(ids.into()),
        }
    }
}

impl IdGen for FixedIds {
    /// 发下一个编号（RT1）。用完了再要算测试写错：panic，消息是 `FixedIds: no session ids left`。
    fn session_id(&self) -> SessionId {
        let next = lock_unpoisoned(&self.ids).pop_front();
        next.expect("FixedIds: no session ids left")
    }
}
```

<!-- include: crates/agent-runtime/src/testkit/store_suite.rs -->
```rust
//! Store 一致性测试套件（R19、M12）：任何 Store 实现都要过；内存 Store 和 jsonl Store 共用。检查项从 `Store` 接口的
//! 文档注释和 R13、S6、D1、G12、RT11、4.2 `list` 逐条推出来（内容块的两个上限除外），清单见 `run_store_suite`。

use std::fmt::Debug;
use std::ops::Range;
use std::sync::Arc;

use tokio::runtime::{Handle, RuntimeFlavor};
use tokio::sync::Barrier;

use agent_kernel::{
    BlobRef, Block, Event, EventBody, GoneReason, Labels, Limits, Names, Origin, Seq, SessionId,
    LOG_VERSION,
};

use crate::traits::{BlobMeta, BlobRead, Store, StoreError};

/// 跑全部一致性检查（R13、S6、D1、G12、RT11）。`make` 每次造一个全新的、空的 Store，每项检查用一个。
///
/// 怎么用：在 `#[tokio::test(flavor = "multi_thread", worker_threads = 2)]` 的测试里
/// `run_store_suite(|| -> Arc<dyn Store> { Arc::new(MemStore::new()) }).await`。套件开头先查当前是不是多线程的 tokio
/// 运行时（并发抢锁那项要两个任务真的同时跑），不是就 panic，消息是
/// `store suite must run on a multi-thread tokio runtime: use #[tokio::test(flavor = "multi_thread", worker_threads = 2)]`。
/// 检查按下面的顺序一项项跑；第一项不过就 panic，消息是 `` store suite check `<检查名>` failed: <哪一步> ``，下面两行是
/// `expected: <期望>` 和 `actual: <实际>`（太大的内容只写长度和第一处不同的位置）。会话编号都合 G12；除了
/// `read_newer_log_version`，事件的 `v` 都是 `LOG_VERSION`。每次 `append` 之前都先 `lock` 这个会话并一直拿着
/// （`bad_session_id_everywhere`、`missing_session` 里锁本身就拿不到，不拿锁直接调）。
///
/// 不查内容块的两个上限（单块上限的 `BlobTooLarge`、总量上限的 `BlobQuota`），各实现在自己的卡里测。`make` 造的 Store
/// 两个上限都要放得下 `large_content` 那个 3 MiB 多的内容块，用默认值就行。
///
/// 全部检查项：
/// - `create_twice`：建了再建：第一次 `Ok`，第二次 `Exists{id}`；建好的会话读出来是空的（`read(id, 1)` 是空列表）。
/// - `bad_session_id`：编号 `""`、`"a b"`、`"a/b"`、`"../x"`、`"é"`、`"a.b"`、`"Ab"`（大写）、`"-a"`、`"_a"`（开头不是字母或数字）、
///   65 个 `a`、`"con"`、`"nul"`、`"com1"`、`"lpt9"`（Windows 的保留设备名）建会话都是 `BadSessionId{id}`；64 个 `a`、`"0"`、
///   `"az09_-"`、`"con1"`、`"com10"`、`"null"`、`"aux-1"` 能建。
/// - `bad_session_id_everywhere`：编号 `"../x"` 调 `lock`、`append`、`read`、`put_blob`、`get_blob` 都是 `BadSessionId{id}`（不碰任何文件）。
/// - `missing_session`：没建过的会话调 `lock`、`append`、`read`、`put_blob`、`get_blob` 都是 `NotFound{id}`。
/// - `lock_exclusive_and_release`：拿着锁时再拿是 `Locked{id}`；锁丢掉以后能再拿到。
/// - `lock_per_session`：两个会话的锁互不相干，能同时拿着。
/// - `lock_concurrent_one_winner`：两个任务用 `Barrier` 对齐后同时 `lock` 同一个新会话，恰好一个拿到，另一个是 `Locked{id}`；
///   重复 20 次。
/// - `append_and_read_back`：`append(0, [1, 2])` 再 `append(2, [3])`，`read(1)` 读回的就是这三条，原样、按 seq 升序。
/// - `append_conflict_keeps_log`：`expected` 比最后一条小、比最后一条大，`batch` 不从 `expected + 1` 起、中间跳号、重号，都是 `Conflict{expected, actual}`，日志一条不多。
/// - `append_empty_batch`：空 `batch` 在 `expected` 对的时候是 `Ok`、日志不变；`expected` 不对是 `Conflict{expected, actual}`。
/// - `read_from`：日志 1–5：`read(0)`、`read(1)` 是全部，`read(3)` 是 3–5，`read(5)` 是 5，`read(6)` 和 `read(u64::MAX)` 是空列表。
/// - `read_newer_log_version`：`append` 一条 `v = LOG_VERSION + 1` 的事件是 `Ok`（`append` 不查 `v`），之后 `read(1)` 是
///   `UnsupportedLogVersion{v: LOG_VERSION + 1}`（S6）。
/// - `list_empty`：空 Store 的 `list` 是空列表。
/// - `list_order_and_meta`：`list` 按 `started_at_ms` 升序、一样的按编号升序；`id`、`started_at_ms`、`root` 取自第一条事件；还没有事件的会话不列。
/// - `list_corrupt_first_event`：有会话的第一条事件不是 `SessionStarted`，`list` 是 `Corrupt`。
/// - `blob_roundtrip`：`put_blob` 返回 `{hash: 内容的 sha256, len: 字节数, media_type: meta 里的}`；`get_blob(.., None)` 读回原内容。
/// - `blob_sha256_known_answers`：空内容的 hash 是 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`，
///   `abc` 的是 `ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad`（64 位小写十六进制）；空内容也能存能读。
/// - `blob_put_twice_same_ref`：同一个会话存两次一样的内容，两次返回的引用相同，内容照样读得回。
/// - `blob_range`：`range` 是字节偏移、左闭右开；超出末尾的部分不读；起点不小于终点或不小于长度读出空内容；`None` 是整块。
/// - `blob_per_session`：内容块按会话放：拿 A 会话的引用去 B 会话读是 `Gone(NotKept)`；没存过的合法 hash 是 `Gone(NotKept)`。
/// - `blob_bad_hash`：hash 不是 64 位小写十六进制（空、短、长、大写、非十六进制）时 `get_blob` 是 `BadBlobHash{hash}`。
/// - `large_content`：3 MiB 加 7 字节的内容块存进去、hash 对、读得回、尾部的范围读对；1 MiB 文字的事件追加后读得回。
pub async fn run_store_suite<F>(make: F)
where
    F: Fn() -> Arc<dyn Store>,
{
    require_multi_thread_runtime();
    create_twice(make()).await;
    bad_session_id(make()).await;
    bad_session_id_everywhere(make()).await;
    missing_session(make()).await;
    lock_exclusive_and_release(make()).await;
    lock_per_session(make()).await;
    lock_concurrent_one_winner(make()).await;
    append_and_read_back(make()).await;
    append_conflict_keeps_log(make()).await;
    append_empty_batch(make()).await;
    read_from(make()).await;
    read_newer_log_version(make()).await;
    list_empty(make()).await;
    list_order_and_meta(make()).await;
    list_corrupt_first_event(make()).await;
    blob_roundtrip(make()).await;
    blob_sha256_known_answers(make()).await;
    blob_put_twice_same_ref(make()).await;
    blob_range(make()).await;
    blob_per_session(make()).await;
    blob_bad_hash(make()).await;
    large_content(make()).await;
}

/// 并发抢锁那项重复几次。
const LOCK_RACE_ROUNDS: usize = 20;

/// 套件要在多线程的 tokio 运行时里跑，不是就 panic（消息见 `run_store_suite`）。
fn require_multi_thread_runtime() {
    let multi_thread = Handle::try_current()
        .is_ok_and(|handle| handle.runtime_flavor() == RuntimeFlavor::MultiThread);
    if !multi_thread {
        panic!(
            "store suite must run on a multi-thread tokio runtime: use #[tokio::test(flavor = \"multi_thread\", worker_threads = 2)]"
        );
    }
}

// ───────────────────────────── 断言和造数据的小函数 ─────────────────────────────

/// 一项检查不过：panic，消息带检查名、哪一步、期望、实际。
fn fail(check: &str, what: &str, expected: &str, actual: &str) -> ! {
    panic!(
        "store suite check `{check}` failed: {what}\n  expected: {expected}\n  actual:   {actual}"
    )
}

/// 期望和实际要相等。
fn same<T: PartialEq + Debug>(check: &str, what: &str, expected: T, actual: T) {
    if expected != actual {
        fail(
            check,
            what,
            &format!("{expected:?}"),
            &format!("{actual:?}"),
        );
    }
}

/// 要是 `Ok`，取出里面的值。
fn ok<T>(check: &str, what: &str, result: Result<T, StoreError>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => fail(check, what, "Ok(..)", &format!("Err({error:?})")),
    }
}

/// 只要 `Ok`/`Err` 里的错误，丢掉成功时的值（`WriterLock` 没有 `Debug`、`PartialEq`）。
fn unit<T>(result: Result<T, StoreError>) -> Result<(), StoreError> {
    result.map(|_| ())
}

/// 读出来的内容块要是 `Bytes(expected)`；不对时只写长度和第一处不同的位置。
fn same_bytes(check: &str, what: &str, expected: &[u8], actual: Result<BlobRead, StoreError>) {
    let got = match actual {
        Ok(BlobRead::Bytes(got)) => got,
        other => fail(
            check,
            what,
            &format!("Ok(Bytes({} bytes))", expected.len()),
            &format!("{other:?}"),
        ),
    };
    if got != expected {
        let common = expected.len().min(got.len());
        let first_diff = expected
            .iter()
            .zip(got.iter())
            .position(|(a, b)| a != b)
            .unwrap_or(common);
        fail(
            check,
            what,
            &format!("Ok(Bytes({} bytes))", expected.len()),
            &format!(
                "Ok(Bytes({} bytes)), first difference at byte {first_diff}",
                got.len()
            ),
        );
    }
}

/// 读出来的事件要是 `expected`；不对时只写条数、各条的 seq 和第一条不同的 seq。
fn same_events(
    check: &str,
    what: &str,
    expected: &[Event],
    actual: Result<Vec<Event>, StoreError>,
) {
    let got = ok(check, what, actual);
    if got != expected {
        let seqs = |events: &[Event]| events.iter().map(|e| e.seq).collect::<Vec<Seq>>();
        let first_diff = expected
            .iter()
            .zip(got.iter())
            .find(|(a, b)| a != b)
            .map(|(a, _)| a.seq);
        fail(
            check,
            what,
            &format!("{} events, seqs {:?}", expected.len(), seqs(expected)),
            &format!(
                "{} events, seqs {:?}, first differing seq {first_diff:?}",
                got.len(),
                seqs(got.as_slice())
            ),
        );
    }
}

/// 一个会话编号。
fn sid(id: &str) -> SessionId {
    SessionId(id.to_string())
}

/// 第一条事件 `SessionStarted`。
fn started(seq: Seq, at_ms: u64, id: &SessionId, root: &str) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms,
        body: EventBody::SessionStarted {
            session: id.clone(),
            root: root.to_string(),
            names: Names::default(),
            limits: Limits::default(),
            labels: Labels::new(),
        },
    }
}

/// 一条用户消息 `Inbound`。
fn said(seq: Seq, text: &str) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1000 + seq,
        body: EventBody::Inbound {
            origin: Origin::User,
            content: vec![Block::Text {
                text: text.to_string(),
            }],
            labels: Labels::new(),
            request_id: None,
        },
    }
}

/// seq 1 到 `n` 的一份日志：第一条 `SessionStarted`（`at_ms` 1000，根目录 `/work`），后面是用户消息 `message <seq>`。
fn log_of(id: &SessionId, n: Seq) -> Vec<Event> {
    let mut events = vec![started(1, 1000, id, "/work")];
    for seq in 2..=n {
        events.push(said(seq, &format!("message {seq}")));
    }
    events
}

/// 存内容块用的 `BlobMeta`。
fn meta(media_type: &str) -> BlobMeta {
    BlobMeta {
        media_type: media_type.to_string(),
    }
}

/// 指向某个 hash 的引用（`get_blob` 只看 hash）。
fn ref_to(hash: &str) -> BlobRef {
    BlobRef {
        hash: hash.to_string(),
        len: 0,
        media_type: "application/octet-stream".to_string(),
    }
}

/// 固定种子的伪随机字节（64 位线性同余，取高 8 位），`large_content` 用。
fn pseudo_random_bytes(len: usize) -> Vec<u8> {
    let mut x: u64 = 0x0123_4567_89ab_cdef;
    let mut out = Vec::with_capacity(len);
    for _ in 0..len {
        x = x
            .wrapping_mul(6_364_136_223_846_793_005)
            .wrapping_add(1_442_695_040_888_963_407);
        out.push((x >> 56) as u8);
    }
    out
}

// ───────────────────────────── 检查项 ─────────────────────────────

/// 建了再建。
async fn create_twice(store: Arc<dyn Store>) {
    const CHECK: &str = "create_twice";
    let id = sid("s-1");
    same(CHECK, "first create", Ok(()), store.create(&id).await);
    same(
        CHECK,
        "second create of the same id",
        Err(StoreError::Exists { id: id.clone() }),
        store.create(&id).await,
    );
    same(
        CHECK,
        "read(1) of a fresh session",
        Ok(Vec::new()),
        store.read(&id, 1).await,
    );
}

/// 建会话时查编号格式（G12），含 Windows 的保留设备名。
async fn bad_session_id(store: Arc<dyn Store>) {
    const CHECK: &str = "bad_session_id";
    let too_long = "a".repeat(65);
    for bad in [
        "",
        "a b",
        "a/b",
        "../x",
        "é",
        "a.b",
        "Ab",
        "-a",
        "_a",
        too_long.as_str(),
        "con",
        "nul",
        "com1",
        "lpt9",
    ] {
        same(
            CHECK,
            &format!("create({bad:?})"),
            Err(StoreError::BadSessionId {
                id: bad.to_string(),
            }),
            store.create(&sid(bad)).await,
        );
    }
    let longest = "a".repeat(64);
    for good in [
        longest.as_str(),
        "0",
        "az09_-",
        "con1",
        "com10",
        "null",
        "aux-1",
    ] {
        same(
            CHECK,
            &format!("create({good:?})"),
            Ok(()),
            store.create(&sid(good)).await,
        );
    }
}

/// 别的方法也查编号格式（G12）。编号不合格式，锁拿不到，`append` 只能不拿锁调。
async fn bad_session_id_everywhere(store: Arc<dyn Store>) {
    const CHECK: &str = "bad_session_id_everywhere";
    let bad = sid("../x");
    let expected = StoreError::BadSessionId {
        id: "../x".to_string(),
    };
    same(
        CHECK,
        "lock(\"../x\")",
        Err(expected.clone()),
        unit(store.lock(&bad).await),
    );
    same(
        CHECK,
        "append(\"../x\", 0, [])",
        Err(expected.clone()),
        store.append(&bad, 0, &[]).await,
    );
    same(
        CHECK,
        "read(\"../x\", 1)",
        Err(expected.clone()),
        unit(store.read(&bad, 1).await),
    );
    same(
        CHECK,
        "put_blob(\"../x\", ..)",
        Err(expected.clone()),
        unit(store.put_blob(&bad, b"x", meta("text/plain")).await),
    );
    same(
        CHECK,
        "get_blob(\"../x\", ..)",
        Err(expected),
        unit(store.get_blob(&bad, &ref_to(&"0".repeat(64)), None).await),
    );
}

/// 没建就读。会话不存在，锁拿不到，`append` 只能不拿锁调。
async fn missing_session(store: Arc<dyn Store>) {
    const CHECK: &str = "missing_session";
    let id = sid("never-created");
    let expected = StoreError::NotFound { id: id.clone() };
    same(
        CHECK,
        "lock",
        Err(expected.clone()),
        unit(store.lock(&id).await),
    );
    same(
        CHECK,
        "append(0, [SessionStarted])",
        Err(expected.clone()),
        store.append(&id, 0, &log_of(&id, 1)).await,
    );
    same(
        CHECK,
        "read(1)",
        Err(expected.clone()),
        unit(store.read(&id, 1).await),
    );
    same(
        CHECK,
        "put_blob",
        Err(expected.clone()),
        unit(store.put_blob(&id, b"x", meta("text/plain")).await),
    );
    same(
        CHECK,
        "get_blob",
        Err(expected),
        unit(store.get_blob(&id, &ref_to(&"0".repeat(64)), None).await),
    );
}

/// 锁的互斥和释放（RT11）。
async fn lock_exclusive_and_release(store: Arc<dyn Store>) {
    const CHECK: &str = "lock_exclusive_and_release";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let first = ok(CHECK, "first lock", store.lock(&id).await);
    same(
        CHECK,
        "second lock while the first is held",
        Err(StoreError::Locked { id: id.clone() }),
        unit(store.lock(&id).await),
    );
    drop(first);
    let again = ok(
        CHECK,
        "lock after the first lock was dropped",
        store.lock(&id).await,
    );
    same(
        CHECK,
        "lock while the new lock is held",
        Err(StoreError::Locked { id: id.clone() }),
        unit(store.lock(&id).await),
    );
    drop(again);
}

/// 锁按会话分开。
async fn lock_per_session(store: Arc<dyn Store>) {
    const CHECK: &str = "lock_per_session";
    let a = sid("s-a");
    let b = sid("s-b");
    same(CHECK, "create s-a", Ok(()), store.create(&a).await);
    same(CHECK, "create s-b", Ok(()), store.create(&b).await);
    let lock_a = ok(CHECK, "lock s-a", store.lock(&a).await);
    let lock_b = ok(CHECK, "lock s-b while s-a is locked", store.lock(&b).await);
    drop(lock_a);
    drop(lock_b);
}

/// 并发两个写入方只有一个拿到锁（RT11）：两个任务在多线程运行时上用 `Barrier` 对齐后同时 `lock`，每轮一个新会话。
async fn lock_concurrent_one_winner(store: Arc<dyn Store>) {
    const CHECK: &str = "lock_concurrent_one_winner";
    for round in 0..LOCK_RACE_ROUNDS {
        let id = sid(&format!("race-{round}"));
        same(
            CHECK,
            &format!("create {}", id.0),
            Ok(()),
            store.create(&id).await,
        );
        let barrier = Arc::new(Barrier::new(2));
        let spawn_lock = || {
            let store = Arc::clone(&store);
            let id = id.clone();
            let barrier = Arc::clone(&barrier);
            tokio::spawn(async move {
                barrier.wait().await;
                store.lock(&id).await
            })
        };
        let first = spawn_lock();
        let second = spawn_lock();
        let (first, second) = match (first.await, second.await) {
            (Ok(first), Ok(second)) => (first, second),
            (first, second) => fail(
                CHECK,
                &format!("round {round}: both lock tasks finish"),
                "two finished tasks",
                &format!(
                    "first task panicked: {}, second task panicked: {}",
                    first.is_err(),
                    second.is_err()
                ),
            ),
        };
        let winners = usize::from(first.is_ok()) + usize::from(second.is_ok());
        same(
            CHECK,
            &format!("round {round}: how many of the two concurrent lock() calls got the lock"),
            1,
            winners,
        );
        let loser = if first.is_ok() {
            unit(second)
        } else {
            unit(first)
        };
        same(
            CHECK,
            &format!("round {round}: the other lock() call"),
            Err(StoreError::Locked { id }),
            loser,
        );
    }
}

/// 追加后读到的顺序和 seq（R13）。
async fn append_and_read_back(store: Arc<dyn Store>) {
    const CHECK: &str = "append_and_read_back";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let _writer = ok(CHECK, "lock", store.lock(&id).await);
    let events = log_of(&id, 3);
    same(
        CHECK,
        "append(0, [1, 2])",
        Ok(()),
        store.append(&id, 0, &events[..2]).await,
    );
    same(
        CHECK,
        "append(2, [3])",
        Ok(()),
        store.append(&id, 2, &events[2..]).await,
    );
    same_events(
        CHECK,
        "read(1) after the two appends",
        &events,
        store.read(&id, 1).await,
    );
}

/// 序号对不上是 `Conflict`，整批不落（R13）。
async fn append_conflict_keeps_log(store: Arc<dyn Store>) {
    const CHECK: &str = "append_conflict_keeps_log";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let _writer = ok(CHECK, "lock", store.lock(&id).await);
    let events = log_of(&id, 2);
    same(
        CHECK,
        "append(0, [1, 2])",
        Ok(()),
        store.append(&id, 0, &events).await,
    );
    let cases: [(&str, Seq, Vec<Event>); 7] = [
        (
            "expected below the last seq: append(1, [2])",
            1,
            vec![said(2, "x")],
        ),
        (
            "expected above the last seq: append(3, [4])",
            3,
            vec![said(4, "x")],
        ),
        (
            "expected 0 on a non-empty log: append(0, [1])",
            0,
            vec![started(1, 1000, &id, "/work")],
        ),
        (
            "batch does not start at expected + 1: append(2, [4])",
            2,
            vec![said(4, "x")],
        ),
        (
            "batch starts below expected + 1: append(2, [2])",
            2,
            vec![said(2, "x")],
        ),
        (
            "batch skips a seq: append(2, [3, 5])",
            2,
            vec![said(3, "x"), said(5, "x")],
        ),
        (
            "batch repeats a seq: append(2, [3, 3])",
            2,
            vec![said(3, "x"), said(3, "x")],
        ),
    ];
    for (what, expected, batch) in cases {
        same(
            CHECK,
            what,
            Err(StoreError::Conflict {
                expected,
                actual: 2,
            }),
            store.append(&id, expected, &batch).await,
        );
        same_events(
            CHECK,
            &format!("log unchanged after {what}"),
            &events,
            store.read(&id, 1).await,
        );
    }
}

/// 空的一批。
async fn append_empty_batch(store: Arc<dyn Store>) {
    const CHECK: &str = "append_empty_batch";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let _writer = ok(CHECK, "lock", store.lock(&id).await);
    same(
        CHECK,
        "append(0, []) on an empty log",
        Ok(()),
        store.append(&id, 0, &[]).await,
    );
    same_events(
        CHECK,
        "log after append(0, [])",
        &[],
        store.read(&id, 1).await,
    );
    let events = log_of(&id, 1);
    same(
        CHECK,
        "append(0, [1])",
        Ok(()),
        store.append(&id, 0, &events).await,
    );
    same(
        CHECK,
        "append(1, [])",
        Ok(()),
        store.append(&id, 1, &[]).await,
    );
    same(
        CHECK,
        "append(0, []) when the last seq is 1",
        Err(StoreError::Conflict {
            expected: 0,
            actual: 1,
        }),
        store.append(&id, 0, &[]).await,
    );
    same(
        CHECK,
        "append(5, []) when the last seq is 1",
        Err(StoreError::Conflict {
            expected: 5,
            actual: 1,
        }),
        store.append(&id, 5, &[]).await,
    );
    same_events(
        CHECK,
        "log after the empty appends",
        &events,
        store.read(&id, 1).await,
    );
}

/// 读的起点和范围。
async fn read_from(store: Arc<dyn Store>) {
    const CHECK: &str = "read_from";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let _writer = ok(CHECK, "lock", store.lock(&id).await);
    let events = log_of(&id, 5);
    same(
        CHECK,
        "append(0, [1..=5])",
        Ok(()),
        store.append(&id, 0, &events).await,
    );
    // (from, 期望从 events 的第几个开始)
    let cases: [(Seq, usize); 6] = [(0, 0), (1, 0), (3, 2), (5, 4), (6, 5), (u64::MAX, 5)];
    for (from, start) in cases {
        same_events(
            CHECK,
            &format!("read({from})"),
            &events[start..],
            store.read(&id, from).await,
        );
    }
}

/// 日志版本比本程序新（S6）：`append` 原样存、不查 `v`，`read` 报 `UnsupportedLogVersion`。
async fn read_newer_log_version(store: Arc<dyn Store>) {
    const CHECK: &str = "read_newer_log_version";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let _writer = ok(CHECK, "lock", store.lock(&id).await);
    let newer = LOG_VERSION + 1;
    let mut event = started(1, 1000, &id, "/work");
    event.v = newer;
    same(
        CHECK,
        &format!("append(0, [SessionStarted with v = {newer}])"),
        Ok(()),
        store.append(&id, 0, &[event]).await,
    );
    same(
        CHECK,
        "read(1) of a log whose event is newer than LOG_VERSION",
        Err(StoreError::UnsupportedLogVersion { v: newer }),
        unit(store.read(&id, 1).await),
    );
}

/// 空 Store 的列表。
async fn list_empty(store: Arc<dyn Store>) {
    const CHECK: &str = "list_empty";
    same(
        CHECK,
        "list of a fresh store",
        Ok(Vec::new()),
        store.list().await,
    );
}

/// `list` 的顺序和字段（4.2 `list`）。
async fn list_order_and_meta(store: Arc<dyn Store>) {
    const CHECK: &str = "list_order_and_meta";
    // 建的顺序和编号顺序都不是期望的顺序。
    let mut writers = Vec::new();
    for (id, at_ms, root) in [
        ("s-c", 1000, "/c"),
        ("s-b", 2000, "/b"),
        ("s-a", 1000, "/a"),
    ] {
        let id = sid(id);
        same(
            CHECK,
            &format!("create {}", id.0),
            Ok(()),
            store.create(&id).await,
        );
        writers.push(ok(CHECK, &format!("lock {}", id.0), store.lock(&id).await));
        let batch = [started(1, at_ms, &id, root), said(2, "hello")];
        same(
            CHECK,
            &format!("append to {}", id.0),
            Ok(()),
            store.append(&id, 0, &batch).await,
        );
    }
    same(
        CHECK,
        "create s-empty",
        Ok(()),
        store.create(&sid("s-empty")).await,
    );
    let metas = ok(CHECK, "list", store.list().await);
    drop(writers);
    let got: Vec<(SessionId, u64, String)> = metas
        .into_iter()
        .map(|meta| (meta.id, meta.started_at_ms, meta.root))
        .collect();
    let expected = vec![
        (sid("s-a"), 1000, "/a".to_string()),
        (sid("s-c"), 1000, "/c".to_string()),
        (sid("s-b"), 2000, "/b".to_string()),
    ];
    same(
        CHECK,
        "list as (id, started_at_ms, root): by started_at_ms then id, sessions without events left out",
        expected,
        got,
    );
}

/// 第一条事件不是 `SessionStarted` 的会话。
async fn list_corrupt_first_event(store: Arc<dyn Store>) {
    const CHECK: &str = "list_corrupt_first_event";
    let id = sid("s-bad");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let _writer = ok(CHECK, "lock", store.lock(&id).await);
    same(
        CHECK,
        "append(0, [Inbound])",
        Ok(()),
        store.append(&id, 0, &[said(1, "no start")]).await,
    );
    match store.list().await {
        Err(StoreError::Corrupt { .. }) => {}
        other => fail(
            CHECK,
            "list when a session's first event is not SessionStarted",
            "Err(Corrupt { .. })",
            &format!("{other:?}"),
        ),
    }
}

/// 内容块存取（D1）。
async fn blob_roundtrip(store: Arc<dyn Store>) {
    const CHECK: &str = "blob_roundtrip";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let blob = ok(
        CHECK,
        "put_blob(\"hello\")",
        store.put_blob(&id, b"hello", meta("text/plain")).await,
    );
    same(
        CHECK,
        "ref returned by put_blob(\"hello\", text/plain)",
        BlobRef {
            hash: "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824".to_string(),
            len: 5,
            media_type: "text/plain".to_string(),
        },
        blob.clone(),
    );
    same_bytes(
        CHECK,
        "get_blob(.., None)",
        b"hello",
        store.get_blob(&id, &blob, None).await,
    );
}

/// hash 是 sha256（D1、G12）。
async fn blob_sha256_known_answers(store: Arc<dyn Store>) {
    const CHECK: &str = "blob_sha256_known_answers";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let cases: [(&[u8], &str); 2] = [
        (
            b"",
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        ),
        (
            b"abc",
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        ),
    ];
    for (bytes, hash) in cases {
        let blob = ok(
            CHECK,
            &format!("put_blob({bytes:?})"),
            store.put_blob(&id, bytes, meta("text/plain")).await,
        );
        same(
            CHECK,
            &format!("hash of {bytes:?}"),
            hash,
            blob.hash.as_str(),
        );
        same(
            CHECK,
            &format!("len of {bytes:?}"),
            bytes.len() as u64,
            blob.len,
        );
        same_bytes(
            CHECK,
            &format!("get_blob of {bytes:?}"),
            bytes,
            store.get_blob(&id, &blob, None).await,
        );
    }
}

/// 一样的内容存两次。
async fn blob_put_twice_same_ref(store: Arc<dyn Store>) {
    const CHECK: &str = "blob_put_twice_same_ref";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let first = ok(
        CHECK,
        "first put_blob",
        store.put_blob(&id, b"same bytes", meta("text/plain")).await,
    );
    let second = ok(
        CHECK,
        "second put_blob",
        store.put_blob(&id, b"same bytes", meta("text/plain")).await,
    );
    same(CHECK, "refs of the two puts", first.clone(), second);
    same_bytes(
        CHECK,
        "get_blob after two puts",
        b"same bytes",
        store.get_blob(&id, &first, None).await,
    );
}

/// 范围读。
async fn blob_range(store: Arc<dyn Store>) {
    const CHECK: &str = "blob_range";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let blob = ok(
        CHECK,
        "put_blob(\"0123456789\")",
        store.put_blob(&id, b"0123456789", meta("text/plain")).await,
    );
    let cases: [(Option<Range<u64>>, &[u8]); 10] = [
        (None, b"0123456789"),
        (Some(Range { start: 0, end: 10 }), b"0123456789"),
        (Some(Range { start: 2, end: 5 }), b"234"),
        (Some(Range { start: 9, end: 10 }), b"9"),
        (Some(Range { start: 8, end: 100 }), b"89"),
        (Some(Range { start: 0, end: 0 }), b""),
        (Some(Range { start: 10, end: 12 }), b""),
        (Some(Range { start: 20, end: 30 }), b""),
        (Some(Range { start: 5, end: 2 }), b""),
        (
            Some(Range {
                start: 0,
                end: u64::MAX,
            }),
            b"0123456789",
        ),
    ];
    for (range, want) in cases {
        let what = format!("get_blob(.., {range:?})");
        same_bytes(CHECK, &what, want, store.get_blob(&id, &blob, range).await);
    }
}

/// 内容块按会话放（D1）。
async fn blob_per_session(store: Arc<dyn Store>) {
    const CHECK: &str = "blob_per_session";
    let a = sid("s-a");
    let b = sid("s-b");
    same(CHECK, "create s-a", Ok(()), store.create(&a).await);
    same(CHECK, "create s-b", Ok(()), store.create(&b).await);
    let blob = ok(
        CHECK,
        "put_blob into s-a",
        store.put_blob(&a, b"only in a", meta("text/plain")).await,
    );
    same(
        CHECK,
        "get_blob from s-b with the ref from s-a",
        Ok(BlobRead::Gone(GoneReason::NotKept)),
        store.get_blob(&b, &blob, None).await,
    );
    same(
        CHECK,
        "get_blob of a well-formed hash that was never stored",
        Ok(BlobRead::Gone(GoneReason::NotKept)),
        store.get_blob(&a, &ref_to(&"0".repeat(64)), None).await,
    );
    same_bytes(
        CHECK,
        "get_blob from s-a",
        b"only in a",
        store.get_blob(&a, &blob, None).await,
    );
}

/// hash 的格式（G12）。
async fn blob_bad_hash(store: Arc<dyn Store>) {
    const CHECK: &str = "blob_bad_hash";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let bad_hashes = [
        String::new(),
        "abc".to_string(),
        "0".repeat(63),
        "0".repeat(65),
        "A".repeat(64),
        "g".repeat(64),
        format!("{}/", "0".repeat(63)),
    ];
    for hash in bad_hashes {
        same(
            CHECK,
            &format!("get_blob with hash {hash:?}"),
            Err(StoreError::BadBlobHash { hash: hash.clone() }),
            store.get_blob(&id, &ref_to(&hash), None).await,
        );
    }
}

/// 大内容。
async fn large_content(store: Arc<dyn Store>) {
    const CHECK: &str = "large_content";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let bytes = pseudo_random_bytes(3 * 1024 * 1024 + 7);
    let len = bytes.len() as u64;
    let blob = ok(
        CHECK,
        "put_blob of 3 MiB + 7 bytes",
        store
            .put_blob(&id, &bytes, meta("application/octet-stream"))
            .await,
    );
    same(
        CHECK,
        "hash of the large blob",
        "60b35ce236bef7ae2d752782b0c5aaf7d60680882de3e27e74481c88ba4fe09d",
        blob.hash.as_str(),
    );
    same(CHECK, "len of the large blob", len, blob.len);
    same_bytes(
        CHECK,
        "get_blob of the large blob",
        &bytes,
        store.get_blob(&id, &blob, None).await,
    );
    let tail = Range {
        start: len - 10,
        end: len + 10,
    };
    same_bytes(
        CHECK,
        "get_blob of the last 10 bytes (range runs past the end)",
        &bytes[bytes.len() - 10..],
        store.get_blob(&id, &blob, Some(tail)).await,
    );
    let mut text = String::with_capacity(1024 * 1024);
    while text.len() < 1024 * 1024 {
        text.push_str("0123456789abcdef");
    }
    let events = [started(1, 1000, &id, "/work"), said(2, &text)];
    let _writer = ok(CHECK, "lock", store.lock(&id).await);
    same(
        CHECK,
        "append an event with 1 MiB of text",
        Ok(()),
        store.append(&id, 0, &events).await,
    );
    same_events(
        CHECK,
        "read(1) of the large event",
        &events,
        store.read(&id, 1).await,
    );
}
```

| 假件 | 能做什么 | 怎么编排回答 | 测完要断言 |
|---|---|---|---|
| `FakeProvider` | 当 `Provider`；记下每个 `ModelRequest`（含 `sink` 的克隆，所以增量通道不会关） | `FakeProvider::new(vec![FakeReply])`：`Respond{deltas, response}` 先交增量再回答、不看取消；`Fail{error}` 立刻报错；`UntilCancelled` 等到取消再报 `Cancelled`；`Hang` 永远不回（`std::future::pending`）、也不看取消，请求照常先记下（测模型调用在途、中止宽限） | `requests().len()` 或 `remaining() == 0` |
| `FakeTool` | 当 `Tool`；记下每次 `run` 的 `(call, args)` | `FakeTool::new(name, parameters, FakeInspect, vec![FakeRun])`：`inspect` 每次一样（`Info`、`Error`、`Panic`）；`FakeRun{progress, usage, action}`，`action` 是 `Return{outcome}`、`UntilCancelled{outcome}`、`IgnoreCancel`、`Panic` | `runs().len()` 或 `remaining() == 0` |
| `FixtureExt` | 当 `Extension`；记下钩子点的先后（`hook_calls`）、钩子 4 收到的事件（`seen`）、钩子 2 收到的调用（`tool_views`）、钩子 3 的输入（`persist_inputs`）、装配上下文（`assembled`） | `FixturePlan{assembly, inject, verdict, redact, fail, hang}`；`fail` 的点返回 `Err("fixture <名字>: <方法名> failed")`；`hang` 的点一直不回（`hang` 优先）；`assemble` 不受 `fail`、`hang` 影响 | `hook_calls()` 的先后和条数 |
| `MemEnv` | 当 `Env`：文件在内存里；`resolve` 只做字面规范化；`alias` 模拟符号链接；`exec` 照脚本 | `insert_file`、`alias`、`push_script(ExecScript)`、`push_exec`、`push_exec_error` | `remaining() == 0`；`take_execs()` 看收到的参数 |
| `MemStore` | 当 `Store`，守 `traits.rs` 的全部约定；没拿锁也照常 `append`（测试靠它直接放日志） | `with_blob_limits(单块, 总量)`；`fail_append(n)` 让从现在起第 n 次 `append` 返回 `Io{message: "MemStore: injected append failure"}`；`panic_append(n)` 让从现在起第 n 次 `append` panic，消息 `MemStore: injected append panic`（测驱动 panic）。两个共用同一个计数（所有会话的 `append` 一起数，从 1 数起），落在同一次时 panic 优先；都只管一次，`n` 是 0 等于不注入 | 读日志比事件 |
| `FakeCompactor` | 当 `Compactor`；记下每次收到的数据（`CompactCall{session, cuts, force, view, usage}`，即 `CompactCtx` 去掉 `model`） | `FakeCompactor::new(vec![返回值])`：每次 `maybe_compact` 按顺序用掉一个 `Result<Option<CompactionDraft>, CompactError>`，原样交回；用完之后回 `Ok(None)`，不 panic；不看 `cuts`、不调 `ctx.model` | `calls()` 的条数和内容 |
| `DiagLog` | 当 `Diagnostics`；按到达顺序记下每一行 | `DiagLog::new()`，放进 `Arc` 交给 `RuntimeParts.diagnostics` 或 `EffectCtx.diagnostics` | `lines()` 逐行比 |
| `FakeClock`、`FixedIds` | 当 `Clock`、`IdGen` | `FakeClock::new(起点)`、`advance(毫秒)`；`FixedIds::new(编号列表)` 依次给 | 无 |
| `run_store_suite` | 对任何 `Store` 跑一致性检查 | 传一个造新 Store 的闭包 | 测试要用 `#[tokio::test(flavor = "multi_thread", worker_threads = 2)]` |
| `tool_ctx`、`hook_ctx`、`assemble_ctx`、`compact_ctx`、`effect_ctx` | 造四种上下文和执行器的上下文 `EffectCtx` | 字段照各函数的文档（`effect_ctx(env, store)` 的默认值见 `05-runtime-driver.md#effect-ctx`）；`ToolCtx.rt` 什么都不连（全是 `NotOpen`）；`assemble_ctx(env, config, own_events)` 的 `ro_roots` 是空的，要用的测试自己改这个字段 | 无 |
| `spawn_session`、`update_stream`、`assemble`（连同 `Assembled`） | 不经 `Runtime` 起一个会话的驱动；直接造一个订阅流；装配 | `spawn_session(ctx, lock, started, inputs, clock)`（`05-runtime-driver.md#driver`）；`update_stream(backlog, from, live, stopped, head, settled)`（`05-runtime-driver.md#subscribe`）；`assemble(registry, prompts, ext_config, session, names, env, ro_roots, log)`（`05-runtime-driver.md#assemble`；每个扩展的 `AssembleCtx.ro_roots` 是传进来的 `ro_roots` 原样） | 无 |
| `progress_sink`、`emitter`、`delta_sink`、`model_caller` | 不丢、全记下的出口；转给某个 Provider 的 `ModelCaller` | 照各函数的文档 | 读返回的记录 |

会 panic 的 Store、不回的 Provider、按脚本回的压缩器、收集诊断的出口一律用上表的 `MemStore::panic_append(n)`、`FakeReply::Hang`、`FakeCompactor`、`DiagLog`，测试文件里不许另写。testkit 没有的别的替身（例如 `assemble` 报错的扩展、`stream` 里 panic 的 Provider、调 `ctx.model` 的压缩器、只为一个用例写的工具）由测试文件自己写，各卡的 `notes` 或用例里点名。

