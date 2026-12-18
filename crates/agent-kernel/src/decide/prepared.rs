//! T2：`Prepared`；T2b：`PrepareFailed`。

use crate::prelude::*;

/// T2：`phase=Model` 且 epoch 对得上才收，否则 `Stale`。收下后按顺序：
/// 1. 落 `Usage`（有的话）。
/// 2. 带了压缩结果但 `upto` 不在 `cuts` 里：落 `Suspended{Interrupted{Failed{Prepare, message}}}`，
///    `message` 是 `compaction cut <upto> is not a legal cut`（`<upto>` 写十进制数）。到此为止。
/// 3. `force=true` 却没带压缩结果：落 `Suspended{Interrupted{Failed{ContextOverflow, message}}}`，
///    `message` 是 `context overflow: compaction produced no result`。到此为止。
/// 4. 落 `Compacted`（有的话）、注入的 `Inbound(origin=Extension)`，发 `CallModel{epoch, upto=此刻最后一条 seq}`。
///
/// 第 2、3 种情况下，注入的消息和压缩结果都丢掉。桩：拒绝 `Unexpected`。
pub(crate) fn prepared(
    tx: &mut Tx,
    epoch: Seq,
    force: bool,
    injected: Vec<InboundDraft>,
    compaction: Option<Compaction>,
    usage: Option<Usage>,
) -> Result<(), Reject> {
    let _ = (tx, epoch, force, injected, compaction, usage);
    Err(Reject::Unexpected)
}

/// T2b：`phase=Model` 且 epoch 对得上才收，否则 `Stale`。先落 `Usage`（有的话），
/// 再落 `Suspended{Interrupted{Failed{Prepare, message}}}`。桩：拒绝 `Unexpected`。
pub(crate) fn prepare_failed(
    tx: &mut Tx,
    epoch: Seq,
    message: String,
    usage: Option<Usage>,
) -> Result<(), Reject> {
    let _ = (tx, epoch, message, usage);
    Err(Reject::Unexpected)
}
