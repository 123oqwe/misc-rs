//! 内存 Store（R19）：守 `Store` 接口和 R13、D1、G12、RT11 的全部约定，不碰磁盘。过 `run_store_suite` 的全部检查。

use std::collections::BTreeMap;
use std::ops::Range;
use std::sync::{Arc, Mutex};

use async_trait::async_trait;

use agent_kernel::{BlobRef, Event, GoneReason, Seq, SessionId, LOG_VERSION};

use crate::handles::{is_blob_hash, is_session_id, lock_unpoisoned};
use crate::traits::{BlobMeta, BlobRead, SessionMeta, Store, StoreError, WriterLock};

/// `MemStore::new()` 的单块上限：`[limits] blob_max_bytes` 的默认值（SEC12），16 MiB。
const DEFAULT_BLOB_MAX: u64 = 16_777_216;

/// `MemStore::new()` 的每个会话内容块总量上限：`[limits] blob_session_max_bytes` 的默认值（SEC12），1 GiB。
const DEFAULT_BLOB_QUOTA: u64 = 1_073_741_824;

/// 内存 Store（R19）。`Send + Sync`，放进 `Arc<dyn Store>` 交给运行时；测试自己也能拿着同一个 `Arc` 直接读写。
///
/// 每个方法的行为（和 `run_store_suite` 查的一致；`id` 先查格式，再查会话在不在）：
/// - 会话编号 `is_session_id` 说不行（不合 `[a-z0-9][a-z0-9_-]{0,63}`，或是 Windows 的保留设备名）：任何带编号的方法都是
///   `BadSessionId{id}`（G12）。
/// - 会话没建过：`lock`、`append`、`read`、`put_blob`、`get_blob` 都是 `NotFound{id}`。
/// - `create`：建一个空日志；已经有了是 `Exists{id}`。
/// - `lock`：同一个会话同时只给一把锁，别人拿着是 `Locked{id}`（RT11）；`WriterLock` 丢掉就放锁。`append` 不查锁
///   （接口说没拿锁就调行为不保证，这里的做法是照常追加，所以测试可以不拿锁直接往 `MemStore` 里放日志）。
/// - `append(id, expected, batch)`：日志里最后一条的 seq（空日志是 0）不等于 `expected`，或 `batch` 的 seq 不是从
///   `expected + 1` 起连续，都是 `Conflict{expected, actual: 最后一条的 seq}`，日志不变（整批要么都在要么都不在，R13）。
///   空的 `batch` 在 `expected` 对的时候什么都不做、返回 `Ok`。事件原样存，不看内容。
/// - `read(id, from)`：`seq >= from` 的事件，按 seq 升序（`from` 是 0 或 1 都是从头）；读到的事件里有 `v` 比 `LOG_VERSION`
///   大的，报第一条这样的事件的 `UnsupportedLogVersion{v}`（S6）。
/// - `list`：每个有事件的会话一条 `SessionMeta`，三项取自它的第一条事件；按 `started_at_ms` 升序，一样的按编号升序；
///   还没有事件的会话不列；第一条事件不是 `SessionStarted` 是 `Corrupt`。
/// - `put_blob`：hash 是内容的 sha256（64 位小写十六进制），`len` 是字节数，`media_type` 取自 `meta`；同一个会话里存过
///   一样的内容就不再占量。查的顺序同 `Store::put_blob`：编号格式、会话在不在、单块上限、总量上限。内容比单块上限长是
///   `BlobTooLarge{limit}`；新内容存进去会让这个会话的总量超过上限，是 `BlobQuota{limit}`；两种都什么都不存（D1、SEC12）。
/// - `get_blob(id, r, range)`：只看 `r.hash`。hash 格式不对是 `BadBlobHash{hash}`（G12）；这个会话没存过这块是
///   `Ok(Gone(NotKept))`（内容块按会话放，别的会话存的读不到，D1）；`range` 是字节偏移、左闭右开，超出末尾的部分不读，
///   起点不小于终点（或不小于长度）读出空内容；`None` 是整块。
///
/// 注入故障（R13）：`fail_append(n)` 让之后第 `n` 次 `append` 报错，测“追加失败，会话立刻停”；`panic_append(n)` 让之后
/// 第 `n` 次 `append` panic，测“落盘时 panic，驱动接住、会话停掉”。两个共用同一个 `append` 计数。
#[non_exhaustive]
pub struct MemStore {
    /// 全部会话；`WriterLock` 里的守卫也拿着它，丢掉时放锁。
    inner: Arc<Mutex<BTreeMap<SessionId, MemSession>>>,
    /// 单块上限（字节）。
    blob_max: u64,
    /// 每个会话内容块总量上限（字节）。
    blob_quota: u64,
    /// `append` 的调用次数和要报错、要 panic 的那一次。
    appends: Mutex<AppendFault>,
}

