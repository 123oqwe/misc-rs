//! 本地 Env 的四个文件方法（4.1、D12）：`LocalEnv` 的 `read`、`write`、`metadata`、`read_dir` 各一行转调这里。步骤和
//! 错误换算见 spec `08-std-store-env.md#env-files`。`path` 是 `Env::resolve` 解析过的规范路径（R14），这里不再查根目录。

use std::ops::Range;
use std::path::Path;

use agent_runtime::{DirEntry, EnvError, FileMeta};

/// 读文件，`range` 有值时只读这一段（字节偏移，左闭右开）；超出文件末尾的部分不读（4.1 `read`）。
pub(crate) async fn read(path: &Path, range: Option<Range<u64>>) -> Result<Vec<u8>, EnvError> {
    let _ = (path, range);
    todo!()
}

/// 原子地写文件（4.1 `write`、D12）：缺的上级目录建好（`Env::write` 的约定），再写临时文件、落盘、保住目标原有的权限、
/// 改名、同步目录；出错时删掉临时文件。`path` 是 `resolve` 过的真实路径。
pub(crate) async fn write(path: &Path, bytes: &[u8]) -> Result<(), EnvError> {
    let _ = (path, bytes);
    todo!()
}

/// 查文件信息，不跟符号链接（4.1 `metadata`、G14）。
pub(crate) async fn metadata(path: &Path) -> Result<FileMeta, EnvError> {
    let _ = path;
    todo!()
}

/// 列目录，按名字排序（4.1 `read_dir`）。
pub(crate) async fn read_dir(path: &Path) -> Result<Vec<DirEntry>, EnvError> {
    let _ = path;
    todo!()
}
