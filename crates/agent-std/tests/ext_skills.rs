//! skills 扩展（STD5、G5）：系统提示词里只列“名字 + 一句话 + 路径”（`10-std-extensions.md#skills`）。

use std::path::PathBuf;
use std::sync::Arc;

use agent_runtime::testkit::{assemble_ctx, MemEnv};
use agent_runtime::{Assembly, Env, Extension, Json, Source, Table};
use agent_std::config::skills::Skill;
use agent_std::ext::skills::Skills;

async fn assemble(ext: &Skills, env: Arc<dyn Env>) -> Assembly {
    ext.assemble(&assemble_ctx(env, Json::Null, Vec::new()))
        .await
        .expect("skills assemble")
}

fn check(assembly: &Assembly, prompt: Option<&str>) {
    assert_eq!(assembly.prompt.as_deref(), prompt);
    assert!(assembly.tools.is_empty());
    assert!(!assembly.redacts);
}

fn add(table: &mut Table<Skill>, skill: Skill) {
    let name = skill.name.clone();
    table
        .add(
            &name,
            skill,
            Source::Code {
                package: "test".to_string(),
            },
        )
        .unwrap();
}

#[tokio::test]
async fn empty_table() {
    let env = MemEnv::new(PathBuf::from("/work"));
    let ext = Skills::new(Table::new());
    let assembly = assemble(&ext, Arc::new(env)).await;
    check(&assembly, None);
}

#[test]
fn name() {
    let ext = Skills::new(Table::new());
    assert_eq!(ext.name(), "skills");
}

#[tokio::test]
async fn one_skill_full_text() {
    let env = MemEnv::new(PathBuf::from("/work"));
    let mut table = Table::new();
    add(
        &mut table,
        Skill {
            name: "pdf-tools".to_string(),
            description: "Extract text from PDFs.".to_string(),
            path: "/h/.agents/skills/pdf-tools/SKILL.md".to_string(),
        },
    );
    let ext = Skills::new(table);
    let assembly = assemble(&ext, Arc::new(env)).await;
    check(
        &assembly,
        Some(
            "# Skills\n\nA skill is a folder of instructions for one kind of task. When a task matches a skill's description, read its SKILL.md with the read tool before you start, and follow it. Paths inside a skill are relative to its folder.\n\n- pdf-tools: Extract text from PDFs. (/h/.agents/skills/pdf-tools/SKILL.md)",
        ),
    );
}

#[tokio::test]
async fn sorted_and_whitespace_folded() {
    let env = MemEnv::new(PathBuf::from("/work"));
    let mut table = Table::new();
    add(
        &mut table,
        Skill {
            name: "pdf-tools".to_string(),
            description: "Extract text from PDFs.".to_string(),
            path: "/h/.agents/skills/pdf-tools/SKILL.md".to_string(),
        },
    );
    add(
        &mut table,
        Skill {
            name: "deploy".to_string(),
            description: "Deploy the app.\nUse  with care.".to_string(),
            path: "/work/.open-agent/skills/deploy/SKILL.md".to_string(),
        },
    );
    let ext = Skills::new(table);
    let assembly = assemble(&ext, Arc::new(env)).await;
    let prompt = assembly.prompt.as_deref().expect("prompt");
    assert!(
        prompt.ends_with(
            "\n\n- deploy: Deploy the app. Use with care. (/work/.open-agent/skills/deploy/SKILL.md)\n- pdf-tools: Extract text from PDFs. (/h/.agents/skills/pdf-tools/SKILL.md)"
        ),
        "unexpected prompt: {prompt:?}"
    );
    assert!(assembly.tools.is_empty());
    assert!(!assembly.redacts);
}