/// `append` 的计数：调过几次，第几次要报错、第几次要 panic（从造 `MemStore` 起数）。
struct AppendFault {
    /// 到现在为止 `append` 被调了几次，所有会话一起数。
    calls: u64,
    /// 第几次调用要报错；`None` 是不注入。
    fail_at: Option<u64>,
    /// 第几次调用要 panic；`None` 是不注入。
    panic_at: Option<u64>,
}

/// 一个会话在内存里的样子。
struct MemSession {
    /// 日志，按 seq 升序。
    events: Vec<Event>,
    /// 内容块：hash → 内容。
    blobs: BTreeMap<String, Vec<u8>>,
    /// `blobs` 里内容的总字节数。
    blob_bytes: u64,
    /// 写锁是否有人拿着。
    locked: bool,
}

/// `MemStore` 的写锁守卫：丢掉时把会话的 `locked` 清掉。
struct MemLockGuard {
    /// 和 `MemStore` 共用的会话表。
    inner: Arc<Mutex<BTreeMap<SessionId, MemSession>>>,
    /// 锁的是哪个会话。
    id: SessionId,
}

impl Drop for MemLockGuard {
    /// 放锁。
    fn drop(&mut self) {
        if let Some(session) = lock_unpoisoned(&self.inner).get_mut(&self.id) {
            session.locked = false;
        }
    }
}

impl MemStore {
    /// 空的内存 Store（R19）；两个上限取 SEC12 的默认值：单块 16777216 字节（`[limits] blob_max_bytes`），每个会话总量
    /// 1073741824 字节（`[limits] blob_session_max_bytes`）。
    pub fn new() -> MemStore {
        MemStore::with_blob_limits(DEFAULT_BLOB_MAX, DEFAULT_BLOB_QUOTA)
    }

    /// 空的内存 Store，两个上限照给的（R19、SEC12）：单块上限 `blob_max_bytes`，每个会话内容块总量上限
    /// `blob_session_max_bytes`，都按字节算，顺序和 `[limits]` 的两个键一样。测“超了上限 `put_blob` 报错”（D1）用。
    pub fn with_blob_limits(blob_max_bytes: u64, blob_session_max_bytes: u64) -> MemStore {
        MemStore {
            inner: Arc::new(Mutex::new(BTreeMap::new())),
            blob_max: blob_max_bytes,
            blob_quota: blob_session_max_bytes,
            appends: Mutex::new(AppendFault {
                calls: 0,
                fail_at: None,
                panic_at: None,
            }),
        }
    }

    /// 注入一次追加失败（R13）：从现在起数，第 `n` 次 `append`（从 1 数起，所有会话的调用一起数）不管参数是什么，都返回
    /// `Io{message: "MemStore: injected append failure"}`，什么都不存；之后的 `append` 照常。只管一次：再调一次就换成新的设定，
    /// `n` 是 0 等于不注入。
    pub fn fail_append(&self, n: u64) {
        let mut appends = lock_unpoisoned(&self.appends);
        let at = appends.calls.saturating_add(n);
        appends.fail_at = if n == 0 { None } else { Some(at) };
    }

    /// 注入一次追加时的 panic（R10、R13）：从现在起数，第 `n` 次 `append`（从 1 数起，和 `fail_append` 共用同一个计数，所有
    /// 会话的调用一起数）不管参数是什么都 panic，消息是 `MemStore: injected append panic`，什么都不存；之后的 `append` 照常。
    /// 只管一次：再调一次就换成新的设定，`n` 是 0 等于不注入。和 `fail_append` 落在同一次调用上时 panic 优先。panic 时不拿着
    /// 任何锁，之后照常能用。
    pub fn panic_append(&self, n: u64) {
        let mut appends = lock_unpoisoned(&self.appends);
        let at = appends.calls.saturating_add(n);
        appends.panic_at = if n == 0 { None } else { Some(at) };
    }

    /// 查编号格式和会话在不在，在就对它做 `f`。锁只在 `f` 里拿着，不跨 `.await`。
    fn with_session<T>(
        &self,
        id: &SessionId,
        f: impl FnOnce(&mut MemSession) -> Result<T, StoreError>,
    ) -> Result<T, StoreError> {
        check_session_id(id)?;
        let mut sessions = lock_unpoisoned(&self.inner);
        match sessions.get_mut(id) {
            Some(session) => f(session),
            None => Err(StoreError::NotFound { id: id.clone() }),
        }
    }
}

impl Default for MemStore {
    /// 同 `MemStore::new()`（R19）。
    fn default() -> MemStore {
        MemStore::new()
    }
}

