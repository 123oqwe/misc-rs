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
