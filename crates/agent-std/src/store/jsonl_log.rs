//! jsonl 日志的建、追加、读、列（STD3、D2、R13、S6）。步骤和错误原文见 spec `08-std-store-env.md#jsonl-log`。

use std::io::ErrorKind;
use std::path::Path;
use std::sync::PoisonError;

use agent_runtime::{
    is_session_id, os, Event, EventBody, Seq, SessionId, SessionMeta, StoreError, LOG_VERSION,
};
use tokio::io::{AsyncReadExt, AsyncWriteExt};

use super::jsonl::{JsonlLine, JsonlStore};
use super::jsonl_line::{encode_line, log_file, scan};

/// 建会话的日志文件（4.1 `create`、D2）：编号查 G12；会话目录不存在就建；文件已存在是 `Exists{id}`；新建后同步目录。
pub(crate) async fn create(store: &JsonlStore, id: &SessionId) -> Result<(), StoreError> {
    if !is_session_id(&id.0) {
        return Err(StoreError::BadSessionId { id: id.0.clone() });
    }
    os::create_private_dir(&store.dir).map_err(|error| StoreError::Io {
        message: format!("{}: {error}", os::display_path(&store.dir)),
    })?;
    let log = log_file(&store.dir, id);
    match tokio::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&log)
        .await
    {
        Ok(_) => {}
        Err(error) if error.kind() == ErrorKind::AlreadyExists => {
            return Err(StoreError::Exists { id: id.clone() });
        }
        Err(error) => {
            return Err(StoreError::Io {
                message: format!("{}: {error}", os::display_path(&log)),
            });
        }
    }
    os::sync_dir(&store.dir)
        .await
        .map_err(|error| StoreError::Io {
            message: format!("{}: {error}", os::display_path(&store.dir)),
        })?;
    Ok(())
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
    let tail = {
        let tails = store.tails.lock().unwrap_or_else(PoisonError::into_inner);
        match tails.get(&id.0) {
            Some(&seq) => seq,
            None => return Err(StoreError::Locked { id: id.clone() }),
        }
    };
    if expected != tail {
        return Err(StoreError::Conflict {
            expected,
            actual: tail,
        });
    }
    for (i, event) in batch.iter().enumerate() {
        let want = expected.checked_add(1 + i as Seq);
        if want != Some(event.seq) {
            return Err(StoreError::Conflict {
                expected,
                actual: tail,
            });
        }
    }
    if batch.is_empty() {
        return Ok(());
    }
    let line = encode_line(batch[0].seq, batch);
    if serde_json::from_slice::<JsonlLine>(&line).is_err() {
        return Err(StoreError::Io {
            message: "the line is nested too deeply to store".to_string(),
        });
    }
    let mut file = tokio::fs::OpenOptions::new()
        .read(true)
        .append(true)
        .open(&log)
        .await
        .map_err(|error| StoreError::Io {
            message: format!("{}: {error}", os::display_path(&log)),
        })?;
    let before = file
        .metadata()
        .await
        .map_err(|error| StoreError::Io {
            message: format!("{}: {error}", os::display_path(&log)),
        })?
        .len();
    let write = async {
        file.write_all(&line).await?;
        file.flush().await?;
        file.sync_data().await
    }
    .await;
    if let Err(error) = write {
        store
            .tails
            .lock()
            .unwrap_or_else(PoisonError::into_inner)
            .remove(&id.0);
        if let Ok(restore) = tokio::fs::OpenOptions::new().write(true).open(&log).await {
            let _ = restore.set_len(before).await;
            let _ = restore.sync_data().await;
        }
        return Err(StoreError::Io {
            message: format!("{}: {error}", os::display_path(&log)),
        });
    }
    let last = batch.last().map_or(expected, |event| event.seq);
    store
        .tails
        .lock()
        .unwrap_or_else(PoisonError::into_inner)
        .insert(id.0.clone(), last);
    Ok(())
}

/// 读 `seq >= from` 的事件（4.1 `read`、S6 版本闸）：不拿锁，结尾的半行不算数也不截；坏行是 `Corrupt`。
pub(crate) async fn read(
    store: &JsonlStore,
    id: &SessionId,
    from: Seq,
) -> Result<Vec<Event>, StoreError> {
    if !is_session_id(&id.0) {
        return Err(StoreError::BadSessionId { id: id.0.clone() });
    }
    let log = log_file(&store.dir, id);
    let bytes = tokio::fs::read(&log).await.map_err(|error| {
        if error.kind() == ErrorKind::NotFound {
            StoreError::NotFound { id: id.clone() }
        } else {
            StoreError::Io {
                message: format!("{}: {error}", os::display_path(&log)),
            }
        }
    })?;
    let scanned = scan(&bytes).map_err(|message| StoreError::Corrupt {
        message: format!("session {}: {message}", id.0),
    })?;
    if let Some(first) = scanned.events.first() {
        check_first_event(first, id)?;
    }
    let events: Vec<Event> = scanned
        .events
        .into_iter()
        .filter(|event| event.seq >= from)
        .collect();
    if let Some(event) = events.iter().find(|event| event.v > LOG_VERSION) {
        return Err(StoreError::UnsupportedLogVersion { v: event.v });
    }
    Ok(events)
}

