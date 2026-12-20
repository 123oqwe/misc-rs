use agent_runtime::{
    Caps, Compat, KeyRef, ModelEntry, Price, PriceAbove, Source, Table, Timeouts, Usage,
};
use agent_std::provider::usage::{cost_micros, usage, Tokens};
use std::collections::BTreeMap;

fn price_above() -> Price {
    Price {
        input: 100000,
        output: 500000,
        cache_read: 10000,
        cache_write: 125000,
        above: Some(PriceAbove {
            prompt_tokens: 100000,
            input: 500000,
            output: 2500000,
            cache_read: 50000,
            cache_write: 625000,
        }),
    }
}

fn price_opus() -> Price {
    Price {
        input: 4000000,
        output: 20000000,
        cache_read: 200000,
        cache_write: 5000000,
        above: None,
    }
}

fn price_haiku() -> Price {
    Price {
        input: 1000000,
        output: 2000000,
        cache_read: 0,
        cache_write: 0,
        above: None,
    }
}

fn entry() -> ModelEntry {
    ModelEntry {
        vendor: "anthropic".to_string(),
        protocol: "anthropic".to_string(),
        id: "claude-opus-5-5".to_string(),
        base_url: "https://api.anthropic.com".to_string(),
        key: KeyRef::Env("API_KEY".to_string()),
        window: 1000000,
        price: price_opus(),
        caps: Caps {
            images: false,
            parallel_tools: false,
            thinking: false,
        },
        compat: Compat::default(),
        options: BTreeMap::new(),
        timeouts: Timeouts::default(),
    }
}

fn haiku() -> ModelEntry {
    let mut h = entry();
    h.id = "claude-haiku-5-5".to_string();
    h.window = 200000;
    h.price = price_haiku();
    h
}

fn models() -> Table<ModelEntry> {
    let mut t = Table::new();
    t.add(
        "h",
        haiku(),
        Source::Code {
            package: "t".to_string(),
        },
    )
    .unwrap();
    t
}

fn tokens(input: u64, output: u64, cache_read: u64, cache_write: u64) -> Tokens {
    Tokens {
        input,
        output,
        cache_read,
        cache_write,
    }
}

#[test]
fn cost_above_threshold() {
    let price = price_above();
    assert_eq!(
        cost_micros(&price, tokens(60000, 1000, 30000, 20000)),
        46500
    );
}

#[test]
fn cost_at_threshold() {
    let price = price_above();
    assert_eq!(cost_micros(&price, tokens(50000, 1000, 30000, 20000)), 8300);
}

#[test]
fn cost_rounds_down() {
    let price = price_above();
    assert_eq!(cost_micros(&price, tokens(3, 1, 0, 0)), 0);
}

#[test]
fn cost_no_above() {
    let price = price_opus();
    assert_eq!(cost_micros(&price, tokens(200000, 1000, 0, 0)), 820000);
}

#[test]
fn cost_saturates() {
    let price = Price {
        input: u64::MAX,
        output: 0,
        cache_read: 0,
        cache_write: 0,
        above: None,
    };
    assert_eq!(cost_micros(&price, tokens(u64::MAX, 0, 0, 0)), u64::MAX);
}

#[test]
fn served_by_none_and_same_id() {
    let e = entry();
    let t = models();
    let tok = tokens(25, 15, 0, 0);
    let want = Usage {
        model: "m".to_string(),
        served_by: "m".to_string(),
        input_tokens: 25,
        output_tokens: 15,
        cache_read: 0,
        cache_write: 0,
        context_used: 40,
        context_window: 1000000,
        cost_micros: 400,
        call: None,
    };
    assert_eq!(usage("m", &e, &t, None, tok), want);
    assert_eq!(usage("m", &e, &t, Some("claude-opus-5-5"), tok), want);
}

#[test]
fn served_by_first_matching_name() {
    let e = entry();
    let mut a = haiku();
    a.window = 111;
    let mut b = haiku();
    b.window = 222;
    b.price.input = 5000000;
    let mut t = Table::new();
    t.add(
        "b",
        b,
        Source::Code {
            package: "t".to_string(),
        },
    )
    .unwrap();
    t.add(
        "a",
        a,
        Source::Code {
            package: "t".to_string(),
        },
    )
    .unwrap();
    let got = usage("m", &e, &t, Some("claude-haiku-5-5"), tokens(25, 15, 0, 0));
    assert_eq!(got.served_by, "a");
    assert_eq!(got.context_window, 111);
    assert_eq!(got.cost_micros, 55);
}

#[test]
fn served_by_found_in_table() {
    let e = entry();
    let t = models();
    let got = usage("m", &e, &t, Some("claude-haiku-5-5"), tokens(25, 15, 0, 0));
    assert_eq!(
        got,
        Usage {
            model: "m".to_string(),
            served_by: "h".to_string(),
            input_tokens: 25,
            output_tokens: 15,
            cache_read: 0,
            cache_write: 0,
            context_used: 40,
            context_window: 200000,
            cost_micros: 55,
            call: None,
        }
    );
}

#[test]
fn served_by_not_found() {
    let e = entry();
    let t = models();
    let mut h2 = haiku();
    h2.base_url = "https://other.example.com".to_string();
    let mut t2 = Table::new();
    t2.add(
        "h2",
        h2,
        Source::Code {
            package: "t".to_string(),
        },
    )
    .unwrap();
    let want = Usage {
        model: "m".to_string(),
        served_by: "m".to_string(),
        input_tokens: 25,
        output_tokens: 15,
        cache_read: 0,
        cache_write: 0,
        context_used: 40,
        context_window: 1000000,
        cost_micros: 400,
        call: None,
    };
    assert_eq!(
        usage("m", &e, &t, Some("claude-sonnet-5-5"), tokens(25, 15, 0, 0)),
        want
    );
    assert_eq!(
        usage("m", &e, &t2, Some("claude-haiku-5-5"), tokens(25, 15, 0, 0)),
        want
    );
}

#[test]
fn usage_with_cache_and_above() {
    let mut entry = entry();
    entry.price = price_above();
    entry.window = 1000000;
    let got = usage(
        "m",
        &entry,
        &Table::new(),
        None,
        tokens(60000, 1000, 30000, 20000),
    );
    assert_eq!(
        got,
        Usage {
            model: "m".to_string(),
            served_by: "m".to_string(),
            input_tokens: 60000,
            output_tokens: 1000,
            cache_read: 30000,
            cache_write: 20000,
            context_used: 111000,
            context_window: 1000000,
            cost_micros: 46500,
            call: None,
        }
    );
}

#[test]
fn cost_saturates_sum() {
    let price = Price {
        input: u64::MAX,
        output: u64::MAX,
        cache_read: u64::MAX,
        cache_write: u64::MAX,
        above: None,
    };
    assert_eq!(
        cost_micros(&price, tokens(u64::MAX, u64::MAX, u64::MAX, u64::MAX)),
        u64::MAX
    );
}
