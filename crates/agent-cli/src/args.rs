//! 命令行参数（第 7 节、C1–C5、N58）：clap 的 derive 写法。
//!
//! clap 会把字段上的文档注释当成 `--help` 里的说明；给用户看的说明原文以 spec `11-cli.md` 为准，用 `help = "<说明原文>"` 写在属性里。
//! 文档注释是给写代码的人看的中文，`--help` 里出现的一律是属性里的英文。

use std::ffi::OsString;
use std::path::PathBuf;

use clap::error::ErrorKind;
use clap::{Parser, Subcommand};

use agent_runtime::{is_session_id, Seq};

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
    #[arg(
        long,
        value_name = "N",
        help = "Step limit for the session. On --resume it applies only if the session stopped at its budget, and then replaces the old limit"
    )]
    pub max_steps: Option<u32>,
    /// `--max-cost <数>`：花费上限，绝对值，十进制的货币单位原文（例如 `2.5`）；用 `cost_micros` 换成
    /// `Limits.max_cost_micros` 的单位（C3、T13）。
    #[arg(
        long,
        value_name = "AMOUNT",
        help = "Cost limit for the session in currency units, for example 2.5. Once the known cost reaches it, no new model call or compaction starts; a running call can still end above it. On --resume it applies only if the session stopped at its budget, and then replaces the old limit"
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
/// 先让 clap 解析结构，再按 11-cli.md 的 {#args-rules} 查参数组合和值的范围。
/// `--help`、`-h`、`help` 子命令给 `Parsed::Print(帮助)`；`--version`、`-V` 给 `Parsed::Print(version_text() + "\n")`；
/// 别的不对一律是 `ArgsError`，`message` 是一行：`openagent: <原因> (see 'openagent --help')`。从不退出进程。
pub fn parse(argv: &[String]) -> Result<Parsed, ArgsError> {
    let full = std::iter::once(PROGRAM.to_string()).chain(argv.iter().cloned());
    match Args::try_parse_from(full) {
        Ok(args) => {
            check_rules(&args)?;
            Ok(Parsed::Run(args))
        }
        Err(error) => match error.kind() {
            ErrorKind::DisplayHelp => Ok(Parsed::Print(error.to_string())),
            ErrorKind::DisplayVersion => Ok(Parsed::Print(format!("{}\n", version_text()))),
            _ => Err(ArgsError {
                message: usage_message(&error),
            }),
        },
    }
}

/// 原因那一行：`openagent: <原因> (see 'openagent --help')`。
fn fail(reason: &str) -> ArgsError {
    let reason = crate::one_line(reason);
    ArgsError {
        message: format!("{PROGRAM}: {reason} (see '{PROGRAM} --help')"),
    }
}

