//! 运行时和会话（4.2、R15）：七个调用 `start`、`open`、`list`、`send`、`resume`、`cancel`、`subscribe`，加只读的 `status`。
//!
//! 另有：构造参数（RT1）、`SessionConfig` 和 `Overrides`（R15、G5）、`AskMode`（G6、R11 第 4 步）、`CallError`，
//! 以及 `handles.rs` 里给工具的运行时句柄在真运行时这一侧的实现（R3）。`Emitter`、`ModelCaller` 在真运行时这一侧的实现，
//! 和默认的时钟、编号生成器、秘密来源的 `impl`，在 `links.rs`（R3、R21、RT1）。

use std::collections::BTreeMap;
use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex, Weak};

use async_trait::async_trait;
use serde::{Deserialize, Serialize};
use serde_json::json;
use tokio::sync::{broadcast, mpsc};

use agent_kernel::{
    evolve, CancelMode, Event, EventBody, InboundDraft, Input, Json, Labels, Limits, Names, Reject,
    ResumeCause, Seq, SessionId, State, Status, TruncateLimits, LOG_VERSION,
};

use crate::assemble::{assemble, Assembled};
use crate::driver::{spawn, Core, DriverStart, Mail};
use crate::effect_ctx::{EffectCtx, ExtSlot, ModelCallerFactory, ToolSlot};
use crate::handles::{
    is_session_id, lock_unpoisoned, Blobs, CancelSource, CancelToken, Emitter, ModelCaller,
    RuntimeHandle, RuntimeLink,
};
use crate::links::{LiveEmitLink, LiveModelLink};
use crate::registry::{Registry, Table};
use crate::subscribe::UpdateStream;
use crate::traits::{
    BlobMeta, Effort, Env, EnvError, KeyRef, ModelEntry, SessionMeta, Store, StoreError, ToolSpec,
    KIND_ASSEMBLY, KIND_MODEL_SWITCH,
};

/// 时钟（RT1）：事件的 `at_ms` 和内核的 `now_ms` 都从这里来。
pub trait Clock: Send + Sync {
    /// 现在的毫秒数（RT1）。
    fn now_ms(&self) -> u64;
}

/// 编号生成器（RT1）：调用方没指定会话编号时用它生成，格式见 G12。
pub trait IdGen: Send + Sync {
    /// 生成一个新的会话编号（RT1、G12）。
    fn session_id(&self) -> SessionId;
}

/// 秘密来源（RT1、N15）：默认读环境变量；Phase 3 换成保险箱。
pub trait Secrets: Send + Sync {
    /// 按引用取一个密钥；只在 Provider 里调（SEC2）。
    fn get(&self, key: &KeyRef) -> Result<String, SecretError>;
}

/// 取密钥失败（RT1）：信息里不许带密钥本身（G11）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SecretError {
    /// 原因。
    pub message: String,
}

/// 诊断出口（第 7 节 `--debug`）：运行时把每件事的开始和结束、Provider 的重试（`ModelDelta::Retry`）、钩子耗时，
/// 一行一条交给它。只是诊断：不影响事件、结果和退出码。行的写法见 `05-runtime-driver.md#diagnostics`。
pub trait Diagnostics: Send + Sync {
    /// 交一行诊断，不带换行符。
    fn line(&self, text: &str);
}

/// 默认的时钟（RT1）：系统时间。`impl Clock` 在 `links.rs`。
#[derive(Debug, Clone, Copy, Default)]
pub struct SystemClock;

/// 默认的编号生成器（RT1）：生成符合 G12 的随机编号。`impl IdGen` 在 `links.rs`。
#[derive(Debug, Clone, Copy, Default)]
pub struct RandomIds;

/// 默认的秘密来源（RT1）：读环境变量。`impl Secrets` 在 `links.rs`。
#[derive(Debug, Clone, Copy, Default)]
pub struct EnvSecrets;

/// 运行时自己可配的几个数（R7、R10、3.9、SEC12）。运行时不读文件，由调用方从配置里取好交进来（第 2 节）。内容块的两个上限
/// 不在这里：由 Store 把关，造 Store 时给（D1、SEC12）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RuntimeOptions {
    /// 各扩展在配置里的那张表 `[ext.<名字>]`，原样：装配时交给那个扩展（`AssembleCtx.config`，R17）；钩子超时取其中的 `timeout_ms`，没写的用 30000（R7、5.5）。
    pub ext: BTreeMap<String, Json>,
    /// `Abort` 时等工具回来的宽限（毫秒），默认 2000（R10、RT10）。
    pub abort_grace_ms: u64,
    /// 给模型看的截断上限：`[limits] tool_output_max_lines`、`tool_output_max_bytes`（3.9、SEC12）。
    pub truncate: TruncateLimits,
}

