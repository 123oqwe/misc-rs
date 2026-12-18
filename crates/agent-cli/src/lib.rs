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
pub mod os_signals;
pub mod print;
pub mod run;

/// 把一段文字变成一行（第 7 节：一条报错、一条诊断、表里的一格都是一行）：每个控制字符（`char::is_control`，含 `\n`、
/// `\t`、`\r`）换成它的 `escape_default()`（`\n` 写成 `\n` 这两个字符，ESC 写成 `\u{1b}` 这 8 个字符），别的字符原样。
/// `print.rs` 和 `errors.rs` 都调它。
pub fn one_line(text: &str) -> String {
    let mut out = String::with_capacity(text.len());
    for c in text.chars() {
        if c.is_control() {
            out.extend(c.escape_default());
        } else {
            out.push(c);
        }
    }
    out
}
