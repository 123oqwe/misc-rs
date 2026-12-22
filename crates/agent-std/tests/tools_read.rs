//! read 工具（STD4、D1、G14）：偏移、行数、大文件、非普通文件、图片、`blob:<hash>`
//! （`09-std-tools.md#read`）。

use std::path::PathBuf;
use std::sync::Arc;

use serde_json::json;

use agent_runtime::testkit::{tool_ctx, MemEnv, MemStore};
use agent_runtime::{
    Access, BlobMeta, BlobRead, BlobRef, Block, CallInfo, CancelSource, Concurrency, EffectClass,
    Env, Event, EventBody, Json, Labels, Origin, PathAccess, SessionId, Store, Tool, ToolOutcome,
    LOG_VERSION,
};
use agent_std::tools::read::ReadTool;

const DEFAULT_LIMIT: u64 = 10_485_760;

fn sid() -> SessionId {
    SessionId("test-session".to_string())
}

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

fn base_store() -> Arc<MemStore> {
    Arc::new(MemStore::new())
}

#[test]
fn spec() {
    let tool = ReadTool::new("desc".to_string(), DEFAULT_LIMIT);
    let spec = tool.spec();
    let expected: Json = serde_json::from_str(
        r#"{"type":"object","properties":{"path":{"type":"string","description":"File to read, relative to the project root, or blob:<hash> for stored full output."},"offset":{"type":"integer","minimum":1,"maximum":4294967295,"description":"Line number to start from, counting from 1."},"limit":{"type":"integer","minimum":1,"maximum":4294967295,"description":"Maximum number of lines to return."}},"required":["path"],"additionalProperties":false}"#,
    )
    .expect("the expected schema is JSON");
    assert_eq!(spec.name, "read");
    assert_eq!(spec.description, "desc");
    assert_eq!(spec.parameters, expected);
    assert_eq!(spec.annotations, None);
}

#[test]
fn inspect_ok() {
    let tool = ReadTool::new("desc".to_string(), DEFAULT_LIMIT);
    assert_eq!(
        tool.inspect(&json!({"path": "src/a.rs"})),
        Ok(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: vec![PathAccess {
                path: "src/a.rs".to_string(),
                access: Access::Read,
            }],
            summary: "read src/a.rs".to_string(),
        })
    );
    assert_eq!(
        tool.inspect(&json!({"path": "blob:abc"})),
        Ok(CallInfo {
            concurrency: Concurrency::Shared,
            effect: EffectClass::ReadOnly,
            paths: Vec::new(),
            summary: "read blob:abc".to_string(),
        })
    );
}

#[test]
fn inspect_errors() {
    let tool = ReadTool::new("desc".to_string(), DEFAULT_LIMIT);
    let cases: [(Json, &str); 6] = [
        (json!([]), "arguments must be a JSON object"),
        (json!({}), "missing required argument: path"),
        (json!({"path": "a", "x": 1, "b": 2}), "unknown argument: b"),
        (json!({"path": 1}), "path must be a string"),
        (
            json!({"path": "a", "offset": 0}),
            "offset must be between 1 and 4294967295",
        ),
        (
            json!({"path": "a", "limit": 1.5}),
            "limit must be an integer",
        ),
    ];
    for (args, expected) in cases {
        assert_eq!(tool.inspect(&args), Err(expected.to_string()));
    }
}

#[tokio::test]
async fn whole_file() {
    let env = base_env();
    let store = base_store();
    let ctx = tool_ctx(env.clone(), store.clone());
    env.insert_file("a.txt", b"l1\nl2\nl3\nl4\nl5".to_vec());
    let tool = ReadTool::new("desc".to_string(), DEFAULT_LIMIT);
    assert_eq!(
        tool.run(ctx, json!({"path": "a.txt"})).await,
        text_ok("l1\nl2\nl3\nl4\nl5")
    );
}

#[tokio::test]
async fn offset_limit_table() {
    let env = base_env();
    let store = base_store();
    let ctx = tool_ctx(env.clone(), store.clone());
    env.insert_file("a.txt", b"l1\nl2\nl3\nl4\nl5".to_vec());
    let tool = ReadTool::new("desc".to_string(), DEFAULT_LIMIT);
    assert_eq!(
        tool.run(
            ctx.clone(),
            json!({"path": "a.txt", "offset": 2, "limit": 2})
        )
        .await,
        text_ok("l2\nl3\n\n[2 more lines in file. Use offset=4 to continue.]")
    );
    assert_eq!(
        tool.run(ctx.clone(), json!({"path": "a.txt", "offset": 5}))
            .await,
        text_ok("l5")
    );
    assert_eq!(
        tool.run(
            ctx.clone(),
            json!({"path": "a.txt", "offset": 4, "limit": 9})
        )
        .await,
        text_ok("l4\nl5")
    );
}

