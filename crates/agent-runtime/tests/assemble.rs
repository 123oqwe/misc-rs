use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::Arc;

use agent_runtime::testkit::{
    assemble, Assembled, FakeInspect, FakeTool, FixtureExt, FixturePlan, MemEnv,
};
use agent_runtime::{
    AssembleCtx, Assembly, Env, Event, EventBody, ExtError, Extension, Json, Labels, Limits, Names,
    RuntimeError, SessionId, Source, Table, Tool,
};
use async_trait::async_trait;

fn names(tools: &[&str], extensions: &[&str]) -> Names {
    Names {
        model: "m".to_string(),
        effort: None,
        env: "local".to_string(),
        compactor: "none".to_string(),
        tools: tools.iter().map(|t| t.to_string()).collect(),
        extensions: extensions.iter().map(|e| e.to_string()).collect(),
        profile: "default".to_string(),
        role: None,
    }
}

fn fake_tool(name: &str) -> Arc<dyn Tool> {
    Arc::new(FakeTool::new(
        name,
        Json::Null,
        FakeInspect::Error("unused".to_string()),
        Vec::new(),
    ))
}

fn prompt_table(system: Option<&str>) -> Table<String> {
    let mut table = Table::new();
    if let Some(text) = system {
        table
            .add(
                "system",
                text.to_string(),
                Source::Code {
                    package: "t".to_string(),
                },
            )
            .unwrap();
    }
    table
}

fn env() -> Arc<dyn Env> {
    Arc::new(MemEnv::new(PathBuf::from("/w")))
}

fn session() -> SessionId {
    SessionId("s1".to_string())
}

fn custom(seq: u64, owner: &str, kind: &str) -> Event {
    Event {
        v: 1,
        seq,
        at_ms: 0,
        body: EventBody::Custom {
            owner: owner.to_string(),
            kind: kind.to_string(),
            data: Json::Null,
        },
    }
}

fn started(seq: u64) -> Event {
    Event {
        v: 1,
        seq,
        at_ms: 0,
        body: EventBody::SessionStarted {
            session: session(),
            root: "/w".to_string(),
            names: Names::default(),
            limits: Limits::default(),
            labels: Labels::new(),
        },
    }
}

async fn run(
    registry: &agent_runtime::Registry,
    prompts: &Table<String>,
    ext_config: &BTreeMap<String, Json>,
    names: &Names,
    ro_roots: &[PathBuf],
    log: &[Event],
) -> Result<Assembled, RuntimeError> {
    assemble(
        registry,
        prompts,
        ext_config,
        &session(),
        names,
        env(),
        ro_roots,
        log,
    )
    .await
}

