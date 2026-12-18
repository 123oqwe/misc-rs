//! 本地 Env 的起进程（STD2、G11、D5、D12、G14）：找程序、环境变量白名单、边读边交输出并采集、超时、取消、记住当前目录。
//! 步骤见 spec `08-std-store-env.md#env-exec`。

use agent_runtime::{CancelToken, EnvError, ExecSpec, ExecStatus, OutputSink};

use super::local::LocalEnv;

/// 起一条命令并等它结束（4.1 `exec`）：`Shell` 命令用 `env.shell` 加 `-c` 起，`Program` 先 `os::find_program` 找到绝对
/// 路径；经 `os_spawn::spawn_tree` 起成一棵进程树，领头的进程一退出就整组杀掉；超时、取消也整组杀。
pub(crate) async fn exec(
    env: &LocalEnv,
    spec: ExecSpec,
    out: OutputSink,
    cancel: CancelToken,
) -> Result<ExecStatus, EnvError> {
    let _ = (env, spec, out, cancel);
    todo!()
}
