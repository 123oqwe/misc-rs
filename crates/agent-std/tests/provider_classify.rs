use agent_runtime::FailClass;
use agent_std::provider::classify::{classify, scrub as scrub_text};

#[test]
fn status_4xx() {
    let expected = [
        (400, FailClass::Invalid),
        (401, FailClass::Auth),
        (402, FailClass::Auth),
        (403, FailClass::Auth),
        (404, FailClass::Invalid),
        (408, FailClass::Transient),
        (409, FailClass::Transient),
        (413, FailClass::ContextOverflow),
        (418, FailClass::Invalid),
        (422, FailClass::Invalid),
        (429, FailClass::Overloaded),
        (451, FailClass::Refused),
    ];
    for (status, class) in expected {
        assert_eq!(classify(status, "", None), class, "status {status}");
    }
}

#[test]
fn status_5xx_and_others() {
    let expected = [
        (500, FailClass::Transient),
        (502, FailClass::Transient),
        (503, FailClass::Overloaded),
        (504, FailClass::Transient),
        (529, FailClass::Overloaded),
        (599, FailClass::Transient),
        (302, FailClass::Invalid),
    ];
    for (status, class) in expected {
        assert_eq!(classify(status, "", None), class, "status {status}");
    }
}

#[test]
fn anthropic_bodies() {
    let b1 = r#"{"type":"error","error":{"type":"overloaded_error","message":"Overloaded"}}"#;
    let b2 = r#"{"type":"error","error":{"type":"invalid_request_error","message":"bad"}}"#;
    assert_eq!(classify(529, b1, None), FailClass::Overloaded);
    assert_eq!(classify(400, b2, None), FailClass::Invalid);
}

#[test]
fn in_stream_words() {
    let expected = [
        ("overloaded_error", FailClass::Overloaded),
        ("api_error", FailClass::Transient),
        ("rate_limit_error", FailClass::Overloaded),
        ("authentication_error", FailClass::Auth),
        ("invalid_request_error", FailClass::Invalid),
        ("request_too_large", FailClass::ContextOverflow),
        ("billing_error", FailClass::Auth),
        ("permission_error", FailClass::Auth),
        ("invalid_api_key", FailClass::Auth),
        ("content_filter", FailClass::Refused),
        ("server_is_overloaded", FailClass::Overloaded),
        ("rate_limit_exceeded", FailClass::Overloaded),
        ("timeout_error", FailClass::Transient),
        ("server_error", FailClass::Transient),
        ("not_found_error", FailClass::Invalid),
        ("weird_error", FailClass::Transient),
    ];
    for (word, class) in expected {
        let body = format!(r#"{{"type":"error","error":{{"type":"{word}","message":"m"}}}}"#);
        assert_eq!(classify(200, &body, None), class, "word {word}");
    }
}

#[test]
fn in_stream_not_json() {
    assert_eq!(classify(200, "oops", None), FailClass::Transient);
}

#[test]
fn words_beat_status() {
    let q = r#"{"error":{"message":"You exceeded your current quota","type":"insufficient_quota","code":"insufficient_quota"}}"#;
    let s = r#"{"type":"error","error":{"type":"rate_limit_error","message":"m","details":{"error_code":"enforced_spend_limit_reached"}}}"#;
    let c = r#"{"error":{"message":"too many tokens","type":"invalid_request_error","code":"context_length_exceeded"}}"#;
    assert_eq!(classify(429, q, None), FailClass::Auth);
    assert_eq!(classify(429, s, None), FailClass::Auth);
    assert_eq!(classify(400, c, None), FailClass::ContextOverflow);
}

#[test]
fn code_before_type() {
    let body = r#"{"error":{"message":"x","type":"invalid_request_error","code":"content_policy_violation"}}"#;
    assert_eq!(classify(400, body, None), FailClass::Refused);
}

#[test]
fn billing_codes_auth() {
    for code in [
        "credit_balance_exhausted",
        "organization_spend_limit_exceeded",
        "project_spend_limit_exceeded",
        "api_key_spend_limit_exceeded",
        "organization_usage_limit_exceeded",
    ] {
        let o =
            format!(r#"{{"error":{{"message":"m","type":"rate_limit_error","code":"{code}"}}}}"#);
        assert_eq!(classify(429, &o, None), FailClass::Auth, "code {code}");
    }
    let a = r#"{"type":"error","error":{"type":"rate_limit_error","message":"m","details":{"error_code":"contract_spend_limit_reached"}}}"#;
    assert_eq!(classify(429, a, None), FailClass::Auth);
}

#[test]
fn overflow_pattern() {
    let body = r#"{"error":{"message":"This model's maximum context length is 8192 tokens"}}"#;
    assert_eq!(
        classify(400, body, Some("(?i)context length")),
        FailClass::ContextOverflow
    );
    assert_eq!(classify(400, body, None), FailClass::Invalid);
}

#[test]
fn pattern_first() {
    let body = "prompt is too long";
    assert_eq!(
        classify(500, body, Some("(?i)prompt is too long")),
        FailClass::ContextOverflow
    );
}

#[test]
fn overflow_pattern_beats_error_words() {
    let body = r#"{"type":"error","error":{"type":"invalid_request_error","message":"prompt is too long: x"}}"#;
    assert_eq!(
        classify(400, body, Some("(?i)prompt is too long")),
        FailClass::ContextOverflow
    );
    assert_eq!(classify(400, body, None), FailClass::Invalid);
}

#[test]
fn bad_pattern_ignored() {
    assert_eq!(classify(400, "x", Some("(")), FailClass::Invalid);
}

#[test]
fn scrub() {
    assert_eq!(
        scrub_text("key sk-abc in sk-abc", &["sk-abc".into()]),
        "key [redacted] in [redacted]"
    );
    assert_eq!(scrub_text("abc", &["".into()]), "abc");
    assert_eq!(
        scrub_text("x sk-abc y", &["sk-a".into(), "sk-abc".into()]),
        "x [redacted] y"
    );
}
