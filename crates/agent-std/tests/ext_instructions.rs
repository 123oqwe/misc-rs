//! instructions 扩展（STD5、G4）：说明文件只读两处，拼成系统提示词的一段（`10-std-extensions.md#instructions`）。

use std::path::PathBuf;
use std::sync::Arc;

use agent_runtime::testkit::{assemble_ctx, MemEnv};
use agent_runtime::{Assembly, Env, Extension, Json};
use agent_std::ext::instructions::Instructions;

async fn assemble(ext: &Instructions, env: Arc<dyn Env>) -> Assembly {
    ext.assemble(&assemble_ctx(env, Json::Null, Vec::new()))
        .await
        .expect("instructions assemble")
}

fn check(assembly: &Assembly, prompt: Option<&str>) {
    assert_eq!(assembly.prompt.as_deref(), prompt);
    assert!(assembly.tools.is_empty());
    assert!(!assembly.redacts);
}

#[tokio::test]
async fn global_only() {
    let env = MemEnv::new(PathBuf::from("/work"));
    let ext = Instructions::new(Some("Be brief.\n".to_string()));
    let assembly = assemble(&ext, Arc::new(env)).await;
    check(
        &assembly,
        Some("# Instructions from AGENTS.md\n\nBe brief."),
    );
}

#[tokio::test]
async fn global_and_project() {
    let env = MemEnv::new(PathBuf::from("/work"));
    env.insert_file("AGENTS.md", b"Use tabs.\n".to_vec());
    let ext = Instructions::new(Some("Be brief.\n".to_string()));
    let assembly = assemble(&ext, Arc::new(env)).await;
    check(
        &assembly,
        Some("# Instructions from AGENTS.md\n\nBe brief.\n\nUse tabs."),
    );
}

#[tokio::test]
async fn override_wins() {
    let env = MemEnv::new(PathBuf::from("/work"));
    env.insert_file("AGENTS.override.md", b"Override.\n".to_vec());
    env.insert_file("AGENTS.md", b"Use tabs.\n".to_vec());
    let ext = Instructions::new(None);
    let assembly = assemble(&ext, Arc::new(env)).await;
    check(
        &assembly,
        Some("# Instructions from AGENTS.md\n\nOverride."),
    );
}

#[tokio::test]
async fn blank_skipped_to_claude() {
    let env = MemEnv::new(PathBuf::from("/work"));
    env.insert_file("AGENTS.override.md", b"  \n".to_vec());
    env.insert_file("CLAUDE.md", b"Claude rules".to_vec());
    let ext = Instructions::new(None);
    let assembly = assemble(&ext, Arc::new(env)).await;
    check(
        &assembly,
        Some("# Instructions from AGENTS.md\n\nClaude rules"),
    );
}

#[tokio::test]
async fn no_import_expansion() {
    let env = MemEnv::new(PathBuf::from("/work"));
    env.insert_file("AGENTS.md", b"See @docs/rules.md".to_vec());
    env.insert_file("docs/rules.md", b"X".to_vec());
    let ext = Instructions::new(None);
    let assembly = assemble(&ext, Arc::new(env)).await;
    check(
        &assembly,
        Some("# Instructions from AGENTS.md\n\nSee @docs/rules.md"),
    );
}

#[tokio::test]
async fn nothing_found() {
    let env = MemEnv::new(PathBuf::from("/work"));
    let ext = Instructions::new(None);
    let assembly = assemble(&ext, Arc::new(env)).await;
    check(&assembly, None);
}

#[tokio::test]
async fn truncated_at_cap() {
    let env = MemEnv::new(PathBuf::from("/work"));
    env.insert_file("AGENTS.md", "a".repeat(40000).into_bytes());
    let ext = Instructions::new(None);
    let assembly = assemble(&ext, Arc::new(env)).await;
    let expected = format!(
        "# Instructions from AGENTS.md\n\n{}\n\n[instructions truncated at 32768 bytes]",
        "a".repeat(32768)
    );
    check(&assembly, Some(&expected));
}

#[tokio::test]
async fn agents_symlink_outside_root_skipped() {
    let env = MemEnv::new(PathBuf::from("/work"));
    env.insert_file("/outside/AGENTS.md", b"SECRET".to_vec());
    env.alias("AGENTS.md", "/outside/AGENTS.md");
    env.insert_file("CLAUDE.md", b"ok".to_vec());
    let ext = Instructions::new(None);
    let assembly = assemble(&ext, Arc::new(env)).await;
    check(&assembly, Some("# Instructions from AGENTS.md\n\nok"));
}

#[tokio::test]
async fn truncated_utf8_char_at_cap() {
    let env = MemEnv::new(PathBuf::from("/work"));
    let mut text = "a".repeat(32768);
    text.push('é');
    env.insert_file("AGENTS.md", text.into_bytes());
    let ext = Instructions::new(None);
    let assembly = assemble(&ext, Arc::new(env)).await;
    let expected = format!(
        "# Instructions from AGENTS.md\n\n{}\n\n[instructions truncated at 32768 bytes]",
        "a".repeat(32768)
    );
    check(&assembly, Some(&expected));
}

#[tokio::test]
async fn invalid_utf8_skipped_to_claude() {
    let env = MemEnv::new(PathBuf::from("/work"));
    env.insert_file("AGENTS.md", vec![0xFF, 0xFE, 0x41]);
    env.insert_file("CLAUDE.md", b"ok".to_vec());
    let ext = Instructions::new(None);
    let assembly = assemble(&ext, Arc::new(env)).await;
    check(&assembly, Some("# Instructions from AGENTS.md\n\nok"));
}

#[tokio::test]
async fn cut_at_char_boundary() {
    let env = MemEnv::new(PathBuf::from("/work"));
    let mut text = "a".repeat(32767);
    text.push('é');
    text.push('b');
    env.insert_file("AGENTS.md", text.into_bytes());
    let ext = Instructions::new(None);
    let assembly = assemble(&ext, Arc::new(env)).await;
    let expected = format!(
        "# Instructions from AGENTS.md\n\n{}\n\n[instructions truncated at 32768 bytes]",
        "a".repeat(32767)
    );
    check(&assembly, Some(&expected));
}
