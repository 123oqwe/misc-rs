//! jsonl 日志的建、追加、读、列（STD3、D2、R13、S6）。步骤和错误原文见 spec `08-std-store-env.md#jsonl-log`。

use agent_runtime::{Event, Seq, SessionId, SessionMeta, StoreError};

use super::jsonl::JsonlStore;

/// 建会话的日志文件（4.1 `create`、D2）：编号查 G12；会话目录不存在就建；文件已存在是 `Exists{id}`；新建后同步目录。
pub(crate) async fn create(store: &JsonlStore, id: &SessionId) -> Result<(), StoreError> {
    let _ = (store, id);
    todo!()
}

/// 追加一批（4.1 `append`、R13、D2）：一批拼成一行、一次 `write_all`、一次 `sync_data`，要么都在要么都不在。
///
/// 本进程没拿着这个会话的写锁（`store.tails` 里没有它）时返回 `Locked{id}`，什么都不写；`expected` 和 `tails` 里记的最后
/// 一条对不上、或 `batch` 的 seq 不连续是 `Conflict`。不截半行：截半行只在 `lock` 里做（`jsonl_lock.rs`）。
pub(crate) async fn append(
    store: &JsonlStore,
    id: &SessionId,
    expected: Seq,
    batch: &[Event],
) -> Result<(), StoreError> {
    let _ = (store, id, expected, batch);
    todo!()
}

/// 读 `seq >= from` 的事件（4.1 `read`、S6 版本闸）：不拿锁，结尾的半行不算数也不截；坏行是 `Corrupt`。
pub(crate) async fn read(
    store: &JsonlStore,
    id: &SessionId,
    from: Seq,
) -> Result<Vec<Event>, StoreError> {
    let _ = (store, id, from);
    todo!()
}

/// 列出会话目录里的全部会话（4.1 `list`）：按 `(started_at_ms, id)` 升序；没有事件的不列；目录不存在是空列表。
pub(crate) async fn list(store: &JsonlStore) -> Result<Vec<SessionMeta>, StoreError> {
    let _ = store;
    todo!()
}
