//! edit 工具（STD4、D12）：精确替换、唯一和不重叠、保留 CRLF 和 BOM、pi 的报错原文
//! （`09-std-tools.md#edit`）。

use std::path::PathBuf;
use std::sync::Arc;

use serde_json::json;

use agent_runtime::testkit::{tool_ctx, MemEnv, MemStore};
use agent_runtime::{
    Access, Block, CallInfo, CancelSource, Concurrency, EffectClass, Env, Json, Labels, PathAccess,
    Tool, ToolCtx, ToolOutcome,
};
use agent_std::tools::edit::EditTool;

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

fn base_ctx(env: Arc<MemEnv>) -> ToolCtx {
    let store = Arc::new(MemStore::new());
    tool_ctx(env, store)
}

async fn read_file(env: &MemEnv, path: &str) -> Vec<u8> {
    let real = env
        .resolve(path, Access::Read)
        .expect("resolve the file to check");
    env.read(&real, None).await.expect("read the file to check")
}

#[test]
fn spec_and_inspect() {
    let tool = EditTool::new("desc".into(), 10_485_760);
    let spec = tool.spec();
    let expected: Json = serde_json::from_str(
        r#"{"type":"object","properties":{"path":{"type":"string","description":"File to edit, relative to the project root."},"edits":{"type":"array","minItems":1,"description":"Replacements, each matched against the file as it was before this call.","items":{"type":"object","properties":{"oldText":{"type":"string","description":"Exact text to replace; it must appear exactly once."},"newText":{"type":"string","description":"Text to put in its place."}},"required":["oldText","newText"],"additionalProperties":false}}},"required":["path","edits"],"additionalProperties":false}"#,
    )
    .expect("the expected schema is JSON");
    assert_eq!(spec.name, "edit");
    assert_eq!(spec.description, "desc");
    assert_eq!(spec.parameters, expected);
    assert_eq!(spec.annotations, None);
    assert_eq!(
        tool.inspect(&json!({"path": "a.txt", "edits": [{"oldText": "a", "newText": "b"}]})),
        Ok(CallInfo {
            concurrency: Concurrency::Exclusive,
            effect: EffectClass::LocalWrite,
            paths: vec![PathAccess {
                path: "a.txt".to_string(),
                access: Access::Write,
            }],
            summary: "edit a.txt".to_string(),
        })
    );
}

#[test]
fn inspect_errors() {
    let tool = EditTool::new("desc".into(), 10_485_760);
    let cases: [(Json, &str); 6] = [
        (
            json!({"path": "a.txt", "edits": []}),
            "edits must contain at least one replacement",
        ),
        (
            json!({"path": "a.txt", "edits": "x"}),
            "edits must be an array",
        ),
        (
            json!({"path": "a.txt", "edits": [1]}),
            "edits[0] must be an object",
        ),
        (
            json!({"path": "a.txt", "edits": [{"oldText": "a"}]}),
            "missing required argument: edits[0].newText",
        ),
        (
            json!({"path": "a.txt", "edits": [{"oldText": "a", "newText": "b", "x": 1}]}),
            "unknown argument: edits[0].x",
        ),
        (
            json!({"path": "a.txt", "edits": [{"oldText": 1, "newText": "b"}]}),
            "edits[0].oldText must be a string",
        ),
    ];
    for (args, expected) in cases {
        assert_eq!(tool.inspect(&args), Err(expected.to_string()));
    }
}

#[tokio::test]
async fn simple_replace() {
    let env = base_env();
    let ctx = base_ctx(env.clone());
    env.insert_file("a.txt", b"one\ntwo\nthree\n".to_vec());
    let tool = EditTool::new("desc".into(), 10_485_760);
    assert_eq!(
        tool.run(
            ctx,
            json!({"path": "a.txt", "edits": [{"oldText": "two", "newText": "2"}]})
        )
        .await,
        text_ok("Successfully replaced 1 block(s) in a.txt.")
    );
    assert_eq!(read_file(&env, "a.txt").await, b"one\n2\nthree\n");
}

#[tokio::test]
async fn crlf_kept() {
    let env = base_env();
    let ctx = base_ctx(env.clone());
    env.insert_file("a.txt", b"a\r\nb\r\nc\r\n".to_vec());
    let tool = EditTool::new("desc".into(), 10_485_760);
    assert_eq!(
        tool.run(
            ctx,
            json!({"path": "a.txt", "edits": [{"oldText": "a\nb", "newText": "x\ny"}]})
        )
        .await,
        text_ok("Successfully replaced 1 block(s) in a.txt.")
    );
    assert_eq!(read_file(&env, "a.txt").await, b"x\r\ny\r\nc\r\n");
}

