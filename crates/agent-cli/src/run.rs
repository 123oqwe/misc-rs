//! 接线（第 7 节、C1–C5）：`main.rs` 把 `doctor` 以外的命令都交给这里的 `main`。读环境、分派、打印报错都在这里；
//! 读配置和开会话在 `open.rs`，读更新在 `feed.rs`，两种对话方式在 `oneshot.rs`、`interactive.rs`。

use std::io::Write;
use std::path::PathBuf;
use std::sync::{Arc, Mutex};
use std::time::Duration;

use agent_runtime::{Diagnostics, ResumeCause, Status, SuspendKind, Table};
use agent_std::Shutdown;

use crate::args::{Args, Sub};
use crate::errors::{self, Failure};
use crate::exit::Exit;
use crate::feed::{Feed, Sink};
use crate::os_signals::StopSignals;
use crate::{interactive, oneshot, open, print};

/// 跑一次（第 7 节、C1–C5、`11-cli.md#modes-pick`）：建 tokio 运行时，在里面读环境、分派、打印报错；返回前关运行时。
pub fn main(args: Args) -> Exit {
    let runtime = match tokio::runtime::Builder::new_multi_thread()
        .enable_all()
        .build()
    {
        Ok(runtime) => runtime,
        Err(error) => {
            let _ = writeln!(
                std::io::stderr(),
                "openagent: cannot start the async runtime: {}",
                crate::one_line(&error.to_string())
            );
            return Exit::Usage;
        }
    };
    let exit = runtime.block_on(run(args));
    runtime.shutdown_timeout(Duration::from_millis(2000));
    exit
}

/// 接线（`11-cli.md#modes-pick` 第 2 到 8 步）。
async fn run(args: Args) -> Exit {
    // 读环境（`11-cli.md#open` 第 1 到 3 步）。
    let global = match agent_runtime::os::global_dir() {
        Ok(dir) => dir,
        Err(error) => return fail(Failure::new(error.message, Exit::Usage)),
    };
    let cwd = match std::env::current_dir() {
        Ok(dir) => dir,
        Err(error) => {
            return fail(Failure::new(
                format!("cannot read the current directory: {error}"),
                Exit::Usage,
            ))
        }
    };
    let project = match agent_runtime::os::real_path(&cwd) {
        Ok(dir) => dir,
        Err(error) => {
            return fail(Failure::new(
                format!("cannot read the current directory: {error}"),
                Exit::Usage,
            ))
        }
    };
    let home = std::env::home_dir();

    // 读配置（`11-cli.md#modes-pick` 第 3 步）。
    let loaded = match open::load(&global, &project, &cwd, home.as_deref(), &args) {
        Ok(loaded) => loaded,
        Err(failure) => return fail(failure),
    };
    let shutdown = loaded.shutdown.clone();
    let exit = run_loaded(loaded, &args, home).await;
    wait_shutdown(&shutdown).await;
    exit
}

/// 读完配置以后的部分（`11-cli.md#modes-pick` 第 3 到 8 步）；返回时 `Feed`、`Session`、`Runtime` 都已经丢掉。
async fn run_loaded(loaded: open::Loaded, args: &Args, home: Option<PathBuf>) -> Exit {
    for warning in &loaded.cfg.warnings {
        let _ = writeln!(
            std::io::stderr(),
            "openagent: warning: {}",
            crate::one_line(warning)
        );
    }

    // 诊断出口（`11-cli.md#modes-pick` 第 4 步）。
    let diagnostics: Option<Arc<dyn Diagnostics>> = if args.debug {
        Some(Arc::new(DebugDiagnostics {
            stderr: Mutex::new(std::io::stderr()),
        }))
    } else {
        None
    };

    // 选哪种（`11-cli.md#modes-pick` 第 5 步）。
    match &args.command {
        Some(Sub::List { table }) => return run_list(&loaded, table),
        Some(Sub::Sessions) => return run_sessions(loaded, diagnostics).await,
        _ => {}
    }

    let oneshot = args.prompt.is_some()
        || args.continue_
        || args.approve.is_some()
        || args.reject.is_some()
        || args.end;

    // 开会话（`11-cli.md#modes-pick` 第 6 步）。
    let opened = match open::session(loaded, args, home, diagnostics).await {
        Ok(opened) => opened,
        Err(failure) => return fail(failure),
    };
    if !args.json {
        let _ = writeln!(std::io::stderr(), "openagent: session {}", opened.id.0);
    }
    let sink = Sink {
        out: Box::new(std::io::stdout()),
        err: Box::new(std::io::stderr()),
        json: args.json,
    };
    let mut feed = match Feed::start(opened.session, sink, opened.fresh).await {
        Ok(feed) => feed,
        Err(failure) => return fail(failure),
    };

    if oneshot {
        return oneshot::run(feed, args, opened.fresh).await;
    }

    // 交互模式续预算（`11-cli.md#modes-pick` 第 7 步）。
    if !opened.fresh {
        if let Status::Suspended {
            reason: SuspendKind::Budget { .. },
        } = feed.status()
        {
            if let Some(limits) = oneshot::budget_limits(args, feed.limits()) {
                if let Err(failure) = feed.resume(ResumeCause::Budget { limits }).await {
                    return fail(failure);
                }
            }
        }
    }

    interactive::run(feed).await
}

