//! 句柄背后的真实现和默认的三样（R3、R21、RT1）：`Emitter`、`ModelCaller` 在真运行时这一侧的实现
//! （`LiveEmitLink`、`LiveModelLink`），和 `SystemClock`、`RandomIds`、`EnvSecrets` 的 `impl`（三个结构体本身在 `runtime.rs`）。
//!
//! `RuntimeHandle` 的真实现 `LiveRuntimeLink` 在 `runtime.rs`。测试件那一侧的实现在 `testkit/ctx.rs`。

use std::hash::{BuildHasher, Hasher};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Arc;
use std::time::{SystemTime, UNIX_EPOCH};

use async_trait::async_trait;
use tokio::sync::mpsc::WeakSender;
use tokio::sync::oneshot;

use agent_kernel::{FailClass, Input, Json, Reject, SessionId};

use crate::driver::Mail;
use crate::guard::{guarded, GuardFail};
use crate::handles::{Blobs, CancelToken, DeltaSink, EmitLink, ModelLink};
use crate::registry::{Registry, Table};
use crate::runtime::{
    CallError, Clock, EnvSecrets, IdGen, RandomIds, SecretError, Secrets, SystemClock,
};
use crate::traits::{
    Effort, KeyRef, ModelEntry, ModelError, ModelMessage, ModelRequest, ModelResponse, Provider,
};

/// `Emitter` 在真运行时这一侧的实现（R3、T15）：把 `emit` 变成信箱里的一条 `CustomEmit` 输入，`owner` 由运行时填
/// （N29、SEC3），等内核接受或拒绝。
///
/// 信箱用弱引用：驱动手里的 `ctx` 带着这些 `Emitter`，用强引用信箱就永远不会关。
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
        let Some(mailbox) = self.mailbox.upgrade() else {
            return Err(Reject::Ended);
        };
        let (reply, rx) = oneshot::channel();
        let mail = Mail::Command {
            input: Input::CustomEmit {
                owner: self.owner.clone(),
                kind,
                data,
            },
            reply,
        };
        if mailbox.send(mail).await.is_err() {
            return Err(Reject::Ended);
        }
        match rx.await {
            Ok(Ok(_)) => Ok(()),
            Ok(Err(CallError::Rejected(reject))) => Err(reject),
            Ok(Err(CallError::Failed(_))) | Err(_) => Err(Reject::Ended),
        }
    }
}

/// `ModelCaller` 在真运行时这一侧的实现（R21、STD6）：按条目名查模型条目（`None` 用会话当前的条目）、取密钥、
/// 带上造它的那个 `Prepare` 的取消信号调 Provider；不带工具，增量丢掉。请求里的 `images` 用 `effects::model::load_images`
/// 经 `blobs` 填。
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
        let name = model.unwrap_or_else(|| self.current.clone());
        let Some(entry) = self.models.get(&name) else {
            return Err(ModelError {
                class: FailClass::Invalid,
                message: format!("unknown model entry: {name}"),
                usage: None,
            });
        };
        let Some(provider) = self.registry.providers.get(&entry.protocol) else {
            return Err(ModelError {
                class: FailClass::Invalid,
                message: format!("unknown provider: {}", entry.protocol),
                usage: None,
            });
        };
        let provider = provider.clone();
        let images = crate::effects::model::load_images(&self.blobs, entry, &messages).await;
        let req = ModelRequest {
            sink: DeltaSink::channel(1).0,
            model: name,
            entry: entry.clone(),
            models: self.models.clone(),
            secrets: self.secrets.clone(),
            effort: self.effort,
            system,
            tools: Vec::new(),
            messages,
            images,
        };
        let cancel = self.cancel.clone();
        match guarded(async move { provider.stream(req, cancel).await }, None).await {
            Ok(result) => result,
            Err(GuardFail::Panicked { message }) => Err(ModelError {
                class: FailClass::Invalid,
                message: format!("the provider panicked: {message}"),
                usage: None,
            }),
            Err(GuardFail::Cancelled) => Err(ModelError {
                class: FailClass::Invalid,
                message: "the runtime is shutting down".to_string(),
                usage: None,
            }),
            Err(GuardFail::TimedOut) => {
                unreachable!("model link: guarded(stream, None) cannot time out")
            }
        }
    }
}

impl Clock for SystemClock {
    /// 系统时间的毫秒数（RT1）。
    fn now_ms(&self) -> u64 {
        match SystemTime::now().duration_since(UNIX_EPOCH) {
            Ok(duration) => u64::try_from(duration.as_millis()).unwrap_or(u64::MAX),
            Err(_) => 0,
        }
    }
}

impl IdGen for RandomIds {
    /// 生成一个随机编号，格式见 G12（RT1）。
    fn session_id(&self) -> SessionId {
        static COUNTER: AtomicU64 = AtomicU64::new(0);
        let nanos = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map(|duration| duration.as_nanos() as u64)
            .unwrap_or(0);
        let mut hasher = std::collections::hash_map::RandomState::new().build_hasher();
        hasher.write_u64(nanos);
        hasher.write_u64(COUNTER.fetch_add(1, Ordering::Relaxed));
        hasher.write_u32(std::process::id());
        SessionId(format!("{:016x}", hasher.finish()))
    }
}

impl Secrets for EnvSecrets {
    /// `KeyRef::Env(名字)` 读这个环境变量（RT1、5.7）。
    fn get(&self, key: &KeyRef) -> Result<String, SecretError> {
        let KeyRef::Env(name) = key;
        match std::env::var(name) {
            Ok(value) if !value.is_empty() => Ok(value),
            Ok(_) | Err(std::env::VarError::NotPresent) => Err(SecretError {
                message: format!("environment variable {name} is not set"),
            }),
            Err(std::env::VarError::NotUnicode(_)) => Err(SecretError {
                message: format!("environment variable {name} is not valid UTF-8"),
            }),
        }
    }
}
