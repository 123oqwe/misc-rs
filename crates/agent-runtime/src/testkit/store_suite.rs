//! Store 一致性测试套件（R19、M12）：任何 Store 实现都要过；内存 Store 和 jsonl Store 共用。检查项从 `Store` 接口的
//! 文档注释和 R13、S6、D1、G12、RT11、4.2 `list` 逐条推出来（内容块的两个上限除外），清单见 `run_store_suite`。

use std::fmt::Debug;
use std::ops::Range;
use std::sync::Arc;

use tokio::runtime::{Handle, RuntimeFlavor};
use tokio::sync::Barrier;

use agent_kernel::{
    BlobRef, Block, Event, EventBody, GoneReason, Labels, Limits, Names, Origin, Seq, SessionId,
    LOG_VERSION,
};

use crate::traits::{BlobMeta, BlobRead, Store, StoreError};

/// 跑全部一致性检查（R13、S6、D1、G12、RT11）。`make` 每次造一个全新的、空的 Store，每项检查用一个。
///
/// 怎么用：在 `#[tokio::test(flavor = "multi_thread", worker_threads = 2)]` 的测试里
/// `run_store_suite(|| -> Arc<dyn Store> { Arc::new(MemStore::new()) }).await`。套件开头先查当前是不是多线程的 tokio
/// 运行时（并发抢锁那项要两个任务真的同时跑），不是就 panic，消息是
/// `store suite must run on a multi-thread tokio runtime: use #[tokio::test(flavor = "multi_thread", worker_threads = 2)]`。
/// 检查按下面的顺序一项项跑；第一项不过就 panic，消息是 `` store suite check `<检查名>` failed: <哪一步> ``，下面两行是
/// `expected: <期望>` 和 `actual: <实际>`（太大的内容只写长度和第一处不同的位置）。会话编号都合 G12；除了
/// `read_newer_log_version`，事件的 `v` 都是 `LOG_VERSION`。每次 `append` 之前都先 `lock` 这个会话并一直拿着
/// （`bad_session_id_everywhere`、`missing_session` 里锁本身就拿不到，不拿锁直接调）。
///
/// 不查内容块的两个上限（单块上限的 `BlobTooLarge`、总量上限的 `BlobQuota`），各实现在自己的卡里测。`make` 造的 Store
/// 两个上限都要放得下 `large_content` 那个 3 MiB 多的内容块，用默认值就行。
///
/// 全部检查项：
/// - `create_twice`：建了再建：第一次 `Ok`，第二次 `Exists{id}`；建好的会话读出来是空的（`read(id, 1)` 是空列表）。
/// - `bad_session_id`：编号 `""`、`"a b"`、`"a/b"`、`"../x"`、`"é"`、`"a.b"`、`"Ab"`（大写）、`"-a"`、`"_a"`（开头不是字母或数字）、
///   65 个 `a`、`"con"`、`"nul"`、`"com1"`、`"lpt9"`（Windows 的保留设备名）建会话都是 `BadSessionId{id}`；64 个 `a`、`"0"`、
///   `"az09_-"`、`"con1"`、`"com10"`、`"null"`、`"aux-1"` 能建。
/// - `bad_session_id_everywhere`：编号 `"../x"` 调 `lock`、`append`、`read`、`put_blob`、`get_blob` 都是 `BadSessionId{id}`（不碰任何文件）。
/// - `missing_session`：没建过的会话调 `lock`、`append`、`read`、`put_blob`、`get_blob` 都是 `NotFound{id}`。
/// - `lock_exclusive_and_release`：拿着锁时再拿是 `Locked{id}`；锁丢掉以后能再拿到。
/// - `lock_per_session`：两个会话的锁互不相干，能同时拿着。
/// - `lock_concurrent_one_winner`：两个任务用 `Barrier` 对齐后同时 `lock` 同一个新会话，恰好一个拿到，另一个是 `Locked{id}`；
///   重复 20 次。
/// - `append_and_read_back`：`append(0, [1, 2])` 再 `append(2, [3])`，`read(1)` 读回的就是这三条，原样、按 seq 升序。
/// - `append_conflict_keeps_log`：`expected` 比最后一条小、比最后一条大，`batch` 不从 `expected + 1` 起、中间跳号、重号，都是 `Conflict{expected, actual}`，日志一条不多。
/// - `append_empty_batch`：空 `batch` 在 `expected` 对的时候是 `Ok`、日志不变；`expected` 不对是 `Conflict{expected, actual}`。
/// - `read_from`：日志 1–5：`read(0)`、`read(1)` 是全部，`read(3)` 是 3–5，`read(5)` 是 5，`read(6)` 和 `read(u64::MAX)` 是空列表。
/// - `read_newer_log_version`：`append` 一条 `v = LOG_VERSION + 1` 的事件是 `Ok`（`append` 不查 `v`），之后 `read(1)` 是
///   `UnsupportedLogVersion{v: LOG_VERSION + 1}`（S6）。
/// - `list_empty`：空 Store 的 `list` 是空列表。
/// - `list_order_and_meta`：`list` 按 `started_at_ms` 升序、一样的按编号升序；`id`、`started_at_ms`、`root` 取自第一条事件；还没有事件的会话不列。
/// - `list_corrupt_first_event`：有会话的第一条事件不是 `SessionStarted`，`list` 是 `Corrupt`。
/// - `blob_roundtrip`：`put_blob` 返回 `{hash: 内容的 sha256, len: 字节数, media_type: meta 里的}`；`get_blob(.., None)` 读回原内容。
/// - `blob_sha256_known_answers`：空内容的 hash 是 `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`，
///   `abc` 的是 `ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad`（64 位小写十六进制）；空内容也能存能读。
/// - `blob_put_twice_same_ref`：同一个会话存两次一样的内容，两次返回的引用相同，内容照样读得回。
/// - `blob_range`：`range` 是字节偏移、左闭右开；超出末尾的部分不读；起点不小于终点或不小于长度读出空内容；`None` 是整块。
/// - `blob_per_session`：内容块按会话放：拿 A 会话的引用去 B 会话读是 `Gone(NotKept)`；没存过的合法 hash 是 `Gone(NotKept)`。
/// - `blob_bad_hash`：hash 不是 64 位小写十六进制（空、短、长、大写、非十六进制）时 `get_blob` 是 `BadBlobHash{hash}`。
/// - `large_content`：3 MiB 加 7 字节的内容块存进去、hash 对、读得回、尾部的范围读对；1 MiB 文字的事件追加后读得回。
pub async fn run_store_suite<F>(make: F)
where
    F: Fn() -> Arc<dyn Store>,
{
    require_multi_thread_runtime();
    create_twice(make()).await;
    bad_session_id(make()).await;
    bad_session_id_everywhere(make()).await;
    missing_session(make()).await;
    lock_exclusive_and_release(make()).await;
    lock_per_session(make()).await;
    lock_concurrent_one_winner(make()).await;
    append_and_read_back(make()).await;
    append_conflict_keeps_log(make()).await;
    append_empty_batch(make()).await;
    read_from(make()).await;
    read_newer_log_version(make()).await;
    list_empty(make()).await;
    list_order_and_meta(make()).await;
    list_corrupt_first_event(make()).await;
    blob_roundtrip(make()).await;
    blob_sha256_known_answers(make()).await;
    blob_put_twice_same_ref(make()).await;
    blob_range(make()).await;
    blob_per_session(make()).await;
    blob_bad_hash(make()).await;
    large_content(make()).await;
}

