//! decide 的两个公共函数：K3 `step`、K4 `advance`。

use crate::prelude::*;

/// K3：预算超了（`steps ≥ max_steps` 或 `cost_micros ≥ max_cost_micros`）落 `Suspended{Budget{kind}}`；
/// 没超发 `Prepare{epoch, force=false, cuts}`。预算只在这里查。桩：什么都不做。
#[expect(dead_code, reason = "P0-2 桩：规则接上调用之后删掉这一行")]
pub(crate) fn step(tx: &mut Tx) {
    let _ = tx;
}

/// K4：批没收尾时，有 `Running` 的就什么都不发，否则发 `Gate{epoch, 所有 Pending, approved}`；
/// 批已收尾时，欠一次模型调用就 `step()`，否则回 `Idle`。桩：什么都不做。
#[expect(dead_code, reason = "P0-2 桩：规则接上调用之后删掉这一行")]
pub(crate) fn advance(tx: &mut Tx) {
    let _ = tx;
}
