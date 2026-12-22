//! 本地 Env 的四个文件方法（4.1、D12）：`LocalEnv` 的 `read`、`write`、`metadata`、`read_dir` 各一行转调这里。步骤和
//! 错误换算见 spec `08-std-store-env.md#env-files`。`path` 是 `Env::resolve` 解析过的规范路径（R14），这里不再查根目录。

use std::io::SeekFrom;
use std::ops::Range;
use std::path::Path;
use std::sync::atomic::{AtomicU64, Ordering};

use tokio::io::{AsyncReadExt, AsyncSeekExt, AsyncWriteExt};

use agent_runtime::os::rename_replace;
use agent_runtime::os::sync_dir;
use agent_runtime::{DirEntry, EnvError, FileKind, FileMeta};

/// 临时文件序号的进程内计数。
static TEMP_SEQ: AtomicU64 = AtomicU64::new(0);

/// 按 `08-std-store-env.md#env-files` 的错误换算把 `io::Error` 换成 `EnvError`。
fn io_error(path: &Path, error: std::io::Error) -> EnvError {
    if error.kind() == std::io::ErrorKind::NotFound {
        EnvError::NotFound {
            path: path.to_string_lossy().into_owned(),
        }
    } else {
        EnvError::Io {
            message: format!("{}: {error}", path.to_string_lossy()),
        }
    }
}

/// 文件种类换算（`metadata` 第 2 步，`read_dir` 第 2 步共用）。
fn kind_of(file_type: std::fs::FileType) -> FileKind {
    if file_type.is_symlink() {
        FileKind::Symlink
    } else if file_type.is_dir() {
        FileKind::Dir
    } else if file_type.is_file() {
        FileKind::File
    } else {
        FileKind::Other
    }
}

/// 读文件，`range` 有值时只读这一段（字节偏移，左闭右开）；超出文件末尾的部分不读（4.1 `read`）。
pub(crate) async fn read(path: &Path, range: Option<Range<u64>>) -> Result<Vec<u8>, EnvError> {
    let meta = tokio::fs::metadata(path)
        .await
        .map_err(|error| io_error(path, error))?;
    if !meta.is_file() {
        return Err(EnvError::Io {
            message: format!("not a regular file: {}", path.to_string_lossy()),
        });
    }
    let Some(range) = range else {
        return tokio::fs::read(path)
            .await
            .map_err(|error| io_error(path, error));
    };
    if range.start >= range.end || range.start >= meta.len() {
        return Ok(Vec::new());
    }
    let end = range.end.min(meta.len());
    let len = end - range.start;
    let mut file = tokio::fs::File::open(path)
        .await
        .map_err(|error| io_error(path, error))?;
    file.seek(SeekFrom::Start(range.start))
        .await
        .map_err(|error| io_error(path, error))?;
    let mut bytes = vec![0u8; len as usize];
    file.read_exact(&mut bytes)
        .await
        .map_err(|error| io_error(path, error))?;
    Ok(bytes)
}

/// 原子地写文件（4.1 `write`、D12）：缺的上级目录建好（`Env::write` 的约定），再写临时文件、落盘、保住目标原有的权限、
/// 改名、同步目录；出错时删掉临时文件。`path` 是 `resolve` 过的真实路径。
pub(crate) async fn write(path: &Path, bytes: &[u8]) -> Result<(), EnvError> {
    let Some(parent) = path.parent() else {
        return Err(EnvError::Io {
            message: format!(
                "{}: the path has no parent directory",
                path.to_string_lossy()
            ),
        });
    };
    tokio::fs::create_dir_all(parent)
        .await
        .map_err(|error| io_error(path, error))?;
    let Some(file_name) = path.file_name() else {
        return Err(EnvError::Io {
            message: format!("{}: the path has no file name", path.to_string_lossy()),
        });
    };
    let seq = TEMP_SEQ.fetch_add(1, Ordering::Relaxed);
    let temp_path = parent.join(format!(
        ".{}.openagent-tmp-{}-{seq}",
        file_name.to_string_lossy(),
        std::process::id()
    ));
    let outcome = write_atomic(path, parent, &temp_path, bytes).await;
    if outcome.is_err() && tokio::fs::remove_file(&temp_path).await.is_err() {
        if let Ok(meta) = tokio::fs::metadata(&temp_path).await {
            let perms = meta.permissions();
            if perms.readonly() {
                let _ = tokio::fs::set_permissions(&temp_path, make_writable(&perms)).await;
                let _ = tokio::fs::remove_file(&temp_path).await;
            }
        }
    }
    outcome
}

