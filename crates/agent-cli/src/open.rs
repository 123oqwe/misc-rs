//! 读配置、建名字表、开或续会话（第 7 节、C2、C3、G5、G6、`11-cli.md#open`）。
//!
//! 输入全是参数：全局目录、项目目录、当前目录、主目录都由 `run.rs` 读好传进来。这里不读环境变量、不读当前目录、不打印；
//! 出错返回 `Failure`，由调用方打印。`list`、`sessions` 只用 `load`（和 `runtime`），不查权限档和模型：配置里权限档写错的人
//! 也能跑 `openagent list profiles`。

use std::path::{Path, PathBuf};
use std::sync::Arc;

use agent_runtime::{
    AskMode, Diagnostics, EnvSecrets, IdGen, Labels, Limits, Names, Overrides, RandomIds, Registry,
    RegistryError, Runtime, RuntimeError, RuntimeOptions, RuntimeParts, Session, SessionConfig,
    SessionId, StoreError, SystemClock, TruncateLimits,
};
use agent_std::config::Config;
use agent_std::Shutdown;

use crate::args::{cost_micros, Args};
use crate::errors::{self, Failure};
use crate::exit::Exit;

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
    /// 进程退出前要收的东西，`agent_std::register` 交出来的。
    pub shutdown: Shutdown,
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
    let trusted = agent_std::config::layers::project_trusted(global, project)
        .map_err(|error| errors::config(&error))?;
    let layers = agent_std::config::layers::standard(global, project, trusted);
    let cfg = agent_std::config::load(&layers, home).map_err(|error| errors::config(&error))?;
    let session_dir = match &args.session_dir {
        Some(dir) if dir.is_absolute() => dir.clone(),
        Some(dir) => cwd.join(dir),
        None => global.join("sessions"),
    };
    if let Err(error) = agent_runtime::os::create_private_dir(&session_dir) {
        return Err(Failure::new(
            format!(
                "cannot create the session directory {}: {}",
                agent_runtime::os::display_path(&session_dir),
                error
            ),
            Exit::Usage,
        ));
    }
    let mut registry = Registry::new();
    let shutdown = match agent_std::register(&mut registry, &cfg, &session_dir) {
        Ok(shutdown) => shutdown,
        Err(RegistryError::Duplicate { name }) => {
            return Err(Failure::new(
                format!("duplicate registration of '{name}'"),
                Exit::Usage,
            ))
        }
    };
    Ok(Loaded {
        global: global.to_path_buf(),
        project: project.to_path_buf(),
        trusted,
        session_dir,
        cfg,
        registry,
        shutdown,
    })
}

/// 建运行时（`11-cli.md#open` 第 11 步）：名字表、模型表、提示词表交给运行时，时钟、编号、密钥用默认实现，`options` 从
/// 配置里取。`diagnostics` 是 `--debug` 的诊断出口，没写是 `None`。`sessions` 用它建好再 `list("jsonl")`。
pub fn runtime(loaded: Loaded, diagnostics: Option<Arc<dyn Diagnostics>>) -> Runtime {
    Runtime::new(RuntimeParts {
        registry: loaded.registry,
        models: loaded.cfg.models,
        prompts: loaded.cfg.prompts,
        clock: Arc::new(SystemClock),
        ids: Arc::new(RandomIds),
        secrets: Arc::new(EnvSecrets),
        diagnostics,
        options: RuntimeOptions {
            ext: loaded.cfg.file.ext.clone(),
            abort_grace_ms: 2000,
            truncate: TruncateLimits {
                max_lines: loaded.cfg.file.limits.tool_output_max_lines,
                max_bytes: loaded.cfg.file.limits.tool_output_max_bytes,
            },
        },
    })
}

