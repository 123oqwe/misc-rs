//! 运行时自己的具体小类型（R1、R3、R16、R21、RT6）：三个出口和它们的接收端、内容块口、发 `CustomEmit` 的口、
//! 取消信号、压缩器调模型的口、给工具的运行时句柄，以及 `ToolCtx::add_usage`。接口里只按值传它们，参数里没有 `&dyn`（R1）。
//! 另有各 Store 实现共用的会话编号检查 `is_session_id` 和内容块 hash 的格式检查 `is_blob_hash`（G12）。
//! 它们都是 `Send + Sync + 'static`，能克隆的克隆出来共用同一份（出口的克隆交进同一个接收端）。
//!
//! 这个文件是真实现，冻结。能自成一体的自成一体：三个出口、取消信号、`Blobs`、`add_usage`。要真运行时才能做的
//! （`Emitter`、`ModelCaller`、`RuntimeHandle`）只做转发，转给包内私有的接口 `EmitLink`、`ModelLink`、`RuntimeLink`：
//! 真运行时那一侧的实现 `EmitLink`、`ModelLink` 在 `links.rs`，`RuntimeLink` 在 `runtime.rs`；测试件那一侧的实现在
//! `testkit/ctx.rs`。
//!
//! 三个出口的语义（R1）：
//! - `DeltaSink`（模型增量）、`ProgressSink`（工具进度）：不保证送达，发送方永不阻塞（交东西的方法不是 `async`）。
//!   没被取走的攒满了，再交一条就丢掉最旧的那条；接收端已经丢了，交进来的直接丢掉。里面是 tokio 的 `broadcast` 发送端。
//! - `OutputSink`（`Env::exec` 的进程输出）：不丢，有界，攒满了 `output` 就等，等到接收端取走一段（有背压）；
//!   接收端已经丢了，`output` 直接返回，这段丢掉，不 panic。里面是 tokio 的有界 `mpsc` 发送端。
//!   理由：MCP 走 stdio，一个字节都不能丢；界面上的进度丢几条没关系。
//!
//! 三个 `channel` 的 `capacity`：先夹在 1 到 65536 之间（0 按 1 算，大于 65536 按 65536 算）。两个可丢的出口再向上取到
//! 2 的幂（3 按 4 算，5 按 8 算），能攒的条数就是取完的数。`OutputSink` 不取整，能攒的段数就是夹完的数。

use std::collections::BTreeMap;
use std::ops::Range;
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};

use async_trait::async_trait;
use tokio::sync::{broadcast, mpsc, watch};

use agent_kernel::{
    BlobRef, Block, CancelMode, EventBody, GoneReason, InboundDraft, Json, Reject, Seq, SessionId,
    Status, Usage,
};

use crate::runtime::{CallError, Overrides, RuntimeError, SessionConfig};
use crate::subscribe::UpdateStream;
use crate::traits::{
    BlobMeta, BlobRead, ModelDelta, ModelError, ModelMessage, ModelResponse, OutputStream, Store,
    StoreError, ToolCtx,
};

/// 三个出口 `capacity` 的上限（见文件开头）。
const MAX_CAPACITY: usize = 65536;

/// 把 `capacity` 夹在 1 到 `MAX_CAPACITY` 之间（`OutputSink` 用这个数）。
fn clamp_capacity(capacity: usize) -> usize {
    capacity.clamp(1, MAX_CAPACITY)
}

/// 两个可丢出口的实际容量：夹完再向上取到 2 的幂。`MAX_CAPACITY` 本身是 2 的幂，所以结果不超过它。
fn lossy_capacity(capacity: usize) -> usize {
    clamp_capacity(capacity).next_power_of_two()
}

/// 从可丢出口的接收端取下一条：因为满了被丢掉的（`Lagged`）跳过；发送端全丢了且取完了给 `None`。
async fn lossy_recv<T: Clone>(rx: &mut broadcast::Receiver<T>) -> Option<T> {
    loop {
        match rx.recv().await {
            Ok(value) => return Some(value),
            Err(broadcast::error::RecvError::Lagged(_)) => continue,
            Err(broadcast::error::RecvError::Closed) => return None,
        }
    }
}

