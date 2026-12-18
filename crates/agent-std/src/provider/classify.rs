//! 出错归类（STD1、G8、G11）：HTTP 结果按一张固定的表归到 `FailClass` 里除 `Prepare` 外的七类；密钥从出错信息里抹掉。

use agent_runtime::FailClass;

/// 按 HTTP 状态码和响应体归类（STD1）；`overflow_pattern`（用 regex 包，线性时间）在响应体里命中的归 `ContextOverflow`（G8）。
pub fn classify(status: u16, body: &str, overflow_pattern: Option<&str>) -> FailClass {
    let _ = (status, body, overflow_pattern);
    todo!()
}

/// 把密钥从出错信息里抹掉（G11）。
pub fn scrub(message: &str, secrets: &[String]) -> String {
    let _ = (message, secrets);
    todo!()
}