#[tokio::test]
async fn bom_kept() {
    let env = base_env();
    let ctx = base_ctx(env.clone());
    let mut bytes = vec![0xEF, 0xBB, 0xBF];
    bytes.extend_from_slice(b"hi\n");
    env.insert_file("a.txt", bytes);
    let tool = EditTool::new("desc".into(), 10_485_760);
    assert_eq!(
        tool.run(
            ctx,
            json!({"path": "a.txt", "edits": [{"oldText": "hi", "newText": "yo"}]})
        )
        .await,
        text_ok("Successfully replaced 1 block(s) in a.txt.")
    );
    let mut expected = vec![0xEF, 0xBB, 0xBF];
    expected.extend_from_slice(b"yo\n");
    assert_eq!(read_file(&env, "a.txt").await, expected);
}

#[tokio::test]
async fn duplicate() {
    let env = base_env();
    let ctx = base_ctx(env.clone());
    env.insert_file("a.txt", b"x x\ny\n".to_vec());
    let tool = EditTool::new("desc".into(), 10_485_760);
    assert_eq!(
        tool.run(
            ctx.clone(),
            json!({"path": "a.txt", "edits": [{"oldText": "x", "newText": "y"}]})
        )
        .await,
        text_error(
            "Found 2 occurrences of the text in a.txt. The text must be unique. Please provide more context to make it unique."
        )
    );
    assert_eq!(
        tool.run(
            ctx,
            json!({"path": "a.txt", "edits": [{"oldText": "y", "newText": "z"}, {"oldText": "x", "newText": "w"}]})
        )
        .await,
        text_error(
            "Found 2 occurrences of edits[1] in a.txt. Each oldText must be unique. Please provide more context to make it unique."
        )
    );
}

#[tokio::test]
async fn overlap_and_two_edits() {
    let env = base_env();
    let ctx = base_ctx(env.clone());
    env.insert_file("a.txt", b"abcdef".to_vec());
    let tool = EditTool::new("desc".into(), 10_485_760);
    assert_eq!(
        tool.run(
            ctx.clone(),
            json!({"path": "a.txt", "edits": [{"oldText": "abc", "newText": "1"}, {"oldText": "cde", "newText": "2"}]})
        )
        .await,
        text_error(
            "edits[0] and edits[1] overlap in a.txt. Merge them into one edit or target disjoint regions."
        )
    );
    assert_eq!(read_file(&env, "a.txt").await, b"abcdef");
    assert_eq!(
        tool.run(
            ctx,
            json!({"path": "a.txt", "edits": [{"oldText": "ab", "newText": "1"}, {"oldText": "ef", "newText": "2"}]})
        )
        .await,
        text_ok("Successfully replaced 2 block(s) in a.txt.")
    );
    assert_eq!(read_file(&env, "a.txt").await, b"1cd2");
}

#[tokio::test]
async fn not_found() {
    let env = base_env();
    let ctx = base_ctx(env.clone());
    env.insert_file("a.txt", b"abc".to_vec());
    let tool = EditTool::new("desc".into(), 10_485_760);
    assert_eq!(
        tool.run(
            ctx.clone(),
            json!({"path": "a.txt", "edits": [{"oldText": "zz", "newText": "y"}]})
        )
        .await,
        text_error(
            "Could not find the exact text in a.txt. The old text must match exactly including all whitespace and newlines."
        )
    );
    assert_eq!(
        tool.run(
            ctx,
            json!({"path": "a.txt", "edits": [{"oldText": "ab", "newText": "1"}, {"oldText": "zz", "newText": "2"}]})
        )
        .await,
        text_error(
            "Could not find edits[1] in a.txt. The oldText must match exactly including all whitespace and newlines."
        )
    );
}

#[tokio::test]
async fn no_change_and_empty() {
    let env = base_env();
    let ctx = base_ctx(env.clone());
    env.insert_file("a.txt", b"abc".to_vec());
    let tool = EditTool::new("desc".into(), 10_485_760);
    assert_eq!(
        tool.run(
            ctx.clone(),
            json!({"path": "a.txt", "edits": [{"oldText": "b", "newText": "b"}]})
        )
        .await,
        text_error(
            "No changes made to a.txt. The replacement produced identical content. This might indicate an issue with special characters or the text not existing as expected."
        )
    );
    assert_eq!(
        tool.run(
            ctx.clone(),
            json!({"path": "a.txt", "edits": [{"oldText": "", "newText": "x"}]})
        )
        .await,
        text_error("oldText must not be empty in a.txt.")
    );
    assert_eq!(
        tool.run(
            ctx,
            json!({"path": "a.txt", "edits": [{"oldText": "a", "newText": "a"}, {"oldText": "c", "newText": "c"}]})
        )
        .await,
        text_error("No changes made to a.txt. The replacements produced identical content.")
    );
}

