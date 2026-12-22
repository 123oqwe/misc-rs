//! `openagent doctor [--json]`（R0-5）：只查这台机器具不具备跑起来的条件，不联网、不花钱。
//!
//! 四项，按这个顺序，永远排在最前面：`version`、`home`（全局目录）、`sessions`（默认的会话目录）、`shell`；后面接
//! `doctor_config::checks()` 的结果（以后各 phase 的卡往那里加）。检查的清单是数据（`Check`），以后的检查往清单后面加。
//! - 文字输出：每项一行 `ok|warn|fail <名字>: <说明>`，打到 stdout。名字和说明里的控制字符和双向文本控制字符写成转义
//!   （`\n`、`\u{1b}`），所以每项正好一行。
//! - `--json`：只打一行 `{"v":1,"ok":<布尔>,"checks":[{"name":"..","status":"ok|warn|fail","detail":".."}]}`（JSON 自己
//!   转义控制字符，说明是原文）。
//! - 有一项是 `fail` 退出码 1，否则 0；`ok` 也按这个算（`warn` 不算失败）。`fail` 只留给装坏了、跑不起来的情况。
//!
//! 说明一律是固定英文；路径经 `os::display_path`；io 错误只写它的种类（`ErrorKind` 的英文），不写系统给的文字（那个随系统
//! 语言变）。和系统有关的事一律经 `agent_runtime::os`，这个文件里不写 `cfg`（X26）。

use std::ffi::OsString;
use std::fs::{File, OpenOptions, TryLockError};
use std::io::{self, Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, Command, ExitStatus, Stdio};
use std::sync::mpsc;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use agent_runtime::os;

use crate::args;
use crate::doctor_config;
use crate::exit::Exit;
use crate::is_unsafe_for_terminal;

/// 检查的名字：版本。
const CHECK_VERSION: &str = "version";

/// 检查的名字：全局目录。
const CHECK_HOME: &str = "home";

/// 检查的名字：默认的会话目录。
const CHECK_SESSIONS: &str = "sessions";

/// 检查的名字：shell。
const CHECK_SHELL: &str = "shell";

/// 全局目录下默认的会话目录的名字（第 17 节的目录）。
const SESSIONS_DIR: &str = "sessions";

/// 全局目录找不到时，`sessions` 这项的说明。
const SESSIONS_NOT_CHECKED: &str = "not checked because the global directory is unknown";

/// 同一个文件的第二个句柄拿到了已经被第一个句柄锁住的锁：同一个进程里的两个句柄之间锁不互斥（`warn`，见 `lock_twice`）。
const LOCKS_NOT_EXCLUSIVE: &str =
    "file locks in this directory are not exclusive between two handles of one process (common on network file systems); do not open the same session from two openagent processes";

/// 试 shell 时跑的命令。
const SHELL_PROBE: &str = "echo ok";

/// `SHELL_PROBE` 该打印的字（去掉首尾空白后比）。
const SHELL_PROBE_OUTPUT: &str = "ok";

/// shell 跑完 `SHELL_PROBE` 最多等多久：读输出和等退出共用这一个时限（超时的说明里的秒数也从这里取）。给 10 秒：
/// Windows 上 Git Bash 冷启动、杀毒软件同时在扫描时，可能要接近 5 秒。
const SHELL_TIMEOUT: Duration = Duration::from_secs(10);

/// 等 shell 时隔多久看一次。
const SHELL_POLL: Duration = Duration::from_millis(20);

/// 一项检查的结果。
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum CheckStatus {
    /// 没问题。
    Ok,
    /// 能跑，但有要注意的地方。
    Warn,
    /// 跑不起来；有一项是它，退出码就是 1。
    Fail,
}

impl CheckStatus {
    /// 输出里的写法：`ok`、`warn`、`fail`。
    pub fn as_str(self) -> &'static str {
        match self {
            CheckStatus::Ok => "ok",
            CheckStatus::Warn => "warn",
            CheckStatus::Fail => "fail",
        }
    }
}

