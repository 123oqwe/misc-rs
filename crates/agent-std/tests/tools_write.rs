//! write 工具（STD4、D12、R14）：整份写、覆盖、目录、只读根和越界、取消
//! （`09-std-tools.md#write`）。

use std::path::PathBuf;
use std::sync::Arc;

use serde_json::json;

use agent_runtime::testkit::{tool_ctx, MemEnv, MemStore};
use agent_runtime::{
    Access, Block, CallInfo, CancelSource, Concurrency, EffectClass, Env, Json, Labels, PathAccess,
    Tool, ToolOutcome,
};
use agent_std::tools::write::WriteTool;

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

async fn read_file(env: &MemEnv, path: &str) -> Vec<u8> {
    let real = env
        .resolve(path, Access::Read)
        .expect("resolve the file to check");
    env.read(&real, None).await.expect("read the file to check")
}

#[test]
fn spec_and_inspect() {
    let tool = WriteTool::new("desc".into());
    let spec = tool.spec();
    let expected: Json = serde_json::from_str(
        r#"{"type":"object","properties":{"path":{"type":"string","description":"File to write, relative to the project root."},"content":{"type":"string","description":"The complete new content of the file."}},"required":["path","content"],"additionalProperties":false}"#,
    )
    .expect("the expected schema is JSON");
    assert_eq!(spec.name, "write");
    assert_eq!(spec.description, "desc");
    assert_eq!(spec.parameters, expected);
    assert_eq!(spec.annotations, None);
    assert_eq!(
        tool.inspect(&json!({"path": "src/new.rs", "content": "x"})),
        Ok(CallInfo {
            concurrency: Concurrency::Exclusive,
            effect: EffectClass::LocalWrite,
            paths: vec![PathAccess {
                path: "src/new.rs".to_string(),
                access: Access::Write,
            }],
            summary: "write src/new.rs".to_string(),
        })
    );
}

#[test]
fn inspect_errors() {
    let tool = WriteTool::new("desc".into());
    let cases: [(Json, &str); 3] = [
        (json!({"path": "a"}), "missing required argument: content"),
        (
            json!({"path": "a", "content": 5}),
            "content must be a string",
        ),
        (
            json!({"content": "x", "path": "a", "mode": 1}),
            "unknown argument: mode",
        ),
    ];
    for (args, expected) in cases {
        assert_eq!(tool.inspect(&args), Err(expected.to_string()));
    }
}

#[tokio::test]
async fn write_new() {
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let ctx = tool_ctx(env.clone(), store);
    let tool = WriteTool::new("desc".into());
    assert_eq!(
        tool.run(
            ctx,
            json!({"path": "src/new.rs", "content": "fn main() {}\n"})
        )
        .await,
        text_ok("Successfully wrote to src/new.rs")
    );
    assert_eq!(read_file(&env, "src/new.rs").await, b"fn main() {}\n");
}

#[tokio::test]
async fn overwrite() {
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let ctx = tool_ctx(env.clone(), store);
    env.insert_file("src/new.rs", b"old".to_vec());
    let tool = WriteTool::new("desc".into());
    assert_eq!(
        tool.run(ctx, json!({"path": "src/new.rs", "content": "x"}))
            .await,
        text_ok("Successfully wrote to src/new.rs")
    );
    assert_eq!(read_file(&env, "src/new.rs").await, b"x");
}

#[tokio::test]
async fn dir_target() {
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let ctx = tool_ctx(env.clone(), store);
    env.insert_file("src/a.rs", b"x".to_vec());
    let tool = WriteTool::new("desc".into());
    assert_eq!(
        tool.run(ctx, json!({"path": "src", "content": "x"})).await,
        text_error("not a regular file: src")
    );
    assert_eq!(read_file(&env, "src/a.rs").await, b"x");
}

#[tokio::test]
async fn ro_and_outside() {
    let env = Arc::new(MemEnv::with_ro_roots(
        PathBuf::from("/work"),
        vec![PathBuf::from("/ro")],
    ));
    let store = Arc::new(MemStore::new());
    let ctx = tool_ctx(env.clone(), store);
    let tool = WriteTool::new("desc".into());
    assert_eq!(
        tool.run(ctx.clone(), json!({"path": "/ro/x", "content": "x"}))
            .await,
        text_error("path is in a read-only root: /ro/x")
    );
    assert_eq!(
        tool.run(ctx, json!({"path": "../x", "content": "x"})).await,
        text_error("path is outside the allowed roots: ../x")
    );
}

#[tokio::test]
async fn cancelled() {
    let env = base_env();
    let store = Arc::new(MemStore::new());
    let mut ctx = tool_ctx(env.clone(), store);
    let source = CancelSource::new();
    source.cancel();
    ctx.cancel = source.token();
    let tool = WriteTool::new("desc".into());
    assert_eq!(
        tool.run(ctx, json!({"path": "a", "content": "x"})).await,
        text_error("cancelled")
    );
    let real = env.resolve("a", Access::Read).expect("resolve absent file");
    assert!(env.metadata(&real).await.is_err(), "a must not exist");
}