/// 拿 `std::sync::Mutex` 的锁；别的线程拿着锁时 panic 过（锁被毒化）也照样拿。
///
/// 包内用：这个文件和 `testkit/` 里锁住的都只是一份数据，改的时候不会半途 panic，毒化不代表数据坏了。
/// 拿到的锁一律不跨 `.await` 持有。
pub(crate) fn lock_unpoisoned<T>(mutex: &Mutex<T>) -> MutexGuard<'_, T> {
    mutex.lock().unwrap_or_else(PoisonError::into_inner)
}

/// `hash` 是不是 64 位小写十六进制（G12：内容块的 hash 的格式）。
///
/// 内容块 hash 的格式只在这里写一处：`Blobs`、每个 Store 实现（真的和测试件的）都调它，不合的报 `StoreError::BadBlobHash{hash}`。
pub fn is_blob_hash(hash: &str) -> bool {
    hash.len() == 64
        && hash
            .bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

/// `text` 能不能当会话编号（G12）。能，要同时满足两条：
/// - 匹配 `[a-z0-9][a-z0-9_-]{0,63}`：只许小写字母、数字、`_`、`-`，1 到 64 个字符，第一个是字母或数字。
/// - 不是 Windows 的保留设备名：整个编号交给 `os::is_windows_device_name` 判断，清单见那里。整个编号等于其中一个才算，
///   `con1`、`com10`、`null`、`aux-1` 都能用。在每个系统上都这样查，会话目录才能在不同系统的机器之间拷来拷去。
///
/// 会话编号的格式只在这里写一处：每个 Store 实现（真的和测试件的）都调它，不合的报 `StoreError::BadSessionId{id}`。
pub fn is_session_id(text: &str) -> bool {
    let lower_or_digit = |b: u8| b.is_ascii_lowercase() || b.is_ascii_digit();
    text.len() <= 64
        && text.bytes().next().is_some_and(lower_or_digit)
        && text
            .bytes()
            .all(|b| lower_or_digit(b) || b == b'_' || b == b'-')
        && !crate::os::is_windows_device_name(text)
}

// ───────────────────────────── 模型增量的出口 ─────────────────────────────

/// 模型增量的出口（R1、R16）：放在 `ModelRequest.sink` 里，Provider 边收边交。可克隆，`Send + Sync + 'static`。
///
/// 不保证送达，`delta` 永不阻塞：攒满了丢最旧的，接收端不在了直接丢（见文件开头）。
/// 谁造：真运行时调模型前用 `DeltaSink::channel` 建一对，边调边从 `DeltaReceiver` 取；测 Provider 用
/// `testkit::delta_sink`（不丢，全记下）。要一个什么都不收的出口：`DeltaSink::channel(1).0`（接收端随即丢掉）。
#[derive(Clone)]
#[non_exhaustive]
pub struct DeltaSink {
    /// 交到哪里。
    pub(crate) out: DeltaOut,
}

/// `DeltaSink` 交到哪里。
#[derive(Clone)]
pub(crate) enum DeltaOut {
    /// 可丢的通道（文件开头的语义）。
    Channel(broadcast::Sender<ModelDelta>),
    /// 测试件：不丢，按到达顺序全记下（`testkit::delta_sink`）。
    #[cfg(feature = "testkit")]
    Log(Arc<Mutex<Vec<ModelDelta>>>),
}

impl DeltaSink {
    /// 建一对出口和接收端（R1）。`capacity` 的算法见文件开头：能攒的条数是夹到 1–65536 再向上取到 2 的幂的数。
    pub fn channel(capacity: usize) -> (DeltaSink, DeltaReceiver) {
        let (tx, rx) = broadcast::channel(lossy_capacity(capacity));
        (
            DeltaSink {
                out: DeltaOut::Channel(tx),
            },
            DeltaReceiver { rx },
        )
    }

    /// 交一条增量（R16：不落盘、不过钩子 3）。立刻返回，不等：攒满了就丢掉最旧的一条；接收端已经不在，这一条直接丢掉。
    pub fn delta(&self, delta: ModelDelta) {
        match &self.out {
            DeltaOut::Channel(tx) => {
                let _ = tx.send(delta);
            }
            #[cfg(feature = "testkit")]
            DeltaOut::Log(log) => lock_unpoisoned(log).push(delta),
        }
    }
}

/// 模型增量的接收端（R1）：和 `DeltaSink` 成对，由 `DeltaSink::channel` 建。不可克隆，只有一个。
#[non_exhaustive]
pub struct DeltaReceiver {
    /// 可丢通道的接收端。
    rx: broadcast::Receiver<ModelDelta>,
}

impl DeltaReceiver {
    /// 取下一条增量，按交进来的顺序；攒满时被丢掉的直接跳过，不报。所有 `DeltaSink`（含克隆）都丢了且已取完，给 `None`。
    /// 可以放在 `select!` 里：被丢掉的这次调用不会吞掉增量。
    pub async fn recv(&mut self) -> Option<ModelDelta> {
        lossy_recv(&mut self.rx).await
    }
}

// ───────────────────────────── 进程输出的出口 ─────────────────────────────

/// 进程输出的出口（4.1 `exec`、R1）：按值传给 `Env::exec`，可克隆，`Send + Sync + 'static`。
///
/// 不丢，有界：攒满了 `output` 就等，接收端取走一段才继续（有背压）。接收端丢了以后 `output` 直接返回，这段丢掉。
/// 谁造：工具和 MCP 客户端调 `Env::exec` 前自己用 `OutputSink::channel` 建，边跑边从 `OutputReceiver` 取；
/// bash 工具自己把读到的片段转给 `ProgressSink`。
#[derive(Clone)]
#[non_exhaustive]
pub struct OutputSink {
    /// 有界通道的发送端。
    tx: mpsc::Sender<(OutputStream, Vec<u8>)>,
}

impl OutputSink {
    /// 建一对出口和接收端（R1）：`capacity` 是最多攒几段没被取走的输出，夹在 1 到 65536 之间（0 按 1 算）；攒满了 `output` 就等。
    pub fn channel(capacity: usize) -> (OutputSink, OutputReceiver) {
        let (tx, rx) = mpsc::channel(clamp_capacity(capacity));
        (OutputSink { tx }, OutputReceiver { rx })
    }

    /// 交一段输出，按到达顺序（4.1 `exec`）。攒满了就等到有空位再返回；接收端已经丢了（含等的时候丢了），这段直接丢掉、
    /// 立刻返回，不 panic。等的时候这次调用被丢掉（比如 `select!` 的别的分支先完成），这段就没交出去。
    pub async fn output(&self, stream: OutputStream, chunk: Vec<u8>) {
        let _ = self.tx.send((stream, chunk)).await;
    }
}

/// 进程输出的接收端（R1）：和 `OutputSink` 成对，由 `OutputSink::channel` 建。不可克隆，只有一个。
#[non_exhaustive]
pub struct OutputReceiver {
    /// 有界通道的接收端。
    rx: mpsc::Receiver<(OutputStream, Vec<u8>)>,
}

impl OutputReceiver {
    /// 取下一段输出，按交进来的顺序；所有出口（含克隆）都丢了（`exec` 已返回）且已取完，给 `None`。
    /// 取走一段就空出一个位置，等着的 `output` 随即继续。可以放在 `select!` 里：被丢掉的这次调用不会吞掉输出。
    pub async fn recv(&mut self) -> Option<(OutputStream, Vec<u8>)> {
        self.rx.recv().await
    }
}

// ───────────────────────────── 工具进度的出口 ─────────────────────────────

/// 进度出口（R3、R16）：放在 `ToolCtx.progress` 里，工具的输出片段交给它，运行时转成 `Progress::ToolOutput`，不落盘。
/// 可克隆，`Send + Sync + 'static`。
///
/// 不保证送达，`output` 永不阻塞：攒满了丢最旧的，接收端不在了直接丢（见文件开头）。
/// 谁造：真运行时每次调用工具前用 `ProgressSink::channel` 建一对，从 `ProgressReceiver` 取出来、带上调用编号发给订阅方；
/// 有扩展声明 `redacts` 时（R16）给一个什么都不收的出口：`ProgressSink::channel(1).0`（接收端随即丢掉）。
/// 测工具用 `testkit::tool_ctx`（收下就丢）或 `testkit::progress_sink`（不丢，全记下）。
#[derive(Clone)]
#[non_exhaustive]
pub struct ProgressSink {
    /// 交到哪里。
    pub(crate) out: ProgressOut,
}

/// `ProgressSink` 交到哪里。
#[derive(Clone)]
pub(crate) enum ProgressOut {
    /// 可丢的通道（文件开头的语义）。
    Channel(broadcast::Sender<String>),
    /// 测试件：不丢，按到达顺序全记下（`testkit::progress_sink`）。
    #[cfg(feature = "testkit")]
    Log(Arc<Mutex<Vec<String>>>),
}

impl ProgressSink {
    /// 建一对出口和接收端（R1）。`capacity` 的算法见文件开头：能攒的条数是夹到 1–65536 再向上取到 2 的幂的数。
    pub fn channel(capacity: usize) -> (ProgressSink, ProgressReceiver) {
        let (tx, rx) = broadcast::channel(lossy_capacity(capacity));
        (
            ProgressSink {
                out: ProgressOut::Channel(tx),
            },
            ProgressReceiver { rx },
        )
    }

    /// 交一段输出（R16：不落盘、不过钩子 3）。立刻返回，不等：攒满了就丢掉最旧的一段；接收端已经不在，这一段直接丢掉。
    pub fn output(&self, text: &str) {
        match &self.out {
            ProgressOut::Channel(tx) => {
                let _ = tx.send(text.to_string());
            }
            #[cfg(feature = "testkit")]
            ProgressOut::Log(log) => lock_unpoisoned(log).push(text.to_string()),
        }
    }
}

/// 工具进度的接收端（R1）：和 `ProgressSink` 成对，由 `ProgressSink::channel` 建。不可克隆，只有一个。
#[non_exhaustive]
pub struct ProgressReceiver {
    /// 可丢通道的接收端。
    rx: broadcast::Receiver<String>,
}

impl ProgressReceiver {
    /// 取下一段输出，按交进来的顺序；攒满时被丢掉的直接跳过，不报。所有 `ProgressSink`（含克隆）都丢了且已取完，给 `None`。
    /// 可以放在 `select!` 里：被丢掉的这次调用不会吞掉输出。
    pub async fn recv(&mut self) -> Option<String> {
        lossy_recv(&mut self.rx).await
    }
}

// ───────────────────────────── 内容块口 ─────────────────────────────

/// 本会话的内容块口（R3、D1）：放在 `ToolCtx.blobs` 里。`put` 存，`get` 读（只读本会话日志里引用过的内容块，read 工具读
/// `blob:<hash>` 用）。可克隆，`Send + Sync + 'static`。
///
/// 二进制内容就从这里进系统：产生图片或别的二进制的工具先 `put`，再在结果里放 `Block::Image{blob}` 或
/// `Block::Ref{blob, preview}`；调用方要随消息带图片，先 `Blobs::new(store, session).put(..)`，再 `send`。
/// 存了但还没有被落盘的事件引用的内容块，`get` 读不出来（读成 `Gone(NotKept)`），这是有意的。同样的字节存两次，
/// 得到同一个引用。
///
/// 谁造：真运行时和测试件都用 `Blobs::new`（`testkit::tool_ctx` 里接的是传进去的 Store）。
#[derive(Clone)]
#[non_exhaustive]
pub struct Blobs {
    /// 存到哪个 Store、从哪个 Store 读。
    store: Arc<dyn Store>,
    /// 只管这个会话的。
    session: SessionId,
}

impl Blobs {
    /// 管 `store` 里会话 `session` 的内容块（D1）。
    pub fn new(store: Arc<dyn Store>, session: SessionId) -> Blobs {
        Blobs { store, session }
    }

    /// 存一个内容块到本会话（D1）：转给 `Store::put_blob(session, bytes, BlobMeta{media_type})`，结果原样返回。两个上限由
    /// Store 把关，这里不另查：超了单块上限的 `BlobTooLarge`、超了总量上限的 `BlobQuota`、会话不在的 `NotFound` 这些错误
    /// 也原样返回，由调用方自己处理（SEC12）。存好的引用要等引用它的事件落盘后才读得到，见类型的说明。
    pub async fn put(&self, bytes: &[u8], media_type: &str) -> Result<BlobRef, StoreError> {
        let meta = BlobMeta {
            media_type: media_type.to_string(),
        };
        self.store.put_blob(&self.session, bytes, meta).await
    }

    /// 读本会话的一个内容块（D1、STD4），按这个顺序：
    /// 1. `hash` 不是 64 位小写十六进制：`Err(BadBlobHash{hash})`（G12，和 `Store::get_blob` 一样）。
    /// 2. 从 Store 读本会话的整个日志（`read(session, 1)`，出错原样返回，例如会话不在是 `NotFound`），找引用了这个 hash 的块：
    ///    只看 `Inbound.content`、`AssistantMessage.content`、`ToolResult.content`、`Compacted.summary` 里的
    ///    `Block::Ref{blob}` 和 `Block::Image{blob}`，按 seq 从小到大取第一个。找不到（没引用过，包括别的会话引用过的）：
    ///    `Ok(Gone(NotKept))`。
    /// 3. 找到了：用那个块里的 `BlobRef` 调 `Store::get_blob(session, blob, range)`，结果原样返回：缺了或对不上是
    ///    `Gone(NotKept)`；`range` 的规矩就是 `get_blob` 的。
    ///
    /// 每次调用都读一遍日志，要读很多块时用 `refs` 一次查完（`load_images` 就是这样）。
    pub async fn get(&self, hash: &str, range: Option<Range<u64>>) -> Result<BlobRead, StoreError> {
        if !is_blob_hash(hash) {
            return Err(StoreError::BadBlobHash {
                hash: hash.to_string(),
            });
        }
        let refs = self.refs().await?;
        match refs.get(hash) {
            Some(blob) => self.get_ref(blob, range).await,
            None => Ok(BlobRead::Gone(GoneReason::NotKept)),
        }
    }

    /// 读一遍本会话的日志（`read(session, 1)`，出错原样返回），把每个 hash 第一次被引用时的 `BlobRef` 收成表：
    /// 只看 `Inbound.content`、`AssistantMessage.content`、`ToolResult.content`、`Compacted.summary` 里的
    /// `Block::Ref{blob}` 和 `Block::Image{blob}`，按 seq 从小到大取第一个。
    pub(crate) async fn refs(&self) -> Result<BTreeMap<String, BlobRef>, StoreError> {
        let events = self.store.read(&self.session, 1).await?;
        let mut refs = BTreeMap::new();
        for event in &events {
            let blocks: &[Block] = match &event.body {
                EventBody::Inbound { content, .. }
                | EventBody::AssistantMessage { content, .. }
                | EventBody::ToolResult { content, .. } => content,
                EventBody::Compacted { summary, .. } => summary,
                _ => &[],
            };
            for block in blocks {
                if let Block::Ref { blob, .. } | Block::Image { blob } = block {
                    refs.entry(blob.hash.clone())
                        .or_insert_with(|| blob.clone());
                }
            }
        }
        Ok(refs)
    }

    /// 直接读一个已经找到引用的内容块：`Store::get_blob(session, blob, range)`，结果原样返回。
    pub(crate) async fn get_ref(
        &self,
        blob: &BlobRef,
        range: Option<Range<u64>>,
    ) -> Result<BlobRead, StoreError> {
        self.store.get_blob(&self.session, blob, range).await
    }
}

// ───────────────────────────── 发 CustomEmit 的口 ─────────────────────────────

/// 发 `CustomEmit` 的口（R3、T15）：放在 `ToolCtx.emit` 里。`owner` 由运行时填，扩展冒充不了别人（N29、SEC3）。
/// 可克隆，`Send + Sync + 'static`。只做转发：真运行时那一侧（`links.rs`）把它变成信箱里的一条 `CustomEmit` 输入；
/// 测试件那一侧收下就丢，或全记下（`testkit::tool_ctx`、`testkit::emitter`）。
#[derive(Clone)]
#[non_exhaustive]
pub struct Emitter {
    /// 转给谁。
    pub(crate) link: Arc<dyn EmitLink>,
}

/// `Emitter` 背后的包内私有接口：真运行时一个实现（`links.rs`），测试件一个实现（`testkit/ctx.rs`）。
#[async_trait]
pub(crate) trait EmitLink: Send + Sync {
    /// 落一条 `Custom{owner, kind, data}`：`owner` 由实现填；等内核接受（`Ok`）或拒绝（`Err`，例如 T15 的 `Ended` 之后）。
    async fn emit(&self, kind: String, data: Json) -> Result<(), Reject>;
}

impl Emitter {
    /// 发一条 `CustomEmit`，等内核接受或拒绝（T15：`Ended` 之后被拒）。原样转给背后的实现，不改 `kind`、`data`。
    pub async fn emit(&self, kind: &str, data: Json) -> Result<(), Reject> {
        self.link.emit(kind.to_string(), data).await
    }
}

// ───────────────────────────── 取消信号 ─────────────────────────────

/// 取消信号的接收端（R3）：运行时自己的小类型，包一个 `tokio::sync::watch`，不引 tokio-util。放在 `ToolCtx.cancel` 里，
/// 也是 `Provider::stream`、`Env::exec` 的参数。可克隆，克隆出来的看到的是同一个信号。
///
/// 一旦取消就一直是取消的，不能撤回。发送端 `CancelSource` 被丢掉而没取消过，就永远不会取消
/// （“源没了”不算“取消了”）；取消以后再丢掉发送端，仍然是取消的。
#[derive(Debug, Clone)]
pub struct CancelToken {
    /// 值是“是否已取消”。
    rx: watch::Receiver<bool>,
}

impl CancelToken {
    /// 是否已经取消（R3）。不等，立刻返回。
    pub fn is_cancelled(&self) -> bool {
        *self.rx.borrow()
    }

    /// 等到取消为止（R3）。已经取消就立刻返回；还没取消，之后 `CancelSource::cancel` 一定能把它叫醒：先看当前值和
    /// 开始等是同一步做的，中间不会漏掉取消。`CancelSource` 被丢掉而没取消过，这个调用永远不返回。
    /// 可以放在 `select!` 里，被丢掉不影响信号本身。
    pub async fn cancelled(&self) {
        let mut rx = self.rx.clone();
        let source_gone = rx.wait_for(|cancelled| *cancelled).await.is_err();
        if source_gone {
            std::future::pending::<()>().await;
        }
    }
}

/// 取消信号的发送端（R3、R10）：运行时拿着它，`Abort` 时先发取消。测试里用它造 `CancelToken`。
#[derive(Debug)]
pub struct CancelSource {
    /// 值是“是否已取消”。
    tx: watch::Sender<bool>,
}

impl CancelSource {
    /// 新建一个还没取消的信号（R3）。
    pub fn new() -> CancelSource {
        let (tx, _rx) = watch::channel(false);
        CancelSource { tx }
    }

    /// 拿一个接收端（R3）。取消以前拿的、以后拿的，看到的都是同一个信号。
    pub fn token(&self) -> CancelToken {
        CancelToken {
            rx: self.tx.subscribe(),
        }
    }

    /// 发取消（R3、R10）：之后所有接收端（含以后才拿的）`is_cancelled()` 都是 true，正在等 `cancelled()` 的都被叫醒。
    /// 没有接收端时也生效；调多次和调一次一样。
    pub fn cancel(&self) {
        self.tx.send_replace(true);
    }
}

impl Default for CancelSource {
    /// 同 `CancelSource::new()`（R3）。
    fn default() -> CancelSource {
        CancelSource::new()
    }
}

// ───────────────────────────── 压缩器调模型的口 ─────────────────────────────

/// 压缩器调模型的口（R21、STD6）：放在 `CompactCtx.model` 里。可克隆，`Send + Sync + 'static`。
/// 只做转发：密钥、取消、模型条目的查找都由真运行时那一侧（`links.rs`）在里面做；测试件那一侧
/// （`testkit::model_caller`）转给一个 Provider。
#[derive(Clone)]
#[non_exhaustive]
pub struct ModelCaller {
    /// 转给谁。
    pub(crate) link: Arc<dyn ModelLink>,
}

/// `ModelCaller` 背后的包内私有接口：真运行时一个实现（`links.rs`），测试件一个实现（`testkit/ctx.rs`）。
#[async_trait]
pub(crate) trait ModelLink: Send + Sync {
    /// 调一次模型，不带工具：`model` 是条目名，`None` 用会话当前的模型条目（R21）。
    async fn call(
        &self,
        model: Option<String>,
        system: String,
        messages: Vec<ModelMessage>,
    ) -> Result<ModelResponse, ModelError>;
}

impl ModelCaller {
    /// 调一次模型，不带工具（STD6）。`model` 是模型条目名，`None` 用会话当前的模型条目；summary 压缩器传
    /// `[roles] small`（D12）。`system` 是系统提示词，`messages` 是要发的历史。增量不转给订阅方。
    /// 回答里的用量由压缩器放进 `CompactionDraft.usage`。原样转给背后的实现。
    pub async fn call(
        &self,
        model: Option<&str>,
        system: String,
        messages: Vec<ModelMessage>,
    ) -> Result<ModelResponse, ModelError> {
        self.link
            .call(model.map(str::to_string), system, messages)
            .await
    }
}

// ───────────────────────────── 给工具的运行时句柄 ─────────────────────────────

/// 给工具用的运行时句柄（R3）：放在 `ToolCtx.rt` 里。只有 start、open、send、continue_、cancel、subscribe、status；
/// 没有批准、没有加预算。可克隆，`Send + Sync + 'static`。
/// 只做转发：真运行时那一侧（`runtime.rs`）转给本进程里的运行时；测试件那一侧（`testkit::tool_ctx`）什么都不连，
/// 每个方法都返回 `NotOpen`。
#[derive(Clone)]
#[non_exhaustive]
pub struct RuntimeHandle {
    /// 转给谁。
    pub(crate) link: Arc<dyn RuntimeLink>,
}

/// `RuntimeHandle` 背后的包内私有接口，方法和 `RuntimeHandle` 的一一对应：真运行时一个实现（`runtime.rs`），
/// 测试件一个实现（`testkit/ctx.rs`）。
#[async_trait]
pub(crate) trait RuntimeLink: Send + Sync {
    /// 见 `RuntimeHandle::start`。
    async fn start(&self, cfg: SessionConfig) -> Result<SessionId, RuntimeError>;
    /// 见 `RuntimeHandle::open`。
    async fn open(
        &self,
        store: &str,
        id: &SessionId,
        over: Overrides,
    ) -> Result<SessionId, RuntimeError>;
    /// 见 `RuntimeHandle::send`：成功时返回接受点。
    async fn send(
        &self,
        id: &SessionId,
        inbound: InboundDraft,
        request_id: Option<String>,
    ) -> Result<Seq, CallError>;
    /// 见 `RuntimeHandle::continue_`：成功时返回接受点。
    async fn continue_(&self, id: &SessionId) -> Result<Seq, CallError>;
    /// 见 `RuntimeHandle::cancel`：成功时返回接受点。
    async fn cancel(&self, id: &SessionId, mode: CancelMode) -> Result<Seq, CallError>;
    /// 见 `RuntimeHandle::subscribe`。
    fn subscribe(&self, id: &SessionId, from: Seq) -> Result<UpdateStream, RuntimeError>;
    /// 见 `RuntimeHandle::status`。
    fn status(&self, id: &SessionId) -> Result<Status, RuntimeError>;
}

impl RuntimeHandle {
    /// 开一个新会话，返回编号（R3、P2-A）。
    pub async fn start(&self, cfg: SessionConfig) -> Result<SessionId, RuntimeError> {
        self.link.start(cfg).await
    }

    /// 重新打开一个会话，返回编号（R3、P2-A 的 `resume` 参数）。
    pub async fn open(
        &self,
        store: &str,
        id: &SessionId,
        over: Overrides,
    ) -> Result<SessionId, RuntimeError> {
        self.link.open(store, id, over).await
    }

    /// 给本进程里打开着的会话发一条消息（R3、T1）。
    ///
    /// 成功时返回接受点：这个输入被接受那一刻日志里最后一条已落盘事件的 seq（它自己落的事件算在内；一条没落就是原来的最后
    /// 一条）。调用方等结果的规矩同 `Session::send`：在这个会话的订阅流上读，见过的最大 seq 不小于接受点之后读到的第一条
    /// `Settled` 才算数。Phase 2 的 `agent` 工具给子会话发消息时，`base` 直接用这个返回值。
    pub async fn send(
        &self,
        id: &SessionId,
        inbound: InboundDraft,
        request_id: Option<String>,
    ) -> Result<Seq, CallError> {
        self.link.send(id, inbound, request_id).await
    }

    /// 让会话接着做，只发 `Resume{Continue}`（R3、T12）。成功时返回接受点，含义和等结果的规矩同 `RuntimeHandle::send`。
    pub async fn continue_(&self, id: &SessionId) -> Result<Seq, CallError> {
        self.link.continue_(id).await
    }

    /// 停一个会话（R3、T9–T11）。成功时返回接受点，含义和等结果的规矩同 `RuntimeHandle::send`。
    pub async fn cancel(&self, id: &SessionId, mode: CancelMode) -> Result<Seq, CallError> {
        self.link.cancel(id, mode).await
    }

    /// 订阅一个会话（R3、RT8）。
    pub fn subscribe(&self, id: &SessionId, from: Seq) -> Result<UpdateStream, RuntimeError> {
        self.link.subscribe(id, from)
    }

    /// 查一个会话的对外状态（R3、R15）。
    pub fn status(&self, id: &SessionId) -> Result<Status, RuntimeError> {
        self.link.status(id)
    }
}

// ───────────────────────────── 工具报用量 ─────────────────────────────

impl ToolCtx {
    /// 报用量（R2）：可以调多次，运行时加总成一条，记进这次调用的 `ToolDone.usage`，落成 `Usage{call}`（T7）。
    /// 任何结果（`Ok`、`Error`、`Unknown`）都能带。克隆出来的 `ToolCtx` 加进同一份。
    ///
    /// 加总：`input_tokens`、`output_tokens`、`cache_read`、`cache_write`、`cost_micros` 相加（到 `u64::MAX` 为止，不回绕）；
    /// `model`、`served_by`、`context_used`、`context_window` 取最后一次的；`call` 不管传进来的是什么，
    /// 一律是 `Some(这个 ToolCtx 的 call)`。只调一次时，结果就是传进来的那份，只是 `call` 换掉。
    pub fn add_usage(&self, usage: Usage) {
        let mut slot = lock_unpoisoned(&self.usage);
        let merged = match slot.take() {
            None => Usage {
                call: Some(self.call.clone()),
                ..usage
            },
            Some(prev) => Usage {
                model: usage.model,
                served_by: usage.served_by,
                input_tokens: prev.input_tokens.saturating_add(usage.input_tokens),
                output_tokens: prev.output_tokens.saturating_add(usage.output_tokens),
                cache_read: prev.cache_read.saturating_add(usage.cache_read),
                cache_write: prev.cache_write.saturating_add(usage.cache_write),
                context_used: usage.context_used,
                context_window: usage.context_window,
                cost_micros: prev.cost_micros.saturating_add(usage.cost_micros),
                call: Some(self.call.clone()),
            },
        };
        *slot = Some(merged);
    }
}