/// 一项检查：名字、结果、说明（固定英文）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Check {
    /// 名字，例如 `home`。
    pub name: String,
    /// 结果。
    pub status: CheckStatus,
    /// 说明。
    pub detail: String,
}

impl Check {
    /// 造一项。
    pub fn new(name: &str, status: CheckStatus, detail: impl Into<String>) -> Check {
        Check {
            name: name.to_string(),
            status,
            detail: detail.into(),
        }
    }
}

/// 跑 `doctor`：做全部检查，打印，有 `fail` 返回 `Exit::Usage`（1），否则 `Exit::Idle`（0）。
pub fn run(json: bool) -> Exit {
    let checks = all_checks();
    let text = if json {
        json_line(&checks)
    } else {
        text_lines(&checks)
    };
    let _ = io::stdout().lock().write_all(text.as_bytes());
    if all_ok(&checks) {
        Exit::Idle
    } else {
        Exit::Usage
    }
}

/// 全部检查，按顺序。
fn all_checks() -> Vec<Check> {
    let global = os::global_dir();
    let mut checks = vec![
        version_check(),
        home_check(&global),
        sessions_check(&global),
        shell_check(),
    ];
    checks.extend(doctor_config::checks());
    checks
}

/// 没有一项是 `fail`。
fn all_ok(checks: &[Check]) -> bool {
    checks.iter().all(|check| check.status != CheckStatus::Fail)
}

/// 文字输出：每项一行，名字和说明里的 `is_unsafe_for_terminal` 字符写成转义（`one_line`）。
fn text_lines(checks: &[Check]) -> String {
    checks
        .iter()
        .map(|check| {
            format!(
                "{} {}: {}\n",
                check.status.as_str(),
                one_line(&check.name),
                one_line(&check.detail)
            )
        })
        .collect()
}

/// 控制字符（`char::is_control`：U+0000–U+001F、U+007F–U+009F）和双向文本控制字符（U+061C、U+200E、U+200F、
/// U+202A–U+202E、U+2066–U+2069）写成 Rust 的转义（`\n`、`\t`、`\u{1b}`），别的原样。
/// 例如 `OPEN_AGENT_HOME` 里带换行时，路径在说明里还是一行，插不进一行假的结果。
fn one_line(text: &str) -> String {
    let mut line = String::with_capacity(text.len());
    for c in text.chars() {
        if is_unsafe_for_terminal(c) {
            line.extend(c.escape_default());
        } else {
            line.push(c);
        }
    }
    line
}

/// `--json` 的那一行。键的顺序照固定的写法：`v`、`ok`、`checks`；每项 `name`、`status`、`detail`。
fn json_line(checks: &[Check]) -> String {
    let items: Vec<String> = checks
        .iter()
        .map(|check| {
            format!(
                "{{\"name\":{},\"status\":{},\"detail\":{}}}",
                json_text(&check.name),
                json_text(check.status.as_str()),
                json_text(&check.detail)
            )
        })
        .collect();
    format!(
        "{{\"v\":1,\"ok\":{},\"checks\":[{}]}}\n",
        all_ok(checks),
        items.join(",")
    )
}

/// 一段文字写成 JSON 字符串（带引号、转义）。
fn json_text(text: &str) -> String {
    serde_json::Value::from(text).to_string()
}

/// io 出错时的说明：`<做什么> <路径>: <错误的种类>`。
fn io_detail(action: &str, path: &Path, error: &io::Error) -> String {
    format!("{action} {}: {}", os::display_path(path), error.kind())
}

/// 探针文件的名字：带进程号和当前时间的纳秒数，几个 `doctor` 同时跑（包括不同容器里进程号相同、又挂了同一个目录的）
/// 撞名的机会极小；`.` 开头，不会被当成会话（G12 的编号以字母或数字开头）。
fn probe_name(extension: &str) -> String {
    let nanos = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_or(0, |since| since.as_nanos());
    format!(".doctor-probe-{}-{nanos}.{extension}", std::process::id())
}

/// `version`：版本那一行，总是 `ok`。
fn version_check() -> Check {
    Check::new(CHECK_VERSION, CheckStatus::Ok, args::version_text())
}