/// 开或续会话（`11-cli.md#open` 第 8 到 12 步）：定权限档和 `ask`、查模型、算只读根，用 `runtime` 建运行时，再 `start`
/// 或 `open`。`home` 是用户主目录（`std::env::home_dir()`，`run.rs` 取的），只用来找 `<home>/.agents/skills`。
pub async fn session(
    loaded: Loaded,
    args: &Args,
    home: Option<PathBuf>,
    diagnostics: Option<Arc<dyn Diagnostics>>,
) -> Result<Opened, Failure> {
    let profile_name = args
        .profile
        .clone()
        .or_else(|| loaded.cfg.file.profile.clone())
        .unwrap_or_else(|| "default".to_string());
    let profile = match loaded.cfg.profiles.get(&profile_name) {
        Some(profile) => profile.clone(),
        None => {
            return Err(Failure::new(
                format!(
                    "unknown permission profile '{profile_name}' (see openagent list profiles)"
                ),
                Exit::Usage,
            ))
        }
    };
    let ask = profile.ask;
    let tools: Vec<String> = ["bash", "edit", "read", "write"]
        .iter()
        .map(|name| name.to_string())
        .collect();
    agent_std::config::profiles::check_tools(&profile_name, &profile, &tools, &loaded.cfg.mcp)
        .map_err(|error| errors::config(&error))?;

    let model_override = args.model.clone();
    if let Some(name) = &model_override {
        if loaded.cfg.models.get(name).is_none() {
            return Err(Failure::new(
                format!("unknown model '{name}' (see openagent list models)"),
                Exit::Usage,
            ));
        }
    }
    let new_model = model_override.or_else(|| loaded.cfg.file.model.clone());
    let start_model = match &new_model {
        None => Err(Failure::new(
            "no model selected: pass --model or set model in config.toml".to_string(),
            Exit::Usage,
        )),
        Some(name) if loaded.cfg.models.get(name).is_none() => Err(Failure::new(
            format!("unknown model '{name}' (see openagent list models)"),
            Exit::Usage,
        )),
        Some(name) => Ok(name.clone()),
    };

    let mut ro_roots: Vec<PathBuf> = Vec::new();
    add_ro_root(&mut ro_roots, &loaded.global.join("skills"));
    if let Some(home) = &home {
        add_ro_root(&mut ro_roots, &home.join(".agents/skills"));
    }
    if let (Ok(global), Ok(project)) = (
        agent_runtime::os::real_path(&loaded.global),
        agent_runtime::os::real_path(&loaded.project),
    ) {
        if agent_runtime::os::path_starts_with(&global, &project) {
            add_ro_root(&mut ro_roots, &global);
        }
    }
    if loaded.trusted {
        add_project_ro_root(&mut ro_roots, &loaded.project, ".open-agent");
        add_project_ro_root(&mut ro_roots, &loaded.project, ".agents");
    }
    if let Some(git) = git_ro_root(&loaded.project).filter(|git| !ro_roots.contains(git)) {
        ro_roots.push(git);
    }

    let project = loaded.project.clone();
    let session_dir = loaded.session_dir.clone();
    let compactor = loaded
        .cfg
        .file
        .compactor
        .clone()
        .unwrap_or_else(|| "summary".to_string());

    let runtime = runtime(loaded, diagnostics);

    let overrides = Overrides {
        model: args.model.clone(),
        ro_roots: ro_roots.clone(),
        ask,
        root: Some(project.clone()),
    };

    match (args.resume.as_deref(), args.session_id.as_deref()) {
        (Some(id), _) => {
            let id = SessionId(id.to_string());
            let session = runtime
                .open("jsonl", &id, overrides)
                .await
                .map_err(|error| match error {
                    RuntimeError::WrongRoot {
                        session_root,
                        cwd_root,
                    } => Failure::new(
                        format!(
                            "session {} was started in {session_root}; run openagent from that directory (current: {cwd_root})",
                            id.0
                        ),
                        Exit::Usage,
                    ),
                    other => errors::runtime(&other, &session_dir),
                })?;
            Ok(Opened {
                runtime,
                session,
                id,
                fresh: false,
            })
        }
        (None, Some(id)) => {
            let id = SessionId(id.to_string());
            match runtime.open("jsonl", &id, overrides).await {
                Ok(session) => Ok(Opened {
                    runtime,
                    session,
                    id,
                    fresh: false,
                }),
                Err(RuntimeError::WrongRoot {
                    session_root,
                    cwd_root,
                }) => Err(Failure::new(
                    format!(
                        "session {} was started in {session_root}; run openagent from that directory (current: {cwd_root})",
                        id.0
                    ),
                    Exit::Usage,
                )),
                Err(RuntimeError::Store(StoreError::NotFound { .. })) => {
                    let cfg = session_config(
                        SessionCfg {
                            id: id.clone(),
                            project,
                            ro_roots,
                            model: start_model?,
                            profile: profile_name,
                            compactor,
                            ask,
                        },
                        args,
                    );
                    let session = runtime
                        .start(cfg)
                        .await
                        .map_err(|error| errors::runtime(&error, &session_dir))?;
                    Ok(Opened {
                        runtime,
                        session,
                        id,
                        fresh: true,
                    })
                }
                Err(error) => Err(errors::runtime(&error, &session_dir)),
            }
        }
        (None, None) => {
            let id = RandomIds.session_id();
            let cfg = session_config(
                SessionCfg {
                    id: id.clone(),
                    project,
                    ro_roots,
                    model: start_model?,
                    profile: profile_name,
                    compactor,
                    ask,
                },
                args,
            );
            let session = runtime
                .start(cfg)
                .await
                .map_err(|error| errors::runtime(&error, &session_dir))?;
            Ok(Opened {
                runtime,
                session,
                id,
                fresh: true,
            })
        }
    }
}