/// 并发抢锁那项重复几次。
const LOCK_RACE_ROUNDS: usize = 20;

/// 套件要在多线程的 tokio 运行时里跑，不是就 panic（消息见 `run_store_suite`）。
fn require_multi_thread_runtime() {
    let multi_thread = Handle::try_current()
        .is_ok_and(|handle| handle.runtime_flavor() == RuntimeFlavor::MultiThread);
    if !multi_thread {
        panic!(
            "store suite must run on a multi-thread tokio runtime: use #[tokio::test(flavor = \"multi_thread\", worker_threads = 2)]"
        );
    }
}

// ───────────────────────────── 断言和造数据的小函数 ─────────────────────────────

/// 一项检查不过：panic，消息带检查名、哪一步、期望、实际。
fn fail(check: &str, what: &str, expected: &str, actual: &str) -> ! {
    panic!(
        "store suite check `{check}` failed: {what}\n  expected: {expected}\n  actual:   {actual}"
    )
}

/// 期望和实际要相等。
fn same<T: PartialEq + Debug>(check: &str, what: &str, expected: T, actual: T) {
    if expected != actual {
        fail(
            check,
            what,
            &format!("{expected:?}"),
            &format!("{actual:?}"),
        );
    }
}

/// 要是 `Ok`，取出里面的值。
fn ok<T>(check: &str, what: &str, result: Result<T, StoreError>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => fail(check, what, "Ok(..)", &format!("Err({error:?})")),
    }
}

