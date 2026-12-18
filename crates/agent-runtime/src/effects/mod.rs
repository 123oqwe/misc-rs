//! 四个执行器（R9）：每个是 `async fn(ctx, effect) -> Input`，可以不带内核单独测；`Abort` 由驱动循环自己做。

pub mod exec;
pub mod gate;
pub mod model;
pub mod prepare;