/// 列出会话目录里的全部会话（4.1 `list`）：按 `(started_at_ms, id)` 升序；没有事件的不列；目录不存在是空列表。
pub(crate) async fn list(store: &JsonlStore) -> Result<Vec<SessionMeta>, StoreError> {
    let mut entries = match tokio::fs::read_dir(&store.dir).await {
        Ok(entries) => entries,
        Err(error) if error.kind() == ErrorKind::NotFound => return Ok(Vec::new()),
        Err(error) => {
            return Err(StoreError::Io {
                message: format!("{}: {error}", os::display_path(&store.dir)),
            })
        }
    };
    let mut metas = Vec::new();
    while let Some(entry) = entries.next_entry().await.map_err(|error| StoreError::Io {
        message: format!("{}: {error}", os::display_path(&store.dir)),
    })? {
        let name = entry.file_name();
        let Some(stem) = name.to_str().and_then(|name| name.strip_suffix(".jsonl")) else {
            continue;
        };
        if !is_session_id(stem) {
            continue;
        }
        let id = SessionId(stem.to_string());
        let log = log_file(&store.dir, &id);
        let Some(first_line) = read_first_line(&log, &id).await? else {
            continue;
        };
        let scanned = scan(&first_line).map_err(|message| StoreError::Corrupt {
            message: format!("session {}: {message}", id.0),
        })?;
        let Some(first) = scanned.events.first() else {
            continue;
        };
        check_first_event(first, &id)?;
        let Some(meta) = SessionMeta::from_first_event(first) else {
            return Err(StoreError::Corrupt {
                message: format!("session {}: first event is not SessionStarted", id.0),
            });
        };
        metas.push(meta);
    }
    metas.sort_by_key(|meta| (meta.started_at_ms, meta.id.clone()));
    Ok(metas)
}

/// 第一条事件是 `SessionStarted` 时核对会话 ID 和文件名一致（`08-std-store-env.md#jsonl-log` 的 `read` 第 3 步）。
fn check_first_event(first: &Event, id: &SessionId) -> Result<(), StoreError> {
    let EventBody::SessionStarted { session, .. } = &first.body else {
        return Ok(());
    };
    if session != id {
        return Err(StoreError::Corrupt {
            message: format!("session {}: first event is for session {}", id.0, session.0),
        });
    }
    Ok(())
}

/// `list` 读第一行的上限：第一行比这长报 `Corrupt`（`08-std-store-env.md#jsonl-log` 的 `list` 第 3 步）。
const FIRST_LINE_MAX_BYTES: usize = 1_048_576;

/// 只读日志的第一行（含结尾的 `\n`）：文件空或者第一行还没写完（没有换行）返回 `None`；第一行超过上限报 `Corrupt`。
async fn read_first_line(log: &Path, id: &SessionId) -> Result<Option<Vec<u8>>, StoreError> {
    let mut file = tokio::fs::File::open(log)
        .await
        .map_err(|error| StoreError::Io {
            message: format!("{}: {error}", os::display_path(log)),
        })?;
    let mut line = Vec::new();
    let mut chunk = [0u8; 8192];
    loop {
        let read = file
            .read(&mut chunk)
            .await
            .map_err(|error| StoreError::Io {
                message: format!("{}: {error}", os::display_path(log)),
            })?;
        if read == 0 {
            return Ok(None);
        }
        if let Some(pos) = chunk[..read].iter().position(|&byte| byte == b'\n') {
            if line.len() + pos + 1 > FIRST_LINE_MAX_BYTES {
                return Err(StoreError::Corrupt {
                    message: format!(
                        "session {}: first line is longer than {FIRST_LINE_MAX_BYTES} bytes",
                        id.0
                    ),
                });
            }
            line.extend_from_slice(&chunk[..=pos]);
            return Ok(Some(line));
        }
        if line.len() + read > FIRST_LINE_MAX_BYTES {
            return Err(StoreError::Corrupt {
                message: format!(
                    "session {}: first line is longer than {FIRST_LINE_MAX_BYTES} bytes",
                    id.0
                ),
            });
        }
        line.extend_from_slice(&chunk[..read]);
    }
}