/// 项目的 `.git` 能不能当只读根：是目录，真实路径在项目里面，又不是项目本身；不存在或是文件时用 `<项目真实路径>/.git`。
/// 链接到项目外或项目本身、悬空的链接都是 `None`。
pub fn git_ro_root(project: &Path) -> Option<PathBuf> {
    let real_project = agent_runtime::os::real_path(project).ok()?;
    let git = project.join(".git");
    match agent_runtime::os::real_path(&git) {
        Ok(real_git) => {
            if !agent_runtime::os::path_starts_with(&real_git, &real_project) {
                return None;
            }
            if real_git == real_project {
                return None;
            }
            Some(real_git)
        }
        Err(_) => match std::fs::symlink_metadata(&git) {
            Ok(meta) if meta.file_type().is_symlink() => None,
            Ok(_) => Some(real_project.join(".git")),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
                Some(real_project.join(".git"))
            }
            Err(_) => None,
        },
    }
}

/// 把一个候选目录放进只读根：取真实路径，不是目录或和前面重复就跳过。
fn add_ro_root(ro_roots: &mut Vec<PathBuf>, candidate: &Path) {
    let Ok(real) = agent_runtime::os::real_path(candidate) else {
        return;
    };
    if !real.is_dir() {
        return;
    }
    if !ro_roots.contains(&real) {
        ro_roots.push(real);
    }
}

/// 把项目里的一个条目放进只读根：是目录就用真实路径；不存在或者是文件时用 `<项目真实路径>/<名字>`，这样写文件的工具既建不出
/// 这个目录，也改不了这个文件。
fn add_project_ro_root(ro_roots: &mut Vec<PathBuf>, project: &Path, name: &str) {
    let Ok(real_project) = agent_runtime::os::real_path(project) else {
        return;
    };
    let candidate = project.join(name);
    let real = match agent_runtime::os::real_path(&candidate) {
        Ok(real) if real.is_dir() => real,
        Ok(_) => real_project.join(name),
        Err(_) => {
            if matches!(std::fs::symlink_metadata(&candidate), Ok(meta) if meta.file_type().is_symlink())
            {
                return;
            }
            real_project.join(name)
        }
    };
    if !ro_roots.contains(&real) {
        ro_roots.push(real);
    }
}

/// `session_config` 的入参（`11-cli.md#open` 第 12 步）。
struct SessionCfg {
    id: SessionId,
    project: PathBuf,
    ro_roots: Vec<PathBuf>,
    model: String,
    profile: String,
    compactor: String,
    ask: AskMode,
}

/// 新会话的 `SessionConfig`（`11-cli.md#open` 第 12 步）。
fn session_config(cfg: SessionCfg, args: &Args) -> SessionConfig {
    SessionConfig {
        id: Some(cfg.id),
        store: "jsonl".to_string(),
        root: cfg.project,
        ro_roots: cfg.ro_roots,
        names: Names {
            model: cfg.model,
            effort: None,
            env: "local".to_string(),
            compactor: cfg.compactor,
            tools: ["bash", "edit", "read", "write"]
                .iter()
                .map(|name| name.to_string())
                .collect(),
            extensions: ["instructions", "skills", "permissions", "mcp"]
                .iter()
                .map(|name| name.to_string())
                .collect(),
            profile: cfg.profile,
            role: None,
        },
        limits: Limits {
            max_steps: args.max_steps,
            max_cost_micros: args
                .max_cost
                .as_deref()
                .map(|cost| cost_micros(cost).expect("--max-cost was validated by args::parse")),
        },
        labels: Labels::new(),
        ask: cfg.ask,
    }
}