/// 只要 `Ok`/`Err` 里的错误，丢掉成功时的值（`WriterLock` 没有 `Debug`、`PartialEq`）。
fn unit<T>(result: Result<T, StoreError>) -> Result<(), StoreError> {
    result.map(|_| ())
}

/// 读出来的内容块要是 `Bytes(expected)`；不对时只写长度和第一处不同的位置。
fn same_bytes(check: &str, what: &str, expected: &[u8], actual: Result<BlobRead, StoreError>) {
    let got = match actual {
        Ok(BlobRead::Bytes(got)) => got,
        other => fail(
            check,
            what,
            &format!("Ok(Bytes({} bytes))", expected.len()),
            &format!("{other:?}"),
        ),
    };
    if got != expected {
        let common = expected.len().min(got.len());
        let first_diff = expected
            .iter()
            .zip(got.iter())
            .position(|(a, b)| a != b)
            .unwrap_or(common);
        fail(
            check,
            what,
            &format!("Ok(Bytes({} bytes))", expected.len()),
            &format!(
                "Ok(Bytes({} bytes)), first difference at byte {first_diff}",
                got.len()
            ),
        );
    }
}

/// 读出来的事件要是 `expected`；不对时只写条数、各条的 seq 和第一条不同的 seq。
fn same_events(
    check: &str,
    what: &str,
    expected: &[Event],
    actual: Result<Vec<Event>, StoreError>,
) {
    let got = ok(check, what, actual);
    if got != expected {
        let seqs = |events: &[Event]| events.iter().map(|e| e.seq).collect::<Vec<Seq>>();
        let first_diff = expected
            .iter()
            .zip(got.iter())
            .find(|(a, b)| a != b)
            .map(|(a, _)| a.seq);
        fail(
            check,
            what,
            &format!("{} events, seqs {:?}", expected.len(), seqs(expected)),
            &format!(
                "{} events, seqs {:?}, first differing seq {first_diff:?}",
                got.len(),
                seqs(got.as_slice())
            ),
        );
    }
}

/// 一个会话编号。
fn sid(id: &str) -> SessionId {
    SessionId(id.to_string())
}

/// 第一条事件 `SessionStarted`。
fn started(seq: Seq, at_ms: u64, id: &SessionId, root: &str) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms,
        body: EventBody::SessionStarted {
            session: id.clone(),
            root: root.to_string(),
            names: Names::default(),
            limits: Limits::default(),
            labels: Labels::new(),
        },
    }
}

/// 一条用户消息 `Inbound`。
fn said(seq: Seq, text: &str) -> Event {
    Event {
        v: LOG_VERSION,
        seq,
        at_ms: 1000 + seq,
        body: EventBody::Inbound {
            origin: Origin::User,
            content: vec![Block::Text {
                text: text.to_string(),
            }],
            labels: Labels::new(),
            request_id: None,
        },
    }
}

/// seq 1 到 `n` 的一份日志：第一条 `SessionStarted`（`at_ms` 1000，根目录 `/work`），后面是用户消息 `message <seq>`。
fn log_of(id: &SessionId, n: Seq) -> Vec<Event> {
    let mut events = vec![started(1, 1000, id, "/work")];
    for seq in 2..=n {
        events.push(said(seq, &format!("message {seq}")));
    }
    events
}

/// 存内容块用的 `BlobMeta`。
fn meta(media_type: &str) -> BlobMeta {
    BlobMeta {
        media_type: media_type.to_string(),
    }
}

/// 指向某个 hash 的引用（`get_blob` 只看 hash）。
fn ref_to(hash: &str) -> BlobRef {
    BlobRef {
        hash: hash.to_string(),
        len: 0,
        media_type: "application/octet-stream".to_string(),
    }
}

/// 固定种子的伪随机字节（64 位线性同余，取高 8 位），`large_content` 用。
fn pseudo_random_bytes(len: usize) -> Vec<u8> {
    let mut x: u64 = 0x0123_4567_89ab_cdef;
    let mut out = Vec::with_capacity(len);
    for _ in 0..len {
        x = x
            .wrapping_mul(6_364_136_223_846_793_005)
            .wrapping_add(1_442_695_040_888_963_407);
        out.push((x >> 56) as u8);
    }
    out
}