#[async_trait]
impl Store for MemStore {
    /// 新建一个空会话（G12 查编号）；已经有了是 `Exists`。
    async fn create(&self, id: &SessionId) -> Result<(), StoreError> {
        check_session_id(id)?;
        let mut sessions = lock_unpoisoned(&self.inner);
        if sessions.contains_key(id) {
            return Err(StoreError::Exists { id: id.clone() });
        }
        sessions.insert(
            id.clone(),
            MemSession {
                events: Vec::new(),
                blobs: BTreeMap::new(),
                blob_bytes: 0,
                locked: false,
            },
        );
        Ok(())
    }

    /// 拿写锁；同一个会话别人拿着是 `Locked`（RT11）。
    async fn lock(&self, id: &SessionId) -> Result<WriterLock, StoreError> {
        self.with_session(id, |session| {
            if session.locked {
                return Err(StoreError::Locked { id: id.clone() });
            }
            session.locked = true;
            Ok(())
        })?;
        Ok(WriterLock::new(Box::new(MemLockGuard {
            inner: Arc::clone(&self.inner),
            id: id.clone(),
        })))
    }

    /// 追加一批，核对期望序号；不对是 `Conflict`，日志不变（R13）。`fail_append` 定的那一次报 `Io`。
    async fn append(
        &self,
        id: &SessionId,
        expected: Seq,
        batch: &[Event],
    ) -> Result<(), StoreError> {
        let (panics, injected) = {
            let mut appends = lock_unpoisoned(&self.appends);
            appends.calls = appends.calls.saturating_add(1);
            let panics = appends.panic_at == Some(appends.calls);
            if panics {
                appends.panic_at = None;
            }
            let hit = appends.fail_at == Some(appends.calls);
            if hit {
                appends.fail_at = None;
            }
            (panics, hit)
        };
        if panics {
            panic!("MemStore: injected append panic");
        }
        if injected {
            return Err(StoreError::Io {
                message: "MemStore: injected append failure".to_string(),
            });
        }
        self.with_session(id, |session| {
            let actual = session.events.last().map_or(0, |event| event.seq);
            let conflict = StoreError::Conflict { expected, actual };
            if expected != actual {
                return Err(conflict);
            }
            let mut want = expected;
            for event in batch {
                want = match want.checked_add(1) {
                    Some(next) => next,
                    None => return Err(conflict),
                };
                if event.seq != want {
                    return Err(conflict);
                }
            }
            session.events.extend_from_slice(batch);
            Ok(())
        })
    }

    /// 读 `seq >= from` 的事件；`v` 比 `LOG_VERSION` 大报 `UnsupportedLogVersion`（4.1 `read`、S6）。
    async fn read(&self, id: &SessionId, from: Seq) -> Result<Vec<Event>, StoreError> {
        self.with_session(id, |session| {
            let events: Vec<Event> = session
                .events
                .iter()
                .filter(|event| event.seq >= from)
                .cloned()
                .collect();
            match events.iter().find(|event| event.v > LOG_VERSION) {
                Some(newer) => Err(StoreError::UnsupportedLogVersion { v: newer.v }),
                None => Ok(events),
            }
        })
    }

    /// 列出全部有事件的会话，按 `started_at_ms` 再按编号升序（4.1 `list`）。
    async fn list(&self) -> Result<Vec<SessionMeta>, StoreError> {
        let sessions = lock_unpoisoned(&self.inner);
        let mut metas = Vec::new();
        for (id, session) in sessions.iter() {
            let Some(first) = session.events.first() else {
                continue;
            };
            match SessionMeta::from_first_event(first) {
                Some(meta) => metas.push(meta),
                None => {
                    return Err(StoreError::Corrupt {
                        message: format!("session {}: first event is not SessionStarted", id.0),
                    })
                }
            }
        }
        metas.sort_by(|a, b| {
            a.started_at_ms
                .cmp(&b.started_at_ms)
                .then_with(|| a.id.cmp(&b.id))
        });
        Ok(metas)
    }

    /// 存一个内容块（D1）：hash 是 sha256（在锁外算）；超了单块上限是 `BlobTooLarge`，超了总量上限是 `BlobQuota`，
    /// 都什么都不存（顺序见 `Store::put_blob`）。
    async fn put_blob(
        &self,
        id: &SessionId,
        bytes: &[u8],
        meta: BlobMeta,
    ) -> Result<BlobRef, StoreError> {
        check_session_id(id)?;
        let blob_max = self.blob_max;
        let quota = self.blob_quota;
        let hash = sha256_hex(bytes);
        let len = bytes.len() as u64;
        self.with_session(id, |session| {
            if len > blob_max {
                return Err(StoreError::BlobTooLarge { limit: blob_max });
            }
            if !session.blobs.contains_key(&hash) {
                let total = session.blob_bytes.saturating_add(len);
                if total > quota {
                    return Err(StoreError::BlobQuota { limit: quota });
                }
                session.blobs.insert(hash.clone(), bytes.to_vec());
                session.blob_bytes = total;
            }
            Ok(BlobRef {
                hash,
                len,
                media_type: meta.media_type,
            })
        })
    }