/// `home`：全局目录找得到；没有就建（G16）；在里面建一个探针文件再删掉；最后看它是不是只有自己能进（`private_check`）。
fn home_check(global: &Result<PathBuf, os::OsError>) -> Check {
    let dir = match global {
        Ok(dir) => dir,
        Err(error) => return Check::new(CHECK_HOME, CheckStatus::Fail, error.message.as_str()),
    };
    match probe_write(dir) {
        Ok(()) => private_check(
            CHECK_HOME,
            dir,
            format!("{} is writable", os::display_path(dir)),
        ),
        Err(detail) => Check::new(CHECK_HOME, CheckStatus::Fail, detail),
    }
}

/// 建目录，写一个探针文件，再删掉；写失败也删（文件可能已经建出来了），说明取先出的那个错。
fn probe_write(dir: &Path) -> Result<(), String> {
    os::create_private_dir(dir).map_err(|error| io_detail("cannot create", dir, &error))?;
    let probe = dir.join(probe_name("tmp"));
    let written = std::fs::write(&probe, b"probe\n")
        .map_err(|error| io_detail("cannot write", &probe, &error));
    let removed =
        std::fs::remove_file(&probe).map_err(|error| io_detail("cannot delete", &probe, &error));
    written.and(removed)
}

/// 目录已经能用以后，看它是不是只有自己能进（`os::dir_private_problem`，G16）：是就 `ok`，说明是 `ok_detail`；别的用户
/// 能进是 `warn`（能跑，但会话别人看得到；Unix 上已有的目录 `create_private_dir` 不改）；读不了它的属性是 `fail`。
/// Windows 上总是 `ok`（见 `os::dir_private_problem`）。
fn private_check(name: &str, dir: &Path, ok_detail: String) -> Check {
    match os::dir_private_problem(dir) {
        Ok(None) => Check::new(name, CheckStatus::Ok, ok_detail),
        Ok(Some(problem)) => Check::new(
            name,
            CheckStatus::Warn,
            format!("{}: {problem}", os::display_path(dir)),
        ),
        Err(error) => Check::new(
            name,
            CheckStatus::Fail,
            io_detail("cannot read the permissions of", dir, &error),
        ),
    }
}

/// `sessions`：默认的会话目录 `<全局目录>/sessions`；没有就建（G16）；在里面建一个探针锁文件，用两个句柄试锁，删掉（D2）；
/// 最后看它是不是只有自己能进（`private_check`）。一项只有一个结果：探测出错是 `fail`；锁不互斥是 `warn`
/// （`LOCKS_NOT_EXCLUSIVE`），排在“别的用户能进”的 `warn` 前面，两个都有时只报锁的这一句（读不了目录属性的 `fail`
/// 照旧优先）；都没有才是 `ok`。
fn sessions_check(global: &Result<PathBuf, os::OsError>) -> Check {
    let dir = match global {
        Ok(global) => global.join(SESSIONS_DIR),
        Err(_) => return Check::new(CHECK_SESSIONS, CheckStatus::Warn, SESSIONS_NOT_CHECKED),
    };
    let ok_detail = format!("{} is writable and can be locked", os::display_path(&dir));
    match probe_lock(&dir) {
        Ok(true) => private_check(CHECK_SESSIONS, &dir, ok_detail),
        Ok(false) => match private_check(CHECK_SESSIONS, &dir, ok_detail) {
            failed if failed.status == CheckStatus::Fail => failed,
            _ => Check::new(
                CHECK_SESSIONS,
                CheckStatus::Warn,
                format!("{}: {LOCKS_NOT_EXCLUSIVE}", os::display_path(&dir)),
            ),
        },
        Err(detail) => Check::new(CHECK_SESSIONS, CheckStatus::Fail, detail),
    }
}

