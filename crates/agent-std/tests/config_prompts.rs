use agent_std::config::prompts::builtin;

#[test]
fn six_names() {
    let names: Vec<String> = builtin().keys().cloned().collect();
    assert_eq!(
        names,
        vec![
            "compact".to_string(),
            "system".to_string(),
            "tools/bash".to_string(),
            "tools/edit".to_string(),
            "tools/read".to_string(),
            "tools/write".to_string(),
        ]
    );
}

#[test]
fn system_is_asset() {
    assert_eq!(
        builtin().get("system").map(String::as_str),
        Some(include_str!("../prompts/system.md"))
    );
}

#[test]
fn compact_is_asset() {
    assert_eq!(
        builtin().get("compact").map(String::as_str),
        Some(include_str!("../prompts/compact.md"))
    );
}

#[test]
fn tool_prompts_are_assets() {
    let profiles = builtin();
    assert_eq!(
        profiles.get("tools/read").map(String::as_str),
        Some(include_str!("../prompts/tools/read.md"))
    );
    assert_eq!(
        profiles.get("tools/bash").map(String::as_str),
        Some(include_str!("../prompts/tools/bash.md"))
    );
}

#[test]
fn none_empty() {
    for (name, value) in builtin() {
        assert!(!value.trim().is_empty(), "{name} is empty");
    }
}
