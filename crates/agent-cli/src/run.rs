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