// ───────────────────────────── 检查项 ─────────────────────────────

/// 建了再建。
async fn create_twice(store: Arc<dyn Store>) {
    const CHECK: &str = "create_twice";
    let id = sid("s-1");
    same(CHECK, "first create", Ok(()), store.create(&id).await);
    same(
        CHECK,
        "second create of the same id",
        Err(StoreError::Exists { id: id.clone() }),
        store.create(&id).await,
    );
    same(
        CHECK,
        "read(1) of a fresh session",
        Ok(Vec::new()),
        store.read(&id, 1).await,
    );
}

/// 建会话时查编号格式（G12），含 Windows 的保留设备名。
async fn bad_session_id(store: Arc<dyn Store>) {
    const CHECK: &str = "bad_session_id";
    let too_long = "a".repeat(65);
    for bad in [
        "",
        "a b",
        "a/b",
        "../x",
        "é",
        "a.b",
        "Ab",
        "-a",
        "_a",
        too_long.as_str(),
        "con",
        "nul",
        "com1",
        "lpt9",
    ] {
        same(
            CHECK,
            &format!("create({bad:?})"),
            Err(StoreError::BadSessionId {
                id: bad.to_string(),
            }),
            store.create(&sid(bad)).await,
        );
    }
    let longest = "a".repeat(64);
    for good in [
        longest.as_str(),
        "0",
        "az09_-",
        "con1",
        "com10",
        "null",
        "aux-1",
    ] {
        same(
            CHECK,
            &format!("create({good:?})"),
            Ok(()),
            store.create(&sid(good)).await,
        );
    }
}

/// 别的方法也查编号格式（G12）。编号不合格式，锁拿不到，`append` 只能不拿锁调。
async fn bad_session_id_everywhere(store: Arc<dyn Store>) {
    const CHECK: &str = "bad_session_id_everywhere";
    let bad = sid("../x");
    let expected = StoreError::BadSessionId {
        id: "../x".to_string(),
    };
    same(
        CHECK,
        "lock(\"../x\")",
        Err(expected.clone()),
        unit(store.lock(&bad).await),
    );
    same(
        CHECK,
        "append(\"../x\", 0, [])",
        Err(expected.clone()),
        store.append(&bad, 0, &[]).await,
    );
    same(
        CHECK,
        "read(\"../x\", 1)",
        Err(expected.clone()),
        unit(store.read(&bad, 1).await),
    );
    same(
        CHECK,
        "put_blob(\"../x\", ..)",
        Err(expected.clone()),
        unit(store.put_blob(&bad, b"x", meta("text/plain")).await),
    );
    same(
        CHECK,
        "get_blob(\"../x\", ..)",
        Err(expected),
        unit(store.get_blob(&bad, &ref_to(&"0".repeat(64)), None).await),
    );
}

/// 没建就读。会话不存在，锁拿不到，`append` 只能不拿锁调。
async fn missing_session(store: Arc<dyn Store>) {
    const CHECK: &str = "missing_session";
    let id = sid("never-created");
    let expected = StoreError::NotFound { id: id.clone() };
    same(
        CHECK,
        "lock",
        Err(expected.clone()),
        unit(store.lock(&id).await),
    );
    same(
        CHECK,
        "append(0, [SessionStarted])",
        Err(expected.clone()),
        store.append(&id, 0, &log_of(&id, 1)).await,
    );
    same(
        CHECK,
        "read(1)",
        Err(expected.clone()),
        unit(store.read(&id, 1).await),
    );
    same(
        CHECK,
        "put_blob",
        Err(expected.clone()),
        unit(store.put_blob(&id, b"x", meta("text/plain")).await),
    );
    same(
        CHECK,
        "get_blob",
        Err(expected),
        unit(store.get_blob(&id, &ref_to(&"0".repeat(64)), None).await),
    );
}

/// 锁的互斥和释放（RT11）。
async fn lock_exclusive_and_release(store: Arc<dyn Store>) {
    const CHECK: &str = "lock_exclusive_and_release";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let first = ok(CHECK, "first lock", store.lock(&id).await);
    same(
        CHECK,
        "second lock while the first is held",
        Err(StoreError::Locked { id: id.clone() }),
        unit(store.lock(&id).await),
    );
    drop(first);
    let again = ok(
        CHECK,
        "lock after the first lock was dropped",
        store.lock(&id).await,
    );
    same(
        CHECK,
        "lock while the new lock is held",
        Err(StoreError::Locked { id: id.clone() }),
        unit(store.lock(&id).await),
    );
    drop(again);
}

