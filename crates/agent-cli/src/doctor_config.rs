//! `doctor` 里和配置有关的检查（R0-5）。Phase 1 的卡在这里加：配置文件读不读得出来、模型条目和密钥、MCP 服务。
//! `doctor.rs` 已经把这里的结果接在它那四项后面；骨架里返回空清单，不 panic。
//!
//! `doctor` 的退出码只回答“装得对不对”，不回答“配没配好”：这里的检查只在装坏了、跑不起来时报 `fail`（配置文件读不了或
//! 不合法、`tls` 建不出客户端、配置了的 MCP 服务起不来）；只是没配好的报 `warn`（例如内置条目的密钥变量一个都没设，说明
//! 里列出可以设的变量名）。部署冒烟在没有密钥的机器上跑，要求退出码是 0。

use crate::doctor::Check;

/// 配置相关的检查，按顺序；`doctor` 接在 `version`、`home`、`sessions`、`shell` 后面。现在一项都没有。
pub fn checks() -> Vec<Check> {
    Vec::new()
}

/// 可信层里的 `[env.local] shell`（没配置是 `None`）：`doctor` 的 `shell` 那一项把它交给 `os::find_shell`。Phase 1 的卡照
/// 读配置的办法填，返回可信层里的 `[env.local] shell`；配置读不了也返回 `None`，由配置那一项去报。Phase 0 返回 `None`
/// （不能 `todo!()`：`doctor` 在 Phase 0 就要能跑）。
pub fn configured_shell() -> Option<String> {
    None
}