#[tokio::test]
async fn bad_file() {
    let env = base_env();
    let ctx = base_ctx(env.clone());
    env.insert_file("a.bin", vec![0xFF, 0xFE, 0x00]);
    let tool = EditTool::new("desc".into(), 10_485_760);
    assert_eq!(
        tool.run(
            ctx.clone(),
            json!({"path": "a.bin", "edits": [{"oldText": "a", "newText": "b"}]})
        )
        .await,
        text_error("cannot edit a.bin: the file is not valid UTF-8")
    );
    let missing = env
        .resolve("missing.txt", Access::Write)
        .expect("resolve missing.txt");
    assert_eq!(
        tool.run(
            ctx,
            json!({"path": "missing.txt", "edits": [{"oldText": "a", "newText": "b"}]})
        )
        .await,
        text_error(&format!("path not found: {}", missing.display()))
    );
}

#[tokio::test]
async fn cancelled() {
    let env = base_env();
    let mut ctx = base_ctx(env.clone());
    let source = CancelSource::new();
    source.cancel();
    ctx.cancel = source.token();
    env.insert_file("a.txt", b"one".to_vec());
    let tool = EditTool::new("desc".into(), 10_485_760);
    assert_eq!(
        tool.run(
            ctx,
            json!({"path": "a.txt", "edits": [{"oldText": "one", "newText": "two"}]})
        )
        .await,
        text_error("cancelled")
    );
    assert_eq!(read_file(&env, "a.txt").await, b"one");
}

#[tokio::test]
async fn file_untouched_on_error() {
    let env = base_env();
    let ctx = base_ctx(env.clone());
    env.insert_file("a.txt", b"abc".to_vec());
    let tool = EditTool::new("desc".into(), 10_485_760);
    assert_eq!(
        tool.run(
            ctx,
            json!({"path": "a.txt", "edits": [{"oldText": "zz", "newText": "y"}]})
        )
        .await,
        text_error(
            "Could not find the exact text in a.txt. The old text must match exactly including all whitespace and newlines."
        )
    );
    assert_eq!(read_file(&env, "a.txt").await, b"abc");
}

#[tokio::test]
async fn file_over_limit_is_refused() {
    let env = base_env();
    let ctx = base_ctx(env.clone());
    let content = b"0123456789abcdefg".to_vec();
    assert_eq!(content.len(), 17);
    env.insert_file("a.txt", content.clone());
    let tool = EditTool::new("desc".into(), 16);
    assert_eq!(
        tool.run(
            ctx,
            json!({"path": "a.txt", "edits": [{"oldText": "a", "newText": "b"}]})
        )
        .await,
        text_error(
            "file is too large to edit: a.txt is 17 bytes and the limit is 16 bytes; use bash to change it, for example with sed"
        )
    );
    assert_eq!(read_file(&env, "a.txt").await, content);
}

#[tokio::test]
async fn file_at_limit_is_edited() {
    let env = base_env();
    let ctx = base_ctx(env.clone());
    env.insert_file("a.txt", b"0123456789abcdef".to_vec());
    let tool = EditTool::new("desc".into(), 16);
    assert_eq!(
        tool.run(
            ctx,
            json!({"path": "a.txt", "edits": [{"oldText": "abc", "newText": "XYZ"}]})
        )
        .await,
        text_ok("Successfully replaced 1 block(s) in a.txt.")
    );
    assert_eq!(read_file(&env, "a.txt").await, b"0123456789XYZdef");
}

/// 宽松匹配上时，成功那句后面多说的一句（`which` 是 `edits[<i>]`，多个用逗号隔开）。
fn loose_note(which: &str) -> String {
    format!(" {which} matched only after ignoring trailing whitespace and look-alike characters such as quotes, dashes and full-width forms.")
}

/// 把 `a.txt` 写成 `content`，用 `args`（不含 `path`）跑一次 edit，返回结果和跑完之后的文件内容。
async fn edit_once(content: &str, mut args: Json) -> (ToolOutcome, String) {
    let env = base_env();
    let ctx = base_ctx(env.clone());
    env.insert_file("a.txt", content.as_bytes().to_vec());
    args["path"] = json!("a.txt");
    let tool = EditTool::new("desc".into(), 10_485_760);
    let outcome = tool.run(ctx, args).await;
    let after = String::from_utf8(read_file(&env, "a.txt").await).expect("the file is UTF-8");
    (outcome, after)
}