/// 建目录，建一个探针锁文件，试锁（`lock_twice`），再删掉；不管试锁哪一步出错都删，说明取先出的那个错。成功时带回
/// `lock_twice` 的结果（两个句柄之间锁互不互斥）。
fn probe_lock(dir: &Path) -> Result<bool, String> {
    os::create_private_dir(dir).map_err(|error| io_detail("cannot create", dir, &error))?;
    let probe = dir.join(probe_name("lock"));
    let locked = lock_twice(&probe);
    let removed =
        std::fs::remove_file(&probe).map_err(|error| io_detail("cannot delete", &probe, &error));
    locked.and_then(|exclusive| removed.map(|()| exclusive))
}

/// 第一个句柄 `try_lock` 上排他锁；再开第二个句柄试 `try_lock`：报锁着（`WouldBlock`）是 `Ok(true)`，也拿到了锁是
/// `Ok(false)`。本机文件系统上，同一个进程的两个句柄之间锁也互斥（Unix 的 flock 按打开的文件算，Windows 的 LockFileEx
/// 按句柄算）。第二个也拿到了锁只给 `warn`，不是 `fail`：同一个进程里探测，分不出锁完全不起作用还是按进程算（一些网络
/// 文件系统是后一种，两个进程之间照样互斥）；单个 `openagent` 照常能用，`doctor` 的退出码只回答装坏了没有。锁文件打不开、
/// 第一把锁上不了、第二个句柄试锁出错、解锁出错，都是 `Err`（`fail`）。返回前两个句柄都关掉。
fn lock_twice(probe: &Path) -> Result<bool, String> {
    let first = open_lock_file(probe, "cannot create")?;
    match first.try_lock() {
        Ok(()) => {}
        Err(TryLockError::WouldBlock) => {
            return Err(format!(
                "{} is locked by another process",
                os::display_path(probe)
            ));
        }
        Err(TryLockError::Error(error)) => return Err(io_detail("cannot lock", probe, &error)),
    }
    let exclusive = match open_lock_file(probe, "cannot open")?.try_lock() {
        Err(TryLockError::WouldBlock) => Ok(true),
        Ok(()) => Ok(false),
        Err(TryLockError::Error(error)) => Err(io_detail("cannot lock", probe, &error)),
    };
    let unlocked = first
        .unlock()
        .map_err(|error| io_detail("cannot unlock", probe, &error));
    exclusive.and_then(|exclusive| unlocked.map(|()| exclusive))
}

/// 用读写方式打开探针锁文件（没有就建）：Windows 上只用追加方式打开的文件上不了锁，会话存储的锁文件也必须这样打开（D2）。
/// 打不开时说明以 `action` 开头。
fn open_lock_file(probe: &Path, action: &str) -> Result<File, String> {
    OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(probe)
        .map_err(|error| io_detail(action, probe, &error))
}

/// `shell`：找得到 shell（`os::find_shell`，配置了 `[env.local] shell` 就只找它，取自 `doctor_config::configured_shell`），
/// 跑一次 `<shell> -c "echo ok"`，`SHELL_TIMEOUT`（10 秒）内以 0 退出且打印 `ok`。找不到是 `fail`：配置了的说明是
/// `os::CONFIGURED_SHELL_NOT_FOUND`，没配置的是 `os::no_shell_message()`。
fn shell_check() -> Check {
    let configured = doctor_config::configured_shell();
    let Some(shell) = os::find_shell(configured.as_deref()) else {
        let detail = match configured {
            Some(_) => os::CONFIGURED_SHELL_NOT_FOUND,
            None => os::no_shell_message(),
        };
        return Check::new(CHECK_SHELL, CheckStatus::Fail, detail);
    };
    match probe_shell(&shell) {
        Ok(()) => Check::new(CHECK_SHELL, CheckStatus::Ok, os::display_path(&shell)),
        Err(detail) => Check::new(CHECK_SHELL, CheckStatus::Fail, detail),
    }
}

