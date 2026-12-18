//! 出错归类（STD1、G8、G11）：HTTP 结果按一张固定的表归到 `FailClass` 里除 `Prepare` 外的七类；密钥从出错信息里抹掉。

use agent_runtime::FailClass;

/// 按 HTTP 状态码和响应体归类（STD1）；`overflow_pattern`（用 regex 包，线性时间）在响应体里命中的归 `ContextOverflow`（G8）。
pub fn classify(status: u16, body: &str, overflow_pattern: Option<&str>) -> FailClass {
    if let Some(pattern) = overflow_pattern {
        if let Ok(regex) = regex::Regex::new(pattern) {
            if regex.is_match(body) {
                return FailClass::ContextOverflow;
            }
        }
    }
    if let Ok(value) = serde_json::from_str::<serde_json::Value>(body) {
        if let Some(error) = value.get("error") {
            let codes = [
                error
                    .get("details")
                    .and_then(|details| details.get("error_code")),
                error.get("code"),
                error.get("type"),
            ];
            for candidate in codes.into_iter().flatten() {
                if let Some(word) = candidate.as_str() {
                    if let Some(class) = word_class(word) {
                        return class;
                    }
                }
            }
        }
    }
    if status != 200 {
        return status_class(status);
    }
    FailClass::Transient
}

fn word_class(word: &str) -> Option<FailClass> {
    let class = match word {
        "context_length_exceeded" | "request_too_large" => FailClass::ContextOverflow,
        "insufficient_quota"
        | "enforced_spend_limit_reached"
        | "contract_spend_limit_reached"
        | "credit_balance_exhausted"
        | "organization_spend_limit_exceeded"
        | "project_spend_limit_exceeded"
        | "api_key_spend_limit_exceeded"
        | "organization_usage_limit_exceeded"
        | "billing_error"
        | "authentication_error"
        | "permission_error"
        | "invalid_api_key" => FailClass::Auth,
        "content_policy_violation" | "content_filter" => FailClass::Refused,
        "overloaded_error"
        | "server_is_overloaded"
        | "rate_limit_error"
        | "rate_limit_exceeded" => FailClass::Overloaded,
        "api_error" | "timeout_error" | "server_error" => FailClass::Transient,
        "invalid_request_error" | "not_found_error" => FailClass::Invalid,
        _ => return None,
    };
    Some(class)
}

fn status_class(status: u16) -> FailClass {
    match status {
        401..=403 => FailClass::Auth,
        400 | 404 | 422 => FailClass::Invalid,
        408 | 409 => FailClass::Transient,
        413 => FailClass::ContextOverflow,
        429 => FailClass::Overloaded,
        451 => FailClass::Refused,
        503 | 529 => FailClass::Overloaded,
        500..=599 => FailClass::Transient,
        400..=499 => FailClass::Invalid,
        _ => FailClass::Invalid,
    }
}

/// 把密钥从出错信息里抹掉（G11）。
pub fn scrub(message: &str, secrets: &[String]) -> String {
    let mut ordered = secrets.to_vec();
    ordered.sort_by_key(|secret| std::cmp::Reverse(secret.len()));
    let mut out = message.to_string();
    for secret in &ordered {
        if !secret.is_empty() {
            out = out.replace(secret, "[redacted]");
        }
    }
    out
}
