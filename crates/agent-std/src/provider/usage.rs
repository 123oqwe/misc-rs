//! 用量和花费（R12）：两种协议的流解析取到四个 token 数和回答里报的模型 id 之后，都调这里拼 `Usage`。纯函数。
//! 步骤见 spec `07-std-providers.md#usage`。

use agent_runtime::{ModelEntry, Price, Table, Usage};

/// 一次调用的四个 token 数。
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct Tokens {
    /// 不走缓存的输入。
    pub input: u64,
    /// 输出（含思考）。
    pub output: u64,
    /// 缓存读。
    pub cache_read: u64,
    /// 缓存写。
    pub cache_write: u64,
}

/// 按价格算一次调用的花费（微元）：提示超过门槛用 `price.above` 那一档，先乘加再整除，向下取整。
pub fn cost_micros(price: &Price, tokens: Tokens) -> u64 {
    let _ = (price, tokens);
    todo!()
}

/// 拼一次调用的 `Usage`：定 `served_by`、选算价的条目、算花费。`reported_id` 是回答里报的模型 id，没报是 `None`（当作和请求的相同）。
pub fn usage(
    model: &str,
    entry: &ModelEntry,
    models: &Table<ModelEntry>,
    reported_id: Option<&str>,
    tokens: Tokens,
) -> Usage {
    let _ = (model, entry, models, reported_id, tokens);
    todo!()
}
