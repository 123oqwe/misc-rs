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