/// 构造运行时要给的东西（RT1、4.4）：名字表、运行时要读的两张文件表、时钟、编号生成器、秘密来源、可配的数。
pub struct RuntimeParts {
    /// 6 张代码类的表（5.1）。
    pub registry: Registry,
    /// 模型表（5.2）：按 `Names.model` 取条目，按条目的 `protocol` 取 Provider。
    pub models: Table<ModelEntry>,
    /// 提示词表（5.2）：装配时取 `system`（4.4）。
    pub prompts: Table<String>,
    /// 时钟（RT1）。
    pub clock: Arc<dyn Clock>,
    /// 编号生成器（RT1）。
    pub ids: Arc<dyn IdGen>,
    /// 秘密来源（RT1）。
    pub secrets: Arc<dyn Secrets>,
    /// 诊断出口（第 7 节 `--debug`）；`None` 就不出诊断。
    pub diagnostics: Option<Arc<dyn Diagnostics>>,
    /// 可配的数。
    pub options: RuntimeOptions,
}

/// 运行时共享的部分（4.2、RT1）：`Runtime` 和 `LiveRuntimeLink` 共用；会话表由 `Mutex` 护着，不跨 `.await` 拿着。
struct Shared {
    /// 6 张代码类的表（5.1）。
    registry: Arc<Registry>,
    /// 模型表（5.2）。
    models: Arc<Table<ModelEntry>>,
    /// 提示词表（5.2）。
    prompts: Table<String>,
    /// 时钟（RT1）。
    clock: Arc<dyn Clock>,
    /// 编号生成器（RT1）。
    ids: Arc<dyn IdGen>,
    /// 秘密来源（RT1）。
    secrets: Arc<dyn Secrets>,
    /// 诊断出口（第 7 节 `--debug`）。
    diagnostics: Option<Arc<dyn Diagnostics>>,
    /// 可配的数。
    options: RuntimeOptions,
    /// 会话表：编号 → 占位或 `Session`（4.2）。
    sessions: Mutex<SessionTable>,
}

/// 会话表（4.2）：每一项带一个代号；占位换成 `Session` 时代号不变。
struct SessionTable {
    /// 编号 → 表项。
    entries: BTreeMap<SessionId, Slot>,
    /// 只增不减的计数器，每放一项取一个新的（4.2）。
    next_gen: u64,
}

/// 会话表的一项（4.2）：占位（`session` 为 `None`）或 `Session`。
struct Slot {
    /// 代号。
    gen: u64,
    /// `None` 是占位，`Some` 是已打开的会话。
    session: Option<Session>,
}

impl SessionTable {
    /// 放一个占位，返回它的代号（4.2）。
    fn reserve(&mut self, id: &SessionId) -> u64 {
        let gen = self.next_gen;
        self.next_gen += 1;
        self.entries.insert(id.clone(), Slot { gen, session: None });
        gen
    }

    /// 编号在不在表里（占位也算）。
    fn contains(&self, id: &SessionId) -> bool {
        self.entries.contains_key(id)
    }

    /// 占位换成 `Session`：编号还在、代号一样才换（4.2）。
    fn replace(&mut self, id: &SessionId, gen: u64, session: Session) {
        if let Some(slot) = self.entries.get_mut(id) {
            if slot.gen == gen {
                slot.session = Some(session);
            }
        }
    }

    /// 按代号去掉：编号还在、代号一样才去掉（4.2）。
    fn remove_by_gen(&mut self, id: &SessionId, gen: u64) {
        let matches = self.entries.get(id).is_some_and(|slot| slot.gen == gen);
        if matches {
            self.entries.remove(id);
        }
    }

    /// 取一个已打开的会话的克隆；占位或没有是 `None`。
    fn get_session(&self, id: &SessionId) -> Option<Session> {
        self.entries.get(id).and_then(|slot| slot.session.clone())
    }
}

/// 占位守卫（4.2）：`start`、`open` 放占位的同时造一个，出错返回或 future 被丢掉时按代号去掉占位。
struct PlaceholderGuard {
    /// 共享部分（`Arc` 的克隆）。
    shared: Arc<Shared>,
    /// 编号。
    id: SessionId,
    /// 代号。
    gen: u64,
    /// 为真才在 `Drop` 时去掉占位；成功放回 `Session` 后置成 `false`。
    armed: bool,
}

impl Drop for PlaceholderGuard {
    fn drop(&mut self) {
        if self.armed {
            lock_unpoisoned(&self.shared.sessions).remove_by_gen(&self.id, self.gen);
        }
    }
}

/// 运行时（4.2）：开会话、重新打开会话、列会话。
#[non_exhaustive]
pub struct Runtime {
    /// 共享的部分。
    shared: Arc<Shared>,
}

/// `build_ctx` 的输入（R9）：会话、存储、环境、日志、状态、装配结果和可配项。
struct BuildCtx<'a> {
    session: &'a SessionId,
    store: Arc<dyn Store>,
    env: Arc<dyn Env>,
    log: Arc<Vec<Event>>,
    state: Arc<State>,
    assembled: &'a Assembled,
    names: &'a Names,
    entry: ModelEntry,
    model: String,
    effort: Option<Effort>,
    ask: AskMode,
    mailbox: &'a mpsc::Sender<Mail>,
}

