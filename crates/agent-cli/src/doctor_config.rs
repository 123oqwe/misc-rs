//! `doctor` 里和配置有关的检查（R0-5）。Phase 1 的卡在这里加：配置文件读不读得出来、模型条目和密钥、MCP 服务。
//! `doctor.rs` 已经把这里的结果接在它那四项后面；骨架里返回空清单，不 panic。
//!
//! `doctor` 的退出码只回答“装得对不对”，不回答“配没配好”：这里的检查只在装坏了、跑不起来时报 `fail`（配置文件读不了或
//! 不合法、`tls` 建不出客户端、配置了的 MCP 服务起不来）；只是没配好的报 `warn`（例如内置条目的密钥变量一个都没设，说明
//! 里列出可以设的变量名）。部署冒烟在没有密钥的机器上跑，要求退出码是 0。

use std::path::{Path, PathBuf};
use std::sync::Arc;

use agent_runtime::{Env, KeyRef, Timeouts};
use agent_std::config::mcp::McpServer;
use agent_std::config::{self, layers, models, profiles, Config};
use agent_std::env::local::LocalEnv;
use agent_std::ext::mcp::handshake::{self, LiveServers};
use agent_std::provider::http;

use crate::doctor::{Check, CheckStatus};
use crate::errors;

/// 读一遍配置的结果：读成功，或读不了（全局目录找不到、别的原因带一行说明）。
enum Read {
    /// 读成功，带着配置、项目目录、项目可不可信。
    Ok {
        cfg: Box<Config>,
        project: PathBuf,
        trusted: bool,
    },
    /// 全局目录找不到（`config` 报 `warn`）。
    GlobalMissing,
    /// 别的原因读不了（`config` 报 `fail`，`detail` 是一行说明）。
    Failed(String),
}

/// 读配置（11-cli.md#doctor-config）：`checks()` 和 `configured_shell()` 各自调一次。
fn read_config() -> Read {
    let global = match agent_runtime::os::global_dir() {
        Ok(global) => global,
        Err(_) => return Read::GlobalMissing,
    };
    let cwd = match std::env::current_dir() {
        Ok(cwd) => cwd,
        Err(error) => return Read::Failed(error.to_string()),
    };
    let project = match agent_runtime::os::real_path(&cwd) {
        Ok(project) => project,
        Err(error) => return Read::Failed(error.to_string()),
    };
    let trusted = match layers::project_trusted(&global, &project) {
        Ok(trusted) => trusted,
        Err(error) => return Read::Failed(errors::config(&error).line),
    };
    let cfg = match config::load(
        &layers::standard(&global, &project, trusted),
        std::env::home_dir().as_deref(),
    ) {
        Ok(cfg) => cfg,
        Err(error) => return Read::Failed(errors::config(&error).line),
    };
    Read::Ok {
        cfg: Box::new(cfg),
        project,
        trusted,
    }
}

/// 配置相关的检查，按顺序；`doctor` 接在 `version`、`home`、`sessions`、`shell` 后面。
pub fn checks() -> Vec<Check> {
    let read = read_config();
    let mut out = Vec::new();
    match &read {
        Read::Ok {
            cfg,
            project,
            trusted,
        } => {
            out.push(Check::new(
                "config",
                CheckStatus::Ok,
                format!(
                    "loaded; project {} is {}",
                    agent_runtime::os::display_path(project),
                    if *trusted { "trusted" } else { "not trusted" }
                ),
            ));
            for warning in &cfg.warnings {
                out.push(Check::new(
                    "config-warning",
                    CheckStatus::Warn,
                    warning.clone(),
                ));
            }
        }
        Read::GlobalMissing => out.push(Check::new(
            "config",
            CheckStatus::Warn,
            "not checked because the global directory is unknown",
        )),
        Read::Failed(detail) => out.push(Check::new("config", CheckStatus::Fail, detail.clone())),
    }
    out.push(model_check(&read));
    out.push(profile_check(&read));
    out.push(keys_check());
    if let Read::Ok { cfg, project, .. } = &read {
        out.extend(mcp_checks(cfg, project));
    }
    out.push(tls_check());
    out
}

/// `model` 一项（11-cli.md#doctor-config 第 3 行）。
fn model_check(read: &Read) -> Check {
    let cfg = match read {
        Read::Ok { cfg, .. } => cfg,
        _ => {
            return Check::new(
                "model",
                CheckStatus::Warn,
                "not checked because the configuration could not be read",
            )
        }
    };
    let Some(name) = &cfg.file.model else {
        return Check::new(
            "model",
            CheckStatus::Warn,
            "no model selected: pass --model or set model in config.toml",
        );
    };
    let Some(entry) = cfg.models.get(name) else {
        return Check::new(
            "model",
            CheckStatus::Fail,
            format!("unknown model '{name}' (see openagent list models)"),
        );
    };
    let KeyRef::Env(var) = &entry.key;
    if std::env::var_os(var).is_some_and(|value| !value.is_empty()) {
        Check::new(
            "model",
            CheckStatus::Ok,
            format!("{name} ({} {})", entry.protocol, entry.id),
        )
    } else {
        Check::new(
            "model",
            CheckStatus::Warn,
            format!("{name}: key variable {var} is not set"),
        )
    }
}

