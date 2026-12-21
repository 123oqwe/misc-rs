//! jsonl 存储（STD3、D1、D2、G12）：一批一行；内容块按会话放；不支持擦除。
//!
//! ```text
//! <会话目录>/<session_id>.jsonl            一次追加写一行：{"v":1,"first":<seq>,"events":[<这一批的事件>]}
//! <会话目录>/<session_id>.lock             写锁用的锁文件，不删
//! <会话目录>/<session_id>.blobs/<sha256>   内容块，按会话放，不跨会话共用
//! ```

use std::collections::HashMap;
use std::ops::Range;
use std::path::PathBuf;
use std::sync::{Arc, Mutex};

use async_trait::async_trait;
use serde::{Deserialize, Serialize};

use agent_runtime::{
    BlobMeta, BlobRead, BlobRef, Event, Seq, SessionId, SessionMeta, Store, StoreError, WriterLock,
};

use super::jsonl_blobs::BlobUsage;

/// jsonl 文件的一行（STD3、N12）：一批事件，所以一批要么都在要么都不在。
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct JsonlLine {
    /// 日志版本（S1）。
    pub v: u16,
    /// 这一批第一条的 seq。
    pub first: Seq,
    /// 这一批的事件。
    pub events: Vec<Event>,
}

/// jsonl Store（STD3）：日志用读 + 追加方式打开。写锁是日志旁边另放的锁文件 `<会话目录>/<会话编号>.lock`：用读写方式打开，
/// `File::try_lock` 上锁，用完不删（D2）。不锁日志本身，因为 Windows 的文件锁是强制的，锁住日志别的句柄就都读不了它，
/// 而且 Windows 上只用追加方式打开的文件锁不了。
///
/// 七个方法各一行，转调 `jsonl_log`（建、追加、读、列）、`jsonl_lock`（上锁）、`jsonl_blobs`（内容块）；文件名、行的编码、
/// 扫描日志在 `jsonl_line`。
pub struct JsonlStore {
    /// 会话目录。
    pub(crate) dir: PathBuf,
    /// 单个内容块的上限（字节）。
    pub(crate) blob_max_bytes: u64,
    /// 每个会话内容块总量的上限（字节）。
    pub(crate) blob_session_max_bytes: u64,
    /// 本进程拿着写锁的会话 → 日志里最后一条的 seq；锁守卫丢掉时去掉。
    pub(crate) tails: Arc<Mutex<HashMap<String, Seq>>>,
    /// 每个会话内容块的状态：会话编号 → 一把异步锁守着的已用量（spec `08-std-store-env.md#blobs` 第 5、6 步）。
    pub(crate) blob_usage: Arc<Mutex<HashMap<String, Arc<BlobUsage>>>>,
}

impl JsonlStore {
    /// 新建：`dir` 是会话目录。内容块的两个上限由 Store 把关（D1、SEC12），参数顺序和 `[limits]` 里两个键一样（同
    /// `MemStore::with_blob_limits`）：`blob_max_bytes` 是单个内容块的上限，超了 `put_blob` 报 `BlobTooLarge`；
    /// `blob_session_max_bytes` 是每个会话内容块总量的上限，超了报 `BlobQuota`。
    pub fn new(dir: PathBuf, blob_max_bytes: u64, blob_session_max_bytes: u64) -> JsonlStore {
        JsonlStore {
            dir,
            blob_max_bytes,
            blob_session_max_bytes,
            tails: Arc::new(Mutex::new(HashMap::new())),
            blob_usage: Arc::new(Mutex::new(HashMap::new())),
        }
    }
}

#[async_trait]
impl Store for JsonlStore {
    /// 新建会话文件，新建后 fsync 目录（D2）；编号查 G12。
    async fn create(&self, id: &SessionId) -> Result<(), StoreError> {
        super::jsonl_log::create(self, id).await
    }

    /// 上锁；拿到锁先扫一遍：最后一行残缺就截掉，中间有坏行报 `Corrupt`（STD3、D2）。
    async fn lock(&self, id: &SessionId) -> Result<WriterLock, StoreError> {
        super::jsonl_lock::lock(self, id).await
    }

    /// 核对期望序号，一批拼成一行、一次 `write_all`、一次 `sync_data`（R13、D2）。本进程没拿着这个会话的写锁时返回
    /// `Locked{id}`，什么都不写。
    async fn append(
        &self,
        id: &SessionId,
        expected: Seq,
        batch: &[Event],
    ) -> Result<(), StoreError> {
        super::jsonl_log::append(self, id, expected, batch).await
    }

    /// 读 `seq >= from` 的事件（S6 版本闸）。
    async fn read(&self, id: &SessionId, from: Seq) -> Result<Vec<Event>, StoreError> {
        super::jsonl_log::read(self, id, from).await
    }

    /// 列出会话目录里的全部会话（4.1 `list`、STD3）。
    async fn list(&self) -> Result<Vec<SessionMeta>, StoreError> {
        super::jsonl_log::list(self).await
    }

    /// 临时文件 → fsync → 改名 → fsync 目录（D1）；超了单块上限报 `BlobTooLarge`、超了总量上限报 `BlobQuota`，什么都不存，
    /// 查的顺序见 `Store::put_blob`（SEC12）。
    async fn put_blob(
        &self,
        id: &SessionId,
        bytes: &[u8],
        meta: BlobMeta,
    ) -> Result<BlobRef, StoreError> {
        super::jsonl_blobs::put(self, id, bytes, meta).await
    }

    /// 读的时候核对 sha256；缺了或对不上读成 `Gone(NotKept)`（D1、G12）。
    async fn get_blob(
        &self,
        id: &SessionId,
        r: &BlobRef,
        range: Option<Range<u64>>,
    ) -> Result<BlobRead, StoreError> {
        super::jsonl_blobs::get(self, id, r, range).await
    }
}