/// 跑 `<shell> -c "echo ok"`：起不来、超时、退出码不是 0、没打印 `ok`，各给一句说明。
///
/// 环境变量只给 `os::env_allowed` 放行的那些（和真正的会话一样）。stdout 在另一个线程里读，读和等退出共用同一个时限
/// （`SHELL_TIMEOUT`），所以不会挂住：shell 退出了、它起的别的进程还拿着管道时，读不完也按超时算，读线程留着不管
/// （`doctor` 马上就退出）。超时会杀掉 shell；已知限制：只杀它自己，Windows 上 Git 的 `bin\bash.exe` 只是个外壳，里面
/// 真正的 bash 会活到 `echo ok` 跑完。
fn probe_shell(shell: &Path) -> Result<(), String> {
    let shown = os::display_path(shell);
    let timed_out = || {
        format!(
            "{shown} did not finish `{SHELL_PROBE}` within {} seconds",
            SHELL_TIMEOUT.as_secs()
        )
    };
    let deadline = Instant::now() + SHELL_TIMEOUT;
    let mut child = Command::new(shell)
        .args(["-c", SHELL_PROBE])
        .env_clear()
        .envs(allowed_env())
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::null())
        .spawn()
        .map_err(|error| io_detail("cannot start", shell, &error))?;
    let (sender, receiver) = mpsc::channel();
    let stdout = child.stdout.take();
    let reader = std::thread::Builder::new().spawn(move || {
        let mut output = Vec::new();
        let read = match stdout {
            Some(mut stdout) => stdout.read_to_end(&mut output).map(|_| output),
            None => Ok(output),
        };
        let _ = sender.send(read);
    });
    if let Err(error) = reader {
        stop(&mut child);
        return Err(io_detail("cannot read the output of", shell, &error));
    }
    let status = wait_until(&mut child, deadline).map_err(|reason| match reason {
        WaitFail::TimedOut => timed_out(),
        WaitFail::Io(error) => io_detail("cannot wait for", shell, &error),
    })?;
    let output = match receiver.recv_timeout(deadline.saturating_duration_since(Instant::now())) {
        Ok(Ok(output)) => output,
        Ok(Err(error)) => return Err(io_detail("cannot read the output of", shell, &error)),
        // 到点了还没读完。另一种错误是读线程没发结果就结束了，`read_to_end` 不会 panic，碰不上。
        Err(_) => return Err(timed_out()),
    };
    if !status.success() {
        let code = status.code().map_or_else(
            || "no exit code".to_string(),
            |code| format!("exit code {code}"),
        );
        return Err(format!("{shown} failed to run `{SHELL_PROBE}` ({code})"));
    }
    if String::from_utf8_lossy(&output).trim() != SHELL_PROBE_OUTPUT {
        return Err(format!(
            "{shown} did not print `{SHELL_PROBE_OUTPUT}` for `{SHELL_PROBE}`"
        ));
    }
    Ok(())
}

/// 本进程的环境变量里能传给子进程的那些（`os::env_allowed`，没有额外放行的）；名字不是 UTF-8 的不传。
fn allowed_env() -> Vec<(OsString, OsString)> {
    std::env::vars_os()
        .filter(|(name, _)| name.to_str().is_some_and(|name| os::env_allowed(name, &[])))
        .collect()
}

/// 等子进程时没等到的原因。
enum WaitFail {
    /// 到点了还没退出（已经杀掉）。
    TimedOut,
    /// 查不了它的状态（已经杀掉）。
    Io(io::Error),
}

/// 每隔 `SHELL_POLL` 看一次子进程退出没有，最多等到 `deadline`；没等到就杀掉它、收掉它。
fn wait_until(child: &mut Child, deadline: Instant) -> Result<ExitStatus, WaitFail> {
    loop {
        match child.try_wait() {
            Ok(Some(status)) => return Ok(status),
            Ok(None) if Instant::now() < deadline => std::thread::sleep(SHELL_POLL),
            Ok(None) => {
                stop(child);
                return Err(WaitFail::TimedOut);
            }
            Err(error) => {
                stop(child);
                return Err(WaitFail::Io(error));
            }
        }
    }
}

/// 杀掉子进程并收掉它；出错不管（它可能已经退出了）。
fn stop(child: &mut Child) {
    let _ = child.kill();
    let _ = child.wait();
}