impl Runtime {
    /// 构造运行时（RT1）。
    pub fn new(parts: RuntimeParts) -> Runtime {
        let shared = Arc::new(Shared {
            registry: Arc::new(parts.registry),
            models: Arc::new(parts.models),
            prompts: parts.prompts,
            clock: parts.clock,
            ids: parts.ids,
            secrets: parts.secrets,
            diagnostics: parts.diagnostics,
            options: parts.options,
            sessions: Mutex::new(SessionTable {
                entries: BTreeMap::new(),
                next_gen: 0,
            }),
        });
        Runtime { shared }
    }

    /// 调用 1：开一个新会话；按名字装配，记进 `SessionStarted.names`（4.4、R15）。
    ///
    /// 编号已经在、但日志是空的会话（上次 `start` 做到一半进程没了），照新会话接着开；日志不空才是 `Store(Exists{id})`。
    pub async fn start(&self, cfg: SessionConfig) -> Result<Session, RuntimeError> {
        self.start_inner(cfg).await.map(|(session, _)| session)
    }

    /// `start` 的实现；多返回一个编号给 `LiveRuntimeLink::start`（4.2、R3）。
    async fn start_inner(&self, cfg: SessionConfig) -> Result<(Session, SessionId), RuntimeError> {
        // 1. 编号。
        let id = match &cfg.id {
            Some(id) => id.clone(),
            None => self.shared.ids.session_id(),
        };
        // 2. 查编号格式。
        if !is_session_id(&id.0) {
            return Err(RuntimeError::Store(StoreError::BadSessionId { id: id.0 }));
        }
        // 3. 占位 + 守卫。
        let gen = {
            let mut table = lock_unpoisoned(&self.shared.sessions);
            if table.contains(&id) {
                return Err(RuntimeError::Store(StoreError::Locked { id }));
            }
            table.reserve(&id)
        };
        let mut guard = PlaceholderGuard {
            shared: Arc::clone(&self.shared),
            id: id.clone(),
            gen,
            armed: true,
        };
        // 4–9. 按名字查表。
        let store_impl = self
            .shared
            .registry
            .stores
            .get(&cfg.store)
            .cloned()
            .ok_or_else(|| RuntimeError::UnknownName {
                table: "stores".to_string(),
                name: cfg.store.clone(),
            })?;
        let entry = self
            .shared
            .models
            .get(&cfg.names.model)
            .cloned()
            .ok_or_else(|| RuntimeError::UnknownName {
                table: "models".to_string(),
                name: cfg.names.model.clone(),
            })?;
        if self
            .shared
            .registry
            .providers
            .get(&entry.protocol)
            .is_none()
        {
            return Err(RuntimeError::UnknownName {
                table: "providers".to_string(),
                name: entry.protocol.clone(),
            });
        }
        if self.shared.registry.envs.get(&cfg.names.env).is_none() {
            return Err(RuntimeError::UnknownName {
                table: "envs".to_string(),
                name: cfg.names.env.clone(),
            });
        }
        if self
            .shared
            .registry
            .compactors
            .get(&cfg.names.compactor)
            .is_none()
        {
            return Err(RuntimeError::UnknownName {
                table: "compactors".to_string(),
                name: cfg.names.compactor.clone(),
            });
        }
        let effort = parse_effort(&cfg.names)?;
        // 10. Env。
        let env_factory = self.shared.registry.envs.get(&cfg.names.env).unwrap();
        let env = env_factory(&cfg.root, &cfg.ro_roots).map_err(RuntimeError::Env)?;
        let root = env
            .root()
            .to_str()
            .ok_or_else(|| {
                RuntimeError::Env(EnvError::Unavailable {
                    message: format!(
                        "the session root is not valid UTF-8: {}",
                        env.root().to_string_lossy()
                    ),
                })
            })?
            .to_string();
        // 11. 装配。
        let assembled = assemble(
            &self.shared.registry,
            &self.shared.prompts,
            &self.shared.options.ext,
            &id,
            &cfg.names,
            env.clone(),
            &cfg.ro_roots,
            &[],
        )
        .await?;
        let warnings = assembled.warnings.clone();
        // 12. 建会话。
        let existed = match store_impl.create(&id).await {
            Ok(()) => false,
            Err(StoreError::Exists { .. }) => true,
            Err(e) => return Err(RuntimeError::Store(e)),
        };
        // 13. 拿锁、查是不是空会话。
        let lock = store_impl.lock(&id).await.map_err(RuntimeError::Store)?;
        if existed {
            let existing = store_impl.read(&id, 1).await.map_err(RuntimeError::Store)?;
            if !existing.is_empty() {
                return Err(RuntimeError::Store(StoreError::Exists { id }));
            }
        }
        // 14. 装配记录的两个内容块。
        let system_blob = store_impl
            .put_blob(
                &id,
                assembled.system.as_bytes(),
                BlobMeta {
                    media_type: "text/plain".to_string(),
                },
            )
            .await
            .map_err(RuntimeError::Store)?;
        let tool_specs: Vec<ToolSpec> = assembled.tools.values().map(|t| t.spec()).collect();
        let tools_json = serde_json::to_vec(&tool_specs).map_err(|e| {
            RuntimeError::Store(StoreError::Io {
                message: e.to_string(),
            })
        })?;
        let tools_blob = store_impl
            .put_blob(
                &id,
                &tools_json,
                BlobMeta {
                    media_type: "application/json".to_string(),
                },
            )
            .await
            .map_err(RuntimeError::Store)?;
        // 15. 信箱和上下文。
        let (mailbox, inbox) = mpsc::channel(64);
        let ctx = self.build_ctx(BuildCtx {
            session: &id,
            store: store_impl,
            env,
            log: Arc::new(Vec::new()),
            state: Arc::new(State::new()),
            assembled: &assembled,
            names: &cfg.names,
            entry,
            model: cfg.names.model.clone(),
            effort,
            ask: cfg.ask,
            mailbox: &mailbox,
        });
        // 16. 第一条事件和装配输入。
        let started = Event {
            v: LOG_VERSION,
            seq: 1,
            at_ms: self.shared.clock.now_ms(),
            body: EventBody::SessionStarted {
                session: id.clone(),
                root,
                names: cfg.names.clone(),
                limits: cfg.limits.clone(),
                labels: cfg.labels.clone(),
            },
        };
        let inputs = vec![Input::CustomEmit {
            owner: "runtime".to_string(),
            kind: KIND_ASSEMBLY.to_string(),
            data: json!({"system": system_blob, "tools": tools_blob}),
        }];
        // 17. 起驱动。
        let on_exit_id = id.clone();
        let on_exit_gen = gen;
        let weak = Arc::downgrade(&self.shared);
        let on_exit = Box::new(move || {
            if let Some(shared) = weak.upgrade() {
                lock_unpoisoned(&shared.sessions).remove_by_gen(&on_exit_id, on_exit_gen);
            }
        });
        let session = spawn(DriverStart {
            ctx,
            lock,
            mailbox,
            inbox,
            started: Some(started),
            inputs,
            clock: self.shared.clock.clone(),
            on_exit,
        })
        .await?;
        // 18. 占位换成 Session，解除守卫。
        session.core.record_warnings(warnings);
        {
            let mut table = lock_unpoisoned(&self.shared.sessions);
            table.replace(&id, gen, session.clone());
        }
        guard.armed = false;
        Ok((session, id))
    }