/// 等 MCP 服务收尾，最多 5 秒；等的时候来了停止信号就不等了。
async fn wait_shutdown(shutdown: &Shutdown) {
    let limit = Duration::from_secs(5);
    match StopSignals::new() {
        Ok(mut signals) => {
            tokio::select! {
                _ = shutdown.wait(limit) => {}
                _ = signals.next() => {}
            }
        }
        Err(_) => shutdown.wait(limit).await,
    }
}

/// `openagent list <表>`（`11-cli.md#list`）。
fn run_list(loaded: &open::Loaded, table: &str) -> Exit {
    let text = match table {
        "providers" => print::list_table(&loaded.registry.providers),
        "tools" => print::list_table(&loaded.registry.tools),
        "extensions" => print::list_table(&loaded.registry.extensions),
        "envs" => print::list_table(&loaded.registry.envs),
        "stores" => print::list_table(&loaded.registry.stores),
        "compactors" => print::list_table(&loaded.registry.compactors),
        "models" => print::list_table(&loaded.cfg.models),
        "prompts" => print::list_table(&loaded.cfg.prompts),
        "profiles" => print::list_table(&loaded.cfg.profiles),
        "mcp" => print::list_table(&loaded.cfg.mcp),
        "skills" => print::list_table(&loaded.cfg.skills),
        "roles" | "commands" => print::list_table(&Table::<()>::new()),
        other => {
            let line = format!(
                "unknown table '{other}' (tables: commands, compactors, envs, extensions, mcp, models, profiles, prompts, providers, roles, skills, stores, tools)"
            );
            return fail(Failure::new(line, Exit::Usage));
        }
    };
    let _ = write!(std::io::stdout(), "{text}");
    Exit::Idle
}

/// `openagent sessions`（`11-cli.md#sessions`）。
async fn run_sessions(loaded: open::Loaded, diagnostics: Option<Arc<dyn Diagnostics>>) -> Exit {
    let session_dir = loaded.session_dir.clone();
    let runtime = open::runtime(loaded, diagnostics);
    let metas = match runtime.list("jsonl").await {
        Ok(metas) => metas,
        Err(error) => return fail(errors::runtime(&error, &session_dir)),
    };
    let metas: Vec<agent_runtime::SessionMeta> = metas
        .into_iter()
        .map(|mut meta| {
            meta.root = agent_runtime::os::display_path(std::path::Path::new(&meta.root));
            meta
        })
        .collect();
    let _ = write!(std::io::stdout(), "{}", print::sessions(&metas));
    Exit::Idle
}

/// 把一次失败写到 stderr，返回它的退出码（`11-cli.md#modes-pick` 第 8 步）。
fn fail(failure: Failure) -> Exit {
    failure.write(&mut std::io::stderr());
    failure.exit
}

/// `--debug` 的诊断出口（第 7 节）：锁住 stderr，每条诊断经 `one_line` 写一行；写失败不管。
struct DebugDiagnostics {
    stderr: Mutex<std::io::Stderr>,
}

impl Diagnostics for DebugDiagnostics {
    fn line(&self, text: &str) {
        if let Ok(mut stderr) = self.stderr.lock() {
            let _ = writeln!(stderr, "{}", crate::one_line(text));
        }
    }
}