#[tokio::test]
async fn loose_match_keeps_unchanged_characters() {
    assert_eq!(
        edit_once(
            "他说：“你好”，然后走了。\n",
            json!({"edits": [{"oldText": "他说:\"你好\",然后走了。", "newText": "他说:\"再见\",然后走了。"}]})
        )
        .await,
        (
            text_ok(&format!(
                "Successfully replaced 1 block(s) in a.txt.{}",
                loose_note("edits[0]")
            )),
            "他说：“再见”，然后走了。\n".to_string()
        )
    );
}

#[tokio::test]
async fn loose_match_ignores_trailing_whitespace() {
    let (outcome, after) = edit_once(
        "a  \nb\t\nc\n",
        json!({"edits": [{"oldText": "a\nb\nc", "newText": "a\nB\nc"}]}),
    )
    .await;
    assert_eq!(
        outcome,
        text_ok(&format!(
            "Successfully replaced 1 block(s) in a.txt.{}",
            loose_note("edits[0]")
        ))
    );
    assert_eq!(after, "a  \nB\t\nc\n");
}

#[tokio::test]
async fn loose_match_joins_lines_with_the_given_spaces() {
    let (_, after) = edit_once(
        "a \t\nb\n",
        json!({"edits": [{"oldText": "a  \nb", "newText": "a  b"}]}),
    )
    .await;
    assert_eq!(after, "a  b\n");
}

#[tokio::test]
async fn loose_match_expands_one_character_to_many() {
    let (_, after) = edit_once(
        "wait… the ﬁle\n",
        json!({"edits": [{"oldText": "wait... the file", "newText": "wait... the new file"}]}),
    )
    .await;
    assert_eq!(after, "wait… the new ﬁle\n");
    assert_eq!(
        edit_once(
            "a…b\n",
            json!({"edits": [{"oldText": "a...b", "newText": "a..b"}]})
        )
        .await
        .1,
        "a..b\n"
    );
}

#[tokio::test]
async fn loose_match_never_splits_a_character() {
    assert_eq!(
        edit_once(
            "a…b\n",
            json!({"edits": [{"oldText": "a..", "newText": "x"}]})
        )
        .await,
        (
            text_error(
                "Could not find the exact text in a.txt. The old text must match exactly including all whitespace and newlines."
            ),
            "a…b\n".to_string()
        )
    );
}

#[tokio::test]
async fn loose_match_counts_matches_next_to_a_split_character() {
    let (outcome, after) = edit_once(
        "a.…b\n",
        json!({"edits": [{"oldText": "...", "newText": "X"}]}),
    )
    .await;
    assert_eq!(
        outcome,
        text_ok(&format!(
            "Successfully replaced 1 block(s) in a.txt.{}",
            loose_note("edits[0]")
        ))
    );
    assert_eq!(after, "a.Xb\n");
    assert_eq!(
        edit_once(
            "a.…b\n…c\n",
            json!({"edits": [{"oldText": "...", "newText": "X"}]})
        )
        .await,
        (
            text_error(
                "Found 2 occurrences of the text in a.txt. The text must be unique. Please provide more context to make it unique."
            ),
            "a.…b\n…c\n".to_string()
        )
    );
}

#[tokio::test]
async fn loose_match_keeps_crlf() {
    let (_, after) = edit_once(
        "“a”\r\nb\r\n",
        json!({"edits": [{"oldText": "\"a\"\nb", "newText": "\"a\"\nc\nd"}]}),
    )
    .await;
    assert_eq!(after, "“a”\r\nc\r\nd\r\n");
}

#[tokio::test]
async fn exact_match_wins_over_loose() {
    assert_eq!(
        edit_once(
            "say “hi”\nsay \"hi\"\n",
            json!({"edits": [{"oldText": "say \"hi\"", "newText": "say \"yo\""}]})
        )
        .await,
        (
            text_ok("Successfully replaced 1 block(s) in a.txt."),
            "say “hi”\nsay \"yo\"\n".to_string()
        )
    );
}

#[tokio::test]
async fn loose_match_must_be_unique() {
    assert_eq!(
        edit_once(
            "“a”\n„a“\n",
            json!({"edits": [{"oldText": "\"a\"", "newText": "b"}]})
        )
        .await,
        (
            text_error(
                "Found 2 occurrences of the text in a.txt. The text must be unique. Please provide more context to make it unique."
            ),
            "“a”\n„a“\n".to_string()
        )
    );
}

