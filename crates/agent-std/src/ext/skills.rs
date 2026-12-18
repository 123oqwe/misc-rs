//! skills 扩展（STD5、G5）：系统提示词里只列“名字 + 一句话 + 路径”。

use async_trait::async_trait;

use agent_runtime::{AssembleCtx, Assembly, ExtError, Extension, Table};

use crate::config::skills::Skill;

/// skills 扩展（G5）：可信层的 skill 目录作为只读根交给 Env，模型用 read 读 `SKILL.md` 和附带文件；项目里和可信层重名的被忽略（G1）。
pub struct Skills {}

impl Skills {
    /// 新建；`skills` 是按层读好的 skills 表（G1、G5）。
    pub fn new(skills: Table<Skill>) -> Skills {
        let _ = skills;
        todo!()
    }
}

#[async_trait]
impl Extension for Skills {
    /// 扩展名 `skills`（5.2）。
    fn name(&self) -> &str {
        todo!()
    }

    /// 交出系统提示词的一段：每个 skill 一行“名字 + 一句话 + 路径”（G5、4.5 第 1 步）。
    async fn assemble(&self, ctx: &AssembleCtx) -> Result<Assembly, ExtError> {
        let _ = ctx;
        todo!()
    }
}
