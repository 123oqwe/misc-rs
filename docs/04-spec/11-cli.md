# 11 命令行 {#cli}

> 范围：`agent-cli` 包，程序名 `openagent`：参数、三种运行方式（交互、一次性、`--json`）、退出码、输出的每一行、信号、批准、报错原文、`list`、`sessions`、`doctor` 里和配置有关的检查、MCP 测试服务器夹具。
> 架构依据：`docs/02-architecture.md` 第 7 节（C1–C5、G6、G15、R0-5）、第 4 节 4.2（七个调用）、4.3（驱动循环）、第 5 节（名字表和配置）、第 15 节（验证方式）。
> 命令行只是一个调用方：只用七个调用（`Runtime::start`、`Runtime::open`、`Runtime::list`、`Session::send`、`Session::resume`、`Session::cancel`、`Session::subscribe`），外加只读的 `Session::status` 和订阅流的两个只读取值 `UpdateStream::head()`、`UpdateStream::settled()`。不读日志文件，不碰 `Store`。
> 平台相关的写法只在 `os_signals.rs`、`os_box.rs` 里（X26、P15-E01）；别处碰路径、目录、shell，一律调 `agent_runtime::os` 的函数。
> 不输出颜色和光标控制码。给人看的英文原文都写在本文件里，测试逐字比。

## 0 一览 {#cli-overview}

### 0.1 文件和任务卡 {#cli-files}