#[allow(
    clippy::permissions_set_readonly_false,
    reason = "Windows refuses to replace a read-only destination; the original permissions are restored on the new file after rename"
)]
fn make_writable(perms: &std::fs::Permissions) -> std::fs::Permissions {
    let mut writable = perms.clone();
    writable.set_readonly(false);
    writable
}

async fn write_atomic(
    path: &Path,
    parent: &Path,
    temp_path: &Path,
    bytes: &[u8],
) -> Result<(), EnvError> {
    let mut file = tokio::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(temp_path)
        .await
        .map_err(|error| io_error(path, error))?;
    file.write_all(bytes)
        .await
        .map_err(|error| io_error(path, error))?;
    file.flush().await.map_err(|error| io_error(path, error))?;
    file.sync_all()
        .await
        .map_err(|error| io_error(path, error))?;
    drop(file);
    let existing_permissions = match tokio::fs::metadata(path).await {
        Ok(meta) => Some(meta.permissions()),
        Err(_) => None,
    };
    if let Some(perms) = &existing_permissions {
        tokio::fs::set_permissions(temp_path, perms.clone())
            .await
            .map_err(|error| io_error(path, error))?;
    }
    match rename_replace(temp_path, path).await {
        Ok(()) => {}
        Err(first_error) => {
            let Some(perms) = &existing_permissions else {
                return Err(io_error(path, first_error));
            };
            if !perms.readonly() {
                return Err(io_error(path, first_error));
            }
            tokio::fs::set_permissions(path, make_writable(perms))
                .await
                .map_err(|error| io_error(path, error))?;
            let handle = match tokio::fs::OpenOptions::new().write(true).open(path).await {
                Ok(handle) => handle,
                Err(error) => {
                    let _ = tokio::fs::set_permissions(path, perms.clone()).await;
                    return Err(io_error(path, error));
                }
            };
            if let Err(second_error) = rename_replace(temp_path, path).await {
                let _ = handle.set_permissions(perms.clone()).await;
                return Err(io_error(path, second_error));
            }
            handle
                .set_permissions(perms.clone())
                .await
                .map_err(|error| io_error(path, error))?;
        }
    }
    sync_dir(parent)
        .await
        .map_err(|error| io_error(path, error))?;
    Ok(())
}

/// 查文件信息，不跟符号链接（4.1 `metadata`、G14）。
pub(crate) async fn metadata(path: &Path) -> Result<FileMeta, EnvError> {
    let meta = tokio::fs::symlink_metadata(path)
        .await
        .map_err(|error| io_error(path, error))?;
    Ok(FileMeta {
        kind: kind_of(meta.file_type()),
        len: meta.len(),
    })
}

/// 列目录，按名字排序（4.1 `read_dir`）。
pub(crate) async fn read_dir(path: &Path) -> Result<Vec<DirEntry>, EnvError> {
    let mut dir = tokio::fs::read_dir(path)
        .await
        .map_err(|error| io_error(path, error))?;
    let mut entries = Vec::new();
    while let Some(entry) = dir
        .next_entry()
        .await
        .map_err(|error| io_error(path, error))?
    {
        let name = entry.file_name().to_string_lossy().into_owned();
        let file_type = entry
            .file_type()
            .await
            .map_err(|error| io_error(path, error))?;
        entries.push(DirEntry {
            name,
            kind: kind_of(file_type),
        });
    }
    entries.sort_by(|left, right| left.name.cmp(&right.name));
    Ok(entries)
}
