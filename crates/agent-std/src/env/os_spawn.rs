//! 本地执行环境起子进程的地方（STD2、D5）。归卡，骨架里是 `todo!()`。本包只有这个文件能写 `cfg`（X26）。
//!
//! - 找程序在 `local_exec`（它要接根目录、要用 shell 的路径），`spawn_tree` 收到的 `program` 已经是绝对路径。
//! - 用 `process-wrap` 把子进程放进一个新的进程组（Unix）或一个作业对象（Windows），取消、超时时结束整棵进程树（D5）。
//!   Unix 上给进程组发信号；Windows 没有温和的信号，直接结束整个作业对象。
//! - `process-wrap` 在 Unix 上“丢掉就杀”只杀直接的子进程，孙进程还活着：这里自己包一层（`ProcessTree`），任何路径（正常
//!   结束、取消、超时、所在的任务被中止）下都整组杀掉。
//! - shell 一退出，这条命令就算结束；组里（作业对象里）还活着的进程一并杀掉，只等领头的进程，不等整组退出。
//! - `process-wrap` 的类型按系统分，调用处要带 `cfg`，所以这些代码只写在这个文件里（X26）。

use std::ffi::OsString;
use std::path::Path;
use std::process::Stdio;

#[cfg(windows)]
use process_wrap::tokio::JobObject;
#[cfg(unix)]
use process_wrap::tokio::ProcessGroup;
use process_wrap::tokio::{ChildWrapper, CommandWrap};

/// 一棵进程树：领头的进程加它的进程组（Unix）或作业对象（Windows）（STD2、D5）。丢掉时整组杀掉。
pub struct ProcessTree {
    /// process-wrap 包过一层的子进程。
    child: Box<dyn ChildWrapper>,
}

impl ProcessTree {
    /// 取走领头进程的标准输入；已经取走过是 `None`。
    pub fn take_stdin(&mut self) -> Option<tokio::process::ChildStdin> {
        self.child.stdin().take()
    }

    /// 取走领头进程的标准输出；已经取走过是 `None`。
    pub fn take_stdout(&mut self) -> Option<tokio::process::ChildStdout> {
        self.child.stdout().take()
    }

    /// 取走领头进程的标准错误；已经取走过是 `None`。
    pub fn take_stderr(&mut self) -> Option<tokio::process::ChildStderr> {
        self.child.stderr().take()
    }

    /// 只等领头的进程；再调返回同一个结果。
    pub async fn wait_leader(&mut self) -> std::io::Result<std::process::ExitStatus> {
        self.child.inner_mut().wait().await
    }

    /// 不等：领头进程已经退出就给结果，否则 `None`。
    pub fn try_wait_leader(&mut self) -> std::io::Result<Option<std::process::ExitStatus>> {
        self.child.inner_mut().try_wait()
    }

    /// 整组杀掉，并同步等到领头进程被回收（最多约 2 秒）。
    pub fn kill_tree_and_wait(&mut self) {
        self.kill_tree();
        let child = self.child.inner_mut();
        for _ in 0..2000 {
            match child.try_wait() {
                Ok(Some(_)) => return,
                Ok(None) => std::thread::sleep(std::time::Duration::from_millis(1)),
                Err(_) => return,
            }
        }
    }

    /// 整组杀掉；组里已经没有进程或杀不了都不报错。
    pub fn kill_tree(&mut self) {
        let _ = self.child.start_kill();
    }
}

impl Drop for ProcessTree {
    /// 整组杀掉（`kill_tree`）：process-wrap 的 kill-on-drop 只杀直接的子进程，孙进程活着。
    fn drop(&mut self) {
        self.kill_tree()
    }
}

/// 起一棵进程树（STD2、D5）：`program` 已经是绝对路径（`local_exec` 找好）；`args` 原样交给它；工作目录是 `cwd`；环境变量只有
/// `env` 里的（调用方已经按 G11 的白名单挑好）；标准输入、输出、错误都是管道。
pub fn spawn_tree(
    program: &Path,
    args: &[String],
    cwd: &Path,
    env: &[(OsString, OsString)],
) -> std::io::Result<ProcessTree> {
    let mut command = CommandWrap::with_new(program, |c| {
        c.args(args)
            .current_dir(cwd)
            .env_clear()
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .kill_on_drop(true);
        for (key, value) in env {
            c.env(key, value);
        }
    });
    #[cfg(unix)]
    command.wrap(ProcessGroup::leader());
    #[cfg(windows)]
    command.wrap(JobObject);
    let child = command.spawn()?;
    Ok(ProcessTree { child })
}
