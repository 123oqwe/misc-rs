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
