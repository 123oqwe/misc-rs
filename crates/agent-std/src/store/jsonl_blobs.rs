//! jsonl 存储的内容块（D1、SEC12、G12）：按会话放在 `<会话目录>/<会话编号>.blobs/<sha256>`。步骤见 spec
//! `08-std-store-env.md#blobs`。

use std::ops::Range;

use agent_runtime::{BlobMeta, BlobRead, BlobRef, SessionId, StoreError};

use super::jsonl::JsonlStore;

/// 存一块内容（4.1 `put_blob`、D1）：临时文件 → 落盘 → 改名 → 同步目录；超了单块上限是 `BlobTooLarge`、超了总量上限是
/// `BlobQuota`，什么都不存；查的顺序见 `Store::put_blob`（SEC12）。
pub(crate) async fn put(
    store: &JsonlStore,
    id: &SessionId,
    bytes: &[u8],
    meta: BlobMeta,
) -> Result<BlobRef, StoreError> {
    let _ = (store, id, bytes, meta);
    todo!()
}

/// 读一块内容（4.1 `get_blob`、D1、G12）：读的时候核对 sha256，缺了或对不上读成 `Gone(NotKept)`；hash 格式不对是
/// `BadBlobHash{hash}`。
pub(crate) async fn get(
    store: &JsonlStore,
    id: &SessionId,
    r: &BlobRef,
    range: Option<Range<u64>>,
) -> Result<BlobRead, StoreError> {
    let _ = (store, id, r, range);
    todo!()
}
