//! register()：把 agent-std 的默认实现登记进名字表（06-registry-config.md#register）。

use std::path::Path;

use agent_runtime::{Registry, RegistryError, Source, Table};
use agent_std::config::{Config, ConfigFile};
use agent_std::register;

fn config() -> Config {
    Config {
        file: ConfigFile::default(),
        models: Table::new(),
        prompts: Table::new(),
        profiles: Table::new(),
        mcp: Table::new(),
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
        second,
        Err(RegistryError::Duplicate {
            name: "openai_compat".to_string()
        })
    );
}