#[tokio::test]
async fn null_offset_and_limit_mean_not_given() {
    let env = base_env();
    let store = base_store();
    let ctx = tool_ctx(env.clone(), store);
    env.insert_file("a.txt", b"l1\nl2\nl3\nl4\nl5".to_vec());
    let tool = ReadTool::new("desc".to_string(), DEFAULT_LIMIT);
    assert_eq!(
        tool.inspect(&json!({"path": "a.txt", "offset": null, "limit": null})),
        tool.inspect(&json!({"path": "a.txt"}))
    );
    assert_eq!(
        tool.run(ctx, json!({"path": "a.txt", "offset": null, "limit": null}))
            .await,
        text_ok("l1\nl2\nl3\nl4\nl5")
    );
}

#[tokio::test]
async fn offset_beyond_end() {
    let env = base_env();
    let store = base_store();
    let ctx = tool_ctx(env.clone(), store.clone());
    env.insert_file("a.txt", b"l1\nl2\nl3\nl4\nl5".to_vec());
    let tool = ReadTool::new("desc".to_string(), DEFAULT_LIMIT);
    assert_eq!(
        tool.run(ctx, json!({"path": "a.txt", "offset": 6})).await,
        text_error("Offset 6 is beyond end of file (5 lines total)")
    );
}

#[tokio::test]
async fn too_large() {
    let env = base_env();
    let store = base_store();
    let ctx = tool_ctx(env.clone(), store.clone());
    env.insert_file("big.txt", b"12345".to_vec());
    let tool = ReadTool::new("d".to_string(), 4);
    assert_eq!(
        tool.run(ctx, json!({"path": "big.txt"})).await,
        text_error(
            "file is too large to read: big.txt is 5 bytes and the limit is 4 bytes; use bash to read part of it, for example with head, tail or sed -n"
        )
    );
}

#[tokio::test]
async fn missing_dir_outside() {
    let env = base_env();
    let store = base_store();
    let ctx = tool_ctx(env.clone(), store.clone());
    env.insert_file("src/a.rs", b"x".to_vec());
    let tool = ReadTool::new("desc".to_string(), DEFAULT_LIMIT);
    let missing = env
        .resolve("missing.txt", Access::Read)
        .expect("resolve missing.txt");
    assert_eq!(
        tool.run(ctx.clone(), json!({"path": "missing.txt"})).await,
        text_error(&format!("path not found: {}", missing.display()))
    );
    assert_eq!(
        tool.run(ctx.clone(), json!({"path": "src"})).await,
        text_error("not a regular file: src")
    );
    assert_eq!(
        tool.run(ctx.clone(), json!({"path": "../x"})).await,
        text_error("path is outside the allowed roots: ../x")
    );
}

const PNG_HEADER: [u8; 8] = [0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A];

#[tokio::test]
async fn image_png() {
    let env = base_env();
    let store = base_store();
    store.create(&sid()).await.expect("create the session");
    env.insert_file("img.png", PNG_HEADER.to_vec());
    let tool = ReadTool::new("desc".to_string(), DEFAULT_LIMIT);
    let ctx = tool_ctx(env.clone(), store.clone());
    let blob = BlobRef {
        hash: "4c4b6a3be1314ab86138bef4314dde022e600960d8689a2c8f8631802d20dab6".to_string(),
        len: 8,
        media_type: "image/png".to_string(),
    };
    assert_eq!(
        tool.run(ctx, json!({"path": "img.png"})).await,
        ToolOutcome::Ok {
            content: vec![
                Block::Text {
                    text: "Read image file [image/png]".to_string(),
                },
                Block::Image { blob: blob.clone() },
            ],
            labels: Labels::new(),
        }
    );
    assert_eq!(
        store.get_blob(&sid(), &blob, None).await,
        Ok(BlobRead::Bytes(PNG_HEADER.to_vec()))
    );
}