/// 按 {#args-rules} 的顺序查，第一条不过的就返回错误。
fn check_rules(args: &Args) -> Result<(), ArgsError> {
    if let Some(command) = &args.command {
        let (name, allowed): (&str, &[&str]) = match command {
            Sub::Sessions => ("sessions", &["--session-dir"]),
            Sub::List { .. } => ("list", &[]),
            Sub::Doctor { .. } => ("doctor", &[]),
        };
        for (flag, set) in present_flags(args) {
            if set && !allowed.contains(&flag) {
                return Err(fail(&format!(
                    "{flag} cannot be used with the {name} command"
                )));
            }
        }
    }

    let pairs: [(&str, bool, &str, bool); 13] = [
        (
            "--resume",
            args.resume.is_some(),
            "--session-id",
            args.session_id.is_some(),
        ),
        (
            "--approve",
            args.approve.is_some(),
            "--reject",
            args.reject.is_some(),
        ),
        ("--continue", args.continue_, "-p", args.prompt.is_some()),
        (
            "--continue",
            args.continue_,
            "--approve",
            args.approve.is_some(),
        ),
        (
            "--continue",
            args.continue_,
            "--reject",
            args.reject.is_some(),
        ),
        ("--end", args.end, "-p", args.prompt.is_some()),
        ("--end", args.end, "--approve", args.approve.is_some()),
        ("--end", args.end, "--reject", args.reject.is_some()),
        ("--end", args.end, "--continue", args.continue_),
        ("--end", args.end, "--max-steps", args.max_steps.is_some()),
        ("--end", args.end, "--max-cost", args.max_cost.is_some()),
        ("--end", args.end, "--model", args.model.is_some()),
        ("--end", args.end, "--profile", args.profile.is_some()),
    ];
    for (first, first_set, second, second_set) in pairs {
        if first_set && second_set {
            return Err(fail(&format!(
                "{first} and {second} cannot be used together"
            )));
        }
    }

    let has_session = args.resume.is_some() || args.session_id.is_some();
    let needs: [(&str, bool); 4] = [
        ("--approve", args.approve.is_some()),
        ("--reject", args.reject.is_some()),
        ("--continue", args.continue_),
        ("--end", args.end),
    ];
    for (flag, set) in needs {
        if set && !has_session {
            return Err(fail(&format!("{flag} needs --resume or --session-id")));
        }
    }

    let has_action = args.prompt.is_some()
        || args.continue_
        || args.approve.is_some()
        || args.reject.is_some()
        || args.end;
    if args.json && !has_action {
        return Err(fail(
            "--json needs -p, --continue, --approve, --reject or --end",
        ));
    }

    if let Some(prompt) = &args.prompt {
        if prompt.trim().is_empty() {
            return Err(fail("-p needs a non-empty prompt"));
        }
    }

    for id in [&args.resume, &args.session_id].into_iter().flatten() {
        if !is_session_id(id) {
            return Err(fail(&format!("invalid session id '{id}'")));
        }
    }

    if args.max_steps == Some(0) {
        return Err(fail("--max-steps must be at least 1"));
    }

    if let Some(cost) = &args.max_cost {
        if cost_micros(cost)? == 0 {
            return Err(fail("--max-cost must be greater than 0"));
        }
    }

    Ok(())
}

/// 按 {#args-rules} 顺序的字段和它写没写。
fn present_flags(args: &Args) -> [(&'static str, bool); 14] {
    [
        ("-p", args.prompt.is_some()),
        ("--json", args.json),
        ("--resume", args.resume.is_some()),
        ("--session-id", args.session_id.is_some()),
        ("--session-dir", args.session_dir.is_some()),
        ("--profile", args.profile.is_some()),
        ("--model", args.model.is_some()),
        ("--approve", args.approve.is_some()),
        ("--reject", args.reject.is_some()),
        ("--continue", args.continue_),
        ("--end", args.end),
        ("--max-steps", args.max_steps.is_some()),
        ("--max-cost", args.max_cost.is_some()),
        ("--debug", args.debug),
    ]
}

/// 用法错的那一行：取 clap 说明的第一行，去掉开头的 `error: `。
fn usage_message(error: &clap::Error) -> String {
    let rendered = error.to_string();
    let first = rendered.lines().next().unwrap_or_default();
    let reason = crate::one_line(first.strip_prefix("error: ").unwrap_or(first));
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
    let digits = |part: &str| !part.is_empty() && part.bytes().all(|b| b.is_ascii_digit());
    let (int_part, frac_part) = match text.split_once('.') {
        Some((int_part, frac_part)) if digits(int_part) && digits(frac_part) => {
            (int_part, frac_part)
        }
        None if digits(text) => (text, ""),
        _ => {
            return Err(fail(&format!(
                "--max-cost must be a decimal number such as 2.5: {text}"
            )))
        }
    };
    if frac_part.len() > 6 {
        return Err(fail(&format!(
            "--max-cost has more than 6 decimal places: {text}"
        )));
    }
    let too_large = || fail(&format!("--max-cost is too large: {text}"));
    let mut value: u64 = 0;
    for b in int_part.bytes() {
        value = value
            .checked_mul(10)
            .and_then(|v| v.checked_add(u64::from(b - b'0')))
            .ok_or_else(too_large)?;
    }
    value = value.checked_mul(1_000_000).ok_or_else(too_large)?;
    let mut frac: u64 = 0;
    for b in frac_part.bytes() {
        frac = frac * 10 + u64::from(b - b'0');
    }
    for _ in frac_part.len()..6 {
        frac *= 10;
    }
    value.checked_add(frac).ok_or_else(too_large)
}