/// 锁按会话分开。
async fn lock_per_session(store: Arc<dyn Store>) {
    const CHECK: &str = "lock_per_session";
    let a = sid("s-a");
    let b = sid("s-b");
    same(CHECK, "create s-a", Ok(()), store.create(&a).await);
    same(CHECK, "create s-b", Ok(()), store.create(&b).await);
    let lock_a = ok(CHECK, "lock s-a", store.lock(&a).await);
    let lock_b = ok(CHECK, "lock s-b while s-a is locked", store.lock(&b).await);
    drop(lock_a);
    drop(lock_b);
}

/// 并发两个写入方只有一个拿到锁（RT11）：两个任务在多线程运行时上用 `Barrier` 对齐后同时 `lock`，每轮一个新会话。
async fn lock_concurrent_one_winner(store: Arc<dyn Store>) {
    const CHECK: &str = "lock_concurrent_one_winner";
    for round in 0..LOCK_RACE_ROUNDS {
        let id = sid(&format!("race-{round}"));
        same(
            CHECK,
            &format!("create {}", id.0),
            Ok(()),
            store.create(&id).await,
        );
        let barrier = Arc::new(Barrier::new(2));
        let spawn_lock = || {
            let store = Arc::clone(&store);
            let id = id.clone();
            let barrier = Arc::clone(&barrier);
            tokio::spawn(async move {
                barrier.wait().await;
                store.lock(&id).await
            })
        };
        let first = spawn_lock();
        let second = spawn_lock();
        let (first, second) = match (first.await, second.await) {
            (Ok(first), Ok(second)) => (first, second),
            (first, second) => fail(
                CHECK,
                &format!("round {round}: both lock tasks finish"),
                "two finished tasks",
                &format!(
                    "first task panicked: {}, second task panicked: {}",
                    first.is_err(),
                    second.is_err()
                ),
            ),
        };
        let winners = usize::from(first.is_ok()) + usize::from(second.is_ok());
        same(
            CHECK,
            &format!("round {round}: how many of the two concurrent lock() calls got the lock"),
            1,
            winners,
        );
        let loser = if first.is_ok() {
            unit(second)
        } else {
            unit(first)
        };
        same(
            CHECK,
            &format!("round {round}: the other lock() call"),
            Err(StoreError::Locked { id }),
            loser,
        );
    }
}

/// 追加后读到的顺序和 seq（R13）。
async fn append_and_read_back(store: Arc<dyn Store>) {
    const CHECK: &str = "append_and_read_back";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let _writer = ok(CHECK, "lock", store.lock(&id).await);
    let events = log_of(&id, 3);
    same(
        CHECK,
        "append(0, [1, 2])",
        Ok(()),
        store.append(&id, 0, &events[..2]).await,
    );
    same(
        CHECK,
        "append(2, [3])",
        Ok(()),
        store.append(&id, 2, &events[2..]).await,
    );
    same_events(
        CHECK,
        "read(1) after the two appends",
        &events,
        store.read(&id, 1).await,
    );
}

/// 序号对不上是 `Conflict`，整批不落（R13）。
async fn append_conflict_keeps_log(store: Arc<dyn Store>) {
    const CHECK: &str = "append_conflict_keeps_log";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let _writer = ok(CHECK, "lock", store.lock(&id).await);
    let events = log_of(&id, 2);
    same(
        CHECK,
        "append(0, [1, 2])",
        Ok(()),
        store.append(&id, 0, &events).await,
    );
    let cases: [(&str, Seq, Vec<Event>); 7] = [
        (
            "expected below the last seq: append(1, [2])",
            1,
            vec![said(2, "x")],
        ),
        (
            "expected above the last seq: append(3, [4])",
            3,
            vec![said(4, "x")],
        ),
        (
            "expected 0 on a non-empty log: append(0, [1])",
            0,
            vec![started(1, 1000, &id, "/work")],
        ),
        (
            "batch does not start at expected + 1: append(2, [4])",
            2,
            vec![said(4, "x")],
        ),
        (
            "batch starts below expected + 1: append(2, [2])",
            2,
            vec![said(2, "x")],
        ),
        (
            "batch skips a seq: append(2, [3, 5])",
            2,
            vec![said(3, "x"), said(5, "x")],
        ),
        (
            "batch repeats a seq: append(2, [3, 3])",
            2,
            vec![said(3, "x"), said(3, "x")],
        ),
    ];
    for (what, expected, batch) in cases {
        same(
            CHECK,
            what,
            Err(StoreError::Conflict {
                expected,
                actual: 2,
            }),
            store.append(&id, expected, &batch).await,
        );
        same_events(
            CHECK,
            &format!("log unchanged after {what}"),
            &events,
            store.read(&id, 1).await,
        );
    }
}