#[tokio::test]
async fn table_tools_and_prompt() {
    let mut registry = agent_runtime::Registry::new();
    registry
        .tools
        .add(
            "read",
            fake_tool("read"),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
    let prompts = prompt_table(Some("You are X.\n"));
    let n = names(&["read"], &[]);
    let out = run(&registry, &prompts, &BTreeMap::new(), &n, &[], &[])
        .await
        .unwrap();
    assert_eq!(
        out.system,
        "You are X.\n\n# Tools\n\n- read: fake tool read"
    );
    assert_eq!(
        out.tools.keys().cloned().collect::<Vec<_>>(),
        vec!["read".to_string()]
    );
    assert_eq!(out.owners.get("read").map(String::as_str), Some("read"));
    assert!(!out.redacts);
}

#[tokio::test]
async fn unknown_names() {
    let mut registry = agent_runtime::Registry::new();
    registry
        .tools
        .add(
            "read",
            fake_tool("read"),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
    let prompts = prompt_table(Some("S"));
    let got = run(
        &registry,
        &prompts,
        &BTreeMap::new(),
        &names(&["nope"], &[]),
        &[],
        &[],
    )
    .await;
    assert!(matches!(
        got,
        Err(RuntimeError::UnknownName { table, name })
            if table == "tools" && name == "nope"
    ));
    let got = run(
        &registry,
        &prompts,
        &BTreeMap::new(),
        &names(&[], &["nope"]),
        &[],
        &[],
    )
    .await;
    assert!(matches!(
        got,
        Err(RuntimeError::UnknownName { table, name })
            if table == "extensions" && name == "nope"
    ));
    let empty_prompts = prompt_table(None);
    let got = run(
        &registry,
        &empty_prompts,
        &BTreeMap::new(),
        &names(&[], &[]),
        &[],
        &[],
    )
    .await;
    assert!(matches!(
        got,
        Err(RuntimeError::UnknownName { table, name })
            if table == "prompts" && name == "system"
    ));
}

#[tokio::test]
async fn extension_parts() {
    let mut registry = agent_runtime::Registry::new();
    registry
        .tools
        .add(
            "read",
            fake_tool("read"),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
    let ext = Arc::new(FixtureExt::new(
        "e1",
        FixturePlan {
            assembly: Assembly {
                tools: vec![fake_tool("grep")],
                prompt: Some("Use grep.\n\n".to_string()),
                redacts: true,
                ..Assembly::default()
            },
            ..FixturePlan::default()
        },
    ));
    registry
        .extensions
        .add(
            "e1",
            ext.clone(),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
    let prompts = prompt_table(Some("SYS"));
    let mut config = BTreeMap::new();
    config.insert("e1".to_string(), serde_json::json!({"timeout_ms": 5}));
    let got = run(
        &registry,
        &prompts,
        &config,
        &names(&["read"], &["e1"]),
        &[],
        &[],
    )
    .await
    .unwrap();
    assert_eq!(
        got.system,
        "SYS\n\nUse grep.\n\n# Tools\n\n- grep: fake tool grep\n- read: fake tool read"
    );
    assert_eq!(got.owners.get("grep").map(String::as_str), Some("e1"));
    assert_eq!(got.owners.get("read").map(String::as_str), Some("read"));
    assert!(got.redacts);
    assert_eq!(
        ext.assembled()[0].config,
        serde_json::json!({"timeout_ms": 5})
    );
}

#[tokio::test]
async fn extensions_in_listed_order() {
    let mut registry = agent_runtime::Registry::new();
    let e1 = Arc::new(FixtureExt::new("e1", FixturePlan::default()));
    let e2 = Arc::new(FixtureExt::new("e2", FixturePlan::default()));
    for (name, ext) in [("e1", e1.clone()), ("e2", e2.clone())] {
        registry
            .extensions
            .add(
                name,
                ext,
                Source::Code {
                    package: "t".to_string(),
                },
            )
            .unwrap();
    }
    let got = run(
        &registry,
        &prompt_table(Some("SYS")),
        &BTreeMap::new(),
        &names(&[], &["e2", "e1"]),
        &[],
        &[],
    )
    .await
    .unwrap();
    let order: Vec<String> = got
        .extensions
        .iter()
        .map(|ext| ext.name().to_string())
        .collect();
    assert_eq!(order, vec!["e2".to_string(), "e1".to_string()]);
}

#[tokio::test]
async fn own_events_and_null_config() {
    let mut registry = agent_runtime::Registry::new();
    let ext = Arc::new(FixtureExt::new("e1", FixturePlan::default()));
    registry
        .extensions
        .add(
            "e1",
            ext.clone(),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
    let log = vec![
        started(1),
        custom(2, "e1", "k"),
        custom(3, "e2", "k"),
        custom(4, "e1", "k2"),
    ];
    let got = run(
        &registry,
        &prompt_table(Some("S")),
        &BTreeMap::new(),
        &names(&[], &["e1"]),
        &[],
        &log,
    )
    .await;
    assert!(got.is_ok());
    let ctx = &ext.assembled()[0];
    let seqs: Vec<u64> = ctx.own_events.iter().map(|e| e.seq).collect();
    assert_eq!(seqs, vec![2, 4]);
    assert_eq!(ctx.config, Json::Null);
}

#[tokio::test]
async fn bad_extension_names() {
    let mut registry = agent_runtime::Registry::new();
    registry
        .extensions
        .add(
            "runtime",
            Arc::new(FixtureExt::new("runtime", FixturePlan::default())),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
    let got = run(
        &registry,
        &prompt_table(Some("S")),
        &BTreeMap::new(),
        &names(&[], &["runtime"]),
        &[],
        &[],
    )
    .await;
    assert!(matches!(
        got,
        Err(RuntimeError::Assemble { name, message })
            if name == "runtime" && message == "extension name is reserved"
    ));
    let mut registry = agent_runtime::Registry::new();
    registry
        .extensions
        .add(
            "e1",
            Arc::new(FixtureExt::new("e1", FixturePlan::default())),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
    let got = run(
        &registry,
        &prompt_table(Some("S")),
        &BTreeMap::new(),
        &names(&[], &["e1", "e1"]),
        &[],
        &[],
    )
    .await;
    assert!(matches!(
        got,
        Err(RuntimeError::Assemble { name, message })
            if name == "e1" && message == "extension is listed twice"
    ));
    let mut registry = agent_runtime::Registry::new();
    registry
        .extensions
        .add(
            "e3",
            Arc::new(FixtureExt::new("other", FixturePlan::default())),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
    let got = run(
        &registry,
        &prompt_table(Some("S")),
        &BTreeMap::new(),
        &names(&[], &["e3"]),
        &[],
        &[],
    )
    .await;
    assert!(matches!(
        got,
        Err(RuntimeError::Assemble { name, message })
            if name == "e3" && message == "the extension reports a different name: other"
    ));
}

#[tokio::test]
async fn tool_name_taken() {
    let mut registry = agent_runtime::Registry::new();
    registry
        .tools
        .add(
            "read",
            fake_tool("read"),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
    registry
        .extensions
        .add(
            "e1",
            Arc::new(FixtureExt::new(
                "e1",
                FixturePlan {
                    assembly: Assembly {
                        tools: vec![fake_tool("read")],
                        prompt: None,
                        redacts: false,
                        ..Assembly::default()
                    },
                    ..FixturePlan::default()
                },
            )),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
    let got = run(
        &registry,
        &prompt_table(Some("S")),
        &BTreeMap::new(),
        &names(&["read"], &["e1"]),
        &[],
        &[],
    )
    .await;
    assert!(matches!(
        got,
        Err(RuntimeError::Assemble { name, message })
            if name == "e1" && message == "tool name is already taken: read"
    ));
}

#[async_trait]
impl Extension for BadExt {
    fn name(&self) -> &str {
        "bad"
    }

    async fn assemble(&self, _ctx: &AssembleCtx) -> Result<Assembly, ExtError> {
        Err(ExtError {
            message: "no config".to_string(),
        })
    }
}

#[async_trait]
impl Extension for BoomExt {
    fn name(&self) -> &str {
        "boom"
    }

    async fn assemble(&self, _ctx: &AssembleCtx) -> Result<Assembly, ExtError> {
        panic!("x");
    }
}

struct BadExt;
struct BoomExt;

#[tokio::test]
async fn assemble_err_and_panic() {
    let mut registry = agent_runtime::Registry::new();
    registry
        .extensions
        .add(
            "bad",
            Arc::new(BadExt),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
    let got = run(
        &registry,
        &prompt_table(Some("S")),
        &BTreeMap::new(),
        &names(&[], &["bad"]),
        &[],
        &[],
    )
    .await;
    assert!(matches!(
        got,
        Err(RuntimeError::Assemble { name, message })
            if name == "bad" && message == "no config"
    ));
    let mut registry = agent_runtime::Registry::new();
    registry
        .extensions
        .add(
            "boom",
            Arc::new(BoomExt),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
    let got = run(
        &registry,
        &prompt_table(Some("S")),
        &BTreeMap::new(),
        &names(&[], &["boom"]),
        &[],
        &[],
    )
    .await;
    assert!(matches!(
        got,
        Err(RuntimeError::Assemble { name, message })
            if name == "boom" && message == "the extension panicked: x"
    ));
}

#[tokio::test]
async fn empty_parts_and_first_line() {
    let registry = agent_runtime::Registry::new();
    let got = run(
        &registry,
        &prompt_table(Some("")),
        &BTreeMap::new(),
        &names(&[], &[]),
        &[],
        &[],
    )
    .await
    .unwrap();
    assert_eq!(got.system, "");

    struct DescTool {
        name: String,
        description: String,
    }

    #[async_trait]
    impl Tool for DescTool {
        fn spec(&self) -> agent_runtime::ToolSpec {
            agent_runtime::ToolSpec {
                name: self.name.clone(),
                description: self.description.clone(),
                parameters: Json::Null,
                annotations: None,
            }
        }

        fn inspect(&self, _args: &Json) -> Result<agent_runtime::CallInfo, String> {
            Err("unused".to_string())
        }

        async fn run(
            &self,
            _ctx: agent_runtime::ToolCtx,
            _args: Json,
        ) -> agent_runtime::ToolOutcome {
            agent_runtime::ToolOutcome::Ok {
                content: Vec::new(),
                labels: Labels::new(),
            }
        }
    }

    let mut registry = agent_runtime::Registry::new();
    registry
        .tools
        .add(
            "t",
            Arc::new(DescTool {
                name: "t".to_string(),
                description: "Line one\nLine two".to_string(),
            }),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
    registry
        .tools
        .add(
            "u",
            Arc::new(DescTool {
                name: "u".to_string(),
                description: "\n".to_string(),
            }),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
    let got = run(
        &registry,
        &prompt_table(Some("S")),
        &BTreeMap::new(),
        &names(&["t", "u"], &[]),
        &[],
        &[],
    )
    .await
    .unwrap();
    assert_eq!(got.system, "S\n\n# Tools\n\n- t: Line one\n- u");
}

async fn build_with_roots(ro_roots: &[PathBuf]) -> Vec<PathBuf> {
    let mut registry = agent_runtime::Registry::new();
    let ext = Arc::new(FixtureExt::new("e1", FixturePlan::default()));
    registry
        .extensions
        .add(
            "e1",
            ext.clone(),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
    let got = run(
        &registry,
        &prompt_table(Some("SYS")),
        &BTreeMap::new(),
        &names(&[], &["e1"]),
        ro_roots,
        &[],
    )
    .await;
    assert!(got.is_ok());
    ext.assembled()[0].ro_roots.clone()
}

#[tokio::test]
async fn ro_roots_reach_extensions() {
    let a = PathBuf::from("/ro/b");
    let b = PathBuf::from("/ro/a");
    let roots = build_with_roots(&[a.clone(), b.clone()]).await;
    assert_eq!(roots, vec![a, b]);
    let empty = build_with_roots(&[]).await;
    assert!(empty.is_empty());
}

fn add_tool(registry: &mut agent_runtime::Registry, key: &str, name: &str) {
    registry
        .tools
        .add(
            key,
            fake_tool(name),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
}

fn add_extension(registry: &mut agent_runtime::Registry, name: &str, tools: Vec<Arc<dyn Tool>>) {
    registry
        .extensions
        .add(
            name,
            Arc::new(FixtureExt::new(
                name,
                FixturePlan {
                    assembly: Assembly {
                        tools,
                        ..Assembly::default()
                    },
                    ..FixturePlan::default()
                },
            )),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
}

#[tokio::test]
async fn static_tools_same_name() {
    let mut registry = agent_runtime::Registry::new();
    add_tool(&mut registry, "a", "x");
    add_tool(&mut registry, "b", "x");
    let got = run(
        &registry,
        &prompt_table(Some("S")),
        &BTreeMap::new(),
        &names(&["a", "b"], &[]),
        &[],
        &[],
    )
    .await;
    assert_eq!(
        got.err(),
        Some(RuntimeError::Assemble {
            name: "a".to_string(),
            message: "tool a reports a different name: x".to_string(),
        })
    );
}

#[tokio::test]
async fn static_key_differs_from_name() {
    let mut registry = agent_runtime::Registry::new();
    add_tool(&mut registry, "a", "b");
    let got = run(
        &registry,
        &prompt_table(Some("S")),
        &BTreeMap::new(),
        &names(&["a"], &[]),
        &[],
        &[],
    )
    .await;
    assert_eq!(
        got.err(),
        Some(RuntimeError::Assemble {
            name: "a".to_string(),
            message: "tool a reports a different name: b".to_string(),
        })
    );
}

#[tokio::test]
async fn static_reserved_and_invalid_names() {
    for name in ["runtime".to_string(), "kernel".to_string()] {
        let mut registry = agent_runtime::Registry::new();
        add_tool(&mut registry, &name, &name);
        let got = run(
            &registry,
            &prompt_table(Some("S")),
            &BTreeMap::new(),
            &names(&[name.as_str()], &[]),
            &[],
            &[],
        )
        .await;
        assert_eq!(
            got.err(),
            Some(RuntimeError::Assemble {
                name: name.clone(),
                message: format!("tool name is reserved: {name}"),
            })
        );
    }
    for name in [
        "has.dot".to_string(),
        "has space".to_string(),
        String::new(),
        "x".repeat(65),
        "读".to_string(),
    ] {
        let mut registry = agent_runtime::Registry::new();
        add_tool(&mut registry, &name, &name);
        let got = run(
            &registry,
            &prompt_table(Some("S")),
            &BTreeMap::new(),
            &names(&[name.as_str()], &[]),
            &[],
            &[],
        )
        .await;
        assert_eq!(
            got.err(),
            Some(RuntimeError::Assemble {
                name: name.clone(),
                message: format!("tool name is not valid: {name}"),
            })
        );
    }
    for name in ["x".repeat(64), "a-b_c9".to_string()] {
        let mut registry = agent_runtime::Registry::new();
        add_tool(&mut registry, &name, &name);
        let got = run(
            &registry,
            &prompt_table(Some("S")),
            &BTreeMap::new(),
            &names(&[name.as_str()], &[]),
            &[],
            &[],
        )
        .await;
        assert!(got.is_ok(), "valid name {name} should assemble");
    }
}

#[tokio::test]
async fn extension_tool_checked_the_same() {
    let mut registry = agent_runtime::Registry::new();
    add_extension(&mut registry, "e1", vec![fake_tool("runtime")]);
    let got = run(
        &registry,
        &prompt_table(Some("S")),
        &BTreeMap::new(),
        &names(&[], &["e1"]),
        &[],
        &[],
    )
    .await;
    assert_eq!(
        got.err(),
        Some(RuntimeError::Assemble {
            name: "e1".to_string(),
            message: "tool name is reserved: runtime".to_string(),
        })
    );
    let mut registry = agent_runtime::Registry::new();
    add_extension(&mut registry, "e1", vec![fake_tool("has.dot")]);
    let got = run(
        &registry,
        &prompt_table(Some("S")),
        &BTreeMap::new(),
        &names(&[], &["e1"]),
        &[],
        &[],
    )
    .await;
    assert_eq!(
        got.err(),
        Some(RuntimeError::Assemble {
            name: "e1".to_string(),
            message: "tool name is not valid: has.dot".to_string(),
        })
    );
}

#[tokio::test]
async fn failed_assembly_leaves_nothing() {
    let mut registry = agent_runtime::Registry::new();
    add_tool(&mut registry, "a", "x");
    add_tool(&mut registry, "b", "x");
    add_tool(&mut registry, "read", "read");
    add_extension(&mut registry, "e1", Vec::new());
    let prompts = prompt_table(Some("S"));
    let expected = RuntimeError::Assemble {
        name: "a".to_string(),
        message: "tool a reports a different name: x".to_string(),
    };
    let first = run(
        &registry,
        &prompts,
        &BTreeMap::new(),
        &names(&["a", "b"], &[]),
        &[],
        &[],
    )
    .await;
    assert_eq!(first.err(), Some(expected.clone()));
    let assembled = run(
        &registry,
        &prompts,
        &BTreeMap::new(),
        &names(&["read"], &[]),
        &[],
        &[],
    )
    .await
    .unwrap();
    assert_eq!(
        assembled.tools.keys().cloned().collect::<Vec<_>>(),
        vec!["read".to_string()]
    );
    assert_eq!(
        assembled.owners.keys().cloned().collect::<Vec<_>>(),
        vec!["read".to_string()]
    );
    let third = run(
        &registry,
        &prompts,
        &BTreeMap::new(),
        &names(&["a", "b"], &[]),
        &[],
        &[],
    )
    .await;
    assert_eq!(third.err(), Some(expected));
}

struct CountingTool {
    calls: Arc<AtomicUsize>,
}

#[async_trait]
impl Tool for CountingTool {
    fn spec(&self) -> agent_runtime::ToolSpec {
        self.calls.fetch_add(1, Ordering::Relaxed);
        agent_runtime::ToolSpec {
            name: "c".to_string(),
            description: "counted".to_string(),
            parameters: Json::Null,
            annotations: None,
        }
    }

    fn inspect(&self, _args: &Json) -> Result<agent_runtime::CallInfo, String> {
        Err("unused".to_string())
    }

    async fn run(&self, _ctx: agent_runtime::ToolCtx, _args: Json) -> agent_runtime::ToolOutcome {
        agent_runtime::ToolOutcome::Ok {
            content: Vec::new(),
            labels: Labels::new(),
        }
    }
}

#[tokio::test]
async fn spec_called_once_per_tool() {
    let calls = Arc::new(AtomicUsize::new(0));
    let mut registry = agent_runtime::Registry::new();
    registry
        .tools
        .add(
            "c",
            Arc::new(CountingTool {
                calls: calls.clone(),
            }),
            Source::Code {
                package: "t".to_string(),
            },
        )
        .unwrap();
    let got = run(
        &registry,
        &prompt_table(Some("S")),
        &BTreeMap::new(),
        &names(&["c"], &[]),
        &[],
        &[],
    )
    .await;
    assert!(got.is_ok());
    assert_eq!(calls.load(Ordering::Relaxed), 1);
}
