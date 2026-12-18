use agent_runtime::{AskMode, EffectClass, Source, Table};
use agent_std::config::mcp::McpServer;
use agent_std::config::profiles::{
    builtin, check_tools, parse, Profile, Rule, RuleAccess, RuleVerdict,
};
use agent_std::config::ConfigError;

fn parse_ok(text: &str) -> Profile {
    parse(text).unwrap()
}

fn rule(tools: &[&str], verdict: RuleVerdict) -> Rule {
    Rule {
        tools: tools.iter().map(|tool| tool.to_string()).collect(),
        effect: None,
        paths: None,
        access: None,
        verdict,
    }
}

#[test]
fn parse_minimal() {
    let text = "default = \"ask\"\n[[rule]]\ntools = [\"read\"]\nverdict = \"allow\"\n";
    let got = parse_ok(text);
    assert_eq!(
        got,
        Profile {
            default: RuleVerdict::Ask,
            ask: AskMode::Suspend,
            rule: vec![rule(&["read"], RuleVerdict::Allow)],
        }
    );
}

#[test]
fn parse_full_rule() {
    let text = "default = \"deny\"\nask = \"deny\"\n[[rule]]\ntools = [\"write\"]\neffect = [\"LocalWrite\"]\npaths = [\"src/**\"]\naccess = [\"write\"]\nverdict = \"allow\"\n";
    let got = parse_ok(text);
    assert_eq!(got.ask, AskMode::Deny);
    assert_eq!(got.rule[0].effect, Some(vec![EffectClass::LocalWrite]));
    assert_eq!(got.rule[0].paths, Some(vec!["src/**".to_string()]));
    assert_eq!(got.rule[0].access, Some(vec![RuleAccess::Write]));
}

#[test]
fn unknown_key() {
    let err = parse("default = \"ask\"\nmode = 1\n").unwrap_err();
    match err {
        ConfigError::Parse { path, message } => {
            assert_eq!(path, "");
            assert!(message.contains("unknown field `mode`"), "{message}");
        }
        other => panic!("unexpected error: {other:?}"),
    }
}

#[test]
fn bad_verdict() {
    assert!(matches!(
        parse("default = \"maybe\"\n"),
        Err(ConfigError::Parse { .. })
    ));
}

#[test]
fn empty_tools() {
    let text = "default = \"ask\"\n[[rule]]\ntools = [\"read\"]\nverdict = \"allow\"\n[[rule]]\ntools = []\nverdict = \"deny\"\n";
    assert_eq!(
        parse(text),
        Err(ConfigError::Parse {
            path: String::new(),
            message: "rule 2 has an empty tools list".to_string(),
        })
    );
}

#[test]
fn bad_glob() {
    let text =
        "default = \"ask\"\n[[rule]]\ntools = [\"*\"]\npaths = [\"src/[a\"]\nverdict = \"deny\"\n";
    match parse(text) {
        Err(ConfigError::Parse { path, message }) => {
            assert_eq!(path, "");
            assert!(
                message.starts_with("invalid glob in rule 1: src/[a: "),
                "{message}"
            );
        }
        other => panic!("unexpected result: {other:?}"),
    }
}

#[test]
fn builtin_names() {
    let keys: Vec<String> = builtin().keys().cloned().collect();
    assert_eq!(keys, vec!["default".to_string(), "readonly".to_string()]);
}

#[test]
fn builtin_default_content() {
    let profiles = builtin();
    assert_eq!(
        profiles.get("default"),
        Some(&Profile {
            default: RuleVerdict::Ask,
            ask: AskMode::Suspend,
            rule: vec![rule(&["read"], RuleVerdict::Allow)],
        })
    );
}

#[test]
fn builtin_readonly_content() {
    let profiles = builtin();
    assert_eq!(
        profiles.get("readonly"),
        Some(&Profile {
            default: RuleVerdict::Deny,
            ask: AskMode::Deny,
            rule: vec![rule(&["read"], RuleVerdict::Allow)],
        })
    );
}

fn mcp_table(names: &[&str]) -> Table<McpServer> {
    let mut table = Table::new();
    for name in names {
        table
            .add(
                name,
                McpServer {
                    command: "x".to_string(),
                    args: Vec::new(),
                    env: Vec::new(),
                },
                Source::Code {
                    package: "t".to_string(),
                },
            )
            .unwrap();
    }
    table
}

#[test]
fn check_tools_ok() {
    let text = "default = \"ask\"\n[[rule]]\ntools = [\"read\", \"bash*\", \"*\"]\nverdict = \"allow\"\n[[rule]]\ntools = [\"github__create_issue\", \"a__b__c\"]\nverdict = \"deny\"\n";
    let profile = parse_ok(text);
    let tools = vec!["read".to_string(), "write".to_string()];
    let mcp = mcp_table(&["github", "a"]);
    assert_eq!(check_tools("p", &profile, &tools, &mcp), Ok(()));
}

#[test]
fn check_tools_unknown_plain() {
    let text = "default = \"ask\"\n[[rule]]\ntools = [\"read\"]\nverdict = \"allow\"\n[[rule]]\ntools = [\"grep\", \"Read\", \"nope\"]\nverdict = \"deny\"\n";
    let profile = parse_ok(text);
    let tools = vec!["read".to_string()];
    let mcp: Table<McpServer> = Table::new();
    assert_eq!(
        check_tools("p", &profile, &tools, &mcp),
        Err(ConfigError::UnknownTool {
            profile: "p".to_string(),
            tool: "grep".to_string(),
        })
    );
    let case_profile =
        parse_ok("default = \"ask\"\n[[rule]]\ntools = [\"Read\"]\nverdict = \"deny\"\n");
    assert_eq!(
        check_tools("p", &case_profile, &tools, &mcp),
        Err(ConfigError::UnknownTool {
            profile: "p".to_string(),
            tool: "Read".to_string(),
        })
    );
}

#[test]
fn check_tools_unknown_mcp_server() {
    let text = "default = \"ask\"\n[[rule]]\ntools = [\"gitlab__search\"]\nverdict = \"deny\"\n";
    let profile = parse_ok(text);
    let tools = vec!["read".to_string()];
    let mcp = mcp_table(&["github"]);
    assert_eq!(
        check_tools("strict", &profile, &tools, &mcp),
        Err(ConfigError::UnknownTool {
            profile: "strict".to_string(),
            tool: "gitlab__search".to_string(),
        })
    );
}