/// 空的一批。
async fn append_empty_batch(store: Arc<dyn Store>) {
    const CHECK: &str = "append_empty_batch";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let _writer = ok(CHECK, "lock", store.lock(&id).await);
    same(
        CHECK,
        "append(0, []) on an empty log",
        Ok(()),
        store.append(&id, 0, &[]).await,
    );
    same_events(
        CHECK,
        "log after append(0, [])",
        &[],
        store.read(&id, 1).await,
    );
    let events = log_of(&id, 1);
    same(
        CHECK,
        "append(0, [1])",
        Ok(()),
        store.append(&id, 0, &events).await,
    );
    same(
        CHECK,
        "append(1, [])",
        Ok(()),
        store.append(&id, 1, &[]).await,
    );
    same(
        CHECK,
        "append(0, []) when the last seq is 1",
        Err(StoreError::Conflict {
            expected: 0,
            actual: 1,
        }),
        store.append(&id, 0, &[]).await,
    );
    same(
        CHECK,
        "append(5, []) when the last seq is 1",
        Err(StoreError::Conflict {
            expected: 5,
            actual: 1,
        }),
        store.append(&id, 5, &[]).await,
    );
    same_events(
        CHECK,
        "log after the empty appends",
        &events,
        store.read(&id, 1).await,
    );
}

/// 读的起点和范围。
async fn read_from(store: Arc<dyn Store>) {
    const CHECK: &str = "read_from";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let _writer = ok(CHECK, "lock", store.lock(&id).await);
    let events = log_of(&id, 5);
    same(
        CHECK,
        "append(0, [1..=5])",
        Ok(()),
        store.append(&id, 0, &events).await,
    );
    // (from, 期望从 events 的第几个开始)
    let cases: [(Seq, usize); 6] = [(0, 0), (1, 0), (3, 2), (5, 4), (6, 5), (u64::MAX, 5)];
    for (from, start) in cases {
        same_events(
            CHECK,
            &format!("read({from})"),
            &events[start..],
            store.read(&id, from).await,
        );
    }
}

/// 日志版本比本程序新（S6）：`append` 原样存、不查 `v`，`read` 报 `UnsupportedLogVersion`。
async fn read_newer_log_version(store: Arc<dyn Store>) {
    const CHECK: &str = "read_newer_log_version";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let _writer = ok(CHECK, "lock", store.lock(&id).await);
    let newer = LOG_VERSION + 1;
    let mut event = started(1, 1000, &id, "/work");
    event.v = newer;
    same(
        CHECK,
        &format!("append(0, [SessionStarted with v = {newer}])"),
        Ok(()),
        store.append(&id, 0, &[event]).await,
    );
    same(
        CHECK,
        "read(1) of a log whose event is newer than LOG_VERSION",
        Err(StoreError::UnsupportedLogVersion { v: newer }),
        unit(store.read(&id, 1).await),
    );
}

/// 空 Store 的列表。
async fn list_empty(store: Arc<dyn Store>) {
    const CHECK: &str = "list_empty";
    same(
        CHECK,
        "list of a fresh store",
        Ok(Vec::new()),
        store.list().await,
    );
}