    /// 调用 2：重新打开会话；用 `SessionStarted.root` 重建 Env，按记下的名字重新装配，然后发 `Recover`（4.4、T14）。
    pub async fn open(
        &self,
        store: &str,
        id: &SessionId,
        over: Overrides,
    ) -> Result<Session, RuntimeError> {
        self.open_inner(store, id, over)
            .await
            .map(|(session, _)| session)
    }

    /// `open` 的实现；多返回一个编号给 `LiveRuntimeLink::open`（4.2、R3）。
    async fn open_inner(
        &self,
        store: &str,
        id: &SessionId,
        over: Overrides,
    ) -> Result<(Session, SessionId), RuntimeError> {
        // 1. 查编号格式。
        if !is_session_id(&id.0) {
            return Err(RuntimeError::Store(StoreError::BadSessionId {
                id: id.0.clone(),
            }));
        }
        // 2. 占位 + 守卫。
        let gen = {
            let mut table = lock_unpoisoned(&self.shared.sessions);
            if table.contains(id) {
                return Err(RuntimeError::Store(StoreError::Locked { id: id.clone() }));
            }
            table.reserve(id)
        };
        let mut guard = PlaceholderGuard {
            shared: Arc::clone(&self.shared),
            id: id.clone(),
            gen,
            armed: true,
        };
        // 3. 存储。
        let store_impl = self
            .shared
            .registry
            .stores
            .get(store)
            .cloned()
            .ok_or_else(|| RuntimeError::UnknownName {
                table: "stores".to_string(),
                name: store.to_string(),
            })?;
        // 4. 拿写锁。
        let lock = store_impl.lock(id).await.map_err(RuntimeError::Store)?;
        // 5. 读日志。
        let log = store_impl.read(id, 1).await.map_err(RuntimeError::Store)?;
        // 6. 第一条必须是 SessionStarted。
        let Some(first) = log.first() else {
            return Err(RuntimeError::Store(StoreError::Corrupt {
                message: "the session has no SessionStarted event".to_string(),
            }));
        };
        let EventBody::SessionStarted { root, .. } = &first.body else {
            return Err(RuntimeError::Store(StoreError::Corrupt {
                message: "the session has no SessionStarted event".to_string(),
            }));
        };
        // 6 的后半句：调用方期望的根和日志里的根不一样（或日志里的目录已经不在）就不开。
        if let Some(want) = &over.root {
            let logged = Path::new(root);
            match crate::os::real_path(logged) {
                Ok(real) if real == *want => {}
                _ => {
                    return Err(RuntimeError::WrongRoot {
                        session_root: crate::os::display_path(logged),
                        cwd_root: crate::os::display_path(want),
                    });
                }
            }
        }
        // 7. 折叠。
        let mut state = State::new();
        for event in &log {
            state = evolve(state, event);
        }
        // 8. 当前模型 + 换模型。
        let mut current = current_model(&log).unwrap_or_else(|| state.names.model.clone());
        let mut model_switch = None;
        if let Some(m) = &over.model {
            if *m != current {
                if self.shared.models.get(m).is_none() {
                    return Err(RuntimeError::UnknownName {
                        table: "models".to_string(),
                        name: m.clone(),
                    });
                }
                model_switch = Some((current.clone(), m.clone()));
                current = m.clone();
            }
        }
        // 9. 按当前条目和记下的名字查表。
        let mut names = state.names.clone();
        names.model = current.clone();
        let entry =
            self.shared
                .models
                .get(&current)
                .cloned()
                .ok_or_else(|| RuntimeError::UnknownName {
                    table: "models".to_string(),
                    name: current.clone(),
                })?;
        if self
            .shared
            .registry
            .providers
            .get(&entry.protocol)
            .is_none()
        {
            return Err(RuntimeError::UnknownName {
                table: "providers".to_string(),
                name: entry.protocol.clone(),
            });
        }
        if self.shared.registry.envs.get(&names.env).is_none() {
            return Err(RuntimeError::UnknownName {
                table: "envs".to_string(),
                name: names.env.clone(),
            });
        }
        if self
            .shared
            .registry
            .compactors
            .get(&names.compactor)
            .is_none()
        {
            return Err(RuntimeError::UnknownName {
                table: "compactors".to_string(),
                name: names.compactor.clone(),
            });
        }
        let effort = parse_effort(&names)?;
        // 10. Env。
        let env_factory = self.shared.registry.envs.get(&names.env).unwrap();
        let env = env_factory(Path::new(root), &over.ro_roots).map_err(RuntimeError::Env)?;
        // 11. 装配。
        let assembled = assemble(
            &self.shared.registry,
            &self.shared.prompts,
            &self.shared.options.ext,
            id,
            &names,
            env.clone(),
            &over.ro_roots,
            &log,
        )
        .await?;
        let warnings = assembled.warnings.clone();
        // 12. 装配记录的两个内容块。
        let system_blob = store_impl
            .put_blob(
                id,
                assembled.system.as_bytes(),
                BlobMeta {
                    media_type: "text/plain".to_string(),
                },
            )
            .await
            .map_err(RuntimeError::Store)?;
        let tool_specs: Vec<ToolSpec> = assembled.tools.values().map(|t| t.spec()).collect();
        let tools_json = serde_json::to_vec(&tool_specs).map_err(|e| {
            RuntimeError::Store(StoreError::Io {
                message: e.to_string(),
            })
        })?;
        let tools_blob = store_impl
            .put_blob(
                id,
                &tools_json,
                BlobMeta {
                    media_type: "application/json".to_string(),
                },
            )
            .await
            .map_err(RuntimeError::Store)?;
        // 13. 信箱和上下文。
        let (mailbox, inbox) = mpsc::channel(64);
        let ctx = self.build_ctx(BuildCtx {
            session: id,
            store: store_impl,
            env,
            log: Arc::new(log),
            state: Arc::new(state),
            assembled: &assembled,
            names: &names,
            entry,
            model: current.clone(),
            effort,
            ask: over.ask,
            mailbox: &mailbox,
        });
        // 14. 装配输入、换模型输入、Recover。
        let mut inputs = vec![Input::CustomEmit {
            owner: "runtime".to_string(),
            kind: KIND_ASSEMBLY.to_string(),
            data: json!({"system": system_blob, "tools": tools_blob}),
        }];
        if let Some((from, to)) = model_switch {
            inputs.push(Input::CustomEmit {
                owner: "runtime".to_string(),
                kind: KIND_MODEL_SWITCH.to_string(),
                data: json!({"from": from, "to": to}),
            });
        }
        inputs.push(Input::Recover);
        // 15. 起驱动，占位换成 Session。
        let on_exit_id = id.clone();
        let on_exit_gen = gen;
        let weak = Arc::downgrade(&self.shared);
        let on_exit = Box::new(move || {
            if let Some(shared) = weak.upgrade() {
                lock_unpoisoned(&shared.sessions).remove_by_gen(&on_exit_id, on_exit_gen);
            }
        });
        let session = spawn(DriverStart {
            ctx,
            lock,
            mailbox,
            inbox,
            started: None,
            inputs,
            clock: self.shared.clock.clone(),
            on_exit,
        })
        .await?;
        session.core.record_warnings(warnings);
        {
            let mut table = lock_unpoisoned(&self.shared.sessions);
            table.replace(id, gen, session.clone());
        }
        guard.armed = false;
        Ok((session, id.clone()))
    }

