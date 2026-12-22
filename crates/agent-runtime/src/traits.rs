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