/// `list` 的顺序和字段（4.2 `list`）。
async fn list_order_and_meta(store: Arc<dyn Store>) {
    const CHECK: &str = "list_order_and_meta";
    // 建的顺序和编号顺序都不是期望的顺序。
    let mut writers = Vec::new();
    for (id, at_ms, root) in [
        ("s-c", 1000, "/c"),
        ("s-b", 2000, "/b"),
        ("s-a", 1000, "/a"),
    ] {
        let id = sid(id);
        same(
            CHECK,
            &format!("create {}", id.0),
            Ok(()),
            store.create(&id).await,
        );
        writers.push(ok(CHECK, &format!("lock {}", id.0), store.lock(&id).await));
        let batch = [started(1, at_ms, &id, root), said(2, "hello")];
        same(
            CHECK,
            &format!("append to {}", id.0),
            Ok(()),
            store.append(&id, 0, &batch).await,
        );
    }
    same(
        CHECK,
        "create s-empty",
        Ok(()),
        store.create(&sid("s-empty")).await,
    );
    let metas = ok(CHECK, "list", store.list().await);
    drop(writers);
    let got: Vec<(SessionId, u64, String)> = metas
        .into_iter()
        .map(|meta| (meta.id, meta.started_at_ms, meta.root))
        .collect();
    let expected = vec![
        (sid("s-a"), 1000, "/a".to_string()),
        (sid("s-c"), 1000, "/c".to_string()),
        (sid("s-b"), 2000, "/b".to_string()),
    ];
    same(
        CHECK,
        "list as (id, started_at_ms, root): by started_at_ms then id, sessions without events left out",
        expected,
        got,
    );
}

/// 第一条事件不是 `SessionStarted` 的会话。
async fn list_corrupt_first_event(store: Arc<dyn Store>) {
    const CHECK: &str = "list_corrupt_first_event";
    let id = sid("s-bad");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let _writer = ok(CHECK, "lock", store.lock(&id).await);
    same(
        CHECK,
        "append(0, [Inbound])",
        Ok(()),
        store.append(&id, 0, &[said(1, "no start")]).await,
    );
    match store.list().await {
        Err(StoreError::Corrupt { .. }) => {}
        other => fail(
            CHECK,
            "list when a session's first event is not SessionStarted",
            "Err(Corrupt { .. })",
            &format!("{other:?}"),
        ),
    }
}

/// 内容块存取（D1）。
async fn blob_roundtrip(store: Arc<dyn Store>) {
    const CHECK: &str = "blob_roundtrip";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let blob = ok(
        CHECK,
        "put_blob(\"hello\")",
        store.put_blob(&id, b"hello", meta("text/plain")).await,
    );
    same(
        CHECK,
        "ref returned by put_blob(\"hello\", text/plain)",
        BlobRef {
            hash: "2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824".to_string(),
            len: 5,
            media_type: "text/plain".to_string(),
        },
        blob.clone(),
    );
    same_bytes(
        CHECK,
        "get_blob(.., None)",
        b"hello",
        store.get_blob(&id, &blob, None).await,
    );
}

/// hash 是 sha256（D1、G12）。
async fn blob_sha256_known_answers(store: Arc<dyn Store>) {
    const CHECK: &str = "blob_sha256_known_answers";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let cases: [(&[u8], &str); 2] = [
        (
            b"",
            "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
        ),
        (
            b"abc",
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        ),
    ];
    for (bytes, hash) in cases {
        let blob = ok(
            CHECK,
            &format!("put_blob({bytes:?})"),
            store.put_blob(&id, bytes, meta("text/plain")).await,
        );
        same(
            CHECK,
            &format!("hash of {bytes:?}"),
            hash,
            blob.hash.as_str(),
        );
        same(
            CHECK,
            &format!("len of {bytes:?}"),
            bytes.len() as u64,
            blob.len,
        );
        same_bytes(
            CHECK,
            &format!("get_blob of {bytes:?}"),
            bytes,
            store.get_blob(&id, &blob, None).await,
        );
    }
}

/// 一样的内容存两次。
async fn blob_put_twice_same_ref(store: Arc<dyn Store>) {
    const CHECK: &str = "blob_put_twice_same_ref";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let first = ok(
        CHECK,
        "first put_blob",
        store.put_blob(&id, b"same bytes", meta("text/plain")).await,
    );
    let second = ok(
        CHECK,
        "second put_blob",
        store.put_blob(&id, b"same bytes", meta("text/plain")).await,
    );
    same(CHECK, "refs of the two puts", first.clone(), second);
    same_bytes(
        CHECK,
        "get_blob after two puts",
        b"same bytes",
        store.get_blob(&id, &first, None).await,
    );
}

