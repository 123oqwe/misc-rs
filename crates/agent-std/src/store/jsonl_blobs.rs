//! jsonl 存储的内容块（D1、SEC12、G12）：按会话放在 `<会话目录>/<会话编号>.blobs/<sha256>`。步骤见 spec
//! `08-std-store-env.md#blobs`。

use std::io::ErrorKind;
use std::ops::Range;
use std::sync::atomic::{AtomicU64, Ordering};

use agent_runtime::{
    is_blob_hash, is_session_id, os, BlobMeta, BlobRead, BlobRef, GoneReason, SessionId, StoreError,
};
use tokio::io::AsyncWriteExt;

use super::jsonl::JsonlStore;
use super::jsonl_line::{blob_dir, log_file, sha256_hex};

/// 临时文件名的进程内序号（spec `08-std-store-env.md#blobs` 第 8 步）。
static TMP_SEQ: AtomicU64 = AtomicU64::new(0);

/// 存一块内容（4.1 `put_blob`、D1）：临时文件 → 落盘 → 改名 → 同步目录；超了单块上限是 `BlobTooLarge`、超了总量上限是
/// `BlobQuota`，什么都不存；查的顺序见 `Store::put_blob`（SEC12）。
pub(crate) async fn put(
    store: &JsonlStore,
    id: &SessionId,
    bytes: &[u8],
    meta: BlobMeta,
) -> Result<BlobRef, StoreError> {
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
    if bytes.len() as u64 > store.blob_max_bytes {
        return Err(StoreError::BlobTooLarge {
            limit: store.blob_max_bytes,
        });
    }
    let hash = sha256_hex(bytes);
    let dir = blob_dir(&store.dir, id);
    let target = dir.join(&hash);
    if let Ok(metadata) = tokio::fs::metadata(&target).await {
        if metadata.is_file() && metadata.len() == bytes.len() as u64 {
            return Ok(BlobRef {
                hash,
                len: bytes.len() as u64,
                media_type: meta.media_type,
            });
        }
    }
    let dir_exists = match tokio::fs::read_dir(&dir).await {
        Ok(mut entries) => {
            let mut total = 0u64;
            loop {
                let entry = match entries.next_entry().await {
                    Ok(Some(entry)) => entry,
                    Ok(None) => break,
                    Err(error) => {
                        return Err(StoreError::Io {
                            message: format!("{}: {error}", os::display_path(&dir)),
                        })
                    }
                };
                let name = entry.file_name();
                let Some(name) = name.to_str() else {
                    continue;
                };
                if !is_blob_hash(name) || name == hash.as_str() {
                    continue;
                }
                let metadata = entry.metadata().await.map_err(|error| StoreError::Io {
                    message: format!("{}: {error}", os::display_path(&dir)),
                })?;
                if metadata.is_file() {
                    total = total.saturating_add(metadata.len());
                }
            }
            if total.saturating_add(bytes.len() as u64) > store.blob_session_max_bytes {
                return Err(StoreError::BlobQuota {
                    limit: store.blob_session_max_bytes,
                });
            }
            true
        }
        Err(error) if error.kind() == ErrorKind::NotFound => {
            if bytes.len() as u64 > store.blob_session_max_bytes {
                return Err(StoreError::BlobQuota {
                    limit: store.blob_session_max_bytes,
                });
            }
            false
        }
        Err(error) => {
            return Err(StoreError::Io {
                message: format!("{}: {error}", os::display_path(&dir)),
            })
        }
    };
    if !dir_exists {
        os::create_private_dir(&dir).map_err(|error| StoreError::Io {
            message: format!("{}: {error}", os::display_path(&dir)),
        })?;
        os::sync_dir(&store.dir)
            .await
            .map_err(|error| StoreError::Io {
                message: format!("{}: {error}", os::display_path(&store.dir)),
            })?;
    }
    let seq = TMP_SEQ.fetch_add(1, Ordering::Relaxed);
    let tmp = dir.join(format!(".tmp-{hash}-{}-{seq}", std::process::id()));
    let write = async {
        let mut file = tokio::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&tmp)
            .await?;
        file.write_all(bytes).await?;
        file.sync_all().await?;
        drop(file);
        os::rename_replace(&tmp, &target).await?;
        os::sync_dir(&dir).await
    }
    .await;
    if let Err(error) = write {
        let _ = tokio::fs::remove_file(&tmp).await;
        return Err(StoreError::Io {
            message: format!("{}: {error}", os::display_path(&target)),
        });
    }
    Ok(BlobRef {
        hash,
        len: bytes.len() as u64,
        media_type: meta.media_type,
    })
}

/// 读一块内容（4.1 `get_blob`、D1、G12）：读的时候核对 sha256，缺了或对不上读成 `Gone(NotKept)`；hash 格式不对是
/// `BadBlobHash{hash}`。
pub(crate) async fn get(
    store: &JsonlStore,
    id: &SessionId,
    r: &BlobRef,
    range: Option<Range<u64>>,
) -> Result<BlobRead, StoreError> {
    if !is_session_id(&id.0) {
        return Err(StoreError::BadSessionId { id: id.0.clone() });
    }
    if !is_blob_hash(&r.hash) {
        return Err(StoreError::BadBlobHash {
            hash: r.hash.clone(),
        });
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
    let path = blob_dir(&store.dir, id).join(&r.hash);
    let content = match tokio::fs::read(&path).await {
        Ok(content) => content,
        Err(error) if error.kind() == ErrorKind::NotFound => {
            return Ok(BlobRead::Gone(GoneReason::NotKept))
        }
        Err(error) => {
            return Err(StoreError::Io {
                message: format!("{}: {error}", os::display_path(&path)),
            })
        }
    };
    if sha256_hex(&content) != r.hash {
        return Ok(BlobRead::Gone(GoneReason::NotKept));
    }
    let slice = match range {
        None => content.as_slice(),
        Some(range) => {
            let len = content.len() as u64;
            let start = range.start.min(len);
            let end = range.end.min(len);
            if start >= end {
                &[][..]
            } else {
                &content[start as usize..end as usize]
            }
        }
    };
    Ok(BlobRead::Bytes(slice.to_vec()))
}
