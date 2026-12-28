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
