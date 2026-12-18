//! permissions 扩展（STD5、5.6、G6、G7、W）：按权限档当闸门。路径通配用 globset，NFC 归一用 unicode-normalization。

use async_trait::async_trait;

use agent_runtime::{CallView, ExtError, Extension, HookCtx, Table, Verdict};

use crate::config::profiles::Profile;

/// permissions 扩展（STD5）：按会话的 `names.profile` 取权限档；`before_tool` 能被重复调用、不带副作用（W）。它不知道调用是否已批准（R11）。
pub struct Permissions {}

impl Permissions {
    /// 新建；`profiles` 是只从可信层读的权限档表（5.3 规矩 6）。
    pub fn new(profiles: Table<Profile>) -> Permissions {
        let _ = profiles;
        todo!()
    }
}

#[async_trait]
impl Extension for Permissions {
    /// 扩展名 `permissions`（5.2）。
    fn name(&self) -> &str {
        todo!()
    }

    /// 钩子 2：取会话的权限档，按 `evaluate` 答（G7、W）；规则答 `ask` 就照常答 `Ask`，批准过的怎么算、`ask = "deny"` 怎么算由闸门执行器管（R11）。
    async fn before_tool(&self, ctx: &HookCtx, call: &CallView) -> Result<Verdict, ExtError> {
        let _ = (ctx, call);
        todo!()
    }
}

/// 纯函数（G7）：把所有匹配到的规则都找出来取最严，一条都没匹配到用 `default`；每个路径单独匹配再取最严；没有路径的调用（bash）只匹配不带 `paths` 的规则。
/// 不分大小写：规则里的写法和路径两边都先 NFC 归一、再用标准库的 `to_lowercase` 转小写，然后才做 globset 匹配。
pub fn evaluate(profile: &Profile, call: &CallView) -> Verdict {
    let _ = (profile, call);
    todo!()
}
