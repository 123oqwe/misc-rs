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