#[tokio::test]
async fn image_kinds() {
    let env = base_env();
    let store = base_store();
    store.create(&sid()).await.expect("create the session");
    let tool = ReadTool::new("desc".to_string(), DEFAULT_LIMIT);
    let cases: [(&str, Vec<u8>, &str); 3] = [
        ("img.jpg", vec![0xFF, 0xD8, 0xFF, 0xE0], "image/jpeg"),
        ("img.gif", b"GIF89a".to_vec(), "image/gif"),
        (
            "img.webp",
            [b"RIFF".as_slice(), &[0u8, 0, 0, 0], b"WEBP".as_slice()].concat(),
            "image/webp",
        ),
    ];
    for (name, bytes, media_type) in cases {
        env.insert_file(name, bytes.clone());
        let ctx = tool_ctx(env.clone(), store.clone());
        let content = match tool.run(ctx, json!({"path": name})).await {
            ToolOutcome::Ok { content, .. } => content,
            other => panic!("expected Ok for {name}, got {other:?}"),
        };
        assert_eq!(content.len(), 2, "two blocks for {name}");
        assert_eq!(
            content[0],
            Block::Text {
                text: format!("Read image file [{media_type}]"),
            },
            "media type text for {name}"
        );
        let Block::Image { blob } = &content[1] else {
            panic!("expected an image block for {name}");
        };
        assert_eq!(blob.media_type, media_type, "blob media_type for {name}");
        assert_eq!(blob.len, bytes.len() as u64, "blob len for {name}");
    }

    let wave = [b"RIFF".as_slice(), &[0u8, 0, 0, 0], b"WAVE".as_slice()].concat();
    env.insert_file("wave.bin", wave);
    let ctx = tool_ctx(env.clone(), store.clone());
    let content = match tool.run(ctx, json!({"path": "wave.bin"})).await {
        ToolOutcome::Ok { content, .. } => content,
        other => panic!("expected Ok for wave.bin, got {other:?}"),
    };
    assert_eq!(content.len(), 1, "one block for wave.bin");
    assert!(
        matches!(content[0], Block::Text { .. }),
        "wave.bin must be text, got {:?}",
        content[0]
    );
}

#[tokio::test]
async fn image_limits() {
    let env = base_env();
    env.insert_file("img.png", PNG_HEADER.to_vec());
    let tool = ReadTool::new("desc".to_string(), DEFAULT_LIMIT);

    let over_size = Arc::new(MemStore::with_blob_limits(4, 1000));
    over_size.create(&sid()).await.expect("create the session");
    let ctx = tool_ctx(env.clone(), over_size.clone());
    assert_eq!(
        tool.run(ctx, json!({"path": "img.png"})).await,
        text_error(
            "cannot store the image img.png: it is 8 bytes and one blob may be at most 4 bytes"
        )
    );

    let over_quota = Arc::new(MemStore::with_blob_limits(100, 4));
    over_quota.create(&sid()).await.expect("create the session");
    let ctx = tool_ctx(env.clone(), over_quota.clone());
    assert_eq!(
        tool.run(ctx, json!({"path": "img.png"})).await,
        text_error(
            "cannot store the image img.png: this session's blob storage is full (limit 4 bytes)"
        )
    );
}

#[tokio::test]
async fn blob_path() {
    let env = base_env();
    let store = base_store();
    store.create(&sid()).await.expect("create the session");
    let blob = store
        .put_blob(
            &sid(),
            b"line1\nline2\nline3\n",
            BlobMeta {
                media_type: "text/plain".to_string(),
            },
        )
        .await
        .expect("store the blob");
    assert_eq!(
        blob.hash,
        "66663af9c7aa341431a8ee2ff27b72abd06c9218f517bb6fef948e4803c19e03"
    );
    let event = Event {
        v: LOG_VERSION,
        seq: 1,
        at_ms: 1000,
        body: EventBody::Inbound {
            origin: Origin::User,
            content: vec![Block::Ref {
                blob: blob.clone(),
                preview: None,
            }],
            labels: Labels::new(),
            request_id: None,
        },
    };
    store
        .append(&sid(), 0, &[event])
        .await
        .expect("append the referencing event");
    let tool = ReadTool::new("desc".to_string(), DEFAULT_LIMIT);
    let ctx = tool_ctx(env.clone(), store.clone());
    assert_eq!(
        tool.run(
            ctx.clone(),
            json!({"path": format!("blob:{}", blob.hash), "offset": 2, "limit": 1})
        )
        .await,
        text_ok("line2\n\n[2 more lines in file. Use offset=3 to continue.]")
    );
    let absent = "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824";
    assert_eq!(
        tool.run(ctx.clone(), json!({"path": format!("blob:{absent}")}))
            .await,
        text_error(&format!("blob not found in this session: blob:{absent}"))
    );
    assert_eq!(
        tool.run(ctx.clone(), json!({"path": "blob:XYZ"})).await,
        text_error(
            "not a valid blob reference: blob:XYZ (expected blob: followed by 64 lowercase hexadecimal digits)"
        )
    );
}

#[tokio::test]
async fn cancelled() {
    let env = base_env();
    let store = base_store();
    let mut ctx = tool_ctx(env.clone(), store.clone());
    let source = CancelSource::new();
    source.cancel();
    ctx.cancel = source.token();
    let tool = ReadTool::new("desc".to_string(), DEFAULT_LIMIT);
    assert_eq!(
        tool.run(ctx, json!({"path": "a.txt"})).await,
        text_error("cancelled")
    );
}
