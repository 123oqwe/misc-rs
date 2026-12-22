//! `register()` 的函数体（5.3 规矩 2、5.2 的 Phase 1 一列）：造好默认实现，逐个登记进 6 张代码类的表。

use std::path::{Path, PathBuf};
use std::sync::Arc;

use agent_runtime::{Env, EnvError, EnvFactory, Registry, RegistryError, Source, Table};

use crate::compact::none::NoneCompactor;
use crate::compact::summary::SummaryCompactor;
use crate::config::Config;
use crate::env::local::LocalEnv;
use crate::ext::instructions::Instructions;
use crate::ext::mcp::Mcp;
use crate::ext::permissions::Permissions;
use crate::ext::skills::Skills;
use crate::provider::anthropic::Anthropic;
use crate::provider::openai_compat::OpenAiCompat;
use crate::store::jsonl::JsonlStore;
use crate::tools::bash::BashTool;
use crate::tools::edit::EditTool;
use crate::tools::read::ReadTool;
use crate::tools::write::WriteTool;
use crate::Shutdown;

/// 登记 agent-std 的默认实现（5.2）：模型协议 `openai_compat`、`anthropic`；工具 `read`、`write`、`edit`、`bash`
/// （说明取 `cfg.prompts` 里对应的工具说明，G3）；扩展 `instructions`、`skills`、`permissions`、`mcp`；执行环境 `local`
/// （`[env.local] pass_env`、`[env.local] shell`、`[limits]` 的采集上限）；存储 `jsonl`（会话目录 `session_dir`，`[limits]
/// blob_max_bytes`、`blob_session_max_bytes`）；
/// 压缩器 `summary`（提示词 `compact`、`[roles] small`）、`none`。每个都用 `Source::Code{package: "agent-std"}`；重名报错。
pub(crate) fn register(
    reg: &mut Registry,
    cfg: &Config,
    session_dir: &Path,
) -> Result<Shutdown, RegistryError> {
    let source = Source::Code {
        package: "agent-std".to_string(),
    };

    reg.providers.add(
        "openai_compat",
        Arc::new(OpenAiCompat::new()),
        source.clone(),
    )?;
    reg.providers
        .add("anthropic", Arc::new(Anthropic::new()), source.clone())?;

    reg.tools.add(
        "read",
        Arc::new(ReadTool::new(
            prompt(cfg, "tools/read"),
            cfg.file.limits.read_max_bytes,
        )),
        source.clone(),
    )?;
    reg.tools.add(
        "write",
        Arc::new(WriteTool::new(prompt(cfg, "tools/write"))),
        source.clone(),
    )?;
    reg.tools.add(
        "edit",
        Arc::new(EditTool::new(
            prompt(cfg, "tools/edit"),
            cfg.file.limits.read_max_bytes,
        )),
        source.clone(),
    )?;
    reg.tools.add(
        "bash",
        Arc::new(BashTool::new(prompt(cfg, "tools/bash"))),
        source.clone(),
    )?;

    reg.extensions.add(
        "instructions",
        Arc::new(Instructions::new(cfg.instructions.clone())),
        source.clone(),
    )?;
    reg.extensions.add(
        "skills",
        Arc::new(Skills::new(copy_table(&cfg.skills)?)),
        source.clone(),
    )?;
    reg.extensions.add(
        "permissions",
        Arc::new(Permissions::new(copy_table(&cfg.profiles)?)),
        source.clone(),
    )?;
    let mcp = Mcp::new(copy_table(&cfg.mcp)?);
    let shutdown = Shutdown { mcp: mcp.live() };
    reg.extensions.add("mcp", Arc::new(mcp), source.clone())?;

    let pass_env = cfg.file.env.local.pass_env.clone();
    let shell = cfg.file.env.local.shell.clone();
    let capture_head_bytes = cfg.file.limits.capture_head_bytes;
    let capture_tail_bytes = cfg.file.limits.capture_tail_bytes;
    let program_dir = cfg.program_dir.clone();
    let factory: EnvFactory = Arc::new(
        move |root: &Path, ro_roots: &[PathBuf]| -> Result<Arc<dyn Env>, EnvError> {
            let env = LocalEnv::new(
                root.to_path_buf(),
                ro_roots.to_vec(),
                pass_env.clone(),
                shell.clone(),
                capture_head_bytes,
                capture_tail_bytes,
            )?
            .with_program_dir(program_dir.clone());
            Ok(Arc::new(env) as Arc<dyn Env>)
        },
    );
    reg.envs.add("local", factory, source.clone())?;

    reg.stores.add(
        "jsonl",
        Arc::new(JsonlStore::new(
            session_dir.to_path_buf(),
            cfg.file.limits.blob_max_bytes,
            cfg.file.limits.blob_session_max_bytes,
        )),
        source.clone(),
    )?;

    reg.compactors.add(
        "summary",
        Arc::new(SummaryCompactor::new(
            prompt(cfg, "compact"),
            cfg.file.roles.small.clone(),
        )),
        source.clone(),
    )?;
    reg.compactors
        .add("none", Arc::new(NoneCompactor), source)?;

    Ok(shutdown)
}

/// 提示词表里的正文（G3）：查不到用空串。
fn prompt(cfg: &Config, name: &str) -> String {
    cfg.prompts.get(name).cloned().unwrap_or_default()
}

/// 表的副本：新建空表，按 `names()` 的顺序逐个搬（值、来源），不带 `shadowed`、`ignored`。
fn copy_table<T: Clone>(table: &Table<T>) -> Result<Table<T>, RegistryError> {
    let mut copy = Table::new();
    for name in table.names() {
        if let Some(entry) = table.entry(&name) {
            copy.add(&name, entry.value.clone(), entry.source.clone())?;
        }
    }
    Ok(copy)
}