    /// 调用 3：列出某个存储里的全部会话（4.2、R15，`openagent sessions`）。
    pub async fn list(&self, store: &str) -> Result<Vec<SessionMeta>, RuntimeError> {
        let store_impl =
            self.shared
                .registry
                .stores
                .get(store)
                .ok_or_else(|| RuntimeError::UnknownName {
                    table: "stores".to_string(),
                    name: store.to_string(),
                })?;
        store_impl.list().await.map_err(RuntimeError::Store)
    }

    /// 造执行器的上下文 `EffectCtx`（R9）；`mailbox` 的弱引用交给 `Emitter`（R3）。
    fn build_ctx(&self, input: BuildCtx<'_>) -> EffectCtx {
        let BuildCtx {
            session,
            store,
            env,
            log,
            state,
            assembled,
            names,
            entry,
            model,
            effort,
            ask,
            mailbox,
        } = input;
        let compactor = self
            .shared
            .registry
            .compactors
            .get(&names.compactor)
            .unwrap()
            .clone();
        let provider = self
            .shared
            .registry
            .providers
            .get(&entry.protocol)
            .unwrap()
            .clone();
        let mut tools = BTreeMap::new();
        for (name, tool) in &assembled.tools {
            let owner = assembled
                .owners
                .get(name)
                .cloned()
                .unwrap_or_else(|| name.clone());
            tools.insert(
                name.clone(),
                ToolSlot {
                    tool: tool.clone(),
                    emit: Emitter {
                        link: Arc::new(LiveEmitLink {
                            owner,
                            mailbox: mailbox.downgrade(),
                        }),
                    },
                },
            );
        }
        let mut extensions = Vec::new();
        for ext in &assembled.extensions {
            let name = ext.name().to_string();
            let timeout_ms = self
                .shared
                .options
                .ext
                .get(&name)
                .and_then(|json| json.get("timeout_ms"))
                .and_then(|v| v.as_u64())
                .filter(|v| *v > 0)
                .unwrap_or(30_000);
            extensions.push(ExtSlot {
                name,
                ext: ext.clone(),
                timeout_ms,
            });
        }
        let model_caller: ModelCallerFactory = {
            let registry = self.shared.registry.clone();
            let models = self.shared.models.clone();
            let secrets = self.shared.secrets.clone();
            let current = model.clone();
            let store = store.clone();
            let session = session.clone();
            Arc::new(move |cancel: CancelToken| ModelCaller {
                link: Arc::new(LiveModelLink {
                    registry: registry.clone(),
                    models: models.clone(),
                    current: current.clone(),
                    secrets: secrets.clone(),
                    effort,
                    cancel,
                    blobs: Blobs::new(store.clone(), session.clone()),
                }),
            })
        };
        EffectCtx {
            session: session.clone(),
            store,
            env,
            log,
            state,
            system: assembled.system.clone(),
            tools: Arc::new(tools),
            extensions: Arc::new(extensions),
            compactor,
            provider,
            model,
            entry,
            models: self.shared.models.clone(),
            secrets: self.shared.secrets.clone(),
            effort,
            model_caller,
            rt: RuntimeHandle {
                link: Arc::new(LiveRuntimeLink {
                    shared: Arc::downgrade(&self.shared),
                }),
            },
            updates: broadcast::channel(1024).0,
            diagnostics: self.shared.diagnostics.clone(),
            cancel: CancelSource::new().token(),
            abort_grace_ms: self.shared.options.abort_grace_ms,
            truncate: self.shared.options.truncate,
            ask,
            redacts: assembled.redacts,
        }
    }
}

