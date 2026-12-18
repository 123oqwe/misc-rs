//! 收集诊断的出口（R19、第 7 节 `--debug`）：测运行时写了哪些诊断行。

use std::sync::Mutex;

use crate::handles::lock_unpoisoned;
use crate::runtime::Diagnostics;

/// 收集诊断的出口（R19）：实现 `Diagnostics`，交进来的每一行按到达顺序原样记下，不丢。`Send + Sync`，放进 `Arc` 同时交给
/// 运行时（`RuntimeParts.diagnostics` 或 `EffectCtx.diagnostics`）和测试自己。
#[non_exhaustive]
pub struct DiagLog {
    /// 收到的行，按顺序。
    lines: Mutex<Vec<String>>,
}

impl DiagLog {
    /// 空的诊断出口（R19）。
    pub fn new() -> DiagLog {
        DiagLog {
            lines: Mutex::new(Vec::new()),
        }
    }

    /// 到现在为止收到的全部行，按顺序（R19）。
    pub fn lines(&self) -> Vec<String> {
        lock_unpoisoned(&self.lines).clone()
    }
}

impl Default for DiagLog {
    /// 同 `DiagLog::new()`（R19）。
    fn default() -> DiagLog {
        DiagLog::new()
    }
}

impl Diagnostics for DiagLog {
    /// 原样记下这一行。
    fn line(&self, text: &str) {
        lock_unpoisoned(&self.lines).push(text.to_string());
    }
}