/// 范围读。
async fn blob_range(store: Arc<dyn Store>) {
    const CHECK: &str = "blob_range";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let blob = ok(
        CHECK,
        "put_blob(\"0123456789\")",
        store.put_blob(&id, b"0123456789", meta("text/plain")).await,
    );
    let cases: [(Option<Range<u64>>, &[u8]); 10] = [
        (None, b"0123456789"),
        (Some(Range { start: 0, end: 10 }), b"0123456789"),
        (Some(Range { start: 2, end: 5 }), b"234"),
        (Some(Range { start: 9, end: 10 }), b"9"),
        (Some(Range { start: 8, end: 100 }), b"89"),
        (Some(Range { start: 0, end: 0 }), b""),
        (Some(Range { start: 10, end: 12 }), b""),
        (Some(Range { start: 20, end: 30 }), b""),
        (Some(Range { start: 5, end: 2 }), b""),
        (
            Some(Range {
                start: 0,
                end: u64::MAX,
            }),
            b"0123456789",
        ),
    ];
    for (range, want) in cases {
        let what = format!("get_blob(.., {range:?})");
        same_bytes(CHECK, &what, want, store.get_blob(&id, &blob, range).await);
    }
}

/// 内容块按会话放（D1）。
async fn blob_per_session(store: Arc<dyn Store>) {
    const CHECK: &str = "blob_per_session";
    let a = sid("s-a");
    let b = sid("s-b");
    same(CHECK, "create s-a", Ok(()), store.create(&a).await);
    same(CHECK, "create s-b", Ok(()), store.create(&b).await);
    let blob = ok(
        CHECK,
        "put_blob into s-a",
        store.put_blob(&a, b"only in a", meta("text/plain")).await,
    );
    same(
        CHECK,
        "get_blob from s-b with the ref from s-a",
        Ok(BlobRead::Gone(GoneReason::NotKept)),
        store.get_blob(&b, &blob, None).await,
    );
    same(
        CHECK,
        "get_blob of a well-formed hash that was never stored",
        Ok(BlobRead::Gone(GoneReason::NotKept)),
        store.get_blob(&a, &ref_to(&"0".repeat(64)), None).await,
    );
    same_bytes(
        CHECK,
        "get_blob from s-a",
        b"only in a",
        store.get_blob(&a, &blob, None).await,
    );
}

/// hash 的格式（G12）。
async fn blob_bad_hash(store: Arc<dyn Store>) {
    const CHECK: &str = "blob_bad_hash";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let bad_hashes = [
        String::new(),
        "abc".to_string(),
        "0".repeat(63),
        "0".repeat(65),
        "A".repeat(64),
        "g".repeat(64),
        format!("{}/", "0".repeat(63)),
    ];
    for hash in bad_hashes {
        same(
            CHECK,
            &format!("get_blob with hash {hash:?}"),
            Err(StoreError::BadBlobHash { hash: hash.clone() }),
            store.get_blob(&id, &ref_to(&hash), None).await,
        );
    }
}

/// 大内容。
async fn large_content(store: Arc<dyn Store>) {
    const CHECK: &str = "large_content";
    let id = sid("s-1");
    same(CHECK, "create", Ok(()), store.create(&id).await);
    let bytes = pseudo_random_bytes(3 * 1024 * 1024 + 7);
    let len = bytes.len() as u64;
    let blob = ok(
        CHECK,
        "put_blob of 3 MiB + 7 bytes",
        store
            .put_blob(&id, &bytes, meta("application/octet-stream"))
            .await,
    );
    same(
        CHECK,
        "hash of the large blob",
        "60b35ce236bef7ae2d752782b0c5aaf7d60680882de3e27e74481c88ba4fe09d",
        blob.hash.as_str(),
    );
    same(CHECK, "len of the large blob", len, blob.len);
    same_bytes(
        CHECK,
        "get_blob of the large blob",
        &bytes,
        store.get_blob(&id, &blob, None).await,
    );
    let tail = Range {
        start: len - 10,
        end: len + 10,
    };
    same_bytes(
        CHECK,
        "get_blob of the last 10 bytes (range runs past the end)",
        &bytes[bytes.len() - 10..],
        store.get_blob(&id, &blob, Some(tail)).await,
    );
    let mut text = String::with_capacity(1024 * 1024);
    while text.len() < 1024 * 1024 {
        text.push_str("0123456789abcdef");
    }
    let events = [started(1, 1000, &id, "/work"), said(2, &text)];
    let _writer = ok(CHECK, "lock", store.lock(&id).await);
    same(
        CHECK,
        "append an event with 1 MiB of text",
        Ok(()),
        store.append(&id, 0, &events).await,
    );
    same_events(
        CHECK,
        "read(1) of the large event",
        &events,
        store.read(&id, 1).await,
    );
}