/// 解析 `Names.effort`（4.4、R17）：`off`、`low`、`medium`、`high` 是档位，`None` 是没指定，别的报 `UnknownName`。
fn parse_effort(names: &Names) -> Result<Option<Effort>, RuntimeError> {
    match names.effort.as_deref() {
        None => Ok(None),
        Some("off") => Ok(Some(Effort::Off)),
        Some("low") => Ok(Some(Effort::Low)),
        Some("medium") => Ok(Some(Effort::Medium)),
        Some("high") => Ok(Some(Effort::High)),
        Some(other) => Err(RuntimeError::UnknownName {
            table: "effort".to_string(),
            name: other.to_string(),
        }),
    }
}

/// 日志里最后一条 `Custom{owner: "runtime", kind: "model_switch"}` 的 `data.to`（4.2、N22）；没有是 `None`。
fn current_model(log: &[Event]) -> Option<String> {
    log.iter().rev().find_map(|event| match &event.body {
        EventBody::Custom { owner, kind, data }
            if owner == "runtime" && kind == KIND_MODEL_SWITCH =>
        {
            data.get("to").and_then(|v| v.as_str()).map(str::to_string)
        }
        _ => None,
    })
}

/// 一个打开着的会话（4.2）：一个会话一个驱动任务、一个信箱（4.3）。五个方法原样转给驱动的 `Core`（`driver.rs`）。
#[derive(Clone)]
#[non_exhaustive]
pub struct Session {
    /// 会话对外的那一半：信箱的发送端、快照、停止原因、广播（4.3）。
    pub(crate) core: Arc<Core>,
}

impl Session {
    /// 调用 4：发一条消息（T1）；在跑时排队，提交时落盘（R1-6）。钩子 3 在这条消息上出错或超时：
    /// 什么都不落，返回 `Failed(Withheld{message})`（R7）。
    ///
    /// 成功时返回接受点：这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内；一条没落就是原来的最后
    /// 一条）。
    ///
    /// 调用方等结果的唯一规矩：在订阅流上读，记“见过的最大 seq”= max（读到的事件的 seq，这条订阅的 `head()`）；
    /// 见过的最大 seq 不小于接受点之后读到的第一条 `Settled` 才算数，之前读到的 `Settled` 丢掉。`Lagged` 之后重新订阅：
    /// 新订阅的 `head()` 一定不小于接受点，这时先看 `settled()`，`Some` 就是结果，`None` 接着读到第一条 `Settled`。一次
    /// 等待里又发了命令（例如收到停止信号时发的 `cancel`）被接受：接受点取大的那个。
    pub async fn send(
        &self,
        inbound: InboundDraft,
        request_id: Option<String>,
    ) -> Result<Seq, CallError> {
        self.core.send(inbound, request_id).await
    }

