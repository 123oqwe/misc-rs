//! jsonl 存储的写锁（RT11、D2）：锁在日志旁边的锁文件 `<会话目录>/<会话编号>.lock` 上。步骤见 spec
//! `08-std-store-env.md#lock`。

use agent_runtime::{SessionId, StoreError, WriterLock};

use super::jsonl::JsonlStore;

/// 上锁（4.1 `lock`、RT11）：读写方式打开锁文件、`File::try_lock`，别人拿着是 `Locked{id}`；拿到锁后截掉日志结尾的半行
/// （本文件的私有函数 `recover`，由这张卡写），把最后一条的 seq 记进 `store.tails`。返回的守卫丢掉时从 `tails` 去掉这个会话、放锁；锁文件不删。
pub(crate) async fn lock(store: &JsonlStore, id: &SessionId) -> Result<WriterLock, StoreError> {
    let _ = (store, id);
    todo!()
}
