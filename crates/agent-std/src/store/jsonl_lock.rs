//! jsonl 存储的写锁（RT11、D2）：锁在日志旁边的锁文件 `<会话目录>/<会话编号>.lock` 上。步骤见 spec
//! `08-std-store-env.md#lock`。

use std::collections::HashMap;
use std::fs::{File, OpenOptions, TryLockError};
use std::sync::{Arc, Mutex, PoisonError};

use agent_runtime::{is_session_id, os, Seq, SessionId, StoreError, WriterLock};

use super::jsonl::JsonlStore;
use super::jsonl_line::{lock_file, log_file, scan};

/// 上锁（4.1 `lock`、RT11）：读写方式打开锁文件、`File::try_lock`，别人拿着是 `Locked{id}`；拿到锁后截掉日志结尾的半行
/// （本文件的私有函数 `recover`，由这张卡写），把最后一条的 seq 记进 `store.tails`。返回的守卫丢掉时从 `tails` 去掉这个会话、放锁；锁文件不删。
pub(crate) async fn lock(store: &JsonlStore, id: &SessionId) -> Result<WriterLock, StoreError> {
    if !is_session_id(&id.0) {
        return Err(StoreError::BadSessionId { id: id.0.clone() });
    }
    let log = log_file(&store.dir, id);
    match log.try_exists() {
        Ok(true) => {}
        Ok(false) => return Err(StoreError::NotFound { id: id.clone() }),
        Err(error) => {
            return Err(StoreError::Io {
                message: format!("{}: {error}", os::display_path(&log)),
            })
        }
    }
    let lock_path = lock_file(&store.dir, id);
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(&lock_path)
        .map_err(|error| StoreError::Io {
            message: format!("{}: {error}", os::display_path(&lock_path)),
        })?;
    match file.try_lock() {
        Ok(()) => {}
        Err(TryLockError::WouldBlock) => return Err(StoreError::Locked { id: id.clone() }),
        Err(TryLockError::Error(error)) => {
            return Err(StoreError::Io {
                message: format!("{}: {error}", os::display_path(&lock_path)),
            })
        }
    }
    let guard = LockGuard {
        file,
        tails: store.tails.clone(),
        id: id.clone(),
    };
    let last_seq = recover(store, id).await?;
    store
        .tails
        .lock()
        .unwrap_or_else(PoisonError::into_inner)
        .insert(id.0.clone(), last_seq);
    Ok(WriterLock::new(Box::new(guard)))
}

/// 截掉日志结尾的半行，拿到最后一条的 seq（`08-std-store-env.md#lock` 第 4 步）：只在拿到锁之后调，别处不截半行。
async fn recover(store: &JsonlStore, id: &SessionId) -> Result<Seq, StoreError> {
    let log = log_file(&store.dir, id);
    let bytes = tokio::fs::read(&log)
        .await
        .map_err(|error| StoreError::Io {
            message: format!("{}: {error}", os::display_path(&log)),
        })?;
    let scanned = scan(&bytes).map_err(|message| StoreError::Corrupt {
        message: format!("session {}: {message}", id.0),
    })?;
    if (bytes.len() as u64) > scanned.valid_len {
        let file = OpenOptions::new()
            .write(true)
            .open(&log)
            .map_err(|error| StoreError::Io {
                message: format!("{}: {error}", os::display_path(&log)),
            })?;
        file.set_len(scanned.valid_len)
            .map_err(|error| StoreError::Io {
                message: format!("{}: {error}", os::display_path(&log)),
            })?;
        file.sync_data().map_err(|error| StoreError::Io {
            message: format!("{}: {error}", os::display_path(&log)),
        })?;
    }
    Ok(scanned.last_seq)
}

/// 写锁守卫（`08-std-store-env.md#lock` 第 6 步）：丢掉时先从 `tails` 去掉这个会话，再显式解锁，最后文件关掉。
struct LockGuard {
    file: File,
    tails: Arc<Mutex<HashMap<String, Seq>>>,
    id: SessionId,
}

impl Drop for LockGuard {
    fn drop(&mut self) {
        self.tails
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .remove(&self.id.0);
        let _ = self.file.unlock();
    }
}