    /// 调用 5：继续，`Continue`、`Approval{of, decisions}` 或 `Budget{limits}`（T6、T12、T13）。
    ///
    /// 成功时返回接受点：这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内；一条没落就是原来的最后
    /// 一条）。调用方等结果的规矩同 `send`。
    pub async fn resume(&self, cause: ResumeCause) -> Result<Seq, CallError> {
        self.core.resume(cause).await
    }

    /// 调用 6：停，`Graceful`、`Now` 或 `End`（T9–T11）。
    ///
    /// 成功时返回接受点：这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内；一条没落就是原来的最后
    /// 一条）。调用方等结果的规矩同 `send`。
    pub async fn cancel(&self, mode: CancelMode) -> Result<Seq, CallError> {
        self.core.cancel(mode).await
    }

    /// 调用 7：订阅；先补 `seq >= from` 的落盘事件，再接实时的（RT8）。
    pub fn subscribe(&self, from: Seq) -> UpdateStream {
        self.core.subscribe(from)
    }

    /// 只读查询：当前对外状态（R15，不算在七个调用里）。
    pub fn status(&self) -> Status {
        self.core.status()
    }
}

// ───────────────────────────── 句柄背后的真实现 ─────────────────────────────
// `handles.rs` 里的 `RuntimeHandle` 只做转发，转给下面的实现（包内私有接口 `RuntimeLink`）。
// `Emitter`、`ModelCaller` 的真实现在 `links.rs`。测试件那一侧的实现在 `testkit/ctx.rs`。

/// `RuntimeHandle` 在真运行时这一侧的实现（R3）：转给本进程里的运行时，每个方法的意思见 `RuntimeHandle` 上的同名方法。
pub(crate) struct LiveRuntimeLink {
    /// 运行时共享部分的弱引用：运行时没了就 `NotOpen`（R3）。
    shared: Weak<Shared>,
}

impl LiveRuntimeLink {
    /// 从会话表取一个已打开的会话；运行时没了或查不到是 `None`。
    fn session(&self, id: &SessionId) -> Option<Session> {
        let shared = self.shared.upgrade()?;
        let table = lock_unpoisoned(&shared.sessions);
        table.get_session(id)
    }
}

#[async_trait]
impl RuntimeLink for LiveRuntimeLink {
    /// 开一个新会话，返回编号（R3、P2-A）。
    async fn start(&self, cfg: SessionConfig) -> Result<SessionId, RuntimeError> {
        let Some(shared) = self.shared.upgrade() else {
            return Err(RuntimeError::Stopped {
                message: "the runtime is gone".to_string(),
            });
        };
        let runtime = Runtime { shared };
        runtime.start_inner(cfg).await.map(|(_, id)| id)
    }

    /// 重新打开一个会话，返回编号（R3、P2-A 的 `resume` 参数）。
    async fn open(
        &self,
        store: &str,
        id: &SessionId,
        over: Overrides,
    ) -> Result<SessionId, RuntimeError> {
        let Some(shared) = self.shared.upgrade() else {
            return Err(RuntimeError::Stopped {
                message: "the runtime is gone".to_string(),
            });
        };
        let runtime = Runtime { shared };
        runtime.open_inner(store, id, over).await.map(|(_, id)| id)
    }

    /// 给本进程里打开着的会话发一条消息（R3、T1），返回 `Session::send` 给的接受点；会话没在本进程里打开是 `Failed(NotOpen)`。
    async fn send(
        &self,
        id: &SessionId,
        inbound: InboundDraft,
        request_id: Option<String>,
    ) -> Result<Seq, CallError> {
        match self.session(id) {
            Some(session) => session.send(inbound, request_id).await,
            None => Err(CallError::Failed(RuntimeError::NotOpen { id: id.clone() })),
        }
    }

    /// 让会话接着做，只发 `Resume{Continue}`（R3、T12），返回 `Session::resume` 给的接受点。
    async fn continue_(&self, id: &SessionId) -> Result<Seq, CallError> {
        match self.session(id) {
            Some(session) => session.resume(ResumeCause::Continue).await,
            None => Err(CallError::Failed(RuntimeError::NotOpen { id: id.clone() })),
        }
    }

    /// 停一个会话（R3、T9–T11），返回 `Session::cancel` 给的接受点。
    async fn cancel(&self, id: &SessionId, mode: CancelMode) -> Result<Seq, CallError> {
        match self.session(id) {
            Some(session) => session.cancel(mode).await,
            None => Err(CallError::Failed(RuntimeError::NotOpen { id: id.clone() })),
        }
    }

