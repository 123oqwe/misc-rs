//! 隐藏子命令 `__box-exec`、`__box-put`、`__reap`（P15-E01 空壳）。

use std::ffi::OsString;
use std::process::ExitCode;

/// 第一个参数是隐藏子命令就交回退出码；不是就 `None`，照常往下解析。
pub fn run(_args: &[OsString]) -> Option<ExitCode> {
    None
}