#[tokio::test]
async fn loose_match_refuses_blank_text_and_other_indent() {
    let not_found = text_error(
        "Could not find the exact text in a.txt. The old text must match exactly including all whitespace and newlines.",
    );
    assert_eq!(
        edit_once(
            "a\n",
            json!({"edits": [{"oldText": "  \n", "newText": "x\n"}]})
        )
        .await,
        (not_found.clone(), "a\n".to_string())
    );
    assert_eq!(
        edit_once(
            "    a\n",
            json!({"edits": [{"oldText": "\ta", "newText": "\tb"}]})
        )
        .await,
        (not_found, "    a\n".to_string())
    );
}

#[tokio::test]
async fn loose_and_exact_edits_in_one_call() {
    assert_eq!(
        edit_once(
            "one\n“two”\nthree – four\n",
            json!({"edits": [
                {"oldText": "three - four", "newText": "three - 4"},
                {"oldText": "one", "newText": "1"},
                {"oldText": "\"two\"", "newText": "\"2\""}
            ]})
        )
        .await,
        (
            text_ok(&format!(
                "Successfully replaced 3 block(s) in a.txt.{}",
                loose_note("edits[0], edits[2]")
            )),
            "1\n“2”\nthree – 4\n".to_string()
        )
    );
    assert_eq!(
        edit_once(
            "“ab”\n",
            json!({"edits": [{"oldText": "\"ab", "newText": "x"}, {"oldText": "b\"", "newText": "y"}]})
        )
        .await,
        (
            text_error(
                "edits[0] and edits[1] overlap in a.txt. Merge them into one edit or target disjoint regions."
            ),
            "“ab”\n".to_string()
        )
    );
}

#[tokio::test]
async fn mixed_line_endings_kept() {
    let (outcome, after) = edit_once(
        "a\r\nb\nc\r\nd\n",
        json!({"edits": [{"oldText": "b", "newText": "1\n2"}, {"oldText": "c", "newText": "3\n4"}]}),
    )
    .await;
    assert_eq!(
        outcome,
        text_ok("Successfully replaced 2 block(s) in a.txt.")
    );
    assert_eq!(after, "a\r\n1\n2\n3\r\n4\r\nd\n");
    let (_, after) = edit_once(
        "a\rb\r",
        json!({"edits": [{"oldText": "b", "newText": "1\n2"}]}),
    )
    .await;
    assert_eq!(after, "a\r1\r2\r");
}

#[tokio::test]
async fn odd_argument_shapes_accepted() {
    let tool = EditTool::new("desc".into(), 10_485_760);
    for mut args in [
        json!({"edits": "[{\"oldText\":\"one\",\"newText\":\"1\"}]"}),
        json!({"edits": "{\"oldText\":\"one\",\"newText\":\"1\"}"}),
        json!({"edits": {"oldText": "one", "newText": "1"}}),
        json!({"oldText": "one", "newText": "1"}),
        json!({"edits": [], "oldText": "one", "newText": "1"}),
    ] {
        assert_eq!(
            edit_once("one\n", args.clone()).await,
            (
                text_ok("Successfully replaced 1 block(s) in a.txt."),
                "1\n".to_string()
            ),
            "{args}"
        );
        args["path"] = json!("../a.txt");
        let info = tool
            .inspect(&args)
            .expect("inspect accepts the same shapes");
        assert_eq!(info.effect, EffectClass::LocalWrite, "{args}");
        assert_eq!(
            info.paths,
            vec![PathAccess {
                path: "../a.txt".to_string(),
                access: Access::Write,
            }],
            "{args}"
        );
        let env = base_env();
        let refused = env
            .resolve("../a.txt", Access::Write)
            .expect_err("outside the project");
        assert_eq!(
            tool.run(base_ctx(env), args.clone()).await,
            text_error(&refused.to_string()),
            "{args}"
        );
    }
}

#[test]
fn argument_errors_after_repair() {
    let tool = EditTool::new("desc".into(), 10_485_760);
    let cases: [(Json, &str); 5] = [
        (
            json!({"path": "a.txt", "edits": "3"}),
            "edits must be an array",
        ),
        (
            json!({"path": "a.txt", "edits": "[]"}),
            "edits must contain at least one replacement",
        ),
        (
            json!({"path": "a.txt", "edits": {"oldText": "a"}}),
            "missing required argument: edits[0].newText",
        ),
        (
            json!({"path": "a.txt", "oldText": "a"}),
            "unknown argument: oldText",
        ),
        (
            json!({"path": "a.txt", "edits": "x", "oldText": "a", "newText": "b"}),
            "unknown argument: newText",
        ),
    ];
    for (args, expected) in cases {
        assert_eq!(tool.inspect(&args), Err(expected.to_string()), "{args}");
    }
}
