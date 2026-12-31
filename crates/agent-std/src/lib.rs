//! agent-std：6 个接口的默认实现和文件格式（第 6 节）。没有任何 runtime 不给第三方的能力（第 2 节）。
//!
//! 模块按第 17 节：`config/`（7 张文件类的表里 Phase 1 的 5 张，5.1）、`provider/`（STD1）、`env/local`（STD2）、
//! `store/jsonl`（STD3）、`tools/`（STD4）、`ext/`（STD5）、`compact/`（STD6）、`testkit/`（STD7、D9）。
//! `tools/`、`ext/` 里不许直接用 `std::fs`、`tokio::fs`、`std::process`，都走 `Env`（D10，CI 的 grep 脚本查）。

use std::path::Path;
use std::time::Duration;

use agent_runtime::{Registry, RegistryError};

pub mod config;
pub mod provider;
mod registration;

/// 执行环境（STD2）。
pub mod env {
    pub mod local;
    mod local_exec;
    mod local_files;
    pub mod os_spawn;
}

/// 存储（STD3）。
pub mod store {
    pub mod jsonl;
    mod jsonl_blobs;
    pub mod jsonl_line;
    mod jsonl_lock;
    mod jsonl_log;
}

/// 工具（STD4）：Phase 1 只有 4 个（5.2）。
pub mod tools {
    pub mod bash;
    pub mod edit;
    pub mod read;
    pub mod write;
}

/// 扩展（STD5）。
pub mod ext {
    pub mod instructions;
    pub mod mcp;
    pub mod permissions;
    pub mod skills;
}

/// 压缩器（STD6）。
pub mod compact {
    pub mod none;
    pub mod summary;
}

#[cfg(feature = "testkit")]
pub mod testkit;

/// 默认实现里要在进程退出前收尾的东西。`register` 返回它，会话都丢掉以后调 `wait`。
#[derive(Clone, Debug)]
pub struct Shutdown {
    mcp: ext::mcp::handshake::LiveServers,
}

impl Shutdown {
    /// 等收尾做完，最多等 `limit`。没有要收的立刻返回。
    pub async fn wait(&self, limit: Duration) {
        self.mcp.wait_empty(limit).await;
    }
}

/// 把 agent-std 的默认实现登记进 6 张代码类的表（5.3 规矩 2、5.2 的 Phase 1 一列）：
/// 模型协议 `openai_compat`、`anthropic`；工具 `read`、`write`、`edit`、`bash`；
/// 扩展 `instructions`、`skills`、`permissions`、`mcp`；执行环境 `local`；存储 `jsonl`（会话目录 `session_dir`）；压缩器 `summary`、`none`。
pub fn register(
    reg: &mut Registry,
    cfg: &config::Config,
    session_dir: &Path,
) -> Result<Shutdown, RegistryError> {
    registration::register(reg, cfg, session_dir)
}


pub fn gate_fmt_bad( )->i32{1}

pub fn gate_clippy_bad() {
    let unused = 1;
}

#[cfg(test)]
mod gate_bad_cfg {}