/// `profile` 一项（11-cli.md#doctor-config 第 4 行）。
fn profile_check(read: &Read) -> Check {
    let cfg = match read {
        Read::Ok { cfg, .. } => cfg,
        _ => {
            return Check::new(
                "profile",
                CheckStatus::Warn,
                "not checked because the configuration could not be read",
            )
        }
    };
    let name = cfg.file.profile.as_deref().unwrap_or("default");
    let Some(profile) = cfg.profiles.get(name) else {
        return Check::new(
            "profile",
            CheckStatus::Fail,
            format!("unknown permission profile '{name}' (see openagent list profiles)"),
        );
    };
    let tools: [String; 4] = [
        "bash".to_string(),
        "edit".to_string(),
        "read".to_string(),
        "write".to_string(),
    ];
    match profiles::check_tools(name, profile, &tools, &cfg.mcp) {
        Ok(()) => Check::new("profile", CheckStatus::Ok, name.to_string()),
        Err(error) => Check::new("profile", CheckStatus::Fail, errors::config(&error).line),
    }
}

/// `keys` 一项（11-cli.md#doctor-config 第 5 行）：看内置模型条目的密钥变量设了没有。
fn keys_check() -> Check {
    let builtin = models::builtin();
    let mut vars: Vec<String> = Vec::new();
    let mut uses: Vec<Vec<String>> = Vec::new();
    for (name, entry) in &builtin.models {
        let KeyRef::Env(var) = &entry.key;
        match vars.iter().position(|known| known == var) {
            Some(index) => uses[index].push(name.clone()),
            None => {
                vars.push(var.clone());
                uses.push(vec![name.clone()]);
            }
        }
    }
    let set: Vec<bool> = vars
        .iter()
        .map(|var| std::env::var_os(var).is_some_and(|value| !value.is_empty()))
        .collect();
    if set.iter().all(|on| *on) {
        return Check::new("keys", CheckStatus::Ok, format!("set: {}", vars.join(", ")));
    }
    if set.iter().any(|on| *on) {
        let mut parts = Vec::new();
        for (index, var) in vars.iter().enumerate() {
            if !set[index] {
                parts.push(format!(
                    "not set: {var} (models {} will not work)",
                    uses[index].join(", ")
                ));
            }
        }
        return Check::new("keys", CheckStatus::Warn, parts.join("; "));
    }
    Check::new(
        "keys",
        CheckStatus::Warn,
        format!("no model key is set; set one of: {}", vars.join(", ")),
    )
}

/// `mcp.<服务名>` 各项（11-cli.md#doctor-config 第 6 行）：按服务名排序，每个服务一项。
fn mcp_checks(cfg: &Config, project: &Path) -> Vec<Check> {
    let mut out = Vec::new();
    for name in cfg.mcp.names() {
        let server = cfg.mcp.get(&name).expect("mcp name from names");
        out.push(mcp_check(&name, server, cfg, project));
    }
    out
}

/// `mcp.<服务名>` 的一项：起服务、握手、列工具，报工具数；起不来报 `fail`。
fn mcp_check(name: &str, server: &McpServer, cfg: &Config, project: &Path) -> Check {
    let label = format!("mcp.{name}");
    let runtime = match tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
    {
        Ok(runtime) => runtime,
        Err(error) => {
            return Check::new(
                &label,
                CheckStatus::Fail,
                format!("cannot start the async runtime: {error}"),
            )
        }
    };
    let env = match LocalEnv::new(
        project.to_path_buf(),
        Vec::new(),
        cfg.file.env.local.pass_env.clone(),
        cfg.file.env.local.shell.clone(),
        cfg.file.limits.capture_head_bytes,
        cfg.file.limits.capture_tail_bytes,
    )
    .map(|env| env.with_program_dir(cfg.program_dir.clone()))
    {
        Ok(env) => env,
        Err(error) => {
            return Check::new(
                &label,
                CheckStatus::Fail,
                format!("cannot set up the local environment: {error}"),
            )
        }
    };
    let env: Arc<dyn Env> = Arc::new(env);
    runtime.block_on(async {
        match handshake::start(name, server, &env, &LiveServers::new()).await {
            Ok(server) => {
                let detail = format!("tools: {}", server.tools.len());
                server.close().await;
                Check::new(&label, CheckStatus::Ok, detail)
            }
            Err(reason) => Check::new(&label, CheckStatus::Fail, reason),
        }
    })
}

/// `tls` 一项（11-cli.md#doctor-config 第 7 行）：只建客户端，不发请求。
fn tls_check() -> Check {
    match http::client("https://api.anthropic.com", &Timeouts::default()) {
        Ok(_) => Check::new("tls", CheckStatus::Ok, "HTTP client created"),
        Err(error) => Check::new("tls", CheckStatus::Fail, error.message),
    }
}

/// 可信层里的 `[env.local] shell`（没配置是 `None`）：`doctor` 的 `shell` 那一项把它交给 `os::find_shell`。
/// 读不了也返回 `None`，由 `config` 那一项去报。
pub fn configured_shell() -> Option<String> {
    match read_config() {
        Read::Ok { cfg, .. } => cfg.file.env.local.shell.clone(),
        _ => None,
    }
}
