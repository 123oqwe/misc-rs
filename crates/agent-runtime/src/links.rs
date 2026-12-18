//! 句柄背后的真实现和默认的三样（R3、R21、RT1）：`Emitter`、`ModelCaller` 在真运行时这一侧的实现
//! （`LiveEmitLink`、`LiveModelLink`），和 `SystemClock`、`RandomIds`、`EnvSecrets` 的 `impl`（三个结构体本身在 `runtime.rs`）。
//!
//! `RuntimeHandle` 的真实现 `LiveRuntimeLink` 在 `runtime.rs`。测试件那一侧的实现在 `testkit/ctx.rs`。

use std::sync::Arc;

use async_trait::async_trait;
use tokio::sync::mpsc::WeakSender;

use agent_kernel::{Json, Reject, SessionId};

use crate::driver::Mail;
use crate::handles::{Blobs, CancelToken, EmitLink, ModelLink};
use crate::registry::{Registry, Table};
use crate::runtime::{Clock, EnvSecrets, IdGen, RandomIds, SecretError, Secrets, SystemClock};
use crate::traits::{Effort, KeyRef, ModelEntry, ModelError, ModelMessage, ModelResponse};

/// `Emitter` 在真运行时这一侧的实现（R3、T15）：把 `emit` 变成信箱里的一条 `CustomEmit` 输入，`owner` 由运行时填
/// （N29、SEC3），等内核接受或拒绝。
///
/// 信箱用弱引用：驱动手里的 `ctx` 带着这些 `Emitter`，用强引用信箱就永远不会关。
#[allow(dead_code, reason = "骨架")]
pub(crate) struct LiveEmitLink {
    /// 落 `Custom` 时填的 `owner`：工具表里的工具是工具名，扩展和扩展交出的工具是扩展名。
    pub(crate) owner: String,
    /// 会话信箱的弱引用。
    pub(crate) mailbox: WeakSender<Mail>,
}

#[async_trait]
impl EmitLink for LiveEmitLink {
    /// 落一条 `Custom{owner, kind, data}`，等内核接受或拒绝（T15）；信箱已关、寄不出去、回复口断了都是 `Err(Ended)`。
    async fn emit(&self, kind: String, data: Json) -> Result<(), Reject> {
        let _ = (kind, data);
        todo!()
    }
}

/// `ModelCaller` 在真运行时这一侧的实现（R21、STD6）：按条目名查模型条目（`None` 用会话当前的条目）、取密钥、
/// 带上造它的那个 `Prepare` 的取消信号调 Provider；不带工具，增量丢掉。请求里的 `images` 用 `effects::model::load_images`
/// 经 `blobs` 填。
#[allow(dead_code, reason = "骨架")]
pub(crate) struct LiveModelLink {
    /// 名字表：按条目的 `protocol` 取 Provider。
    pub(crate) registry: Arc<Registry>,
    /// 全部模型条目。
    pub(crate) models: Arc<Table<ModelEntry>>,
    /// 会话当前的条目名。
    pub(crate) current: String,
    /// 秘密来源。
    pub(crate) secrets: Arc<dyn Secrets>,
    /// `names.effort` 解析出的档位。
    pub(crate) effort: Option<Effort>,
    /// 造它的那个 `Prepare` 的取消信号。
    pub(crate) cancel: CancelToken,
    /// 读图片字节用的内容块句柄（本会话的）。
    pub(crate) blobs: Blobs,
}

#[async_trait]
impl ModelLink for LiveModelLink {
    /// 调一次模型，不带工具（R21、STD6）。
    async fn call(
        &self,
        model: Option<String>,
        system: String,
        messages: Vec<ModelMessage>,
    ) -> Result<ModelResponse, ModelError> {
        let _ = (model, system, messages);
        todo!()
    }
}

impl Clock for SystemClock {
    /// 系统时间的毫秒数（RT1）。
    fn now_ms(&self) -> u64 {
        todo!()
    }
}

impl IdGen for RandomIds {
    /// 生成一个随机编号，格式见 G12（RT1）。
    fn session_id(&self) -> SessionId {
        todo!()
    }
}

impl Secrets for EnvSecrets {
    /// `KeyRef::Env(名字)` 读这个环境变量（RT1、5.7）。
    fn get(&self, key: &KeyRef) -> Result<String, SecretError> {
        let _ = key;
        todo!()
    }
}