| 文件 | 现在是什么 | 归谁 |
|---|---|---|
| `src/main.rs` | 真实现：取参数、解析、分派（`doctor` 给 `doctor.rs`，别的给 `run.rs`）；模块都从库里引用 | 冻结 |
| `src/lib.rs` | 真实现：全部模块的 `pub mod`，`is_unsafe_for_terminal` 和 `one_line`（控制字符和双向文本控制字符转义，保证一行） | 冻结 |
| `src/doctor.rs` | 真实现：`doctor` 的前四项检查和输出格式 | 冻结 |
| `tests/deploy_smoke.rs` | 真实现：部署冒烟（每个 phase 都要过） | 冻结 |
| `tests/fixtures/mcp_echo.py` | 真实现：MCP 测试服务器（{#mcp-echo}） | 冻结 |
| `src/args.rs` | `parse` 的结构解析、`utf8_args`、`version_text` 是真的；参数组合的规矩、`cost_micros` 待写 | P1-C01 |
| `src/exit.rs` | `Exit::code` 是真的；`from_status`、`from_error` 待写 | P1-C02 |
| `src/print.rs` | 五个函数待写 | P1-C03 |
| `src/os_signals.rs` | 待写 | P1-C04 |
| `src/os_box.rs` | 真实现：三个隐藏子命令（`__box-exec`、`__box-put`、`__reap`）自己实现 `exec`、`put`、`reap`，`reap` 只把标准输入读完 | P15-E01 |
| `src/doctor_config.rs` | 桩：`checks()` 返回空清单，`configured_shell()` 返回 `None` | P1-C05 |
| `src/errors.rs` | `Failure` 的两个方法、三张报错表（`config`、`runtime`、`reject`）待写 | P1-C08 |
| `src/open.rs` | `Loaded`、`Opened` 是真的；`load`、`runtime`、`session` 待写 | P1-C09 |
| `src/feed.rs` | `Sink` 是真的；`Feed` 的字段和方法待写 | P1-C10 |
| `src/oneshot.rs` | `run`、`budget_limits` 待写 | P1-C11 |
| `src/run.rs` | 桩：打印 Phase 0 那一句、退出码 1 | P1-C06 |
| `src/interactive.rs` | `run`、`yes_no` 待写 | P1-C07 |

- 波次以 `python3 -I tools/plan.py waves` 的输出为准。P1-C01 到 P1-C04 只测纯函数和本进程的信号，进程内调库里的函数（{#cli-tests-pure}）。
- P1-C08（`errors.rs`）也只测纯函数，只等 P1-C02：它的退出码来自 `Exit::from_error`、`Exit::from_status`。`print.rs` 和 `errors.rs` 都调冻结的 `agent_cli::one_line`，P1-C03 和 P1-C08 互不依赖。
- P1-C09（`open.rs`）、P1-C10（`feed.rs`）互不依赖，都在进程内测：`open` 用临时目录和真的配置读取，开会话用 testkit 假件搭的名字表；`feed` 用 testkit 假件搭的运行时，输出写进内存缓冲（{#cli-tests-inproc}）。
- P1-C11（`oneshot.rs`）在 P1-C10 之后，进程内测，搭法同 `feed`。
- P1-C06（`run.rs`）在 P1-C09、P1-C10、P1-C11 之后，起真的 `openagent` 子进程做端到端测试（{#cli-tests-spawn}）。P1-C07（`interactive.rs`）在 P1-C06 之后，也起子进程。P1-C05 的测试也起子进程。
- 这些先后都由各卡的 `needs_real` 算出来。
- `close` 是 Phase 2 加的，Phase 1 不提供。

### 0.2 Phase 0 的包 {#phase0-build}

Phase 0 交付的骨架里，对话、`list`、`sessions` 还没做。`run::main` 不 panic，把下面这一句打到 stderr，返回 `Exit::Usage`（退出码 1）：

```text
openagent: this command is not available in this build yet (available: --version, --help, doctor)
```

P1-C06 把 `run::main` 的函数体整个换掉，连同常量 `NOT_IN_THIS_BUILD` 一起删掉（`run.rs` 的代码见 {#modes-pick}）。门槛 G1 查 `crates/` 下的 `.rs` 文件里搜不到这句话。

“没做的命令不 panic”由 `tests/deploy_smoke.rs` 里一条每个 phase 都成立的断言守着：在全新的全局目录下跑 `openagent sessions`，退出码是 0 或 1（Phase 0 是 1，做完以后是 0），stderr 里没有 `panicked`。源码里不写 `#[cfg(test)]`，测试都在 `tests/`。

<!-- include: crates/agent-cli/src/main.rs -->
```rust
//! openagent：命令行入口（第 7 节）。一个调用方，只用七个调用（4.2）。
//!
//! 模式：交互模式（C5）、`-p` 跑到停稳就退出（G6）、`list <表>`、`sessions`（5.3 规矩 5）、`doctor`（R0-5）。
//! 信号（C1）：SIGINT = `Cancel{Now}`，再来一次直接退出；SIGTERM = `Cancel{Graceful}`，再来一次 = `Cancel{Now}`；停稳后按正常退出码退出。
//! 这里只做分派：取参数（不是 UTF-8 的是用法错）、解析；`--help`、`--version` 打到 stdout 退出码 0；用法错打一行到 stderr
//! 退出码 1；`doctor` 交给 `doctor.rs`；别的都交给 `run.rs`。写 stdout、stderr 失败不管，不 panic。
//! 模块都在库里（`lib.rs`），这里只从库里引用。

use std::io::Write;
use std::process::ExitCode;

use agent_cli::args::{Args, Parsed, Sub};
use agent_cli::exit::Exit;
use agent_cli::{args, doctor, run};

/// 程序入口（第 7 节）：跑一次，按退出码表退出。
fn main() -> ExitCode {
    let raw: Vec<std::ffi::OsString> = std::env::args_os().skip(1).collect();
    if let Some(exit) = agent_cli::os_box::run(&raw) {
        return exit;
    }
    let parsed = args::utf8_args(raw).and_then(|argv| args::parse(&argv));
    let exit = match parsed {
        Ok(Parsed::Run(args)) => dispatch(args),
        Ok(Parsed::Print(text)) => {
            let _ = std::io::stdout().lock().write_all(text.as_bytes());
            Exit::Idle
        }
        Err(error) => {
            let _ = writeln!(std::io::stderr(), "{}", error.message);
            Exit::Usage
        }
    };
    ExitCode::from(exit.code())
}

/// `doctor` 交给 `doctor::run`，别的交给 `run::main`。
fn dispatch(args: Args) -> Exit {
    match args.command {
        Some(Sub::Doctor { json }) => doctor::run(json),
        _ => run::main(args),
    }
}
```

### 0.3 测试怎么够到这些函数 {#cli-lib}

`agent-cli` 有库（`src/lib.rs`）也有可执行文件。`lib.rs` 把全部模块声明成 `pub mod`，`main.rs` 从库里 `use`。`tests/` 里的测试经库调公开的函数，路径写成 `use agent_cli::args::parse;`、`use agent_cli::feed::{Feed, Sink};` 这样。

<!-- include: crates/agent-cli/src/lib.rs -->
```rust
//! agent-cli 的库（第 7 节）：程序 `openagent` 的全部模块都在这里，`main.rs` 只是入口；`tests/` 经这里调函数。冻结。
//!
//! 分工：`args` 参数；`exit` 退出码；`errors` 报错的原文和退出码；`print` 输出的写法；`os_signals` 停止信号；`open` 读配置、
//! 建名字表、开或续会话；`feed` 订阅、打印、发命令再等到停稳；`oneshot` 一次性流程；`interactive` 交互流程；`run` 接线；
//! `doctor`、`doctor_config` 查这台机器。

pub mod args;
pub mod doctor;
pub mod doctor_config;
pub mod errors;
pub mod exit;
pub mod feed;
pub mod interactive;
pub mod oneshot;
pub mod open;
pub mod os_box;
pub mod os_signals;
pub mod print;
pub mod run;

/// 终端显示不安全的字符：所有控制字符（`char::is_control`，含 `\n`、`\t`、`\r`），加上双向文本控制字符
/// `U+061C`、`U+200E`、`U+200F`、`U+202A`–`U+202E`、`U+2066`–`U+2069`。零宽连接符 `U+200D` 不在里面（表情符号要用）。
pub fn is_unsafe_for_terminal(c: char) -> bool {
    c.is_control()
        || matches!(
            c,
            '\u{061c}'
                | '\u{200e}'
                | '\u{200f}'
                | '\u{202a}'..='\u{202e}'
                | '\u{2066}'..='\u{2069}'
        )
}

/// 把一段文字变成一行（第 7 节：一条报错、一条诊断、表里的一格都是一行）：每个 `is_unsafe_for_terminal` 为真的字符
/// （含 `\n`、`\t`、`\r` 和双向文本控制字符）换成它的 `escape_default()`（`\n` 写成 `\n` 这两个字符，ESC 写成 `\u{1b}` 这 8 个字符），
/// 别的字符原样。`print.rs`、`errors.rs`、`doctor.rs` 都调它。
pub fn one_line(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    for c in text.chars() {
        if is_unsafe_for_terminal(c) {
            out.extend(c.escape_default());
        } else {
            out.push(c);
        }
    }
    out
}
```

`one_line(text)`：每个 `is_unsafe_for_terminal` 为真的字符换成它的 `escape_default()`，别的字符原样。`is_unsafe_for_terminal(c)` 在 `c.is_control()`（含 `\n`、`\t`、`\r`）为真，或 `c` 是 `U+061C`、`U+200E`、`U+200F`、`U+202A` 到 `U+202E`、`U+2066` 到 `U+2069` 之一时为真；零宽连接符 `U+200D` 不在里面。例：`one_line("a\nb\u{1b}c")` 是 `a\nb\u{1b}c` 这 11 个字符；`one_line("x y")` 是 `x y`。报错、诊断、表格里的一格都用它保证一行。

## 1 开关 {#flags}

<!-- include: crates/agent-cli/src/args.rs -->
```rust
//! 命令行参数（第 7 节、C1–C5、N58）：clap 的 derive 写法。
//!
//! clap 会把字段上的文档注释当成 `--help` 里的说明；给用户看的说明原文以 spec `11-cli.md` 为准，用 `help = "<说明原文>"` 写在属性里。
//! 文档注释是给写代码的人看的中文，`--help` 里出现的一律是属性里的英文。

use std::ffi::OsString;
use std::path::PathBuf;

use clap::error::ErrorKind;
use clap::{Parser, Subcommand};

use agent_runtime::Seq;

/// 程序名（第 7 节）：`--version`、`--help` 和用法错的那一行里都用它。
pub const PROGRAM: &str = "openagent";

/// 命令行参数里有不是 UTF-8 的（第 7 节：报用法错，退出码 1，不 panic）。
pub const NOT_UTF8: &str = "openagent: command-line arguments must be valid UTF-8";

/// 全部参数（第 7 节）。Phase 2 加的 `--agent`、`--request-id`、`--pack` 不在这里（G9、R2-5）。
#[derive(Debug, Clone, Default, PartialEq, Eq, Parser)]
#[command(name = "openagent", version, about = "A durable agent harness", long_about = None)]
pub struct Args {
    /// 子命令；没有就是对话（交互模式，或带 `-p` 的一次性运行）。
    #[command(subcommand)]
    pub command: Option<Sub>,
    /// `-p "<话>"`：跑到停稳就退出；遇到 `Ask` 一律停下、退出码 2（G6）。
    #[arg(
        short = 'p',
        value_name = "PROMPT",
        help = "Send this prompt, run until the session settles, then exit"
    )]
    pub prompt: Option<String>,
    /// `--json`：每行一个 `Update`，带 `"v":1`；最后一行带完整状态（C4）。
    #[arg(long, help = "Print one JSON update per line")]
    pub json: bool,
    /// `--resume <id>`：续一个已有会话（C3）。
    #[arg(long, value_name = "ID", help = "Continue an existing session")]
    pub resume: Option<String>,
    /// `--session-id <id>`：不存在就用这个编号新开，已存在就等于 `--resume <id>`（C2、G12）。
    #[arg(
        long,
        value_name = "ID",
        help = "Use this session id; continue the session if it already exists"
    )]
    pub session_id: Option<String>,
    /// `--session-dir <目录>`：会话目录。
    #[arg(long, value_name = "DIR", help = "Directory that holds the sessions")]
    pub session_dir: Option<PathBuf>,
    /// `--profile <名字>`：权限档；盖过 `config.toml` 的 `profile`，哪里都没给用 `default`。
    #[arg(long, value_name = "NAME", help = "Permission profile to use")]
    pub profile: Option<String>,
    /// `--model <名字>`：模型条目；盖过 `config.toml` 的 `model`；续会话时就是中途换模型（N22）。
    #[arg(long, value_name = "NAME", help = "Model entry to use")]
    pub model: Option<String>,
    /// `--approve <seq>`：批准那次停下（`Suspended` 的 seq）里的全部调用，只批原参数（C3、N58）。
    #[arg(
        long,
        value_name = "SEQ",
        help = "Approve every call that stopped at this sequence number"
    )]
    pub approve: Option<Seq>,
    /// `--reject <seq>`：拒绝那次停下里的全部调用（C3）。
    #[arg(
        long,
        value_name = "SEQ",
        help = "Reject every call that stopped at this sequence number"
    )]
    pub reject: Option<Seq>,
    /// `--continue`：发 `Resume{Continue}`（T12）。
    #[arg(long = "continue", help = "Continue a paused or interrupted session")]
    pub continue_: bool,
    /// `--end`：发 `Cancel{End}`（C4）。
    #[arg(long, help = "End the session")]
    pub end: bool,
    /// `--max-steps <整数>`：步数上限，绝对值；停在预算上时发 `Resume{Budget}`（C3、T13）。
    #[arg(long, value_name = "N", help = "Step limit for the session")]
    pub max_steps: Option<u32>,
    /// `--max-cost <数>`：花费上限，绝对值，十进制的货币单位原文（例如 `2.5`）；用 `cost_micros` 换成
    /// `Limits.max_cost_micros` 的单位（C3、T13）。
    #[arg(
        long,
        value_name = "AMOUNT",
        help = "Cost limit for the session in currency units, for example 2.5"
    )]
    pub max_cost: Option<String>,
    /// `--debug`：把运行时的诊断（每件事的开始和结束、重试、钩子耗时）按行写到 stderr；不改 stdout 和退出码。
    #[arg(long, help = "Write runtime diagnostics to stderr")]
    pub debug: bool,
}

/// 子命令（第 7 节、5.3 规矩 5）。
#[derive(Debug, Clone, PartialEq, Eq, Subcommand)]
pub enum Sub {
    /// `openagent list <表>`：列出有什么、来自哪一层、盖掉了谁、哪些因为不可信被忽略。
    #[command(about = "List the entries of a table and the layer each one comes from")]
    List {
        /// 表名。
        #[arg(help = "Table name")]
        table: String,
    },
    /// `openagent sessions`：列出会话目录里的会话。
    #[command(about = "List the sessions in the session directory")]
    Sessions,
    /// `openagent doctor [--json]`：只查这台机器具不具备跑起来的条件，不联网、不花钱（R0-5）。
    #[command(about = "Check that this machine can run openagent")]
    Doctor {
        /// `--json`：只打一行 JSON。
        #[arg(long, help = "Print the result as one JSON line")]
        json: bool,
    },
}

/// 参数不对（第 7 节退出码表：1）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ArgsError {
    /// 给人看的说明。
    pub message: String,
}

/// `parse` 解析成功的结果。
#[derive(Debug, Clone, PartialEq, Eq)]
#[allow(
    clippy::large_enum_variant,
    reason = "每个进程只造一个；把参数装箱只多一次分配，换不来什么"
)]
pub enum Parsed {
    /// 照这些参数去跑。
    Run(Args),
    /// `--help`、`--version`：把这段文字原样打到 stdout，退出码 0。
    Print(String),
}

/// 把 `std::env::args_os()` 拿到的参数（不含程序名）换成 `String`；有一个不是 UTF-8 就是用法错 `NOT_UTF8`（第 7 节）。
pub fn utf8_args(raw: impl IntoIterator<Item = OsString>) -> Result<Vec<String>, ArgsError> {
    raw.into_iter()
        .map(|arg| {
            arg.into_string().map_err(|_| ArgsError {
                message: NOT_UTF8.to_string(),
            })
        })
        .collect()
}

/// 解析命令行（第 7 节）：`argv` 不含程序名。
///
/// 只管结构：认不认得这个参数、值的类型对不对、子命令对不对。哪些参数能一起用、值的范围，由后面的卡加。
/// `--help`、`-h`、`help` 子命令给 `Parsed::Print(帮助)`；`--version`、`-V` 给 `Parsed::Print(version_text() + "\n")`；
/// 别的不对一律是 `ArgsError`，`message` 是一行：`openagent: <clap 说的原因> (see 'openagent --help')`。从不退出进程。
pub fn parse(argv: &[String]) -> Result<Parsed, ArgsError> {
    let full = std::iter::once(PROGRAM.to_string()).chain(argv.iter().cloned());
    match Args::try_parse_from(full) {
        Ok(args) => Ok(Parsed::Run(args)),
        Err(error) => match error.kind() {
            ErrorKind::DisplayHelp => Ok(Parsed::Print(error.to_string())),
            ErrorKind::DisplayVersion => Ok(Parsed::Print(format!("{}\n", version_text()))),
            _ => Err(ArgsError {
                message: usage_message(&error),
            }),
        },
    }
}

/// 用法错的那一行：取 clap 说明的第一行，去掉开头的 `error: `。
fn usage_message(error: &clap::Error) -> String {
    let rendered = error.to_string();
    let first = rendered.lines().next().unwrap_or_default();
    let reason = first.strip_prefix("error: ").unwrap_or(first);
    format!("{PROGRAM}: {reason} (see '{PROGRAM} --help')")
}

/// 版本那一行（R0-5）：`openagent <版本号> (<系统> <CPU>)`，编译时给了不空的 `OPEN_AGENT_BUILD_COMMIT` 就是
/// `openagent <版本号> (<系统> <CPU>, <提交>)`。系统和 CPU 是 `std::env::consts::OS`、`ARCH`。`--version` 和 `doctor` 都用它。
pub fn version_text() -> String {
    let base = format!(
        "{PROGRAM} {} ({} {}",
        env!("CARGO_PKG_VERSION"),
        std::env::consts::OS,
        std::env::consts::ARCH
    );
    match option_env!("OPEN_AGENT_BUILD_COMMIT").filter(|commit| !commit.is_empty()) {
        Some(commit) => format!("{base}, {commit})"),
        None => format!("{base})"),
    }
}

/// `--max-cost` 的值换成百万分之一个货币单位（C3）：十进制数，例如 `2.5` → `2500000`，精确换算、不经浮点；
/// 最多 6 位小数，多了、不是十进制数、溢出 `u64`，都报用法错。
pub fn cost_micros(text: &str) -> Result<u64, ArgsError> {
    let _ = text;
    todo!()
}
```

`--help` 里的英文说明以上面各字段属性里的 `help` 字符串为准，不另写。

### 1.1 Phase 1 的开关 {#flags-phase1}

| 开关 | 值的类型 | 默认值 | 和谁不能一起用（见 {#args-rules}） | 含义 |
|---|---|---|---|---|
| `-p <PROMPT>` | 字符串，不能是空的或只有空白 | 没有 | `--continue`、`--end`；任何子命令 | 发这句话，跑到停稳就退出（一次性）。只有短参数 `-p` |
| `--json` | 开关 | 关 | 任何子命令（`doctor --json` 是 `doctor` 自己的开关，不算）；必须和 `-p`、`--continue`、`--approve`、`--reject`、`--end` 之一一起用 | stdout 每行一个 `Update`，带 `"v":1`（{#json}） |
| `--resume <ID>` | 会话编号 | 没有 | `--session-id`；任何子命令 | 续一个已有的会话；不存在就报错退出 1 |
| `--session-id <ID>` | 会话编号 | 没有 | `--resume`；任何子命令 | 不存在就用这个编号新开；已存在就等于 `--resume <ID>` |
| `--session-dir <DIR>` | 目录 | `<全局目录>/sessions` | 子命令 `list`、`doctor` | 会话放在哪；相对路径接在当前目录后面 |
| `--profile <NAME>` | 权限档名 | `config.toml` 的 `profile`，再没有就是 `default` | `--end`；任何子命令 | 新会话用哪份权限档；续会话时只决定 `ask`（{#open}） |
| `--model <NAME>` | 模型条目名 | `config.toml` 的 `model`；都没有就报错 | `--end`；任何子命令 | 新会话用哪个模型；续会话时就是中途换模型 |
| `--approve <SEQ>` | 非负整数 | 没有 | `--reject`、`--continue`、`--end`；任何子命令；要有 `--resume` 或 `--session-id` | 批准停在这个 seq 的那次批准里的全部调用，只批原参数 |
| `--reject <SEQ>` | 非负整数 | 没有 | `--approve`、`--continue`、`--end`；任何子命令；要有 `--resume` 或 `--session-id` | 拒绝停在这个 seq 的那次批准里的全部调用 |
| `--continue` | 开关 | 关 | `-p`、`--approve`、`--reject`、`--end`；任何子命令；要有 `--resume` 或 `--session-id` | 续一个停下的会话：暂停、中断的发 `Resume{Continue}`；停在预算上的配合 `--max-steps`、`--max-cost` 发 `Resume{Budget}` |
| `--end` | 开关 | 关 | `-p`、`--approve`、`--reject`、`--continue`、`--max-steps`、`--max-cost`、`--model`、`--profile`；任何子命令；要有 `--resume` 或 `--session-id` | 发 `Cancel{End}`，永久关闭会话 |
| `--max-steps <N>` | 整数，1 到 4294967295 | 不限 | `--end`；任何子命令 | 新会话：记进 `SessionStarted.limits`。续会话停在预算上：新的步数上限（绝对值） |
| `--max-cost <AMOUNT>` | 十进制数，大于 0，最多 6 位小数 | 不限 | `--end`；任何子命令 | 新会话：记进 `SessionStarted.limits`。续会话停在预算上：新的花费上限（绝对值）。单位是货币单位，换算见 {#max-cost} |
| `--debug` | 开关 | 关 | 任何子命令 | 运行时的诊断按行写到 stderr（{#debug}）；不改 stdout 和退出码 |
| `-h`、`--help` | 开关 | 关 | 无 | 打帮助到 stdout，退出码 0 |
| `-V`、`--version` | 开关 | 关 | 无 | 打一行 `openagent <版本号> (<系统> <CPU>[, <提交>])` 到 stdout，退出码 0 |

子命令：

| 子命令 | 前面能写的开关 | 做什么 |
|---|---|---|
| `openagent list <表>` | 无 | 列一张名字表（{#list}） |
| `openagent sessions` | `--session-dir` | 列会话目录里的会话（{#sessions}） |
| `openagent doctor [--json]` | 无 | 查这台机器能不能跑（{#doctor}） |

### 1.2 Phase 2 起才有的开关 {#flags-later}

| 开关 | 值的类型 | 哪个 phase 有 | 含义 |
|---|---|---|---|
| `--agent <角色>` | 角色名 | Phase 2 | 用哪个角色开会话 |
| `--request-id <id>` | 字符串 | Phase 2 | 去重编号；和 `--session-id` 配着用，重试不会开出第二个会话 |
| `--pack <目录>` | 目录 | Phase 2 | 加一个包 |

Phase 1 的 `Args` 里没有这三个字段；写了就是 clap 报的“不认识的参数”，退出码 1。

### 1.3 参数组合的规矩 {#args-rules}

`args::parse` 先让 clap 解析结构（现有代码，不改）；clap 成功、拿到 `Args` 之后，按下面的顺序查，第一条不过的就返回 `ArgsError`，后面的不再查。

`ArgsError.message` 一律是一行：`openagent: <原因> (see 'openagent --help')`。`main.rs` 把它原样打到 stderr，退出码 1。下表“原因”一列是 `<原因>` 的原文。

| 顺序 | 条件 | 原因 |
|---|---|---|
| 1 | 有子命令，且下列字段按这个顺序第一个“写了”的不在该子命令允许的清单里：`prompt`（`-p`）、`json`（`--json`）、`resume`、`session_id`、`session_dir`、`profile`、`model`、`approve`、`reject`、`continue_`（`--continue`）、`end`、`max_steps`、`max_cost`、`debug`。允许的清单：`sessions` 只许 `session_dir`；`list`、`doctor` 什么都不许 | `<开关> cannot be used with the <子命令> command`，`<开关>` 写命令行上的样子（`-p`、`--json`、`--session-dir`），`<子命令>` 是 `list`、`sessions`、`doctor` |
| 2 | 下列成对的开关按这个顺序，第一对两个都写了：(`--resume`, `--session-id`)、(`--approve`, `--reject`)、(`--continue`, `-p`)、(`--continue`, `--approve`)、(`--continue`, `--reject`)、(`--end`, `-p`)、(`--end`, `--approve`)、(`--end`, `--reject`)、(`--end`, `--continue`)、(`--end`, `--max-steps`)、(`--end`, `--max-cost`)、(`--end`, `--model`)、(`--end`, `--profile`) | `<前一个> and <后一个> cannot be used together` |
| 3 | 按 `--approve`、`--reject`、`--continue`、`--end` 的顺序，第一个写了、却既没写 `--resume` 也没写 `--session-id` 的 | `<开关> needs --resume or --session-id` |
| 4 | 写了 `--json`，却没写 `-p`、`--continue`、`--approve`、`--reject`、`--end` 里的任何一个 | `--json needs -p, --continue, --approve, --reject or --end` |
| 5 | 写了 `-p`，值去掉首尾空白后是空的 | `-p needs a non-empty prompt` |
| 6 | 写了 `--resume`，`agent_runtime::is_session_id(值)` 为假；再查 `--session-id` | `invalid session id '<值>'` |
| 7 | `--max-steps` 是 0 | `--max-steps must be at least 1` |
| 8 | 写了 `--max-cost`：先 `cost_micros(值)`，出错就返回它的 `ArgsError`；结果是 0 | `--max-cost must be greater than 0` |

- “写了”：`Option` 是 `Some`，开关是 `true`。
- 都过了返回 `Ok(Parsed::Run(args))`，`args` 原样（`max_cost` 仍是字符串；`open::session`、`oneshot::budget_limits` 再调 `cost_micros` 取数，这时不会出错）。
- 子命令后面的开关由 clap 自己管（例如 `doctor --session-dir x` 是 clap 报的不认识的参数）。
- 原因里插进的用户输入（`--session-id`、`--max-cost` 的值，clap 报的用法错里的参数）照 `one_line` 转义。
- 例子：`openagent --json doctor` → `openagent: --json cannot be used with the doctor command (see 'openagent --help')`；`openagent -p x doctor` → `openagent: -p cannot be used with the doctor command (see 'openagent --help')`。

### 1.4 `--max-cost` 的换算（`cost_micros`） {#max-cost}

`cost_micros(text)` 把十进制的货币单位换成百万分之一（`Limits.max_cost_micros` 的单位）。整数运算，不经浮点。

1. `text` 必须整个匹配 `[0-9]+` 或 `[0-9]+\.[0-9]+`（只有 ASCII 数字和一个点；不许正负号、空白、指数、`.5`、`2.`）。不匹配 → 原因 `--max-cost must be a decimal number such as 2.5: <text>`。
2. 小数部分超过 6 位 → 原因 `--max-cost has more than 6 decimal places: <text>`。
3. 结果 = 整数部分 × 1000000 + 小数部分右边补 0 到 6 位后的值。中途溢出 `u64` → 原因 `--max-cost is too large: <text>`。
4. 出错时 `ArgsError.message` 是整行 `openagent: <原因> (see 'openagent --help')`。

| 输入 | 结果 |
|---|---|
| `2.5` | `Ok(2500000)` |
| `3` | `Ok(3000000)` |
| `0.000001` | `Ok(1)` |
| `007.10` | `Ok(7100000)` |
| `0` | `Ok(0)`（是 0 由 `parse` 第 8 条报错） |
| `18446744073709.551615` | `Ok(18446744073709551615)` |
| `18446744073709.551616` | 原因 `--max-cost is too large: 18446744073709.551616` |
| `1.0000001` | 原因 `--max-cost has more than 6 decimal places: 1.0000001` |
| `abc`、`-1`、`1e3`、`.5`、`2.`、空串、` 1` | 原因 `--max-cost must be a decimal number such as 2.5: <输入原样>` |

## 2 三种运行方式 {#modes}

### 2.1 接线和选哪种（`run.rs`） {#modes-pick}

<!-- include: crates/agent-cli/src/run.rs -->
```rust
//! 接线（第 7 节、C1–C5）：`main.rs` 把 `doctor` 以外的命令都交给这里的 `main`。读环境、分派、打印报错都在这里；
//! 读配置和开会话在 `open.rs`，读更新在 `feed.rs`，两种对话方式在 `oneshot.rs`、`interactive.rs`。

use std::io::Write;

use crate::args::Args;
use crate::exit::Exit;

/// 这个包里还没做的命令打印的那一行（R0-5）：装好的程序不 panic，说清楚现在能用什么。
pub const NOT_IN_THIS_BUILD: &str =
    "openagent: this command is not available in this build yet (available: --version, --help, doctor)";

/// 跑一次（第 7 节、C1–C5、`11-cli.md#modes`）。
///
/// 现在的函数体（R0-5）：把 `NOT_IN_THIS_BUILD` 打到 stderr，返回 `Exit::Usage`（退出码 1）。不用 `todo!()`，因为装好的
/// 程序不能 panic。Phase 1 的卡把整个函数体换掉、删掉这个常量，做成下面这些（细节和顺序以 `11-cli.md#modes-pick` 为准）：
/// 1. 建 tokio 运行时，后面都在它里面跑。
/// 2. 读环境：全局目录（`agent_runtime::os::global_dir()`）、当前目录（`std::env::current_dir()`，项目目录是它的真实路径）、
///    主目录（`std::env::home_dir()`）。
/// 3. `open::load`；打印 `cfg.warnings`。
/// 4. `list <表>`：打印那张表。`sessions`：`open::runtime` 再 `list("jsonl")`，打印。
/// 5. 对话：`open::session`；人看的方式打印 `openagent: session <id>`；`Feed::start`。交互模式下，会话是续开的、停在预算上、
///    又写了 `--max-steps` 或 `--max-cost`，先用这个 `Feed` 续预算（`oneshot::budget_limits`）。写了 `-p`、`--continue`、
///    `--approve`、`--reject`、`--end` 之一交给 `oneshot::run`，否则交给 `interactive::run`。
/// 6. 上面任何一步返回 `Failure`：调 `Failure::write` 打到 stderr，返回它的退出码。
/// 7. `--debug`：给运行时一个诊断出口，每条诊断经 `crate::one_line` 写成 stderr 上的一行。
pub fn main(args: Args) -> Exit {
    let _ = args;
    let _ = writeln!(std::io::stderr(), "{NOT_IN_THIS_BUILD}");
    Exit::Usage
}
```

`main.rs` 把 `doctor` 交给 `doctor::run`，别的都交给 `run::main(args)`。`run::main` 只做接线：读环境、调别的模块、打印 `Failure`、选方式。按这个顺序：

1. 建 tokio 运行时：`tokio::runtime::Builder::new_multi_thread().enable_all().build()`；建不出来 → stderr `openagent: cannot start the async runtime: <io 错误的 to_string()>`，退出码 1。后面都在它里面跑（`block_on`）；返回前调 `shutdown_timeout(Duration::from_millis(2000))`。
2. 读环境：全局目录、当前目录和项目目录、主目录（{#open} 第 1 到 3 步）。
3. `open::load(&global, &project, &cwd, home.as_deref(), &args)`（{#open} 第 4 到 7 步），取出 `loaded.shutdown` 的克隆。`loaded.cfg.warnings` 每条打一行 stderr：`openagent: warning: <one_line(原文)>`。
4. `--debug`：造诊断出口，记作 `diagnostics`；没写是 `None`。诊断出口是 `run.rs` 里的私有类型，实现 `Diagnostics`：`line(text)` 锁住 stderr，写 `one_line(text)` 加 `\n`，写失败不管（{#debug}）。
5. 按下表选，第一行条件成立的算：

| 条件 | 做什么 |
|---|---|
| 子命令 `list` | {#list} |
| 子命令 `sessions` | {#sessions} |
| 写了 `-p`、`--continue`、`--approve`、`--reject`、`--end` 之一 | 第 6 步，再 `oneshot::run(feed, &args, opened.fresh).await`（{#oneshot}）；带 `--json` 时输出照 {#json} |
| 别的 | 第 6、7 步，再 `interactive::run(feed).await`（{#interactive}） |

6. 开会话：`open::session(loaded, &args, home, diagnostics).await` 得到 `opened`。人看的方式（没写 `--json`）打一行 stderr：`openagent: session <id>`。再 `Feed::start(opened.session, sink, opened.fresh).await`，`sink` = `Sink{out: Box::new(std::io::stdout()), err: Box::new(std::io::stderr()), json: args.json}`。`opened.runtime` 留到内层 `async fn` 返回时才丢（在那之后外层才等收尾）。
7. 只在交互模式：会话是续开的（`!opened.fresh`）、`feed.status()` 是 `Suspended{reason: Budget{..}}`、`oneshot::budget_limits(&args, feed.limits())` 是 `Some(limits)` → 先 `feed.resume(ResumeCause::Budget{limits}).await`（打印照 {#human}）。一次性模式不在这里做，{#oneshot} 自己做。
8. 上面任何一步返回 `Err(failure)`：`failure.write(&mut std::io::stderr())`，返回 `failure.exit`，后面的不做。

读完配置以后（第 3 步打警告到第 8 步）放在一个内层 `async fn` 里，它返回时 `Feed`、`Session`、`Runtime` 都已经丢掉；开会话失败的那条路也经过它。外层接着调 `shutdown.wait(5 秒)`（`agent_std::Shutdown`：等服务自己退 2 秒，取消后等 exec 收尾最多 2 秒，留 1 秒余量；各服务同时收，不累加），再返回退出码。等的时候又来一个停止信号就不等了：`tokio::select!` 里另一支是 `StopSignals::new()` 的 `next()`；登记失败就只等 `wait`。第 1 步的 `shutdown_timeout` 留着。

### 2.2 读配置、开或续会话（`open.rs`） {#open}

<!-- include: crates/agent-cli/src/open.rs -->
```rust
//! 读配置、建名字表、开或续会话（第 7 节、C2、C3、G5、G6、`11-cli.md#open`）。
//!
//! 输入全是参数：全局目录、项目目录、当前目录、主目录都由 `run.rs` 读好传进来。这里不读环境变量、不读当前目录、不打印；
//! 出错返回 `Failure`，由调用方打印。`list`、`sessions` 只用 `load`（和 `runtime`），不查权限档和模型：配置里权限档写错的人
//! 也能跑 `openagent list profiles`。

use std::path::{Path, PathBuf};
use std::sync::Arc;

use agent_runtime::{Diagnostics, Registry, Runtime, Session, SessionId};
use agent_std::config::Config;

use crate::args::Args;
use crate::errors::Failure;

/// `load` 的结果（`11-cli.md#open` 第 4 到 7 步）：读好的配置和名字表。`cfg.warnings` 留在里面，由 `run.rs` 打印。
pub struct Loaded {
    /// 全局目录（`run.rs` 用 `agent_runtime::os::global_dir()` 取的）。
    pub global: PathBuf,
    /// 项目目录：当前目录的真实路径（`run.rs` 取的）；也是新会话的根目录。
    pub project: PathBuf,
    /// 项目是不是被列为可信（`11-cli.md#open` 第 4 步算的）。
    pub trusted: bool,
    /// 会话目录，已经建好。
    pub session_dir: PathBuf,
    /// 按层读好的配置。
    pub cfg: Config,
    /// 名字表，`agent_std::register` 已经填好。
    pub registry: Registry,
}

/// 开或续会话的结果（`11-cli.md#open` 第 12 步）。
pub struct Opened {
    /// 运行时；会话用完之前不能丢。
    pub runtime: Runtime,
    /// 打开着的会话。
    pub session: Session,
    /// 会话编号。
    pub id: SessionId,
    /// 这次运行新开的（走的是 `start`）是 `true`；续开的（走的是 `open`）是 `false`。
    pub fresh: bool,
}

/// 读配置、建名字表（`11-cli.md#open` 第 4 到 7 步）：项目可不可信、按层读配置、定会话目录并建好、`Registry::new()` 再
/// `agent_std::register`。`cwd` 是没取真实路径的当前目录，只给相对的 `--session-dir` 接在后面用。`home` 是主目录，
/// 原样交给 `config::load`（找全局那一处 `.agents/skills`）。不查权限档和模型。
pub fn load(
    global: &Path,
    project: &Path,
    cwd: &Path,
    home: Option<&Path>,
    args: &Args,
) -> Result<Loaded, Failure> {
    let _ = (global, project, cwd, home, args);
    todo!()
}

/// 建运行时（`11-cli.md#open` 第 11 步）：名字表、模型表、提示词表交给运行时，时钟、编号、密钥用默认实现，`options` 从
/// 配置里取。`diagnostics` 是 `--debug` 的诊断出口，没写是 `None`。`sessions` 用它建好再 `list("jsonl")`。
pub fn runtime(loaded: Loaded, diagnostics: Option<Arc<dyn Diagnostics>>) -> Runtime {
    let _ = (loaded, diagnostics);
    todo!()
}

/// 开或续会话（`11-cli.md#open` 第 8 到 12 步）：定权限档和 `ask`、查模型、算只读根，用 `runtime` 建运行时，再 `start`
/// 或 `open`。`home` 是用户主目录（`std::env::home_dir()`，`run.rs` 取的），只用来找 `<home>/.agents/skills`。
pub async fn session(
    loaded: Loaded,
    args: &Args,
    home: Option<PathBuf>,
    diagnostics: Option<Arc<dyn Diagnostics>>,
) -> Result<Opened, Failure> {
    let _ = (loaded, args, home, diagnostics);
    todo!()
}
```

一次性和交互走全部 12 步；`list` 只走到第 7 步；`sessions` 走到第 7 步，再加第 11 步。任何一步出错：返回 `Failure`（各步写的是 `Failure.line`，不带 `openagent: `；退出码写在后面），后面的不做。`open.rs` 自己不打印，由 `run.rs` 调 `Failure::write`。

`run.rs` 读好、当参数传进来的（`open.rs` 不读环境变量、不读当前目录）：

1. 全局目录 `global`：`agent_runtime::os::global_dir()`。`Err(e)` → `Failure::new(e.message, Exit::Usage)`。
2. 当前目录 `cwd`：`std::env::current_dir()`；项目目录 `project`：`agent_runtime::os::real_path(&cwd)`。任何一个出错 → `cannot read the current directory: <io 错误>`，退出码 1。项目目录也是新会话的根目录。
3. 主目录 `home`：`std::env::home_dir()`（`Option<PathBuf>`），给第 5 步和第 10 步用。

`load(global, project, cwd, home, args)`：

4. 项目可不可信：`trusted = agent_std::config::layers::project_trusted(global, project)`，`Err(e)` → `errors::config(&e)`。层：`layers::standard(global, project, trusted)`。
5. 读配置：`agent_std::config::load(&layers, home)`；`Err(e)` → `errors::config(&e)`（退出码 1）。`cfg.warnings` 原样留在结果里，由 `run.rs` 打印（{#modes-pick} 第 3 步）。
6. 会话目录：写了 `--session-dir` 就用它（相对路径接在 `cwd` 后面，不取真实路径）；没写就是 `global.join("sessions")`。调 `agent_runtime::os::create_private_dir`；出错 → `cannot create the session directory <display_path(目录)>: <io 错误>`，退出码 1。
7. 名字表：`Registry::new()`，再 `agent_std::register(&mut registry, &cfg, &session_dir)`。`Err(RegistryError::Duplicate{name})` → `duplicate registration of '<name>'`，退出码 1。成功时 `register` 返回 `Shutdown`，放进 `Loaded.shutdown`。返回 `Loaded{global, project, trusted, session_dir, cfg, registry, shutdown}`（`trusted` 是第 4 步算出的）。

`list`、`sessions` 只用到这里：不查权限档，不查模型。理由：配置里权限档写错、还没选模型的人，也要能跑 `openagent list profiles`、`openagent sessions` 找原因。

`session(loaded, args, home, diagnostics)`：第 8 到 12 步，按这个顺序。第 8 到 10 步只读 `loaded`；第 11 步把它交给运行时，所以后面要用的东西（`project`、`session_dir`、`cfg.file.compactor`、第 8、9 步的结果）在第 11 步之前取好。

8. 权限档：名字 = `--profile` > `cfg.file.profile` > `default`。`cfg.profiles.get(名字)` 是 `None` → `unknown permission profile '<名字>' (see openagent list profiles)`，退出码 1。再调 `agent_std::config::profiles::check_tools(名字, 档, &TOOLS, &cfg.mcp)`，`TOOLS` = `["bash", "edit", "read", "write"]`（每项 `String`）；出错 → `errors::config(&e)`。`ask` = 这份档的 `ask`。
   - 续会话也这样取 `ask`：这一次运行的 `--profile` > 配置的 `profile` > `default` 那份档的 `ask`。理由：`ask` 说的是“这一次运行有没有人能批准”（G6），本来就是每次打开重新给的，不记在日志里；两种取法都不会让没批准的工具跑起来。会话的权限规则以日志里记的权限档（`SessionStarted.names.profile`）为准，`--profile` 在续会话时只决定 `ask`。
9. 模型：
   - 写了 `--model`，`cfg.models.get(名字)` 是 `None` → `unknown model '<名字>' (see openagent list models)`，退出码 1。新开、续开都查。
   - 新会话的模型名 = `--model` > `cfg.file.model`。这一步只算，不报错：都没有记作“没选”；有但 `cfg.models` 里查不到记作“查不到”。到第 12 步真要 `start` 时才报：“没选” → `no model selected: pass --model or set model in config.toml`；“查不到” → `unknown model '<名字>' (see openagent list models)`；退出码都是 1，都不调 `start`。续开的会话用日志里记的模型，不要这一项。
10. 只读根，按这个顺序放进 `ro_roots`（和前面放过的路径相同就不再放；前 3 项每一项都要是目录，各做 `agent_runtime::os::real_path`，出错就跳过；第 4、5 项是目录时取 `real_path` 的结果，不存在或是文件时用 `<project 的真实路径>/<名字>`）：
    1. `global.join("skills")`；
    2. `home` 下的 `.agents/skills`（`home` 是 `None` 就跳过这一项）；
    3. `global` 本身，条件是它在 `project` 里面（两边都做 `real_path` 之后，按路径段比，`global` 以 `project` 开头）；
    4. 项目被列为可信时（`loaded.trusted` 为真）：`project.join(".open-agent")`、`project.join(".agents")`。是目录时取真实路径；不存在或者是文件时放进 `<project 的真实路径>/.open-agent`、`<project 的真实路径>/.agents`。
    5. `project.join(".git")`，可信不可信都放，`open::git_ro_root(project)` 给了值就放：两边都做 `os::real_path` 后用 `os::path_starts_with` 比，是目录、真实路径在项目里面、又不是项目本身时返回它的真实路径；不存在或是文件时返回 `<project 的真实路径>/.git`；链接到项目外或项目本身、悬空的链接返回 `None`。理由：下一次跑 git 命令时，git 会执行 `.git` 里的钩子和 `config` 里的 `core.hooksPath`、`core.fsmonitor`、过滤器，跑的人是用户或跑道，不经过审批；模型不该能用写文件的工具在那里埋命令。链接到项目外的目录时，外面的目录会整个变成只读根，默认权限档的 `read` 不用审批就能读；链接到项目本身会把整个项目变成只读。工作树的 `.git` 是文件时自己也能被改写（能改成指向别的 git 目录），不存在时还能写一个带 `core.fsmonitor` 的 `.git/config`，所以这两种情况也列 `<project 的真实路径>/.git`；悬空的链接 `resolve` 本来就报错，不列。
    - 第 3、4、5 项的理由：这些目录（或还没建出来的目录、能改写的 `.git` 文件）里的东西下次打开时带着权限生效（`config.toml` 里要启动的进程、权限档、角色、`.git` 里的钩子和配置）。它们本来就在根目录里面，读得到；列进只读根只多一个效果：`Env::resolve` 对它们的写一律回 `ReadOnly`（`08-std-store-env.md#env-resolve`：只读根放在根目录里面时只读根优先，写的时候和只读根比路径段不分大小写），模型不能用写文件的工具给自己加权限，也不能改写 `.git`。不可信项目的 `.open-agent` 不列：那一层本来就带不了权限。bash 能写这些目录，那是 `10-std-extensions.md` 里写明的边界。
11. 建运行时：`runtime(loaded, diagnostics)`，就是 `Runtime::new(RuntimeParts{registry, models: cfg.models, prompts: cfg.prompts, clock: Arc::new(SystemClock), ids: Arc::new(RandomIds), secrets: Arc::new(EnvSecrets), diagnostics, options})`。
    - `options` = `RuntimeOptions{ext: cfg.file.ext.clone(), abort_grace_ms: 2000, truncate: TruncateLimits{max_lines: cfg.file.limits.tool_output_max_lines, max_bytes: cfg.file.limits.tool_output_max_bytes}}`。
    - `diagnostics`：`--debug` 时是 `run.rs` 造的写 stderr 的实现（{#debug}），否则 `None`。
12. 开或续，按下表。`store` 一律是 `"jsonl"`。

| 写了 | 做什么 | `fresh` |
|---|---|---|
| `--resume <id>` | `runtime.open("jsonl", &SessionId(id), over)`。`Err(e)` → `errors::runtime(&e, &session_dir)`；会话不存在时那一行是 `session '<id>' not found in <display_path(会话目录)>`，退出码 1 | `false` |
| `--session-id <id>` | 先 `open`；`Err(Store(NotFound{..}))` 时改成 `start`，`cfg.id = Some(SessionId(id))`；`open` 的别的错误 → `errors::runtime(&e, &session_dir)` | `open` 成功是 `false`；改成 `start` 是 `true` |
| 都没写 | `start`，`cfg.id = Some(RandomIds.session_id())`（命令行自己生成编号，一开始就知道编号） | `true` |

- 新会话的 `SessionConfig`：`{id, store: "jsonl", root: project, ro_roots, names, limits, labels: 空, ask}`。
  - `names` = `Names{model: <第 9 步的模型名>, effort: None, env: "local", compactor: cfg.file.compactor 或 "summary", tools: ["bash", "edit", "read", "write"], extensions: ["instructions", "skills", "permissions", "mcp"], profile: <第 8 步的名字>, role: None}`。
  - `limits` = `Limits{max_steps: --max-steps, max_cost_micros: --max-cost 经 args::cost_micros 换算}`，没写的那一项是 `None`（新会话还没有上限可沿用，没写就是不限）。
- 续会话的 `Overrides`：`{model: --model, ro_roots, ask, root: Some(project)}`。
- `start` 的错误 → `errors::runtime(&e, &session_dir)`，退出码 `Exit::from_error(&e)`。
- 续会话的 `runtime.open` 返回 `WrongRoot` 时 `open.rs` 自己拼 `Failure`：`session <id> was started in <session_root>; run openagent from that directory (current: <cwd_root>)`，退出码 1；别的错误才交给 `errors::runtime`（8.2 的 `WrongRoot` 说明）。
- 成功返回 `Opened{runtime, session, id, fresh}`。`openagent: session <id>` 那一行由 `run.rs` 打（{#modes-pick} 第 6 步）；停止信号由 `Feed::start` 登记（{#updates}）。

### 2.3 读更新的规矩（`Feed`） {#updates}

<!-- include: crates/agent-cli/src/feed.rs -->
```rust
//! 读更新（第 7 节、C1、C4、RT7、RT8、`11-cli.md#updates`）：订阅一个会话、记查找表、按规矩打印、发命令再读到停稳、
//! 处理 `Lagged` 和停止信号。一次性和交互共用一个 `Feed`。
//!
//! 打印只经 `Sink`（测试换成内存缓冲）；不读环境变量。只用 `Session` 的 `send`、`resume`、`cancel`、`subscribe` 和订阅流的
//! `head()`、`settled()`，不调 `Session::status`。

use std::io::{self, Write};

use agent_runtime::{
    Ask, CallId, CancelMode, Json, Limits, ResumeCause, Seq, Session, SessionId, Status,
};

use crate::errors::Failure;
use crate::os_signals::StopSignal;

/// 往哪儿写（第 7 节）：程序里是 stdout、stderr；测试换成内存缓冲。
pub struct Sink {
    /// 打印的输出：人看的文字，或 `--json` 的行。
    pub out: Box<dyn Write + Send>,
    /// 报错和提示。
    pub err: Box<dyn Write + Send>,
    /// `--json`：`out` 上每行一个 `Update`（`print::json_line`），否则写 `print::human` 的文字。
    pub json: bool,
}

/// 一个会话的订阅和它的查找表（`11-cli.md#updates`）。
///
/// 字段是私有的，写卡的人换成真的：会话、当前的订阅流、`StopSignals`、`Sink`、这次运行开始时的 `head()`、新开的会话与否、
/// 已经处理过的最大 seq、会话编号、最近一次停稳的状态、现在的上限、查找表（`AssistantMessage` 和
/// `Suspended{Approval}`，键是 seq）、收到过停止信号没有、这次等待里发过的是 `Cancel{Graceful}` 还是 `Cancel{Now}`。
pub struct Feed {
    /// 占位：写卡时换成真的字段。
    _todo: (),
}

impl Feed {
    /// 开始读一个会话（`11-cli.md#updates` 的 `Feed::start` 第 1 到 5 步）：登记停止信号（登记不了是 `Failure`
    /// `cannot listen for stop signals: <io 错误>`，退出码 1）；`subscribe(1)`；读到 `head()`，记进查找表；`fresh`（这次运行
    /// 新开的会话）时补发的事件也打印，续开的不打印；开始的状态取 `settled()`，它是 `None` 就接着读到第一条 `Settled`。
    /// 要在 tokio 运行时里调。
    pub async fn start(session: Session, sink: Sink, fresh: bool) -> Result<Feed, Failure> {
        let _ = (session, sink, fresh);
        todo!()
    }

    /// 会话编号：第 1 条事件 `SessionStarted` 里的。
    pub fn id(&self) -> &SessionId {
        todo!()
    }

    /// 最近知道的停稳状态：开始时是 `start` 取到的；之后是最近一次等到的 `Settled`（或 `Lagged` 以后 `settled()` 给的）。
    pub fn status(&self) -> &Status {
        todo!()
    }

    /// 日志里现在的上限：`SessionStarted.limits`，之后每条 `Resumed{cause: Budget{limits}}` 整个换掉它。
    pub fn limits(&self) -> &Limits {
        todo!()
    }

    /// seq 是 `of` 的那条 `Suspended{reason: Approval{asks}}` 的 `asks`，按原来的顺序；查不到是空的。
    pub fn asks(&self, of: Seq) -> &[Ask] {
        let _ = of;
        todo!()
    }

    /// 一个调用的工具名和参数：调用编号 `c<seq>_<n>` 里的 seq 那条 `AssistantMessage` 里 `id == call` 的 `ToolCall`；
    /// 查不到是 `None`（调用方写 `unknown` 和 `null`）。
    pub fn tool_call(&self, call: &CallId) -> Option<(&str, &Json)> {
        let _ = call;
        todo!()
    }

    /// 这次运行收到过停止信号（在等 `Settled` 时，或经 `stop_signal`）。
    pub fn stopping(&self) -> bool {
        todo!()
    }

    /// 往哪儿写：一次性、交互的提示和批准提示都经它写。
    pub fn sink(&mut self) -> &mut Sink {
        todo!()
    }

    /// 发一条消息（`Send`，内容是一个 `Text` 块，`text` 原样；`request_id` 是 `None`），再按 `11-cli.md#updates` 的等法读到这条命令对应的那条 `Settled`（见过的最大 seq 不小于命令返回的接受点之后的第一条），返回它的状态。
    /// 被拒、出错都是 `Err(Failure)`（`11-cli.md#updates` 的“等停稳”第 2 步）；等的时候照 `11-cli.md#signals-rules` 处理停止信号。
    pub async fn send(&mut self, text: &str) -> Result<Status, Failure> {
        let _ = text;
        todo!()
    }

    /// 发 `Resume{cause}`，再按 `11-cli.md#updates` 的等法读到这条命令对应的那条 `Settled`（见过的最大 seq 不小于命令返回的接受点之后的第一条），返回它的状态；被拒、出错、停止信号同 `send`。
    pub async fn resume(&mut self, cause: ResumeCause) -> Result<Status, Failure> {
        let _ = cause;
        todo!()
    }

    /// 发 `Cancel{mode}`，再按 `11-cli.md#updates` 的等法读到这条命令对应的那条 `Settled`（见过的最大 seq 不小于命令返回的接受点之后的第一条），返回它的状态；被拒、出错、停止信号同 `send`。
    pub async fn cancel(&mut self, mode: CancelMode) -> Result<Status, Failure> {
        let _ = mode;
        todo!()
    }

    /// 等下一个停止信号（交互模式在提示符上和读输入一起 `select!`）；收到了，`stopping()` 以后是 `true`。监听断了是 `Err`。
    pub async fn stop_signal(&mut self) -> io::Result<StopSignal> {
        todo!()
    }
}
```

一次性和交互共用一个 `Feed`。它只用 `Session` 的 `send`、`resume`、`cancel`、`subscribe` 和订阅流的两个取值，不调 `Session::status`，不看事件的 `at_ms`（时钟会被调）。`Feed` 要是 `Send`：验收 A2 把 `oneshot::run(feed, ..)` 放进 `tokio::spawn`（`16-ci-and-gates.md#a2`）。

`Session::send`、`resume`、`cancel` 返回 `Result<Seq, CallError>`：`Ok(seq)` 的 `seq` 是这条命令的接受点，即它被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内；一条没落就是原来的最后一条）。

订阅流的两个取值（`agent_runtime::UpdateStream`，订阅登记那一刻同时取，规矩以 `subscribe.rs` 的文档为准）：

- `head()`：登记那一刻日志里最后一条已落盘事件的 seq（不小于 1）。这次订阅补发的事件 seq 都不大于它；seq 比它大的都是登记之后才落盘的。
- `settled()`：`Some(状态)` = 登记那一刻会话停稳着，登记之前接受的输入该发的 `Settled` 都发过了，这个订阅收到的每条 `Settled` 都属于登记之后才被接受的输入；`状态` 是那一刻的对外状态。`None` = 有已经接受的输入还没处理到停稳，这一轮的 `Settled` 一定会到这个订阅上（除非先收到 `Lagged`）。

等一条命令的结果，规矩只有一条（`14-phase2.md` 的 `agent` 工具等子会话用的也是这一条，原话相同）：

- 等一条命令的结果（`05-runtime-driver.md#wait`）：命令返回接受点（`Seq`）；在订阅流上读，记“见过的最大 seq”（这条订阅的 `head()` 和读到的每条事件的 seq 里最大的）；见过的最大 seq 不小于接受点之后读到的第一条 `Settled` 才是结果，在它之前读到的 `Settled` 丢掉。
- 等的时候又发了命令：被接受 → 接受点取两者里大的；被拒 → 接受点不变。
- `Lagged{resume_from}`：丢掉旧流，从 `resume_from` 重新订阅，见过的最大 seq 取大（新订阅的 `head()` 一定不小于接受点）；先看新订阅的 `settled()`：`Some(状态)` → 结果就是它；是 `None` → 回到上面接着读（处理过的 seq 跳过），读到的第一条 `Settled` 就是结果。

为什么不能只等“发完命令之后的下一条 `Settled`”：`Settled` 不带归属，命令之外的输入也会引出它。扩展的工具在会话空闲时用留下的出口 `emit`，会话接受它、落一条 `Custom`、停稳了再发一条 `Settled`；`Feed` 那时不在读，这条 `Settled` 留在流里，下一条命令一读就读到它，会把上一轮的状态当成这一轮的结果。收到停止信号时 `Feed` 自己发的 `cancel` 被接受，也会让流里多出一条 `Settled`。接受点之后才落盘的事件都在这条命令被接受之后，所以“见过的最大 seq 不小于接受点”之前读到的 `Settled` 都属于更早的输入。一条事件都没落的命令，接受点就是它被接受之前最后一条事件的 seq，可能拿到它被接受之前的那条 `Settled`：那时状态没变（状态只由事件决定），结果一样。来龙去脉见 `05-runtime-driver.md#wait`。

`Feed` 里记的：`h0`（`start` 第一次订阅的 `head()`）、`fresh`、`max`（处理过的最大 seq，开始是 0，去重用）、`seen`（见过的最大 seq：每次订阅后取 `max(seen, 这条订阅的 head())`，每读到一条事件取 `max(seen, 它的 seq)`）、`target`（这次等的接受点）、会话编号、状态、上限、两张查找表（`AssistantMessage`、`Suspended{reason: Approval{..}}`，键都是 seq）、`stopping`（收到过停止信号没有）、这次等待里发过的取消（没有、`Graceful`、`Now`）。

处理一条事件（下面各处都这样做，按这个顺序）：

1. `seen = max(seen, seq)`。`seq <= max`：丢掉（重订阅以后的重复），不做别的。
2. `max = seq`。
3. 记下：`SessionStarted{session, limits, ..}` → 编号 = `session`，上限 = `limits`；`Resumed{cause: Budget{limits}}` → 上限整个换成 `limits`；`AssistantMessage` → 进查找表；`Suspended{reason: Approval{..}}` → 进查找表。别的不记。
4. 打印：`fresh` 或 `seq > h0` 时打印；否则不打印（续开的会话补发的历史）。只按 seq 判断。

打印一条更新：`sink.json` 时写 `print::json_line(&update)` 加 `\n` 到 `sink.out`；否则用 `Feed` 里的 `HumanPrinter`（{#human-lines}）：`print(&update)` 是 `Some(text)` 就写 `text`。写完 flush `sink.out`；写失败不管。`Progress` 都打印；`Lagged` 不打印；`Settled` 见“等停稳”。

`Feed::start(session, sink, fresh)`：

1. 登记停止信号：`StopSignals::new()`；`Err(e)` → `Err(Failure::new(format!("cannot listen for stop signals: {e}"), Exit::Usage))`。在拿到 `Session` 之后才登记；之前（读配置、起 MCP 服务时）收到的信号照系统默认处理。
2. `stream = session.subscribe(1)`；`h0 = stream.head()`；`seen = h0`。
3. 读，直到 `max >= 当前订阅的 head()`：事件照“处理一条事件”；`Progress` 照打印；`Lagged{resume_from}` 照下面“`Lagged`”的第 1、2 步重订阅（`h0` 不变）；流断了照“流断了”。会话编号取自补发的第 1 条事件 `SessionStarted`。
4. 开始的状态：最后一次订阅的 `settled()` 是 `Some(s)` → 状态 = `s`；是 `None`（刚 `open`、`start` 完不该有，也要处理）→ 接着读，直到第一条 `Settled{status}`，状态 = `status`（这一条不打印；清空 `HumanPrinter` 的前缀）。这时还没发过命令，目标当作 0：读到的第一条 `Settled` 就算数。中途的事件、`Progress`、`Lagged`、流断了照上面处理。
5. 返回 `Feed`。

等停稳（`send`、`resume`、`cancel` 三个方法共用，照上面“等一条命令的结果”那条规矩）：

1. 发命令：
   - `send(text)`：`session.send(InboundDraft{origin: Origin::User, content: vec![Block::Text{text: text.to_string()}], labels: Labels::new()}, None)`。
   - `resume(cause)`：`session.resume(cause)`。
   - `cancel(mode)`：`session.cancel(mode)`。
2. 发命令的三种返回：
   - `Ok(seq)` → `target = seq`，第 3 步。
   - `Err(CallError::Rejected(r))` → 这条命令什么都没落，它自己不引出 `Settled`；状态没变。`sink.json` 时先补打一行 `json_line(&Update::Settled{status: <现在的状态>})`（退出码来自状态时，最后一行总是 `Settled`）。返回 `Err(errors::reject(&r, <编号>, <现在的状态>))`，退出码是 `Exit::from_status(<现在的状态>)`。
   - `Err(CallError::Failed(e))` → 返回 `Err(errors::runtime(&e, Path::new("")))`（会话开着，不会是 `NotFound`，用不到目录）。
3. 读，直到读到算数的 `Settled`；同时等停止信号（`tokio::select!`，规矩见 {#signals-rules}）：
   - 事件：照“处理一条事件”。`Progress`：打印。
   - `Settled{status}`，`seen >= target`：这就是结果。状态 = `status`；`sink.json` 时打印这一行，否则清空 `HumanPrinter` 的前缀（{#human-lines}）；清掉“这次等待里发过的取消”；返回 `Ok(status)`。
   - `Settled{status}`，`seen < target`：属于更早的输入。丢掉：不打印，不改状态，接着读。
   - `Lagged{resume_from}`：照下面“`Lagged`”。
   - 流断了：照“流断了”。
   - 停止信号：照 {#signals-rules} 发 `cancel`。返回 `Ok(seq)` → `target = max(target, seq)`；被拒 → `target` 不变，不打印；接着读。

`Lagged{resume_from}`（订阅方太慢，丢了更新）。结果照 `05-runtime-driver.md#wait` 第 4 步，Feed 另外要先把新流里补发的事件处理完：

1. 丢掉旧的流，`stream = session.subscribe(resume_from)`；`seen = max(seen, stream.head())`；在等一条命令时，这时 `seen >= target` 一定成立（新订阅的 `head()` 不小于接受点）。
2. 读，直到 `max >= stream.head()`：事件照“处理一条事件”（seq 处理过的丢掉）；`Progress` 照打印；又来 `Lagged` 就从第 1 步再来。
3. 补读时读到 `Err(Stopped{..})`（驱动已停，新流没有补发的事件）：`stream.settled()` 是 `Some(s)` → 照第 4 步处理；是 `None` → 照“流断了”处理。
4. 看 `stream.settled()`：是 `Some(s)`，在等一条命令时，结果就是 `s`（丢掉的更新里就有那条 `Settled`）：当作收到了 `Settled{status: s}`，照“等停稳”第 3 步 `seen >= target` 那一条处理（`sink.json` 时打印 `Settled{status: s}` 这一行）。在 `start` 里：回到 `start` 第 4 步。
5. 是 `None` → 回到“等停稳”第 3 步接着读：读到的第一条 `Settled` 就是结果。

不用 `Session::status` 判断停没停稳：它和订阅不是同一时刻取的，也说明不了还欠不欠一条 `Settled`（给暂停着的会话发消息，状态一直是 `Suspended{Paused}`，之后照样有一条 `Settled`）。

流断了：

- `Some(Err(e))` → `Err(errors::runtime(&e, Path::new("")))`。
- `None`（还没等到要的 `Settled` 就结束）→ `Err(Failure::new("the session stopped", Exit::Interrupted))`（退出码 6）。驱动循环退出时（`05-runtime-driver.md#driver`；这里 `Feed` 拿着 `Session`，只会是落盘失败或驱动自己 panic），订阅流先给 `Err(Stopped{message})` 再结束。

找批准的调用：停稳的状态是 `Suspended{reason: SuspendKind::Approval{of}}` 时，`feed.asks(of)` 是查找表里 seq 等于 `of` 的那条 `Suspended{reason: SuspendReason::Approval{asks}}` 的 `asks`，按原来的顺序；查不到是空的。`Settled` 之前它一定已经到了（先发事件、后发 `Settled`）；续开的会话停在批准上，它在补发里。

找调用的工具名和参数：`feed.tool_call(call)`。调用编号是 `c<助手消息的 seq>_<n>`，取 `c` 和第一个 `_` 之间的十进制数；查找表里这个 seq 的 `AssistantMessage`，在它的 `content` 里找 `ToolCall{id == call}`，返回 `Some((name, args))`。编号格式不对、没有这条消息、没有这个块 → `None`，调用方把名字写成 `unknown`、参数写成 `null`。

`stop_signal()`：等 `StopSignals::next()`；收到了把 `stopping` 设成 `true` 再返回。

### 2.4 一次性 {#oneshot}

<!-- include: crates/agent-cli/src/oneshot.rs -->
```rust
//! 一次性运行（第 7 节、C2–C4、G6、`11-cli.md#oneshot`）：`-p`、`--continue`、`--approve`、`--reject`、`--end`，跑到停稳就
//! 按状态退出。命令都经 `Feed` 发；提示、批准提示、报错都经 `feed.sink()` 写，不直接碰 stdout、stderr。

use agent_runtime::Limits;

use crate::args::Args;
use crate::exit::Exit;
use crate::feed::Feed;

/// 跑一次性流程（`11-cli.md#oneshot` 第 1 到 6 步），返回退出码。`fresh`：会话是这次运行新开的（走的是 `start`）。
pub async fn run(feed: Feed, args: &Args, fresh: bool) -> Exit {
    let _ = (feed, args, fresh);
    todo!()
}

/// 续预算用的新上限（C3、T13）：`--max-steps`、`--max-cost` 都没写是 `None`；否则写了的那一项用新值（`--max-cost` 经
/// `args::cost_micros` 换算），没写的那一项沿用 `current`（日志里现在的上限），不会变成不限。新的上限是绝对值。
pub fn budget_limits(args: &Args, current: &Limits) -> Option<Limits> {
    let _ = (args, current);
    todo!()
}
```

`oneshot::run(feed, args, fresh)`。前提：`run.rs` 已经开好会话、`Feed::start` 过（{#modes-pick}）。记 `S0 = feed.status().clone()`，`<id>` = `feed.id()`。

- “发 X 再等”= 调 `feed.send`、`feed.resume`、`feed.cancel` 之一，拿到 `Ok(status)` 就是新的状态。
- 拿到 `Err(failure)`：`failure.write(&mut *feed.sink().err)`，返回 `failure.exit`（被拒时 `Feed` 已经在 `--json` 的 stdout 上补过 `Settled`）。
- “打一行 X”：`Failure::new(X, 退出码).write(&mut *feed.sink().err)`，就是 stderr 上的 `openagent: X`。
- “退出”= 按 {#exit-status} 由最后的状态取退出码返回。

`budget_limits(args, current)`：续预算用的新上限。

- `--max-steps`、`--max-cost` 都没写 → `None`。
- 否则 `Some(Limits{max_steps: --max-steps 或 current.max_steps, max_cost_micros: cost_micros(--max-cost) 或 current.max_cost_micros})`：写了的那一项用新值，没写的那一项沿用 `current`（日志里现在的上限，`feed.limits()`）。理由：一道上限不该因为用户只提高了另一道就悄悄消失。命令行没有去掉上限的开关。
- 新的上限是绝对值，整个替换旧的。`--max-cost` 在 `args::parse` 里查过，这里 `cost_micros` 不会出错（出错就当没写）。

步骤：

1. `--end`：发 `Cancel{End}` 再等，退出。会话已经结束时 `cancel` 被拒（`Reject::Ended`），照上面“拿到 `Err`”处理，那一行是 `session '<id>' has ended`，退出码 8。
2. `--continue`：看 `S0`。
   - `Suspended{Paused}`、`Interrupted{..}`：发 `Resume{Continue}` 再等，进第 5 步。
   - `Suspended{Budget{..}}`：`budget_limits(args, feed.limits())` 是 `Some(limits)` → 发 `Resume{Budget{limits}}` 再等，进第 5 步；是 `None` → 第 6 步的提示，退出码 5。
   - `Suspended{Approval{..}}`：进第 5 步（打印批准提示，退出码 2）。
   - `Idle`：打一行 `session '<id>' has nothing to continue`，退出码 0。
   - `Ended`：打一行 `session '<id>' has ended`，退出码 8。
   - `Running`（停稳的状态不会是它）：进第 6 步。
3. 写了 `-p`：发 `Send`（`feed.send(<-p 原样>)`）再等。之后：
   - `S0` 是 `Suspended{Paused}` 或 `Interrupted{..}`：消息只是排了队，再发 `Resume{Continue}` 再等（只做这一次）。
   - `S0` 是 `Suspended{Budget{..}}`，`budget_limits(args, feed.limits())` 是 `Some(limits)`：再发 `Resume{Budget{limits}}` 再等（只做这一次）。
   - 然后进第 4 步。
4. 写了 `--approve <n>` 或 `--reject <n>`（可以和 `-p` 一起，在第 3 步之后做）：看当前状态 `feed.status()`。
   - `Suspended{Approval{of}}` 且 `of == n`：取 `feed.asks(of)`，按顺序每个调用一个决定：`--approve` 是 `Approve{edited_args: None}`，`--reject` 是 `Reject{note: None}`。发 `Resume{Approval{of, decisions}}` 再等，进第 5 步（这个开关只用这一次）。
   - `Suspended{Approval{of}}` 且 `of != n`：打一行 `session '<id>' is waiting for approval at seq <of>, not <n>`，退出码 2。
   - 别的状态：打一行 `session '<id>' is not waiting for approval`，退出码按当前状态（{#exit-status}）。
5. 收尾：看最后的状态。
   - 停在预算上，会话是续开的（`!fresh`），`budget_limits(args, feed.limits())` 是 `Some(limits)`，这一次运行还没发过 `Resume{Budget}`：发 `Resume{Budget{limits}}` 再等，再做第 5 步。
   - 别的：第 6 步，退出。
6. 退出前的提示（只在人看的方式里打，`--json` 时不打），打到 stderr：

| 最后的状态 | 先做 | stderr 那一行 |
|---|---|---|
| `Suspended{Approval{of}}` | 每个 `ask` 打一段批准提示到 `feed.sink().out`（{#approval}） | `openagent: waiting for approval at seq <of>; continue with --resume <id> --approve <of> or --reject <of>` |
| `Suspended{Paused}` | 无 | `openagent: session '<id>' is paused; continue with --resume <id> --continue` |
| `Suspended{Budget{kind: Steps}}` | 无 | `openagent: session '<id>' stopped at its step limit; continue with --resume <id> --continue --max-steps <n>` |
| `Suspended{Budget{kind: Cost}}` | 无 | `openagent: session '<id>' stopped at its cost limit; continue with --resume <id> --continue --max-cost <amount>` |
| `Interrupted{..}` | 无 | `openagent: session '<id>' was interrupted; continue with --resume <id> --continue` |
| `Idle`、`Ended`、`Running` | 无 | 不打 |

- `<n>`、`<amount>` 照原样写这几个字，是给人填的。
- `Resume{Budget}` 被拒、原因是 `NeedBudget`（新的上限不比已经用掉的高，例如停在步数上却只提高了花费）：照“拿到 `Err`”处理，stderr 那一行是 `openagent: the new limits must be higher than what session '<id>' has already used`，退出码 5（状态仍是 `Suspended{Budget}`）；不再打第 6 步的提示。
- 收到停止信号之后（`feed.stopping()` 是 `true`，{#signals}），不再发任何新命令：第 2 到 5 步里还没发的都不发，直接到第 6 步。
- `--json` 时，这一次运行一条命令都没发（没调过 `send`、`resume`、`cancel`）就退出的（没东西可续、`--continue` 停在批准上、批准的 seq 不对、没在等批准、停在预算上没给上限、会话已结束），退出前补打一行 `json_line(&Update::Settled{status: feed.status().clone()})` 到 `feed.sink().out`，保证最后一行是 `Settled`。发过命令的，最后一行已经由 `Feed` 打过（停稳的那条，或被拒时补的那条）。出错退出（`Failed`、流出错、流断了，{#errors-cli}）不补。

### 2.5 交互 {#interactive}

<!-- include: crates/agent-cli/src/interactive.rs -->
```rust
//! 交互模式（第 7 节、C5）：按行读、流式打印、遇到要批准就问 y/n；Ctrl-C 一次是立刻停，再按一次退出。
//!
//! 读更新、发命令、停止信号都经 `Feed`；提示和批准提示经 `feed.sink()` 写。标准输入由这里自己读。

use crate::exit::Exit;
use crate::feed::Feed;

/// 跑交互模式（C5、`11-cli.md#interactive`）：不进 A1–A7，由命令行自己的测试守着。`feed` 是 `run.rs` 开好的（续开且停在
/// 预算上又给了上限时，`run.rs` 已经用它续过预算）。
pub async fn run(feed: Feed) -> Exit {
    let _ = feed;
    todo!()
}

/// 解析一行 y/n 回答（C5：批准只有 y/n）；认不出返回 `None`，再问一次。
pub fn yes_no(line: &str) -> Option<bool> {
    let _ = line;
    todo!()
}
```

`run.rs` 开好会话、`Feed::start` 过、需要时先续过预算（{#modes-pick} 第 6、7 步），再交给 `interactive::run(feed)`。提示、批准提示都写到 `feed.sink()`；“打一行 X”= `Failure::new(X, 退出码).write(&mut *feed.sink().err)`。`<id>` = `feed.id()`。

1. 看 `feed.status()`：
   - `Ended` → 打一行 `session '<id>' has ended`，返回 `Exit::Ended`。
   - `Suspended{Budget{kind}}` → 打 {#oneshot} 第 6 步表里对应的那一行，返回 `Exit::Budget`。
   - `Suspended{Approval{of}}` → 先做批准（{#approval-interactive}），再看第 3 步的状态表（`Settled` 的状态）。
   - 别的 → 第 2 步。
2. 往 `feed.sink().out` 写 `> `（不换行，flush），读标准输入一行；同时等 `feed.stop_signal()`（`tokio::select!`）。
   - 收到停止信号（或 `stop_signal` 返回 `Err`）：返回 `Exit::from_status(feed.status())`。
   - 读到结尾（EOF）：返回 `Exit::from_status(feed.status())`。
   - 读出的字节不是 UTF-8：打一行 `input is not valid UTF-8`（不退出），回到第 2 步。
   - 去掉行尾的 `\r\n` 或 `\n`（只去一个）。去掉首尾空白后是空的：回到第 2 步，什么都不发。
   - 否则：记下 `before = feed.status().clone()`；`feed.send(这一行)`（去掉了行尾、没去别的空白）。`before` 是 `Suspended{Paused}` 或 `Interrupted{..}` 时，再 `feed.resume(ResumeCause::Continue)`。
   - 任何一次返回 `Err(failure)`：`failure.write(&mut *feed.sink().err)`，返回 `failure.exit`。
3. 看停稳的状态：
   - `Idle`、`Suspended{Paused}`、`Interrupted{..}` → 回到第 2 步（下一句话会续上它）。
   - `Suspended{Approval{..}}` → 批准（{#approval-interactive}），批完再看第 3 步。
   - `Suspended{Budget{..}}` → 打 {#oneshot} 第 6 步表里对应的那一行，返回 `Exit::Budget`。
   - `Ended` → 返回 `Exit::Ended`。
   - `Running`（停稳的状态不会是它）→ 返回 `Exit::from_status(feed.status())`。
4. 信号：在等 `Settled` 时由 `Feed` 处理（{#signals-rules}），读到 `Settled` 后回到第 2 步；在提示符上见第 2 步。
5. 读标准输入：`tokio::io::stdin()` 包一个 `BufReader`，按 `\n` 读出字节（`read_until`），再查 UTF-8。
6. 借用：`feed.asks(of)`、`feed.tool_call(call)` 返回的是借用，写提示（要 `feed.sink()`）之前先 `to_vec()`、`to_string()`、`clone()` 出来。

`yes_no(line)`：去掉首尾空白，不分大小写：`y`、`yes` → `Some(true)`；`n`、`no` → `Some(false)`；别的 → `None`。

### 2.6 `--end` {#end}

- 写法：`openagent --resume <id> --end`（或 `--session-id <id> --end`）。可以加 `--json`、`--debug`、`--session-dir`。
- `feed.cancel(CancelMode::End)`：读到 `Settled{status: Ended}`，退出码 8。人看的方式打印 `[session ended]`。
- 会话已经结束：`cancel` 返回 `Rejected(Ended)`，stderr `openagent: session '<id>' has ended`，退出码 8；`--json` 时 stdout 最后一行是 `Feed` 补打的 `{"v":1,"type":"Settled","status":{"type":"Ended"}}`。
- 结束之后再发消息（`--resume <id> -p x`）：`send` 返回 `Rejected(Ended)`，同一句，退出码 8。

### 2.7 `--debug` {#debug}

- 写了 `--debug`，`run.rs` 造一个 `Diagnostics` 的实现交给 `open::session`、`open::runtime`（{#open} 第 11 步）：`line(text)` 锁住 stderr，写 `one_line(text)` 加 `\n`，写错了不管。这个实现是 `run.rs` 里的私有类型。
- 转义：`agent_cli::one_line`，每个 `is_unsafe_for_terminal` 为真的字符（控制字符和双向文本控制字符）换成它的 `escape_default()`，保证一条诊断一行。别的不改，不加前缀，不加时间。每行写什么由运行时定，命令行原样转出。
- 不改 stdout、不改退出码。

## 3 退出码 {#exit}

<!-- include: crates/agent-cli/src/exit.rs -->
```rust
//! 退出码（第 7 节的退出码表、C4、S6、RT11）。

use agent_runtime::{RuntimeError, Status};

/// 退出码（第 7 节）。3 不再使用，也不挪作他用（N39），所以没有这个变体。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Exit {
    /// 0：停稳在 `Idle`。
    Idle = 0,
    /// 1：用法或配置错；日志版本比程序新（`UnsupportedLogVersion`，S6）。
    Usage = 1,
    /// 2：等批准。
    Approval = 2,
    /// 4：已暂停。
    Paused = 4,
    /// 5：预算用完。
    Budget = 5,
    /// 6：被中断或出错。
    Interrupted = 6,
    /// 7：会话被别的进程占着（RT11）。
    Locked = 7,
    /// 8：会话已结束（`Ended`，C4）。
    Ended = 8,
}

impl Exit {
    /// 退出码的数字（第 7 节）：就是变体的值。
    pub fn code(self) -> u8 {
        self as u8
    }

    /// 停稳时按对外状态取退出码（3.6 的对照表、第 7 节）。
    pub fn from_status(status: &Status) -> Exit {
        let _ = status;
        todo!()
    }

    /// 运行时出错时取退出码：`Locked` 是 7，`UnsupportedLogVersion` 是 1（第 7 节、S6、RT11）。
    pub fn from_error(err: &RuntimeError) -> Exit {
        let _ = err;
        todo!()
    }
}
```

### 3.1 全表 {#exit-table}

| 码 | 什么情况 | 对应 |
|---|---|---|
| 0 | 停稳在空闲；`--version`、`--help` 正常结束；`list`、`sessions` 正常结束；`doctor` 没有 `fail`；`--continue` 时没东西可续 | `Status::Idle` |
| 1 | 用法错（含参数不是合法 UTF-8、参数组合不对）；配置读不懂；名字查不到；日志版本比程序新；会话编号不对；`--resume` 的会话不存在；发的消息被扩展扣下（钩子 3 出错，什么都没落）；`doctor` 有 `fail`；Phase 0 的包里还没做的命令 | `RuntimeError::Store(UnsupportedLogVersion \| NotFound \| BadSessionId \| Exists)`、`Env(_)`、`UnknownName{..}`、`Assemble{..}`、`Withheld{..}`；`ConfigError` |
| 2 | 等批准 | `Status::Suspended{reason: Approval{..}}` |
| 3 | 不用，也不挪作他用 | 无 |
| 4 | 已暂停 | `Status::Suspended{reason: Paused}` |
| 5 | 预算用完 | `Status::Suspended{reason: Budget{..}}` |
| 6 | 被中断或出错；收到第二次停止信号直接退出 | `Status::Interrupted{..}`、`Status::Running`；`RuntimeError::Store(Conflict \| Corrupt \| BadBlobHash \| BlobTooLarge \| BlobQuota \| Io)`、`Stopped{..}`、`NotOpen{..}` |
| 7 | 会话被别的进程占着 | `RuntimeError::Store(Locked{..})` |
| 8 | 会话已结束 | `Status::Ended`；命令被拒、原因是 `Reject::Ended` |

### 3.2 `from_status` {#exit-status}

| `Status` | `Exit` |
|---|---|
| `Idle` | `Idle`（0） |
| `Running` | `Interrupted`（6）：只在第二次停止信号直接退出时会遇到 |
| `Suspended{reason: Approval{..}}` | `Approval`（2） |
| `Suspended{reason: Paused}` | `Paused`（4） |
| `Suspended{reason: Budget{..}}` | `Budget`（5） |
| `Interrupted{..}` | `Interrupted`（6） |
| `Ended` | `Ended`（8） |

`match` 写全每个变体，不写 `_ =>`。

### 3.3 `from_error` {#exit-error}

| `RuntimeError` | `Exit` |
|---|---|
| `Store(Locked{..})` | `Locked`（7） |
| `Store(UnsupportedLogVersion{..})` | `Usage`（1） |
| `Store(NotFound{..})`、`Store(BadSessionId{..})`、`Store(Exists{..})` | `Usage`（1） |
| `Store(Conflict{..})`、`Store(Corrupt{..})`、`Store(BadBlobHash{..})`、`Store(BlobTooLarge{..})`、`Store(BlobQuota{..})`、`Store(Io{..})` | `Interrupted`（6） |
| `Env(_)` | `Usage`（1） |
| `UnknownName{..}` | `Usage`（1） |
| `Assemble{..}` | `Usage`（1） |
| `Withheld{..}` | `Usage`（1） |
| `Stopped{..}` | `Interrupted`（6） |
| `NotOpen{..}` | `Interrupted`（6） |
| `WrongRoot{..}` | `Usage`（1） |

- `match` 写全 `RuntimeError` 和 `StoreError` 的每个变体，不写 `_ =>`（`EnvError` 整个归一类，可以写 `Env(_)`）。
- `CallError` 的两种：`Failed(e)` → `from_error(&e)`；`Rejected(r)` → 打一行 stderr，退出码看现在的状态 `from_status(feed.status())`（`errors::reject`，{#updates} 的“等停稳”第 2 步）。

## 4 `--json` 的每一行 {#json}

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

<!-- include: crates/agent-kernel/src/status.rs -->
```rust
//! 对外状态（3.3）：由状态算出。

use crate::prelude::*;

/// 对外的会话状态（3.3、R15）。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum Status {
    /// 空闲。
    Idle,
    /// 在跑。
    Running,
    /// 停着，等调用方。
    Suspended {
        /// 停的种类。
        reason: SuspendKind,
    },
    /// 被中断。
    Interrupted {
        /// 中断的原因（出错时只带 class，不带出错文字）。
        cause: StopCause,
        /// 让它停下的那条 `Suspended` 的 seq（= `state.epoch`）。要出错文字，用 `subscribe(of)` 取那条事件。
        of: Seq,
    },
    /// 永久关闭。
    Ended,
}

/// 对外状态里停的种类（3.3）：`Approval | Paused | Budget`。
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "type")]
pub enum SuspendKind {
    /// 等人工批准。
    Approval {
        /// 那条 `Suspended` 事件的 seq；批准时要带上它。
        of: Seq,
    },
    /// 调用方要求停。
    Paused,
    /// 预算用完。
    Budget {
        /// 哪一种预算。
        kind: BudgetKind,
    },
}

/// 由状态算出对外状态（3.3）。`Stopped{Interrupted{cause}}` → `Interrupted{cause, of: state.epoch}`。桩：恒为 `Idle`。
pub fn status(state: &State) -> Status {
    let _ = state;
    Status::Idle
}
```

### 4.1 一行的写法 {#json-line}

- `json_line(update)`：`serde_json::to_string(update)` 得到以 `{"type":` 开头的文字，去掉开头的 `{`，前面接 `{"v":1,`。不带换行；调用方每行后面写 `\n`。
- 序列化不会失败（键都是字符串）；万一失败，返回 `{"v":1}`。
- 字段顺序就是类型里的顺序（derive 的序列化）；`args`、`data` 这类 `Json` 值里的键按字典序（工作区不开 `preserve_order`）。
- 一行一个 `Update`。字符串里的换行由 JSON 转义成 `\n`，所以一个 `Update` 永远是一行。

### 4.2 哪些行会出现 {#json-which}

- `Event`：{#updates} 规矩下要打印的事件（新开的会话是全部；续开的是 seq 大于开始时 `head()` 的），每条一行，按 `seq` 递增。
- `Progress`：全部。
- `Settled`：每条命令停稳一行（`Lagged` 以后由 `settled()` 得知已经停稳的，也打一行）。读到但不算数的 `Settled`（见过的最大 seq 小于接受点，{#updates}）不打印。一次运行可能发好几条命令（先 `Send` 再 `Resume{Continue}`），就有好几行；**最后一行一定是最后的 `Settled`**，带完整的对外状态：命令被拒时 `Feed` 补打一行，一条命令都没发就退出时 {#oneshot} 补打一行。出错退出（stderr 有一行报错，退出码来自 `from_error`）时没有这一行。
- `Lagged`：不打印（`Feed` 自己重订阅，补发的事件按 `seq` 去重）。
- `--json` 时 stdout 上只有这些行；提示、批准提示都不打。stderr 照常有报错。

### 4.3 例子 {#json-examples}

例子里的数字和文字是举例；形状以 `wire.rs`、`event.rs`、`status.rs` 的类型为准。

```json
{"v":1,"type":"Event","event":{"v":1,"seq":1,"at_ms":1765366496123,"body":{"type":"SessionStarted","session":"s1","root":"/work","names":{"model":"deepseek-flash","env":"local","compactor":"summary","tools":["bash","edit","read","write"],"extensions":["instructions","skills","permissions","mcp"],"profile":"default"},"limits":{},"labels":[]}}}
{"v":1,"type":"Event","event":{"v":1,"seq":2,"at_ms":1765366496130,"body":{"type":"Inbound","origin":{"type":"User"},"content":[{"type":"Text","text":"write hi to a.txt"}],"labels":[]}}}
{"v":1,"type":"Progress","progress":{"type":"ModelDelta","text":"Sure","thinking":false}}
{"v":1,"type":"Event","event":{"v":1,"seq":3,"at_ms":1765366497001,"body":{"type":"AssistantMessage","content":[{"type":"Text","text":"Sure"},{"type":"ToolCall","id":"c3_0","name":"write","args":{"content":"hi","path":"a.txt"}}],"stop":"ToolUse","model":"deepseek-flash","upto":2,"labels":[]}}}
{"v":1,"type":"Event","event":{"v":1,"seq":4,"at_ms":1765366497002,"body":{"type":"Usage","model":"deepseek-flash","served_by":"deepseek-flash","input_tokens":900,"output_tokens":40,"cache_read":0,"cache_write":0,"context_used":940,"context_window":1000000,"cost_micros":318}}}
{"v":1,"type":"Event","event":{"v":1,"seq":5,"at_ms":1765366497010,"body":{"type":"Suspended","reason":{"type":"Approval","asks":[{"call":"c3_0","reason":"write needs approval","summary":"write /work/a.txt"}]}}}}
{"v":1,"type":"Settled","status":{"type":"Suspended","reason":{"type":"Approval","of":5}}}
```

另外几种：

| 种类 | 例子 |
|---|---|
| 工具开始 | `{"v":1,"type":"Event","event":{"v":1,"seq":7,"at_ms":1765366498000,"body":{"type":"ToolStarted","call":"c3_0","grant":{"by":{"type":"Approval"},"reason":"approved"}}}}` |
| 工具结果 | `{"v":1,"type":"Event","event":{"v":1,"seq":8,"at_ms":1765366498020,"body":{"type":"ToolResult","call":"c3_0","status":"Ok","content":[{"type":"Text","text":"wrote 2 bytes"}],"labels":[]}}}` |
| 出错停下 | `{"v":1,"type":"Event","event":{"v":1,"seq":9,"at_ms":1765366499000,"body":{"type":"Suspended","reason":{"type":"Interrupted","cause":{"type":"Failed","class":"Auth","message":"401 invalid api key"}}}}}` |
| 会话结束 | `{"v":1,"type":"Event","event":{"v":1,"seq":12,"at_ms":1765366500000,"body":{"type":"Ended"}}}` |
| 工具输出片段 | `{"v":1,"type":"Progress","progress":{"type":"ToolOutput","call":"c3_0","text":"line 1\n"}}` |
| 警告 | `{"v":1,"type":"Progress","progress":{"type":"Warning","message":"model call failed (Overloaded); retrying in 2.0s (attempt 1)"}}` |
| 停稳：空闲 | `{"v":1,"type":"Settled","status":{"type":"Idle"}}` |
| 停稳：暂停 | `{"v":1,"type":"Settled","status":{"type":"Suspended","reason":{"type":"Paused"}}}` |
| 停稳：预算 | `{"v":1,"type":"Settled","status":{"type":"Suspended","reason":{"type":"Budget","kind":"Steps"}}}` |
| 停稳：被停下 | `{"v":1,"type":"Settled","status":{"type":"Interrupted","cause":{"type":"Cancelled"},"of":7}}` |
| 停稳：崩溃后恢复 | `{"v":1,"type":"Settled","status":{"type":"Interrupted","cause":{"type":"Crashed"},"of":7}}` |
| 停稳：出错 | `{"v":1,"type":"Settled","status":{"type":"Interrupted","cause":{"type":"Failed","class":"Auth"},"of":9}}` |
| 停稳：已结束 | `{"v":1,"type":"Settled","status":{"type":"Ended"}}` |

### 4.4 失败的类别 {#json-failclass}

最后一行 `Settled` 的状态是 `Interrupted{cause: Failed{class}}` 时，`class` 是机器可读的失败类别。出错的文字不在状态里，在 `seq == of` 的那条 `Suspended{reason: Interrupted{cause: Failed{class, message}}}` 事件里（同一次运行里已经作为一行 `Event` 打过）。

| `class` | 什么意思 | 调用方该怎么办 |
|---|---|---|
| `Auth` | 密钥不对或过期 | 换密钥，再 `--resume <id> --continue` |
| `Overloaded` | 厂商过载，重试用完了 | 过一会儿 `--continue` |
| `Transient` | 网络或临时错误，重试用完了 | 过一会儿 `--continue` |
| `ContextOverflow` | 上下文超长，压缩也没救回来 | 换窗口大的模型（`--model`）再 `--continue` |
| `Invalid` | 请求被厂商拒绝，或 Provider 出了错 | 看 `message`，多半是配置或程序的问题 |
| `Refused` | 模型拒绝回答 | 改说法，发新的话 |
| `Cancelled` | 模型调用被取消 | `--continue` |
| `Prepare` | 准备上下文出错（压缩器或钩子 1） | 看 `message` |

## 5 给人看的输出 {#human}

<!-- include: crates/agent-cli/src/print.rs -->
```rust
//! 打印（第 7 节、C4、G15、5.3 规矩 5）：`--json` 每行一个 `Update`；给人看的流式输出；批准提示；`list`、`sessions`。

use agent_runtime::{CallId, Json, SessionMeta, Table, Update};

/// `--json` 的一行（第 7 节）：一个 `Update`，带 `"v":1`；`Settled` 那一行带完整状态，含失败的 `class`（C4）。
pub fn json_line(update: &Update) -> String {
    let _ = update;
    todo!()
}

/// 给人看的流式输出（第 7 节）：返回要打印的文字；这条更新不用打印时返回 `None`。
pub fn human(update: &Update) -> Option<String> {
    let _ = update;
    todo!()
}

/// 批准提示的一条（G15）：显示工具名和完整的有效参数，不只是 `summary`。
pub fn approval_prompt(call: &CallId, name: &str, args: &Json, reason: &str) -> String {
    let _ = (call, name, args, reason);
    todo!()
}

/// `openagent list <表>` 的输出（5.3 规矩 5）：每个名字一行，写来自哪一层、盖掉了谁；不可信的同名条目标“不可信的同名条目已忽略”（G1）。
pub fn list_table<T>(table: &Table<T>) -> String {
    let _ = table;
    todo!()
}

/// `openagent sessions` 的输出（第 7 节）。
pub fn sessions(metas: &[SessionMeta]) -> String {
    let _ = metas;
    todo!()
}
```

### 5.1 `human(update)` {#human-lines}

返回要原样写到 stdout 的文字（自己带换行）；不用打印返回 `None`。下表“打印”一列里的 `\n` 是换行。

| 更新 | 打印 |
|---|---|
| `Progress{ModelDelta{text, thinking: false}}`，`text` 不空 | `<text>` |
| `Progress{ModelDelta{thinking: true}}`，或 `text` 是空的 | `None` |
| `Progress{Warning{message}}` | `[warning] <message>\n` |
| `Progress{ToolOutput{..}}`、`Progress{Custom{..}}` | `None` |
| `Event`：`AssistantMessage{content}` | 先：`content` 里有 `Text` 块就打一个 `\n`（结束流式打出的那段话）。再：每个 `ToolCall{id, name, args}` 一行 `[tool <id>] <name> <args 的紧凑 JSON>\n`。两样都没有 → `None` |
| `Event`：`ToolResult{call, status, content}` | `[result <call>] <状态>`；`status` 不是 `Ok` 且 `content` 里有 `Text` 块时，接 `: <第一个 Text 块的第一行>`；最后 `\n`。`<状态>` 是 `ok`、`error`、`denied`、`skipped`、`unknown` |
| `Event`：`Suspended{reason: Paused}` | `[paused]\n` |
| `Event`：`Suspended{reason: Budget{kind: Steps}}` | `[stopped: step limit reached]\n` |
| `Event`：`Suspended{reason: Budget{kind: Cost}}` | `[stopped: cost limit reached]\n` |
| `Event`：`Suspended{reason: Interrupted{cause: Cancelled}}` | `[interrupted: cancelled]\n` |
| `Event`：`Suspended{reason: Interrupted{cause: Crashed}}` | `[interrupted: the previous run crashed]\n` |
| `Event`：`Suspended{reason: Interrupted{cause: Failed{class, message}}}` | `[error <class>] <message>\n`，`<class>` 是 `FailClass` 的变体名（`Auth`） |
| `Event`：`Suspended{reason: Approval{..}}` | `None`（批准提示由流程打，{#approval}） |
| `Event`：`Compacted{upto, ..}` | `[context compacted up to seq <upto>]\n` |
| `Event`：`Ended` | `[session ended]\n` |
| `Event`：`SessionStarted`、`Inbound`、`ToolStarted`、`Resumed`、`Usage`、`Custom`、`Unknown` | `None` |
| `Settled`、`Lagged` | `None` |
| `Update` 以后加的变体（它是 `#[non_exhaustive]`） | `None` |

- 转义：打印的文字里，除了 `\n`、`\t`，每个 `is_unsafe_for_terminal` 为真的字符（`char::is_control` 和双向文本控制字符 `U+061C`、`U+200E`、`U+200F`、`U+202A` 到 `U+202E`、`U+2066` 到 `U+2069`；零宽连接符 `U+200D` 不转）换成它的 `escape_default()`（`\u{1b}` 写成 `\u{1b}` 这 8 个字符）。模型的回答里带终端控制码也不会到终端上。
- `[tool`、`[result`、`[error` 开头的这几行里，`<args>`、`<message>`、第一行文字里的 `\n`、`\t` 也转义，保证一行：这些地方用 `agent_cli::one_line`（{#cli-lib}）。
- 紧凑 JSON：`serde_json::to_string(args)`。

`HumanPrinter`（非 `--json` 的 `Feed` 用它；`print(update) -> Option<String>` 返回要写的文字）：把已经显示的增量记成前缀，`AssistantMessage` 到了补全正文，增量通道落后丢了增量时屏幕上也不少字。

- `new()` 造一个，前缀是空串。
- 收到非 thinking 的 `ModelDelta{text}`：`text` 不空时把 `text` 追加进前缀，返回 `human` 的同一段文字（`human_text(text)`）；空串和 thinking 的返回 `None`，不加前缀。
- 收到 `AssistantMessage{content}`：完整文字是 `content` 里所有 `Text` 块的 `text` 按顺序直接拼起来。
  - 前缀是完整文字的开头：返回 `human_text(完整文字去掉前缀的部分)`，有 `Text` 块时再接一个 `\n`，再接每个 `ToolCall` 的 `[tool` 行（同 `human`）。
  - 对不上（增量丢过，或顺序乱了）：返回 `\n[full text]\n`，接 `human_text(完整文字)`，接 `\n`，再接每个 `ToolCall` 的 `[tool` 行。
  - 处理完清空前缀。
- 收到 `Settled`：清空前缀，返回 `None`；`Feed` 在停稳时也把 `Settled` 交给打印机清空前缀，上一次回答没收到 `AssistantMessage` 时下一次也不会整段重打。
- 别的更新照 `human` 返回。
- 屏幕上的字是这一路返回的字符串按顺序拼起来；零增量时也打出完整正文。

### 5.2 `approval_prompt(call, name, args, reason)` {#approval-prompt}

```text
[approval] call <call> wants to run <name>
  reason: <reason>
  args:
    <serde_json::to_string_pretty(args) 的第 1 行>
    <第 2 行>
```

- 每行以 `\n` 结尾。`args` 的每一行前面加 4 个空格（`to_string_pretty` 自己缩进 2 个空格）。
- `<call>`、`<name>`、`<reason>` 里的控制字符和双向文本控制字符照 {#human-lines} 转义（`\n`、`\t` 也转）。
- `args` 的各行照 {#human-lines} 转义（每行先过 `human_text`，除 `\n`、`\t` 外每个控制字符和双向文本控制字符换成 `escape_default()`）。
- 例：`approval_prompt(&CallId("c3_0".into()), "write", &json!({"path":"a.txt","content":"hi"}), "write needs approval")` 返回

```text
[approval] call c3_0 wants to run write
  reason: write needs approval
  args:
    {
      "content": "hi",
      "path": "a.txt"
    }
```

### 5.3 `openagent list <表>` {#list}

1. `run.rs` 读好全局目录、当前目录和项目目录、主目录（{#open} 第 1 到 3 步），调 `open::load`（第 4 到 7 步），打警告（{#modes-pick} 第 3 步）。不查权限档，不开会话，不要模型。
2. 表名和取哪张表：

| 表名 | 取 |
|---|---|
| `providers`、`tools`、`extensions`、`envs`、`stores`、`compactors` | `registry` 的同名字段 |
| `models`、`prompts`、`profiles`、`mcp`、`skills` | `cfg` 的同名字段 |
| `roles`、`commands` | 空表（Phase 2 才有内容），打印空 |

3. 不是这 13 个名字 → stderr `openagent: unknown table '<名字>' (tables: commands, compactors, envs, extensions, mcp, models, profiles, prompts, providers, roles, skills, stores, tools)`，退出码 1。
4. `print::list_table(&表)` 打到 stdout，退出码 0。

`list_table(table)`：按 `table.names()` 的顺序，每个名字一行：

```text
<名字>  <来源>[  overrides: <来源>, <来源>][  ignored untrusted: <来源>, <来源>]
```

- 两个空格分隔。`overrides:` 段只在 `shadowed` 不空时有，按 `shadowed` 的顺序；`ignored untrusted:` 段只在 `ignored` 不空时有。表是空的返回空串。
- `<来源>` 的写法：

| `Source` | 写成 |
|---|---|
| `Code{package}` | `code <package>` |
| `File{layer: Builtin, path}` | `<path>`（内置的路径本身就是 `builtin:models.toml` 这种写法） |
| `File{layer: Global, path}` | `global <path>` |
| `File{layer: Project{trusted: true}, path}` | `project <path>` |
| `File{layer: Project{trusted: false}, path}` | `untrusted project <path>` |
| `Process{server}` | `mcp server <server>` |

- 名字和路径里的控制字符和双向文本控制字符照 {#human-lines} 转义（`\n`、`\t` 也转）。
- 例：`openagent list profiles`（没有配置文件）打印 `default  builtin:profiles/default.toml\nreadonly  builtin:profiles/readonly.toml\n`。

### 5.4 `openagent sessions` {#sessions}

1. `run.rs` 读好全局目录、当前目录和项目目录、主目录，调 `open::load`，打警告；先记下 `loaded.session_dir`，再 `open::runtime(loaded, diagnostics)`（{#open} 第 11 步；要 `Runtime` 才能 `list`）。不查权限档，不要模型。
2. `runtime.list("jsonl").await`；`Err(e)` → `errors::runtime(&e, &session_dir)`，`run.rs` 打印，退出码 `from_error`。
3. `print::sessions(&metas)` 打到 stdout，退出码 0。

`sessions(metas)`：按给的顺序（Store 已按开始时间、编号排好），每个一行：

```text
<id>  <开始时间>  <root>
```

- `<开始时间>`：`started_at_ms` 换成 UTC，写成 `YYYY-MM-DDTHH:MM:SSZ`，毫秒舍掉。自己算（从 1970-01-01 起的天数换年月日，公历），不加依赖。
- `<id>`、`<root>` 里的控制字符和双向文本控制字符照 {#human-lines} 转义（`\n`、`\t` 也转）。没有会话返回空串。
- 例：`[{id: "s1", started_at_ms: 0, root: "/w"}, {id: "b2", started_at_ms: 1765366496123, root: "/x y"}]` → `s1  1970-01-01T00:00:00Z  /w\nb2  2025-12-10T11:34:56Z  /x y\n`。

## 6 信号 {#signals}

<!-- include: crates/agent-cli/src/os_signals.rs -->
```rust
//! 停止信号（C1）。和系统有关的写法只在这个文件里（X26）。
//!
//! - Unix：SIGINT（Ctrl-C）、SIGTERM、SIGHUP，用 tokio 的 `signal::unix`。SIGHUP 只在 stderr 是终端时登记
//!   （`nohup` 会改掉 stderr 并让 SIGHUP 被忽略），收到等同 SIGTERM。
//! - Windows：Ctrl-C 等同 SIGINT；Ctrl-Break、关控制台窗口、注销、关机等同 SIGTERM，用 tokio 的 `signal::windows`
//!   （`ctrl_c`、`ctrl_break`、`ctrl_close`、`ctrl_logoff`、`ctrl_shutdown`）。
//!
//! 收到以后怎么办由调用方定（C1）：SIGINT = `Cancel{Now}`，再来一次直接退出；SIGTERM = `Cancel{Graceful}`，再来一次 =
//! `Cancel{Now}`；停稳后按正常退出码退出。归卡；形状（`StopSignals::new`、`next`）定了，
//! 字段由写卡的人加。

use std::io;
use std::io::IsTerminal;

#[cfg(unix)]
use tokio::signal::unix::{signal, Signal, SignalKind};

#[cfg(windows)]
use tokio::signal::windows::{
    ctrl_break, ctrl_c, ctrl_close, ctrl_logoff, ctrl_shutdown, CtrlBreak, CtrlC, CtrlClose,
    CtrlLogoff, CtrlShutdown,
};

/// 收到的是哪种停止信号（C1）。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StopSignal {
    /// SIGINT：Ctrl-C。
    Interrupt,
    /// SIGTERM、SIGHUP；Windows 上是 Ctrl-Break、关控制台窗口、注销、关机。
    Terminate,
}

/// 登记好的停止信号（C1）：`new` 时登记，之后一直留着，直到这个值被丢掉，所以两次 `next` 之间到的信号不会丢。
/// 字段是私有的：Unix 上 SIGINT、SIGTERM 各一个，还有可选听 SIGHUP 的 `hangup`；Windows 上文件开头那五种各一个。
pub struct StopSignals {
    #[cfg(unix)]
    interrupt: Signal,
    #[cfg(unix)]
    terminate: Signal,
    #[cfg(unix)]
    hangup: Option<Signal>,
    #[cfg(windows)]
    ctrl_c: CtrlC,
    #[cfg(windows)]
    ctrl_break: CtrlBreak,
    #[cfg(windows)]
    ctrl_close: CtrlClose,
    #[cfg(windows)]
    ctrl_logoff: CtrlLogoff,
    #[cfg(windows)]
    ctrl_shutdown: CtrlShutdown,
}

impl StopSignals {
    /// 登记全部停止信号；Unix 上只在 stderr 是终端时登记 SIGHUP。在 tokio 运行时里调（登记要用运行时的信号驱动）；
    /// 登记失败是 `Err`。
    pub fn new() -> io::Result<StopSignals> {
        StopSignals::with_hangup(std::io::stderr().is_terminal())
    }

    /// `hangup`：要不要听 SIGHUP。Windows 上不看它（关窗口本来就在听）。
    pub fn with_hangup(hangup: bool) -> io::Result<StopSignals> {
        #[cfg(unix)]
        {
            let interrupt = signal(SignalKind::interrupt())?;
            let terminate = signal(SignalKind::terminate())?;
            let hangup = if hangup {
                Some(signal(SignalKind::hangup())?)
            } else {
                None
            };
            Ok(StopSignals {
                interrupt,
                terminate,
                hangup,
            })
        }
        #[cfg(windows)]
        {
            let _ = hangup;
            Ok(StopSignals {
                ctrl_c: ctrl_c()?,
                ctrl_break: ctrl_break()?,
                ctrl_close: ctrl_close()?,
                ctrl_logoff: ctrl_logoff()?,
                ctrl_shutdown: ctrl_shutdown()?,
            })
        }
    }

    /// 等下一个停止信号，说是哪一种。调用方在循环里一次次地等；可以放在 `select!` 里：没等到就被丢掉的那次调用不会
    /// 吞掉信号。监听断了（运行时在关）是 `Err`。
    pub async fn next(&mut self) -> io::Result<StopSignal> {
        #[cfg(unix)]
        {
            tokio::select! {
                received = self.interrupt.recv() => match received {
                    Some(()) => Ok(StopSignal::Interrupt),
                    None => Err(io::Error::other("signal listener closed")),
                },
                received = self.terminate.recv() => match received {
                    Some(()) => Ok(StopSignal::Terminate),
                    None => Err(io::Error::other("signal listener closed")),
                },
                received = hangup_signal(&mut self.hangup) => match received {
                    Some(()) => Ok(StopSignal::Terminate),
                    None => Err(io::Error::other("signal listener closed")),
                },
            }
        }
        #[cfg(windows)]
        {
            tokio::select! {
                received = self.ctrl_c.recv() => match received {
                    Some(()) => Ok(StopSignal::Interrupt),
                    None => Err(io::Error::other("signal listener closed")),
                },
                received = self.ctrl_break.recv() => match received {
                    Some(()) => Ok(StopSignal::Terminate),
                    None => Err(io::Error::other("signal listener closed")),
                },
                received = self.ctrl_close.recv() => match received {
                    Some(()) => Ok(StopSignal::Terminate),
                    None => Err(io::Error::other("signal listener closed")),
                },
                received = self.ctrl_logoff.recv() => match received {
                    Some(()) => Ok(StopSignal::Terminate),
                    None => Err(io::Error::other("signal listener closed")),
                },
                received = self.ctrl_shutdown.recv() => match received {
                    Some(()) => Ok(StopSignal::Terminate),
                    None => Err(io::Error::other("signal listener closed")),
                },
            }
        }
    }
}

#[cfg(unix)]
async fn hangup_signal(hangup: &mut Option<Signal>) -> Option<()> {
    match hangup {
        Some(signal) => signal.recv().await,
        None => std::future::pending().await,
    }
}
```

### 6.1 `StopSignals` {#signals-impl}

- 字段：Unix 上 `tokio::signal::unix::signal(SignalKind::interrupt())`、`signal(SignalKind::terminate())` 各一个，还有 `hangup: Option<Signal>`（要听 SIGHUP 时是 `Some(signal(SignalKind::hangup())?)`，不听是 `None`）；Windows 上 `tokio::signal::windows::ctrl_c()`、`ctrl_break()`、`ctrl_close()`、`ctrl_logoff()`、`ctrl_shutdown()` 各一个。这些写法只在这个文件里，用 `#[cfg(unix)]`、`#[cfg(windows)]` 分开。
- `new()`：`with_hangup(std::io::stderr().is_terminal())`。
- `with_hangup(hangup: bool)`：`hangup` 要不要听 SIGHUP；Windows 上不看它（关窗口本来就在听）。Unix 上要听就登记 `SignalKind::hangup()`；按顺序登记，任何一个出错返回那个 `io::Error`。
- `next()`：`tokio::select!` 同时等全部监听，`hangup` 是 `None` 时那一支不参与。SIGINT、Ctrl-C → `Ok(Interrupt)`；SIGTERM、SIGHUP、Ctrl-Break、关窗口、注销、关机 → `Ok(Terminate)`。某个监听返回 `None`（驱动关了）→ `Err(io::Error::other("signal listener closed"))`。
- 这些监听都可以放进 `select!`：没等到就丢掉的那次 `next()` 不会吞掉信号（tokio 的监听在两次 `recv` 之间收到的信号会留着）。

### 6.2 收到之后怎么办 {#signals-rules}

在等 `Settled` 时的处理写在 `Feed` 的三个发命令方法（`send`、`resume`、`cancel`）里，一次性和交互一样；交互在提示符上用 `feed.stop_signal()`。

| 时机 | 第一次 | 再来一次 |
|---|---|---|
| 在等 `Settled`（`Feed` 的 `send`、`resume`、`cancel` 里，和读流一起 `tokio::select!` 等 `StopSignals::next()`） | `stopping` 设成 `true`。`Interrupt` → `session.cancel(CancelMode::Now)`；`Terminate` → `session.cancel(CancelMode::Graceful)`。之后照 {#updates} 的等法读到结果返回。一次性模式之后不再发新命令（{#oneshot}）；交互模式回到提示符 | 这次等待里已经发过 `Cancel{Now}` 的：任何信号都直接退出。只发过 `Cancel{Graceful}` 的：`Terminate` 或 `Interrupt` → `session.cancel(CancelMode::Now)`，再来一次才直接退出 |
| 交互，在提示符 `> ` 或批准的 `approve? [y/n] ` 上等输入（和读输入一起 `select!` 等 `feed.stop_signal()`） | 没有在跑的事，返回 `Exit::from_status(feed.status())` | 无 |

- 这里的 `cancel` 直接调 `Session::cancel`，不走 `Feed::cancel`：等的还是原来那条命令的结果，不另起一次等待。
- `cancel` 被接受（返回 `Ok(seq)`）：`target = max(target, seq)`（{#updates} 的“等的时候又发了命令”）。所以结果是这个 `cancel` 被接受之后的那条 `Settled`；在它之前发出、还没读到的 `Settled` 丢掉。
- `cancel` 被拒（例如 `NothingRunning`：原来那条命令其实已经停稳了，它的 `Settled` 马上就到）：`target` 不变，不打印，接着读。
- `cancel` 返回 `Failed(e)`：返回 `Err(errors::runtime(&e, Path::new("")))`。
- “直接退出”：flush `sink.out` 和 `sink.err`，`std::process::exit(6)`。不等 `Settled`。会话锁随进程退出释放。进程内的测试不测这条（会把测试进程退掉），由 `tests/os_run_signals.rs` 起子进程测。
- 停止信号在 `Feed::start` 第 1 步才登记（{#open} 第 12 步拿到 `Session` 之后）；之前（读配置、起 MCP 服务时）按系统默认处理。
- 退出前要等的：这条命令的结果（{#updates} 的等法）。等到了才按状态退出。`Interrupt` 一般得到 `Interrupted{cause: Cancelled}`（退出码 6）；`Terminate` 做完这一步后停在 `Suspended{Paused}`（退出码 4）。
- Unix 上 SIGHUP 和 SIGTERM 一样（第一次 `Cancel{Graceful}`，再来一次 `Cancel{Now}`）。`nohup` 靠启动前把 SIGHUP 设成忽略，所以只在 stderr 是终端时登记 SIGHUP（{#signals-impl}）：stderr 不是终端时按系统默认，不改它的处置。

## 7 批准 {#approval}

什么时候：停稳的状态是 `Suspended{reason: Approval{of}}`。要批的调用是 `feed.asks(of)`（`seq == of` 那条 `Suspended{reason: Approval{asks}}` 事件里的 `asks`），按顺序；工具名和参数用 `feed.tool_call(&ask.call)`，是 `None` 就写 `unknown` 和 `null`（{#updates} 的“找批准的调用”“找调用的工具名和参数”）。

### 7.1 交互 {#approval-interactive}

对每个 `ask`，按顺序：

1. 往 `feed.sink().out` 写 `approval_prompt(&ask.call, 工具名, 参数, &ask.reason)`（{#approval-prompt}）。
2. 记下标准输入是不是终端（`std::io::IsTerminal`），写 `approve? [y/n] `（不换行，flush），记下写出去的时刻，读一行（去掉行尾的 `\r\n` 或 `\n`）；同时等 `feed.stop_signal()`。读到结尾、停止信号、读出错照旧马上返回，不看下面那 100 毫秒。
3. `yes_no(行)`：`Some(true)` → 这个调用 `Approve{edited_args: None}`；`Some(false)` → `Reject{note: None}`；`None` → 回到第 2 步（只重写问句，不重写提示）。标准输入是终端时，从 `approve? [y/n] ` 刷出去到读到这一行不满 100 毫秒的回答不算回答：这一行照样消费掉，回到第 2 步重写问句（`counts_as_answer(is_terminal, since_prompt)` 是 `false`；终端加 0 和 99 毫秒是 `false`，终端加 100 毫秒是 `true`，不是终端加 0 毫秒是 `true`）。不是终端时照旧。
4. 读到结尾（EOF）→ 什么都不发，返回 `Exit::Approval`（2）。等输入时收到停止信号 → 同样返回 2。

全部问完：`feed.resume(ResumeCause::Approval{of, decisions})`，`decisions` 按 `asks` 的顺序，每项 `CallDecision{call, decision}`；它照 {#updates} 的等法等到结果才返回。

能按的键：

| 输入（去掉首尾空白，不分大小写） | 发什么 |
|---|---|
| `y`、`yes` | 这个调用 `Approve{edited_args: None}` |
| `n`、`no` | 这个调用 `Reject{note: None}` |
| 别的（含空行） | 不发，再问一次 |
| EOF、Ctrl-C | 不发，退出码 2 |

Phase 1 不能改参数再批（`edited_args` 一律 `None`），也不能写拒绝理由。

### 7.2 一次性 {#approval-oneshot}

- 写法：`openagent --resume <id> --approve <seq>` 或 `--reject <seq>`。`<seq>` 是停稳状态里的 `of`（`--json` 时在最后一行 `Settled` 的 `status.reason.of`；人看的方式在 stderr 的提示里）。
- 对那次停下的**全部**调用生效：`--approve` 每个都是 `Approve{edited_args: None}`（只批原参数），`--reject` 每个都是 `Reject{note: None}`。
- 可以带 `-p`：先发消息（只排队），再批（{#oneshot} 第 3、4 步）。
- 没带 `--approve`、`--reject` 而停在批准上：人看的方式把每个 `ask` 的批准提示打到 stdout，stderr 打 `openagent: waiting for approval at seq <of>; continue with --resume <id> --approve <of> or --reject <of>`，退出码 2。
- `<seq>` 不是现在等的那个：stderr `openagent: session '<id>' is waiting for approval at seq <of>, not <seq>`，退出码 2，什么都不发。
- 会话没在等批准：stderr `openagent: session '<id>' is not waiting for approval`，退出码按当前状态。

### 7.3 嘴上说“可以”不算批准 {#approval-chat}

等批准时发来的消息（交互里打的一行、`-p` 的话）只发 `Send`：内核只把它落成 `Inbound` 排队，状态仍是 `Suspended{Approval}`。批准只能经 `Resume{Approval}`：交互里回答 `y`，或一次性的 `--approve <seq>`。交互里等批准时，问的是 `approve? [y/n] `，不是 `> `，打的字不会当成消息发出去。

## 8 报错的格式和原文 {#errors-cli}

<!-- include: crates/agent-cli/src/errors.rs -->
```rust
//! 报错（第 7 节、C4）：一次失败是 stderr 上的一行加一个退出码；三张报错表（配置、运行时的错误、命令被拒）的原文在这里。
//!
//! 纯函数：不打印、不读环境。打印由调用方拿到 `Failure` 以后调 `Failure::write`。每一行都以 `openagent: ` 开头，配置错误
//! 也一样（调用方按一个前缀就能筛出全部报错）；`06-registry-config.md` 的表是不带前缀的原文，前缀由这里加。

use std::io::Write;
use std::path::Path;

use agent_runtime::{Reject, RuntimeError, SessionId, Status};
use agent_std::config::ConfigError;

use crate::exit::Exit;

/// 一次失败（第 7 节）：stderr 上那一行和退出码。用 `Failure::new` 造。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Failure {
    /// 那一行的原文：不带 `openagent: ` 前缀、不带换行，控制字符已经转义（`crate::one_line`）。
    pub line: String,
    /// 退出码。
    pub exit: Exit,
}

impl Failure {
    /// 造一个失败：`line` 过一遍 `crate::one_line`（保证是一行）再放进去，不加前缀。
    pub fn new(line: impl Into<String>, exit: Exit) -> Failure {
        let _ = (line, exit);
        todo!()
    }

    /// 往 `err` 写一行 `openagent: <line>\n`；写失败不管，不 panic。
    pub fn write(&self, err: &mut dyn Write) {
        let _ = err;
        todo!()
    }
}

/// 配置错误（`ConfigError`）的那一行，退出码 1（`11-cli.md#errors-config` 的前三行）：`Io` 是
/// `config error: cannot read <path>: <message>`，`Parse` 是 `config error: <path>: <message>`，`UnknownTool` 是
/// `config error: permission profile '<profile>' names unknown tool '<tool>'`。
pub fn config(error: &ConfigError) -> Failure {
    let _ = error;
    todo!()
}

/// 运行时的错误（`RuntimeError`）的那一行（`11-cli.md#errors-runtime` 整张表），退出码是 `Exit::from_error(error)`。
/// `session_dir` 只用在 `Store(NotFound)` 那一行，写成 `agent_runtime::os::display_path(session_dir)`。
pub fn runtime(error: &RuntimeError, session_dir: &Path) -> Failure {
    let _ = (error, session_dir);
    todo!()
}

/// 命令被拒（`CallError::Rejected`）的那一行（`11-cli.md#errors-reject` 整张表）。被拒时什么都没落盘，退出码看会话现在的
/// 状态：`Exit::from_status(status)`。`id` 是会话编号。
pub fn reject(reject: &Reject, id: &SessionId, status: &Status) -> Failure {
    let _ = (reject, id, status);
    todo!()
}
```

- 每条报错一行，写到 stderr，以 `\n` 结尾。stdout 上不写报错。
- 格式：`openagent: <原文>`，没有例外。配置错误也一样，以 `openagent: config error: ` 开头（`06-registry-config.md#errors` 的表是不带前缀的原文，前缀由命令行加）。调用方按 `openagent: ` 一个前缀就能筛出全部报错。
- 一次失败是一个 `errors::Failure{line, exit}`：`line` 是下面各表 stderr 一列去掉 `openagent: ` 的部分，不带换行；`exit` 是退出码。
  - `Failure::new(line, exit)`：把 `line` 过一遍 `one_line`（控制字符都转义，含 `\n`、`\t`，保证一行）再放进去。别的地方都用它造 `Failure`。
  - `Failure::write(err)`：往 `err` 写 `openagent: <line>\n`，写失败不管。
  - 三张表各有一个纯函数：`errors::config(&ConfigError)` 管 8.1 的前三行；`errors::runtime(&RuntimeError, 会话目录)` 管 8.2 除最后一行以外的全部（退出码 `Exit::from_error`）；`errors::reject(&Reject, &SessionId, &Status)` 管 8.3（退出码 `Exit::from_status(状态)`）。别的行由碰到它的那个文件直接 `Failure::new`，见 8.1 的“在哪造”一列。
- 打印：`open.rs`、`feed.rs` 只返回 `Failure`；`run.rs`、`oneshot.rs`、`interactive.rs` 调 `write`（后两个写到 `feed.sink().err`）。
- 下面的 `<id>` 是会话编号，`<dir>` 是 `agent_runtime::os::display_path(会话目录)`。

### 8.1 配置和名字 {#errors-config}

| 情况 | stderr | 退出码 | 在哪造 |
|---|---|---|---|
| `ConfigError::Io{path, message}` | `openagent: config error: cannot read <path>: <message>` | 1 | `errors::config` |
| `ConfigError::Parse{path, message}` | `openagent: config error: <path>: <message>` | 1 | `errors::config` |
| `ConfigError::UnknownTool{profile, tool}` | `openagent: config error: permission profile '<profile>' names unknown tool '<tool>'` | 1 | `errors::config` |
| 没选模型 | `openagent: no model selected: pass --model or set model in config.toml` | 1 | `open::session` |
| 模型查不到 | `openagent: unknown model '<名字>' (see openagent list models)` | 1 | `open::session` |
| 权限档查不到 | `openagent: unknown permission profile '<名字>' (see openagent list profiles)` | 1 | `open::session` |
| 表名不对（`list`） | `openagent: unknown table '<名字>' (tables: commands, compactors, envs, extensions, mcp, models, profiles, prompts, providers, roles, skills, stores, tools)` | 1 | `run.rs` |
| 全局目录找不到 | `openagent: <OsError.message>`（`os::HOME_NOT_ABSOLUTE`、`os::HOME_NOT_FOUND` 的原文） | 1 | `run.rs` |
| 当前目录读不了 | `openagent: cannot read the current directory: <io 错误>` | 1 | `run.rs` |
| 会话目录建不了 | `openagent: cannot create the session directory <dir>: <io 错误>` | 1 | `open::load` |
| 代码类重名 | `openagent: duplicate registration of '<name>'` | 1 | `open::load` |
| 异步运行时建不了 | `openagent: cannot start the async runtime: <io 错误>` | 1 | `run.rs` |
| 停止信号登记不了 | `openagent: cannot listen for stop signals: <io 错误>` | 1 | `Feed::start` |
| 交互里读到的不是 UTF-8 | `openagent: input is not valid UTF-8`（不退出） | 无 | `interactive.rs` |
| 交互里读 stdin 出错 | `openagent: cannot read input: <io 错误>` | 1 | `interactive.rs` |

- `<io 错误>` 是 `std::io::Error` 的 `to_string()`。
- 配置错误的三行就是 `06-registry-config.md#errors` 那张表的原文前面加 `openagent: `。`doctor` 的 `config`、`profile` 两项把同样的原文放在说明一栏里，不加 `openagent: `（{#doctor-config}）。

用法错（参数）的原文在 {#args-rules}、{#max-cost}；参数不是合法 UTF-8 是 `openagent: command-line arguments must be valid UTF-8`（`args::NOT_UTF8`）。

### 8.2 运行时的错误（`RuntimeError`） {#errors-runtime}

| 错误 | stderr | 退出码 |
|---|---|---|
| `Store(NotFound{id})` | `openagent: session '<id>' not found in <dir>` | 1 |
| `Store(Exists{id})` | `openagent: session '<id>' already exists` | 1 |
| `Store(Locked{id})` | `openagent: session '<id>' is open in another process` | 7 |
| `Store(Conflict{expected, actual})` | `openagent: the session log changed underneath (expected seq <expected>, found <actual>)` | 6 |
| `Store(Corrupt{message})` | `openagent: the session log is corrupt: <message>` | 6 |
| `Store(UnsupportedLogVersion{v})` | `openagent: the session log has version <v>, newer than this program supports; upgrade openagent` | 1 |
| `Store(BadSessionId{id})` | `openagent: invalid session id '<id>'` | 1 |
| `Store(BadBlobHash{hash})` | `openagent: bad content hash '<hash>'` | 6 |
| `Store(BlobTooLarge{limit})` | `openagent: the content is larger than the limit of <limit> bytes` | 6 |
| `Store(BlobQuota{limit})` | `openagent: the session's stored content is over its limit of <limit> bytes` | 6 |
| `Store(Io{message})` | `openagent: storage error: <message>` | 6 |
| `Env(Unavailable{message})` | `openagent: cannot set up the session environment: <message>` | 1 |
| `Env(e)`，别的变体 | `openagent: cannot set up the session environment: <e.to_string()>`（`EnvError` 的 `Display`，例如 `Io{message: "x"}` 是 `i/o error: x`） | 1 |
| `UnknownName{table, name}` | `openagent: unknown name '<name>' in table <table> (see openagent list <table>)` | 1 |
| `Assemble{name, message}` | `openagent: extension <name> failed to start: <message>` | 1 |
| `Withheld{message}` | `openagent: message withheld: <message>` | 1 |
| `Stopped{message}` | `openagent: the session stopped: <message>` | 6 |
| `NotOpen{id}` | `openagent: session '<id>' is not open` | 6 |
| `WrongRoot{session_root, cwd_root}` | `openagent: session <id> was started in <session_root>; run openagent from that directory (current: <cwd_root>)` | 1 |
| 订阅流没等到 `Settled` 就结束 | `openagent: the session stopped` | 6 |

- 最后一行不是 `RuntimeError`，由 `Feed` 直接 `Failure::new("the session stopped", Exit::Interrupted)`（{#updates} 的“流断了”）。
- `Withheld{message}` 只会从 `Feed::send` 来：`Session::send` 的钩子 3 在这条消息的内容上出错，消息一条事件都没落，命令返回 `Failed(Withheld{message})`；`Feed` 照“等停稳”第 2 步的 `Failed` 返回 `errors::runtime(&e, Path::new(""))`。
- `<message>` 等插进去的文字里的控制字符由 `Failure::new` 转义（`\n`、`\t` 也转），保证一行。
- `Feed` 里的错误传的会话目录是 `Path::new("")`：会话已经开着，不会是 `NotFound`。
- `WrongRoot`（日志里的根和期望的不一样，或日志里的根目录已经解析不了）那一行带会话 ID：`open.rs` 的两处续会话 `open` 对 `RuntimeError::WrongRoot` 自己拼成上表那一行（`openagent: session <id> was started in <session_root>; run openagent from that directory (current: <cwd_root>)`，退出码 1）；`errors::runtime` 对它的兜底句不带 ID，是 `openagent: the session was started in <session_root>; run openagent from that directory (current: <cwd_root>)`（给别的调用方）。

### 8.3 命令被拒（`CallError::Rejected`） {#errors-reject}

被拒时什么都没落盘，状态没变，也不会有这条命令的 `Settled`。`errors::reject(&r, 编号, 现在的状态)` 给出这一行，退出码是 `from_status(现在的状态)`；`Feed` 里“现在的状态”是 `feed.status()`（{#updates} 的“等停稳”第 2 步）。

| `Reject` | stderr |
|---|---|
| `Ended` | `openagent: session '<id>' has ended` |
| `StaleApproval` | `openagent: that approval is stale; the session is no longer waiting at that seq` |
| `BadDecisions` | `openagent: the approval does not cover exactly the calls that are waiting` |
| `NotAwaitingApproval` | `openagent: session '<id>' is not waiting for approval` |
| `NothingToResume` | `openagent: session '<id>' has nothing to continue` |
| `NothingRunning` | `openagent: nothing is running in session '<id>'` |
| `AlreadyStopped` | `openagent: session '<id>' is already stopping` |
| `NeedBudget` | `openagent: the new limits must be higher than what session '<id>' has already used` |
| `Stale` | `openagent: the command is stale` |
| `Unexpected` | `openagent: session '<id>' did not expect this command` |

停止信号引起的 `cancel` 被拒时不打（{#signals-rules}）。

### 8.4 和 `12-errors.md` 的对应 {#errors-map}

`12-errors.md` 的总表里，每个 `RuntimeError`、`StoreError`、`Reject` 的“对应的退出码”一列照本节 8.2、8.3 和 {#exit-error} 写。本节的英文是命令行给人看的原文；给模型看的固定句子（工具结果、闸门的 `Invalid` 文字）不在这里，归 `12-errors.md`。

## 9 doctor {#doctor}

<!-- include: crates/agent-cli/src/doctor.rs -->
```rust
//! `openagent doctor [--json]`（R0-5）：只查这台机器具不具备跑起来的条件，不联网、不花钱。
//!
//! 四项，按这个顺序，永远排在最前面：`version`、`home`（全局目录）、`sessions`（默认的会话目录）、`shell`；后面接
//! `doctor_config::checks()` 的结果（以后各 phase 的卡往那里加）。检查的清单是数据（`Check`），以后的检查往清单后面加。
//! - 文字输出：每项一行 `ok|warn|fail <名字>: <说明>`，打到 stdout。名字和说明里的控制字符和双向文本控制字符写成转义
//!   （`\n`、`\u{1b}`），所以每项正好一行。
//! - `--json`：只打一行 `{"v":1,"ok":<布尔>,"checks":[{"name":"..","status":"ok|warn|fail","detail":".."}]}`（JSON 自己
//!   转义控制字符，说明是原文）。
//! - 有一项是 `fail` 退出码 1，否则 0；`ok` 也按这个算（`warn` 不算失败）。`fail` 只留给装坏了、跑不起来的情况。
//!
//! 说明一律是固定英文；路径经 `os::display_path`；io 错误只写它的种类（`ErrorKind` 的英文），不写系统给的文字（那个随系统
//! 语言变）。和系统有关的事一律经 `agent_runtime::os`，这个文件里不写 `cfg`（X26）。

use std::ffi::OsString;
use std::fs::{File, OpenOptions, TryLockError};
use std::io::{self, Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, ExitStatus, Stdio};
use std::sync::mpsc;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use agent_runtime::os;

use crate::args;
use crate::doctor_config;
use crate::exit::Exit;
use crate::is_unsafe_for_terminal;

/// 检查的名字：版本。
const CHECK_VERSION: &str = "version";

/// 检查的名字：全局目录。
const CHECK_HOME: &str = "home";

/// 检查的名字：默认的会话目录。
const CHECK_SESSIONS: &str = "sessions";

/// 检查的名字：shell。
const CHECK_SHELL: &str = "shell";

/// 全局目录下默认的会话目录的名字（第 17 节的目录）。
const SESSIONS_DIR: &str = "sessions";

/// 全局目录找不到时，`sessions` 这项的说明。
const SESSIONS_NOT_CHECKED: &str = "not checked because the global directory is unknown";

/// 同一个文件的第二个句柄拿到了已经被第一个句柄锁住的锁：同一个进程里的两个句柄之间锁不互斥（`warn`，见 `lock_twice`）。
const LOCKS_NOT_EXCLUSIVE: &str =
    "file locks in this directory are not exclusive between two handles of one process (common on network file systems); do not open the same session from two openagent processes";

/// 试 shell 时跑的命令。
const SHELL_PROBE: &str = "echo ok";

/// `SHELL_PROBE` 该打印的字（去掉首尾空白后比）。
const SHELL_PROBE_OUTPUT: &str = "ok";

/// shell 跑完 `SHELL_PROBE` 最多等多久：读输出和等退出共用这一个时限（超时的说明里的秒数也从这里取）。给 10 秒：
/// Windows 上 Git Bash 冷启动、杀毒软件同时在扫描时，可能要接近 5 秒。
const SHELL_TIMEOUT: Duration = Duration::from_secs(10);

/// 等 shell 时隔多久看一次。
const SHELL_POLL: Duration = Duration::from_millis(20);

/// 一项检查的结果。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum CheckStatus {
    /// 没问题。
    Ok,
    /// 能跑，但有要注意的地方。
    Warn,
    /// 跑不起来；有一项是它，退出码就是 1。
    Fail,
}

impl CheckStatus {
    /// 输出里的写法：`ok`、`warn`、`fail`。
    pub fn as_str(self) -> &'static str {
        match self {
            CheckStatus::Ok => "ok",
            CheckStatus::Warn => "warn",
            CheckStatus::Fail => "fail",
        }
    }
}

/// 一项检查：名字、结果、说明（固定英文）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Check {
    /// 名字，例如 `home`。
    pub name: String,
    /// 结果。
    pub status: CheckStatus,
    /// 说明。
    pub detail: String,
}

impl Check {
    /// 造一项。
    pub fn new(name: &str, status: CheckStatus, detail: impl Into<String>) -> Check {
        Check {
            name: name.to_string(),
            status,
            detail: detail.into(),
        }
    }
}

/// 跑 `doctor`：做全部检查，打印，有 `fail` 返回 `Exit::Usage`（1），否则 `Exit::Idle`（0）。
pub fn run(json: bool) -> Exit {
    let checks = all_checks();
    let text = if json {
        json_line(&checks)
    } else {
        text_lines(&checks)
    };
    let _ = io::stdout().lock().write_all(text.as_bytes());
    if all_ok(&checks) {
        Exit::Idle
    } else {
        Exit::Usage
    }
}

/// 全部检查，按顺序。
fn all_checks() -> Vec<Check> {
    let global = os::global_dir();
    let mut checks = vec![
        version_check(),
        home_check(&global),
        sessions_check(&global),
        shell_check(),
    ];
    checks.extend(doctor_config::checks());
    checks
}

/// 没有一项是 `fail`。
fn all_ok(checks: &[Check]) -> bool {
    checks.iter().all(|check| check.status != CheckStatus::Fail)
}

/// 文字输出：每项一行，名字和说明里的 `is_unsafe_for_terminal` 字符写成转义（`one_line`）。
fn text_lines(checks: &[Check]) -> String {
    checks
        .iter()
        .map(|check| {
            format!(
                "{} {}: {}\n",
                check.status.as_str(),
                one_line(&check.name),
                one_line(&check.detail)
            )
        })
        .collect()
}

/// 控制字符（`char::is_control`：U+0000–U+001F、U+007F–U+009F）和双向文本控制字符（U+061C、U+200E、U+200F、
/// U+202A–U+202E、U+2066–U+2069）写成 Rust 的转义（`\n`、`\t`、`\u{1b}`），别的原样。
/// 例如 `OPEN_AGENT_HOME` 里带换行时，路径在说明里还是一行，插不进一行假的结果。
fn one_line(text: &str) -> String {
    let mut line = String::with_capacity(text.len());
    for c in text.chars() {
        if is_unsafe_for_terminal(c) {
            line.extend(c.escape_default());
        } else {
            line.push(c);
        }
    }
    line
}

/// `--json` 的那一行。键的顺序照固定的写法：`v`、`ok`、`checks`；每项 `name`、`status`、`detail`。
fn json_line(checks: &[Check]) -> String {
    let items: Vec<String> = checks
        .iter()
        .map(|check| {
            format!(
                "{{\"name\":{},\"status\":{},\"detail\":{}}}",
                json_text(&check.name),
                json_text(check.status.as_str()),
                json_text(&check.detail)
            )
        })
        .collect();
    format!(
        "{{\"v\":1,\"ok\":{},\"checks\":[{}]}}\n",
        all_ok(checks),
        items.join(",")
    )
}

/// 一段文字写成 JSON 字符串（带引号、转义）。
fn json_text(text: &str) -> String {
    serde_json::Value::from(text).to_string()
}

/// io 出错时的说明：`<做什么> <路径>: <错误的种类>`。
fn io_detail(action: &str, path: &Path, error: &io::Error) -> String {
    format!("{action} {}: {}", os::display_path(path), error.kind())
}

/// 探针文件的名字：带进程号和当前时间的纳秒数，几个 `doctor` 同时跑（包括不同容器里进程号相同、又挂了同一个目录的）
/// 撞名的机会极小；`.` 开头，不会被当成会话（G12 的编号以字母或数字开头）。
fn probe_name(extension: &str) -> String {
    let nanos = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |since| since.as_nanos());
    format!(".doctor-probe-{}-{nanos}.{extension}", std::process::id())
}

/// `version`：版本那一行，总是 `ok`。
fn version_check() -> Check {
    Check::new(CHECK_VERSION, CheckStatus::Ok, args::version_text())
}

/// `home`：全局目录找得到；没有就建（G16）；在里面建一个探针文件再删掉；最后看它是不是只有自己能进（`private_check`）。
fn home_check(global: &Result<PathBuf, os::OsError>) -> Check {
    let dir = match global {
        Ok(dir) => dir,
        Err(error) => return Check::new(CHECK_HOME, CheckStatus::Fail, error.message.as_str()),
    };
    match probe_write(dir) {
        Ok(()) => private_check(
            CHECK_HOME,
            dir,
            format!("{} is writable", os::display_path(dir)),
        ),
        Err(detail) => Check::new(CHECK_HOME, CheckStatus::Fail, detail),
    }
}

/// 建目录，写一个探针文件，再删掉；写失败也删（文件可能已经建出来了），说明取先出的那个错。
fn probe_write(dir: &Path) -> Result<(), String> {
    os::create_private_dir(dir).map_err(|error| io_detail("cannot create", dir, &error))?;
    let probe = dir.join(probe_name("tmp"));
    let written = std::fs::write(&probe, b"probe\n")
        .map_err(|error| io_detail("cannot write", &probe, &error));
    let removed =
        std::fs::remove_file(&probe).map_err(|error| io_detail("cannot delete", &probe, &error));
    written.and(removed)
}

/// 目录已经能用以后，看它是不是只有自己能进（`os::dir_private_problem`，G16）：是就 `ok`，说明是 `ok_detail`；别的用户
/// 能进是 `warn`（能跑，但会话别人看得到；Unix 上已有的目录 `create_private_dir` 不改）；读不了它的属性是 `fail`。
/// Windows 上总是 `ok`（见 `os::dir_private_problem`）。
fn private_check(name: &str, dir: &Path, ok_detail: String) -> Check {
    match os::dir_private_problem(dir) {
        Ok(None) => Check::new(name, CheckStatus::Ok, ok_detail),
        Ok(Some(problem)) => Check::new(
            name,
            CheckStatus::Warn,
            format!("{}: {problem}", os::display_path(dir)),
        ),
        Err(error) => Check::new(
            name,
            CheckStatus::Fail,
            io_detail("cannot read the permissions of", dir, &error),
        ),
    }
}

/// `sessions`：默认的会话目录 `<全局目录>/sessions`；没有就建（G16）；在里面建一个探针锁文件，用两个句柄试锁，删掉（D2）；
/// 最后看它是不是只有自己能进（`private_check`）。一项只有一个结果：探测出错是 `fail`；锁不互斥是 `warn`
/// （`LOCKS_NOT_EXCLUSIVE`），排在“别的用户能进”的 `warn` 前面，两个都有时只报锁的这一句（读不了目录属性的 `fail`
/// 照旧优先）；都没有才是 `ok`。
fn sessions_check(global: &Result<PathBuf, os::OsError>) -> Check {
    let dir = match global {
        Ok(global) => global.join(SESSIONS_DIR),
        Err(_) => return Check::new(CHECK_SESSIONS, CheckStatus::Warn, SESSIONS_NOT_CHECKED),
    };
    let ok_detail = format!("{} is writable and can be locked", os::display_path(&dir));
    match probe_lock(&dir) {
        Ok(true) => private_check(CHECK_SESSIONS, &dir, ok_detail),
        Ok(false) => match private_check(CHECK_SESSIONS, &dir, ok_detail) {
            failed if failed.status == CheckStatus::Fail => failed,
            _ => Check::new(
                CHECK_SESSIONS,
                CheckStatus::Warn,
                format!("{}: {LOCKS_NOT_EXCLUSIVE}", os::display_path(&dir)),
            ),
        },
        Err(detail) => Check::new(CHECK_SESSIONS, CheckStatus::Fail, detail),
    }
}

/// 建目录，建一个探针锁文件，试锁（`lock_twice`），再删掉；不管试锁哪一步出错都删，说明取先出的那个错。成功时带回
/// `lock_twice` 的结果（两个句柄之间锁互不互斥）。
fn probe_lock(dir: &Path) -> Result<bool, String> {
    os::create_private_dir(dir).map_err(|error| io_detail("cannot create", dir, &error))?;
    let probe = dir.join(probe_name("lock"));
    let locked = lock_twice(&probe);
    let removed =
        std::fs::remove_file(&probe).map_err(|error| io_detail("cannot delete", &probe, &error));
    locked.and_then(|exclusive| removed.map(|()| exclusive))
}

/// 第一个句柄 `try_lock` 上排他锁；再开第二个句柄试 `try_lock`：报锁着（`WouldBlock`）是 `Ok(true)`，也拿到了锁是
/// `Ok(false)`。本机文件系统上，同一个进程的两个句柄之间锁也互斥（Unix 的 flock 按打开的文件算，Windows 的 LockFileEx
/// 按句柄算）。第二个也拿到了锁只给 `warn`，不是 `fail`：同一个进程里探测，分不出锁完全不起作用还是按进程算（一些网络
/// 文件系统是后一种，两个进程之间照样互斥）；单个 `openagent` 照常能用，`doctor` 的退出码只回答装坏了没有。锁文件打不开、
/// 第一把锁上不了、第二个句柄试锁出错、解锁出错，都是 `Err`（`fail`）。返回前两个句柄都关掉。
fn lock_twice(probe: &Path) -> Result<bool, String> {
    let first = open_lock_file(probe, "cannot create")?;
    match first.try_lock() {
        Ok(()) => {}
        Err(TryLockError::WouldBlock) => {
            return Err(format!(
                "{} is locked by another process",
                os::display_path(probe)
            ));
        }
        Err(TryLockError::Error(error)) => return Err(io_detail("cannot lock", probe, &error)),
    }
    let exclusive = match open_lock_file(probe, "cannot open")?.try_lock() {
        Err(TryLockError::WouldBlock) => Ok(true),
        Ok(()) => Ok(false),
        Err(TryLockError::Error(error)) => Err(io_detail("cannot lock", probe, &error)),
    };
    let unlocked = first
        .unlock()
        .map_err(|error| io_detail("cannot unlock", probe, &error));
    exclusive.and_then(|exclusive| unlocked.map(|()| exclusive))
}

/// 用读写方式打开探针锁文件（没有就建）：Windows 上只用追加方式打开的文件上不了锁，会话存储的锁文件也必须这样打开（D2）。
/// 打不开时说明以 `action` 开头。
fn open_lock_file(probe: &Path, action: &str) -> Result<File, String> {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(probe)
        .map_err(|error| io_detail(action, probe, &error))
}

/// `shell`：找得到 shell（`os::find_shell`，配置了 `[env.local] shell` 就只找它，取自 `doctor_config::configured_shell`），
/// 跑一次 `<shell> -c "echo ok"`，`SHELL_TIMEOUT`（10 秒）内以 0 退出且打印 `ok`。找不到是 `fail`：配置了的说明是
/// `os::CONFIGURED_SHELL_NOT_FOUND`，没配置的是 `os::no_shell_message()`。
fn shell_check() -> Check {
    let configured = doctor_config::configured_shell();
    let Some(shell) = os::find_shell(configured.as_deref()) else {
        let detail = match configured {
            Some(_) => os::CONFIGURED_SHELL_NOT_FOUND,
            None => os::no_shell_message(),
        };
        return Check::new(CHECK_SHELL, CheckStatus::Fail, detail);
    };
    match probe_shell(&shell) {
        Ok(()) => Check::new(CHECK_SHELL, CheckStatus::Ok, os::display_path(&shell)),
        Err(detail) => Check::new(CHECK_SHELL, CheckStatus::Fail, detail),
    }
}

/// 跑 `<shell> -c "echo ok"`：起不来、超时、退出码不是 0、没打印 `ok`，各给一句说明。
///
/// 环境变量只给 `os::env_allowed` 放行的那些（和真正的会话一样）。stdout 在另一个线程里读，读和等退出共用同一个时限
/// （`SHELL_TIMEOUT`），所以不会挂住：shell 退出了、它起的别的进程还拿着管道时，读不完也按超时算，读线程留着不管
/// （`doctor` 马上就退出）。超时会杀掉 shell；已知限制：只杀它自己，Windows 上 Git 的 `bin\bash.exe` 只是个外壳，里面
/// 真正的 bash 会活到 `echo ok` 跑完。
fn probe_shell(shell: &Path) -> Result<(), String> {
    let shown = os::display_path(shell);
    let timed_out = || {
        format!(
            "{shown} did not finish `{SHELL_PROBE}` within {} seconds",
            SHELL_TIMEOUT.as_secs()
        )
    };
    let deadline = Instant::now() + SHELL_TIMEOUT;
    let mut child = Command::new(shell)
        .args(["-c", SHELL_PROBE])
        .env_clear()
        .envs(allowed_env())
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .map_err(|error| io_detail("cannot start", shell, &error))?;
    let (sender, receiver) = mpsc::channel();
    let stdout = child.stdout.take();
    let reader = std::thread::Builder::new().spawn(move || {
        let mut output = Vec::new();
        let read = match stdout {
            Some(mut stdout) => stdout.read_to_end(&mut output).map(|_| output),
            None => Ok(output),
        };
        let _ = sender.send(read);
    });
    if let Err(error) = reader {
        stop(&mut child);
        return Err(io_detail("cannot read the output of", shell, &error));
    }
    let status = wait_until(&mut child, deadline).map_err(|reason| match reason {
        WaitFail::TimedOut => timed_out(),
        WaitFail::Io(error) => io_detail("cannot wait for", shell, &error),
    })?;
    let output = match receiver.recv_timeout(deadline.saturating_duration_since(Instant::now())) {
        Ok(Ok(output)) => output,
        Ok(Err(error)) => return Err(io_detail("cannot read the output of", shell, &error)),
        // 到点了还没读完。另一种错误是读线程没发结果就结束了，`read_to_end` 不会 panic，碰不上。
        Err(_) => return Err(timed_out()),
    };
    if !status.success() {
        let code = status.code().map_or_else(
            || "no exit code".to_string(),
            |code| format!("exit code {code}"),
        );
        return Err(format!("{shown} failed to run `{SHELL_PROBE}` ({code})"));
    }
    if String::from_utf8_lossy(&output).trim() != SHELL_PROBE_OUTPUT {
        return Err(format!(
            "{shown} did not print `{SHELL_PROBE_OUTPUT}` for `{SHELL_PROBE}`"
        ));
    }
    Ok(())
}

/// 本进程的环境变量里能传给子进程的那些（`os::env_allowed`，没有额外放行的）；名字不是 UTF-8 的不传。
fn allowed_env() -> Vec<(OsString, OsString)> {
    std::env::vars_os()
        .filter(|(name, _)| name.to_str().is_some_and(|name| os::env_allowed(name, &[])))
        .collect()
}

/// 等子进程时没等到的原因。
enum WaitFail {
    /// 到点了还没退出（已经杀掉）。
    TimedOut,
    /// 查不了它的状态（已经杀掉）。
    Io(io::Error),
}

/// 每隔 `SHELL_POLL` 看一次子进程退出没有，最多等到 `deadline`；没等到就杀掉它、收掉它。
fn wait_until(child: &mut Child, deadline: Instant) -> Result<ExitStatus, WaitFail> {
    loop {
        match child.try_wait() {
            Ok(Some(status)) => return Ok(status),
            Ok(None) if Instant::now() < deadline => std::thread::sleep(SHELL_POLL),
            Ok(None) => {
                stop(child);
                return Err(WaitFail::TimedOut);
            }
            Err(error) => {
                stop(child);
                return Err(WaitFail::Io(error));
            }
        }
    }
}

/// 杀掉子进程并收掉它；出错不管（它可能已经退出了）。
fn stop(child: &mut Child) {
    let _ = child.kill();
    let _ = child.wait();
}
```

<!-- include: crates/agent-cli/src/doctor_config.rs -->
```rust
//! `doctor` 里和配置有关的检查（R0-5）。Phase 1 的卡在这里加：配置文件读不读得出来、模型条目和密钥、MCP 服务。
//! `doctor.rs` 已经把这里的结果接在它那四项后面；骨架里返回空清单，不 panic。
//!
//! `doctor` 的退出码只回答“装得对不对”，不回答“配没配好”：这里的检查只在装坏了、跑不起来时报 `fail`（配置文件读不了或
//! 不合法、`tls` 建不出客户端、配置了的 MCP 服务起不来）；只是没配好的报 `warn`（例如内置条目的密钥变量一个都没设，说明
//! 里列出可以设的变量名）。部署冒烟在没有密钥的机器上跑，要求退出码是 0。

use crate::doctor::Check;

/// 配置相关的检查，按顺序；`doctor` 接在 `version`、`home`、`sessions`、`shell` 后面。现在一项都没有。
pub fn checks() -> Vec<Check> {
    Vec::new()
}

/// 可信层里的 `[env.local] shell`（没配置是 `None`）：`doctor` 的 `shell` 那一项把它交给 `os::find_shell`。Phase 1 的卡照
/// 读配置的办法填，返回可信层里的 `[env.local] shell`；配置读不了也返回 `None`，由配置那一项去报。Phase 0 返回 `None`
/// （不能 `todo!()`：`doctor` 在 Phase 0 就要能跑）。
pub fn configured_shell() -> Option<String> {
    None
}
```

### 9.1 已经定了的（`doctor.rs`，冻结） {#doctor-frozen}

- 输出顺序：`version`、`home`、`sessions`、`shell` 永远在最前，后面接 `doctor_config::checks()` 的结果。
- 每项一行 `ok|warn|fail <名字>: <说明>`，名字和说明里的控制字符和双向文本控制字符转义（规则同 {#human-lines}）。`--json` 一行 `{"v":1,"ok":<布尔>,"checks":[{"name","status","detail"}]}`，`checks` 同序。
- 退出码只看有没有 `fail`：有是 1，没有是 0。没配密钥是 `warn`，不影响退出码。
- `shell` 那一项调 `doctor_config::configured_shell()`：配置了的 shell 找不到 → `fail`，说明是 `os::CONFIGURED_SHELL_NOT_FOUND`。

### 9.2 Phase 1 加的检查（`doctor_config.rs`） {#doctor-config}

读配置的办法（`checks()` 和 `configured_shell()` 都用，各自读一次）：

1. `global = agent_runtime::os::global_dir()`；`project = agent_runtime::os::real_path(当前目录)`。任何一个出错 → 当作“配置读不了”，原因是那个错误的文字。
2. `trusted = layers::project_trusted(&global, &project)`；`cfg = config::load(&layers::standard(&global, &project, trusted), std::env::home_dir().as_deref())`。`ConfigError` 照 `06-registry-config.md#errors` 写成一行文字，不带 `openagent: ` 前缀（以 `config error: ` 开头，和 `errors::config(&e).line` 一样）：它是 `doctor` 输出里的一栏说明，不是 stderr 上的一行报错，所以和 {#errors-cli} 的“一律带前缀”不冲突。

`configured_shell()`：读成功 → `cfg.file.env.local.shell.clone()`；读不了 → `None`（由 `config` 那一项去报）。

`checks()` 按这个顺序返回（`Check::new(名字, 状态, 说明)`）：

| 顺序 | 名字 | 状态和说明 |
|---|---|---|
| 1 | `config` | 读成功：`ok`，`loaded; project <display_path(project)> is trusted` 或 `loaded; project <display_path(project)> is not trusted`。全局目录找不到：`warn`，`not checked because the global directory is unknown`。别的读不了：`fail`，说明是配置错误那一行原文（以 `config error: ` 开头，不带 `openagent: `）或第 1 步的错误文字 |
| 2 | `config-warning` | `cfg.warnings` 每条一项，`warn`，说明是原文；没有警告就没有这一项；配置读不了也没有 |
| 3 | `model` | 配置读不了：`warn`，`not checked because the configuration could not be read`。`cfg.file.model` 没写：`warn`，`no model selected: pass --model or set model in config.toml`。写了但 `cfg.models` 里没有：`fail`，`unknown model '<名字>' (see openagent list models)`。有，且条目的密钥变量设了：`ok`，`<名字> (<protocol> <id>)`。有，但没设：`warn`，`<名字>: key variable <变量名> is not set` |
| 4 | `profile` | 配置读不了：`warn`，`not checked because the configuration could not be read`。名字 = `cfg.file.profile` 或 `default`；`cfg.profiles` 里没有：`fail`，`unknown permission profile '<名字>' (see openagent list profiles)`。`profiles::check_tools(名字, 档, &["bash", "edit", "read", "write"], &cfg.mcp)` 出错：`fail`，配置错误那一行原文（不带 `openagent: `）。都过：`ok`，`<名字>` |
| 5 | `keys` | 看内置的模型条目（`agent_std::config::models::builtin()`）：按条目名排序，取每个条目 `key` 的 `Env(变量名)`，去重，保留第一次出现的顺序（现在是 `ANTHROPIC_API_KEY`、`DEEPSEEK_API_KEY`）。变量“设了”= `std::env::var_os(名)` 有值且不空。全设了：`ok`，`set: <变量名, 变量名>`。一部分没设：`warn`，每个没设的写 `not set: <变量名> (models <用它的条目名，按名字排序，", " 连> will not work)`，多个之间用 `; ` 连（例：`not set: DEEPSEEK_API_KEY (models deepseek-flash, deepseek-v4-pro will not work)`）。全没设：`warn`，`no model key is set; set one of: <全部变量名，", " 连>` |
| 6 | `mcp.<服务名>` | 配置读成功时，`cfg.mcp` 里每个服务一项，按服务名排序。见下面 |
| 7 | `tls` | `agent_std::provider::http::client("https://api.anthropic.com", &Timeouts::default())`：成功 `ok`，`HTTP client created`；失败 `fail`，说明是 `ModelError.message` 原文 |

- `keys` 和 `tls` 不依赖配置，配置读不了也照查。
- 不联网、不花钱：建 HTTP 客户端不发请求；MCP 服务是本机进程。

`mcp.<服务名>` 一项怎么查：

1. 建一个只给这次检查用的单线程 tokio 运行时（`Builder::new_current_thread().enable_all().build()`）；建不出来 → 这一项 `fail`，`cannot start the async runtime: <io 错误>`。
2. `LocalEnv::new(project, vec![], cfg.file.env.local.pass_env.clone(), cfg.file.env.local.shell.clone(), cfg.file.limits.capture_head_bytes, cfg.file.limits.capture_tail_bytes).with_program_dir(cfg.program_dir.clone())`；`Err(e)` → `fail`，`cannot set up the local environment: <e.to_string()>`（`EnvError` 的 `Display`，和 {#errors-runtime} 一样）。包成 `Arc<dyn Env>`。`with_program_dir` 接上 `cfg.program_dir`：不可信项目里的 MCP 服务从全局目录启动，可信项目照旧从项目目录启动（`08-std-store-env.md#env-exec`）。
3. 在运行时里 `handshake::start(服务名, 服务, &env)`：
   - `Ok(server)` → `ok`，`tools: <server.tools.len()>`；在运行时里 await 把 `server` 关掉（`handshake::Server::close`：关 stdin，最多等 `SHUTDOWN_WAIT_MS` 毫秒等它自己退，到时间还没完就取消；进程照 MCP 客户端的关闭规矩关掉，不靠 `Drop` 里分离的 spawn）。
   - `Err(原因)` → `fail`，说明是原因原文（例如 `handshake timed out after 10000 ms`，或以 `failed to start: ` 开头的一句）。
4. `start` 自己有 10000 毫秒的总时限，这里不另设。


## 10 MCP 测试服务器（夹具 `mcp_echo.py`） {#mcp-echo}

路径：`crates/agent-cli/tests/fixtures/mcp_echo.py`。验收 A6 和 P1-C05 的 `mcp.<服务名>` 用例用它。只用 Python 3 标准库。

| 收到 | 回 |
|---|---|
| `server/discover`（有 `id`） | `{"jsonrpc":"2.0","id":<id>,"error":{"code":-32601,"message":"Method not found: server/discover"}}`（客户端据此退回旧一代） |
| `initialize` | `{"jsonrpc":"2.0","id":<id>,"result":{"protocolVersion":"2025-11-25","capabilities":{"tools":{}},"serverInfo":{"name":"mcp_echo","version":"1.0.0"}}}` |
| 没有 `id` 的消息（通知，例如 `notifications/initialized`；不管方法是什么） | 不回 |
| `tools/list` | `{"jsonrpc":"2.0","id":<id>,"result":{"tools":[{"name":"echo","description":"Return the given text unchanged.","inputSchema":{"type":"object","properties":{"text":{"type":"string"}},"required":["text"]}}]}}` |
| `tools/call`，`name` 是 `echo`，`arguments.text` 是字符串 | `{"jsonrpc":"2.0","id":<id>,"result":{"content":[{"type":"text","text":<text>}],"isError":false}}` |
| `tools/call`，`name` 是 `echo`，`text` 不是字符串 | `{"jsonrpc":"2.0","id":<id>,"result":{"content":[{"type":"text","text":"text must be a string"}],"isError":true}}` |
| `tools/call`，别的 `name` | `{"jsonrpc":"2.0","id":<id>,"error":{"code":-32602,"message":"unknown tool: <name>"}}`（没给 `name` 时 `<name>` 是 `None`） |
| 别的方法（有 `id`） | `{"jsonrpc":"2.0","id":<id>,"error":{"code":-32601,"message":"Method not found: <方法>"}}`（没给 `method` 时 `<方法>` 是 `None`） |
| 不是 JSON 的行（含不是 UTF-8 的） | `{"jsonrpc":"2.0","id":null,"error":{"code":-32700,"message":"Parse error"}}` |
| 是 JSON 但不是对象（数组、数字、字符串） | 不回 |
| 空行、只有空白的行 | 不回 |
| 标准输入结束 | 退出码 0 |

- 用 `sys.stdin.buffer.readline()` 逐行读、`sys.stdout.buffer` 写；读到的行去掉行尾的 `\r`、`\n`；每条回答一行，行尾只写 `\n`，写完就 `flush`。JSON 用 `json.dumps(message, separators=(",", ":"))`（非 ASCII 字符写成 `\uXXXX`）。
- `params`、`params.arguments` 没给或是假值（`null`、`0`、`""`、`[]`）时当空对象；是别的非对象值（非空数组、非零数字、非空字符串）时脚本抛异常退出。MCP 客户端和测试都不发这种请求。
- 测试找 Python：依次试 `python3`、`python`。每个名字先 `agent_runtime::os::find_program(名字, std::env::var_os("PATH").as_deref(), std::env::var_os("PATHEXT").as_deref())`，找不到就试下一个；找到了就跑一句只查版本的 `-c`（`Command::new(找到的路径).args(["-c", <下面这句原文>])`，只设在这个子进程上），退出码是 0 的就用它，不是 0 或起不来就试下一个。都不行 → 测试失败，说明 `install Python 3 to run this test`，不跳过。

```text
import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)
```
- 配置里写法：`[mcp.echo]`、`command = '<找到的 Python 的绝对路径>'`、`args = ['<夹具的绝对路径>']`，用 TOML 的单引号字面串：Windows 的路径带反斜杠，放进双引号串里反斜杠是转义符，配置会读不进去。夹具的绝对路径 = `Path::new(env!("CARGO_MANIFEST_DIR")).join("tests/fixtures/mcp_echo.py")`。


## 11 测试怎么写 {#cli-tests}

### 11.1 起子进程 {#cli-tests-spawn}

P1-C05、P1-C06、P1-C07 的测试起真的 `openagent`：`std::process::Command::new(env!("CARGO_BIN_EXE_openagent"))`。理由：全局目录、密钥都来自环境变量，测试不许改自己进程的环境变量；假模型服务器就是为“同步等子进程”设计的。

- 每个测试自己的临时目录：`std::env::temp_dir()` 下建 `<测试名>-<进程号>-<计数>-<纳秒>`，结束时删（照 `tests/deploy_smoke.rs` 里的 `TempDir`，复制到自己的测试文件里）。路径都用它拼，不写死 `/tmp`、盘符；比路径前先过 `agent_runtime::os::real_path`。
- 目录：`<tmp>/home`（`OPEN_AGENT_HOME`）、`<tmp>/user`（`HOME`、`USERPROFILE`）、`<tmp>/work`（`current_dir`，会话根目录）。三个都先建好。
- 子进程的环境变量只在 `Command` 上设：`.env("OPEN_AGENT_HOME", ..)`、`.env("HOME", ..)`、`.env("USERPROFILE", ..)`、`.env("OPEN_AGENT_TEST_KEY", "test-key")`；不想要的密钥变量用 `.env_remove("ANTHROPIC_API_KEY")`、`.env_remove("DEEPSEEK_API_KEY")`。不调 `std::env::set_var`、`remove_var`。
- 比较子进程的输出前去掉 `\r`。
- 不用 `cfg` 关掉测试。只在 Unix 上有意义的（发 SIGINT、SIGTERM）放进 `tests/os_*.rs`，用 `#[cfg(unix)]`；发信号用 `std::process::Command::new("kill").args(["-INT", &pid.to_string()])`。

### 11.2 假模型服务器 {#cli-tests-fake}

- `agent_std::testkit::fake_server::{FakeModelServer, FakeTurn, FakeEnd}`（`agent-cli` 的 dev-dependency 已开 `agent-std/testkit`）。命令写 `cargo test -p agent-cli --test <名字>`，不带 `--features`。
- 不和暂停的时钟一起用。每个测试以 `server.stop().assert_script_exactly_used()` 结尾；需要时另断言 `server.requests().len()`。
- `<home>/models.toml`：

```toml
[models.fake]
vendor = "test"
protocol = "openai_compat"
id = "fake-model"
base_url = "<server.base_url()>"
key = { env = "OPEN_AGENT_TEST_KEY" }
window = 128000
price = { input = 0, output = 0, cache_read = 0, cache_write = 0 }
caps = { images = false, parallel_tools = true, thinking = false }
```

- `<home>/config.toml`：`model = "fake"\n`。
- 只回文字 `<T>` 的一轮：`FakeTurn::sse(&[a, b, c, d])`，四块依次是：

```text
data: {"id":"chatcmpl-1","object":"chat.completion.chunk","created":0,"model":"fake-model","choices":[{"index":0,"delta":{"role":"assistant","content":"<T>"},"finish_reason":null}]}

data: {"id":"chatcmpl-1","object":"chat.completion.chunk","created":0,"model":"fake-model","choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}

data: {"id":"chatcmpl-1","object":"chat.completion.chunk","created":0,"model":"fake-model","choices":[],"usage":{"prompt_tokens":1,"completion_tokens":1,"total_tokens":2}}

data: [DONE]

```

  每块是一行 `data: ` 开头的文字加一个空行（即以 `\n\n` 结尾）。
- 调一个工具 `<NAME>`、参数 `<ARGS>`（JSON 文字，放进字符串要转义引号）的一轮：四块依次是：

```text
data: {"id":"chatcmpl-2","object":"chat.completion.chunk","created":0,"model":"fake-model","choices":[{"index":0,"delta":{"role":"assistant","content":null,"tool_calls":[{"index":0,"id":"call_1","type":"function","function":{"name":"<NAME>","arguments":"<ARGS 转义后>"}}]},"finish_reason":null}]}

data: {"id":"chatcmpl-2","object":"chat.completion.chunk","created":0,"model":"fake-model","choices":[{"index":0,"delta":{},"finish_reason":"tool_calls"}]}

data: {"id":"chatcmpl-2","object":"chat.completion.chunk","created":0,"model":"fake-model","choices":[],"usage":{"prompt_tokens":1,"completion_tokens":1,"total_tokens":2}}

data: [DONE]

```

- 一直不回的一轮（测信号、测锁）：`FakeTurn::sse(&[]).with_end(FakeEnd::StallAfter(0))`。等它：轮询 `server.requests().len()`，每 20 毫秒一次，最多 10 秒。
- 认证失败的一轮：`FakeTurn::json(401, "{\"error\":{\"message\":\"invalid key\",\"type\":\"authentication_error\"}}")`。

### 11.3 测纯函数 {#cli-tests-pure}

P1-C01 到 P1-C04、P1-C08 的测试直接调库里的函数（`agent_cli::args`、`agent_cli::exit`、`agent_cli::print`、`agent_cli::os_signals`、`agent_cli::errors`），不起子进程，不搭运行时（{#cli-lib}）。`agent_cli::os_signals` 那两组例外：信号是整个进程的，用 `#[tokio::test]` 的运行时起监听，并起 `kill` 子进程给本进程发信号。`tests/os_signals.rs` 里 `stop_signals` 一个 `#[tokio::test]` 按顺序跑它的用例；`hangup_is_terminate_when_enabled` 另写一个 `#[cfg(unix)]` 的 `#[tokio::test]`，只用 SIGHUP，和 SIGINT、SIGTERM 的用例不重叠（信号是整个进程的，几个测试并行时会互相收到）。

- `errors` 的测试造好 `ConfigError`、`RuntimeError`、`Reject` 的每个变体，逐行比 `Failure.line`、`Failure.exit`；`Failure::write` 写进一个 `Vec<u8>` 再比。
- `one_line` 冻结在 `lib.rs`，各卡只调不测；`errors`、`print` 的用例里带 `\n`、`\t`、`\u{1b}` 的输入就是在测它被调到了。

### 11.4 进程内搭运行时 {#cli-tests-inproc}

P1-C09（`open`）、P1-C10（`feed`）、P1-C11（`oneshot`）的测试在测试进程里调库函数，不起 `openagent`。运行时用 `agent_runtime::testkit` 的假件搭（`agent-cli` 的 dev-dependency 已开 `agent-runtime/testkit`），输出写进内存缓冲。命令写 `cargo test -p agent-cli --test <名字>`，不带 `--features`。

规矩：

- 不改测试进程的环境变量（`std::env::set_var`、`remove_var` 都不调）；要密钥的地方用下面的 `TestSecrets`。
- 不在进程内发停止信号，也不测“第二次信号直接退出”（`std::process::exit(6)` 会把测试进程退掉）：这些由起子进程的 `tests/os_run_signals.rs` 测（{#cli-tests-spawn}）。`Feed::start` 照样登记信号监听，测试里不会收到信号。
- 每个测试结束时断言 `provider.remaining() == 0`（脚本正好用完，{#cli-tests-fake} 同理）；有假工具的再断言 `tool.remaining() == 0`。
- 测试用 `#[tokio::test]`（`agent-cli` 的 tokio 已开 `macros`、`rt-multi-thread`）。驱动循环跑在测试的 tokio 运行时上，测试函数返回前先丢 `Feed`（连同 `Session`），再丢 `Runtime`。
- 会话的根目录用 `std::env::temp_dir().join("openagent-inproc")`：`MemEnv` 不碰磁盘，这个目录不用建；不写死 `/tmp`、盘符。
- 路径、编号这些固定值都在测试里写明：会话编号 `s1`，模型条目 `fake`，存储、环境的名字见下面的代码。

`feed`、`oneshot` 共用的搭法。每个测试文件里复制一份，删掉这个文件用不到的函数和 `use`（编译器对没用到的会报警告）；`open` 的测试取其中的 `Buf`、`code`、`echo_tool`、`model_entry`，另加 `use agent_cli::open;`、`use agent_runtime::testkit::{FixtureExt, FixturePlan};`。

```rust
use std::collections::BTreeMap;
use std::io::{self, Write};
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};

use agent_cli::feed::{Feed, Sink};
use agent_runtime::testkit::{
    FakeAction, FakeClock, FakeInspect, FakeProvider, FakeReply, FakeRun, FakeTool, FixedIds, MemEnv, MemStore,
};
use agent_runtime::{
    AskMode, Block, CallId, Caps, Compat, Env, EnvError, EnvFactory, Json, KeyRef, Labels, Limits, ModelDelta,
    ModelEntry, ModelResponse, Names, Price, Registry, Runtime, RuntimeOptions, RuntimeParts, SecretError, Secrets,
    Session, SessionConfig, SessionId, Source, Status, StopReason, Table, Timeouts, Tool, ToolOutcome, TruncateLimits,
    Usage,
};
use agent_std::compact::none::NoneCompactor;

/// 内存里的输出：`Sink` 的 `out`、`err` 各放一个克隆，测试读手里的那个。
#[derive(Clone, Default)]
struct Buf(Arc<Mutex<Vec<u8>>>);

impl Write for Buf {
    fn write(&mut self, bytes: &[u8]) -> io::Result<usize> {
        self.0.lock().unwrap().extend_from_slice(bytes);
        Ok(bytes.len())
    }

    fn flush(&mut self) -> io::Result<()> {
        Ok(())
    }
}

impl Buf {
    fn text(&self) -> String {
        String::from_utf8(self.0.lock().unwrap().clone()).unwrap()
    }
}

/// 两个缓冲和用它们的 `Sink`。
fn sink(json: bool) -> (Sink, Buf, Buf) {
    let (out, err) = (Buf::default(), Buf::default());
    let sink = Sink { out: Box::new(out.clone()), err: Box::new(err.clone()), json };
    (sink, out, err)
}

/// 测试用的密钥来源：谁问都给 `test-key`，不读环境变量。
struct TestSecrets;

impl Secrets for TestSecrets {
    fn get(&self, _key: &KeyRef) -> Result<String, SecretError> {
        Ok("test-key".to_string())
    }
}

fn code() -> Source {
    Source::Code { package: "test".to_string() }
}

/// 模型条目 `fake`：协议名就是注册假 Provider 用的名字。
fn model_entry(protocol: &str) -> ModelEntry {
    ModelEntry {
        vendor: "test".to_string(),
        protocol: protocol.to_string(),
        id: "fake-model".to_string(),
        base_url: "http://127.0.0.1:9".to_string(),
        key: KeyRef::Env("OPEN_AGENT_TEST_KEY".to_string()),
        window: 128000,
        price: Price { input: 0, output: 0, cache_read: 0, cache_write: 0, above: None },
        caps: Caps { images: false, parallel_tools: true, thinking: false },
        compat: Compat::default(),
        options: BTreeMap::new(),
        timeouts: Timeouts::default(),
    }
}

/// 名字表：存储 `mem`、模型协议 `fake`、环境 `mem`、压缩器 `none`，加上给定的工具。
fn registry(store: Arc<MemStore>, provider: Arc<FakeProvider>, tools: Vec<Arc<FakeTool>>) -> Registry {
    let mut registry = Registry::new();
    registry.stores.add("mem", store, code()).unwrap();
    registry.providers.add("fake", provider, code()).unwrap();
    let envs: EnvFactory = Arc::new(|root: &Path, ro_roots: &[PathBuf]| -> Result<Arc<dyn Env>, EnvError> {
        Ok(Arc::new(MemEnv::with_ro_roots(root.to_path_buf(), ro_roots.to_vec())))
    });
    registry.envs.add("mem", envs, code()).unwrap();
    registry.compactors.add("none", Arc::new(NoneCompactor), code()).unwrap();
    for tool in tools {
        let name = tool.spec().name.clone();
        registry.tools.add(&name, tool, code()).unwrap();
    }
    registry
}

fn runtime(registry: Registry) -> Runtime {
    let mut models = Table::new();
    models.add("fake", model_entry("fake"), code()).unwrap();
    let mut prompts = Table::new();
    prompts.add("system", "You are a test agent.".to_string(), code()).unwrap();
    Runtime::new(RuntimeParts {
        registry,
        models,
        prompts,
        clock: Arc::new(FakeClock::new(0)),
        ids: Arc::new(FixedIds::new(vec![SessionId("s1".to_string())])),
        secrets: Arc::new(TestSecrets),
        diagnostics: None,
        options: RuntimeOptions {
            ext: BTreeMap::new(),
            abort_grace_ms: 2000,
            truncate: TruncateLimits { max_lines: 2000, max_bytes: 50000 },
        },
    })
}

/// 开新会话 `s1`。`tools` 是要用的工具名，`limits` 是上限。
async fn start(runtime: &Runtime, tools: &[&str], limits: Limits) -> Session {
    runtime
        .start(SessionConfig {
            id: Some(SessionId("s1".to_string())),
            store: "mem".to_string(),
            root: std::env::temp_dir().join("openagent-inproc"),
            ro_roots: Vec::new(),
            names: Names {
                model: "fake".to_string(),
                effort: None,
                env: "mem".to_string(),
                compactor: "none".to_string(),
                tools: tools.iter().map(|name| name.to_string()).collect(),
                extensions: Vec::new(),
                profile: "default".to_string(),
                role: None,
            },
            limits,
            labels: Labels::new(),
            ask: AskMode::Suspend,
        })
        .await
        .unwrap()
}

fn usage() -> Usage {
    Usage {
        model: "fake".to_string(),
        served_by: "fake-model".to_string(),
        input_tokens: 1,
        output_tokens: 1,
        cache_read: 0,
        cache_write: 0,
        context_used: 2,
        context_window: 128000,
        cost_micros: 0,
        call: None,
    }
}

/// 只回文字 `text` 的一轮。
fn text_reply(text: &str) -> FakeReply {
    FakeReply::Respond {
        deltas: vec![ModelDelta::Text { text: text.to_string() }],
        response: ModelResponse {
            content: vec![Block::Text { text: text.to_string() }],
            stop: StopReason::EndTurn,
            served_by: "fake-model".to_string(),
            usage: usage(),
        },
    }
}

/// 调一个工具 `name`、参数 `args` 的一轮。块里的 `id` 随便写，内核会换成 `c<seq>_0`。
fn tool_reply(name: &str, args: Json) -> FakeReply {
    FakeReply::Respond {
        deltas: Vec::new(),
        response: ModelResponse {
            content: vec![Block::ToolCall { id: CallId("x".to_string()), name: name.to_string(), args, raw: None }],
            stop: StopReason::ToolUse,
            served_by: "fake-model".to_string(),
            usage: usage(),
        },
    }
}

/// 一个假工具：`inspect` 照给的答，跑一次回 `ok`。要它真的跑，给 `FakeInspect::Info(CallInfo{..})`（字段见 `04-runtime-contracts.md`）。
fn echo_tool(name: &str, inspect: FakeInspect) -> Arc<FakeTool> {
    let run = FakeRun {
        progress: Vec::new(),
        usage: None,
        action: FakeAction::Return { outcome: ToolOutcome::Ok { content: vec![Block::Text { text: "ok".to_string() }], labels: Labels::new() } },
    };
    Arc::new(FakeTool::new(name, serde_json::json!({"type": "object"}), inspect, vec![run]))
}
```

- 要它停在批准上：名字表里加一个 `FixtureExt::new("gate", FixturePlan{verdict: Some(Verdict::Ask{reason: "test".to_string()}), ..FixturePlan::default()})`（`registry.extensions.add("gate", ..)`），`Names.extensions` 写 `["gate"]`，模型第一轮用 `tool_reply`，工具用 `echo_tool(名字, FakeInspect::Info(..))`。
- 要它停在步数上：`limits` 给 `Limits{max_steps: Some(1), max_cost_micros: None}`，模型第一轮用 `tool_reply`。
- 续开的会话：同一个 `Arc<MemStore>` 搭第二个 `Runtime`（第一个的 `Feed`、`Runtime` 先丢掉，锁才放），`runtime.open("mem", &SessionId("s1".to_string()), Overrides::default()).await`，再 `Feed::start(session, sink, false)`。
- `oneshot::run` 要的 `Args`：`agent_cli::args::parse(&argv)`，`argv` 不含程序名（`args::parse` 自己补），是 `["--resume", "s1", "-p", "hi"]` 这样的 `Vec<String>`，取 `Parsed::Run(args)`。

一个 `feed` 用例的样子：

```rust
#[tokio::test]
async fn send_prints_the_answer_and_settles_idle() {
    let store = Arc::new(MemStore::new());
    let provider = Arc::new(FakeProvider::new(vec![text_reply("hello")]));
    let runtime = runtime(registry(store, provider.clone(), Vec::new()));
    let session = start(&runtime, &[], Limits { max_steps: None, max_cost_micros: None }).await;
    let (sink, out, err) = sink(false);
    let mut feed = Feed::start(session, sink, true).await.unwrap();
    assert_eq!(feed.status(), &Status::Idle);

    let status = feed.send("hi").await.unwrap();

    assert_eq!(status, Status::Idle);
    assert!(out.text().contains("hello"), "{}", out.text());
    assert_eq!(err.text(), "");
    assert_eq!(provider.remaining(), 0);
    drop(feed);
    drop(runtime);
}
```

`feed` 的 `stale_settled_ignored` 要流里有一条没人读的 `Settled`：会话空闲时用工具留下的出口 `emit` 一条 `Custom`。testkit 里没有能把 `ctx.emit` 留到这一轮之后的工具（`FakeTool` 只记调用编号和参数），这个测试文件自己写一个 `StashTool`，每次 `run` 把 `ctx.emit` 的克隆存起来。`agent-cli` 没有 `async-trait` 依赖（`Cargo.toml` 冻结，不加），`run` 照 `#[async_trait]` 展开后的签名手写（`Extension` 的方法同理）。要用到的另外几样：`Session` 能克隆（`#[derive(Clone)]`），测试留一份克隆来订阅；`FakeReply::Fail{error: ModelError{..}}` 让第二轮出错，结果的状态和上一轮不同。

```rust
use std::future::Future;
use std::pin::Pin;

use agent_runtime::{CallInfo, Concurrency, EffectClass, Emitter, Event, ToolCtx, ToolSpec, Update, UpdateStream};

/// 每次 `run` 把 `ctx.emit` 的克隆存进 `emit`，回 `stashed`。工具名 `stash`。
#[derive(Default)]
struct StashTool {
    emit: Mutex<Option<Emitter>>,
}

impl Tool for StashTool {
    fn spec(&self) -> ToolSpec {
        ToolSpec {
            name: "stash".to_string(),
            description: "keeps its emitter".to_string(),
            parameters: serde_json::json!({"type": "object"}),
            annotations: None,
        }
    }

    fn inspect(&self, _args: &Json) -> Result<CallInfo, String> {
        Ok(CallInfo { concurrency: Concurrency::Exclusive, effect: EffectClass::ReadOnly, paths: Vec::new(), summary: "stash".to_string() })
    }

    fn run<'life0, 'async_trait>(
        &'life0 self,
        ctx: ToolCtx,
        _args: Json,
    ) -> Pin<Box<dyn Future<Output = ToolOutcome> + Send + 'async_trait>>
    where
        'life0: 'async_trait,
        Self: 'async_trait,
    {
        Box::pin(async move {
            *self.emit.lock().unwrap() = Some(ctx.emit.clone());
            ToolOutcome::Ok { content: vec![Block::Text { text: "stashed".to_string() }], labels: Labels::new() }
        })
    }
}

/// 读 `probe` 直到一条 `Settled`，返回它的状态；中途的事件都放进 `events`。最多等 10 秒，流断了或超时就失败。
async fn next_settled(probe: &mut UpdateStream, events: &mut Vec<Event>) -> Status {
    let wait = async {
        loop {
            match probe.next().await {
                Some(Ok(Update::Settled { status })) => return status,
                Some(Ok(Update::Event { event })) => events.push(event),
                Some(Ok(_)) => {}
                Some(Err(_)) | None => panic!("the probe stream ended before a Settled"),
            }
        }
    };
    tokio::time::timeout(std::time::Duration::from_secs(10), wait).await.expect("no Settled within 10 seconds")
}
```

- 名字表：`registry(store, provider.clone(), Vec::new())` 之后 `registry.tools.add("stash", stash.clone(), code()).unwrap()`（`stash: Arc<StashTool>`）；`start(&runtime, &["stash"], ..)`。没有扩展，工具直接跑。

`open` 的测试：

- `load`：临时目录（照 {#cli-tests-spawn} 的 `TempDir`）下建 `home`、`work`，写需要的 `config.toml`、`models.toml`，再调 `open::load(&home, &work, &work, None, &args)`。读配置是真的（`agent_std::config`），注册是真的（`agent_std::register`）。
- `session`：`Loaded` 自己造，配置用真的读法，名字表换成假件，但注册在真名字下（`open::session` 写死了这些名字）：

```rust
fn loaded(home: &Path, work: &Path, store: Arc<MemStore>, provider: Arc<FakeProvider>) -> open::Loaded {
    let trusted = agent_std::config::layers::project_trusted(home, work).unwrap();
    let cfg = agent_std::config::load(&agent_std::config::layers::standard(home, work, trusted), None).unwrap();
    let mut registry = Registry::new();
    registry.stores.add("jsonl", store, code()).unwrap();
    registry.providers.add("openai_compat", provider, code()).unwrap();
    let envs: EnvFactory = Arc::new(|root: &Path, ro_roots: &[PathBuf]| -> Result<Arc<dyn Env>, EnvError> {
        Ok(Arc::new(MemEnv::with_ro_roots(root.to_path_buf(), ro_roots.to_vec())))
    });
    registry.envs.add("local", envs, code()).unwrap();
    registry.compactors.add("summary", Arc::new(NoneCompactor), code()).unwrap();
    for name in ["bash", "edit", "read", "write"] {
        let tool = echo_tool(name, FakeInspect::Error("not used in this test".to_string()));
        registry.tools.add(name, tool, code()).unwrap();
    }
    for name in ["instructions", "skills", "permissions", "mcp"] {
        registry.extensions.add(name, Arc::new(FixtureExt::new(name, FixturePlan::default())), code()).unwrap();
    }
    open::Loaded {
        global: home.to_path_buf(),
        project: work.to_path_buf(),
        trusted,
        session_dir: home.join("sessions"),
        cfg,
        registry,
    }
}
```

  `models.toml` 里模型条目的 `protocol` 写 `openai_compat`（见 {#cli-tests-fake} 的写法，`base_url` 随便写一个，测试不发请求）。调 `open::session(loaded(..), &args, None, None)`；`--resume` 的用例用同一个 `Arc<MemStore>` 造两次 `Loaded`，中间先丢掉第一次的 `Opened`。`open::session` 用的是真的 `SystemClock`、`RandomIds`、`EnvSecrets`：这些测试只开会话、不发消息，用不到密钥。
  `P1-C09` 的四个只读根用例（`ro_roots_trusted_project_dirs`、`ro_roots_untrusted_project_not_listed`、`ro_roots_global_inside_project`、`ro_roots_git_dir`）这样看到 `ro_roots`：把 `loaded()` 里 `"local"` 那个 `EnvFactory` 换成先把收到的 `ro_roots` 原样记进测试拿着的 `Arc<Mutex<Vec<Vec<PathBuf>>>>`、再建 `MemEnv::with_ro_roots` 的版本；`start` 只调它一次，所以记下的正好一项。

验收在进程内走命令行的库（`16-ci-and-gates.md` 的 A2 第一段、A6 第二部分）：除了参数解析和 `main`，走的是和 `openagent` 同一套代码（读配置、名字表、开会话、读更新、一次性流程），存储是真的 `jsonl`，模型是假模型服务器（{#cli-tests-fake}）。按这个顺序：

1. 临时目录照 {#cli-tests-spawn} 的 `TempDir`，建好 `<tmp>/home`（全局目录）、`<tmp>/user`（主目录）、`<tmp>/work`（项目目录，也是会话根目录）。`work = agent_runtime::os::real_path(&<tmp>/work)`；`home`、`user` 同样过 `real_path`。
2. `<tmp>/home/models.toml`、`<tmp>/home/config.toml` 照 {#cli-tests-fake} 写，只改一处：密钥写 `key = { env = "CARGO_PKG_NAME" }`。理由：`open::session` 用真的 `EnvSecrets`，读测试进程自己的环境变量，测试又不许改自己的环境变量；`cargo test`、`cargo nextest run` 都给测试进程设 `CARGO_PKG_NAME`（值是 `agent-cli`，只有 ASCII，能放进请求头）；假模型服务器不查密钥。同一个测试后面起的真程序继承测试进程的环境变量，`models.toml` 照用这个写法。
3. `args`：`agent_cli::args::parse(&argv)` 取 `Parsed::Run(args)`，`argv` 是命令行上程序名之后的各项，`Vec<String>`，不含程序名（A2 是 `["-p", "start", "--session-id", "a2"]`）。
4. `let mut loaded = agent_cli::open::load(&home, &work, &work, Some(user.as_path()), &args).unwrap();`。
5. 只在 A6：往 `loaded.registry.extensions` 里换进测试扩展，做法见 `16-ci-and-gates.md#a6`。
6. `let opened = agent_cli::open::session(loaded, &args, Some(user.clone()), None).await.unwrap();`；`let fresh = opened.fresh;`。
7. `let handle = opened.session.clone();`：测试自己发命令（A2 的 `cancel`）和第 10 步收尾都用它。
8. `let (sink, out, err) = sink(false);`；`let feed = Feed::start(opened.session, sink, fresh).await.unwrap();`。
9. 跑一次性流程：`let exit = oneshot::run(feed, &args, fresh).await;`。要同时做别的（A2）：`let task = tokio::spawn(async move { oneshot::run(feed, &args, fresh).await });`，做完别的再 `let exit = task.await.unwrap();`。
10. 收尾、放锁：`oneshot::run` 返回时 `Feed` 已经丢了。`let mut probe = handle.subscribe(1);`，再 `drop(handle); drop(opened.runtime);`，然后读 `probe` 直到 `next()` 返回 `None`（中途的 `Some(..)` 都丢掉，`Err(Stopped{..})` 也是；最多 10 秒，超时算失败）。流结束说明驱动循环已经退出、写锁已经放掉（`05-runtime-driver.md#driver` 的“退出和收尾”）。这之后才能起真程序、或再走一遍第 3 到 9 步重开同一个会话；只丢不等，真程序可能碰上 `Locked`（退出码 7）。

- 测试用 `#[tokio::test]`。不改测试进程的环境变量。`Feed::start` 照样登记停止信号，测试里不发信号。
- 每个测试以 `server.stop().assert_script_exactly_used()` 结尾（{#cli-tests-fake}）。
