//! register()：把 agent-std 的默认实现登记进名字表（06-registry-config.md#register）。

use std::path::{Path, PathBuf};
use std::sync::Arc;

use agent_runtime::testkit::{assemble_ctx, MemEnv};
use agent_runtime::{Json, Registry, RegistryError, Source, Table};
use agent_std::config::skills::Skill;
use agent_std::config::{Config, ConfigFile};
use agent_std::register;

fn config() -> Config {
    Config {
        file: ConfigFile::default(),
        models: Table::new(),
        prompts: Table::new(),
        profiles: Table::new(),
        mcp: Table::new(),
        program_dir: None,
        skills: Table::new(),
        instructions: None,
        warnings: Vec::new(),
    }
}

#[test]
fn code_tables_names() {
    let mut reg = Registry::new();
    let cfg = config();
    let result = register(&mut reg, &cfg, Path::new("/s"));
    assert!(result.is_ok(), "register() returned {result:?}");
    assert_eq!(
        reg.providers.names(),
        vec!["anthropic".to_string(), "openai_compat".to_string()]
    );
    assert_eq!(
        reg.tools.names(),
        vec![
            "bash".to_string(),
            "edit".to_string(),
            "read".to_string(),
            "write".to_string()
        ]
    );
}

#[test]
fn ext_and_others_names() {
    let mut reg = Registry::new();
    let cfg = config();
    register(&mut reg, &cfg, Path::new("/s")).expect("register()");
    assert_eq!(
        reg.extensions.names(),
        vec![
            "instructions".to_string(),
            "mcp".to_string(),
            "permissions".to_string(),
            "skills".to_string()
        ]
    );
    assert_eq!(reg.envs.names(), vec!["local".to_string()]);
    assert_eq!(reg.stores.names(), vec!["jsonl".to_string()]);
    assert_eq!(
        reg.compactors.names(),
        vec!["none".to_string(), "summary".to_string()]
    );
}

#[test]
fn register_wires_tool_prompts() {
    let mut reg = Registry::new();
    let mut cfg = config();
    let source = Source::Code {
        package: "test".to_string(),
    };
    for (name, prompt) in [
        ("tools/read", "R"),
        ("tools/write", "W"),
        ("tools/edit", "E"),
        ("tools/bash", "B"),
    ] {
        cfg.prompts
            .add(name, prompt.to_string(), source.clone())
            .unwrap();
    }
    register(&mut reg, &cfg, Path::new("/s")).expect("register()");
    for (name, description) in [("read", "R"), ("write", "W"), ("edit", "E"), ("bash", "B")] {
        assert_eq!(
            reg.tools.get(name).unwrap().spec().description,
            description,
            "tool {name} description"
        );
    }
}

#[tokio::test]
async fn register_wires_instructions_and_skills() {
    let mut reg = Registry::new();
    let mut cfg = config();
    cfg.instructions = Some("Global rules.".to_string());
    cfg.skills
        .add(
            "x",
            Skill {
                name: "x".to_string(),
                description: "does x".to_string(),
                path: "/s/x/SKILL.md".to_string(),
            },
            Source::Code {
                package: "test".to_string(),
            },
        )
        .unwrap();
    register(&mut reg, &cfg, Path::new("/s")).expect("register()");
    let ctx = assemble_ctx(
        Arc::new(MemEnv::new(PathBuf::from("/work"))),
        Json::Null,
        Vec::new(),
    );
    let instructions = reg
        .extensions
        .get("instructions")
        .unwrap()
        .assemble(&ctx)
        .await
        .expect("instructions assemble");
    assert!(
        instructions
            .prompt
            .as_deref()
            .unwrap_or("")
            .contains("Global rules."),
        "unexpected instructions prompt: {:?}",
        instructions.prompt
    );
    let skills = reg
        .extensions
        .get("skills")
        .unwrap()
        .assemble(&ctx)
        .await
        .expect("skills assemble");
    assert!(
        skills
            .prompt
            .as_deref()
            .unwrap_or("")
            .contains("- x: does x (/s/x/SKILL.md)"),
        "unexpected skills prompt: {:?}",
        skills.prompt
    );
}

#[test]
fn source_is_code() {
    let mut reg = Registry::new();
    let cfg = config();
    register(&mut reg, &cfg, Path::new("/s")).expect("register()");
    let read = reg.tools.entry("read").expect("tools entry read");
    assert_eq!(
        read.source,
        Source::Code {
            package: "agent-std".to_string()
        }
    );
    let none = reg.compactors.entry("none").expect("compactors entry none");
    assert_eq!(
        none.source,
        Source::Code {
            package: "agent-std".to_string()
        }
    );
}

#[test]
fn twice_is_duplicate() {
    let mut reg = Registry::new();
    let cfg = config();
    register(&mut reg, &cfg, Path::new("/s")).expect("first register()");
    let second = register(&mut reg, &cfg, Path::new("/s"));
    assert_eq!(
        second.err(),
        Some(RegistryError::Duplicate {
            name: "openai_compat".to_string()
        })
    );
}

#[test]
fn factory_checks_names_with_real_config() {
    let mut reg = Registry::new();
    let cfg = config();
    register(&mut reg, &cfg, Path::new("/s")).expect("register()");
    for key in reg.tools.names() {
        let spec = reg.tools.get(&key).expect("tool entry").spec();
        assert_eq!(spec.name, key);
        assert!(
            !spec.name.is_empty()
                && spec.name.len() <= 64
                && spec
                    .name
                    .bytes()
                    .all(|b| b.is_ascii_alphanumeric() || b == b'_' || b == b'-'),
            "tool name {} does not match [a-zA-Z0-9_-]{{1,64}}",
            spec.name
        );
        assert_ne!(spec.name, "runtime");
        assert_ne!(spec.name, "kernel");
    }
}
