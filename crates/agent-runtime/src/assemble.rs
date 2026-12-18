//! 装配（4.4、R17、R18、N17）：按名字从名字表取实现，拼系统提示词，定工具清单。

use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Arc;

use agent_kernel::{Event, Json, Names, SessionId};

use crate::registry::{Registry, Table};
use crate::runtime::RuntimeError;
use crate::traits::{Env, Extension, Tool};

/// 一次装配的结果（4.4）：一次装配内固定不变（N17、SEC7）。`start`、`open` 用它造 `EffectCtx`；测试件重导出它，
/// 装配卡的测试直接调 `assemble`。
#[allow(
    dead_code,
    reason = "骨架；不开 testkit 时只有 start、open 用，它们还是桩"
)]
pub struct Assembled {
    /// 系统提示词 = 提示词表里的 system + 各扩展交的段 + 工具说明（4.4）。
    pub system: String,
    /// 工具，按名字排序：工具表里的（R18）加扩展交出来的。
    pub tools: BTreeMap<String, Arc<dyn Tool>>,
    /// 扩展，按 `names.extensions` 的顺序（R6）。
    pub extensions: Vec<Arc<dyn Extension>>,
    /// 有扩展声明 `redacts`（R16）。
    pub redacts: bool,
    /// 工具名 → 这个工具的 `Emitter` 的 `owner`：工具表里的工具是工具名，扩展交出的工具是那个扩展的名字。
    pub owners: BTreeMap<String, String>,
}

/// 按名字装配（4.4）：名字找不到就报错不开；每个扩展拿到 `ext_config` 里自己的那张表（没有是 `Json::Null`）、
/// 这个会话的只读根 `ro_roots`（原样，`AssembleCtx.ro_roots`）和自己发过的 `Custom` 事件（R17）；
/// 结果记进 `Custom{owner:"runtime", kind:KIND_ASSEMBLY}`。
#[allow(
    dead_code,
    reason = "骨架；不开 testkit 时只有 start、open 用，它们还是桩"
)]
#[allow(
    clippy::too_many_arguments,
    reason = "参数是一次装配的全部输入，各从运行时的不同地方来；为这条 lint 包成结构体，两处调用反而各要多造一个只用一次的值"
)]
pub async fn assemble(
    registry: &Registry,
    prompts: &Table<String>,
    ext_config: &BTreeMap<String, Json>,
    session: &SessionId,
    names: &Names,
    env: Arc<dyn Env>,
    ro_roots: &[PathBuf],
    log: &[Event],
) -> Result<Assembled, RuntimeError> {
    let _ = (
        registry, prompts, ext_config, session, names, env, ro_roots, log,
    );
    todo!()
}
