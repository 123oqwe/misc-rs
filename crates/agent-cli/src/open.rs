//! 读配置、建名字表、开或续会话（第 7 节、C2、C3、G5、G6、`11-cli.md#open`）。
//!
//! 输入全是参数：全局目录、项目目录、当前目录、主目录都由 `run.rs` 读好传进来。这里不读环境变量、不读当前目录、不打印；
//! 出错返回 `Failure`，由调用方打印。`list`、`sessions` 只用 `load`（和 `runtime`），不查权限档和模型：配置里权限档写错的人
//! 也能跑 `openagent list profiles`。

use std::path::{Path, PathBuf};
use std::sync::Arc;

use agent_runtime::{Diagnostics, Registry, Runtime, Session, SessionId};
use agent_std::config::Config;

use crate::args::Args;
use crate::errors::Failure;

/// `load` 的结果（`11-cli.md#open` 第 4 到 7 步）：读好的配置和名字表。`cfg.warnings` 留在里面，由 `run.rs` 打印。
pub struct Loaded {
    /// 全局目录（`run.rs` 用 `agent_runtime::os::global_dir()` 取的）。
    pub global: PathBuf,
    /// 项目目录：当前目录的真实路径（`run.rs` 取的）；也是新会话的根目录。
    pub project: PathBuf,
    /// 项目是不是被列为可信（`11-cli.md#open` 第 4 步算的）。
    pub trusted: bool,
    /// 会话目录，已经建好。
    pub session_dir: PathBuf,
    /// 按层读好的配置。
    pub cfg: Config,
    /// 名字表，`agent_std::register` 已经填好。
    pub registry: Registry,
}

/// 开或续会话的结果（`11-cli.md#open` 第 12 步）。
pub struct Opened {
    /// 运行时；会话用完之前不能丢。
    pub runtime: Runtime,
    /// 打开着的会话。
    pub session: Session,
    /// 会话编号。
    pub id: SessionId,
    /// 这次运行新开的（走的是 `start`）是 `true`；续开的（走的是 `open`）是 `false`。
    pub fresh: bool,
}

/// 读配置、建名字表（`11-cli.md#open` 第 4 到 7 步）：项目可不可信、按层读配置、定会话目录并建好、`Registry::new()` 再
/// `agent_std::register`。`cwd` 是没取真实路径的当前目录，只给相对的 `--session-dir` 接在后面用。`home` 是主目录，
/// 原样交给 `config::load`（找全局那一处 `.agents/skills`）。不查权限档和模型。
pub fn load(
    global: &Path,
    project: &Path,
    cwd: &Path,
    home: Option<&Path>,
    args: &Args,
) -> Result<Loaded, Failure> {
    let _ = (global, project, cwd, home, args);
    todo!()
}

/// 建运行时（`11-cli.md#open` 第 11 步）：名字表、模型表、提示词表交给运行时，时钟、编号、密钥用默认实现，`options` 从
/// 配置里取。`diagnostics` 是 `--debug` 的诊断出口，没写是 `None`。`sessions` 用它建好再 `list("jsonl")`。
pub fn runtime(loaded: Loaded, diagnostics: Option<Arc<dyn Diagnostics>>) -> Runtime {
    let _ = (loaded, diagnostics);
    todo!()
}

/// 开或续会话（`11-cli.md#open` 第 8 到 12 步）：定权限档和 `ask`、查模型、算只读根，用 `runtime` 建运行时，再 `start`
/// 或 `open`。`home` 是用户主目录（`std::env::home_dir()`，`run.rs` 取的），只用来找 `<home>/.agents/skills`。
pub async fn session(
    loaded: Loaded,
    args: &Args,
    home: Option<PathBuf>,
    diagnostics: Option<Arc<dyn Diagnostics>>,
) -> Result<Opened, Failure> {
    let _ = (loaded, args, home, diagnostics);
    todo!()
}
