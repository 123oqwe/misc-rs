//! 本地执行环境 `local`（STD2）：根目录 + 起进程。
//!
//! 这里只有字段、`new`、`root`、`resolve`；`exec` 转调 `local_exec`，`read`、`write`、`metadata`、`read_dir` 转调
//! `local_files`。

use std::ops::Range;
use std::path::{Path, PathBuf};
use std::sync::Mutex;

use async_trait::async_trait;

use agent_runtime::os;
use agent_runtime::{
    Access, CancelToken, DirEntry, Env, EnvError, ExecSpec, ExecStatus, FileMeta, OutputSink,
};

/// 本地 Env（STD2）：只读根见 G5；子进程环境变量用白名单（G11）；超时或取消整组杀（D5）；写文件是原子的，bash 记住当前目录（D12）；输出采集时封顶（G14）。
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
    /// 不经 shell 起的程序从哪个目录启动，`None` 是会话的当前目录。
    pub(crate) program_dir: Option<PathBuf>,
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
        let real_root = checked_root(&root, "session")?;
        let mut real_ro_roots = Vec::with_capacity(ro_roots.len());
        for ro_root in &ro_roots {
            real_ro_roots.push(checked_ro_root(ro_root)?);
        }
        let configured = shell.is_some();
        let shell = os::find_shell(shell.as_deref()).ok_or_else(|| EnvError::Unavailable {
            message: if configured {
                os::CONFIGURED_SHELL_NOT_FOUND
            } else {
                os::no_shell_message()
            }
            .to_string(),
        })?;
        Ok(LocalEnv {
            root: real_root.clone(),
            ro_roots: real_ro_roots,
            pass_env,
            shell,
            capture_head_bytes,
            capture_tail_bytes,
            cwd: Mutex::new(real_root),
            program_dir: None,
        })
    }

    /// 设置不经 shell 起的程序从哪个目录启动。只存值，不检查目录在不在：第一次用的人还没有全局目录，会话照样要能开。
    pub fn with_program_dir(mut self, dir: Option<PathBuf>) -> LocalEnv {
        self.program_dir = dir;
        self
    }
}

/// 把一个根目录换成真实路径，查它存在、是目录、在当前系统上能用（`new` 的第 1–3 步）。
fn checked_root(root: &Path, kind: &str) -> Result<PathBuf, EnvError> {
    let shown = os::display_path(root);
    let unavailable = |message: String| EnvError::Unavailable { message };
    let real = os::real_path(root)
        .map_err(|error| unavailable(format!("cannot use the {kind} root {shown}: {error}")))?;
    let meta = std::fs::metadata(&real)
        .map_err(|error| unavailable(format!("cannot use the {kind} root {shown}: {error}")))?;
    if !meta.is_dir() {
        return Err(unavailable(format!(
            "the {kind} root is not a directory: {shown}"
        )));
    }
    if let Some(problem) = os::root_problem(&real) {
        return Err(unavailable(problem.to_string()));
    }
    Ok(real)
}

/// 只读根：路径用 `real_path_or_new` 算，不存在或是文件都照收；仍然过 `root_problem`（`new` 的第 4 步）。
fn checked_ro_root(root: &Path) -> Result<PathBuf, EnvError> {
    let shown = os::display_path(root);
    let unavailable = |message: String| EnvError::Unavailable { message };
    let real = os::real_path_or_new(root)
        .map_err(|error| unavailable(format!("cannot use the read-only root {shown}: {error}")))?;
    if let Some(problem) = os::root_problem(&real) {
        return Err(unavailable(problem.to_string()));
    }
    Ok(real)
}

/// 两条路径按路径段比，不比大小写（两段各自转成大写再比）。
fn starts_with_ignore_case(path: &Path, base: &Path) -> bool {
    let mut path_parts = path.components();
    base.components().all(|base_part| match path_parts.next() {
        Some(path_part) => {
            path_part.as_os_str().to_string_lossy().to_uppercase()
                == base_part.as_os_str().to_string_lossy().to_uppercase()
        }
        None => false,
    })
}

#[async_trait]
impl Env for LocalEnv {
    /// 会话根目录（4.1、3.3）。
    fn root(&self) -> &Path {
        &self.root
    }

    /// 规范化路径；出了根目录报错，只读根且 `access = Read` 除外（R14、G5）。
    fn resolve(&self, path: &str, access: Access) -> Result<PathBuf, EnvError> {
        let expanded = os::expand_home(path, std::env::home_dir().as_deref());
        let text = expanded.as_deref().unwrap_or(path);
        let p = os::user_path(text);
        if let Some(problem) = os::path_problem(text) {
            return Err(EnvError::Io {
                message: format!("{path}: {problem}"),
            });
        }
        let full = if p.is_absolute() {
            p
        } else {
            self.root.join(p)
        };
        let real = match os::real_path_or_new(&full) {
            Ok(real) => real,
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                return Err(EnvError::NotFound {
                    path: path.to_string(),
                });
            }
            Err(error) => {
                return Err(EnvError::Io {
                    message: format!("{path}: {error}"),
                });
            }
        };
        if let Some(problem) = os::real_path_problem(&real) {
            return Err(EnvError::Io {
                message: format!("{path}: {problem}"),
            });
        }
        let in_ro = self.ro_roots.iter().any(|ro| match access {
            Access::Write => os::path_starts_with(&real, ro) || starts_with_ignore_case(&real, ro),
            Access::Read => os::path_starts_with(&real, ro),
        });
        if in_ro {
            if access == Access::Write {
                return Err(EnvError::ReadOnly {
                    path: path.to_string(),
                });
            }
            return Ok(real);
        }
        if os::path_starts_with(&real, &self.root) {
            return Ok(real);
        }
        Err(EnvError::OutsideRoot {
            path: path.to_string(),
        })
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
