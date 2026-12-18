//! 本地执行环境 `local`（STD2）：根目录 + 起进程。
//!
//! 这里只有字段、`new`、`root`、`resolve`；`exec` 转调 `local_exec`，`read`、`write`、`metadata`、`read_dir` 转调
//! `local_files`。

use std::ops::Range;
use std::path::{Path, PathBuf};
use std::sync::Mutex;

use async_trait::async_trait;

use agent_runtime::{
    Access, CancelToken, DirEntry, Env, EnvError, ExecSpec, ExecStatus, FileMeta, OutputSink,
};

/// 本地 Env（STD2）：只读根见 G5；子进程环境变量用白名单（G11）；超时或取消整组杀（D5）；写文件是原子的，bash 记住当前目录（D12）；输出采集时封顶（G14）。
#[allow(
    dead_code,
    reason = "骨架：new、resolve、local_exec 补上之后读这些字段"
)]
pub struct LocalEnv {
    /// 会话根目录，真实路径。
    pub(crate) root: PathBuf,
    /// 只读根，真实路径（G5）。
    pub(crate) ro_roots: Vec<PathBuf>,
    /// `[env.local] pass_env`（G11）。
    pub(crate) pass_env: Vec<String>,
    /// shell 的绝对路径（`os::find_shell` 找到的）。
    pub(crate) shell: PathBuf,
    /// 采集输出时留头的字节数（G14）。
    pub(crate) capture_head_bytes: u64,
    /// 采集输出时留尾的字节数（G14）。
    pub(crate) capture_tail_bytes: u64,
    /// 记住的当前目录（D12），初值是根目录。
    pub(crate) cwd: Mutex<PathBuf>,
}

impl LocalEnv {
    /// 新建：`root` 是会话根目录，`ro_roots` 是只读根（G5），`pass_env` 是 `[env.local] pass_env`（G11），`shell` 是
    /// `[env.local] shell`（原样交给 `os::find_shell`），
    /// `capture_head_bytes`、`capture_tail_bytes` 是 `[limits]` 里采集输出时留头、留尾的字节数（G14、SEC12）。根目录不能用就报错，不降级（R14）。
    /// 找不到 shell 是 `EnvError::Unavailable`：配置了却找不到，说明用 `os::CONFIGURED_SHELL_NOT_FOUND`；没配置也找不到，
    /// 用 `os::no_shell_message()`。
    pub fn new(
        root: PathBuf,
        ro_roots: Vec<PathBuf>,
        pass_env: Vec<String>,
        shell: Option<String>,
        capture_head_bytes: u64,
        capture_tail_bytes: u64,
    ) -> Result<LocalEnv, EnvError> {
        let _ = (
            root,
            ro_roots,
            pass_env,
            shell,
            capture_head_bytes,
            capture_tail_bytes,
        );
        todo!()
    }
}

#[async_trait]
impl Env for LocalEnv {
    /// 会话根目录（4.1、3.3）。
    fn root(&self) -> &Path {
        todo!()
    }

    /// 规范化路径；出了根目录报错，只读根且 `access = Read` 除外（R14、G5）。
    fn resolve(&self, path: &str, access: Access) -> Result<PathBuf, EnvError> {
        let _ = (path, access);
        todo!()
    }

    /// 起子进程（STD2、G11、D5、D12、G14）。
    async fn exec(
        &self,
        spec: ExecSpec,
        out: OutputSink,
        cancel: CancelToken,
    ) -> Result<ExecStatus, EnvError> {
        super::local_exec::exec(self, spec, out, cancel).await
    }

    /// 读文件，`range` 有值时只读这一段（4.1 `read`）。
    async fn read(&self, path: &Path, range: Option<Range<u64>>) -> Result<Vec<u8>, EnvError> {
        super::local_files::read(path, range).await
    }

    /// 原子地写文件：缺的上级目录建好，临时文件 + 改名（D12）。
    async fn write(&self, path: &Path, bytes: &[u8]) -> Result<(), EnvError> {
        super::local_files::write(path, bytes).await
    }

    /// 查文件信息，不跟符号链接（4.1 `metadata`、G14）。
    async fn metadata(&self, path: &Path) -> Result<FileMeta, EnvError> {
        super::local_files::metadata(path).await
    }

    /// 列目录，按名字排序（4.1 `read_dir`）。
    async fn read_dir(&self, path: &Path) -> Result<Vec<DirEntry>, EnvError> {
        super::local_files::read_dir(path).await
    }
}