    /// 读一个内容块（D1）：只看 `r.hash`；这个会话没存过是 `Gone(NotKept)`。
    async fn get_blob(
        &self,
        id: &SessionId,
        r: &BlobRef,
        range: Option<Range<u64>>,
    ) -> Result<BlobRead, StoreError> {
        check_session_id(id)?;
        if !is_blob_hash(&r.hash) {
            return Err(StoreError::BadBlobHash {
                hash: r.hash.clone(),
            });
        }
        self.with_session(id, |session| {
            Ok(match session.blobs.get(&r.hash) {
                Some(bytes) => BlobRead::Bytes(byte_range(bytes, range)),
                None => BlobRead::Gone(GoneReason::NotKept),
            })
        })
    }
}

/// 用 `is_session_id` 查会话编号（G12）；不合是 `BadSessionId`。
fn check_session_id(id: &SessionId) -> Result<(), StoreError> {
    if is_session_id(&id.0) {
        Ok(())
    } else {
        Err(StoreError::BadSessionId { id: id.0.clone() })
    }
}

/// 取一段字节（`MemStore::get_blob`、`MemEnv::read` 共用）：`range` 是字节偏移、左闭右开；两端都截到长度以内，
/// 起点不小于终点读出空内容；`None` 是全部。
pub(crate) fn byte_range(bytes: &[u8], range: Option<Range<u64>>) -> Vec<u8> {
    let len = bytes.len() as u64;
    let (start, end) = match range {
        Some(r) => (r.start.min(len), r.end.min(len)),
        None => (0, len),
    };
    if start >= end {
        return Vec::new();
    }
    // start < end <= len，两个都放得进 usize。
    bytes
        .get(start as usize..end as usize)
        .map(<[u8]>::to_vec)
        .unwrap_or_default()
}

/// SHA-256 的 64 个轮常量（FIPS 180-4）。
const SHA256_K: [u32; 64] = [
    0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
    0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
    0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
    0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
    0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
    0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
    0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
    0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2,
];

/// SHA-256 的初始值（FIPS 180-4）。
const SHA256_H0: [u32; 8] = [
    0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a, 0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19,
];

/// 内容的 sha256，64 位小写十六进制（D1、G12）。手写：本包不依赖 sha2（第 18 节只给 agent-std）。
fn sha256_hex(data: &[u8]) -> String {
    // 补位：一个 0x80，再补 0 到长度模 64 余 56，最后 8 字节是原长度的位数（大端）。
    let bit_len = (data.len() as u64).wrapping_mul(8);
    let mut message = data.to_vec();
    message.push(0x80);
    while message.len() % 64 != 56 {
        message.push(0);
    }
    message.extend_from_slice(&bit_len.to_be_bytes());

    let mut state = SHA256_H0;
    for block in message.as_chunks::<64>().0 {
        let mut w = [0u32; 64];
        for (slot, word) in w.iter_mut().zip(block.as_chunks::<4>().0) {
            *slot = u32::from_be_bytes(*word);
        }
        for i in 16..64 {
            let s0 = w[i - 15].rotate_right(7) ^ w[i - 15].rotate_right(18) ^ (w[i - 15] >> 3);
            let s1 = w[i - 2].rotate_right(17) ^ w[i - 2].rotate_right(19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16]
                .wrapping_add(s0)
                .wrapping_add(w[i - 7])
                .wrapping_add(s1);
        }
        let [mut a, mut b, mut c, mut d, mut e, mut f, mut g, mut h] = state;
        for (k, wi) in SHA256_K.iter().zip(w.iter()) {
            let big_s1 = e.rotate_right(6) ^ e.rotate_right(11) ^ e.rotate_right(25);
            let ch = (e & f) ^ (!e & g);
            let t1 = h
                .wrapping_add(big_s1)
                .wrapping_add(ch)
                .wrapping_add(*k)
                .wrapping_add(*wi);
            let big_s0 = a.rotate_right(2) ^ a.rotate_right(13) ^ a.rotate_right(22);
            let maj = (a & b) ^ (a & c) ^ (b & c);
            let t2 = big_s0.wrapping_add(maj);
            h = g;
            g = f;
            f = e;
            e = d.wrapping_add(t1);
            d = c;
            c = b;
            b = a;
            a = t1.wrapping_add(t2);
        }
        for (slot, add) in state.iter_mut().zip([a, b, c, d, e, f, g, h]) {
            *slot = slot.wrapping_add(add);
        }
    }

    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut out = String::with_capacity(64);
    for byte in state.iter().flat_map(|word| word.to_be_bytes()) {
        out.push(char::from(HEX[usize::from(byte >> 4)]));
        out.push(char::from(HEX[usize::from(byte & 0x0f)]));
    }
    out
}