    /// 订阅一个会话（R3、RT8）。
    fn subscribe(&self, id: &SessionId, from: Seq) -> Result<UpdateStream, RuntimeError> {
        match self.session(id) {
            Some(session) => Ok(session.subscribe(from)),
            None => Err(RuntimeError::NotOpen { id: id.clone() }),
        }
    }

    /// 查一个会话的对外状态（R3、R15）。
    fn status(&self, id: &SessionId) -> Result<Status, RuntimeError> {
        match self.session(id) {
            Some(session) => Ok(session.status()),
            None => Err(RuntimeError::NotOpen { id: id.clone() }),
        }
    }
}

/// 开会话的参数（4.2 `start`、R15、G5）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SessionConfig {
    /// 调用方指定的会话编号；没有就由编号生成器生成（R15、3.1、G12）。
    pub id: Option<SessionId>,
    /// 存储表里的名字。
    pub store: String,
    /// 工作目录（Env 的根），记进 `SessionStarted.root`（3.3）。
    pub root: PathBuf,
    /// 只读根：可信层的 skill 目录、可信的配置目录和项目的 `.git`（清单和顺序由调用方定，命令行的见 `11-cli.md#open` 第 10 步）。交给 Env，也原样放进各扩展的 `AssembleCtx.ro_roots`；不记在日志里（G5）。
    pub ro_roots: Vec<PathBuf>,
    /// 装配用到的名字，记进 `SessionStarted.names`（4.4）。
    pub names: Names,
    /// 预算上限，记进 `SessionStarted.limits`（3.3）。
    pub limits: Limits,
    /// 标签，记进 `SessionStarted.labels`（3.3）。
    pub labels: Labels,
    /// 钩子 2 汇总是 `Ask` 时怎么办（G6、R11 第 4 步）；不记在日志里，重新打开时由 `Overrides.ask` 重新给。
    pub ask: AskMode,
}

/// 重新打开时能改的和要重新给的（4.2 `open`、4.4、G5）：中途只有模型能换（N22）；根目录改不了（3.3）。
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct Overrides {
    /// 换模型；记成 `Custom{owner="runtime", kind=KIND_MODEL_SWITCH}`（N22）。
    pub model: Option<String>,
    /// 只读根：可信层的 skill 目录、可信的配置目录和项目的 `.git`（清单和顺序由调用方定，命令行的见 `11-cli.md#open` 第 10 步）。交给 Env，也原样放进各扩展的 `AssembleCtx.ro_roots`；不在日志里，重新打开时要重新给（G5）。
    pub ro_roots: Vec<PathBuf>,
    /// 钩子 2 汇总是 `Ask` 时怎么办，不在日志里，重新打开时要重新给（G6、R11 第 4 步）。
    pub ask: AskMode,
    /// 调用方期望的项目根（已经是真实路径）。`None` 不查，给嵌入的调用方。
    pub root: Option<PathBuf>,
}

/// 钩子 2 汇总是 `Ask` 时怎么办（G6、R11 第 4 步）：`suspend | deny`，默认 `suspend`。
/// 闸门执行器第 4 步读它；agent-std 的权限档 `ask` 键用同一个类型，命令行把权限档里的值传进 `SessionConfig.ask`。
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "lowercase")]
pub enum AskMode {
    /// 停下等批准（默认）。
    #[default]
    Suspend,
    /// 按拒绝，理由固定为 `approval is not available in this session`（G6）。
    Deny,
}

/// `send`、`resume`、`cancel`（`Session` 上的和 `RuntimeHandle` 上的）的错误（4.2）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CallError {
    /// 内核拒绝（T16），什么都没落。
    Rejected(Reject),
    /// 运行时出错：钩子 3 在 `send` 上失败（R7）、会话已经停掉（R13）、会话没在本进程里打开等。
    Failed(RuntimeError),
}

/// 运行时的错误（4.2、R13、R14、4.4、第 8 节）。
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum RuntimeError {
    /// 存储出错，含 `Locked`（RT11）、`UnsupportedLogVersion`（S6）、`BadSessionId`（G12）。
    Store(StoreError),
    /// 指定的 Env 起不来，会话不开（R14）。
    Env(EnvError),
    /// 名字表里查不到（4.4、5.3 规矩 4）。
    UnknownName {
        /// 哪张表。
        table: String,
        /// 查不到的名字。
        name: String,
    },
    /// 装配失败，报出是哪个扩展（第 8 节：MCP 服务起不来或握手超时）。
    Assemble {
        /// 扩展名。
        name: String,
        /// 原因。
        message: String,
    },
    /// 会话已经停掉（R13：append 失败），只能重新 `open`。
    Stopped {
        /// 原因。
        message: String,
    },
    /// 这个会话没在本进程里打开（句柄用，RT11）。
    NotOpen {
        /// 会话编号。
        id: SessionId,
    },
    /// 钩子 3 在 send 进来的内容上出错（R7），什么都没落。
    Withheld {
        /// 原因。
        message: String,
    },
    /// 日志里的会话根和调用方期望的项目根不一样（`open`）。
    WrongRoot {
        /// 日志里的 `SessionStarted.root`，`os::display_path` 出来的文字。
        session_root: String,
        /// 调用方期望的根，`os::display_path` 出来的文字。
        cwd_root: String,
    },
}
