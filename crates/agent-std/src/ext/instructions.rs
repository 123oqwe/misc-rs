//! instructions 扩展（STD5、G4）：说明文件只读两处（全局目录、会话根目录），交进系统提示词。

use async_trait::async_trait;

use agent_runtime::{AssembleCtx, Assembly, ExtError, Extension};

/// instructions 扩展（G4）：全局一份（`Config.instructions`，由 `config::load` 读好），会话根目录一份，全局在前；
/// 每处按 `AGENTS.override.md`、`AGENTS.md`、`CLAUDE.md` 取第一个能用的；不沿目录往上找；总量上限 32 KiB；
/// 不跟符号链接出项目根；不支持 `@import`。
pub struct Instructions {}

impl Instructions {
    /// 新建；`global` 是全局那一份说明文件的原文，即 `Config.instructions`（`register()` 传进来），没有就是 `None`。
    pub fn new(global: Option<String>) -> Instructions {
        let _ = global;
        todo!()
    }
}

#[async_trait]
impl Extension for Instructions {
    /// 扩展名 `instructions`（5.2）。
    fn name(&self) -> &str {
        todo!()
    }

    /// 经 `ctx.env` 读会话根目录的说明文件，和全局那一份拼成系统提示词的一段（G4、4.5 第 1 步）。
    async fn assemble(&self, ctx: &AssembleCtx) -> Result<Assembly, ExtError> {
        let _ = ctx;
        todo!()
    }
}
