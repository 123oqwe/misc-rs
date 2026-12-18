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
    let prompt =
        u128::from(tokens.input) + u128::from(tokens.cache_read) + u128::from(tokens.cache_write);
    let (input, output, cache_read, cache_write) = match price.above {
        Some(above) if prompt > u128::from(above.prompt_tokens) => (
            above.input,
            above.output,
            above.cache_read,
            above.cache_write,
        ),
        Some(_) | None => (
            price.input,
            price.output,
            price.cache_read,
            price.cache_write,
        ),
    };
    let total = u128::from(tokens.input)
        .saturating_mul(u128::from(input))
        .saturating_add(u128::from(tokens.output).saturating_mul(u128::from(output)))
        .saturating_add(u128::from(tokens.cache_read).saturating_mul(u128::from(cache_read)))
        .saturating_add(u128::from(tokens.cache_write).saturating_mul(u128::from(cache_write)));
    u64::try_from(total / 1_000_000u128).unwrap_or(u64::MAX)
}

/// 拼一次调用的 `Usage`：定 `served_by`、选算价的条目、算花费。`reported_id` 是回答里报的模型 id，没报是 `None`（当作和请求的相同）。
pub fn usage(
    model: &str,
    entry: &ModelEntry,
    models: &Table<ModelEntry>,
    reported_id: Option<&str>,
    tokens: Tokens,
) -> Usage {
    let mut served_by = model.to_string();
    if let Some(id) = reported_id {
        if id != entry.id.as_str() {
            for name in models.names() {
                if let Some(candidate) = models.get(&name) {
                    if candidate.protocol == entry.protocol
                        && candidate.base_url == entry.base_url
                        && candidate.id == id
                    {
                        served_by = name;
                        break;
                    }
                }
            }
        }
    }
    let price_entry = if served_by == model {
        entry
    } else {
        models.get(&served_by).unwrap_or(entry)
    };
    let context_used = tokens
        .input
        .saturating_add(tokens.cache_read)
        .saturating_add(tokens.cache_write)
        .saturating_add(tokens.output);
    Usage {
        model: model.to_string(),
        served_by,
        input_tokens: tokens.input,
        output_tokens: tokens.output,
        cache_read: tokens.cache_read,
        cache_write: tokens.cache_write,
        context_used,
        context_window: price_entry.window,
        cost_micros: cost_micros(&price_entry.price, tokens),
        call: None,
    }
}
