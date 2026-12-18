use agent_runtime::{
    Compat, HeaderValue, KeyRef, PrefixMismatch, PriceAbove, ThinkingReplay, Timeouts,
};
use agent_std::config::models::{builtin, parse, ModelsFile};
use agent_std::config::ConfigError;

const T: &str = "[models.m1]\nvendor = \"v\"\nprotocol = \"openai_compat\"\nid = \"m-1\"\nbase_url = \"https://api.example.com\"\nkey = { env = \"M1_KEY\" }\nwindow = 1000\nprice = { input = 1, output = 2, cache_read = 3, cache_write = 4 }\ncaps = { images = false, parallel_tools = true, thinking = false }\n";

#[test]
fn parse_full_entry() {
    let file = parse(T).unwrap();
    assert_eq!(file.models.len(), 1);
    let entry = &file.models["m1"];
    assert_eq!(entry.vendor, "v");
    assert_eq!(entry.protocol, "openai_compat");
    assert_eq!(entry.id, "m-1");
    assert_eq!(entry.key, KeyRef::Env("M1_KEY".to_string()));
    assert_eq!(entry.window, 1000);
    assert_eq!(entry.price.cache_write, 4);
    assert_eq!(entry.price.above, None);
    assert!(entry.caps.parallel_tools);
    assert_eq!(entry.compat, Compat::default());
    assert_eq!(entry.timeouts, Timeouts::default());
    assert_eq!(entry.timeouts.connect_ms, 5000);
    assert_eq!(entry.timeouts.headers_ms, 600000);
    assert_eq!(entry.timeouts.idle_ms, 300000);
}

#[test]
fn parse_compat_keys() {
    let text = format!(
        "{T}compat = {{ thinking_replay = \"last_turn\", overflow_pattern = \"too long\", headers = {{ x-a = \"1\", x-b = {{ env = \"B\" }} }} }}\n"
    );
    let file = parse(&text).unwrap();
    let compat = &file.models["m1"].compat;
    assert_eq!(compat.thinking_replay, Some(ThinkingReplay::LastTurn));
    assert_eq!(compat.overflow_pattern.as_deref(), Some("too long"));
    assert_eq!(compat.headers["x-a"], HeaderValue::Text("1".to_string()));
    assert_eq!(
        compat.headers["x-b"],
        HeaderValue::Secret(KeyRef::Env("B".to_string()))
    );
}

#[test]
fn empty_text() {
    assert_eq!(parse(""), Ok(ModelsFile::default()));
}

#[test]
fn unknown_entry_key() {
    let text = format!("{T}colour = \"red\"\n");
    match parse(&text).unwrap_err() {
        ConfigError::Parse { path, message } => {
            assert_eq!(path, "");
            assert!(message.contains("unknown field `colour`"), "{message}");
        }
        other => panic!("unexpected error: {other:?}"),
    }
}

#[test]
fn unknown_compat_key() {
    let text = format!("{T}compat = {{ quirk = true }}\n");
    match parse(&text).unwrap_err() {
        ConfigError::Parse { path, message } => {
            assert_eq!(path, "");
            assert!(message.contains("unknown field `quirk`"), "{message}");
        }
        other => panic!("unexpected error: {other:?}"),
    }
}

#[test]
fn missing_price_key() {
    let text = T.replace(
        "{ input = 1, output = 2, cache_read = 3, cache_write = 4 }",
        "{ input = 1, output = 2, cache_read = 3 }",
    );
    match parse(&text).unwrap_err() {
        ConfigError::Parse { path, message } => {
            assert_eq!(path, "");
            assert!(message.contains("cache_write"), "{message}");
        }
        other => panic!("unexpected error: {other:?}"),
    }
}

#[test]
fn bad_overflow_pattern() {
    let text = format!("{T}compat = {{ overflow_pattern = \"(\" }}\n");
    match parse(&text).unwrap_err() {
        ConfigError::Parse { path, message } => {
            assert_eq!(path, "");
            assert!(
                message.starts_with("models.m1.compat.overflow_pattern is not a valid pattern: "),
                "{message}"
            );
        }
        other => panic!("unexpected error: {other:?}"),
    }
}

#[test]
fn builtin_matches_asset() {
    let built = builtin();
    assert!(!built.models.is_empty());
    assert_eq!(built, parse(include_str!("../models.toml")).unwrap());
    assert_eq!(
        built.models["claude-haiku-5-5"].price.above,
        Some(PriceAbove {
            prompt_tokens: 100000,
            input: 500000,
            output: 2500000,
            cache_read: 50000,
            cache_write: 625000,
        })
    );
}

#[test]
fn builtin_protocols_known() {
    for (name, entry) in &builtin().models {
        assert!(
            entry.protocol == "openai_compat" || entry.protocol == "anthropic",
            "{name}: {}",
            entry.protocol
        );
    }
}

#[test]
fn builtin_claude_prefix_mismatch() {
    let models = builtin().models;
    for name in ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"] {
        assert_eq!(
            models[name].compat.prefix_mismatch,
            Some(PrefixMismatch::DropBlock),
            "{name}"
        );
    }
}

#[test]
fn builtin_deepseek_no_prefix_mismatch() {
    let models = builtin().models;
    for name in ["deepseek-flash", "deepseek-v4-pro"] {
        assert_eq!(models[name].compat.prefix_mismatch, None, "{name}");
    }
}

#[test]
fn unknown_prefix_mismatch() {
    let text = format!("{T}compat = {{ prefix_mismatch = \"drop\" }}\n");
    match parse(&text).unwrap_err() {
        ConfigError::Parse { path, message } => {
            assert_eq!(path, "");
            assert!(message.contains("unknown variant `drop`"), "{message}");
        }
        other => panic!("unexpected error: {other:?}"),
    }
}
