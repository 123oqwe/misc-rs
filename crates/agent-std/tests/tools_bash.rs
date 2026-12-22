//! bash 工具（STD4、R1、R16、G14）：参数、命令、输出转进度、超时和取消、退出码、采集标记
//! （`09-std-tools.md#bash`）。

use std::path::PathBuf;
use std::sync::Arc;

use serde_json::json;

use agent_runtime::testkit::{progress_sink, tool_ctx, ExecScript, MemEnv, MemStore};
use agent_runtime::{
    Block, CallInfo, CancelSource, Captured, Concurrency, EffectClass, EnvError, ExecCommand,
    ExecStatus, Json, Labels, OutputStream, Tool, ToolOutcome,
};
use agent_std::tools::bash::BashTool;

fn text_ok(text: &str) -> ToolOutcome {
    ToolOutcome::Ok {
        content: vec![Block::Text {
            text: text.to_string(),
        }],
        labels: Labels::new(),
    }
}

fn text_error(text: &str) -> ToolOutcome {
    ToolOutcome::Error {
        content: vec![Block::Text {
            text: text.to_string(),
        }],
    }
}

fn base_env() -> Arc<MemEnv> {
    Arc::new(MemEnv::new(PathBuf::from("/work")))
}

fn status(
    code: Option<i32>,
    timed_out: bool,
    cancelled: bool,
    head: &[u8],
    tail: &[u8],
    total_bytes: u64,
) -> ExecStatus {
    ExecStatus {
        code,
        timed_out,
        cancelled,
        output: Captured {
            head: head.to_vec(),
            tail: tail.to_vec(),
            total_bytes,
        },
    }
}

#[test]
fn spec_and_inspect() {
    let tool = BashTool::new("desc".into());
    let spec = tool.spec();
    let expected: Json = serde_json::from_str(
        r#"{"type":"object","properties":{"command":{"type":"string","description":"Command line to run in bash."},"timeout":{"type":"integer","minimum":1,"maximum":86400,"description":"Optional time limit in seconds. Default 600."}},"required":["command"],"additionalProperties":false}"#,
    )
    .expect("the expected schema is JSON");
    assert_eq!(spec.name, "bash");
    assert_eq!(spec.description, "desc");
    assert_eq!(spec.parameters, expected);
    assert_eq!(spec.annotations, None);
    assert_eq!(
        tool.inspect(&json!({"command": "echo hi"})),
        Ok(CallInfo {
            concurrency: Concurrency::Exclusive,
            effect: EffectClass::Exec,
            paths: Vec::new(),
            summary: "bash: echo hi".to_string(),
        })
    );
    let two_lines = tool
        .inspect(&json!({"command": "a\nb"}))
        .expect("two lines are valid");
    assert_eq!(two_lines.summary, "bash: a");
    let long = "x".repeat(250);
    let truncated = tool
        .inspect(&json!({"command": long}))
        .expect("a long command is valid");
    assert_eq!(truncated.summary, format!("bash: {}", "x".repeat(200)));
}

#[test]
fn inspect_errors() {
    let tool = BashTool::new("desc".into());
    assert_eq!(
        tool.inspect(&json!({})),
        Err("missing required argument: command".to_string())
    );
    assert_eq!(
        tool.inspect(&json!({"command": "x", "timeout": 0})),
        Err("timeout must be between 1 and 86400".to_string())
    );
    assert_eq!(
        tool.inspect(&json!({"command": "x", "timeout": "5"})),
        Err("timeout must be an integer".to_string())
    );
}

#[tokio::test]
async fn ok_output_and_spec() {
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let ctx = tool_ctx(env.clone(), store);
    env.push_script(ExecScript::Finish {
        segments: vec![(OutputStream::Stdout, b"hi\n".to_vec())],
        status: status(Some(0), false, false, b"hi\n", b"", 3),
    });
    let tool = BashTool::new("desc".into());
    let outcome = tool.run(ctx, json!({"command": "echo hi"})).await;
    assert_eq!(outcome, text_ok("hi\n"));
    let execs = env.take_execs();
    assert_eq!(execs.len(), 1);
    let spec = &execs[0];
    assert_eq!(
        spec.command,
        ExecCommand::Shell {
            command: "echo hi".to_string(),
        }
    );
    assert_eq!(spec.cwd, None);
    assert!(spec.pass_env.is_empty());
    assert_eq!(spec.timeout_ms, Some(600_000));
    assert!(spec.stdin.is_none());
    assert_eq!(env.remaining(), 0);
}

#[tokio::test]
async fn progress_forwarded() {
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let mut ctx = tool_ctx(env.clone(), store);
    let (sink, log) = progress_sink();
    ctx.progress = sink;
    env.push_script(ExecScript::Finish {
        segments: vec![
            (OutputStream::Stdout, b"a".to_vec()),
            (OutputStream::Stderr, b"b".to_vec()),
        ],
        status: status(Some(0), false, false, b"ab", b"", 2),
    });
    let tool = BashTool::new("desc".into());
    let outcome = tool.run(ctx, json!({"command": "x"})).await;
    let records = log.lock().expect("progress log is not poisoned").clone();
    assert_eq!(records, vec!["a".to_string(), "b".to_string()]);
    assert_eq!(outcome, text_ok("ab"));
    assert_eq!(env.remaining(), 0);
}

#[tokio::test]
async fn no_output() {
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let ctx = tool_ctx(env.clone(), store);
    env.push_exec(status(Some(0), false, false, b"", b"", 0));
    let tool = BashTool::new("desc".into());
    assert_eq!(
        tool.run(ctx, json!({"command": "true"})).await,
        text_ok("(no output)")
    );
    assert_eq!(env.remaining(), 0);
}

#[tokio::test]
async fn exit_code() {
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let ctx = tool_ctx(env.clone(), store);
    env.push_exec(status(Some(2), false, false, b"boom\n", b"", 5));
    let tool = BashTool::new("desc".into());
    assert_eq!(
        tool.run(ctx, json!({"command": "x"})).await,
        text_error("boom\n\n\nCommand exited with code 2")
    );
    assert_eq!(env.remaining(), 0);
}

#[tokio::test]
async fn capture_marker() {
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let ctx = tool_ctx(env.clone(), store);
    env.push_exec(status(Some(0), false, false, b"ab", b"yz", 10));
    env.push_exec(status(Some(0), false, false, b"ab", b"cd", 4));
    let tool = BashTool::new("desc".into());
    assert_eq!(
        tool.run(ctx.clone(), json!({"command": "x"})).await,
        text_ok("ab\n[output capture limit: 6 of 10 bytes omitted]\nyz")
    );
    assert_eq!(
        tool.run(ctx, json!({"command": "x"})).await,
        text_ok("abcd")
    );
    assert_eq!(env.remaining(), 0);
}

#[tokio::test]
async fn timeout() {
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let ctx = tool_ctx(env.clone(), store);
    env.push_exec(status(None, true, false, b"partial", b"", 7));
    let tool = BashTool::new("desc".into());
    assert_eq!(
        tool.run(ctx, json!({"command": "sleep 9", "timeout": 2}))
            .await,
        text_error("partial\n\nCommand timed out after 2 seconds")
    );
    let execs = env.take_execs();
    assert_eq!(execs.len(), 1);
    assert_eq!(execs[0].timeout_ms, Some(2000));
    assert_eq!(env.remaining(), 0);
}

#[tokio::test]
async fn timeout_default() {
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let ctx = tool_ctx(env.clone(), store);
    env.push_exec(status(None, true, false, b"", b"", 0));
    let tool = BashTool::new("desc".into());
    assert_eq!(
        tool.run(ctx, json!({"command": "sleep 9999"})).await,
        text_error("Command timed out after 600 seconds")
    );
    let execs = env.take_execs();
    assert_eq!(execs.len(), 1);
    assert_eq!(execs[0].timeout_ms, Some(600_000));
    assert_eq!(env.remaining(), 0);
}

#[tokio::test]
async fn null_timeout_means_not_given() {
    let tool = BashTool::new("desc".into());
    assert_eq!(
        tool.inspect(&json!({"command": "x", "timeout": null})),
        tool.inspect(&json!({"command": "x"}))
    );
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let ctx = tool_ctx(env.clone(), store);
    env.push_exec(status(Some(0), false, false, b"", b"", 0));
    assert_eq!(
        tool.run(ctx, json!({"command": "x", "timeout": null}))
            .await,
        text_ok("(no output)")
    );
    let execs = env.take_execs();
    assert_eq!(execs.len(), 1);
    let env_default = base_env();
    let store_default = Arc::new(MemStore::new());
    let ctx_default = tool_ctx(env_default.clone(), store_default);
    env_default.push_exec(status(Some(0), false, false, b"", b"", 0));
    assert_eq!(
        tool.run(ctx_default, json!({"command": "x"})).await,
        text_ok("(no output)")
    );
    let execs_default = env_default.take_execs();
    assert_eq!(execs_default.len(), 1);
    assert_eq!(execs[0].timeout_ms, execs_default[0].timeout_ms);
}

#[tokio::test]
async fn cancel() {
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let mut ctx = tool_ctx(env.clone(), store);
    let source = CancelSource::new();
    ctx.cancel = source.token();
    env.push_script(ExecScript::UntilCancelled {
        segments: Vec::new(),
        status: status(None, false, true, b"", b"", 0),
    });
    let tool = Arc::new(BashTool::new("desc".into()));
    let task = tokio::spawn(async move { tool.run(ctx, json!({"command": "x"})).await });
    tokio::task::yield_now().await;
    source.cancel();
    let outcome = task.await.expect("run finishes");
    assert_eq!(outcome, text_error("Command aborted"));
    assert_eq!(env.remaining(), 0);
}

#[tokio::test]
async fn killed_by_signal() {
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let ctx = tool_ctx(env.clone(), store);
    env.push_exec(status(None, false, false, b"", b"", 0));
    let tool = BashTool::new("desc".into());
    assert_eq!(
        tool.run(ctx, json!({"command": "x"})).await,
        text_error("Command was killed by a signal")
    );
    assert_eq!(env.remaining(), 0);
}

#[tokio::test]
async fn spawn_error() {
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let ctx = tool_ctx(env.clone(), store);
    env.push_exec_error(EnvError::Spawn {
        message: "x".to_string(),
    });
    let tool = BashTool::new("desc".into());
    assert_eq!(
        tool.run(ctx, json!({"command": "x"})).await,
        text_error("could not start a process: x")
    );
    assert_eq!(env.remaining(), 0);
}

#[tokio::test]
async fn pre_cancelled() {
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let mut ctx = tool_ctx(env.clone(), store);
    let source = CancelSource::new();
    source.cancel();
    ctx.cancel = source.token();
    let tool = BashTool::new("desc".into());
    assert_eq!(
        tool.run(ctx, json!({"command": "x"})).await,
        text_error("cancelled")
    );
    assert!(env.take_execs().is_empty());
}

#[tokio::test]
async fn split_multibyte_char_without_omission() {
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let ctx = tool_ctx(env.clone(), store);
    env.push_exec(status(Some(0), false, false, b"ab\xe4\xbd", b"\xa0cd", 7));
    let tool = BashTool::new("desc".into());
    assert_eq!(
        tool.run(ctx, json!({"command": "x"})).await,
        text_ok("ab你cd")
    );
    assert_eq!(env.remaining(), 0);
}
